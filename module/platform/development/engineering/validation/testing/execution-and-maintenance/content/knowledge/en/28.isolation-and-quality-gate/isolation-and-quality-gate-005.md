# Defining Quality Gates from Execution Status and Risk

A pipeline can appear green even when critical tests did not run, tests were retried after failing, shared environments suffered data contamination, or reports lacked evidence. Conversely, a pipeline can turn red because a runner lost connectivity even without evidence of a product defect. If a quality gate looks only at pass rate or the final exit code, the team risks making release decisions on incomplete signals.

A **quality gate** is a verifiable set of conditions determining whether a change, build, or release may proceed, must be blocked, requires warnings, or must wait for additional evidence. The gate must consider both test execution status and the risk level of the change. Status indicates whether results are trustworthy and have adequate coverage; risk indicates the consequence if a bug escapes and the level of control required.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, the quality gate is the decision point connecting test execution, test isolation, regression, defect management, and CI/CD. An effective gate distinguishes pass from skipped, blocked, flaky, and inconclusive; validates environment and evidence integrity; applies risk-based thresholds; and records both rationale and accountability for the final verdict.

## 1. What problem does a quality gate solve?

Test suites emit many signals: assertion pass/fail, exceptions, timeouts, reports, coverage, security findings, performance metrics, and infrastructure status. A pipeline needs rules to interpret those signals into consistent decisions.

A quality gate helps:

1. Block changes when severe defects exist or mandatory criteria are unmet.
2. Prevent unexecuted or unreliable tests from being treated as passing.
3. Adjust verification depth to the impact and risk of the change.
4. Ensure critical tests actually execute against the right build and environment.
5. Issue warnings or require approvals when controlled risk remains.
6. Record evidence to explain why the pipeline allowed or blocked a release.
7. Expose quality issues in the testing system itself: flaky tests, unisolated environments, and missing artifacts.

A gate does not replace test cases, code reviews, threat modeling, or release decisions. It enforces conditions agreed upon by the team and authorized owners.

## 2. Distinguishing execution status from gate verdict

These are two distinct layers of information:

- **Execution status** describes what happened to a test, suite, or job.
- **Gate verdict** describes whether the pipeline is allowed to proceed or must stop based on status, coverage, evidence, and risk policy.

For example, a test has status FAILED; the gate may return BLOCK if the test covers a critical payment flow. A test has status BLOCKED because the test database is unavailable; the gate cannot treat it as passing and may return INCONCLUSIVE or BLOCK depending on stage policy. A test PASSED but ran on a commit different from the release build, making the result invalid as evidence for that build.

Do not use a single status field to represent both test outcome and release decision. Keeping both fields separate clarifies whether the pipeline stopped due to test failure, missing coverage, environment failure, or policy non-compliance.

## 3. Standardizing execution statuses

Each test or test group needs a consistent status set. Enum names may vary by tool, but meanings should be standardized:

| Status | Meaning | How the gate should interpret it |
|---|---|---|
| PASSED | Test ran completely and actual matches expected | Eligible to count toward pass if the run is valid |
| FAILED | Assertion or product behavior failed to meet expected | Evaluate severity/risk; typically blocks if mandatory |
| ERROR | Test/runtime threw a non-assertion error or did not complete normally | Requires triage; never count as pass |
| TIMED_OUT | Exceeded configured or required deadline | Assess whether timeout belongs to product behavior or infrastructure |
| SKIPPED | Test intentionally skipped due to condition or annotation | Never count as pass; inspect reason and policy |
| NOT_RUN | Test in scope but never executed | Coverage gap; block if mandatory |
| BLOCKED | Unable to run due to dependency, permission, environment, or prerequisite | Gate must wait, retry under control, or block |
| INCONCLUSIVE | Ran, but evidence is insufficient to decide | Must not be interpreted as pass |
| FLAKY | Inconsistent results across attempts or runs | Preserve history; apply policy by risk |
| CANCELLED | Run cancelled before completion | Not a pass; identify cancellation reason |
| QUARANTINED | Test placed outside the blocking suite per governance process; this is a test disposition, not an attempt outcome | Retain execution status and separate coverage debt; apply approved waiver/mitigation |

Quarantine is a governance state of a test or test group, not a substitute for per-run outcomes. A quarantined test can still have FAILED, PASSED, or ERROR attempts; the gate must preserve those outcomes alongside ticket, owner, and resolution deadline.

Some frameworks only return SUCCESS, FAILURE, ABORTED, UNSTABLE, or SKIPPED. Pipeline adapters should map those values to internal taxonomy while retaining raw statuses for traceability.

Never collapse SKIPPED, NOT_RUN, BLOCKED, and INCONCLUSIVE into PASSED. They represent different reasons why the team lacks evidence confirming behavior.

## 4. Defining quality gate verdicts

A simple verdict set may include:

| Verdict | Meaning | Action |
|---|---|---|
| PASS | All mandatory conditions met, evidence valid, and residual risk within threshold | Allow stage to proceed |
| WARN | Non-blocking issue per policy requiring stakeholder awareness | Proceed with recorded notice/warning |
| BLOCK | Mandatory condition unmet or risk exceeds threshold | Stop stage/release |
| INCONCLUSIVE | Insufficient reliable evidence to decide | Wait for rerun, restore environment, or evaluate |
| WAIVED | A condition is exempted with explicit approval, scope, and expiry | Proceed per waiver policy |

