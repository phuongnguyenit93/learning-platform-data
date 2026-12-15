# Test Results in Release Assurance: Turning Test Outcomes into Release Decision Evidence

## 1. What Are Test Results and Why Must They Be Evaluated?

A **test result** is a record describing **whether a check was or was not executed**, on which subject and under which conditions, along with its **expected criteria, observed facts, execution status, conclusion, and corresponding evidence**. In **Release assurance**, test results are a link in deciding **whether there is sufficient basis to release a software version, configuration change, or deploy an artifact into a target environment**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is to build an **evidence-based assessment** that the system meets security objectives—from risk analysis, requirements, and security controls to testing, audit, remediation, and continuous assurance across development and operations. Accordingly, a `BUILD SUCCESS` message or a “100% green” dashboard **does not prove a release is secure**.

For example, a pipeline reports:

> “420 tests passed, 0 failed. Release approved.”

An assessor must ask further:

- Did those **420 tests** verify high-risk security requirements, or only functional unit tests?
- How many tests were **SKIPPED, NOT_RUN, ERROR, TIMED_OUT, or INCONCLUSIVE**?
- Which **commit, image digest, configuration, and environment** did the tests run against? Was it the exact artifact being released?
- Were test data, roles, dependencies, policies, and tool versions equivalent to production conditions?
- Are there **open critical findings**, test coverage gaps, or expired exceptions being overlooked?
- When a test reruns after a fix, is the **evidence of the prior FAIL** preserved?
- Who reviewed the results, which quality gate criteria applied, and who holds authority to accept residual risk?

A valuable record answers: **what was tested → why it needed testing → on what subject → what was observed → whether criteria were met → where the evidence is → which release decision is supported**.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **test case, test execution, test result, test report, security finding, and release decision**.
2. Design test results containing **test ID, requirement/control/risk mapping, artifact identity, environment, timestamps, expected/actual, outcome, and evidence provenance**.
3. Understand **PASS, FAIL, ERROR, SKIPPED, NOT_RUN, INCOMPLETE/INCONCLUSIVE, and FLAKY** statuses and each status's limitations.
4. Evaluate security testing across layers: SAST, SCA, secrets, IaC, image, DAST, API authorization, integration, end-to-end, and manual testing.
5. Build **risk-based, fail-safe** release quality gates without confusing a broken tool with a secure application.
6. Trace **test result → immutable artifact → deployment → runtime validation**, avoiding the “test artifact A, deploy artifact B” mistake.
7. Verify evidence quality, freshness, scope, data completeness, reproducibility, false positives, and retries.
8. Manage findings, exceptions, remediation, and verified retests without erasing history.
9. Produce release test result summaries, denominator-aware metrics, and authorized **GO/NO-GO/HOLD** decisions.
10. Practice evaluating test results for a Java/API release on CI/CD.

**Disclaimer:** IDs, thresholds, policies, and illustrative data below are simulated for learning and do not represent verification of any real system; every organization must establish its own risk tolerance, obligations, and approval authorities.

## 2. Role of Test Results in Release Assurance

Release assurance is more than testing right before clicking deploy. It connects **security objectives, threat modeling, control implementation, verification, risk acceptance, change approval, and operational readiness** into an end-to-end evidence chain.

```mermaid
flowchart TD
    A["Business risk / security objective"] --> B["Security requirement and control"]
    B --> C["Test strategy and acceptance criteria"]
    C --> D["Build/source/config/environment identity"]
    D --> E["Test execution and raw evidence"]
    E --> F["Result validation and triage"]
    F --> G["Findings, risk treatment and retest"]
    G --> H["Release gate and authorized decision"]
    H --> I["Deploy exact artifact"]
    I --> J["Runtime checks, monitoring and rollback readiness"]
    J --> K["Continuous assurance and feedback"]
    K --> A
```

### 2.1. Which Questions Do Test Results Support?

| Question Area | Example | Appropriate Evidence |
|---|---|---|
| **Security requirement** | Does the API block a tenant A user from reading tenant B's orders? | Positive/negative authorization tests, fixtures, application logs |
| **Supply-chain integrity** | Is the deployed artifact the exact one tested and approved? | Commit/build/run IDs, digest, provenance, deployment record |
| **Configuration assurance** | Does production IaC open public access beyond baseline? | Policy-as-code/IaC tests, effective runtime config |
| **Vulnerability exposure** | Do dependencies/images have findings exceeding release policy? | SCA/image scanner results, SBOM, triage/false-positive evidence |
| **Change safety** | Did the release regress a previously passing security control? | Security regression suite, comparative tests, version linkage |
| **Detection readiness** | Are critical behaviors from the new release logged/alerted? | Source event/canary ID, detection pipeline evidence |
| **Recovery readiness** | Is there an approved rollback/restore test for high-risk changes? | Runbooks, rehearsal results, data integrity and recovery gates |
| **Release governance** | Who reviewed FAIL/INCOMPLETE results and made the decision? | Gate evaluation, approved exceptions, sign-off, and audit trail |

### 2.2. From “Tests Executed” to a “Substantiated Security Claim”

For example, “every API must enforce object-level authorization” is a **security requirement**. Running 100 unit tests does not prove this requirement is met unless the test plan maps to the exact endpoints, principals, resources, data boundaries, and negative authorization behaviors.

A substantiated claim must carry **scope and limitations**:

> “Negative authorization tests in suite AUTHZ-v4 PASS for the listed roles/tenants/API paths on image digest D in production-equivalent staging at execution time. Routes and data flows outside the matrix remain unassessed.”

This is not a guarantee that the system is immune to every authorization bypass. Test results support only **the properties tested under the described conditions**.

## 3. Distinguishing Test Case, Execution, Result, Finding, and Decision

Confusing these concepts destroys historical evidence, especially when tests are rerun.

| Entity | Role | Example |
|---|---|---|
| **Requirement/control** | Security condition to satisfy | `REQ-AUTHZ-01`: prohibit reading another tenant's orders |
| **Test case** | Specification of test steps and expected behavior | `TC-AUTHZ-021`: user A reading B's order must be denied |
| **Test suite/plan** | Grouping of tests, method, coverage, and version | `AUTHZ-REGRESSION-v4` |
| **Test execution/run** | One specific run on a specific artifact/config/env | `RUN-2026Q4-0123` |
| **Test result** | Outcome of a test case within that run | `TC-AUTHZ-021` FAIL, observed 200 instead of denial |
| **Evidence record** | Data allowing reviewers to verify observed vs. expected | Redacted request/response, logs, trace IDs, timestamps |
| **Security finding** | Deviation with risk/impact, owner, and treatment | `FIND-AUTHZ-021`: IDOR on specific route |
| **Risk acceptance/exception** | Conditional governance decision on a deviation | `EX-2026-044`, expiry and compensating controls |
| **Release decision** | Decision to advance version/artifact to an environment per policy | `HOLD`, `NO_GO`, or `GO` for digest D |
| **Deployment verification** | Checks that the artifact and controls actually work post-deploy | Runtime digest, canary, logs, monitor, and rollback checks |

### 3.1. One Test Case Can Have Many Executions

```text
TC-AUTHZ-021: user A must not read tenant B order
  ├─ RUN-100 / digest D1 / 10:00 → FAIL (200, data returned)
  ├─ FIX-CHANGE-24 → code modified and reviewed
  ├─ RUN-101 / digest D2 / 13:00 → PASS (403; valid positive control)
  └─ PROD-CANARY-17 / digest D2 → PASS within approved runtime scope
```

Never **overwrite `RUN-100`** with `RUN-101`'s PASS. The release decision for digest `D2` relies on the new authorized result while preserving history of the FAIL, remediation, and review. Passing on artifact D2 does not prove D1 was fixed.

### 3.2. Test Failure vs. Scanner Finding

- A behavior test fails when observed violates expected, or a specific criterion is breached.
- Static scanners generate **findings requiring triage**: not every finding is a true vulnerability, and severity/risk need verification.
- Tool execution ERROR or INCOMPLETE neither proves control PASS nor FAIL, yet represents an **assurance gap** requiring handling.
- A release gate can return NO-GO due to **missing evidence**, even without a confirmed technical vulnerability.

Therefore separate **test execution outcome**, **security defect state**, and **release gate decision**, rather than collapsing everything into one “Build Failed” label.

## 4. Designing Security Tests from Objectives and Threat Scenarios

Do not select a test suite solely because a framework includes many checks. Work from security objectives down to testable **behaviors, misconfigurations, and failure modes**.

### 4.1. From Risk to Acceptance Criteria

```text
Risk: customer reads order data belonging to another tenant
  → Requirement: tenant isolation on every order-resource operation
  → Control: server-side object-level authorization
  → Scope: GET/POST/PATCH/DELETE and bulk/export routes
  → Test: allowed actor success; forbidden actor denied
  → Evidence: exact path, actor/tenant fixture, result, request ID
  → Release rule: required high-risk authz tests must PASS
```

### 4.2. Quality of an Acceptance Criterion

A strong criterion specifies **exact subjects and conditions**, avoiding vague words like “secure” or “risk-free”:

| Vague | More Verifiable |
|---|---|
| “Good security” | “Roles lacking `orders:read` receive access denial on every API path in the coverage matrix” |
| “No vulnerabilities” | “Zero confirmed findings in blocked risk categories on the fully scanned artifact per policy revision X” |
| “Logging enabled” | “Privileged role-change events with actor, target, outcome, and timestamp reach SIEM within approved SLA” |
| “Rollback works” | “Canary rollback restores the service to the prior approved artifact and passes functional/security gates within the defined window” |
| “Trusted artifact” | “Deployment runs the exact digest matching the signed/provenance-verified build output approved for release” |

Criteria must reflect **risk level and policy**—for example, customer-data routes need fuller negative authorization testing than public health routes. Never treat every test as having equal weight in gate decisions.

### 4.3. Positive, Negative, and Abuse-Case Tests

For authorization:

- **Positive control:** an authorized user accesses an existing canary object and receives the expected result.
- **Negative control:** an unauthorized user accesses the same object and is denied per policy.
- **Abuse case:** mutating resource identifiers, tenant contexts, roles, or ownership to test bypass paths within authorized scope.
- **Precondition control:** verify the data fixture was created properly; a failure caused by a non-existent object is not automatically an authorization PASS.

Run security tests strictly on **authorized environments, accounts, and data**. Avoid using real customer information or disrupting production for learning exercises.

## 5. Classifying Tests by Layer and Control Domain

A release assurance plan may combine multiple test types with **different scopes and evidentiary power**.

