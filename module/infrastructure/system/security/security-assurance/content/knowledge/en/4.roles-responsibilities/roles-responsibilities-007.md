# Developer: Roles and Responsibilities in Security Assurance

## Learning Objectives

After this lesson, you will be able to:

- State the **Developer's** role in a security assurance program and distinguish Developer responsibilities from those of Tech Leads, Security/AppSec, operations, risk owners, and audit.
- Translate risk analysis results into security requirements, acceptance criteria, security control designs, and assessable test cases.
- Apply secure development practices to Java APIs and services, especially at trust boundaries, authentication, authorization, data handling, secrets, and dependency management.
- Collect **evidence bound to commits, builds, test results, and deployment environments** to support claims that controls meet security objectives.
- Collaborate on reviews, vulnerability triage, audit finding remediation, and retesting; recognize when assurance conclusions require reassessment.

## 1. How Does a Developer Contribute to Security Assurance?

Within **“Roles and Responsibilities”** of the **SECURITY_SECURITY_ASSURANCE** module, the Developer directly turns many security requirements into **executable software behavior** and provides technical data so accountable parties can evaluate that behavior.

Security assurance is the process of establishing verifiable confidence that a system meets security objectives within a defined scope. This process links:

~~~mermaid
flowchart LR
    A["Risks and assets"] --> B["Security objectives and requirements"]
    B --> C["Design and implement security controls"]
    C --> D["Testing, reviews, and evidence collection"]
    D --> E["Evaluate claims and identify gaps"]
    E --> F["Remediate, retest, and monitor"]
    F --> C
~~~

Developers engage from risk analysis through post-release. Writing bug-free code is too vague and impossible to self-prove. A more concrete claim is: **“In build X of the document service, users cannot read documents belonging to other users through any read or export endpoint within the tested scope.”**

Developers can support this claim with authorization check code, change reviews, positive/negative test results, commit and build identifiers, and deployment path info. The final conclusion must state the tested scope and areas not yet proven.

### Tasks Directly Owned by Developers

| Activity Group | Specific Tasks | Inspectable Outputs |
| --- | --- | --- |
| Risk identification | Identify assets, data flows, trust boundaries, abuse scenarios | Threat models, abuse cases, design decision notes |
| Requirement specification | Translate objectives into testable criteria and identify limits | Security acceptance criteria, test scenarios, risk/control links |
| Design and development | Implement authorization, input validation, error handling, data and secret protection | Commits, code reviews, API designs, application configs |
| Verification | Write and maintain unit, integration, contract/security tests; triage tool findings | Test source, CI runs, result logs, triage records |
| Release coordination | Reconcile tested version with released artifact; clarify residual risks | Build/image digests, release notes, handoff confirmation |
| Remediation | Investigate defects, fix root causes, add regression tests, and retest | Findings, fix PRs, before/after test results |
| Operations and improvement | Support incidents, add telemetry, update controls when changes or stale evidence occur | Root-cause analysis, change records, updated tests and evidence |

**Key boundary:** Developers have a duty to uncover, explain, remediate, and report product-related risks. Developers **do not automatically hold authority to accept all security risks**, independently self-assess all controls they built, or unilaterally decide to deploy when exceeding organizational risk tolerances.

## 2. Role Boundaries and Collaboration Across Teams

Role allocation depends on organizational reality, risk levels, and system traits. A startup may assign many duties to one person; a large enterprise may separate AppSec, SOC, IAM, Platform, and Audit. Regardless of structure, every key decision needs an ultimately accountable owner.

### Illustrative RACI Matrix

**R (Responsible):** directly executes. **A (Accountable):** ultimately accountable. **C (Consulted):** consulted. **I (Informed):** kept informed.

| Activity | Developer | Tech Lead / Service Owner | Security / AppSec | Ops / SRE | Risk Owner | Audit |
| --- | --- | --- | --- | --- | --- | --- |
| Define security criteria for new features | **R** | C | C | C | **A** | I |
| Design and implement application controls | **R** | **A** | C | C | I | I |
| Write security tests and triage app CI results | **R** | **A** | C | C | I | I |
| Configure production infrastructure controls | C | **A** | C | **R** | I | I |
| Investigate and fix application code vulnerabilities | **R** | **A** | C | C | I | I |
| Decide exceptions accepting risk above threshold | C | C | C | C | **R/A** | I |
| Conduct independent assessment or audit | C | I | C | C | I | **R/A** |