WAIVED does not mean the condition passed. It indicates an authorized person accepted a controlled exception. Final reports must still retain the original verdict, waiver ID, reason, owner, and expiration timestamp.

If a system only supports pass/fail, map BLOCK to fail and WARN to pass-with-warning, while still storing the detailed verdict in report metadata.

## 5. Inputs to a quality gate

A gate should evaluate a traceable input snapshot:

| Category | Example data | Question |
|---|---|---|
| Source identity | Commit SHA, branch/tag, PR ID | Which exact change is being evaluated? |
| Build identity | Build ID, image digest, artifact checksum | Which artifact will be promoted? |
| Test scope | Test IDs, suites, required labels | Which tests must execute? |
| Execution state | Pass/fail/error/skip/blocked/flaky | What were the actual outcomes? |
| Coverage | Requirements, changed components, risk areas | Was anything critical missed? |
| Environment | Runner, OS, service version, config | Did the run use a valid environment? |
| Isolation | Namespace, tenant, database/schema, resource IDs | Did cross-test contamination occur? |
| Evidence | Reports, traces, logs, screenshots, manifests | Is there enough evidence to verify? |
| Risk | Impact, likelihood, exposure, detectability | What is the consequence if a bug escapes? |
| Policy | Gate version, thresholds, required approvals | Which rules produced the verdict? |

The gate must use data tied to the same commit/build or prove the tested artifact is identical to the released artifact. Never combine pass results from one commit with the release artifact of another commit without valid provenance.

## 6. Assessing risk to set gate thresholds

Risk is not just the number of failing tests. It depends on failure probability and the consequence when a bug occurs:

- **Impact:** severity of impact on users, data, business operations, or systems.
- **Likelihood:** probability that the change introduces defects based on complexity, history, and change type.
- **Exposure:** number of users, tenants, transactions, or components affected.
- **Detectability:** ability to detect the bug before harm occurs.
- **Change scope:** breadth of code, schema, config, dependencies, and services impacted.
- **Reversibility:** ability to roll back or recover data.
- **Security/privacy/regulatory:** sensitivity level and compliance obligations.
- **Operational criticality:** criticality of the flow or service.

Qualitative scales (Low, Medium, High, Critical) or rubric-guided numeric scales can be used. No single formula fits every organization.

A simple estimation method is:

\[
Risk\ score = Impact \times Likelihood
\]

Here each factor can be scored from 1 to 5 against a defined rubric. This score aids grouping and prioritization rather than representing exact mathematical probability. For sensitive data, safety, payments, or data integrity, hard-stop rules may be needed regardless of total score.

Evaluate both **inherent risk** before controls and **residual risk** after tests, reviews, monitoring, rollback, or mitigations. The gate decides based on residual risk alongside mandatory criteria.

## 7. Example risk level matrix

The illustrative matrix below helps standardize grouping:

| Impact / Likelihood | 1 - Rare | 2 - Low | 3 - Possible | 4 - High | 5 - Very High |
|---|---:|---:|---:|---:|---:|
| 5 - Critical | 5 | 10 | 15 | 20 | 25 |
| 4 - Major | 4 | 8 | 12 | 16 | 20 |
| 3 - Moderate | 3 | 6 | 9 | 12 | 15 |
| 2 - Minor | 2 | 4 | 6 | 8 | 10 |
| 1 - Negligible | 1 | 2 | 3 | 4 | 5 |

An example internal grouping could be 1–4 low, 5–9 medium, 10–16 high, and 17–25 critical. This is only an example; the organization must define Impact/Likelihood criteria, thresholds, and approvers.

Do not let multiplication hide special cases. A low-likelihood bug that exposes data or causes irreversible data loss may still require a hard block.

## 8. Classifying changes by risk

A change risk profile might look like:

| Level | Example changes | Typical controls needed |
|---|---|---|
| Low | Static content edits, changes without logic impact | Lint, suitable unit/smoke tests, review |
| Medium | Changes to one service or bounded business rule | Unit, component, contract, and relevant regression |
| High | Changes to auth, payment, data model, concurrency, or shared APIs | Broad regression, integration, scoped security/performance, approval |
| Critical | Large data migrations, cryptography, sensitive permissions, or hard-to-rollback flows | Hard gates, deep verification, controlled rollout, and risk owner approval |

Risk level should not be assigned solely from the number of files changed. A single line in an authorization policy can carry higher risk than hundreds of lines of documentation. Consider domain, dependency graph, data sensitivity, and blast radius.

## 9. Hard gates and soft gates

**Hard gates** are mandatory conditions; failure prevents proceeding. Examples:

- Tests protecting payment flows or access control failed.
- Unresolved critical security finding exists.
- Migration or data integrity check failed.
- Required test did not run.
- Artifact does not match commit or checksum.
- Environment suffered cross-contamination rendering results unreliable.
- Mandatory production approval is missing.

**Soft gates** generate warnings or follow-up requirements without automatically blocking per policy. Examples:

- Coverage dipped slightly yet remains above the approved threshold.
- A warning not affecting critical flows.
- Non-critical test is flaky but has an approved mitigation and resolution deadline.
- Performance metrics show minor variance within allowed tolerance.