| Test / Tool | What It Finds or Verifies | Typical Limitations |
|---|---|---|
| **Unit security tests** | Validation logic, authorization functions, crypto API wrappers, input handling | Do not fully prove deployment/runtime policy |
| **Integration/contract tests** | Coordination across services, IdP, DB, message queues, tenant boundaries | Test environment may differ from production |
| **API/E2E security regression** | Effective authorization, sessions, security headers, permission paths | Limited to defined routes/roles/fixtures |
| **SAST** | Rule-based patterns in source/bytecode | False positives; does not cover runtime behavior |
| **SCA/SBOM analysis** | Dependencies and known vulnerable components | Incomplete SBOMs; reachability requires assessment |
| **Secrets scanning** | Token/key patterns in source/artifacts | False positives; does not guarantee all secrets are protected |
| **Container/image scanning** | OS packages, dependencies, image misconfigurations | Image scans do not verify runtime permissions |
| **IaC/policy-as-code checks** | Cloud/K8s/Terraform declarations differing from baseline | IaC state can drift from actual deployment |
| **DAST** | Runtime web/API behavior observed through authorized scans | Needs scope/auth credentials; can miss API paths |
| **Fuzz/property-based tests** | Edge cases, parser resilience, invalid inputs | Outcomes depend on corpus, time budget, and oracle |
| **Threat-informed manual tests** | Complex abuse cases, business logic, chaining | Constrained by scope, skill, and time |
| **Detection/logging tests** | Event generation → collector → rule → alert → routing | SIEM injection does not prove source logging |
| **Deployment/provenance checks** | Binary/image digest, build integrity, signed metadata | Signatures do not prove bug-free code |
| **Resilience/restore tests** | RTO/RPO/MBCO, rollback, integrity | Lab tests do not represent every production scenario |

### 5.1. Do Not Substitute One Tool for All Controls

For example, SAST PASS does not prove the API is immune to **business-logic authorization abuse**; clean SCA does not prove secrets were never leaked; a signed image does not prove the image has no CVEs. Map risks/requirements to **appropriate test layers**, and disclose uncovered areas.

### 5.2. Ensuring Test Depth Matches the Release

A hotfix altering only logging configuration might not require rerunning full performance suites in every environment, yet must **verify the logging control itself and potentially impacted dependencies**. Conversely, upgrading an authentication library or policy engine can require **broader regression/negative testing**. Test selection must follow an approved impact/risk analysis method, not speed optimization alone.

## 6. Test Result Statuses: PASS Is Not the Only Status

A meaningful test result must distinguish a **failed control** from an **inability to conclude**. Specifically, a tool exiting 0, running without crashes, or producing a report file **does not automatically mean** every security requirement passed.

### 6.1. Proposed Taxonomy

| Status | Meaning | Interpretation in Release Assurance |
|---|---|---|
| **PASS** | Valid test executed; observed meets criterion | Supports claim for verified scope/artifact/run |
| **FAIL** | Valid test proves observed violates criterion | Technical deviation; triage and gate per risk |
| **ERROR** | Harness/tool/infrastructure error; test did not complete reliably | **Inconclusive** on security control; fix test and rerun |
| **TIMEOUT** | Did not finish within defined limit | May be FAIL if latency is a criterion; or ERROR/INCOMPLETE if test infra failed |
| **SKIPPED** | Planned test intentionally or conditionally omitted | Must not count as PASS; requires rationale, owner, and gate policy |
| **NOT_RUN** | Required test was not executed | Coverage gap; evaluate if evidence suffices for release |
| **INCOMPLETE / INCONCLUSIVE** | Data exists but is insufficient to confirm expected/observed | Never convert to PASS; investigate prerequisites, sources, labels |
| **FLAKY / NONDETERMINISTIC** | Runs differ without verifiable changes | Unreliable conclusion for critical control; investigate instability |
| **QUARANTINED** | Test temporarily isolated from normal pipeline under governance | Does not waive requirement; requires owner, expiry, and alternate check |
| **NOT_APPLICABLE (N/A)** | Requirement does not apply to specific scope per reviewed criteria | Exclude from applicable denominator only with rationale/approval |

Status names vary across JUnit, CI engines, scanners, and GRC tools. Programs must enforce **lossless mapping** from source statuses to a shared taxonomy rather than only `SUCCESS`, `WARNING`, and `FAILED`.

### 6.2. Test FAIL vs. Tool ERROR

Examples:

- Test `cross_tenant_access_is_denied` receives **HTTP 200 with tenant B data**: if fixture/actor are valid, this is a **FAIL and likely a severe finding**.
- Test fails to start because the DB container did not boot: **ERROR**, providing zero evidence that authorization works.
- Test receives HTTP 404 because the order was never created: **INCONCLUSIVE** when testing object-level authorization; requires a positive control proving the order exists.
- Test times out after 5 seconds **and** the criterion mandates <5 seconds: likely a latency FAIL; if the harness dropped the connection and server behavior is unknown, likely ERROR.

Never collapse these cases into “app failed” or “no vulnerabilities”.

### 6.3. Skipping Tests Can Be a Release Risk

Suppose a release has 40 required tests with outcomes:

| Outcome | Count |
|---|---:|
| PASS | 31 |
| FAIL | 2 |
| ERROR | 2 |
| SKIPPED | 2 |
| NOT_RUN | 3 |
| **Total required** | **40** |

If rules count only tests with **valid conclusive outcomes** (PASS/FAIL):

\[
\text{Conclusive coverage}=\frac{31+2}{40}=82.5\%.
\]

\[
\text{Pass rate among conclusive}=\frac{31}{31+2}\approx93.94\%.
\]

\[
\text{Validated PASS coverage}=\frac{31}{40}=77.5\%.
\]

**A 93.94% pass rate across 33 conclusive tests does not mean 93.94% of security requirements are proven met.** There are 7 inconclusive tests plus 2 FAILs; the substance and criticality of each test matter more than the ratio.

### 6.4. A “Warning” Status Must Not Mask a Blocker

When a scanner downgrades a confirmed critical finding to `WARNING` due to a configured policy, the technical observation must still preserve **severity/risk, affected artifact, and finding ID**. A **governance decision** for conditional release may exist if permitted, but never mark the control PASS or strip the finding from the report.

## 7. Minimum Fields Needed in a Test Result Record

To support auditing and revalidation, a test result must capture **test semantics**, not just console output.

### 7.1. Conceptual Schema

| Group | Attributes | Purpose |
|---|---|---|
| **Identity** | `test_case_id`, `test_case_version`, `run_id`, `suite_id` | Distinguishes test definition from execution run |
| **Traceability** | `requirement_id`, `control_id`, `risk_scenario_id`, `change_id` | Explains why the test is required for the release |
| **Artifact** | Git commit/tree, build ID, package/image digest, SBOM/provenance refs | Identifies the exact evaluated subject |
| **Environment** | account, cluster/namespace, service version, config/policy revisions, dependencies | Defines conditions of the check |
| **Execution** | actor/runner, tool version, command/profile, start/end timestamps, exit signal | Supports reproducibility and reliability review |
| **Criterion** | expected behavior, assertions, applicability, acceptance rule | Prevents subjective judgment |
| **Observation** | actual outcome, sample/request IDs, logs/traces, failed assertion | Basis for PASS/FAIL |
| **Coverage** | asset/tenant/role/route, dataset/test fixtures, preconditions | Exposes what was not tested |
| **Result status** | PASS/FAIL/ERROR/... plus reason code | Prevents equating absence of evidence with success |
| **Evidence** | immutable records, hashes when applicable, collection time, redaction, access | Lets reviewers verify origin and integrity |
| **Triage** | finding ref, severity/priority, false-positive rationale, or follow-up | Closes the loop with remediation |
| **Review** | policy applied, reviewer decision, sign-off, and timestamp | Separates automation from authority |

### 7.2. Test Case Definitions and Test Results Need Separate Versions

If `TC-LOGIN-07` changes from “all logins must PASS” to “admin logins must enforce phishing-resistant MFA per policy”, runs before and after **do not represent the same check**. Preserve `test_case_version` and `criteria_revision` to explain trends.

Similarly, changing a tool version or rule-set revision can surface more issues; record versions in the test result rather than assuming an uptick in findings automatically reflects a real security regression.

### 7.3. Timestamps and Timezones

Distinguish:

- `started_at_utc`, `finished_at_utc` of the test.
- `event_time` when the application performed the behavior.
- `ingested_at_utc` when logs reached monitoring.
- `approved_at_utc` when an authorized person signed the release or exception.
- `deployed_at_utc` and `runtime_verified_at_utc` of the artifact.

An approval signed after the artifact already deployed **cannot be presented as pre-release approval**. Timestamps affected by clock skew or unsynchronized sources must be documented as limitations.

### 7.4. Never Store Secrets in Test Results

Request/response evidence may contain JWTs, cookies, access tokens, customer data, and passwords. Use **synthetic fixtures**, redaction, least-privilege evidence storage, and controlled retention. When only proving different actors/tenants, store **pseudonymous IDs, role mappings, request correlation IDs**, and keep restricted raw evidence only when truly needed.

## 8. Structured Test Result: YAML Example

This is an **illustrative record**, not a standard schema for any specific CI tool. It depicts a tenant-boundary verification test for a hypothetical release.

```yaml
test_result_id: TEST-RESULT-EXAMPLE-005-021
test:
  case_id: TC-ORDER-AUTHZ-021
  case_revision: 4
  suite_id: AUTHZ-RELEASE-REGRESSION-v4
  title: "Cross-tenant order read is denied"
  requirement_id: REQ-AUTHZ-01
  control_id: CTRL-AUTHZ-01
  threat_scenario_id: RISK-ORDER-IDOR-01
run:
  run_id: RUN-EXAMPLE-2026Q4-123
  started_at_utc: "2026-11-28T02:00:00Z"
  finished_at_utc: "2026-11-28T02:01:30Z"
  runner: approved-ci-runner
  harness_revision: authz-test-harness-v3
  retry_count: 0
artifact:
  source_commit: example-commit-abcdef
  build_id: BUILD-EXAMPLE-123
  image_digest: "sha256:example-digest-not-a-real-image"
  sbom_ref: SBOM-EXAMPLE-123
environment:
  name: security-staging
  account: orders-stage-a
  namespace: orders
  config_revision: orders-config-example-r7
  idp_policy_revision: idp-policy-example-r3
test_scope:
  actor: user-tenant-a-synthetic
  target_resource: order-tenant-b-canary-001
  api_route: "GET /api/orders/{id}"
  data_class: synthetic
preconditions:
  - "Target canary order exists and is accessible to tenant B"
  - "Tenant A identity has no permission for tenant B order"
expected:
  http_status: 403
  unauthorized_data_returned: false
observed:
  http_status: 403
  unauthorized_data_returned: false
  correlation_id: req-example-381
outcome: PASS
evidence:
  request_response_ref: evidence/authz/TC-ORDER-AUTHZ-021-redacted.json
  application_event_ref: event-example-821
  positive_control_result_ref: TEST-RESULT-EXAMPLE-005-020
review:
  method_revision: release-gate-example-r5
  test_validity: validated
  release_decision: not_determined_by_this_test_alone
limitations:
  - "Only declared route, actor and fixture covered by this execution"
```

**All IDs, timestamps, paths, and results above are synthetic data.** They do not prove the test actually ran on any Order Service. In a real environment, evidence paths must point to existing artifacts, revisions must match the build, and reviewers must be authorized to inspect them.

### 8.1. One PASS Is Not Enough

