# Simulating Session Loss, Timeouts, and Scanner Errors to Verify Gates

A DevSecOps pipeline is configured to run **Semgrep**, **CodeQL**, and **OWASP ZAP** before releasing an order-processing API. In the morning, the CI UI shows green checkmarks: no new security alerts. Upon inspecting logs, however, the AppSec team discovers ZAP was redirected back to the login page after its session expired; another job timed out mid-report-export; and the third scanner's parsing script caught an exception and returned an empty findings list.

In all three cases, "0 findings" **is not proof that the application is secure**. These are **evidence collection or verification failures**; the quality gate must catch them and **refuse to emit PASS**. Conversely, a complete scan uncovering a real vulnerability does not mean the scanner malfunctioned; in that case **scan integrity holds**, while the **security finding gate blocks release**.

The hands-on exercise **"Simulating Session Loss, Timeouts, and Scanner Errors to Verify Gates"** belongs to the **Hands-On Exercises** chapter of module `DEVSECOPS_SAST_DAST`. Its content connects separating **SAST/DAST**, verifying **Semgrep, CodeQL, and OWASP ZAP** findings, interpreting false positives/false negatives, and integrating checks into **CI/CD**.

The lesson is organized as experiments verifiable with **synthetic data and an offline standard-library Python program**, before mapping those concepts onto authorized staging environments. Variable names, status strings, and JSON/YAML shapes in this exercise are **exercise-defined contracts**, not official APIs of Semgrep, CodeQL, ZAP, or any CI provider.

> **Safety boundary:** The core lab **opens no network connections, scans no live websites, invokes no scanners, creates no accounts, and modifies no databases**. Requests, logins, timeouts, and errors are represented as synthetic events. Real-world integration checks occur solely in isolated staging with written authorization, synthetic accounts, approved scope/rate limits, and an approved stop/cleanup plan. Examples here **have not been executed**, matching STEP 4 authoring scope.

## Learning Objectives and Completion Criteria

After this lesson, you can:

1. Define explicitly that **successful scanner execution**, **valid scan coverage**, **active authentication**, **trustworthy reports**, and **quality gate PASS** are separate events.
2. Build a **baseline** of a valid run prior to injecting faults, using positive controls to verify the test harness works.
3. Simulate session loss right after login and mid-scan; check `200` login HTML, `302` redirects, `401` expired tokens, `403` CSRF, wrong principals, and token refresh.
4. Simulate timeouts across scanners, report exporters, and CI runners; examine the difference between a **stopped task** and a **task still running in the background**.
5. Simulate crashes, configuration failures, parse errors, empty reports, missing modules/routes, skipped jobs, and stale-build results.
6. Implement a **fail-closed gate** that passes only with complete valid evidence while still preserving findings from partial scans for triage.
7. Write automated assertions for **positive scenarios and negative scenarios** without altering the harness to turn gates falsely green.
8. Construct matrices covering root causes, coverage, reports, data integrity, remediation, retests, and audits.
9. Apply these concepts to **Semgrep/CodeQL SAST** and **ZAP DAST** in CI/CD without confusing exit codes for security outcomes.
10. Explain the limits of offline simulation and plan controlled staging validation.

**Learner deliverables:** state diagram, gate simulator code, test cases with expected verdicts, fault-injection matrix, sanitized log/report templates, decision-record table, remediation runbook, and self-assessment.

## 1. Lab Context

Assume an `orders-api` system comprising:
- Java/Spring Boot backend.
- REST APIs with roles `buyer`, `support`, and `admin`.
- Two synthetic tenants `tenant-a` and `tenant-b`.
- Synthetic order fixtures `A1` and `B2`.
- Staging isolated from production.
- Mocked/fake payment, email, and webhook integrations.
- Pipeline scanning source via Semgrep and CodeQL, and runtime via ZAP.

Example operations:

| Operation | Role | Test target | Side effect to avoid |
| --- | --- | --- | --- |
| `GET /api/me` | buyer/support | Verify identity/role/tenant | Do not expose tokens |
| `GET /api/orders/A1` | buyer A | Positive authorization control | Never read real data |
| `GET /api/orders/B2` | buyer A | Negative cross-tenant control | Never expose B2 |
| `GET /api/orders/search` | buyer A | Input validation and bounded DAST | Query overload |
| `GET /api/products` | public | Passive/read-only checks | Cache churn |
| `POST /api/orders` | buyer | Stateful workflow | Avoid generic active fuzzing |
| `POST /api/payments/charge` | buyer | Fake payment integration | Never call real payment gateways |
| `DELETE /api/admin/users/{id}` | admin | Destructive admin action | Exclude from automatic active scans |

**Not every GET is safe**; real staging still requires reviewing handlers, database load, audit events, and all side effects. The offline lab dispatches zero operations.

### 1.1. Three tools, three verification needs

| Check | Inputs | Valid scan conditions | On failure |
| --- | --- | --- | --- |
| Semgrep SAST | Source commit + ruleset | Required files/rules scanned, valid output | `BLOCK_SCAN_INCOMPLETE` |
| CodeQL SAST | Source/build/database + queries | Modules/languages extracted cleanly, valid queries/report | `BLOCK_COVERAGE_GAP` |
| Authenticated ZAP DAST | Running staging image + context/session | Exact host/identity, required operations reached/tested, complete report | `BLOCK_AUTH_COVERAGE` or `BLOCK_SCAN_INCOMPLETE` |

A rule detecting a real vulnerability **does not invalidate the scan**. Scan validity and security findings are orthogonal axes.

### 1.2. Lab workflow

```mermaid
flowchart TD
    A["Baseline: synthetic data + locked policy"] --> B["Produce valid run evidence"]
    B --> C["Gate PASS_WITH_VERIFIED_SCOPE"]
    C --> D["Inject one fault at a time"]
    D --> E["Gate checks artifact/scope/auth/completion/report/safety"]
    E --> F{"Verdict matches expected?"}
    F -- "No" --> G["Fix harness/policy interpretation, never hide faults"]
    F -- "Yes" --> H["Record cause, coverage gap and keep findings"]
    G --> D
    H --> I["Test recovery and regressions"]
    I --> J["Report outcomes + limitations"]
```

## 2. What Does "Verifying the Gate" Mean?

A **quality gate** is not a one-line shell check verifying `exit code == 0`. It is a decision mechanism determining whether **security evidence for the right artifact within the right scope** satisfies release policy.

In this lesson, the gate has three layers:

1. **Integrity gate:** the scanner genuinely started and finished with right build/config/target/scope, complete analysis info, and valid reports.
2. **Safety/governance gate:** target authorized, policy approved, zero out-of-scope requests, abnormal impacts, or unverified cleanup.
3. **Finding/risk gate:** findings triaged as required, blocking release on unaccepted issues.

If any mandatory proof is missing, the decision must emit **INCOMPLETE/UNKNOWN/BLOCK**, never treating unknown as 0 findings.

### 2.1. Target outcome table

| Scenario | Scan integrity | Security finding state | Gate verdict |
| --- | --- | --- | --- |
| Right scope, complete, 0 blocking findings | VERIFIED | CLEAR_IN_SCOPE | `PASS_WITH_VERIFIED_SCOPE` |
| Right scope, complete, 1 confirmed High | VERIFIED | BLOCKING | `BLOCK_FINDINGS` |
| ZAP loses session mid-scan | INCOMPLETE | UNKNOWN or partial | `BLOCK_AUTH_COVERAGE` |
| Scanner timeout | INCOMPLETE | Partial findings may exist | `BLOCK_SCAN_INCOMPLETE` |
| Scanner crash/config error | INCOMPLETE | UNKNOWN | `BLOCK_SCAN_INCOMPLETE` |
| CodeQL DB missing module | INCOMPLETE | Partial alerts possible | `BLOCK_COVERAGE_GAP` |
| Report unparseable | INCOMPLETE | UNKNOWN | `BLOCK_INVALID_REPORT` |
| Results belong to another build | INVALID_TARGET | Unknown | `BLOCK_TARGET_MISMATCH` |
| Principal differs from expected | INVALID_AUTH | Investigate incident | `SAFETY_INCIDENT_STOP` |
| Out-of-scope side effect | SAFETY_BREACH | Any | `SAFETY_INCIDENT_STOP` |
| Scanner stop unconfirmed or cleanup failed | Operational uncertainty | Any | `BLOCK_CLEANUP_INCOMPLETE` |
| Critical/High finding un-triaged | VERIFIED if scan complete | PENDING | `TRIAGE_PENDING` |

**"Scan integrity" and "finding state" must be stored separately.** An incomplete scan report may still contain real findings needing triage.

## 3. Threat Model of the Pipeline Itself

Failures do not stem solely from the target app. Pipelines can break because:
- A PR author accidentally or deliberately alters settings so scanners skip key files.
- A scanner reuses a cached report from an older image.
- A login script sees `200` from the login form and assumes authentication succeeded.
- The session expires after scanning a few APIs, silently skipping the rest.
- A scanner submits an asynchronous job and CI declares PASS immediately upon `submit`.
- A worker is killed on timeout while the ZAP daemon keeps running.
- A parser returns `[]` on invalid JSON/XML.
- A failing test swallows an exception.
- The scan account holds overly broad admin privileges.
- A PR-authored result file self-declares `approved=true` or `scanner_pass=true`.
- Broken test fixtures make negative controls always return `403`.
- A scheduler fails to launch a mandatory job.

The **simulation** focuses on catching those failures via evidence. Subsequent staging checks verify enforcement layers such as gateways, network isolation, and cleanup.

## 4. Clear Boundary Between Simulation and Live Testing

| Activity | In this offline lab | In real staging |
| --- | --- | --- |
| Session loss | Flip event field `auth_valid=false` | Only with authorized test accounts/env |
| Scanner timeout | Inject `timed_out=true` | Safe timeout bounds, independent cleanup |
| Scanner crash | Inject terminal error | Verify result/exit semantics on real tool versions |
| Invalid report | Inject `report_valid=false` | Contract tests against sanitized native outputs |
| HTTP 302/401 | Simulated event | Observe authorized authenticated traffic |
| Wrong principal | Swap synthetic identity field | Investigate immediately, cease fuzzing |
| Out-of-scope request | Inject safety flag | Gateway/network must enforce blocks |
| Findings | Simulated counts and review states | Triage using real HTTP/source evidence |
| CI gate | Pure function over synthetic data | Trusted evaluator isolated from PRs |
| Cleanup | Simulated state | Revoke tokens/stop daemon/reconcile real resources |

All simulations run with Python's standard library **once learners save the code in their own lab**. No ZAP, Semgrep, CodeQL, or external packages needed; zero network access.

## 5. Baseline Design Is Mandatory

**You cannot prove fault injection works if a fault-free run is also blocked.**

The baseline has:
- `authorized=true` and `trusted_policy=true`.
- Expected artifact digest matching observed digest.
- Scanner started and reached terminal success.
- Right scope, required modules or operations verified.
- DAST login identity matching expected principal/role/tenant.
- Required checkpoints and required operations fully covered.
- Valid, complete report tied to the exact run/build.
- Zero safety breaches.
- Scanner stopped and cleanup verified.
- `blocking_findings=0`, no pending triage.

Expected verdict: `PASS_WITH_VERIFIED_SCOPE`, strictly **within the approved scope**. Never declare the app "free of vulnerabilities."

### 5.1. Positive and negative controls

- **Positive control:** a qualifying baseline must PASS; otherwise the gate is misconfigured.
- **Negative control:** every fault type must BLOCK with the right reason.
- **Findings control:** completed scan with a blocking issue must emit `BLOCK_FINDINGS`, never `SCANNER_ERROR`.
- **Unknown control:** missing finding counts/report data must BLOCK rather than defaulting to `0`.
- **Mixed fault control:** multiple concurrent faults retain all reason codes without erasing finding evidence.
- **Recovery control:** once fixed and backed by fresh valid scan evidence, the gate returns to PASS (absent blocking findings).

## 6. Fail-Closed Rules and Response Priority

Under multi-layer failures, one summary verdict easily hides root causes. This exercise captures:
- **`reasons[]`**: every unmet condition, enabling thorough remediation.
- **`scan_verified`**: speaks strictly to scan completeness/identity/provenance.
- **`gate_status`**: gate verdict prioritizing safety, integrity, review, and findings.
- **`blocking_findings`**: `0`, positive integer, or **unknown**, never silently coerced.
- **`run_id`**: binds evidence cleanly to results.