Do not turn every metric into a hard gate. Too many unranked hard gates generate noise, encourage bypasses, and dilute the meaning of critical alerts.

## 10. Precedence rules when aggregating results

Never take pass percentage alone and draw a conclusion. A safe aggregation sequence typically follows this order:

1. Verify validity of build, test run, and evidence.
2. Verify whether mandatory tests actually executed.
3. Check hard-stop conditions such as security, data integrity, or critical behaviors.
4. Check failed/errored tests by risk tier.
5. Check blocked, inconclusive, skipped, and flaky tests.
6. Check coverage of change impact and required scenarios.
7. Evaluate residual risk and valid waivers/approvals.
8. Produce verdict along with reason codes.

If any hard gate fails, never allow high pass rates elsewhere to override it. If mandatory tests are missing or the run is invalid, the verdict cannot be PASS.

## 11. Gates based on execution status

A sample policy:

| Execution state | Low-risk test | High/critical-risk test |
|---|---|---|
| PASSED | May pass | May pass if evidence and environment are valid |
| FAILED | Warning or block per policy | Block |
| ERROR | Inconclusive or block if required test | Block/inconclusive; do not release |
| TIMED_OUT | Triage product vs. infrastructure | Block if critical behavior or undetermined |
| SKIPPED | Acceptable only if policy allows with reason | Block if required test |
| NOT_RUN | Coverage gap; block if required by scope | Block |
| BLOCKED | Wait/recover/bounded retry | Block or hold stage |
| INCONCLUSIVE | Do not count as pass; evaluate further | Block until evidence exists |
| FLAKY | Controlled warning/quarantine | Usually block or require explicit risk-owner acceptance |
| CANCELLED | Incomplete result | Block if stage completion is mandatory |

This is a reference framework. Policy must specify which tests are mandatory, which conditions permit waivers, and who holds decision authority. Never let a test automatically become non-blocking simply because it fails often.

## 12. Passing test but invalid run

A test can pass while its evidence is untrustworthy. Examples:

- Test ran on a different commit than the release commit.
- Test used stale fixtures or incorrect data versions.
- Two workers modified the same account or record simultaneously.
- Test used a shared queue and consumed messages from another test.
- Browser/runner was reused without cleaning up prior sessions.
- Artifacts are missing or reports do not match the attempt.
- Test ran with feature flags differing from production.
- Test skipped a critical assertion while the framework still reported pass.

Gates should evaluate run validity separately from test outcome. When isolation or provenance fails, classify results as INCONCLUSIVE/INVALID_RUN per organizational taxonomy and rerun in a valid environment.

Never use passing results from a cross-contaminated run to prove the quality gate passed. Likewise, never automatically file a product defect when the cause is an unisolated test environment.

## 13. Role of test isolation in quality gates

Isolation allows each test to run without interference from another test's state or resources. Without isolation, pass/fail results can depend on execution order, worker assignment, or timing.

Resources that commonly need isolation:

- Test data, accounts, tenants, and record namespaces.
- Database schemas, transactions, or database instances.
- Queues, topics, consumer groups, and message keys.
- File paths and object storage buckets/prefixes.
- Ports, processes, containers, and network endpoints.
- Cache keys, sessions, and browser profiles.
- Clocks, random seeds, and feature flags.
- External sandbox accounts or quotas.

Gates can require an isolation manifest or validate uniqueness of namespaces/resource IDs. If two tests are detected sharing mutable resources outside policy, the run may be deemed invalid.

## 14. Detecting cross-contamination and race conditions

Symptoms:

- Test passes standalone but fails when run in parallel.
- Outcomes depend on suite execution order.
- One test sees records created by another test.
- Queue consumers process the wrong messages.
- Cleanup in one worker deletes another worker's data.
- Tests share an account and overwrite state.
- Shared caches cause tests to read stale values or another tenant's data.

Mitigations:

1. Prefix resource names with worker/run/test IDs.
2. Use separate namespaces per test or worker.
3. Use fixture factories generating independent data.
4. Clean up by ownership and verify resources before deletion.
5. Avoid global mutable state.
6. Verify both parallel runs and single-test runs.
7. Capture resource access logs and correlation IDs.

Gates should treat failures showing signs of contamination as requiring investigation. Do not increase retries or quarantine tests without addressing isolation root causes.

## 15. Selecting test scope by change impact and risk

Running the entire test suite for every change can be time-consuming; running too few tests misses risks. Select scope based on:

- Changed files/modules/services.
- Dependency graphs and callers/callees.
- Related requirements/ACs.
- Data models, schemas, and migrations.
- Security boundaries and permissions.
- Public API/event contracts.
- Critical user journeys.
- Defect/flaky history in the code area.
- Rollback difficulty and post-deploy detectability.

A test selection set may include:

1. Unit/component tests for changed code areas.
2. Contract tests for related interfaces.
3. Integration tests for dependencies and persistence.
4. Regression tests for affected requirements.
5. End-to-end smoke tests for critical journeys.
6. Security/performance/accessibility tests according to risk.

If impact analysis is incomplete or dependencies are unclear, expand test scope or require review instead of shrinking scope by default.

## 16. Quality gates across CI/CD stages

Not every stage requires the same test set or thresholds:

| Stage | Objective | Gate examples |
|---|---|---|
| Pull request | Fast feedback and catching obvious bugs | Lint, unit, type check, secret/static scan, required tests |
| Merge/protected branch | Confirm integration | Component, contract, impact-selected regression |
| Nightly/scheduled | Detect broad issues and drift | Full regression, compatibility, extended integration |
| Release candidate | Assess release readiness | Full required regression, migration, security, performance, accessibility by risk |
| Deployment | Control rollout | Artifact provenance, approvals, smoke tests, health checks |
| Post-deploy/canary | Detect real-world impact | Error rate, latency, business metrics, rollback triggers |

PR gates prioritize speed and feedback close to changes. Release gates may require broad suites and production-like environment checks. Post-deploy gates rely on live telemetry and behavior because pre-deploy testing cannot cover every production condition.

## 17. Setting meaningful pass rate thresholds

Pass rates can be useful for tracking trends, yet should never be the sole criterion. For instance, a 99% pass rate can still hide a single failing test that protects data access permissions.

When using pass rates, define:

- Which tests belong in the denominator?
- How are skipped, blocked, quarantined, and flaky tests counted?
- Which tests are mandatory and hard-blocking?
- Is there a minimum test count?
- Are tests grouped by risk tier?
- Are first-attempt or final-attempt outcomes used?
- Which time window or commit set applies?

Use pass rates only as a supplementary condition after checking hard gates. Split rates by risk tier and test type so metrics reflect actual quality.

For example, policy might require 100% of critical tests passing, all required tests executed, and non-critical regression pass rate not below an approved threshold. Specific thresholds must rely on organizational baselines and risk appetite.

## 18. Managing flaky tests in the gate

A flaky test may pass on a later attempt yet still signal a test or product risk. The gate must preserve the unstable state rather than taking only the final pass.

A flaky test policy should specify:

- Which tests may retry and maximum attempts allowed.
- Whether a first-attempt failure counts toward final outcome.
- Whether critical flaky tests block release.
- Criteria for placing a test into quarantine.
- Owner and remediation deadline.
- Replacement tests or compensating controls.
- Criteria for lifting quarantine and returning to the blocking suite.

Never allow indefinite quarantine. A critical test should not be excluded from the gate without an alternative control approved by the risk owner.

The gate can return WARN for a low-risk flaky test per policy, while still displaying attempt history and the tracking ticket. For security, data, or payment behaviors, intermittent failures can indicate real risks and should block.

## 19. Gates for skipped, blocked, or unexecuted tests

Every mandatory test should have an explanatory status:

- SKIPPED_BY_DESIGN: skipped under defined conditions.
- BLOCKED_DEPENDENCY: dependency unavailable.
- BLOCKED_ENVIRONMENT: invalid environment or runner.
- NOT_SELECTED: outside the selected scope.
- NOT_RUN_BUDGET: unexecuted due to time/resource limits.
- CANCELLED: cancelled.

The gate must reconcile the required test list against tests actually completed. If a test is skipped due to a wrong assumption or accidental annotation, policy/coverage checks must catch it.

Never let SKIPPED turn into pass by excluding it from the denominator when marked required. If a test is not required for the current stage, document why it fell outside scope.

## 20. Evidence validity conditions

Before the gate accepts test results, verify:

- Test reports exist and are parseable.
- Run ID, commit SHA, build ID, and attempts match.
- Actual test list matches the required scope.
- Timestamps and environment metadata are traceable.
- Required artifacts uploaded successfully.
- Evidence was not overwritten across workers/attempts.
- Logs/traces/screenshots have proper redaction.
- Isolation namespaces and cleanup states are recorded.
- No signs of truncated reports or data loss exist.

If a required artifact is missing, policy may return INCONCLUSIVE or BLOCK. Do not treat a test pass as sufficient if a requirement demands specific evidence such as screenshots/accessibility snapshots or migration verification.

## 21. Gates for coverage and traceability

Coverage is more than code coverage. Depending on stage, gates may check:

- Requirement/acceptance criteria coverage.
- Changed-code coverage.
- Branch/condition coverage.
- API/contract coverage.
- Risk scenario coverage.
- Platform/browser/device coverage.
- Security control coverage.
- Data migration coverage.

A high coverage percentage can still miss critical scenarios. Combine metrics with required scenario lists and traceability from changes to tests.

For example, changing an authorization policy requires tests for allow, deny, tenant boundaries, and privilege escalation. Meeting a code coverage threshold while missing tenant isolation tests leaves the gate unsatisfied.

## 22. Gates for security, privacy, and data integrity

Certain findings require a hard-stop:

- Unresolved critical vulnerabilities or secret leaks.
- Authorization bypass or tenant data exposure.
- Migrations causing data loss or duplication.
- Violated transaction invariants.
- Mandatory audit/security events not emitted.
- Unverifiable credential or artifact provenance.

Exact thresholds must derive from security policy, data classification, and risk owners. Never use an average score to offset a severe failure.

For unconfirmed findings, the gate may require an inconclusive status or security review. Never ignore findings automatically just because scanners can emit false positives; triage and record rationale.

## 23. Gates for performance and reliability

Performance gates must define workloads and measurement methodology:

- Request mix and concurrency.
- Dataset size and cache state.
- Warm-up and measurement windows.
- p50/p95/p99 latency.
- Throughput and error rate.
- CPU/memory/connection pool usage.
- Baseline and allowed regression margin.

Reliability gates can check:

- Retry and backoff behavior.
- Idempotency.
- Recovery after dependency failures.
- Queue backlog and processing lag.
- Circuit breakers/fallbacks.
- Graceful shutdown and restart.
- Data consistency after recovery.

Never compare two performance runs if workload, runner size, or data volume differ significantly. Gates must validate measurement validity before applying thresholds.

## 24. Gates for migrations and data changes

Migrations carry high risk due to long-lasting data impact and difficult rollbacks. Gates should require:

- Reviewed migration scripts/versions.
- Verified backup/restore or recovery strategies.
- Schema compatibility with currently running service versions.
- Testing on representative datasets and appropriate volume.
- Before/after row counts, checksums, or invariants.
- Lock duration and downtime impact where relevant.
- Backward/forward compatibility during multi-step rollouts.
- Approved rollback/roll-forward plan.

If migration tests are blocked or post-migration data has not been verified, the gate should not return PASS for releases with mandatory migrations. Unit tests of migration functions do not replace verification on a suitable database.

## 25. Gates for deployment and canary rollouts

After artifacts pass pre-deploy gates, deployment gates must verify the exact artifact and environment:

- Artifact digest matches the tested build.
- Deployment target and configuration match.
- Environment approvals are complete.
- Health checks and smoke tests pass.
- Error rate/latency/business metrics remain within thresholds.
- Canary sample size is sufficient for evaluation per policy.
- Rollback triggers and on-call responders are ready.

Canary gates should evaluate over a minimum time window and request count. A handful of successful requests right after deploy do not prove stability. If telemetry is missing or traffic is insufficient, the verdict may be INCONCLUSIVE, holding rollout.

## 26. Defining quality gates as policy

A policy should specify:

- Gate ID and version.
- Applicable stage.
- Change/risk scope.
- Required test groups.
- Hard-stop conditions.
- Thresholds and aggregation rules.
- Handling for each execution status.
- Evidence requirements.
- Waiver/approval policy.
- Owner and effective date.
- Reason codes for every verdict.

Example policy YAML:

~~~yaml
gate:
  id: release-candidate-quality
  version: 3
  stage: release_candidate
  owner: quality-engineering

scope:
  required_groups:
    - critical-regression
    - api-contract
    - migration-validation
  require_same_commit: true
  require_valid_isolation_manifest: true
  require_evidence_upload: true

rules:
  hard_block:
    - critical_test_failed
    - required_test_not_run
    - invalid_or_contaminated_environment
    - critical_security_finding
    - data_integrity_check_failed
  inconclusive:
    - required_test_blocked
    - required_evidence_missing
    - run_commit_mismatch
  flaky:
    critical: block
    high: block
    medium: warn_with_owner_and_expiry
    low: warn

waiver:
  require_risk_owner: true
  require_reason: true
  require_expiry: true
  require_compensating_control: true
~~~

This is an illustrative schema, not native syntax of a specific CI provider. Rule names, enums, owners, and thresholds must be standardized in the actual system. Do not apply this YAML directly unless your evaluator supports the corresponding schema.

## 27. Example gate evaluation logic

Pseudocode:

~~~text
function evaluateGate(run, policy, risk):
    if run.commit != run.releaseArtifact.commit:
        return INCONCLUSIVE("RUN_ARTIFACT_MISMATCH")

    if not run.isolationManifest.valid:
        return BLOCK("INVALID_TEST_ISOLATION")

    if not run.requiredEvidence.complete:
        return INCONCLUSIVE("REQUIRED_EVIDENCE_MISSING")

    if run.hasCriticalSecurityFinding:
        return BLOCK("CRITICAL_SECURITY_FINDING")

    if run.hasDataIntegrityFailure:
        return BLOCK("DATA_INTEGRITY_FAILURE")

    if run.requiredTestsNotRun:
        return BLOCK("REQUIRED_TEST_NOT_RUN")

    if run.requiredCriticalTestsFailed:
        return BLOCK("CRITICAL_TEST_FAILED")

    if run.requiredTestsBlocked:
        return INCONCLUSIVE("REQUIRED_TEST_BLOCKED")

    if run.hasRiskRelevantFlakyTests:
        return applyFlakyPolicy(run, policy, risk)

    if risk.residualRisk > policy.maxResidualRisk:
        return BLOCK("RESIDUAL_RISK_TOO_HIGH")

    return PASS("ALL_REQUIRED_CONDITIONS_MET")
~~~

Evaluation order is intentional: verify the run and evidence before trusting results; check hard stops prior to aggregated metrics; then evaluate residual risk. In actual implementations, define precedence when multiple reasons occur concurrently and preserve all reason codes, not merely the first.

## 28. Fail-open and fail-closed

Gates must define behavior when evaluation is impossible:

- **Fail-closed:** block continuation if mandatory signals are missing or the verification system is untrustworthy.
- **Fail-open:** allow continuation when the gate service is unavailable or lacks data, typically suitable only for approved advisory checks.

For production, security, data integrity, or migration gates, fail-closed is usually more appropriate. For non-critical quality warnings, policy may allow proceeding with a warning.