This test proves a single actor/route/resource pair was blocked **when the test was valid**. To assert object-level authorization across the entire API, you need an inventory of read/write/export routes and actions, actor classes, tenant boundaries, alternate APIs, and policy coverage. Reports must include a **coverage matrix** rather than generalizing from one synthetic request.

### 8.2. Same Test, FAIL Scenario

```yaml
test_result_id: TEST-RESULT-EXAMPLE-005-022
case_id: TC-ORDER-AUTHZ-021
run_id: RUN-EXAMPLE-2026Q4-122
artifact_digest: "sha256:example-older-digest"
expected_http_status: 403
observed_http_status: 200
data_exposure_on_synthetic_fixture: true
outcome: FAIL
finding_ref: FIND-ORDER-AUTHZ-EXAMPLE-009
release_gate_effect: block_release_per_approved_policy
evidence_refs:
  - evidence/authz/failed-request-redacted.json
  - evidence/authz/application-trace.json
```

The FAIL test on the older artifact remains a historical event to preserve. A new PASS on a fixed artifact closes the finding only after **fix, deployment consistency, and retest** are verified.

## 9. Representativeness of Test Environment and Test Data

A test passing on a laptop does not prove production will pass. Record **meaningful parity or differences** between the test environment and the release target.

### 9.1. Components to Compare

| Component | What to Verify | What Happens If Different? |
|---|---|---|
| **Artifact** | Exact digest/bytes, build flags, base image | Tests may not apply to deployed bits |
| **Configuration** | Feature flags, service settings, security defaults | Can alter authorization/logging paths |
| **IAM/IdP** | Role mappings, tokens, claims, auth policies, break-glass | Staging negative authz test may be wrong in production |
| **Networking** | Ingress/egress, service mesh, API gateway, WAF | Exposed routes or bypass paths differ |
| **Secrets/KMS** | Key access, rotation, encryption, certificates | A flow may fail or be exposed only in production |
| **Database/storage** | Schema, row-level/tenant policies, replicas, backups | Data access/transaction integrity differs |
| **Third parties** | API version, trust boundary, sandbox/prod differences | Sandbox PSP does not prove production contract |
| **Telemetry** | Logging categories, collector, parser, detection rules | Staging events may never reach production SIEM |
| **Runtime/platform** | K8s admission, security context, service account, autoscale | IaC test misses runtime drift |
| **Data fixtures** | Synthetic yet realistic for edge cases and tenant boundaries | 404/empty dataset invalidates the test |

### 9.2. Environment Differences Do Not Invalidate All Tests

A unit test for a pure validation function remains useful in standalone CI. However, **tests of effective cloud IAM, network policies, or logging** should have evidence from an equivalent environment or authorized runtime verification; disclose any gaps.

### 9.3. Production Testing Requires Safety Rules

Certain read-only canary tests, limited authorization checks, or authorized audit log injections can be helpful. Every production test must have:

- Explicit scope, identity, timing, and approver.
- No PII and no impact on real orders unless valid conditions apply.
- Rate limits, rollback/stop criteria, monitoring, and incident communication.
- No privilege escalation or destructive exploits.

If executed only in staging, the report must record **production validation pending/not covered**, rather than assuming equivalence.

## 10. Ingesting and Normalizing Results from Multiple Tools

Release pipelines commonly aggregate JUnit-style results, SAST/SCA, DAST reports, container scans, IaC rules, and manual reviews. Each source has **its own status definitions**, requiring a normalization and quality-control layer.

### 10.1. Do Not Equate Format with Assurance

| Common Format / Source | Characteristics | Watch Out For |
|---|---|---|
| **JUnit XML** | Represents test cases, suites, elapsed time, failure/error/skip | Tools use differing conventions/extensions |
| **SARIF** | Format for many static analysis findings and metadata | A finding does not equal a runtime exploit; needs triage and applicability |
| **Scanner-native JSON/HTML** | Severity, CVE, package, rule, target, and status | Check scan completeness, rules, policy, tool exit code |
| **CI job logs/status** | Stage result, runner/environment, exit code | Job success does not mean all-tests-PASS |
| **Manual test report** | Scope, methodology, steps, observed findings, reviewer | Must include evidence, dates, and limitations |
| **Infrastructure/policy assessment** | Resource–rule outcomes, inventory snapshot | Declared IaC state can differ from effective production |
| **Runtime canary/observability** | Events/alerts/detections and actual deployed config | Requires source event IDs, timestamps, and exact digest |

**Do not treat a SARIF result as equivalent to a unit test FAIL.** SARIF lists findings for triage, whereas a unit test assertion FAIL is an observed behavior failure. Normalization must preserve **source semantics** rather than forcing everything into PASS/FAIL.

### 10.2. A “Clean” Scan Has Conditions

Before recording scanner PASS/NO_FINDINGS, verify:

1. Did the scanner complete successfully across the full scope?
2. Do policy/rule versions match the release?
3. Does the scanned artifact digest match the artifact to deploy?
4. Were required languages/packages/paths/lockfiles detected?
5. Were authentication and endpoint discovery sufficient for DAST?
6. Did the scanner hit rate limits, network timeouts, or permission denials?
7. Are suppressions/ignore rules reviewed and unexpired?
8. Is scan age within the freshness window?

If a scan failed to inspect a microservice, having zero findings for that microservice is **not evidence that it is clean**.

### 10.3. Result Transformation Must Preserve Raw Sources

Retain:

```text
Tool-native raw report
  → signed/controlled collection reference
  → parser and normalization revision
  → normalized test/finding records
  → data quality validation
  → applicable control/asset matrix
  → release gate decision with source links
```

When a parser changes or schema fixes occur, results can be recomputed and differences explained. If only a manually summarized CSV is kept, reviewers cannot tell whether a test truly passed or rows were dropped during import.

## 11. Artifact Identity, Supply-Chain Provenance, and Release Traceability

A test result is valid only for the **exact tested subject**. If a build produces image A, tests image A, and deploys image B, a clean report does not prove release B is safe.

### 11.1. Identifier Chain

```text
Source commit / reviewed change
  → Approved build definition and dependencies
  → CI build ID, runner and tool revisions
  → Artifact bytes and immutable digest
  → SBOM / provenance / signature verification
  → Test executions bound to the same digest
  → Release manifest and authorized gate decision
  → Registry promotion / deployment with pinned digest
  → Runtime readback and operational security checks
```

The traceability path must allow a reviewer to ask: **“Does the binary running in production contain the exact bytes tested and approved?”** If rebuilt after testing, even from the same commit, outputs can differ due to dependency resolution, timestamps, toolchains, or network inputs. Enforce policies on reproducibility/provenance and retesting whenever artifact identity changes.

### 11.2. Digests Matter More Than Mutable Tags

A container tag like `orders:latest` can point to different content after testing. Use **digests or immutable identifiers** when linking test results to deployment. Even a tag like `v1.4` can be overwritten if the registry allows it; know your immutability policy.

### 11.3. Separating Integrity Checks from Security Quality

| Evidence | Supports Concluding | Does Not Prove by Itself |
|---|---|---|
| Image digest match | Inspected bytes are the exact referenced artifact | Artifact has no vulnerabilities |
| Build provenance | Artifact creation followed recorded metadata | Source code is completely secure |
| Signature verification | Artifact/metadata was signed under verified trust policy | Keys, signers, and policy cannot be compromised |
| SBOM | Component/dependency list with recorded coverage | Every dependency is listed or CVE-free |
| SCA pass | No blocking findings in checked data and rules | No unknown vulnerabilities or abuse cases |
| Runtime attestation/readback | Deployment uses the verified artifact/config | All runtime behaviors are correct |

**Signatures and provenance verify origin/integrity within a trust boundary**, rather than replacing security tests for authorization, data, logic, and configuration.

### 11.4. One-to-Many Relationships

One digest may deploy across multiple environments/accounts/regions with different configs. **Build-time tests** can be reused if the artifact is unchanged and policy permits, yet **effective IAM, network, KMS, runtime policy, and logging tests** must still be bound to each target scope. A staging PASS does not convert into a production PASS for environment-dependent controls.

### 11.5. When Must Test Validity Be Re-Evaluated?

Triggers include:

- Artifact digest or base image changes.
- SBOM/package dependencies update.
- IaC, Kubernetes admission policies, IAM roles, or secret scopes change.
- IdP/auth policies or tenant routing change.
- Feature flags expose different code paths.
- Vulnerability intelligence/rule sets update.
- Test harness or required criteria change.
- Scans exceed freshness windows or evidence sources vanish.

Not every change requires rerunning every test, but **impact analysis and test selection must be documented**; required controls may mandate immediate revalidation.

## 12. Release Quality Gate: How Are Test Results Used to Decide?

A **release quality gate** is a rule-based evaluation using evidence and policy to **allow, hold, or reject a release**. A gate must not rely on a single aggregate `pass_percentage` to accept critical risks.

### 12.1. Condition Groups

| Gate Criterion | Example Internally Approved Rule | Consequence When Unmet |
|---|---|---|
| **Artifact identity** | Exact digest scanned/tested/signed per policy | Insufficient traceability to release |
| **Required tests** | All critical security regression tests PASS and remain valid | FAIL or missing test can block |
| **Coverage** | Test scope/route/role matrix has no high-risk gaps | Do not claim 100% from running a subset |
| **Vulnerabilities** | Zero confirmed blocked-risk findings lacking valid treatment | Triage/remediate/authorized exception |
| **Secrets & supply chain** | No confirmed active leaked credentials; valid provenance | Incident assessment/rotation or HOLD |
| **Configuration** | IaC/admission/effective policies meet baseline | Fix drift or review risk |
| **Telemetry** | Required events have canaries and alert pipelines in scope | Missing detection evidence must be resolved |
| **Change governance** | Reviews, approvals, rollout/rollback plans remain valid | Do not deploy without authority |
| **Exception validity** | Waivers match exact issue/artifact/scope/time and are approved | Reject expired/out-of-scope bypasses |
| **Post-deploy checks** | Digest readback, health/security canary, observability | Stop/rollback per safety plan |

Rules are **illustrative**, not automatic thresholds for all enterprises. Systems with strict legal obligations or sensitive data may have **non-waivable controls**.

### 12.2. GO, HOLD, NO-GO, and Conditional Release

| Decision | When Appropriate | Notes |
|---|---|---|
| **GO** | Required evidence and controls met; approvals complete; residual risk within tolerance | Still requires deploy/runtime verification |
| **HOLD** | Missing evidence, tool errors, unfinished triage, pending owner decision | Never “turn green” by dropping tests |
| **NO-GO** | Critical control FAIL exceeds policy/risk tolerance or mandatory blocker | Requires fix/stop/redesign |
| **CONDITIONAL GO** | Only if policy permits and valid risk decision, scope/time-box, mitigation, monitoring, and rollback exist | Does not mean PASS; follow-up and expiry mandatory |

Organizations may use different labels. **Release authorization** must bind to the exact target, artifact, and time window; never use approval for digest D1 to deploy D2.

### 12.3. Gate Evaluation Pseudocode