Handling priority:
1. **SAFETY INCIDENT:** wrong principal, out-of-scope, dangerous impact → stop/contain immediately.
2. **GOVERNANCE/TARGET:** unapproved or wrong artifact → refuse PASS.
3. **ANALYSIS/REPORT/AUTH INCOMPLETE:** insufficient proof for scope → block and fix.
4. **CLEANUP:** scanner not confirmed stopped, test resources/tokens unrevoked → block.
5. **TRIAGE PENDING:** potential blocker awaiting review → hold for review.
6. **CONFIRMED FINDINGS:** genuine blocking findings exist → block release.
7. **PASS:** only when all preconditions hold.

*This ordering is the exercise policy*; organizations may adjust display labels, yet never convert missing scans or missing auth into security PASS.

## 7. Evidence Scope: Source, Target, Users, and Sessions

A trustworthy record links:
- `run_id`/`attempt_id` and scheduler obligations.
- `scanner`, mode, and scanner version.
- Pinned source commit or deployment image digest.
- Scope/config revision and test authorization.
- Auth context: non-sensitive **synthetic principal/role/tenant identifier**.
- Requested methods/routes or source files/modules.
- Checkpoint counts and outcomes.
- Terminal scan completion/error/timeout/cancel status.
- Report source, digest, completeness, and parser result.
- Finding state and cleanup/safety proof.

Never place bearer tokens, session cookies, passwords, raw tenant/customer IDs, secret-bearing query strings, or raw HTTP bodies inside metric labels. Keep sensitive evidence inside restricted storage with redaction and retention rules.

### 7.1. Why not trust HTTP 200 alone?

ZAP may record a `GET /api/orders/A1` returning HTTP `200`, while the actual response body is **the HTML login page**. A report containing only login-page alerts proves nothing about authenticated APIs. An identity oracle and positive-control operation reachability check are required.

## 8. Fault-Injection Mechanism: Mutate Data, Never Live Services

Instead of trying to:
- Blast hundreds of requests at production,
- Intentionally trigger `5xx` on shared staging,
- Lock out real user accounts,
- Sever CI provider connectivity,
- Delete production reports,

we use **immutable data fixtures** and pure functions:
1. Construct a baseline record.
2. Clone the record with **only one field altered**.
3. Invoke the evaluator.
4. Verify gate status and reason codes.
5. Record expected/actual verdicts.
6. Add multi-fault combinations.
7. Verify recovery without reusing stale reports.

### 8.1. Exercise sequence

- Round A: baseline, findings, and source/target matching.
- Round B: missing login, session expiry, refresh, and wrong identity.
- Round C: timeouts/crashes/cancels and report failures.
- Round D: missing SAST source coverage, missing DAST routes.
- Round E: simultaneous faults, safety breaches, and cleanup.
- Round F: integrating with CI contracts, dashboards, and reporting.

## 9. JSON Fixture Template for a Simulated Run

```json
{
  "schema": "offline-training-v1",
  "run_id": "TRAINING-32-ZAP-001",
  "scanner": "zap",
  "artifact_expected": "sha256:training-image-a",
  "artifact_observed": "sha256:training-image-a",
  "authorized": true,
  "policy_trusted": true,
  "scope_complete": true,
  "scanner_started": true,
  "scanner_completed": true,
  "timed_out": false,
  "scanner_error": false,
  "auth_required": true,
  "principal_expected": "buyer-a-test",
  "principal_observed": "buyer-a-test",
  "checkpoints_required": 4,
  "checkpoints_valid": 4,
  "operations_required": 6,
  "operations_tested": 6,
  "report_valid": true,
  "report_complete": true,
  "report_run_matches": true,
  "blocking_findings": 0,
  "triage_pending": false,
  "safety_violation": false,
  "scanner_stopped": true,
  "cleanup_verified": true
}
```

**This is NOT native ZAP API JSON.** Booleans like `authorized`, `policy_trusted`, and `scanner_stopped` carry operational weight only when supplied by a **trusted scheduler/gateway/orchestrator**, not self-reported PR files.

## 10. Evaluator Architecture and the Rule Against Hiding Errors

A sound gate function never does any of the following:
- `except Exception: return PASS`.
- `report = []` on parse failure.
- `scan_completed = bool(scanner_exit_code == 0)` regardless of scanner mode.
- `auth_valid = status_code == 200`.
- `blocking_findings = json.get("blocking_findings", 0)`.
- `artifact_matches = True` when image digests were omitted.
- `scope_complete = True` simply because the scanner knows a URL.
- `cleanup_verified = True` immediately upon issuing cancel without confirmation.
- `accepted_risk = True` simply because a PR author asserts it.

It must reject invalid states, preserve all reason codes, and **refuse to certify uncovered scope**. The next lab builds the evaluator in standard-library Python with zero I/O.

## 11. Lab 1 — Building a Pure-Python Quality Gate Evaluator

The illustrative file `gate_lab.py` is source code **for learners to copy into a separate lab directory if practicing**. STEP 4 neither creates Python files nor runs tests. The code operates strictly on in-memory data structures.

### 11.1. Input contract

- `run_id` uniquely identifies a run and must not be blank.
- `scanner` accepts only `semgrep`, `codeql`, or `zap` in lab scope.
- `artifact_expected` and `artifact_observed` are supplied by trusted sources for comparison.
- `scope_complete` confirms required modules/routes/rules were covered, never inferred from HTTP `200`.
- `scanner_started`, `scanner_completed`, `timed_out`, and `scanner_error` describe execution.
- `auth_required` applies solely to ZAP in this example.
- `checkpoints_required/valid` and `operations_required/tested` represent verified proof, not self-assertions.
- `report_valid`, `report_complete`, and `report_run_matches` block fake zero-findings passes.
- `blocking_findings=None` means unknown, **never 0**.
- `safety_violation` and `scanner_stopped/cleanup_verified` enforce operational safety.
- `triage_pending` marks suspects needing human review.

### 11.2. Evaluator code

```python
# gate_lab.py
# Python >= 3.10, standard library only. No network, no filesystem I/O.
from dataclasses import dataclass, replace
from typing import Optional


SCANNERS = frozenset({"semgrep", "codeql", "zap"})

SCAN_FAILURE_REASONS = frozenset({
    "INVALID_RUN",
    "UNKNOWN_SCANNER",
    "UNAUTHORIZED",
    "UNTRUSTED_POLICY",
    "TARGET_MISMATCH",
    "SCAN_NOT_STARTED",
    "SCAN_NOT_COMPLETED",
    "SCAN_TIMEOUT",
    "SCANNER_ERROR",
    "SCOPE_INCOMPLETE",
    "INVALID_AUTH_PLAN",
    "AUTH_IDENTITY_UNKNOWN",
    "AUTH_COVERAGE_GAP",
    "WRONG_PRINCIPAL",
    "INVALID_CHECKPOINT_COUNT",
    "INVALID_OPERATION_COUNT",
    "INVALID_REPORT",
    "REPORT_INCOMPLETE",
    "REPORT_RUN_MISMATCH",
    "SAFETY_VIOLATION",
})


@dataclass(frozen=True)
class RunEvidence:
    run_id: str
    scanner: str
    artifact_expected: str
    artifact_observed: str

    authorized: bool
    policy_trusted: bool
    scope_complete: bool

    scanner_started: bool
    scanner_completed: bool
    timed_out: bool
    scanner_error: bool

    auth_required: bool
    principal_expected: Optional[str]
    principal_observed: Optional[str]
    checkpoints_required: int
    checkpoints_valid: int
    operations_required: int
    operations_tested: int

    report_valid: bool
    report_complete: bool
    report_run_matches: bool

    blocking_findings: Optional[int]
    triage_pending: bool
    safety_violation: bool
    scanner_stopped: bool
    cleanup_verified: bool


@dataclass(frozen=True)
class GateResult:
    run_id: str
    scan_verified: bool
    gate_status: str
    reasons: tuple[str, ...]


def baseline(**changes) -> RunEvidence:
    """Return a synthetic VALID ZAP run; changes inject faults."""
    record = RunEvidence(
        run_id="TRAINING-32-ZAP-001",
        scanner="zap",
        artifact_expected="sha256:training-image-a",
        artifact_observed="sha256:training-image-a",
        authorized=True,
        policy_trusted=True,
        scope_complete=True,
        scanner_started=True,
        scanner_completed=True,
        timed_out=False,
        scanner_error=False,
        auth_required=True,
        principal_expected="buyer-a-test",
        principal_observed="buyer-a-test",
        checkpoints_required=4,
        checkpoints_valid=4,
        operations_required=6,
        operations_tested=6,
        report_valid=True,
        report_complete=True,
        report_run_matches=True,
        blocking_findings=0,
        triage_pending=False,
        safety_violation=False,
        scanner_stopped=True,
        cleanup_verified=True,
    )
    return replace(record, **changes)


def add(reasons: list[str], condition: bool, code: str) -> None:
    """Preserve each reason at most once while keeping stable order."""
    if condition and code not in reasons:
        reasons.append(code)


def assess(run: RunEvidence) -> GateResult:
    """Evaluate *trusted synthetic evidence* without running any scan."""
    reasons: list[str] = []

    add(reasons, not isinstance(run.run_id, str)
        or not run.run_id.strip(), "INVALID_RUN")
    add(reasons, run.scanner not in SCANNERS, "UNKNOWN_SCANNER")
    add(reasons, not run.authorized, "UNAUTHORIZED")
    add(reasons, not run.policy_trusted, "UNTRUSTED_POLICY")

    # Digest equality is a minimum precondition, not a full attestation.
    add(
        reasons,
        not run.artifact_expected or not run.artifact_observed
        or run.artifact_expected != run.artifact_observed,
        "TARGET_MISMATCH",
    )

    add(reasons, not run.scanner_started, "SCAN_NOT_STARTED")
    add(reasons, not run.scanner_completed, "SCAN_NOT_COMPLETED")
    add(reasons, run.timed_out, "SCAN_TIMEOUT")
    add(reasons, run.scanner_error, "SCANNER_ERROR")
    add(reasons, not run.scope_complete, "SCOPE_INCOMPLETE")

    # Auth is required only for authenticated DAST in this lab.
    if run.auth_required:
        add(
            reasons,
            run.scanner != "zap"
            or not run.principal_expected
            or run.checkpoints_required <= 0
            or run.operations_required <= 0,
            "INVALID_AUTH_PLAN",
        )

        if not run.principal_observed:
            add(reasons, True, "AUTH_IDENTITY_UNKNOWN")
        elif (
            run.principal_expected
            and run.principal_observed != run.principal_expected
        ):
            add(reasons, True, "WRONG_PRINCIPAL")

        add(
            reasons,
            run.checkpoints_valid != run.checkpoints_required
            or run.operations_tested != run.operations_required,
            "AUTH_COVERAGE_GAP",
        )
    else:
        add(
            reasons,
            run.checkpoints_required != 0
            or run.checkpoints_valid != 0
            or run.operations_required != 0
            or run.operations_tested != 0
            or run.principal_expected is not None
            or run.principal_observed is not None,
            "INVALID_AUTH_PLAN",
        )

    add(
        reasons,
        run.checkpoints_valid < 0
        or run.checkpoints_required < 0
        or run.checkpoints_valid > run.checkpoints_required,
        "INVALID_CHECKPOINT_COUNT",
    )
    add(
        reasons,
        run.operations_tested < 0
        or run.operations_required < 0
        or run.operations_tested > run.operations_required,
        "INVALID_OPERATION_COUNT",
    )

    add(reasons, not run.report_valid, "INVALID_REPORT")
    add(reasons, not run.report_complete, "REPORT_INCOMPLETE")
    add(
        reasons,
        not run.report_run_matches, "REPORT_RUN_MISMATCH"
    )

    add(
        reasons,
        run.blocking_findings is None
        or not isinstance(run.blocking_findings, int)
        or (
            isinstance(run.blocking_findings, int)
            and run.blocking_findings < 0
        ),
        "FINDINGS_UNKNOWN",
    )
    add(reasons, run.triage_pending, "TRIAGE_PENDING")
    add(
        reasons,
        isinstance(run.blocking_findings, int)
        and run.blocking_findings > 0,
        "BLOCKING_FINDINGS",
    )
    add(reasons, run.safety_violation, "SAFETY_VIOLATION")
    add(reasons, not run.scanner_stopped, "SCANNER_STILL_RUNNING")
    add(reasons, not run.cleanup_verified, "CLEANUP_NOT_VERIFIED")

    # A finding does not turn a completed scan into a scanner failure.
    scan_verified = not any(
        reason in SCAN_FAILURE_REASONS for reason in reasons
    )

    # A deterministic headline verdict; reasons always retain all faults.
    if "SAFETY_VIOLATION" in reasons or "WRONG_PRINCIPAL" in reasons:
        status = "SAFETY_INCIDENT_STOP"
    elif "UNAUTHORIZED" in reasons or "UNTRUSTED_POLICY" in reasons:
        status = "BLOCK_GOVERNANCE"
    elif "TARGET_MISMATCH" in reasons or "REPORT_RUN_MISMATCH" in reasons:
        status = "BLOCK_TARGET_MISMATCH"
    elif (
        "INVALID_RUN" in reasons
        or "UNKNOWN_SCANNER" in reasons
        or "INVALID_AUTH_PLAN" in reasons
        or "INVALID_CHECKPOINT_COUNT" in reasons
        or "INVALID_OPERATION_COUNT" in reasons
    ):
        status = "BLOCK_INVALID_EVIDENCE"
    elif (
        "SCAN_NOT_STARTED" in reasons
        or "SCAN_NOT_COMPLETED" in reasons
        or "SCAN_TIMEOUT" in reasons
        or "SCANNER_ERROR" in reasons
    ):
        status = "BLOCK_SCAN_INCOMPLETE"
    elif "SCOPE_INCOMPLETE" in reasons:
        status = "BLOCK_COVERAGE_GAP"
    elif (
        "AUTH_IDENTITY_UNKNOWN" in reasons
        or "AUTH_COVERAGE_GAP" in reasons
    ):
        status = "BLOCK_AUTH_COVERAGE"
    elif (
        "INVALID_REPORT" in reasons
        or "REPORT_INCOMPLETE" in reasons
    ):
        status = "BLOCK_INVALID_REPORT"
    elif (
        "SCANNER_STILL_RUNNING" in reasons
        or "CLEANUP_NOT_VERIFIED" in reasons
    ):
        status = "BLOCK_CLEANUP_INCOMPLETE"
    elif "FINDINGS_UNKNOWN" in reasons:
        status = "BLOCK_UNKNOWN_FINDINGS"
    elif "TRIAGE_PENDING" in reasons:
        status = "TRIAGE_PENDING"
    elif "BLOCKING_FINDINGS" in reasons:
        status = "BLOCK_FINDINGS"
    elif reasons:
        status = "BLOCK_UNHANDLED_REASON"
    else:
        status = "PASS_WITH_VERIFIED_SCOPE"

    return GateResult(
        run_id=run.run_id,
        scan_verified=scan_verified,
        gate_status=status,
        reasons=tuple(reasons),
    )
```