Do not equate fail-closed with marking a product test as FAILED. If a runner or gate service disconnects, the status may be BLOCKED/INCONCLUSIVE; classify the cause accurately to avoid filing false product defects.

If an emergency override exists, require an authorized actor, reason, scope, deadline, compensating control, and audit trail. Never rely on an unmanaged bypass environment variable to disable gates.

## 29. Controlled waivers and exceptions

A waiver is temporary acceptance of an unmet condition. A valid waiver should record:

- Exempted gate/test/rule.
- Applicable release, commit, or environment.
- Reason and evidence.
- Residual risk and impact.
- Approving risk owner.
- Compensating controls.
- Expiration date or termination conditions.
- Remediation plan and tracking ticket.

Waivers must never apply beyond their approved scope. A staging waiver does not automatically apply to production; a non-critical test waiver must not apply to security gates.

Never permit waivers without an expiration date or owner. When a new release is created, the gate must validate that the waiver remains active and matches the artifact/commit.

## 30. Manual approval in quality gates

Manual approval is appropriate when accepting residual risk or confirming conditions not fully measurable automatically. Approvers need to see:

- Gate verdict and reason codes.
- Required test statuses and coverage.
- Failure/waiver list.
- Risk assessment.
- Evidence links.
- Deployment/rollback plan.
- Approval duration and scope.

Approval does not convert failing tests into passing ones. It documents that an authorized person permitted continuation despite a specific remaining risk. Separate author, reviewer, and risk acceptor when policy requires separation of duties.

## 31. Gate decisions must be explainable

A gate result should follow a clear structure:

~~~yaml
decision:
  gate_id: release-candidate-quality
  gate_version: 3
  verdict: BLOCK
  evaluated_at: "2026-12-11T05:00:00Z"
  source:
    commit: a1b2c3d4
    build_id: build-8421
    artifact_digest: sha256:example
  reasons:
    - code: CRITICAL_TEST_FAILED
      test_id: payment.authorization.denies_other_tenant
      risk: critical
    - code: REQUIRED_EVIDENCE_MISSING
      test_id: migration.verify_data_integrity
  summary: Required critical behavior failed and migration evidence is incomplete.
  policy_owner: quality-engineering
~~~

This example only illustrates structure. The example digest is not real. Real reports must link test results, evidence manifests, risk records, and policy revisions. Never record only a BLOCK verdict without reasons; recipients must know which conditions must be resolved before rerunning.

## 32. Managing gates during parallel test execution

Parallel execution shortens pipelines but complicates aggregation:

- Every shard needs a run/shard/attempt ID.
- The gate must wait for all mandatory shards to complete or time out per policy.
- Never treat a disconnected shard as passing.
- Retried tests must retain first-attempt outcomes.
- Resource namespaces must be separated per shard/worker.
- Aggregators must detect duplicate or missing reports.
- Evidence must link to the exact shard and attempt.

If one shard fails to submit its report, the verdict cannot be PASS simply because other shards are green. Distinguish shards having zero tests due to selection policy from shards that lost reports unintentionally.

For distributed test suites, specify which tests can run in parallel and which depend on ordering or shared fixtures. Isolation policy is an input to the gate, not merely a runner detail.

## 33. Gates when environments or dependencies fail

Infrastructure failures require classification prior to decision:

| Incident | Impact on results | Gate action |
|---|---|---|
| Runner terminated | Test incomplete | Block/inconclusive; rerun on a valid runner |
| Test database unavailable | Required integration tests did not run | Block/inconclusive |
| External sandbox returns 503 | Unknown whether product behavior or dependency issue | Capture traces, triage, and retry with limits |
| Shared namespace contaminated | Outcomes may be invalid | Invalidate run, fix isolation, then rerun |
| Artifact upload failed | Missing mandatory evidence | Inconclusive/block per policy |
| Test report parse error | Execution status undetermined | Block/inconclusive |
| Large clock drift | Timing assertions may be unreliable | Invalidate timing results or rerun |

Never assign product failure when the environment fails prerequisites. Equally, never allow a release through merely because a failure looks like infrastructure if critical tests lack valid outcomes.

## 34. Gates after test retries

Retry policies must be explicit:

- Maximum retry attempts.
- Permitted retry reasons.
- Whether data/resources reset between attempts.
- Whether first attempts remain stored.
- Conditions classifying FLAKY.
- Which risk tiers forbid retries to pass the gate.
- Who holds authority to accept unstable results.

Examples:

| Attempt history | Execution summary | Applicable gate handling |
|---|---|---|
| Passed on first attempt | PASSED | Evaluate remaining conditions |
| Failed then passed, low-risk test | FLAKY | Warn if policy permits |
| Failed then passed, critical test | FLAKY | Block or require risk-owner review |
| All attempts failed with same symptom | FAILED | Block if required |
| Attempt blocked by environment | BLOCKED | Inconclusive; restore environment |
| Retry ran on contaminated data | INVALID_RUN | Do not use results for decisions |

Never look solely at the final exit code. The gate must inspect full attempt history and retry reasons.

## 35. Gates for quarantine

Quarantine prevents a flaky test from halting every pipeline, yet incurs coverage debt. Every quarantined test requires:

- Linked defect/ticket.
- Specific owner.
- Risk tier and reason.
- Start date and expiry.
- Alternative test or control.
- Exempted pipeline scope.
- Plan to restore to the blocking suite.

The gate must alert when quarantines expire or exceed permitted counts. Never use quarantine to hide failing tests long-term, especially tests protecting security, privacy, data integrity, or business-critical flows.

## 36. Gates by risk tier and test portfolio

One organizational approach:

| Risk tier | Mandatory tests | Action on failure | Evidence |
|---|---|---|---|
| Critical | Critical paths, security/data integrity, required contracts | Hard block | Full reports, traces/logs, owner review |
| High | Regressions and integrations in changed areas | Block per policy; limited waivers | Test reports, environment, and impact map |
| Medium | Related component, API, UI, and compatibility | Block if acceptance fails; warning for secondary metrics | Reports and required evidence |
| Low | Smoke, lint, or supporting checks | Warning/soft gate if policy permits | Summary and tickets when needed |

Do not assign a single risk tier to an entire suite and apply the same action to every test. Within one suite there can be both critical and low-risk tests; gates must preserve classification at test/scenario or meaningful group granularity.

## 37. Example: PR changing form validation

The change affects only an input form:

- Unit tests for validation rules.
- Component tests for error states.
- Accessibility tests for labels, error association, and keyboard focus.
- Regression tests for valid form submission.
- Security checks if inputs enter queries or logs.

If unit tests pass while a required accessibility test is NOT_RUN, the gate should not return PASS for the PR if policy requires that check. If accessibility tests are blocked because the runner lacks browser/AT support, return INCONCLUSIVE and require execution in a suitable environment.

## 38. Example: release changing authorization and tenant isolation

Authorization changes carry high impact due to potential data exposure:

- Required allow/deny tests per role.
- Cross-tenant isolation tests.
- API contract and negative tests.
- Regression for legitimate user flows.
- Security scans and policy reviews.
- Evidence containing request IDs, redacted principal/tenant aliases, and responses.

A single critical cross-tenant test failure must hard-block even if 99.9% of other tests pass. If the test is quarantined, an approved risk owner and compensating control are required; never skip automatically due to flakiness.

## 39. Example: schema and data migration

Releases with migrations need dedicated gates:

- Migration runs cleanly on a representative data snapshot.
- Invariants and row counts pass.
- Old/new service versions remain compatible during rollout.
- Rollback/roll-forward tested per plan.
- Lock/downtime stays within approved limits.
- Evidence manifest and checksums are saved.

If integration tests pass while migration verification has not run, the release gate must still block or return inconclusive. Unit tests for migration code do not prove production-like data transforms properly.

## 40. Example: performance gate with invalid measurement

A benchmark reports a 40% latency increase, yet the new runner has lower CPU and a different workload from the baseline. Do not immediately conclude a product regression.

The gate should inspect:

- Runner class and resource limits.
- Workload mix, concurrency, and dataset.
- Warm-up and measurement windows.
- Cache state and dependency versions.
- p95/p99, throughput, and error rate.
- Corresponding baseline.

If measurement conditions are not equivalent, the performance comparison is inconclusive. Rerun under valid conditions before blocking for performance regression, unless independent signals point to an actual bug.

## 41. Example: post-deployment canary gate

After routing a fraction of traffic:

- Track error rate and latency by service/version.
- Compare canary against control/baseline over the same timeframe.
- Monitor business metrics such as checkout completion or payment success.
- Define minimum sample size and time window.
- Halt rollout or roll back if hard thresholds are breached.
- Hold rollout if telemetry is missing or sample size is insufficient.

Never conclude a canary is stable from a single successful request. Equally, do not auto-roll back from a brief metric spike if policy specifies smoothing/windows and no hard safety signal fired.

## 42. Monitoring the quality of the quality gate itself

Gates can be overly sensitive or overly lax. Track:

- False block rate: gate blocked, yet investigation found no product defect.
- Escaped defect rate: severe defects slipping past the gate.
- Inconclusive rate: share of runs lacking evidence or valid environments.
- Flaky rate by risk tier and test owner.
- Gate duration and dependency wait times.
- Waiver count, waiver age, and overdue waiver rate.
- Required test coverage across changed components.
- Rate of invalid runs caused by isolation or artifact issues.
- Reopen/rollback rate post-release.

Do not tune gates solely to cut pipeline duration or reduce red builds. The goal is accurate decisions with reasonable latency. If gates are frequently bypassed, investigate root causes such as unstable tests, under-provisioned environments, or misaligned policies.

## 43. Managing policy changes

Quality gates are technical and business policies requiring versioning:

- Gate ID/version.
- Owner and approver.
- Effective date.
- Applicable stages and repositories/services.
- Thresholds and hard-stop rules.
- Execution status mappings.
- Waiver rules.
- Change history and rationale.

When modifying thresholds, analyze impact on active pipelines and in-flight releases. Never alter thresholds mid-run without recording a policy version. Each verdict must state the exact policy revision applied.

Test new policies in observe/report-only mode before turning them into hard blocks whenever possible. Compare projected verdicts with actual results, review false positives/negatives, and obtain owner approval prior to broad enforcement.

## 44. Quality gate design workflow

