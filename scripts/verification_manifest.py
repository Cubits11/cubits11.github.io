#!/usr/bin/env python3
"""Run deterministic claim and artifact checks from one canonical manifest.

The deployed workflow and the clean-clone replay are two witnesses for the
same candidate revision. They must execute the same commands in the same
order, rather than carrying two hand-maintained lists that can quietly drift.
The separate deployment gate also requires actual unfamiliar-reader evidence.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

# The single deterministic verification surface. The workflow runs this
# module directly; verify_clean_clone imports this tuple for its fresh clone.
CHECKS: tuple[tuple[str, ...], ...] = (
    ("claim registry", "scripts/verify_claims.py"),
    ("finite device audits", "scripts/audit_device.py", "--all"),
    ("device and render refusal paths", "scripts/test_device_audit_render.py"),
    ("foundations generated drift and room bindings", "scripts/generate_foundations.py", "--check"),
    ("foundations projection and mesh artifacts", "scripts/verify_foundations.py"),
    ("claim-history kernel", "scripts/claims_history.py", "verify"),
    ("retracted-id attribution", "scripts/verify_retracted.py"),
    ("retracted-id attribution fixtures", "scripts/verify_retracted.py", "--test"),
    ("claim-history mutants", "scripts/claims_history.py", "--test"),
    ("claim-history reconstruction", "scripts/claims_history.py", "reconstruct", "--check"),
    ("claim history across merges", "tests/test_history_merges.py"),
    ("census", "scripts/verify_census.py"),
    ("census protocol v1", "scripts/verify_census_protocol.py"),
    ("census invariant mutations", "scripts/verify_census_mutations.py"),
    ("asset quarantine", "scripts/verify_quarantine.py"),
    ("ledger drift", "scripts/generate_ledger.py", "--check"),
    ("figure assertions", "scripts/verify_figures.py"),
    ("module drift", "scripts/generate_modules.py", "--check"),
    ("observatory drift", "scripts/generate_observatory.py", "--check"),
    ("missing-column drift", "scripts/generate_missing_column.py", "--check"),
    ("fact-binding fixtures", "scripts/verify_facts.py", "--test"),
    ("current fact surfaces", "scripts/verify_facts.py"),
    ("claim spine fixtures", "scripts/verify_spine.py", "--test"),
    ("claim spine", "scripts/verify_spine.py", "--check"),
    ("growth page drift", "scripts/generate_growth.py", "--check"),
    ("acquisition surfaces", "scripts/verify_growth.py"),
    ("acquisition coverage fixtures", "scripts/verify_growth.py", "--test"),
    ("claim page drift", "scripts/generate_claims_pages.py", "--check"),
    ("claim metadata semantics", "scripts/generate_claims_pages.py", "--test"),
    ("sitemap drift", "scripts/generate_sitemap.py", "--check"),
    ("MJGD identities", "scripts/mjgd_reference.py", "--test"),
    ("MJGD v1 fixtures", "scripts/validate_mjgd.py", "--test"),
    ("identification bounds", "scripts/identification.py"),
    ("pattern-count rank", "scripts/mjgd_pattern_rank.py"),
    ("mixture bounds", "scripts/mixture_bounds.py"),
    ("BELLS reproduction", "scripts/reanalyze_bells_subset.py"),
    ("MSBench reproduction", "scripts/reanalyze_msbench.py"),
    ("MC-004 semantic scope", "scripts/verify_mc004_semantics.py"),
    ("degeneracy diagnostic", "scripts/degeneracy.py"),
    ("direction well-formed", "scripts/direction.py", "--check"),
    ("K-INFRA counts days, not rows", "tests/test_direction_k_infra.py"),
    ("conformance record drift", "scripts/generate_conformance_record.py", "--check"),
    ("preregistration conformance", "scripts/verify_prereg.py"),
    ("preregistration-conformance fixtures and mutants", "scripts/verify_prereg.py", "--test"),
    ("executable contract counterexamples and valid controls", "tests/test_contracts.py"),
    ("E8 runner consumes the contract it is given", "tests/test_e8_runner.py"),
    ("frozen evidence preservation", "scripts/evidence_guard.py", "--local"),
    ("epistemic tampering and recovery fixtures", "tests/test_epistemic_security.py"),
    ("E3 and E3B re-asserted from committed rows", "scripts/verify_e3.py"),
    ("E6 historical arithmetic replay (claim rejected)", "scripts/verify_e6.py"),
    ("correction dispositions, preserved evidence and overlap example", "tests/test_correction_dispositions.py"),
    ("ledger snapshot drift", "scripts/ledger_snapshot.py", "--check"),
    ("portable static-OR receipt", "examples/stack-joint/test_joint_or.py"),
    ("portable route receipt", "examples/route-receipt/test_route_receipt.py"),
    ("qualified outcome ledger", "scripts/outcomes.py"),
    ("internal links", "scripts/check_links.py"),
    ("frontend structure and scroll regions", "scripts/verify_frontend.py"),
    ("remote-evidence failure states", "scripts/verify_wayback_states.py"),
    ("claim-registry failure states", "scripts/verify_claims_states.py"),
    ("resume PDF receipt", "scripts/verify_resume_receipt.py"),
    ("film facts current", "scripts/films/bind_facts.py", "--check"),
    ("film manifests and renders", "scripts/films/verify_films.py"),
    ("film capture and phone text refusal paths", "tests/test_film_capture.py"),
    ("film watch page drift", "scripts/generate_film_pages.py", "--check"),
    ("film publication metadata", "scripts/generate_film_pages.py", "--test"),
    ("flagship recording source map", "scripts/films/build_flagship.py", "--check"),
    ("film slate gate", "scripts/films/slate.py", "--check"),
    ("experiment surface drift", "scripts/generate_try.py", "--check"),
    ("external-consequence system", "scripts/verify_consequence.py"),
    ("worldspace drift", "scripts/generate_worldspace.py", "--check"),
    ("worldspace instrument", "scripts/verify_worldspace.py"),
    ("research index drift", "scripts/generate_research_index.py", "--check"),
    ("distribution invariants", "tests/test_distribution.py"),
    ("distribution provenance and drift", "scripts/distribute.py", "--check"),
    ("repo graph drift", "scripts/repo_graph.py", "--check"),
    ("cadence series integrity", "scripts/cadence.py", "check"),
    ("cadence fixtures", "scripts/cadence.py", "--test"),
    ("cadence publication isolation", "tests/test_cadence_cycle.py"),
    ("scheduled protected-branch publication", "tests/test_repository_update.py"),
    ("public discovery exclusions", "tests/test_public_discovery.py"),
    ("public status failure states and deadline boundaries", "tests/test_public_state.py"),
    ("public status and draft board drift", "scripts/generate_public_state.py", "--check"),
    ("publication hold refusal paths (synthetic fixtures, not reader evidence)", "tests/test_publication_gate.py"),
    ("deployed release identity", "tests/test_deployed_release.py"),
    ("E2 instrument properties and planted violations", "experiments/e2/run/test_instrument.py"),
    ("trial IV drift", "scripts/generate_trial.py", "--check"),
    ("trial IV instrument and pilot freeze", "scripts/verify_trial.py"),
    ("prepared joint reporters", "contrib/test_joint_reporters.py"),
    ("attribution to Cubits11", "scripts/verify_attribution.py"),
    ("attribution fixtures", "scripts/verify_attribution.py", "--test"),
    ("history map: rewritten commits resolve one-to-one", "scripts/history_map.py", "--check"),
)


def validate_manifest(checks: tuple[tuple[str, ...], ...] = CHECKS) -> None:
    """Reject duplicate command entries before a green run can hide one."""
    seen: dict[tuple[str, ...], str] = {}
    duplicates: list[tuple[str, str, tuple[str, ...]]] = []
    for label, *command in checks:
        key = tuple(command)
        if key in seen:
            duplicates.append((seen[key], label, key))
        else:
            seen[key] = label
    if duplicates:
        details = "; ".join(
            f"{first!r} and {second!r}: {' '.join(command)}"
            for first, second, command in duplicates
        )
        raise ValueError("verification manifest contains duplicate commands: " + details)


def run_manifest(cwd: Path = ROOT) -> int:
    try:
        validate_manifest()
    except ValueError as exc:
        print(f"FAIL  {exc}")
        return 1
    for label, *command in CHECKS:
        print(f"check {label}", flush=True)
        completed = subprocess.run([sys.executable, *command], cwd=cwd)
        if completed.returncode == 2:
            # A check that reserves exit 2 is saying "I could not evaluate
            # this". It blocks exactly as firmly as a failure and is never
            # recorded as one: the manifest's own log must not be the place an
            # unknown gets promoted into a finding.
            print(f"UNDETERMINED  {label}: {' '.join(command)} — blocking, "
                  f"but not a finding about the evidence")
            return completed.returncode
        if completed.returncode:
            print(f"FAIL  {label}: {' '.join(command)}")
            return completed.returncode
    print(f"ok    deterministic verification manifest: {len(CHECKS)} unique checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_manifest())