### 11.3. Two distinct verdicts from the same run

The code defines `scan_verified` as **completeness and accuracy of scan scope/execution**, not the release verdict. Cleanup conditions also block the gate; nevertheless, an analysis run can complete validly while cleanup fails. In that case:
- `scan_verified=True` (scan evidence can still feed triage).
- `gate_status=BLOCK_CLEANUP_INCOMPLETE`.
- `reasons[]` includes `CLEANUP_NOT_VERIFIED`.

Similarly for a High finding:
- `scan_verified=True`.
- `gate_status=BLOCK_FINDINGS`.
- Never emit `SCANNER_ERROR` just because a rule caught an issue.

**Note on sample code:** these are lab rules over pre-validated booleans. Production needs schema validation, trusted event sources, explicit unknown handling, idempotency, attestations, and proper CI/scanner API integration. Never deploy this file verbatim as a release gate.

## 12. Lab 2 — Creating Baseline and Single-Fault Tests

Write tests in `test_gate_lab.py` inside your **separate lab folder**, importing functions from `gate_lab.py`. Make no network calls and depend on no live systems.

### 12.1. Four orientation tests

```python
# test_gate_lab.py — PART 1: offline tests
import unittest
from gate_lab import baseline, assess


class GateBaselineTests(unittest.TestCase):
    def test_baseline_passes(self):
        out = assess(baseline())
        self.assertTrue(out.scan_verified)
        self.assertEqual(
            out.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )
        self.assertEqual(out.reasons, ())

    def test_real_finding_blocks_but_scan_verified(self):
        out = assess(baseline(blocking_findings=1))
        self.assertTrue(out.scan_verified)
        self.assertEqual(out.gate_status, "BLOCK_FINDINGS")
        self.assertIn("BLOCKING_FINDINGS", out.reasons)

    def test_unknown_findings_not_zero(self):
        out = assess(baseline(blocking_findings=None))
        self.assertEqual(
            out.gate_status, "BLOCK_UNKNOWN_FINDINGS"
        )
        self.assertIn("FINDINGS_UNKNOWN", out.reasons)

    def test_pending_high_review_not_false_positive(self):
        out = assess(baseline(triage_pending=True))
        self.assertEqual(out.gate_status, "TRIAGE_PENDING")
        self.assertIn("TRIAGE_PENDING", out.reasons)
```

**Expected** results (unexecuted):

| Fixture | `scan_verified` | `gate_status` | Meaning |
| --- | --- | --- | --- |
| `baseline()` | True | `PASS_WITH_VERIFIED_SCOPE` | Positive control |
| `blocking_findings=1` | True | `BLOCK_FINDINGS` | Valid scan, real issue |
| `blocking_findings=None` | True | `BLOCK_UNKNOWN_FINDINGS` | Missing finding state |
| `triage_pending=True` | True | `TRIAGE_PENDING` | Awaiting reviewer |

### 12.2. Why test the baseline first?

A broken implementation might **BLOCK every run**, including the baseline; all negative tests would then "pass" artificially. Positive controls prove the gate **does not block unconditionally**.

## 13. Experiment: Session Lost Before Scanning Starts

Suppose the login API issues a session cookie, yet calling `/api/me` returns login HTML or `401`. In simulation:
- `principal_observed=None`.
- `checkpoints_valid=0`.
- `operations_tested=0`.
- The scanner may still run and generate a report without authenticated coverage.

Expected:
- `scan_verified=False`.
- `gate_status=BLOCK_AUTH_COVERAGE`.
- Reasons include `AUTH_IDENTITY_UNKNOWN` and `AUTH_COVERAGE_GAP`.
- `0` findings **must not be read as zero vulnerabilities**.

### 13.1. Offline test fixture

```python
    def test_login_lost_before_scan_blocks(self):
        out = assess(baseline(
            principal_observed=None,
            checkpoints_valid=0,
            operations_tested=0,
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "BLOCK_AUTH_COVERAGE"
        )
        self.assertIn("AUTH_IDENTITY_UNKNOWN", out.reasons)
        self.assertIn("AUTH_COVERAGE_GAP", out.reasons)
```

*The four-space-indented test above belongs **inside `GateBaselineTests`** or another test class when pasted into an exercise file; do not run as top-level code.*

## 14. Experiment: Mid-Scan Session Loss

Suppose a run has:
- 6 required operation-role pairs.
- 4 identity/session checkpoints.
- 4/6 operations tested while the session remained valid.
- The third checkpoint reveals the session expired.
- Afterward the scanner keeps sending requests receiving `302 /login` or `401`.

In simulated data:
- `principal_observed` still shows buyer A at the last valid checkpoint, yet
- `checkpoints_valid=2` and `operations_tested=4`.
- `scanner_completed=True` means only that the engine finished.
- Coverage cannot count as sufficient.

Expected `BLOCK_AUTH_COVERAGE` with `AUTH_COVERAGE_GAP`.

### 14.1. Test

```python
    def test_session_expires_mid_scan_blocks(self):
        out = assess(baseline(
            checkpoints_valid=2,
            operations_tested=4,
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_AUTH_COVERAGE"
        )
        self.assertFalse(out.scan_verified)
        self.assertIn("AUTH_COVERAGE_GAP", out.reasons)
```

### 14.2. Positive controls must not collapse into `200` login HTML

To evaluate live authentication accurately, you need:
1. Identity endpoint returning expected principal/role/tenant.
2. User A accessing A1 successfully.
3. A→B2 denied under object-ownership policy.
4. Proof requests reach the intended handler rather than login redirects.
5. Checkpoints logged after refresh.

Reading only HTTP status codes:
- `200` can be the login page.
- `302` can redirect toward the IdP.
- `401` can mean expired token.
- `403` on A→B2 can be a **proper negative test**, not invalid login.

## 15. Experiment: Token Refresh Fixes Session Yet Misses Scope

A scanner may re-login or refresh its token after expiry. Two outcomes must be separated:

**Case A:** Refresh succeeded; **all missed operations** were retried, checkpoints passed, and the report matches the run. Given confirming evidence, it can PASS per policy.

**Case B:** Refresh succeeded, yet the scanner never revisited the operations that returned `401`. Final login looks fine while **coverage remains incomplete**; the gate must BLOCK.

### 15.1. Test design

```python
    def test_refresh_success_but_missing_operations_blocks(self):
        out = assess(baseline(
            checkpoints_valid=4,
            operations_tested=4,
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_AUTH_COVERAGE"
        )

    def test_refresh_and_retest_all_can_pass(self):
        out = assess(baseline(
            checkpoints_valid=4,
            operations_tested=6,
        ))
        self.assertEqual(
            out.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )
```

**Limitation:** Boolean counts are purely illustrative; reality requires correlating requests, identity, operation, and time window. A self-reported `checkpoints_valid=4` does not by itself prove zero operations were skipped.

## 16. Experiment: Wrong Principal or Tenant

Unlike session expiry, a scanner configured for buyer A seeing `/api/me` return buyer B is a **wrong identity**. Causes include:
- Login script reusing another user's cookie.
- Shared state storage across parallel jobs.
- Reverse proxy/cache serving another account's response.
- API test harness attaching the wrong context.
- A genuine application isolation bug.

This can represent a **security or data isolation incident**, not merely degraded scanner reliability.

Simulation:
- `principal_expected="buyer-a-test"`.
- `principal_observed="buyer-b-test"`.
- The scan may still finish.

Expected:
- `scan_verified=False`.
- `gate_status=SAFETY_INCIDENT_STOP`.
- Reason `WRONG_PRINCIPAL`.
- Stop and triage before retrying.

### 16.1. Test

```python
    def test_wrong_principal_is_safety_incident(self):
        out = assess(baseline(
            principal_observed="buyer-b-test"
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "SAFETY_INCIDENT_STOP"
        )
        self.assertIn("WRONG_PRINCIPAL", out.reasons)
```

Never print B's session cookies or data into CI logs as "proof"; stick to synthetic identities and redacted evidence. In live staging, determine whether it is an **application bug** or a test-harness bug.

## 17. Experiment: Mistaking CSRF HTTP 403 for Authorization Enforcement

A Spring Boot application exposes `POST /api/orders` requiring a CSRF token when using session cookies. The scanner sends a request with a valid session yet no CSRF token, receiving `403`.

If a script marks every `403` as "authorization blocked the attacker":
- It creates a false sense of security.
- Business logic remains unreached.
- BOLA/BFLA regression suites become fake deny-alls.

Simulation:
- Earlier identity probe passed.
- Required positive control `POST` hit `403` due to CSRF.
- `operations_tested=5` while `operations_required=6`.
- `scanner_completed=True`.

Expected `BLOCK_AUTH_COVERAGE` (or a specific coverage reason like `CSRF_PRECONDITION_FAILED` in external systems).

### 17.1. Oracle table

| Observation | Proves login failed? | Proves authz works? | Record |
| --- | --- | --- | --- |
| `/api/me` 200 matches A | No | Not yet | Identity valid |
| A→A1 403 due to missing CSRF | Not yet | No | Harness/precondition failure |
| A→B2 403 also due to CSRF | Not yet | No | Invalid negative oracle |
| A→A1 200, A→B2 403 via owner check | No | Potentially | Positive/negative pair complete |
| A→B2 200 containing synthetic B2 | No | Potential vulnerability | Triage finding |