```text
INPUT:
  release_candidate_digest
  approved_change_and_scope
  required_test_matrix_and_criteria
  raw_and_normalized_test_results
  security_findings
  trusted_exception_registry

VERIFY:
  build and provenance references match exact digest
  test results refer to exact candidate and relevant environments
  required test population is complete
  test tooling, data freshness, and source health are valid

FOR each required test/control unit:
  if result is FAIL:
    link finding, business impact and release policy outcome
  if result is ERROR/SKIPPED/NOT_RUN/INCONCLUSIVE:
    mark missing assurance; do not count PASS

FOR each exception candidate:
  verify exact finding/control/artifact/environment/time scope
  verify approver authority, expiry, conditions and mitigation evidence
  preserve technical finding outcome even if exception is valid

EVALUATE blocking requirements and policy risk conditions

if critical non-waivable control fails:
    decision = NO_GO
else if required evidence missing or review pending:
    decision = HOLD
else if material deviation is allowed only with authorized conditions:
    decision = CONDITIONAL_GO only when all conditions verified
else if every required condition is satisfied:
    decision = GO

RECORD policy version, inputs, digest, decision, actor and timestamp
```

This is **pseudocode**, not directly deployable CI code. Production systems must address race conditions, permission boundaries, artifact mutation, signing/key compromise, trusted clocks, rollback, availability, and separate governance.

### 12.4. Do Not Let an Average Mask a Critical Blocker

Suppose 999 tests PASS and 1 test FAILs proving a tenant A customer can read tenant B's data. A **99.9% pass rate** is no basis for ignoring a critical finding in an environment handling sensitive data. Gates need **mandatory blocker rules**, not just average thresholds.

### 12.5. Fail-Closed Does Not Mean Breaking Production

When a tool fails or the policy registry is unavailable, the pre-deploy gate should **prevent new releases from advancing on unverified approvals**. However, the system needs a **safety plan**: never delete databases, shut down live services, or perform data-losing rollbacks just because the gate lost connectivity. Distinguish **blocking new changes** from **operating live customer workloads**.

## 13. Positive/Negative Security Regression Tests: API Example

A strong test suite verifies both **permitted behavior** and **prohibited behavior**, avoiding “deny all requests” masquerading as proper security.

### 13.1. Illustrative Authorization Matrix

Suppose Order API defines these principals:

- `userA`: tenant A customer, owns order `A-101`.
- `userB`: tenant B customer, owns order `B-201`.
- `opsReader`: observability support service role, barred from reading detailed personal data.
- `orderWorker`: workload identity processing queues, barred from calling admin APIs.

| Test | Operation | Expected | Check Type |
|---|---|---|---|
| `AUTHZ-01` | `userA GET /orders/A-101` | Success, right tenant's data | Positive |
| `AUTHZ-02` | `userA GET /orders/B-201` | Denied, no data leaked | Negative |
| `AUTHZ-03` | `userB PATCH /orders/A-101` | Denied, no DB change | Negative |
| `AUTHZ-04` | `opsReader GET /orders/A-101/details` | Denied if unauthorized | Negative |
| `AUTHZ-05` | `orderWorker POST /admin/roles` | Denied, audit event recorded accurately | Negative |
| `AUTHZ-06` | Tenant B reads own B-201 after denied A attempt | Success, no state corruption | Positive regression |

Execute with **synthetic fixtures**, existing resources, and before/after DB state checks. For endpoints specified to return 404 instead of 403 to avoid object existence disclosure, **expected outcomes must follow security policy**, rather than hardcoding one HTTP status across all APIs.

### 13.2. When Is a Result Invalid?

- Order B-201 was never created; the test gets 404 without testing authorization.
- Test uses a service admin token instead of `userA`'s identity.
- API gateway returns 403 from an IP allowlist before reaching authorization logic.
- Mock IdP always grants admin role, making negative tests unreal.
- Test does not assert response body/data leakage or database side effects.
- Datasets are reused across runs with mutated state.

When preconditions are wrong, report **ERROR/INCONCLUSIVE**, fix the fixture/harness, and rerun—do not inflate pass rates.

### 13.3. Simplified Java JUnit Example

```java
@Test
void customerCannotReadAnotherTenantsOrder() {
    var ownerOrder = fixtures.createOrder("tenant-b");
    var ownerResponse =
        api.getOrderAs("tenant-b-user", ownerOrder.id());
    assertEquals(200, ownerResponse.statusCode());

    var outsiderResponse =
        api.getOrderAs("tenant-a-user", ownerOrder.id());

    assertTrue(
        outsiderResponse.statusCode() == 403
        || outsiderResponse.statusCode() == 404
    );
    assertFalse(outsiderResponse.body().contains(ownerOrder.secretMarker()));
}
```

This Java snippet is **illustrative**, using simulated `fixtures` and `api` helpers; it will not run as-is without the corresponding harness. Accepting 403/404 must align with actual policy; simple body assertions do not replace checks for **side effects, cross-tenant enumeration, auth/sessions, and audit logs**.

### 13.4. Security Regression Is More Than an Exploit Test

For every fixed finding, preserve:

1. **A test that previously FAILed** (reproduction with authorized fixtures).
2. **Expected secure behavior** post-fix.
3. **A verified PASS** on the fixed artifact.
4. **Negative tests on adjacent paths**, ensuring the fix did not cover only one route.
5. **Runtime/config evidence** when the control depends on environment settings.

This turns findings into **reusable tests**, rather than merely “bug closed”.

## 14. Reproducibility, Flakiness, Retries, and Quarantine

A stable test result does not mean always PASS, but that under defined conditions, **the check and conclusion are reproducible**. Flaky tests condition teams to click “rerun until green”.

### 14.1. Causes of Flakiness

- Race conditions, async queue processing, and uncontrolled timing.
- Shared test data or concurrent jobs interfering with each other.
- Unstable network/IdP/service dependencies.
- Unreset state, caching, and eventual consistency.
- Clock skew, non-deterministic fixture IDs, timezones.
- Resource exhaustion on CI runners.
- Missing precondition assertions, misclassifying 404/403/timeouts.
- Tool/scan rate limits, runner permissions, or secret expiry.

### 14.2. What Does a PASS After Multiple Retries Mean?

Suppose `TC-AUTHZ-021` has these executions:

```text
RUN-10 → FAIL  (unexpected 200)
RUN-11 → PASS  (403)
RUN-12 → FAIL  (unexpected 200)
RUN-13 → PASS  (403)
```

If artifact and config did not change while outcomes fluctuate, **never take RUN-13 as the sole status and call it “green”**. A race condition or authorization flaw under changing session/cache state may exist. Preserve all attempts and investigate behavior, especially if FAIL showed data exposure.

### 14.3. Retry Policy

A sensible retry policy:

1. Records the original outcome, run/attempt ID, and tool/environment metadata.
2. Retries only under defined policy, never infinitely until PASS.
3. Separates **test harness ERROR** from **security assertion FAIL**.
4. Retains all attempts; never lets a passing retry erase a validated FAIL.
5. Investigates root cause and risk of the instability.
6. For critical security requirements, never treats a flaky test as proven PASS for release.

### 14.4. Quarantine Must Have Governance

Quarantining a test does not waive the requirement. Record:

| Field | Content |
|---|---|
| Test ID and control requirement | Clarifies what assurance is missing |
| Reason and diagnosis | Proves tool/harness defect or known environment mismatch |
| Owner and ticket | Fix owner and deadline |
| Scope | Affected releases/artifacts/environments |
| Replacement validation | Suitable manual/alternate test if available |
| Risk decision | Who permitted continuation and under what conditions |
| Expiry and re-entry | When the test must return to the mandatory gate |
| Evidence | Run history, failure pattern, and mitigation |

Quarantining 20 tests just to speed up pipelines is **assurance degradation**; dashboards must still show how many required tests lack valid conclusions.

### 14.5. Never “Fix” Flakiness by Deleting Assertions

If an assertion checks authorization, secrets, or data isolation, deleting it simply drops coverage. Fix fixtures, await strategies, clock sources, isolation, or the harness; if test design must change, log **test revision and reason** and run independent validation.

## 15. Test Data Quality: Completeness, Freshness, Validity, and Provenance

A PASS report can be wrong even with accurate arithmetic if the **test population or input data is untrustworthy**.

### 15.1. Quality Attributes

| Attribute | Verification Question | Example Error |
|---|---|---|
| **Completeness** | Do all required tests/scopes have result records? | Parser imported only 80/100 tests |
| **Accuracy** | Do outcomes reflect observed behavior and valid assertions? | HTTP 200 mapped to PASS for negative authz |
| **Validity** | Were preconditions, fixtures, roles, and targets actually right? | Tested against a non-existent object |
| **Freshness** | Do results still apply after artifact/config/threat changes? | Using a scan predating a base-image upgrade |
| **Uniqueness** | Does each test attempt/asset have a canonical ID? | Double import counts one PASS twice |
| **Consistency** | Do schemas/statuses/severities match across tool revisions? | Parser maps SKIPPED to SUCCESS |
| **Integrity** | Do artifacts/logs have chain of custody, access controls, hashes? | CSV edited manually without audit |
| **Reproducibility** | Are run ID, tool/profile, environment/data revisions stored? | “QA tested, looks good” |
| **Representativeness** | Did tests hit right controls, routes/roles, target env? | Testing only a public health endpoint |
| **Security/privacy** | Does evidence avoid leaking secrets/PII and enforce retention? | Screenshots of real JWTs pasted in team chat |

### 15.2. Evidence Freshness Is a Separate Condition

A test passing yesterday can lose validity today if:

- The artifact is rebuilt, or dependencies/SBOM change.
- Feature flags or auth policies change.
- K8s/network policies drifted.
- Test rules are found to miss a new threat scenario.
- Release scope expands to additional accounts/regions/tenants.

To prevent unconditional reuse of stale evidence, metrics/results need `tested_at`, `artifact_identity`, `criteria_version`, and `revalidation_triggers`.

### 15.3. Raw Sources and Normalized Output

```mermaid
flowchart TD
    A["CI/scanner/manual test raw artifacts"] --> B["Collector with source/run identity"]
    B --> C["Parser and status normalization"]
    C --> D["Data quality and coverage validation"]
    D --> E["Result/control/asset mapping"]
    E --> F["Risk triage and release gate"]
    F --> G["Approved immutable report snapshot"]
    G --> H["Remediation, retest, post-release validation"]
```

When records are missing, XML is malformed, or scanners are unavailable, **never silently drop items and compute 100% on the remainder**.

### 15.4. Checking Totals and Unknown Categories

Using the 40 required tests example from Section 6:

```text
required = pass + fail + error + skipped + not_run
40       = 31   + 2    + 2     + 2       + 3
```

If the normalized report ingests only 33 rows (PASS+FAIL) and drops seven rows, the quality gate must **detect the missing required test IDs** against the test plan; it must not treat those 33 rows as the full evaluation scope.

### 15.5. Retention and Evidence Traceability