This is a model for discussion, not a mandatory structure. “Tech Lead / Service Owner” in the table represents a service-accountable role; if split, **A** must be reassigned per activity. In any concrete workflow, avoid situations where nobody is A or multiple people can disclaim ultimate accountability.

For example: Developers may be assigned to fix endpoint access checks; AppSec helps review threat models and tests; Ops deploys the new build and verifies configs; the Service Owner confirms completeness; if residual risk acceptance is needed, the decision goes to the policy-designated authority.

### Distinguishing Three Types of Evidence

- **Design evidence:** data-flow diagrams, ADRs, threat models, and acceptance criteria showing what the team **intends** to protect.
- **Implementation / testing evidence:** code, configs, unit/integration tests, scan results, and reviews showing how a version was **built and evaluated**.
- **Operational evidence:** running images, production configs, logs, and live checks gathered by Developers with Ops proving controls **are effective in a specific environment**.

No single type automatically replaces the others.

## 3. Translating Risks into Testable Requirements

Developers must not accept vague requirements like “the API must be secure” and mark them complete after adding an authentication middleware. Every requirement must specify **protected targets, allowed behavior, denied behavior, and verification method**.

Suppose a financial reporting system serves two enterprise tenants, A and B. A user in tenant A knows a report ID from tenant B and attempts to download it via the API.

| Step | Illustrative Content |
| --- | --- |
| **RISK-01** | Tenant B's sensitive reports are exposed because the API checks roles without scoping to tenants. |
| **OBJ-01** | Protect confidentiality and data boundaries between tenants. |
| **REQ-01** | Every read/export report endpoint must verify permissions on the **target report and requester's tenant**. |
| **CTRL-01** | Object-level authorization policy at the service layer, ensuring all API flows share the same rule source. |
| **TEST-01** | Test owner, valid shared user, cross-tenant user, unauthenticated user, recently revoked permission. |
| **EV-01** | Commit, test suite, CI run, review, and corresponding deployment evidence. |
| **FIND-01** | If an export endpoint bypasses authorization checks, log a finding and add regression verification. |

### How Should Acceptance Criteria Be Written?

Example for REQ-01:

1. User A reads tenant A's report when authorized: succeeds and returns only in-scope data.
2. User A tries to read/export tenant B's report: denied, **returning no sensitive content**.
3. Download, preview, bulk export, and other access paths must enforce the same policy.
4. Once shared permissions are revoked, subsequent requests lose access per business rules.
5. Error or missing-object scenarios do not leak out-of-scope content or metadata.
6. The test suite runs in CI and ties results to a specific commit/build.

Depending on policy, the system may return HTTP 403 or intentionally return 404 to limit leaking object existence. **The verification goal is never supplying unauthorized data** and avoiding side channels per the threat model, not assuming a single HTTP status code fits every application.

### Threat Modeling from the Developer's Perspective

When designing a feature, Developers partner with Security and business owners to identify:

- **Assets:** reports, tokens, personal data, approval actions, stored data.
- **Inputs and participants:** users, service accounts, queues, webhooks, partners, admins.
- **Trust boundaries:** Internet → gateway → service → database/object storage; service → partner API.
- **Attacker capabilities:** tampering with IDs, sending arbitrary payloads, using stolen tokens, replaying requests, calling internal services directly.
- **Harmful outcomes:** cross-tenant reads, unauthorized edits, data loss, logging leaked secrets, or outages.
- **Mitigations and evidence:** authorization, validation, signing, rate limits, testing, configs, and telemetry.

STRIDE, attack trees, abuse cases, or other suitable methods can be used; what matters is that threat modeling drives **concrete design decisions and tests**. A threat model is a living document: adding endpoints, trust boundaries, or new data types requires Developers to revisit assumptions.

## 4. Designing and Implementing Application Security Controls

Developers are responsible for selecting, implementing, and verifying application controls commensurate with risk. Key control groups include:

| Topic | Developer Responsibility | Typical Verification |
| --- | --- | --- |
| Authentication & session management | Use proper auth mechanisms, validate tokens/sessions in context, never invent protocols | Test expired sessions, invalid tokens, logout/revocation states |
| Authorization | Check permissions per object and action; deny-by-default principle | Positive/negative tests by role, tenant, resource, and access path |
| Input validation | Validate structure, size, format, business bounds; handle errors safely | Fuzz/boundary tests and malformed input tests |
| Injection prevention | Use parameterized queries, safe APIs for commands/paths/templates | Test special inputs, review risky string-concatenation paths |
| Output data protection | Context-aware encoding (HTML/JS/URL), control returned fields, avoid logging secrets | Test XSS, data exposure, serializers, and DTOs |
| Cryptography | Use approved libraries and algorithms, manage keys/nonces properly, never roll custom primitives | Design review, negative tests, key lifecycle checks |
| External system interaction | Validate target URLs, connection rights, webhook signatures, and anti-replay per threat model | Test spoofed webhooks, disallowed address access, replay |
| Error handling & logging | User errors must not leak stack traces/secrets; logs suffice for investigation and comply with data protection | Test error responses, redaction, correlation IDs, and audit events |
| Dependencies & configuration | Manage versions, scan dependencies, update runtimes/libraries and secure configs | SCA, inventory/SBOM where appropriate, scan and check release artifacts |

Not all security controls reside in code. For instance, TLS termination or cloud IAM may be managed by Ops, yet Developers still must understand trust assumptions and **never trust a client-supplied “user-id” header** simply because a gateway sits in front.

### Java/Spring Boot Example: Object-Level Authorization

For `GET /api/reports/{id}`, an error-prone design merely verifies the user is logged in and has role `USER`, then queries the report by user-supplied ID.

An **illustrative example** moving authorization into the service layer so multiple callers reuse it:

~~~java
@Service
class ReportService {
    private final ReportRepository reports;
    private final ReportPolicy policy;

    ReportService(ReportRepository reports, ReportPolicy policy) {
        this.reports = reports;
        this.policy = policy;
    }

    ReportDto read(UUID reportId, Authentication actor) {
        Report report = reports.findById(reportId)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));

        if (!policy.canRead(actor, report)) {
            throw new AccessDeniedException("Access denied");
        }

        return ReportDto.from(report);
    }
}
~~~

`ReportPolicy.canRead(...)` is the application-implemented policy: verifying authenticated actor, appropriate role, report tenant, sharing permissions, and needed business rules. `ReportRepository`, `ReportPolicy`, and `ReportDto` are illustrative components that must be fully implemented in the real application.

**What must be guaranteed:** every report access path—including exports and batch jobs—passes through the appropriate authorization mechanism; no other endpoint reads directly from the repository bypassing policy. For large-scale data loads, consider scoping queries by tenant at the persistence layer to reduce chances of crossing permission boundaries. In some cases, avoid returning observable differences regarding out-of-scope object existence.

A Spring Security integration test can illustrate the cross-tenant case:

~~~java
@Test
@WithMockUser(username = "alice")
void cannotReadReportFromAnotherTenant() throws Exception {
    mockMvc.perform(get("/api/reports/{id}", tenantBReportId))
            .andExpect(status().isForbidden());
}
~~~

For that test to be credible, fixtures must actually contain a tenant B report, Alice must belong to tenant A, `MockMvc` must run with security filters enabled, and the real route must invoke `ReportService`. Add tests for permitted access, unauthenticated requests, revoked permissions, and export APIs. A test named “cannotRead” that mocks an HTTP 403 does not prove real authorization works.

## 5. Security Testing Is a Routine Development Responsibility

Security tests must verify **intended behavior and prohibited behavior**, not just “happy path” responses.