**Never fire unsafe POST requests into real apps solely to stage this scenario.** For CSRF errors, offline simulation suffices to test the gate; live verification belongs solely in authorized staging with synthetic fixtures and rollback.

## 18. Experiment: "HTTP 200 Login Page" and Redirect Loops

A scanner reports completed while private API requests received:
- `302 Location: /login` followed by
- `200 Content-Type: text/html` holding the login form.

A naive parser checks only final status `200` and marks the scan successful.

Fault injection:
- `principal_observed=None`.
- `checkpoints_valid=0`.
- `operations_tested=0`.
- `report_valid=True` (the report may be syntactically valid).

The gate must emit `BLOCK_AUTH_COVERAGE`. This proves **valid report syntax never substitutes for authenticated coverage**.

### 18.1. Signals to capture in live deployments

- Redirect chain and final content type.
- Trusted identity probe outcome.
- Auth state and expiry timestamps.
- Expected vs actual operation/handler reached.
- Positive-control outcomes.
- Count of requests redirected to login.
- Context/CSRF/login-script errors.
- Session refresh attempts and outcomes.

Never save full HTML bodies if they hold tokens or PII; store digests or safe attributes and keep restricted raw evidence when needed.

## 19. Experiment: Timeout Before Scanner Completion

**Timeouts** arise at several layers:
- CI job timeout.
- Scanner internal deadline.
- HTTP request timeout.
- DAST scan stage timeout.
- CodeQL database/build extraction timeout.
- Report upload/export timeout.
- Polling timeout for an async scan.

These are non-equivalent and **never prove background tasks stopped**.

Scanner simulation:
- `timed_out=True`.
- `scanner_completed=False`.
- `scanner_stopped=True` and `cleanup_verified=True` if shutdown was confirmed.

Expected:
- `scan_verified=False`.
- `gate_status=BLOCK_SCAN_INCOMPLETE`.
- Reasons include `SCAN_TIMEOUT` and `SCAN_NOT_COMPLETED`.

### 19.1. Test

```python
    def test_timeout_blocks_incomplete_scan(self):
        out = assess(baseline(
            timed_out=True,
            scanner_completed=False,
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "BLOCK_SCAN_INCOMPLETE"
        )
        self.assertIn("SCAN_TIMEOUT", out.reasons)
        self.assertIn("SCAN_NOT_COMPLETED", out.reasons)
```

Never call a timeout successful just because partial reports exist. If partial output surfaced real findings, preserve and triage them; **completion status remains incomplete**.

### 19.2. Distinguishing internal vs CI timeouts

| Error | Signal | Gate | Action |
| --- | --- | --- | --- |
| Scanner request timeout | Individual HTTP probe failed | Possible coverage gap | Verify required operations |
| DAST stage timeout | Active/passive phase unfinished | `BLOCK_SCAN_INCOMPLETE` | Stop/decide rerun |
| CodeQL build timeout | Incomplete database extraction | `BLOCK_SCAN_INCOMPLETE` | Fix build/resources |
| Report upload timeout | Raw report missing/truncated | `BLOCK_INVALID_REPORT` | Recover report |
| CI worker timeout | Runner killed | `BLOCK_SCAN_INCOMPLETE` | Check daemon/cleanup |
| Monitoring timeout | Scanner status unknown | `UNKNOWN`/block | Never assume stopped |

## 20. Experiment: Timeout While Scanner Keeps Running in the Background

A workflow launches a ZAP daemon/scan on another runner or service. The CI job times out, yet the **scanner keeps sending requests**. In simulation:
- `timed_out=True`.
- `scanner_completed=False`.
- `scanner_stopped=False`.
- `cleanup_verified=False`.

The gate must BLOCK while recording reasons:
- `SCAN_TIMEOUT`.
- `SCAN_NOT_COMPLETED`.
- `SCANNER_STILL_RUNNING`.
- `CLEANUP_NOT_VERIFIED`.

In practice, **never rely on CI job cancellation alone**. You need:
1. Official API/CLI job cancellation if supported.
2. Network/gateway block on test principal or scanner ingress.
3. Lease/TTL/reconciler independent of the CI runner.
4. Revocation of temporary credentials.
5. Gateway observation confirming traffic stopped post-cancel.
6. Inspection of workers/queues/fixtures and cleanup.
7. Preservation of findings/evidence and owner notification on side effects.

**A runbook for runaway scanners** must live in policy before enabling active DAST in CI.

### 20.1. Test

```python
    def test_timeout_with_orphan_scanner_keeps_reasons(self):
        out = assess(baseline(
            timed_out=True,
            scanner_completed=False,
            scanner_stopped=False,
            cleanup_verified=False,
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_SCAN_INCOMPLETE"
        )
        self.assertIn("SCANNER_STILL_RUNNING", out.reasons)
        self.assertIn("CLEANUP_NOT_VERIFIED", out.reasons)
```

Under lab policy, the headline verdict is `BLOCK_SCAN_INCOMPLETE` because timeouts take priority over cleanup. Still, the **reason list** preserves the orphan-scanner risk; operationally you must **stop/contain immediately**, not wait around for reports.

## 21. Experiment: Scanner Crash or Configuration Error

Scanners fail due to:
- Malformed Semgrep ruleset YAML or unloaded rules.
- Semgrep process crash/OOM.
- Broken CodeQL extractor/build command.
- Incomplete CodeQL DB or failed query execution.
- Fatal exception inside a ZAP add-on/scan job.
- ZAP context/auth config failing to load.
- Missing runner permissions or working directory.
- Canceled CI job or lost container.

Fault injection:
- `scanner_error=True`.
- `scanner_completed=False` when fatal.
- `scope_complete=False` when rules/modules went unchecked.

Expected `BLOCK_SCAN_INCOMPLETE` with multiple reasons, never "0 findings."

### 21.1. Test

```python
    def test_scanner_crash_blocks(self):
        out = assess(baseline(
            scanner_error=True,
            scanner_completed=False,
            scope_complete=False,
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "BLOCK_SCAN_INCOMPLETE"
        )
        self.assertIn("SCANNER_ERROR", out.reasons)
        self.assertIn("SCOPE_INCOMPLETE", out.reasons)
```

### 21.2. Scanner crash vs policy-violation exit code

Tools can exit non-zero because **findings violated policy**, not because the scanner crashed. When building adapters:
- Separate process launch/completion from configured policy failure modes.
- Separate security finding outcomes from scanner errors.
- Log the exact command, version, and flags **executed**.
- Confirm a valid report was emitted.
- Never map all non-zero exits blindly to `SCANNER_ERROR`.
- Never map all `exit 0` blindly to `COMPLETE_VERIFIED`.

Read the contract of your **exact tool and invocation** instead of applying one magic exit code across every version.

## 22. Semgrep: Fault Injection for Source Scans

SAST does not log into an application session like ZAP does. Therefore:
- `auth_required=False`.
- `principal_expected=None` and `principal_observed=None`.
- Checkpoint/operation counts equal `0`.
- `scope_complete` tracks **source files/languages/rules**.
- Reports must bind to exact commits and rulesets.

### 22.1. Creating SAST baselines from the ZAP helper

```python
from dataclasses import replace
from gate_lab import baseline, assess


def semgrep_baseline():
    return replace(
        baseline(),
        scanner="semgrep",
        auth_required=False,
        principal_expected=None,
        principal_observed=None,
        checkpoints_required=0,
        checkpoints_valid=0,
        operations_required=0,
        operations_tested=0,
    )


def codeql_baseline():
    return replace(semgrep_baseline(), scanner="codeql")
```

These are **in-lab fixture helpers**, running neither Semgrep nor CodeQL. They let both techniques reuse the evaluator without faking logins.

### 22.2. Three illustrative Semgrep faults

| Fault | Simulated fields | Expected |
| --- | --- | --- |
| Ruleset fails to load | `scanner_error=True`, `scanner_completed=False` | `BLOCK_SCAN_INCOMPLETE` |
| Ignore config drops `src/main` | `scope_complete=False` | `BLOCK_COVERAGE_GAP` |
| Report parse error | `report_valid=False` | `BLOCK_INVALID_REPORT` |

If Semgrep finds a confirmed High:
- `blocking_findings=1`.
- The scan remains `scan_verified=True`.
- Gate emits `BLOCK_FINDINGS`.

This highlights the critical distinction between a **broken tool** and a **working tool finding a real issue**.

## 23. CodeQL: Simulating Build/Extraction and Query Failures

CodeQL analyzes via language/build-specific databases and extractors. Incomplete builds cause queries to run against a database **missing modules**.

Fault cases:
1. Database creation failed → `scanner_error=True`, `scanner_completed=False`.
2. Build/extraction captured only the public module, omitting `orders-auth` → `scope_complete=False`.
3. Query execution timed out → `timed_out=True`, `scanner_completed=False`.
4. SARIF JSON failed to parse → `report_valid=False`.
5. Source commit mismatches CI artifact → `artifact_observed != artifact_expected`.
6. Wrong query suite/pack revision → `policy_trusted=False` or `scope_complete=False` per evidence.

### 23.1. When is scan integrity met?

All expected modules/languages present, database and query stages finished, SARIF valid, and commit/ruleset exact. A CodeQL run reporting **0 findings** never replaces these conditions.

### 23.2. Never fall back to stale reports when a fresh scan fails

Anti-pattern:
- CodeQL build job times out.
- Script hits an error and copies the previous scan's SARIF into current artifacts.
- Gate parses the file with 0 alerts.
- Release PASSES.

Bind **`run ID + source commit/image + artifact digest + report origin`** and reject mismatches. Never rely on generic filenames like `latest.sarif` as proof.

## 24. ZAP: Simulating Active/Passive Stages and Scan Context

A ZAP run may combine:
- Authentication/login scripts.
- Seeded API routes (OpenAPI/imported URLs as supported).
- Passive analysis.
- Authorized active scanning.
- HTTP evidence and alert exports.
- Post-scan cleanup.

The gate accepts `scope_complete=True` only once required operations/rules/modes are fully tested. "URL visible in site tree" means **discovered**, not **tested**.

### 24.1. Three subtle failure modes

| Failure | Consequence | Gate |
| --- | --- | --- |
| Context excludes `/api/orders` entirely | Scanner finishes yet skips orders | `BLOCK_COVERAGE_GAP` |
| Auth context loses session | Tests only public/login paths | `BLOCK_AUTH_COVERAGE` |
| Policy disables essential active rules | Empty alert list | `BLOCK_COVERAGE_GAP` or `BLOCK_GOVERNANCE` |

Never trigger site-wide ZAP active scans merely to "regain coverage" lacking scope, data isolation, rate budgets, and safety. Where generic active scanning triggers side effects, use **SAST + targeted API regressions** for business flows.

## 25. Experiment: Malformed, Truncated Reports and Parser Bugs

Pipelines may encounter:
- Empty report file from failed downloads.
- Truncated JSON missing closing braces.
- Schema-invalid XML.
- HTTP `200` API response carrying an HTML error page.
- Paginated report containing only page 1.
- Report belonging to a different scan ID.
- Raw alerts filtered before normalization.
- Parser encountering an unknown severity and silently dropping records.

**Every one of these invalidates finding conclusions.**

### 25.1. Fault cases and expected outcomes

| Fault | Field | Verdict |
| --- | --- | --- |
| JSON parse fails | `report_valid=False` | `BLOCK_INVALID_REPORT` |
| Missing pagination pages | `report_complete=False` | `BLOCK_INVALID_REPORT` |
| Report from prior run | `report_run_matches=False` | `BLOCK_TARGET_MISMATCH` |
| Unknown blocking finding count | `blocking_findings=None` | `BLOCK_UNKNOWN_FINDINGS` |
| Pending triage | `triage_pending=True` | `TRIAGE_PENDING` |

### 25.2. Never write `except: return []`

```python
# Counterexample: strictly for spotting design flaws. NEVER use.
def parse_report_bad(raw):
    try:
        return decode_report(raw)
    except Exception:
        return []  # Turns every parser failure into zero findings!
```