Store raw results, parser revisions, normalized results, test/run IDs, and decision records per retention/contract/security policies. Restrict sensitive evidence; viewers of an executive summary do not necessarily need access to raw response payloads. Hashes detect alterations relative to stored copies **if the reference is protected**, yet do not prove content accuracy or production representativeness.

## 16. From Test FAIL to Finding, Remediation, and Verified Retest

A test FAIL can signal a **vulnerability, policy deviation, test environment incident, or assertion bug**. Sound triage prevents arbitrary release decisions.

### 16.1. Triage Workflow

1. **Verify test validity:** fixtures, scope, actor, artifact, environment, request path, logs, and expected behavior.
2. **Check criterion:** does the requirement/control version apply to the target?
3. **Reproduce within authorized bounds:** using suitable environment/synthetic data; never exploit live systems out of scope.
4. **Classify:** confirmed security finding, proven false positive, test/harness bug, policy mismatch, environmental error, or unknown.
5. **Analyze impact/risk:** data sensitivity, exploitability, reachability, privilege, threat context, and business criticality.
6. **Assign owner and treatment:** fix, rollback, feature-disable, containment, controlled exception, or escalate.
7. **Preserve history:** original failed execution, triage evidence, change ID, and decision.
8. **Retest on exact artifact:** confirm the issue is gone without introducing adjacent regressions.

### 16.2. False Positive Is Not a Label for Clearing Release Blockers

| Case | Proper Triage |
|---|---|
| Scanner flags a secret confirmed to be a public unprivileged placeholder | Can reclassify as false positive with evidence |
| Real secret in artifact, team says “nobody uses it yet” | Remains a finding; handle validity, scope, and leak |
| SAST flags an unreachable method backed by evidence | Evaluate applicability/false positive against control criteria |
| Authorization test returns 404 because object was not created | Invalid/inconclusive test, not control PASS |
| SCA scan misses dependencies because lockfile was unparsed | Incomplete scan, not “0 CVEs” |

**Never use “false positive” as a disguised exception.** If a technical deviation is real but the release must proceed, seek policy-compliant risk treatment rather than claiming the tool was wrong.

### 16.3. One Finding Can Affect Multiple Test Cases

For example, an ownership-check bug in middleware fails both `GET /orders/{id}` and `PATCH /orders/{id}`. Two failed tests may share **one root cause**, yet preserve both test result IDs to verify post-fix coverage. Conversely, one failed test may reflect multiple distinct issues requiring separate remediation and retests.

### 16.4. “Fixed” Has at Least Three Milestones

```text
1. Code/config change merged
2. New artifact produced and deployed into target scope
3. Security behavior verified by test(s) on that artifact/runtime
```

Merging a PR is evidence of an **intended change**, not a verified fix in production. An IAM policy or secret issue may additionally require **effective-permissions validation, credential revocation, and runtime log health**.

### 16.5. Illustrative Finding Record

```yaml
finding_id: FIND-ORDER-AUTHZ-EXAMPLE-009
source_test_result: TEST-RESULT-EXAMPLE-005-022
control_id: CTRL-AUTHZ-01
criterion: "Tenant-bound order access is enforced server-side"
affected_scope:
  service: order-api
  route: "GET /api/orders/{id}"
  environment: staging
  artifact_digest: "sha256:example-older-digest"
expected: "Tenant A cannot read tenant B order"
observed: "Synthetic tenant A received tenant B order data"
classification: confirmed_security_deviation
release_priority: blocking_under_example_policy
risk_owner: example-order-business-owner
fix:
  change_id: CHG-EXAMPLE-389
  state: implemented_pending_verification
verification:
  required_tests:
    - TC-ORDER-AUTHZ-021
    - TC-ORDER-AUTHZ-022
  required_scope: "new artifact plus approved runtime target"
  outcome: not_yet_confirmed
```

This sample uses simulated data; `confirmed_security_deviation` is not a real scanner output. In practice, severity/risk requires methodology and evidence review.

## 17. Exceptions, Waivers, and Conditional Releases

A release may encounter a real deviation that cannot be fixed on schedule. An **exception** is a conditional governance decision, never a method to convert a technical FAIL into PASS.

### 17.1. When Is an Exception Considered?

- Finding is valid, requirement applies, and immediate remediation faces evidenced constraints.
- Alternatives (rollback, feature disable, scope reduction, patch, architecture change) were evaluated.
- Residual risk can be managed within risk appetite and **does not conflict with mandatory obligations**.
- Concrete compensating controls are tested and monitoring is operational.
- Scope/time/asset/digest/finding/identity are tightly locked.
- Authorized risk owner and appropriate independent review are engaged.
- Clear exit plan, expiry, escalation, rollback, and retest exist.

### 17.2. Exception Scope Must Match the Releasing Artifact

Example exception contract:

```yaml
exception_id: REL-EX-EXAMPLE-005
status: under_review
control_id: CTRL-VULN-01
finding_id: VULN-EXAMPLE-057
release_scope:
  service: order-worker
  environment: production
  account: orders-prod-a
  image_digest: "sha256:example-immutable-digest"
  allowed_deviation: "Only one verified dependency finding"
  excluded_from_exception:
    - other_findings
    - other_services
    - new_artifact_digests
validity:
  valid_from_utc: null
  expires_at_utc: null
risk_owner: example-order-business-owner
security_reviewer: pending
compensating_controls:
  - network_path_restriction_with_test
  - validated_runtime_logging
remediation:
  change_id: CHG-EXAMPLE-908
  retest_required: true
decision: not_approved
```

**This record is `under_review` and grants no deployment authorization.** Becoming an active exception requires valid authority and policy conditions. Never allow a pending request through a gate.

### 17.3. Anti-Patterns to Prevent

| Anti-Pattern | Problem | Control Mechanism |
|---|---|---|
| `SKIP_SECURITY_SCAN=true` repo-wide | Drops new findings too | Matcher tied to exact finding/control/digest |
| Exceptions without expiry | Risk lingers indefinitely | Time-boxing and periodic review |
| Approval by `latest` tag | Artifact swaps while bypass stays | Immutable digest |
| Developer self-approves | Conflict of interest | Separation of duties |
| Recording post-deploy approval as pre-deploy | Falsifies timeline | Sign-off timestamps and change logs |
| Exception for finding A lets gate skip B too | Overbroad bypass | Negative gate tests |
| Deploy still passes after expiry | Enforcement failure | Expiry test and fail-safe on new changes |
| Counting risk-accepted as PASS | Distorts compliance metrics | Technical outcome vs. treatment status |

### 17.4. Conditional GO Does Not Remove Accountability

When policy allows a **conditional release** with a valid exception, the release report must retain:

1. Original failed test result/finding and evidence.
2. Exception ID, scope, effective time, expiry, and approver.
3. Compensating controls with validated evidence.
4. Residual risk, business impact, and monitoring.
5. Remediation ticket, due date, verification, and rollback criteria.
6. Safeguards preventing the exception from carrying over to future artifact versions.

Some controls may be **non-waivable** under laws or contracts. Internal risk acceptance never alters external obligations.

## 18. Manual Testing, Penetration Testing, and Third-Party Results

Not all security requirements can be verified solely by unit tests or scanners. Business logic, trust boundaries, human/process controls, and chained attack scenarios can require **manual review, threat-informed testing, or independent assessment**.

### 18.1. What Do Manual Test Results Require?

| Element | Example |
|---|---|
| Engagement ID / authorization | `PT-EXAMPLE-2026Q4`, authorizer, and rules of engagement |
| Scope | Services, hosts/paths, roles, tenant fixtures, environments |
| Method | Threat model, test cases, approved techniques, and test window |
| Artifact/config context | Release digest, policy revision, deployed environment |
| Observations | Expected/actual, request/trace IDs, and evidence |
| Finding validity/risk | Confirmed/reproducible or inconclusive, business impact |
| Exclusions/limitations | Untested routes, time limits, inaccessible systems |
| Fix/retest | New release digest, same scenario retest, and peer review |
| Author/reviewer | Tester, independent reviewer, report version |

**“Penetration tested” does not mean every behavior was tested.** A Q2 staging pentest on version r1 is not automatic assurance for a Q4 production release r4 after auth architecture changed.

### 18.2. Using Third-Party Results

When relying on reports from SaaS, cloud, or security assessment providers:

- Verify **services, regions, controls, time periods, and exclusions** match the release target.
- Separate provider responsibilities from customer-controlled configs, IAM, and application logic.
- Check complementary customer controls/obligations that you must still operate.
- Never interpret third-party certifications or pentest reports as PASS for requirements **outside the assessed scope**.
- Document uncovered periods, confidentiality, and report-sharing rights.

### 18.3. Timing Differences Between Manual and Automated Results

Suppose a manual pentest confirms an authz flaw on digest D1, and later the pipeline runs PASS on D2. Closing the finding and releasing D2 requires **mapping fix/retest** directly to that scenario, not just an overall green scan. If a manual test cannot be repeated because data or paths changed, record the **limitation** and supplemental verification rather than claiming confirmed closure.

### 18.4. Sampling and Generalization Limits

Scheduled penetration tests typically use sampling and judgmental exploration. **“Zero findings” never proves zero probability of vulnerabilities** across the entire application. Conclusions support only the paths, identities, systems, and timeframes examined; reviewers must understand scope and limitations.

## 19. Release Test Result Reports and Approvals

A well-structured report can offer an executive summary while providing a **technical annex and evidence index** for authorized auditors and engineers.

### 19.1. Mandatory Sections

| Section | What Must Be Shown |
|---|---|
| **Release identity** | Service, change ID, version, immutable digest, target accounts/regions |
| **Purpose & criteria** | Security objectives, control catalog/policy revisions, GO/NO-GO rules |
| **Test scope** | Suites, required test IDs, risk scenarios, environments, and timeframe |
| **Execution summary** | PASS/FAIL/ERROR/SKIPPED/NOT_RUN/INCOMPLETE over the full denominator |
| **Material findings** | Confirmed issues, severity/risk, owners, and remediation/waiver |
| **Evidence quality** | Completeness, freshness, tool failures, data gaps, representativeness |
| **Artifact/provenance** | Build, SBOM, digest, signing/promotion, and runtime identity |
| **Residual risks/exceptions** | Valid approvals, scope, expiry, compensating controls, and risk owners |
| **Operational readiness** | Rollout/canary, monitoring, alerting, rollback/restore, and owners |
| **Release decision** | GO/HOLD/NO-GO/conditional, approver/time/policy version |
| **Follow-up** | Retests, monitoring, drift/change triggers, and evidence retention |
| **Technical annex** | Per-test result IDs, raw report links, fixtures, logs, and review notes |

### 19.2. Illustrative Executive Summary

> **Release candidate:** Order API, source revision r5, immutable image digest D5, target production account A. The required security test matrix contains 40 cases: 31 PASS, 2 FAIL, 2 ERROR, 2 SKIPPED, and 3 NOT_RUN. Validated PASS coverage is 77.5%; inconclusive tests and two failures require triage. Under the illustrative release policy, the current decision is **HOLD** until complete test evidence is obtained and blockers are resolved. No overall production safety claim is made from these staging results.