| Test Category | What to Verify | Evidence to Retain |
| --- | --- | --- |
| Policy unit tests | Allow/deny decisions match actor, resource, and action | Test source, inputs/expected outputs, CI jobs |
| Integration tests | Security filters, controllers, services, and data stores enforce the same policy | Test fixtures, run results in defined environment |
| Negative / abuse tests | Other tenants, guessable IDs, malformed tokens, anomalous payloads, privilege escalation | Failure test cases, reject results, and logged events |
| Regression tests | Previously found bugs do not recur after fixes | Reproduction test, fix commit, before/after results |
| Static code analysis (SAST) | Code patterns that may introduce vulnerabilities | Rule/tool version, findings, triage, and fix decisions |
| Software composition analysis (SCA) | Libraries with vulnerability advisories and impact scope | Dependency list, versions, remediation records |
| Dynamic / application tests | Deployed runtime behavior where safe testing is possible | Environment scope, method, results, limitations |

**A clean report with zero findings does not mean the system has zero vulnerabilities.** Tools have scope and limits; an authorization logic bug can sit completely outside SAST/SCA rules. Nor should tool alerts be handled mechanically: triage based on real exploitability, affected data and assets, and record rationale for any false positives.

### Sample Security Test Specification

~~~gherkin
Feature: Tenant isolation for reports

  Scenario: User cannot read another tenant's report
    Given Alice is authenticated and belongs to tenant A
    And report R-42 belongs exclusively to tenant B
    When Alice requests to read report R-42 via the API
    Then the system returns no report content
    And the request is denied per policy
    And an appropriate event is logged without leaking sensitive data

  Scenario: Authorized user reads a valid report
    Given Bob belongs to tenant B and has read permission for report R-42
    When Bob requests report R-42
    Then the system returns the exact permitted content
~~~

Gherkin is an **expected specification**, not evidence that tests actually ran. Developers must turn scenarios into automated tests or controlled test runs, storing version-bound results.

## 6. Code Review and Change Control

Security review must not become a rubber-stamp check of “at least one approval.” Reviewers must understand the change's **security impact** and have grounds to conclude.

A pull request modifying sensitive functionality should include:

1. **Behavior description:** affected endpoints, data, actors, trust boundaries, and business goal.
2. **Requirement and risk links:** e.g., `REQ-01`, issue, related threat model/ADR.
3. **Control changes:** authentication, authorization, input validation, crypto logic, logging, outbound service permissions.
4. **Meaningful tests:** positive and negative results; reproduction tests if fixing a vulnerability.
5. **Deployment impact:** schema migrations, dependency versions, secrets/configs, needed IAM permission changes, log/backup effects.
6. **Gaps and tracking plan:** untested parts, environment limits, risks needing Security/Service Owner review.

For example, if a PR adds `GET /api/reports/export/{id}` yet tests only the report owner exporting successfully, the reviewer must request a case where **another tenant cannot export**, and verify the new endpoint introduces no bypass path.

Developers must not treat “successfully merged” as proof all security goals are met. A review reduces risk but does not replace executing tests or verifying production configuration.

## 7. Responsibility for Dependencies, Supply Chain, and CI/CD

Software dependencies, build tools, packages, and artifacts are major risk vectors. Developers must work with platform teams to govern points where code can be injected or altered.

~~~mermaid
flowchart LR
    S["Source + dependencies"] --> R["Review and source checks"]
    R --> B["Identified build, managed config"]
    B --> T["Security tests and finding triage"]
    T --> A["Artifact/image digest"]
    A --> D["Approved deploy, environment verification"]
    D --> O["Monitor and reassess controls"]
~~~

Valuable practices include:

- Manage dependency versions and download sources; assess risks of new packages, build plugins, untrusted artifacts, and unmaintained dependencies.
- Use SCA and track advisories affecting active versions; assess **actual reachability/impact** via call paths and environment rather than merely counting alerts.
- Never place secret keys, passwords, or tokens in repositories, test fixtures, or build outputs; enable secret scanning and revocation procedures upon suspected leaks.
- Where appropriate, generate a software bill of materials (SBOM), storing artifact digests and build provenance to trace which build contains which dependency.
- Define security checks in pipelines; failures must follow process rather than disabling gates without review.
- When patching library vulnerabilities, add compatibility tests and reconcile the running image/artifact after deployment.

**CI evidence represents only that run's commit, config, and environment.** If a release uses a different image than tested, or production changes config outside the pipeline, conclusions must be revisited. Developers must provide commit/build/digest to Ops and coordinate verification when controls depend on runtime environments.