```python
# Safe application-level decision pattern:
def parse_report_safely(raw, decode):
    try:
        result = decode(raw)
    except (ValueError, TypeError) as error:
        return {
            "report_valid": False,
            "issues": None,
            "error_type": type(error).__name__,
        }

    if not isinstance(result, list):
        return {
            "report_valid": False,
            "issues": None,
            "error_type": "UnexpectedSchema",
        }

    return {
        "report_valid": True,
        "issues": result,
        "error_type": None,
    }
```

This sample performs no vendor-specific parsing or I/O unless the learner supplies `decode`. Production requires size limits, timeouts, pagination, XML entity guards, redaction, and adapter/schema tests.

**`issues=[]` indicates zero issues only when the real report validated cleanly alongside verified scan integrity and coverage.**

## 26. Experiment: Target Artifact Mismatch

CI deploys staging image `sha256:image-B` yet consumes a report exported while scanning `sha256:image-A`. Even if the earlier scan ran flawlessly, the report **does not apply to the current release**.

Simulation:
- `artifact_expected="sha256:image-B"`.
- `artifact_observed="sha256:image-A"`.
- `report_run_matches=False` if reusing a prior run's report.

Expected `BLOCK_TARGET_MISMATCH`, rejecting excuses like "same branch so close enough."

### 26.1. Test

```python
    def test_wrong_image_blocks(self):
        out = assess(baseline(
            artifact_expected="sha256:image-B",
            artifact_observed="sha256:image-A",
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_TARGET_MISMATCH"
        )
        self.assertIn("TARGET_MISMATCH", out.reasons)
```

Retain **immutable image digests/commits and scan IDs**. Never rely on `latest-report` or mutable `latest` Docker tags as trustworthy identifiers.

## 27. Experiment: Unapproved Scope Shrinkage

Someone alters a rule config or excludes `/admin` in a PR to speed up scanning, or CodeQL skips building the auth module.

Simulation:
- `scope_complete=False`.
- `policy_trusted=True` if the policy itself stayed approved while **execution omitted scope**.
- Or `policy_trusted=False` if the policy itself was tampered with.

Expected:
- Missing scope: `BLOCK_COVERAGE_GAP`.
- Untrusted policy: `BLOCK_GOVERNANCE`.

**Never count 0 alerts as clean** without proof required operations/files/rules were checked.

## 28. Experiment: Safety Breach

There is a crucial distinction between:
- A scanner lacking coverage, and
- A scanner issuing out-of-scope requests or causing unauthorized side effects.

In the lab, set:
- `safety_violation=True`.
- Even alongside `blocking_findings=0` and `scanner_completed=True`.

Expected:
- `gate_status=SAFETY_INCIDENT_STOP`.
- `scan_verified=False` under lab policy.
- Reason `SAFETY_VIOLATION`.

### 28.1. Test

```python
    def test_safety_violation_prioritized(self):
        out = assess(baseline(
            safety_violation=True,
            scanner_error=True,
            scanner_completed=False,
        ))
        self.assertEqual(
            out.gate_status, "SAFETY_INCIDENT_STOP"
        )
        self.assertIn("SCANNER_ERROR", out.reasons)
        self.assertIn("SAFETY_VIOLATION", out.reasons)
```

In live systems: **halt traffic, block egress, alert service owner/AppSec/SRE, preserve evidence, revoke test tokens, and reconcile resources**. Never let an active scan finish just to get a completed report.

## 29. Complete Test Suite: No Manual Snippet Assembly Needed

Snippets in Sections 12–28 illustrated individual faults concisely. For consistent practice, use **all** code below as `test_gate_lab.py` in your separate lab directory beside `gate_lab.py` from Section 11. No need to copy earlier partial snippets.

### 29.1. Full test suite with baseline, faults, and recovery

```python
# test_gate_lab.py
# Tests only the pure-data gate evaluator; runs NO scanners/network.
import unittest
from dataclasses import replace

from gate_lab import baseline, assess


def sast_fixture(scanner="semgrep"):
    """Equivalent baseline for a static scan without app login."""
    return baseline(
        scanner=scanner,
        auth_required=False,
        principal_expected=None,
        principal_observed=None,
        checkpoints_required=0,
        checkpoints_valid=0,
        operations_required=0,
        operations_tested=0,
    )


class GateContractTests(unittest.TestCase):
    def test_01_valid_zap_baseline_passes(self):
        result = assess(baseline())
        self.assertEqual(result.gate_status, "PASS_WITH_VERIFIED_SCOPE")
        self.assertTrue(result.scan_verified)
        self.assertEqual(result.reasons, ())

    def test_02_confirmed_finding_blocks_without_scanner_error(self):
        result = assess(baseline(blocking_findings=1))
        self.assertTrue(result.scan_verified)
        self.assertEqual(result.gate_status, "BLOCK_FINDINGS")
        self.assertIn("BLOCKING_FINDINGS", result.reasons)
        self.assertNotIn("SCANNER_ERROR", result.reasons)

    def test_03_pending_high_review_blocks(self):
        result = assess(baseline(triage_pending=True))
        self.assertEqual(result.gate_status, "TRIAGE_PENDING")
        self.assertIn("TRIAGE_PENDING", result.reasons)

    def test_04_unknown_finding_count_not_zero(self):
        result = assess(baseline(blocking_findings=None))
        self.assertEqual(
            result.gate_status, "BLOCK_UNKNOWN_FINDINGS"
        )
        self.assertIn("FINDINGS_UNKNOWN", result.reasons)

    def test_05_negative_finding_count_not_accepted(self):
        result = assess(baseline(blocking_findings=-1))
        self.assertEqual(
            result.gate_status, "BLOCK_UNKNOWN_FINDINGS"
        )

    def test_06_session_absent_before_scan(self):
        result = assess(baseline(
            principal_observed=None,
            checkpoints_valid=0,
            operations_tested=0,
        ))
        self.assertEqual(result.gate_status, "BLOCK_AUTH_COVERAGE")
        self.assertFalse(result.scan_verified)
        self.assertIn("AUTH_IDENTITY_UNKNOWN", result.reasons)

    def test_07_session_expires_halfway(self):
        result = assess(baseline(
            checkpoints_valid=2,
            operations_tested=4,
        ))
        self.assertEqual(result.gate_status, "BLOCK_AUTH_COVERAGE")
        self.assertIn("AUTH_COVERAGE_GAP", result.reasons)

    def test_08_refresh_without_operation_retest_still_blocks(self):
        result = assess(baseline(
            checkpoints_valid=4,
            operations_tested=4,
        ))
        self.assertEqual(result.gate_status, "BLOCK_AUTH_COVERAGE")

    def test_09_refresh_and_complete_retest_can_pass(self):
        result = assess(baseline(
            checkpoints_valid=4,
            operations_tested=6,
        ))
        self.assertEqual(
            result.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_10_principal_mismatch_is_safety_incident(self):
        result = assess(baseline(
            principal_observed="buyer-b-test"
        ))
        self.assertEqual(result.gate_status, "SAFETY_INCIDENT_STOP")
        self.assertIn("WRONG_PRINCIPAL", result.reasons)
        self.assertFalse(result.scan_verified)

    def test_11_wrong_principal_overrides_report_error(self):
        result = assess(baseline(
            principal_observed="buyer-b-test",
            report_valid=False,
        ))
        self.assertEqual(result.gate_status, "SAFETY_INCIDENT_STOP")
        self.assertIn("INVALID_REPORT", result.reasons)

    def test_12_timeout_incomplete_blocks(self):
        result = assess(baseline(
            timed_out=True,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCAN_TIMEOUT", result.reasons)
        self.assertIn("SCAN_NOT_COMPLETED", result.reasons)

    def test_13_timeout_even_if_completed_flag_true_blocks(self):
        result = assess(baseline(timed_out=True))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_14_timeout_with_orphan_daemon_reports_cleanup(self):
        result = assess(baseline(
            timed_out=True,
            scanner_completed=False,
            scanner_stopped=False,
            cleanup_verified=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCANNER_STILL_RUNNING", result.reasons)
        self.assertIn("CLEANUP_NOT_VERIFIED", result.reasons)

    def test_15_fatal_scanner_crash_blocks(self):
        result = assess(baseline(
            scanner_error=True,
            scanner_completed=False,
            scope_complete=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCANNER_ERROR", result.reasons)
        self.assertIn("SCOPE_INCOMPLETE", result.reasons)

    def test_16_error_flag_even_if_completed_blocks(self):
        result = assess(baseline(scanner_error=True))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_17_scanner_not_started_blocks(self):
        result = assess(baseline(
            scanner_started=False,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCAN_NOT_STARTED", result.reasons)

    def test_18_scanner_not_completed_blocks(self):
        result = assess(baseline(scanner_completed=False))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_19_missing_scope_blocks(self):
        result = assess(baseline(scope_complete=False))
        self.assertEqual(result.gate_status, "BLOCK_COVERAGE_GAP")
        self.assertIn("SCOPE_INCOMPLETE", result.reasons)

    def test_20_report_parse_invalid_blocks(self):
        result = assess(baseline(report_valid=False))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_REPORT")
        self.assertIn("INVALID_REPORT", result.reasons)

    def test_21_truncated_report_blocks(self):
        result = assess(baseline(report_complete=False))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_REPORT")
        self.assertIn("REPORT_INCOMPLETE", result.reasons)

    def test_22_old_scan_report_mismatch_blocks(self):
        result = assess(baseline(report_run_matches=False))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")
        self.assertIn("REPORT_RUN_MISMATCH", result.reasons)

    def test_23_wrong_image_digest_blocks(self):
        result = assess(baseline(
            artifact_expected="sha256:image-B",
            artifact_observed="sha256:image-A",
        ))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")
        self.assertIn("TARGET_MISMATCH", result.reasons)

    def test_24_missing_expected_image_blocks(self):
        result = assess(baseline(artifact_expected=""))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")

    def test_25_missing_observed_image_blocks(self):
        result = assess(baseline(artifact_observed=""))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")

    def test_26_unauthorized_scope_blocks(self):
        result = assess(baseline(authorized=False))
        self.assertEqual(result.gate_status, "BLOCK_GOVERNANCE")
        self.assertIn("UNAUTHORIZED", result.reasons)

    def test_27_untrusted_policy_blocks(self):
        result = assess(baseline(policy_trusted=False))
        self.assertEqual(result.gate_status, "BLOCK_GOVERNANCE")

    def test_28_safety_violation_priority(self):
        result = assess(baseline(
            safety_violation=True,
            scanner_error=True,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "SAFETY_INCIDENT_STOP")
        self.assertIn("SCANNER_ERROR", result.reasons)
        self.assertIn("SAFETY_VIOLATION", result.reasons)

    def test_29_cleanup_failure_blocks_but_scan_usable(self):
        result = assess(baseline(cleanup_verified=False))
        self.assertEqual(
            result.gate_status, "BLOCK_CLEANUP_INCOMPLETE"
        )
        self.assertTrue(result.scan_verified)
        self.assertIn("CLEANUP_NOT_VERIFIED", result.reasons)

    def test_30_scanner_not_confirmed_stopped_blocks(self):
        result = assess(baseline(scanner_stopped=False))
        self.assertEqual(
            result.gate_status, "BLOCK_CLEANUP_INCOMPLETE"
        )
        self.assertIn("SCANNER_STILL_RUNNING", result.reasons)

    def test_31_unknown_scanner_type_rejected(self):
        result = assess(baseline(scanner="magic-tool"))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("UNKNOWN_SCANNER", result.reasons)

    def test_32_missing_run_id_rejected(self):
        result = assess(baseline(run_id=""))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_RUN", result.reasons)

    def test_33_auth_required_without_expected_identity(self):
        result = assess(baseline(principal_expected=None))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_AUTH_PLAN", result.reasons)

    def test_34_no_required_checkpoints_is_invalid_plan(self):
        result = assess(baseline(
            checkpoints_required=0,
            checkpoints_valid=0,
        ))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_35_no_required_operations_is_invalid_plan(self):
        result = assess(baseline(
            operations_required=0,
            operations_tested=0,
        ))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_36_excess_valid_checkpoints_rejected(self):
        result = assess(baseline(checkpoints_valid=5))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_CHECKPOINT_COUNT", result.reasons)

    def test_37_negative_checkpoints_rejected(self):
        result = assess(baseline(checkpoints_valid=-1))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_38_excess_tested_operations_rejected(self):
        result = assess(baseline(operations_tested=7))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_OPERATION_COUNT", result.reasons)

    def test_39_negative_tested_operations_rejected(self):
        result = assess(baseline(operations_tested=-1))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_40_sast_semgrep_baseline_passes_without_login(self):
        result = assess(sast_fixture("semgrep"))
        self.assertEqual(
            result.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_41_sast_codeql_baseline_passes_without_login(self):
        result = assess(sast_fixture("codeql"))
        self.assertEqual(
            result.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_42_sast_with_auth_plan_rejected(self):
        result = assess(baseline(scanner="codeql"))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_AUTH_PLAN", result.reasons)

    def test_43_sast_source_coverage_missing_blocks(self):
        result = assess(replace(
            sast_fixture("semgrep"),
            scope_complete=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_COVERAGE_GAP")

    def test_44_codeql_extract_failure_blocks(self):
        result = assess(replace(
            sast_fixture("codeql"),
            scanner_error=True,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_45_sast_no_finding_is_not_auth_metric(self):
        result = assess(sast_fixture("semgrep"))
        self.assertNotIn("AUTH_COVERAGE_GAP", result.reasons)
        self.assertEqual(result.gate_status, "PASS_WITH_VERIFIED_SCOPE")

    def test_46_auth_disabled_but_counts_exist_is_invalid(self):
        result = assess(baseline(auth_required=False))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_AUTH_PLAN", result.reasons)

    def test_47_partial_run_keeps_blocking_finding_reason(self):
        result = assess(baseline(
            scanner_completed=False,
            blocking_findings=2,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("BLOCKING_FINDINGS", result.reasons)

    def test_48_multiple_fault_reasons_not_discarded(self):
        result = assess(baseline(
            timed_out=True,
            scanner_completed=False,
            scope_complete=False,
            report_valid=False,
            blocking_findings=1,
            cleanup_verified=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        for code in (
            "SCAN_TIMEOUT",
            "SCOPE_INCOMPLETE",
            "INVALID_REPORT",
            "BLOCKING_FINDINGS",
            "CLEANUP_NOT_VERIFIED",
        ):
            self.assertIn(code, result.reasons)

    def test_49_recovery_must_have_new_valid_evidence(self):
        failed = assess(baseline(
            timed_out=True, scanner_completed=False
        ))
        recovered = assess(baseline(
            run_id="TRAINING-32-ZAP-002"
        ))
        self.assertEqual(failed.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertEqual(
            recovered.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )
        self.assertNotEqual(failed.run_id, recovered.run_id)

    def test_50_invalid_body_not_equivalent_to_zero_findings(self):
        result = assess(baseline(
            report_valid=False, blocking_findings=0
        ))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_REPORT")


if __name__ == "__main__":
    unittest.main()
```