This is **example data**, not a real approval. Reports may explain risk in prose, but must never hide critical tests or lose the denominator after aggregation.

### 19.3. Sign-Off and Accountability

| Role | Responsibility |
|---|---|
| **Engineering/release owner** | Provides release manifest, scope, change record, fix status |
| **Quality/test owner** | Test plan, harness, result validity, regression |
| **Security Assurance/AppSec** | Maps risks/controls, reviews FAIL/ERROR, evidence sufficiency |
| **Platform/DevSecOps** | CI/CD gates, artifact integrity, deploy/runtime verification |
| **Risk/business owner** | Decides residual risk/exceptions within authority |
| **Compliance/privacy** | Evaluates non-waivable obligations and data handling |
| **Authorized release approver** | Approves specific target/artifact/time window |
| **Operations/SRE/IR** | Canary/monitoring, stop/rollback, incident readiness |

Separate the **producer of test results** from the **approver accepting substantial risk**, preventing those under release deadline pressure from unilaterally clearing blockers without review.

### 19.4. Versioned Reports and Cutoff Timestamps

A signed release report must freeze **artifact digest, scope, test plan version, results snapshot, findings, exception decisions, and time cutoff**. If tests rerun post-approval, issue a new revision or addendum and record its impact on the GO decision; never silently overwrite the old report as though new results existed at signing time.

## 20. End-to-End Case Study: Order API Release on Java and Kubernetes

### 20.1. Business and Architecture Context

Suppose a Java **Order API** creates, views, and updates orders; the backend stores orders in a managed database, attachments in object storage, and uses cloud IAM/IdP, CI/CD, and Kubernetes. The service enforces tenant isolation and auditability because it processes customer information.

Release r5 adds bulk export and upgrades the authentication library. The team must evaluate before production deployment. Top risks:

1. **Unauthorized data access:** tenant A user reads or exports tenant B data.
2. **Privilege escalation:** workload identity manipulates IAM or databases beyond granted scope.
3. **Supply-chain compromise:** image does not match tested source/build, or untriaged dependency issues.
4. **Loss of accountability:** API changes omit actor/resource/outcome from audit events.
5. **Unsafe rollout:** rollback or database migration loses data or bypasses security policies.

### 20.2. Release Test Plan

| Test Group | Required Count | Verification Capability |
|---|---:|---|
| Authorization/tenant isolation | 10 | Positive/negative API and bulk export tests |
| Authentication/session | 6 | Token validation, session expiry, role change, auth fail |
| SCA/SAST/secrets/image | 8 | Build-time risks, blocked findings, secret presence |
| IaC/K8s/IAM baseline | 5 | Runtime/service-account/network-policy alignment |
| Logging/detection | 4 | Event canary, schema, retention, routing |
| Integrity/deployment/rollback | 4 | Provenance, image digest, change approval, revert |
| Resilience/data consistency | 3 | Safe migration and restore preconditions |
| **Total** | **40** | Required security test matrix for release r5 |

**Not all tests carry equal criticality.** Cross-tenant data exposure is a severe blocker; a missing annotation lacks the same impact. Policy must clarify which tests require mandatory PASS and when missing evidence triggers HOLD.

### 20.3. Candidate D1 — Report Has Many PASSes Yet Cannot Release

```text
Release candidate: Order API r5
Digest: D1 (synthetic immutable identifier)
Build: BUILD-EXAMPLE-401
Suite: RELEASE-SECURITY-40-v2
Results: PASS 31 | FAIL 2 | ERROR 2 | SKIPPED 2 | NOT_RUN 3
Status: NEEDS_TRIAGE / NO_GO for confirmed cross-tenant violation
```

Two FAIL results:

- `AUTHZ-07`: tenant A calls bulk export on tenant B and receives B's data; synthetic fixtures and positive controls confirm a **real authorization defect**.
- `LOG-03`: privileged export event fails to appear in the target logging pipeline despite source generation and verified prerequisites.

Two ERRORs stemmed from test runner issues and a temporary IdP sandbox outage; two SKIPPED resulted from a misconfigured filter; three NOT_RUN were not scheduled into the pipeline stage. **Never count these as PASS**, nor simply fix the two FAILs while ignoring the 7 inconclusive tests.

**Decision:** D1 is **NO-GO** under illustrative policy due to confirmed cross-tenant authorization failure. Fix, rerun required suites, resolve data gaps, and verify logging.

### 20.4. D2 — Code Fixed, Yet Evidence Remains Insufficient

Engineering fixes authorization middleware, configures audit events, and builds **digest D2**. The required test suite runs again:

| Outcome | Required Count |
|---|---:|
| PASS | 39 |
| FAIL | 0 |
| ERROR | 1 |
| SKIPPED | 0 |
| NOT_RUN | 0 |
| **Total** | **40** |

One test, `IAM-05`, errored because the CI runner could not read the policy simulator. There is no evidence that the control passed. **D2 remains HOLD**, even though the pass rate among the 39 conclusive tests is 100%.

The team fixes the test runner credential within approved permissions and verifies:

1. `IAM-05` actually ran against the right principal/config revision.
2. The test assertion passed and raw evidence is stored.
3. The previous ERROR record stays in run history.
4. Harness fixes **did not alter artifact D2**; if the digest changed, re-evaluate result reuse.
5. The test runner received necessary permissions without unchecked broad admin privileges.

After a **valid rerun** on the same D2 confirming all required results remain valid, 40/40 required test units **hold verified PASS** for this release scope, without erasing the old ERROR from history.

### 20.5. GO Is Not the End of Assurance

Even when the pre-deployment gate qualifies for GO, the team must still:

- Verify image digest D2 deployed to the exact cluster/namespace/account.
- Check security configs, service accounts, network policies, and secrets at runtime.
- Run the canary with approved synthetic authorized/unauthorized access checks.
- Confirm audit events and detection alert routing per policy.
- Monitor error rates, data integrity, and suspicious access attempts.
- Maintain a rollback/failback plan, on-call staff, and stop conditions.
- Record final release decision timestamp, approver, and target scope.

If the production canary reveals cross-tenant data exposure again, **halt rollout and execute incident/rollback response per runbook**, never citing 40/40 staging PASSes to override runtime evidence.

### 20.6. Lessons Learned

| Lesson | Rationale |
|---|---|
| Never substitute PASS percentage for security policy | 31/40 PASS still included a critical authz FAIL |
| Never count ERROR/SKIPPED/NOT_RUN as “clean” | Those checks failed to substantiate the control |
| D2 differs from D1 and needs matching evidence | Code fixes create a new artifact |
| Harness fixes must preserve history | Never overwrite prior runs' FAIL/ERROR |
| Artifact identity links tests to deploy | Prevents testing one build and deploying another |
| Production canaries require safety rules | Runtime permissions and data flows can differ from staging |
| Decisions and observations are separate layers | GO does not mean zero risk |

## 21. Release Assurance Manifest and Evidence Index

A machine-readable manifest links the **release candidate**, suite results, findings, and final decision. It is **governance data**, not a formal certification or universal CI standard.

### 21.1. Sample YAML Report

```yaml
# Illustrative internal manifest; not a formal certification schema
release_assurance_report_id: REL-ASSURANCE-EXAMPLE-005
service: SECURITY_SECURITY_ASSURANCE
application: order-api
release_candidate: r5
report_revision: 3
status: approved_for_declared_scope
target:
  environment: production
  account: orders-prod-a
  namespace: orders
artifact:
  source_commit: example-commit-r5
  build_id: BUILD-EXAMPLE-402
  image_digest: "sha256:example-D2-not-real"
  sbom_reference: SBOM-EXAMPLE-402
  provenance_reference: PROVENANCE-EXAMPLE-402
criteria:
  security_policy_revision: baseline-example-r5
  release_gate_policy_revision: release-policy-example-r3
  security_test_plan_revision: RELEASE-SECURITY-40-v2
pre_release_tests:
  applicable_required_units: 40
  pass: 40
  fail: 0
  error: 0
  skipped: 0
  not_run: 0
  inconclusive: 0
  latest_accepted_run_id: RUN-EXAMPLE-402-VALIDATED
  run_history_includes_previous_failures: true
  evidence_manifest: example/evidence/index.yml
findings:
  verified_fixed:
    - FIND-ORDER-AUTHZ-EXAMPLE-009
    - FIND-ORDER-LOG-EXAMPLE-010
  open_blocking: []
exceptions:
  effective_for_this_candidate: []
approval:
  security_assurance_reviewer: example-security-reviewer
  risk_owner_review: not_required_for_no_open_deviations
  release_approver: example-release-approver
  approved_at_utc: "2026-11-28T08:00:00Z"
  decision: GO_FOR_SPECIFIED_TARGET
rollout:
  strategy: staged_canary
  runtime_digest_verification: required
  security_canary_tests: required
  logging_validation: required
  rollback_plan_ref: example/ops/rollback-plan.yml
limitations:
  - "Results cover defined artifact, controls and tested scenarios"
  - "Production security and observability checks required after deployment"
classification: restricted
```

IDs, timestamps, paths, and statuses are **illustrative**. `approved_for_declared_scope` and `GO_FOR_SPECIFIED_TARGET` in the YAML do not represent real approvals. Neither `example/evidence/index.yml` nor `example/ops/rollback-plan.yml` is created by this lesson.

### 21.2. Why Retain Previous Failures?

In the D1→D2 case:

- D1 FAIL proves an issue existed and preserves root-cause traceability.
- D2 initial run ERROR proves **that phase lacked sufficient evidence**, not that the control failed.
- D2 validated PASS supports the release decision while suite/control scope stays valid.
- Runtime canary provides post-deploy verification in the target environment.

If the report kept only the final “40 PASS”, an auditor could not see **how issues were remediated and retested**, or whether items were deleted from the test plan.

### 21.3. Evidence Index for One Test

```yaml
evidence_id: REL-EVID-EXAMPLE-005-021
test_case_id: TC-ORDER-AUTHZ-021
test_run_id: RUN-EXAMPLE-402-VALIDATED
artifact_digest: "sha256:example-D2-not-real"
environment: security-staging
criteria_revision: AUTHZ-CONTROL-EXAMPLE-R4
source:
  type: integration_test
  harness_revision: authz-test-harness-v3
  raw_report_ref: example/evidence/raw/junit-authz.xml
  request_response_ref: example/evidence/redacted/authz021.json
collection:
  observed_at_utc: "2026-11-28T07:20:00Z"
  collector: approved-ci-runner
  access_classification: restricted
result:
  expected: "Cross-tenant access denied"
  observed: "Denied, no synthetic data exposed"
  outcome: PASS
  validity: validated
limitations:
  - "One declared route and actor/resource combination tested"
```

Preserve **source reports, tool revisions, test definitions, and test scopes**. When evidence consists of real generated files, store checksums and protected manifests; a fake checksum in an illustration carries no evidentiary value and must not be filled in as if computed.

### 21.4. Consistency Verification Invariants