1. Identify the decision to protect: merge, promote, deploy, or rollout.
2. Identify change scope and affected assets/flows.
3. Assess inherent risk and residual risk.
4. Select required tests and coverage via impact analysis.
5. Standardize execution statuses and valid run conditions.
6. Define hard gates, soft gates, and inconclusive conditions.
7. Define thresholds, aggregation, and retry policies.
8. Define evidence, isolation, and provenance requirements.
9. Define waivers, approvals, owners, and expiry.
10. Test policy against pass/fail/blocked/flaky scenarios.
11. Deploy, record policy version, and monitor verdicts.
12. Review periodically against defect escapes, false blocks, and shifting risks.

Before enabling a gate, test edge cases: required test skipped, shard missing report, critical test fails despite high pass rate, run on mismatched commit, missing artifacts, cross-contaminated environment, and expired waivers. If policy fails to handle these cleanly, the gate is not ready.

## 45. Troubleshooting quality gates

| Symptom | Possible cause | Action |
|---|---|---|
| Green gate despite critical test failing | Aggregator uses only pass rate or final retry | Add hard-stops by test ID/risk tier and retain attempt history |
| Red gate with no product defect | Infrastructure failure misclassified as product failure | Separate ERROR/BLOCKED/INCONCLUSIVE and triage source |
| Passing test fails to reproduce | Shared state or resource contamination | Inspect isolation manifest and namespaces |
| Gate hangs indefinitely | Required shard/job never finished or lacks timeout | Set deadlines, terminal states, and reason codes |
| Too many waivers | Overly strict policy or unstable test suite | Analyze causes, owners, and expiry; fix root sources |
| Flaky test always passes after retry | Uses only final attempt | Aggregate all attempts and apply risk-based policy |
| High coverage yet bugs escape | Missing risk scenario/requirement mapping | Add traceability and required scenarios |
| Performance gate fluctuates | Inconsistent measurement conditions | Standardize runners, workloads, baselines, and windows |
| Release blocked by missing artifacts | Upload/retention/permission failure | Repair evidence pipeline and verify links |
| Gates differ across branches | Inconsistent policy versions/configs | Pin policy revisions and audit configs |
| Skipped tests go unnoticed | Skips lack reasons or dropped from denominator | Audit required test inventory and skip reasons |
| Untraceable manual overrides | Bypasses outside workflow | Enforce waiver records, owners, expiry, and audit |

## 46. Anti-patterns to avoid

- **Gating solely on pass percentage:** one critical failure can be masked by thousands of passing tests.
- **Treating skipped as passed:** creates illusory coverage.
- **Using only the final retry:** erases flaky signals.
- **Ignoring commit/build identity:** applies evidence to the wrong artifact.
- **Treating cross-contaminated runs as valid:** creates false passes or false failures.
- **Lumping all errors into product defects:** distorts triage and metrics.
- **One gate for every stage:** slows down PRs or under-controls releases.
- **No risk classification:** treats every test as equally critical.
- **Indefinite quarantine:** creates prolonged coverage holes.
- **Waivers without owner/expiry:** exceptions become implicit norms.
- **Hard-gating every warning:** generates noise and incentivizes bypasses.
- **Failing open when critical signals are missing:** releases without evidence.
- **Omitting reason codes/policy versions:** makes verdicts unexplainable.
- **Measuring performance against mismatched baselines:** draws false regression conclusions.
- **Auto-closing gates when a shard has not reported:** skips unfinished tests.

## 47. Quality gate definition checklist

**Scope and risk**

- [ ] Gate defines the stage and decision being protected.
- [ ] Change impact and risk tiers are documented.
- [ ] Required tests are selected based on requirements, dependencies, and risk.
- [ ] Critical behaviors have dedicated hard-stop rules.

**Execution and isolation**

- [ ] Execution statuses are standardized and distinct from gate verdicts.
- [ ] Skipped, not run, blocked, inconclusive, and flaky are never counted as pass.
- [ ] Runs bind to the exact commit, build, and artifact.
- [ ] Isolation manifests/resource namespaces are valid.
- [ ] Parallel shards and retries retain per-attempt history.

**Evidence and policy**

- [ ] Required reports/artifacts are uploaded with proper access controls.
- [ ] Gate defines hard gates, soft gates, and inconclusive conditions.
- [ ] Thresholds and aggregation rules have owner approval.
- [ ] Waivers include reason, risk owner, expiry, and compensating controls.
- [ ] Verdicts carry reason codes, policy version, and input snapshot.
- [ ] Manual approvals are audited.

**Operations and improvement**

- [ ] Gates have timeouts and handling for disconnected dependencies.
- [ ] False blocks, escaped defects, flakiness, and waivers are tracked.
- [ ] Policies are versioned and periodically reviewed.
- [ ] Gate test scenarios run before enabling hard blocks.
- [ ] Regression, post-deploy, and rollback conditions are linked.

Defining quality gates from execution status and risk enables pipelines to make decisions backed by trustworthy evidence rather than a simple green/red indicator. Verify runs and isolation first, distinguish all execution statuses, apply hard stops to critical behaviors, scope tests by change impact, and evaluate residual risk under a versioned policy. When verdicts include reason codes, evidence, owners, and controlled waivers, the team knows exactly why a change proceeded or stopped and can refine the gate from real defects.