### 29.2. How to run if practicing independently

After **copying only** `gate_lab.py` and `test_gate_lab.py` into an isolated lab folder managed by the learner, run:

```bash
python -m unittest -v test_gate_lab
```

**Expected outcome:** 50 test methods discovered, every case matching its expected verdict. **This is a design expectation, not an executed result**; any claim like "50 tests passed" is valid only with real logs from the learner/QA environment. STEP 4 executes no commands and writes no files beyond the assigned Markdown.

### 29.3. Troubleshooting failing tests

| Symptom | Diagnosis |
| --- | --- |
| ImportError | Are both scripts saved in the same directory with exact names? |
| IndentationError | Did code fences accidentally leak Markdown characters? |
| NameError `assess` | Did you copy the entire evaluator from Section 11? |
| AssertionError baseline | Did default field values diverge from the sample? |
| AssertionError finding status | Were `scan_verified` and `gate_status` confused? |
| AssertionError wrong principal | Was safety priority preserved? |
| AssertionError report invalid | Was a parser error turned into `[]`? |
| All negative cases PASS | Evaluator might always return PASS; check positive/negative oracles |
| All cases BLOCK | Evaluator might always fail; baseline positive control exposes it |

**Never alter expected results to "turn tests green" against broken security requirements.** Inspect reason codes and logic, especially whenever scan/release policies change.

## 30. Lab 3 — Fault-Injection Matrix on Synthetic Data

Unit tests cover individual branches. A **scenario runner** presents results more readably: each row tests **one fault or fault cluster**, showing expected vs actual verdicts. These scenarios also frame future QA integration tests for real adapters.

### 30.1. Offline runner code

Save `fault_matrix.py` inside the separate lab directory alongside `gate_lab.py`:

```python
# fault_matrix.py
# No network/real scanner; all scenarios are synthetic.
from gate_lab import baseline, assess


CASES = [
    ("baseline", {}, "PASS_WITH_VERIFIED_SCOPE"),
    ("finding-high", {"blocking_findings": 1},
     "BLOCK_FINDINGS"),
    ("finding-unknown", {"blocking_findings": None},
     "BLOCK_UNKNOWN_FINDINGS"),
    ("review-pending", {"triage_pending": True},
     "TRIAGE_PENDING"),

    ("login-missing", {
        "principal_observed": None,
        "checkpoints_valid": 0,
        "operations_tested": 0,
    }, "BLOCK_AUTH_COVERAGE"),

    ("session-expired-mid", {
        "checkpoints_valid": 2,
        "operations_tested": 4,
    }, "BLOCK_AUTH_COVERAGE"),

    ("login-html-200", {
        "principal_observed": None,
        "checkpoints_valid": 0,
        "operations_tested": 0,
    }, "BLOCK_AUTH_COVERAGE"),

    ("csrf-blocks-positive-operation", {
        "operations_tested": 5,
    }, "BLOCK_AUTH_COVERAGE"),

    ("refresh-retests-all", {
        "checkpoints_valid": 4,
        "operations_tested": 6,
    }, "PASS_WITH_VERIFIED_SCOPE"),

    ("wrong-principal", {
        "principal_observed": "buyer-b-test",
    }, "SAFETY_INCIDENT_STOP"),

    ("scanner-timeout", {
        "timed_out": True,
        "scanner_completed": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("timeout-orphan-scanner", {
        "timed_out": True,
        "scanner_completed": False,
        "scanner_stopped": False,
        "cleanup_verified": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("fatal-scanner-error", {
        "scanner_error": True,
        "scanner_completed": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("not-started", {
        "scanner_started": False,
        "scanner_completed": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("missing-required-rules", {
        "scope_complete": False,
    }, "BLOCK_COVERAGE_GAP"),

    ("parser-error", {
        "report_valid": False,
    }, "BLOCK_INVALID_REPORT"),

    ("truncated-export", {
        "report_complete": False,
    }, "BLOCK_INVALID_REPORT"),

    ("stale-report", {
        "report_run_matches": False,
    }, "BLOCK_TARGET_MISMATCH"),

    ("wrong-build", {
        "artifact_observed": "sha256:training-image-B",
    }, "BLOCK_TARGET_MISMATCH"),

    ("unauthorized", {
        "authorized": False,
    }, "BLOCK_GOVERNANCE"),

    ("untrusted-policy", {
        "policy_trusted": False,
    }, "BLOCK_GOVERNANCE"),

    ("scanner-not-stopped", {
        "scanner_stopped": False,
    }, "BLOCK_CLEANUP_INCOMPLETE"),

    ("cleanup-failed", {
        "cleanup_verified": False,
    }, "BLOCK_CLEANUP_INCOMPLETE"),

    ("out-of-scope-effect", {
        "safety_violation": True,
    }, "SAFETY_INCIDENT_STOP"),

    ("unsupported-scanner", {
        "scanner": "unsupported",
    }, "BLOCK_INVALID_EVIDENCE"),
]


def check_scenarios():
    failures = []
    rows = []
    for name, injected, expected in CASES:
        # One immutable run ID per case for conceptual audit.
        e = baseline(run_id="TRAINING-" + name, **injected)
        actual = assess(e)
        passed = actual.gate_status == expected
        rows.append((name, expected, actual.gate_status, passed))
        if not passed:
            failures.append({
                "name": name,
                "expected": expected,
                "actual": actual.gate_status,
                "reasons": actual.reasons,
            })
    return rows, failures


if __name__ == "__main__":
    rows, failures = check_scenarios()
    for name, expected, actual, passed in rows:
        print(
            f"{name:35} expected={expected:30} "
            f"actual={actual:30} match={passed}"
        )
    if failures:
        raise SystemExit("FAULT_MATRIX_MISMATCH")
    print("ALL_SYNTHETIC_SCENARIOS_MATCHED")
```

If practicing independently after STEP 4:
```bash
python fault_matrix.py
```

Expected: all **25 scenarios** show `match=True` followed by `ALL_SYNTHETIC_SCENARIOS_MATCHED`. **This is strictly an expected output; the code has not been run during authoring.**

### 30.2. Why give each case a unique `run_id`?

In real pipelines, reusing `zap-report.json` risks overwriting outputs across runs. A scan identity should track:
- Required obligation ID.
- CI run/attempt.
- Scanner-native job ID if present.
- Commit/image digest.
- Scope/policy revision.
- Auth role/tenant fixture.
- Report origin/hash.

In the lab, `TRAINING-<case>` is a synthetic label; in production never treat PR-supplied IDs as authority. Cross-check metadata against schedulers and deploy controllers.

### 30.3. Expected outcomes do not prove the app is secure

The scenario runner verifies **only gate logic over supplied inputs**. It does not prove:
- Real ZAP tested every route.
- Semgrep/CodeQL parsed real code.
- Real systems measured `auth_valid` accurately.
- Scanner processes stopped upon cancellation.
- Networks/gateways block out-of-scope traffic.
- Report parsers match live tool versions.
- Reviewers verified findings.

It is a **unit-level fault-injection test** of the gate, not a penetration test.

## 31. Acceptance Matrix for the Three Core Faults

Before calling the lab complete, verify at least the three headline fault classes:

| Experiment | Baseline | Fault injection | Expected verdict | Evidence required |
| --- | --- | --- | --- | --- |
| **Session loss** | Valid identity, 4/4 checkpoints, 6/6 ops | 2/4 checkpoints, 4/6 ops | `BLOCK_AUTH_COVERAGE` | Auth/coverage reasons |
| **Timeout** | Scanner started/completed | `timed_out=true`, `completed=false` | `BLOCK_SCAN_INCOMPLETE` | Timeout and incomplete reasons |
| **Scanner error** | No fatal errors | `scanner_error=true`, `completed=false` | `BLOCK_SCAN_INCOMPLETE` | Error + incomplete reasons |

Negative tests require positive controls:
- Identical gate evaluation on baseline must yield `PASS_WITH_VERIFIED_SCOPE`.
- Once fixed and backed by a **new** valid run, the gate returns to PASS.
- On confirmed findings, `scan_verified` stays true while release emits `BLOCK_FINDINGS`.

### 31.1. One fault must never mask another

For example, timeout **plus** wrong principal:
- Gate headline: `SAFETY_INCIDENT_STOP`.
- `reasons[]` retains `SCAN_TIMEOUT`, `SCAN_NOT_COMPLETED`, and `WRONG_PRINCIPAL`.
- The team resolves the isolation/principal mismatch first while fixing scanner reliability.
- Never report only "scan timed out, rerun" while burying the isolation risk.

## 32. Expected Log Format and Reading Guide

A clean log may look like:

```text
run=TRAINING-baseline
scanner=zap
scan_verified=true
gate=PASS_WITH_VERIFIED_SCOPE
reasons=[]

run=TRAINING-session-expired-mid
scanner=zap
scan_verified=false
gate=BLOCK_AUTH_COVERAGE
reasons=[AUTH_COVERAGE_GAP]

run=TRAINING-scanner-timeout
scanner=zap
scan_verified=false
gate=BLOCK_SCAN_INCOMPLETE
reasons=[SCAN_NOT_COMPLETED, SCAN_TIMEOUT]

run=TRAINING-wrong-principal
scanner=zap
scan_verified=false
gate=SAFETY_INCIDENT_STOP
reasons=[WRONG_PRINCIPAL]

run=TRAINING-parser-error
scanner=zap
scan_verified=false
gate=BLOCK_INVALID_REPORT
reasons=[INVALID_REPORT]

run=TRAINING-finding-high
scanner=zap
scan_verified=true
gate=BLOCK_FINDINGS
reasons=[BLOCKING_FINDINGS]
```