## 8. How Do Developers Produce Evidence for Security Assurance?

Evidence serves a specific **claim** and provides enough data for others to verify. Seeing a green checkmark on a CI screen does not tell an assessor which exact tests ran, on which commit, or what risks they covered.

### Illustrative Traceability Chain

~~~text
RISK-01: Cross-tenant report exposure
  -> OBJ-01: Protect information confidentiality
  -> REQ-01: Enforce object-level authorization across all read/export flows
  -> CTRL-01: Authorization policy in ReportService
  -> TEST-01: Cross-tenant and export integration tests
  -> EV-01: Test results + commit + build + review + deployment
  -> CLAIM-01: Control satisfies evaluated scope
~~~

### Sample Evidence Record

The template below is a **reference structure**; values inside `<...>` must be replaced with real artifacts. A blank template does not constitute verified evidence.

~~~yaml
evidence_id: EV-DEV-001
claim_id: CLAIM-01
risk_id: RISK-01
requirement_id: REQ-01
control_id: CTRL-01
system: report-service
assessor_scope: "Tenant-scoped report read and export APIs"
source_commit: "<GIT_COMMIT_SHA>"
build_id: "<CI_BUILD_ID>"
artifact_digest: "<IMAGE_OR_ARTIFACT_DIGEST>"
environment: "<TEST_ENVIRONMENT>"
test_suite: "<TEST_SUITE_NAME>"
test_run: "<CI_RUN_REFERENCE>"
observed_at: "<ISO_8601_UTC>"
result: "<PASS_FAIL_INCONCLUSIVE>"
review_record: "<PULL_REQUEST_OR_REVIEW_ID>"
deployment_reference: "<PRODUCTION_DEPLOYMENT_IF_VERIFIED>"
evidence_artifacts:
  - "<TEST_RESULT_URI>"
  - "<REVIEW_URI>"
  - "<CONFIGURATION_OR_RUNTIME_CHECK_URI>"
limitations: "<UNTESTED_PATHS_OR_ENVIRONMENT_GAPS>"
owner: "<DEVELOPER_OR_TEAM>"
reviewer: "<AUTHORIZED_REVIEWER>"
reassessment_trigger: "<CHANGE_OR_EXPIRY_CONDITION>"
~~~

Quality evidence requires:

| Criterion | Questions Developers Must Answer |
| --- | --- |
| **Relevance** | Does the test/artifact prove the exact linked requirement ID? |
| **Coverage** | Were all access paths, actor types, and key risk scenarios tested? |
| **Provenance** | Is it clear who/which tool generated the artifact, with which code, data, and config? |
| **Integrity** | Can artifact tampering or result swapping be detected? Does storage enforce permissions and change history? |
| **Timeliness and validity** | Do results still represent the current version and target environment? |
| **Reproducibility** | Does a reviewer have enough info to rerun or reconcile per documented method? |
| **Limitations** | Are untested paths, environment differences, assumptions, or residual risks transparent? |

Evidence is often aggregated automatically from CI/CD, ticketing tools, and test results. Yet accountable people must **interpret** what the evidence means: e.g., a passing unit test proves a policy method under mocked conditions, not real auth configuration or production protection.

### Finding and Retest Record

When a test discovers the export API allows cross-tenant access:

~~~yaml
finding_id: FIND-DEV-007
related_requirement: REQ-01
detected_in: "<BUILD_ID>"
affected_entry_point: "GET /api/reports/export/{id}"
reproduction: "<SANITIZED_TEST_CASE_OR_REFERENCE>"
impact: "Potential unauthorized reading of reports outside permitted tenant"
owner: "<RESPONSIBLE_TEAM>"
remediation_commit: "<FIX_COMMIT>"
regression_test: "<TEST_CASE_ID>"
retest_run: "<RETEST_CI_RUN_ID>"
production_verification: "<DEPLOYMENT_AND_RUNTIME_CHECK>"
status: "<OPEN_IN_PROGRESS_VERIFIED>"
residual_risk: "<LIMITATIONS_AND_RISK_OWNER_DECISION>"
~~~