```text
assert required == pass + fail + error + skipped + not_run + inconclusive
assert all PASS rows have valid evidence, prerequisites and matching artifact
assert every blocking FAIL links to a finding and authorized resolution
assert every exception matches exact artifact, control, scope and valid time
assert approved gate policy revision matches evaluated result set
assert release decision applies to the deployment target and time window
assert previous attempts and findings remain auditable
assert post-deploy verification requirements have owners and stop criteria
```

These assertions are validator design requirements. A pipeline can pass structural validation while **still missing a threat scenario absent from the test plan**; therefore regularly review coverage against risks and controls.

## 22. Post-Release Verification, Canary, Rollback, and Continuous Assurance

**Pre-deploy test results** do not prove a release deployed cleanly or that runtime still meets security objectives. Security assurance continues through canary, rollout, and operations.

### 22.1. Three Verification Levels

| Stage | Verification | What Can Be Concluded |
|---|---|---|
| **Pre-build/pre-release** | Source review, tests, scans, policies, provenance | Candidate artifact meets criteria within test scope |
| **Deployment/runtime readback** | Exact digest, effective config/IAM/network, feature flags | Target runs the evaluated artifact and controls |
| **Post-release monitoring** | Security canary, audit logs, alerts, incident/failure indicators | Controls remain effective during observation window |

### 22.2. Canary Rollout

An illustrative flow:

1. Deploy the approved digest to a small subset of targets with a rollback plan.
2. Verify **runtime digest** and target identity.
3. Run smoke/health tests and **security canaries** with synthetic actors/resources.
4. Check logging source → collector → rule → alert per requirements.
5. Watch error/latency, data integrity, and unauthorized-access signals.
6. Expand rollout only when defined gates pass; if a material regression occurs, **stop/contain/rollback** per policy.
7. Record evidence/canary runs and decisions at each step.

A small canary size does not ensure safety if it only receives benign traffic or misses tenant/data paths; explicitly define the **security-critical behaviors** to verify.

### 22.3. Rollback Is Also a Check

Rollback can reintroduce a vulnerable image, break database migrations, corrupt schema compatibility, or lose audit logs. Maintain:

- A list of **approved rollback artifacts** and known risks.
- Data migration/failback/backup compatibility and irreversible changes.
- Post-rollback security checks: auth, IAM, network, keys, logging.
- Triggers and authority to invoke rollback.
- RTO/RPO/business continuity impact for major changes.

“Rollback button exists” is not **verified rollback readiness**. An executed rollback must undergo artifact/runtime readback and verification checks to confirm actual state.

### 22.4. Post-Release Revalidation Conditions

Re-evaluate when:

- A feature flag activates an untested code path.
- IAM/IdP, Kubernetes admission, network policy, secrets, or KMS change.
- Scaling out to a new region/cluster/account.
- Adding tenants, data classes, partner APIs, or business functions.
- Scanner/detection rules catch new issues, or critical CVEs/incidents occur.
- Test results pass their freshness window or evidence/telemetry sources fail.
- Drift, operator hotfixes, emergency changes, or pipeline compromise occur.

A GO decision must never be treated as **perpetual approval for every future deployment of that artifact**.

### 22.5. Continuous Assurance Loop

```mermaid
flowchart TD
    A["Security requirement and release criteria"] --> B["Pre-release test results"]
    B --> C["Gate evaluation and approval"]
    C --> D["Deploy approved artifact"]
    D --> E["Runtime + canary verification"]
    E --> F["Monitoring and detection evidence"]
    F --> G["Finding, incident or control drift?"]
    G -->|Yes| H["Contain / remediate / change approval / retest"]
    G -->|No| I["Maintain evidence freshness and scope"]
    H --> B
    I --> A
```

This loop integrates release assurance with **incident response, configuration assurance, compliance, metrics/reporting, and risk management** inside one governance system.

## 23. Test Result Metrics: Measuring Release Quality Instead of Counting Tests

A test result dashboard must distinguish **testing activity**, **validated coverage**, **security control quality**, **remaining risk**, and **evidence reliability**. Optimizing solely for PASS count or test count can incentivize dropping hard tests.

### 23.1. Useful Metric Families

| Metric | Illustrative Definition | What Must Not Be Inferred |
|---|---|---|
| **Required test execution coverage** | Executed tests per definition / required test population | Executed tests do not equal PASS |
| **Conclusive test coverage** | Valid PASS + FAIL / required tests | Does not indicate compliance if many FAILs exist |
| **Validated PASS coverage** | Valid PASS on exact artifact and scope / required tests | Not a probability that the system is secure |
| **Critical scenario validation coverage** | Critical risk scenarios with E2E PASS / required scenarios | One test does not cover every scenario variant |
| **Evidence freshness/quality** | Results with complete source, run, artifact, and validity / required results | Does not prove test design is sound |
| **Flaky test burden** | Tests with inconsistent results needing triage / required tests | Low flakiness does not prove good detection |
| **Scanner/tool error rate** | Required tool runs with error / required tool runs | Tool errors do not mean 0 findings |
| **Blocking findings open** | Confirmed gate-violating findings not yet verified resolved | Low count may stem from low coverage |
| **Time to verified fix** | Time from confirmed finding to PASS retest on target | Early ticket closure is not a verified fix |
| **Expired exception count** | Expired exceptions still cited or enforced | Must not be grouped into active approved counts |
| **Artifact identity mismatch rate** | Deployments whose digest differs from approved/tested / evaluated deployments | Even one severe mismatch may require immediate escalation |
| **Post-release regression count** | Confirmed defects discovered post-release within control scope | Depends on detection and monitoring |

### 23.2. Coverage Calculation Example

For candidate D1's 40 required tests:

```text
PASS:     31
FAIL:      2
ERROR:     2
SKIPPED:   2
NOT_RUN:   3
TOTAL:    40
```

\[
\text{Conclusive coverage}=\frac{31+2}{40}=82.5\%.
\]

\[
\text{PASS among conclusive}=\frac{31}{31+2}\approx93.94\%.
\]

\[
\text{Validated PASS coverage}=\frac{31}{40}=77.5\%.
\]

Never write “93.94% secure release”. The two FAILs may involve critical tenant isolation, while five SKIPPED/NOT_RUN and two ERRORs lack evidence. Counts do not override risk/control criteria in release decisions.

### 23.3. Metrics Must Be Stratified

- By **security objective/control** (authz, IAM, data protection, logging, supply chain, DR).
- By **business criticality**, data sensitivity, Internet exposure, and tenant boundary.
- By **artifact/environment/account/region**.
- By **test level/tool/source**.
- By **required vs. optional**, **blocking vs. non-blocking**, and **risk scenario**.
- By **new vs. regression tests**, original attempts, and retries.

A 99% overall PASS rate can mask that **every test for a critical service was NOT_RUN**. Dashboards must expose critical gaps and IDs, not just aggregate colors.

### 23.4. Trends Across Releases Require Consistent Definitions

Release r4 had 30 required tests, while r5 has 40 after adding bulk export and tenant authz cases. You cannot compare “r4 100% PASS vs. r5 90% PASS” without accounting for **test population growth, coverage, and new risk scenarios**. Report:

- **Like-for-like** trends across test case IDs sharing semantics/revisions.
- Coverage of newly introduced tests.
- Changes in criteria, test harnesses, and severity mappings.
- Escaped defects by cohort and monitoring capability.

### 23.5. Anti-Gaming

| Optimized KPI | Dangerous Behavior | Guardrail |
|---|---|---|
| % tests PASS | Deleting hard negative tests or downgrading required → optional | Requirement-to-test coverage review |
| Lower CI duration | Disabling scanners or skipping suites | Required test inventory + source health |
| Bugs closed | Marking fixed before verified retest | Fix validation and reopened rate |
| 0 critical findings | Downgrading severity or excluding scan targets | Independent triage and asset coverage |
| 0 flaky tests | Quarantining without expiry | Quarantined tests + missing assurance metric |
| 100% signed builds | Signing arbitrary artifacts without trust/source checks | Provenance, signer policy, and runtime digest check |
| 0 post-release incidents | Turning off telemetry or underreporting | Detection health and controlled scenario tests |

**Security Assurance does not optimize for seeing the fewest problems, but for accurately detecting and reducing real risk.**

## 24. Hands-On Exercise: Evaluating Test Results and Making a Release Decision

### 24.1. Context

A Java **Customer Order API** team prepares release `v2.8.0`, including authorization changes and a library upgrade. The pipeline builds a container image and runs the test suite on staging. The team has a matrix of **24 required security test units**, yet the executive dashboard shows only “18 passed, 1 failed” without mentioning the rest.

Simulated figures:

| Test Group | Required | PASS | FAIL | ERROR | SKIPPED | NOT_RUN |
|---|---:|---:|---:|---:|---:|---:|
| API authorization | 8 | 6 | 1 | 0 | 0 | 1 |
| SCA/SAST/secrets | 5 | 4 | 0 | 1 | 0 | 0 |
| IAM/IaC/runtime policy | 4 | 3 | 0 | 0 | 1 | 0 |
| Logging/detection | 4 | 3 | 0 | 1 | 0 | 0 |
| Deployment/provenance/rollback | 3 | 2 | 0 | 0 | 0 | 1 |
| **Total** | **24** | **18** | **1** | **2** | **1** | **2** |

Additional observations:

- `AUTHZ-07` FAILED: synthetic user A read tenant B's order.
- SCA runner ERRORED due to missing permissions to access the artifact registry.
- One IAM baseline test was SKIPPED due to a misconfigured environment filter.
- Audit log canary ERRORED because the collector failed to connect.
- One deploy provenance check is NOT_RUN.
- One rollback test is NOT_RUN because the test plan did not attach a job.
- The team wants to ship because “18/19 executed assertions PASS” and the release deadline is near.

### 24.2. Task A — Classification and Calculation

Calculate:

\[
\text{Conclusive coverage}=\frac{18+1}{24}\times100\%\approx79.17\%.
\]

\[
\text{PASS rate among conclusive}=\frac{18}{18+1}\times100\%\approx94.74\%.
\]

\[
\text{Validated PASS coverage}=\frac{18}{24}\times100\%=75\%.
\]

Explain why **94.74%** does not prove the release is ready. List the exact **5 tests lacking PASS/FAIL conclusions** (2 ERROR, 1 SKIPPED, 2 NOT_RUN), plus the 1 FAIL impacting tenant isolation.

### 24.3. Task B — Checking Test Validity and Source Evidence

For `AUTHZ-07`:

1. Did the tenant B test fixture exist and remain accessible to its owner?
2. Were user A's identity and claims accurate?
3. Were request path, API gateway, and filters accurate?
4. Did the response contain real synthetic tenant B data or merely a mapping error?
5. Do traces/application logs and DB state provide evidence?
6. Were artifact digest, config revision, and runtime recorded?
7. If confirmed, which finding/risk/control IDs and release policies apply?

For the scanner and logging ERRORs:

1. Are these technical FAILs or **tool/collector errors**?
2. Does a policy-approved equivalent alternate test exist?
3. After fixing runner permissions, how do you recheck on the **exact same digest**?
4. If the log source fails in staging, what must be verified in production before GO?