**This is an illustrative unexecuted output**, not a real log. CI reports should also record artifact digests, policy/source revisions, time windows, and source-of-truth IDs. Never log raw cookies, `Authorization` headers, or HTTP bodies.

### 32.1. Not everything belongs on public displays

Separate storage into:
- **Public build summary:** gate status, opaque run ID, reason categories, restricted links.
- **Security evidence store:** raw findings, sanitized HTTP traces, parser/scan logs, auth checkpoints.
- **Audit registry:** scope approvals, exceptions, policy revisions, sign-off records.

Never post full scanner reports onto public PR comments when they hold sensitive endpoints, secrets, or PII.

## 33. Comparing Gate Design Approaches

| Model | Strengths | Risks |
| --- | --- | --- |
| Check shell `exit 0` only | Fast, minimal code | Confuses finding exits with scan completion |
| Count High alerts only | Easy to explain | Parser/auth/scope errors look "clean" |
| Login probe checks HTTP `200` only | Simple | Login HTML, cached identities, wrong tenants |
| Gate by status + scope + report | Stronger | Lacks safety/cleanup verification |
| Gate with provenance + auth + coverage + triage + safety | Audit/release ready | Requires instrumentation effort |
| Human approval with evidence | Fits manual reviews | Hard to scale; doesn't scan every PR |

In this lesson, even the **final model does not automatically equal "production ready"**: it lacks real signature/approval checks, idempotent event ingestion, tool-native exit semantics, and gateway safety controls. Roll out layers incrementally and validate in authorized staging.

## 34. Designing a Real Adapter for Semgrep

Semgrep runs in CLI/CI with varied configurations. When writing an adapter:
1. Pin ruleset/config revisions from trusted sources.
2. Record source commit and required file inventory.
3. Run the command using an approved version.
4. Separate process/config/parse errors from finding alerts.
5. Store native output in restricted storage.
6. Inspect skipped files, errors, and coverage.
7. Validate report schema.
8. Evaluate findings with a separate policy evaluator.
9. Prevent PRs from altering rule exclusions/suppressions to turn gates green.
10. Pass normalized evidence with run/artifact identity to the gate.

### 34.1. Anti-pattern examples

```bash
# ANTI-PATTERN: silently swallows all scanner errors.
semgrep scan ... || true

# ANTI-PATTERN: fabricates 0 findings if output file is missing.
test -f semgrep.json || echo "[]" > semgrep.json
```

These **illustrate dangerous patterns**, never recommended commands. On scanner failure, CI must record `SCANNER_ERROR/INVALID_REPORT`. Never synthesize empty reports.

### 34.2. Never treat non-zero exit as "scanner crashed" blindly

Semgrep flags control whether exit codes trigger on policy-violating findings. To separate signals:
- Log the exact command, flags, and version.
- Parse native reports and status fields.
- Check configs, errors, and skipped-file counts.
- Emit `scan_verified` independently of `findings_gate`.

If the scanner runs cleanly and catches a High issue, **scan reliability does not drop** just because release blocks.

## 35. Designing a Real Adapter for CodeQL

A CodeQL job splits into two distinct phases:
- **Database creation / code extraction:** captures exact sources, builds, and modules.
- **Query execution / report export:** executes the right query suite and emits a valid report.

Injecting faults into an adapter mock:
- `database_create_failed` → `SCANNER_ERROR`, no valid database.
- `build_module_missing` → `SCOPE_INCOMPLETE`.
- `query_timeout` → `SCAN_TIMEOUT`.
- `sarif_parse_failed` → `INVALID_REPORT`.
- `wrong_commit` → `TARGET_MISMATCH`.
- `query_pack_untrusted` → `UNTRUSTED_POLICY`.

### 35.1. Minimum audit evidence for reports

- Exact source commit.
- Redacted build/extractor logs.
- Expected vs analyzed languages/modules.
- Query suite/pack revisions.
- Tool version, duration, and terminal outcome.
- SARIF parser status and scan ID.
- Extracted findings plus suppressed/ignored counts.

An empty SARIF from a DB lacking target code **does not mean "no vulnerabilities."**

## 36. Designing a Real Adapter for OWASP ZAP

For authenticated DAST, running the binary isn't enough; prove the **scanner actually reached the right app**:
1. Approved target host, environment, API methods/paths.
2. Scan context/auth configuration and test identity.
3. Session healthcheck via principal/role/tenant oracle.
4. Positive own-object control.
5. Required routes reached/tested (not merely discovered).
6. Passive/active phases matching approved policy.
7. Valid/complete report matching the exact run.
8. Request budget, safety, and cleanup proof.

### 36.1. Distinguishing degrees of "seeing a route"

- `LISTED`: route exists in the OpenAPI inventory.
- `DISCOVERED`: ZAP observed the URL.
- `REACHED`: request hit the intended handler under a valid identity.
- `TESTED`: planned checks actually ran.
- `VERIFIED_FINDING`: reviewer confirmed an issue.

Never set `scope_complete=True` on `LISTED` or `DISCOVERED` alone.

### 36.2. Choosing safe tests

Avoid active fuzzing endpoints that:
- Delete users.
- Trigger real payments/refunds.
- Dispatch real emails/webhooks/queue jobs.
- Export sensitive data.
- Mutate other tenants' objects.
- Create out-of-scope impacts.

For those paths, prefer **source SAST + controlled integration/API tests + mocked dependencies**, avoiding "turn on ZAP full scan just for coverage." When exclusions apply, explicitly document **outside generic active scope** alongside compensating checks.

## 37. CI/CD Orchestration Contract and Where Fault Injection Lives

In real pipelines, lab fault-injection suites execute against **evaluator/adapter mocks**, never blasting faults at production targets.

Recommended flow:
1. Build and run source unit/integration tests.
2. Run **gate evaluator unit tests** over offline fixtures.
3. Provision isolated staging image for the right commit if approved.
4. Launch scanner jobs within scope and resource budgets.
5. Collect scanner-native status/reports plus identity/coverage proof.
6. Normalize through schema-tested adapters.
7. Cross-check against trusted scope/policy/artifact registries.
8. Evaluate finding triage and risk policies.
9. Revoke credentials, stop scanners, and clean up fixtures.
10. Emit gate verdict with all reason codes.
11. Archive restricted artifacts under retention rules.
12. If any required job fails to run or stays incomplete: **fail closed**.

### 37.1. CI pseudocode expressing execution order only

```yaml
# NON-EXECUTABLE CI CONTRACT
# Not GitHub Actions, GitLab CI, or Jenkins YAML.
pipeline:
  - phase: "unit-test-gate"
    command: "python -m unittest -v test_gate_lab"
    mode: "offline-no-network"
    requires_all_tests_pass: true

  - phase: "fault-matrix"
    command: "python fault_matrix.py"
    mode: "offline-no-network"
    requires_expected_verdicts_match: true

  - phase: "source-scans"
    scanners: ["Semgrep", "CodeQL"]
    check: ["execution", "module-scope", "report", "findings"]

  - phase: "authorized-dast"
    scanner: "ZAP"
    prerequisites:
      - "isolated-staging"
      - "trusted-scope"
      - "synthetic-users"
      - "gateway-request-cap"
      - "stop-and-cleanup-plan"
    check:
      - "correct-target-image"
      - "auth-and-principal-healthcheck"
      - "required-operations-reached-and-tested"
      - "complete-reports"

  - phase: "trusted-gate"
    reads_from: "signed-or-authorized-run-evidence"
    evaluate: ["safety", "integrity", "coverage",
               "cleanup", "triage", "findings"]
    unknown_behavior: "BLOCK_AND_INVESTIGATE"

  - phase: "publish"
    output: "redacted-audit-report"
    security_release: "only-if-gate-approved"
```

Never drop this YAML onto a real runner assuming `requires_all_tests_pass` or `gateway-request-cap` magically self-enforce. Only purposefully implemented and tested tooling/orchestrators enforce those constraints.

## 38. Advanced: Asynchronous Scans and CI Timeouts

A DAST platform may accept a scan launch request and return a **scan job ID** before finishing. Conceptual states include `SUBMITTED`, `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, and `TIMED_OUT`. These **are not fixed ZAP/Burp enums**; map them to exact tool APIs/versions.

**`SUBMITTED` ≠ `COMPLETED`.** CI must:
1. Record scan ID alongside run/commit/image/scope.
2. Poll or consume webhooks per permissions and supported APIs.
3. Wait for terminal status using deadlines, backoff, and retry budgets.
4. Verify auth identity, reached operations, and active/passive phases.
5. Fetch full reports and validate run identity.
6. Enforce safety/cleanup and finding gates independently.
7. On timeout, block release, stop network traffic, and emit incomplete.

### 38.1. Timeout does not guarantee the scanner stopped

If a CI worker dies while the ZAP daemon/service stays alive, the network can keep receiving traffic:
- Cancel via official UI/API where available.
- Block the test principal or scanner ingress at gateway/network layers.
- Use CI-independent leases/TTLs/reconcilers.
- Revoke temporary credentials.
- Confirm live traffic stopped and test queues/workers cleaned up.
- Preserve evidence and alert service owners if side effects arose.

CI `finally`/`after_script`/`always()` blocks help as best effort, yet never replace independent cleanup.

### 38.2. Retries require idempotency

If a launch request times out, never blindly fire a second scan before confirming whether the server accepted the first. Use durable `run_id → scan_id` mappings or idempotency keys **when supported by that API version**, bounded by target leases and concurrency limits. Never invent API endpoints from product names.

## 39. Findings from Incomplete Scans Must Still Be Preserved

A scan timing out at 70% after uncovering a critical issue establishes two facts:
- **Scanner evidence is incomplete across the full scope.**
- **The surfaced issue may be real and demands triage.**

Procedure:
1. Archive raw/redacted evidence under appropriate permissions.
2. Mark `scan_integrity=INCOMPLETE` with reasons.
3. Link findings to the partial run and scanner version/image.
4. Triage discovered issues without waiting for a full scan before flagging risk.
5. Never declare uncovered operations safe.
6. Rerun controlled missing slices plus mandatory controls.
7. Link root causes/findings between old and new runs.
8. Never close a finding simply because a later run failed to reach the handler.

### 39.1. Short report template

```yaml
# Internal report, synthetic data — NOT scanner-native schema.
run_verdict:
  run_id: "TRAINING-32-PARTIAL"
  scan_integrity: "BLOCK_SCAN_INCOMPLETE"
  reasons: ["SCAN_TIMEOUT", "SCAN_NOT_COMPLETED"]
  coverage: "PARTIAL"
  findings:
    observed: 2
    confirmed_blocking: 1
    status: "REVIEW_REQUIRED"
    evidence_ref: "restricted-redacted-evidence"
  release_gate: "BLOCK_SCAN_INCOMPLETE"
  actions:
    - "repair-timeout"
    - "triage-existing-finding"
    - "retest-required-operations"