**A closed ticket does not equal a remediated vulnerability.** Concluding “fixed” requires tying to the patch, regression test results, and deployed status if risk exists in production.

## 9. Discovering, Triaging, and Remediating Vulnerabilities

Not all alerts carry the same priority. Developers collaborate with Security, system owners, and Ops to determine:

- **True or false?** Can it be reproduced with suitable inputs and environment; is the report a false positive or a real exploit path?
- **Scope:** which apps, versions, tenants, features, data, roles, environments, and dependencies are impacted?
- **Exploitability:** does it require authentication/privileges, preconditions, or user interaction?
- **Impact:** data leakage, unauthorized modification, availability loss, privilege escalation, supply chain, or compliance impact?
- **Interim mitigations:** can exposure be reduced via config, disabling features, narrowing permissions, or extra monitoring while awaiting a fix?
- **Authority:** does deferral/exception fit policy and who may accept residual risk?

### Verifiable Remediation Workflow

1. **Intake:** log finding with sanitized evidence, reproduction steps, environment, version, and impact path.
2. **Triage:** validate accuracy, prioritize by risk; if active incident suspected, trigger response workflow.
3. **Fix root cause:** make needed design/code/config changes; avoid merely masking bugs with different error messages.
4. **Add regression tests:** tests reproducing the failure case while confirming valid paths still work.
5. **Review:** qualified reviewers check the fix, impact on similar endpoints, and risk of introducing new bugs.
6. **Retest and reconcile release:** retain test results on fixed build, deployment ID, and verify runtime scope as needed.
7. **Evidence-based closure:** update conclusions, evidence, verifier, and limitations; track residual risk or exceptions.

Developers may propose options and present trade-offs. **Risk acceptance decisions** belong to the authorized role, recorded with rationale, scope, duration, compensating controls, and reassessment triggers. Never mark a control “PASS” merely because an exception was approved.

## 10. Responsibilities Before and After Deployment

### Before Release

Developers must help ensure applicable security requirements have acceptance criteria and appropriate evaluation results. Examples:

- Code, migrations, configs, and dependency changes are reviewed.
- Mandatory security tests ran on the release commit/artifact; failures are clearly addressed.
- New access paths are reviewed for authorization and tenant isolation.
- Needed configs/secrets/permissions are aligned with Ops; never widen permissions as a “quick fix.”
- Unresolved critical findings are surfaced with authorized decisions.
- A rollback plan and minimum observability exist to detect control failures.

### After Release

Developers cannot infer from CI that production deployed properly. Coordinate with Ops/SRE to verify **actual artifact digest and configuration**, perform controlled production verification if policy permits, and monitor relevant metrics/logs/alerts.

A change in feature flags, tenant policies, identity providers, or network topology can alter security conditions even when code stays unchanged. When changes affect controls, Developers must reassess related claims and tests.

### During an Incident

Developers supply codebase knowledge, queries, dependencies, data paths, and reproduction capability to the response team. Actions like adding logging, revoking tokens, hotfixing, or rolling back must be coordinated to balance impact reduction with evidence preservation. Never dump secrets or raw user data into logs just to speed up debugging.

Post-incident, Developers analyze technical root cause, add regression tests, audit similar locations for the same bug class, and contribute to postmortem docs. “The system is back up” does not prove the security root cause is fixed.

## 11. Working with Audit and Assessment Teams

Assessors/auditors must **reconcile artifacts against claims**, so Developers must be able to explain:

1. **Which controls live in code?** Enforcement points, call paths, permissions, conditions, and boundaries.
2. **Which requirements are tested?** Requirement IDs, test cases, and pass/fail criteria.
3. **Where does evidence originate?** CI runs, scan reports, repo commits, artifacts, and matching configs.
4. **Who reviewed?** PRs, approvers, review scope, post-review changes.
5. **What remains unproven?** E.g., tests ran only in staging, callbacks uncovered, or production unverified.
6. **How were findings resolved?** Priority, patch, retest, deployment check, and residual risk.

Developers must be transparent about evidence limits. A result of `SAST: 0 high findings` does not prove code lacks flaws; a penetration test report from a prior version does not prove the current release. Independent assessment must be performed by roles designated under governance rather than relying solely on development team self-attestation.