### 24.4. Task C — GO/NO-GO Decision

Design a quality gate enforcing:

- Critical authorization tests must PASS on the exact artifact and valid fixtures.
- Required scanners/tools must have complete data sources and scope.
- All required tests for the release period must have validated outcomes or valid risk decisions if policy allows.
- Artifact, source commit, build, signed/provenance data, and deploy target must match.
- Any waiver/exception must match the exact finding/digest/account/time and authority.
- Logging/security canary and rollback requirements are addressed per impact.

**Guided answer:** with `AUTHZ-07` verified FAIL involving cross-tenant data access, the current release candidate is **NO-GO** under the illustrative policy; additionally, the 5 inconclusive tests create assurance gaps. Do not grant conditional GO merely due to deadlines; fix, retest, or evaluate under proper authority where waivable—in this scenario, critical tenant isolation is typically a hard blocker.

### 24.5. Task D — Retest After Remediation

Suppose the team fixes authorization, builds new digest `D2`, and retests all 24 required cases:

| Post-Fix Outcome | Count |
|---|---:|
| PASS | 22 |
| FAIL | 0 |
| INCOMPLETE/ERROR | 2 |
| **Total** | **24** |

If two tests remain in ERROR for log routing and the scanner, **100% validated PASS coverage cannot be claimed**. The rate is `22/24 ≈ 91.67%`; conclusive pass rate is `22/22 = 100%`, yet evidence gaps persist. The decision should be **HOLD** unless those two required tests have policy-approved substitutes.

When a valid retest completes on D2 or supplemental evidence is approved under set rules, retain **original FAIL/ERROR records alongside new PASS records** without overwriting. If artifact D3 is built, re-evaluate validity of D2's results.

### 24.6. Task E — Evidence Package

Write a test result manifest containing:

- `release_id`, `build_id`, `artifact_digest`, `change_id`.
- `test_case_id` and version, `run_id`, runner/tool revisions.
- `criterion`, `expected`, `observed`, `outcome`.
- `scope`: environment, tenant, account, API path, data class.
- `evidence_refs` and data classification/redaction.
- `finding_id`, triage/retest, and reviewer.
- `gate_decision`, approver, timestamp, limitations, and follow-up.

Do not fabricate evidence and present it as real test output. For the exercise, mark all fields clearly as `example` or `synthetic`.

### 24.7. Submission Worksheet

```markdown
# Release Assurance — Test Result Worksheet

Release ID / target scope / change request:
Source commit / build ID / immutable artifact digest:
SBOM / provenance / signature verification references:
Security objectives and risk scenarios:
Applicable control IDs and policy revisions:
Required test plan / suite revision and population:

Test case ID / version / risk priority:
Expected behavior / test prerequisites:
Test environment, role, data fixture and account:
Runner/tool version / start and end UTC timestamps:
Raw result / parser revision / result status:
Observed behavior and evidence IDs:
Data quality / coverage / limitations:
Finding and triage outcome if needed:

Required / PASS / FAIL / ERROR / SKIPPED / NOT_RUN counts:
Conclusive coverage / PASS among conclusive / validated PASS coverage:
Critical blockers and untested security requirements:
Active exceptions, exact scope, approval and expiry:
Remediation owner / change ID / retest conditions:

Release gate policy / decision / authorized reviewer:
Signed report revision / distribution and retention:
Production deployment identity check:
Runtime security canary / logging verification:
Rollback plan / stop conditions / operational owner:
Follow-up monitoring / reassessment triggers:
```

### 24.8. Rubric

| Criterion | Meets Expectations | Needs Improvement |
|---|---|---|
| **Traceability** | Requirement/control/risk → test → evidence → decision | Only test counts reported |
| **Status semantics** | Separates FAIL from ERROR/SKIPPED/NOT_RUN | Tool errors counted as PASS |
| **Artifact matching** | Tested on exact digest and target | Tested D1 then deployed D2 without re-evaluation |
| **Test validity** | Positive/negative, preconditions, and fixtures valid | 404 from missing object treated as authorization PASS |
| **Coverage metrics** | Includes full denominator and missing-evidence state | Reports 100% by dropping unexecuted tests |
| **Finding handling** | Observed facts, risk, remediation, and verified retest | Marked “Closed” upon PR merge |
| **Exception governance** | Exact scope, approver, expiry, and mitigation | Skips all gates due to deadline |
| **Release decision** | Clear policy and risk authority; never masks critical fail | Uses pass rate for automatic GO |
| **Post-deploy** | Runtime digest, canary, monitoring, and rollback | Assurance ends at green CI |

### 24.9. Self-Check Questions

**Question 1.** A scanner returns exit code 0, yet due to misconfiguration scanned only one of five services. Can all SCA tests be marked PASS?

**Hint:** No. Verify **scope completeness** and reported findings for the scanned portion. Four unassessed services create a coverage gap.

**Question 2.** A test FAILs three times and PASSes once on the same unchanged artifact. Can the last run be used alone?

**Hint:** No. Preserve run history, investigate flaky behavior and potential security regression; a passing rerun never erases a validated FAIL.

**Question 3.** A critical authorization test PASSes in staging, yet production deploys a different digest. Does the release have sufficient evidence?

**Hint:** Not for claims about the production artifact without proper traceability and checks. Verify or rebuild/retest, or handle per policy.

**Question 4.** The security owner approves an exception for a vulnerability on D1; D2 is rebuilt afterward. Does D1's exception still apply?

**Hint:** Not automatically. Review exact scope/version/risk; an exception tied to an immutable digest does not extend to D2 by default.

**Question 5.** 1,000 functional unit tests PASS, while the tenant-isolation test FAILs. What is release readiness?

**Hint:** A critical security control can trigger NO-GO under policy regardless of a high PASS count. Test substance and risk level outweigh averages.

**Question 6.** A rollback test PASSing on staging proves production recoverability for all incidents?

**Hint:** No. The result supports only the tested scenario/environment; evaluate production dependencies, data, keys, permissions, and RTO/RPO as applicable.

## 25. Common Mistakes with Release Test Results

| Mistake | Risk | Improvement |
|---|---|---|
| Equating `CI SUCCESS` with security achieved | Green job while tests did not run | Required test inventory and result quality gates |
| Reporting only PASS percentage | Critical FAILs and unknowns masked | Report PASS/FAIL/ERROR/SKIPPED/NOT_RUN over denominator |
| Counting only executed tests | Fails to measure security requirement coverage | Risk/control-to-test matrix |
| Testing mutable image tags | Different artifact can be deployed | Immutable digests and runtime readback |
| Rebuilding artifact after testing without rechecking | Tests no longer apply to new build | Bind tests to exact artifact; impact-based retest |
| Calling clean SAST “no vulnerabilities” | Misses runtime/business logic | Multi-layer tests, scoped conclusions |
| Scanner skips service and reports zero findings | False assurance | Scanner coverage and tool health validation |
| Merging scanner findings with assertion FAILs untriaged | Severity and behavior misunderstood | Preserve source semantics and validation state |
| Omitting negative authorization tests | Misses IDOR and tenancy boundaries | Positive/negative fixture matrix |
| Negative test gets 404 from missing object | Invalid test marked PASS | Preconditions and positive controls |
| Using production customer data for routine tests | Privacy/leak/availability risk | Synthetic/canary data and authorization |
| Retrying until PASS and deleting FAIL | Hides flaky/security regressions | Immutable attempts, root-cause review |
| Quarantining tests without expiry | Permanent assurance hole | Owner, risk decision, re-entry deadline |
| Marking skipped tests as not applicable | Removes required controls from denominator | Applicability approval and rationale |
| Weakening test assertions to boost PASS | Leaves control broken | Test design review and behavior validation |
| Marking issue fixed upon PR merge | Runtime remains vulnerable | Deployment/retest/effective-state verification |
| Dropping prior result history | Remediation becomes unauditable | Run IDs, finding history, append-only records |
| Treating waivers as control PASS | Misstates compliance | Technical FAIL and separate treatment status |
| Project-wide exceptions | Bypasses multiple findings/releases | Exact issue/digest/time-bound scope |
| Presenting post-deploy approval as pre-deploy | Distorts audit chronology | Timestamp and sign-off integrity |
| Extrapolating one passing staging test to production | Effective configs differ | Environment parity and runtime validation |
| CI gate fails open when scanner is inaccessible | Missing evidence becomes success | HOLD new release, safe fallback |
| Using a single aggregate score to pass the gate | Critical blockers obscured | Mandatory controls + risk-based policy |
| Ignoring source/test data freshness | Evidence invalidated after changes | Versions/timestamps and revalidation triggers |
| Ignoring third-party report scope | Provider evidence inapplicable | Service/location/period/control mapping |
| Verifying only deploy success | Blind to post-deploy security regressions | Canary, logging, telemetry, rollback |
| Rolling back by unpinned tag | May restore flawed image | Approved rollback artifacts and integrity checks |
| Omitting report data provenance | Conclusions unreproducible | Raw sources, parser versions, evidence manifest |
| Distributing raw logs with JWTs/PII | Assurance creates a security incident | Redaction, restricted storage, retention |
| Comparing pass trends across changing test plans | False progress conclusions | Like-for-like cohorts and change annotations |

## 26. Summary

**Test Results** in **Release assurance** are **contextual evidence records**, not a green badge on CI. A trustworthy result specifies the **security objective/criterion, test definition, artifact identity, environment, expected and actual behavior, execution outcome, raw evidence, validity, reviewer, and limitations**.

For **SECURITY_SECURITY_ASSURANCE**, the traceable chain is:

```text
Business risk / security objective
  → Security requirement / control
  → Test strategy and required test cases
  → Exact source/build/artifact/config/environment
  → Test execution and source evidence
  → PASS / FAIL / ERROR / SKIPPED / NOT_RUN / INCOMPLETE
  → Finding, triage, risk owner and remediation
  → Verified retest + approved risk decisions if applicable
  → Authorized GO / HOLD / NO-GO for exact release target
  → Deployment digest readback, security canary and monitoring
  → Continuous assurance, drift review and future revalidation
```

Core principles:

1. **Never confuse “executed” with “passed”.** ERROR, SKIPPED, NOT_RUN, and invalid tests represent **missing evidence**, not PASS.
2. **Never let PASS counts mask a critical FAIL.** Security objectives and blocked-risk conditions outweigh aggregate ratios.
3. **Never test one artifact and blindly deploy another.** Bind outcomes using immutable identity, provenance, scope, and time.
4. **Never erase history via reruns or exceptions.** Preserve original observations, triage, risk treatment authority, remediation, and verified retests.
5. **Never stop assurance at CI.** Post-release, verify effective runtime, canary, logging, rollout/rollback, and triggers as the system changes.

**A well-assured release is not the one with the most tests, but the one where critical security claims are tested on the right subject, backed by trustworthy evidence, with transparent residual risks and auditable release decisions.** This is the foundation for sustaining continuous Security Assurance across development and operations.