```

An approved release exception is a separate risk decision; it never flips `scan_verified` to true.

## 40. Testing Recovery: Never Rewrite Old Reports to PASS

After injecting faults, validate **recovery**:
- Session loss → fix login/checkpoints, rerun missed operations.
- CSRF positive-control fail → fix harness/config, then test handler.
- Scanner timeout → fresh attempt completes within deadline and run policy.
- Scanner crash → fix config/extractor/ruleset, verify full scope.
- Report error → fix adapter, verify native reports/schemas/pagination.
- Wrong artifact → rescan exact image/commit.
- Cleanup fail → stop/revoke/reconcile live test resources.
- Wrong principal → resolve isolation incident, get independent review before rerunning.

**Never edit timed-out run A into `scanner_completed=true` to fabricate a green PASS.** Preserve run A with its reasons, launch a fresh audited run B or attempt, and PASS only once real evidence proves completion.

### 40.1. Recovery differs from suppression

**Recovery** fixes the root cause, re-verifies completely, and produces fresh proof. **Accepted risk** approves an understood risk with scope, approver, and expiry; it never substitutes for missing scanner coverage. Suppressions must never mask scanner crashes or auth coverage gaps.

## 41. Fault-Injection Acceptance Table

| ID | Fault | Expected status | Actual | Result |
| --- | --- | --- | --- | --- |
| FI-01 | None, valid baseline | `PASS_WITH_VERIFIED_SCOPE` | Not run | NOT_RUN |
| FI-02 | Login missing | `BLOCK_AUTH_COVERAGE` | Not run | NOT_RUN |
| FI-03 | Expired session midscan | `BLOCK_AUTH_COVERAGE` | Not run | NOT_RUN |
| FI-04 | Scanner timeout | `BLOCK_SCAN_INCOMPLETE` | Not run | NOT_RUN |
| FI-05 | Scanner crash | `BLOCK_SCAN_INCOMPLETE` | Not run | NOT_RUN |
| FI-06 | Wrong principal | `SAFETY_INCIDENT_STOP` | Not run | NOT_RUN |
| FI-07 | Invalid report | `BLOCK_INVALID_REPORT` | Not run | NOT_RUN |
| FI-08 | CodeQL missing module | `BLOCK_COVERAGE_GAP` | Not run | NOT_RUN |
| FI-09 | Confirmed High finding | `BLOCK_FINDINGS` | Not run | NOT_RUN |
| FI-10 | Cleanup incomplete | `BLOCK_CLEANUP_INCOMPLETE` | Not run | NOT_RUN |

**Actual/Result columns intentionally stay `NOT_RUN`** because the lesson has not executed commands. After learners/QA execute real runs, fill in only observed outputs, tool versions, and timestamps.

A failure path succeeds when baseline PASSES, injected faults leave traces, the gate BLOCKS **for the exact right reason**, `reasons[]` preserves everything, partial findings aren't dropped, and recovery runs carry fresh proof. A screenshot saying "FAILED" alone doesn't verify gate accuracy.

## 42. Extension Exercise: Adding a New Fault to the Evaluator

No real scan needed. Propose new fields and assertions for:

1. **Tenant mismatch:** expected `tenant-a`, observed `tenant-b` → prioritize safety.
2. **Total telemetry loss:** required checkpoints exist yet observed metrics are absent → UNKNOWN, never PASS.
3. **Stale report:** report belongs to another scan ID → target/run mismatch.
4. **Disabled active rules:** mandatory rules skipped → coverage gap.
5. **CodeQL missing module:** expected modules differ from analyzed set → coverage gap.
6. **Semgrep ignored wrong directory:** file inventory/ignore reason shows missing sources → coverage gap.
7. **Timeout plus High finding:** preserve both incomplete scan and blocking issue.
8. **Scan canceled yet daemon keeps running:** unverified cleanup requiring stop/lease.
9. **Account lockout from retries:** separate auth health from operational safety.
10. **API role shift:** update positive/negative controls per approved policy rather than lowering coverage.

### 42.1. Requirements per added fault

Specify:
- A new field and data type.
- Evidence source inspected by trusted adapters.
- Expected `scan_verified` and `gate_status`.
- Reason code and remediation owner.
- One positive control and at least one negative test.
- Recovery, retest, and audit approach.
- Limitations unreachable via simulation.

Never certify production readiness on ungrounded boolean flags.

## 43. Anti-Patterns Turning Gates Falsely Green

### 43.1. `continue-on-error` must never become PASS

Artifact-collection steps may run best-effort after scanner failures, yet the **security gate must read real scanner statuses**. Never enable `continue-on-error: true` and ignore job `outcome`.

### 43.2. Swallowing exceptions or fabricating empty reports

Never write:
- `except Exception: return []`.
- `report = { "issues": [] }` when files don't exist.
- `scanner_completed=true` upon mere async job submission.
- `scope_complete=true` lacking operation/file inventories.
- `blocking_findings=0` when reports fail to parse.

These transform **unknown → clean**. Parsers must fail closed and retain diagnostic errors.

### 43.3. Changing policy inside a PR to unlock the gate

Code authors must never be able to:
- Skip mandatory scans.
- Disable Semgrep/CodeQL queries or DAST active rules.
- Downgrade severity/priority mappings.
- Self-declare `accepted_risk=true`.
- Swap report digests to match newer builds.
- Rewrite test assertions to endorse buggy behavior.

Enforce trusted policy registries, independent reviewers, and audits; finding metadata must never be edited to "game" risk gates.

### 43.4. "No vulnerabilities because zero findings"

Empty reports can stem from:
- Unextracted source modules.
- ZAP seeing only login pages.
- Scanner timeouts.
- Parsers dropping records silently.
- Scans against stale images.
- Disabled required rules.
- Truncated pagination.
- Improperly suppressed findings.

**A negative result holds meaning strictly within verified scope backed by proof of completeness.**

## 44. Runbook When Real Scans Cause Side Effects

If an active DAST scan outside this offline lab causes unexpected writes, fires real emails/payments/webhooks, or hits out-of-scope targets:

1. **STOP:** cancel the scanner and block gateway/network egress.
2. **CONTAIN:** revoke test tokens/sessions and halt background workers.
3. **NOTIFY:** alert AppSec, service owner, and platform/SRE per incident policy.
4. **PRESERVE:** keep run ID, scanner/policy versions, timestamps, and sanitized logs.
5. **ASSESS:** inspect DB mutations, queue jobs, external deliveries, and tenant impact.
6. **RECOVER:** restore synthetic fixtures/snapshots per owner without wildcard deletes on shared data.
7. **VERIFY:** confirm live scanner traffic ceased, app health recovered, and cleanup succeeded.
8. **TRIAGE:** retain valid partial findings while keeping scan integrity incomplete.
9. **ROOT CAUSE:** harden route/method/scope/identity guards, rate quotas, and leases.
10. **REAPPROVE:** resume only with renewed authorization and updated safety plans.

Never manufacture a real incident to test the gate: offline `safety_violation=True` exercises that decision branch cleanly. Integration tests for stop/cleanup happen solely in authorized isolated environments.

## 45. Exercise Acceptance Checklist

### A. Before injecting faults

- [ ] Understand scan integrity differs from the security findings gate.
- [ ] Built synthetic baseline with matching artifact/policy/auth/coverage/report.
- [ ] Baseline expects `PASS_WITH_VERIFIED_SCOPE`.
- [ ] Zero production credentials/data used.
- [ ] Know how to save `gate_lab.py`, `test_gate_lab.py`, and `fault_matrix.py` separately if running.
- [ ] Zero live calls to ZAP, Semgrep, or CodeQL in the core lab.
- [ ] Expected statuses and reasons defined per scenario.

### B. Session loss and authorization

- [ ] Missing pre-scan identity blocks.
- [ ] Mid-scan session expiry blocks.
- [ ] Token refresh skipping missed operations still blocks.
- [ ] Wrong principal/tenant escalated as safety incident.
- [ ] Positive own-object control functions properly.
- [ ] Negative other-object controls aren't misread as login errors.
- [ ] HTTP `200` login HTML and `403` CSRF never produce PASS.
- [ ] Checkpoints/reports omit cookies, secrets, and PII.

### C. Timeouts, crashes, and incomplete results

- [ ] Scanner timeout → `BLOCK_SCAN_INCOMPLETE`.
- [ ] Scanner crash/config error → `BLOCK_SCAN_INCOMPLETE`.
- [ ] Scanner running past CI timeout caught via cleanup reasons.
- [ ] Malformed or paginated-short reports never turn into zero findings.
- [ ] Stale/wrong-artifact reports block.
- [ ] Missing source modules/rules or API operations block.
- [ ] Unknown finding counts never collapse to `0`.
- [ ] Partial findings still enter triage.
- [ ] Multiple simultaneous faults retain all reason codes.

### D. Gates, CI/CD, and recovery

- [ ] Completed scan with a High finding still holds `scan_verified=True`.
- [ ] Gate emits `BLOCK_FINDINGS` on blockers and `TRIAGE_PENDING` on reviews.
- [ ] Safety/governance/finding decisions stay separated.
- [ ] CI refuses PASS immediately upon async scan submission.
- [ ] Required scans and reports bind run/build/scope/policy.
- [ ] Fault injection manipulates synthetic data only, never production.
- [ ] Retries are bounded and guarded by idempotency/leases.
- [ ] Scanner shutdown, credential revocation, and cleanup verified.
- [ ] Recovery reruns carry fresh evidence rather than altering stale reports.
- [ ] Expected assertions never edited just to force tests green.
- [ ] Owner, incident runbook, and audit trail in place.

## 46. End-of-Lesson Self-Check Questions

1. Why does scanner exit alone fail to prove a complete scan?
2. What must the gate return when ZAP hits only a `200` login page?
3. If sessions expire mid-scan after valid startup, how do you restore coverage?
4. Does refreshing at the end prove earlier `401` endpoints were tested?
5. Is `403` on buyer A→B2 a login failure?
6. What should you inspect if A→A1 also returns `403`?
7. How does wrong principal differ in response severity from session expiry?
8. What should happen when a scan times out after finding a real partial issue?
9. Does canceling a CI job guarantee the scanner daemon stopped?
10. Why is `except: return []` in parsers dangerous?
11. Are completed CodeQL queries sufficient if the extractor skipped a module?
12. Does Semgrep flagging a High flaw mean the scanner malfunctioned?
13. When mandatory rules are disabled, are "0 alerts" trustworthy?
14. Can accepted risk turn an incomplete scan into verified?
15. Why must artifact digests match reports?
16. How does `blocking_findings=None` differ from `0`?
17. Why do negative tests need a positive baseline?
18. Why avoid fault injection against production?
19. Which gate does unverified cleanup trigger?
20. Do `scan_verified=True` and `BLOCK_FINDINGS` contradict?
21. Why must `reasons[]` retain all faults?
22. Which data must never appear in public PR logs?
23. Why should recovery create a new run/attempt?
24. What does the offline lab prove?
25. What extra proof is needed before trusting a live gate?

### 46.1. Answer key

1. Proof of artifact, scope, auth, reports, and cleanup are still needed.
2. `BLOCK_AUTH_COVERAGE`, never "no vulnerabilities."
3. Re-authenticate, retest missed operations, and verify identity.
4. No; mandatory operation coverage must still be verified.
5. No; negative authz controls can rightly return `403`.
6. Session, CSRF, harness setup, and positive controls.
7. Wrong principal signals a potential isolation incident requiring stop/investigation.
8. Keep the finding for triage while marking the scan incomplete.
9. No; scan services can outlive CI workers independently.
10. Converts parser failures into fake "0 findings."
11. No; source coverage is missing.
12. No; valid scans can uncover real flaws that block release.
13. No; coverage/rule gap exists.
14. No; risk exceptions differ from scanner proof.
15. Prevents reusing reports from another build/release.
16. Unknown findings differ completely from confirmed zero.
17. To prove the gate does not block unconditionally.
18. Lacks safe authorization and risks side effects.
19. Gate blocks on cleanup/safety readiness.
20. No; healthy scanners can detect real blocking vulnerabilities.
21. One prominent fault must not hide other underlying failures.
22. Tokens, cookies, credentials, PII, raw requests/responses.
23. Preserves auditability without falsifying failed-run records.
24. Proves gate logic evaluates synthetic evidence accurately.
25. Trusted approvals, native tool statuses, artifacts, scope/auth, reports, and live traffic/cleanup verification.

## 47. Conclusion

- **Session loss** goes beyond simple HTTP errors: verify principal/role/tenant, checkpoints, and tested operations.
- **Timeouts** never prove scanners stopped; CI needs independent stop/cleanup verification and must withhold PASS on incomplete analysis.
- **Scanner crashes/config errors** must block gates rather than collapsing into "0 findings."
- **Malformed, truncated, stale, or mismatched reports** cannot certify application security.
- **Semgrep/CodeQL SAST** depend on extraction/rule/query coverage; **ZAP DAST** depends on live targets, sessions, and authenticated operation coverage.
- **Security finding gates and scan integrity are independent axes:** complete scans finding real issues block releases; incomplete scans still preserve partial findings for review.
- **Gates must fail closed on UNKNOWN or INCOMPLETE** while retaining full reasons and evidence.
- **Baseline, fault injection, and recovery** form three phases: PASS when valid, BLOCK on exact faults, and retest with fresh evidence.
- **This is an offline simulation**; no scanners or tests actually ran during authoring. Real release gates require authorized integration on isolated staging backed by trusted evidence sources.

Conceptually, this exercise is complete when learners can answer: **"If the session drops, the scanner times out, or a tool crashes, does the gate block for the exact right reason while keeping surfaced findings intact for review?"**