## 12. End-to-End Scenario: Cross-Tenant Report Export Bug

**Context:** a Java/Spring Boot service already enforces authorization when viewing reports in the web UI. A Developer adds `/api/reports/export/{id}` to download CSVs. The new endpoint checks only role `USER`, then fetches data by report ID. A tenant A user can guess a tenant B report ID and download the CSV file.

### Initial Evidence Evaluation

| Artifact | Can Conclude | Cannot Yet Conclude |
| --- | --- | --- |
| Green CI after PR | Configured jobs passed on that commit | Whether security tests cover the export API |
| Has `USER` role annotation | Role check exists at one code point | Whether permitted roles can still read cross-tenant reports |
| Tenant A user views report A | Valid path works | Whether invalid paths are denied |
| Log records `export succeeded` | System logged an export event | Whether that export was properly authorized |

### Developer Actions

**Step 1 — Controlled reproduction.** Use simulated tenants A and B, unauthorized accounts, and test data reports. Capture sanitized request/response, app version, and actual outcome. Do not access real customer data to gather evidence.

**Step 2 — Root cause.** Discover the export path called the repository directly, whereas the read path used `ReportPolicy.canRead`. Inspect batch endpoints, download links, previews, and related callbacks for the same authorization bypass.

**Step 3 — Fix the control.** Route exports through the same object-level and tenant-scoped authorization mechanism; check protection from link generation through download if using temporary URLs. Add tests for authorized, unauthorized, cross-tenant, revoked access, and replayable paths per policy.

**Step 4 — Technical verification.** Regression tests with the original failing payload must deny; valid requests continue succeeding. PR is reviewed; store commit, build, test suite, and relevant SAST/SCA results.

**Step 5 — Deployment handoff.** Coordinate with Ops to verify image digest and rollout; run controlled verification in target environment if permitted. Review logs with Security to determine if pre-fix exploitation occurred and assess impact scope.

**Step 6 — Close the finding.** Record before/after tests, timestamp and fixed build, reviewer, residual risk, and reassessment triggers. Never conclude the entire system is “completely secure” just because one export flow was patched.

### Minimum Evidence Package for the Scenario

| ID | Artifact | Provider | Purpose |
| --- | --- | --- | --- |
| EV-D1 | Cross-tenant reproduction test on buggy build | Developer | Proves violating behavior |
| EV-D2 | PR, diff, and authorization policy review | Developer / Reviewer | Proves control change |
| EV-D3 | Positive/negative integration tests on fixed build | Developer / CI | Proves behavior changed |
| EV-D4 | Artifact digest and deployment status | Ops with Developer | Links test evidence to target environment |
| EV-D5 | Audit records and impact scope analysis | Security / Ops with Developer support | Assesses pre-fix risk |
| EV-D6 | Retest conclusion and finding closure approver | Assigned assessor | Closes status on substantiated grounds |

## 13. Developer Metrics and Activity Cadence

To make continuous assurance manageable, engineering teams should embed activities into development workflows rather than waiting for audit day.

| Trigger Point | Developer Activity | Evidence |
| --- | --- | --- |
| Sensitive feature design | Update risk/abuse cases, requirements, and threat model | Tickets, ADRs, traceability |
| Every PR affecting controls | Review security impact, run tests, triage tool results | Diffs, approvals, CI results |
| Dependency / runtime updates | Triage advisories and compatibility/security impact | SCA findings, tests, update decisions |
| Pre-release | Confirm acceptance criteria, tests, artifacts, and open risks | Build ID, digest, release checklist |
| Vulnerability discovered | Reproduce, fix, regression test, review, and handoff | Findings, remediation PR, retests |
| Post-incident or trust boundary change | Analyze root cause, update controls and evidence | Post-incident review, tests, updated threat model |
| Organization-defined cadence | Audit skipped tests, controls lacking or nearing stale evidence | Evidence register, backlog, and owners |

Useful metrics: % of high-risk requirements with executed negative tests, finding remediation time by severity, % of vulnerabilities re-verified on deployed builds, number of controls lacking valid evidence, % of critical dependencies assessed.

**Do not optimize solely for easy-to-report numbers.** For instance, adding meaningless tests or mass-closing findings improves dashboards without improving security. Metrics must sit in the context of scope, test quality, control effectiveness, and real risk.

## 14. Common Misconceptions

| Misconception | Why Is It Wrong? | Better Practice |
| --- | --- | --- |
| “Security is the Security Team's job.” | Code, APIs, and data designed by Developers can directly create vulnerabilities. | Developers own assigned application controls and collaborate on specialist reviews. |
| “Authentication is enough.” | Authenticated users can still escalate into others' objects. | Check authorization per resource/action; test unauthorized access. |
| “Passing unit tests mean production is safe.” | Unit tests mock many parts; production has distinct configs and artifacts. | Run integration tests and reconcile version/deployment. |
| “Zero SAST alerts means zero bugs.” | SAST cannot verify business logic and authorization correctness. | Combine threat modeling, reviews, and behavioral security tests. |
| “Just fix the code; Ops will figure it out.” | Fixes might remain undeployed or need permission, schema, secret, and runbook updates. | Clearly hand off impacts and post-release verification steps. |
| “Closed ticket means the security finding is gone.” | Lacks retest and deployment evidence. | Bind closing criteria to tests, builds, and live environments. |
| “Developers can self-accept risk to ship fast.” | Decision authority depends on governance and risk level. | Present options, evidence, and limits to proper approvers. |
| “Evidence is a green CI screenshot.” | Lacks provenance, scope, conditions, and requirement links. | Retain reports with IDs, versions, test cases, timestamps, and reviewers. |

## 15. Applied Exercise

**Scenario:** a development team delivers a feature updating payee details. The story states “user must be logged in.” Post-release, assessors discover user A can modify user B's details by swapping `recipientId` in JSON. The Developer notes the endpoint enforces JWT and all tests PASS.

Address the following:

1. Which security objectives were impacted? Why is a valid JWT insufficient to prove permission to edit `recipientId`?
2. Rewrite at least **two testable security requirements** and matching negative test cases.
3. Allocate duties among Developer, Tech Lead, Security, Ops, and risk owner during remediation.
4. List evidence required to prove the fix is effective in production.
5. If same-day patching is impossible, who may decide interim mitigations/exceptions? What must the record contain?

### Answer Guide

| Question | Suggested Analysis |
| --- | --- |
| 1 | Confidentiality/integrity and object-level authorization may be compromised. JWT verifies identity/claims per policy, without proving the user holds edit rights over the target object. |
| 2 | “Only principals authorized on a payee may update that record”; “out-of-scope edits are rejected without mutating data.” Test user A editing B's recipient, missing-permission tokens, swapped IDs, revoked rights, alternate API paths. |
| 3 | Developer reproduces/fixes/tests; Tech Lead reviews and owns technical accountability; Security assesses threat/exposure; Ops coordinates deploy/logs; risk owner decides accepted residual risk per policy. |
| 4 | Pre-fix failing test, post-fix passing test, PR/review, commit and CI, artifact digest, deployment evidence, controlled verification in target environment, and limitations note. |
| 5 | Policy-authorized approver grants exception; record captures impact, interim measures, owner, expiration, review triggers, and fix/verification plan. Exceptions do not turn a flaw into a passing control. |

**Self-practice task:** pick an endpoint in a Java app you are studying (data read, file export, or profile update). Write a record tracing `RISK` → `REQ` → `CTRL` → `TEST` → `EV`; specify at least three denied cases, one permitted case, and explain **what evidence is still missing** to conclude the control is effective in production.

## Key Takeaways

- Developers hold a central role in **security assurance**, directly implementing and verifying application-layer security controls.
- Work must follow **risk → requirement → control → test → evidence → assessment → remediation and retest**, with clear owners.
- **Authentication does not replace authorization**, passing tests do not replace scope checks, and green CI does not replace production environment evidence.
- Quality evidence ties to **claims, scope, commit/build, timestamps, methods, results, and limitations**; findings close only after appropriate re-verification.
- Developers coordinate with Tech Leads, Security, Ops, risk owners, and Audit to sustain a **continuous** security assurance program across development and operations.
