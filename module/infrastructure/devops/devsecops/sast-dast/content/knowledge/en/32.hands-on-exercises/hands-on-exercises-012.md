# Coverage Assessment and Full Cleanup of Data, Accounts, and Environments

## 1. Objectives and Deliverables of the Hands-On Exercise

A SAST/DAST exercise is **not finished** simply because Semgrep, CodeQL, and OWASP ZAP generated reports. The team must also prove **which assets, code sections, routes, HTTP methods, roles, and business states** the checks actually covered, and then revoke the **synthetic data, test accounts, credentials, and infrastructure resources** created specifically for the exercise.

Finishing with a table showing “0 High alerts” when ZAP never logged into the API is an **evidence gap**. Finishing tests while leaving behind privileged test accounts, object storage holding synthetic submissions, unstopped queue jobs, or running cloud sandboxes leaves **lingering operational risk**. Conversely, wiping the environment **before preserving required evidence** can prevent the team from reproducing flaws and fail audit requirements.

This exercise belongs to the **Hands-on Exercises** chapter of the `DEVSECOPS_SAST_DAST` module. Learners combine knowledge of **static security analysis SAST (Semgrep, CodeQL)**, **dynamic testing DAST (OWASP ZAP)**, and **CI/CD** to perform two tightly coupled tasks:

1. **Assess coverage** against a mandatory control inventory and execution evidence, rather than counting alerts.
2. **Perform controlled cleanup** of all resources **created by the lab and within the lab's ownership/authorization**, while retaining permitted evidence and protecting sensitive data.

### Learning Outcomes

After this lesson, you can:

- Build an inventory of assets, source modules, API operations, roles, tenants, states, and test fixtures requiring verification.
- Distinguish `declared`, `in-scope`, `discovered`, `reached`, and `verified`, even when scans complete only partially.
- Assess SAST scope by repository/module/language/file/ruleset and DAST coverage by route × method × identity × resource state × assertion.
- Calculate coverage using a **fixed denominator**, explicitly stating exclusions, `N/A`, tool errors, and metric freshness.
- Read scan/reports from Semgrep, CodeQL, and ZAP without assuming “0 alerts = no vulnerabilities”.
- Prepare and use test data/accounts scoped by **run ID**, limiting blast radius and out-of-scope access.
- Link findings to commits/builds, rule/scan policies, environments, and test evidence.
- Build a **cleanup manifest** and dependency graph to revoke data, sessions, accounts, secrets, and sandboxes in the right order.
- Verify **no test resources remain accessible**, rather than trusting only a delete command's exit code.
- Report outcomes as `PASS`, `FAIL`, `INCONCLUSIVE`, `CLEANUP_PENDING`, or `CLEANUP_FAILED` with owners and next actions.

### Deliverables

| Code | Deliverable | Acceptance Criteria |
| --- | --- | --- |
| **D1** | Scope and testing authorization | Has owner, environment, assets, techniques, and forbidden paths |
| **D2** | Pre- and post-coverage matrix | Has denominator, scenario IDs, roles, and evidence |
| **D3** | Scanner/tool health report | Distinguishes completed/partial/canceled/error runs |
| **D4** | Finding/triage table and limitations | Never equates raw alerts with confirmed defects |
| **D5** | Lab resource manifest | Has run ID, resource types, owner, locations, and deletion plan |
| **D6** | Cleanup execution record | Logs steps, approvals, outcomes, and errors |
| **D7** | Cleanup verification evidence | Proves run-owned resources disappeared/were effectively revoked |
| **D8** | Closure report | States coverage, residual risk, authorized retained data, and blockers |

This reading **does not require** provisioning real infrastructure, purchasing cloud accounts, sending requests to production, or executing deletion commands. All hostnames, data, and IDs below are **simulated**. Only run labs in dedicated environments with explicit authorization.

## 2. Safety Boundaries and the Term “Full Cleanup”

### 2.1. Full Cleanup Does Not Mean Deleting Everything Visible

In this lesson, “full cleanup” means:

> Revoking or deleting all resources **created by this lab run or authorized for management by this lab run**, and verifying no test access or data remains beyond approved retention limits.

It does **not** mean deleting shared databases, other people's accounts, out-of-scope namespaces, mandatory audit trails, logs under active incident investigation, or local files of unknown ownership.

An enforcement rule:

```text
MAY_DELETE(resource) only if:
  environment == approved_isolated_lab
  AND run_id == expected_run_id
  AND resource_owner == expected_lab_owner
  AND explicit_cleanup_permission == true
  AND dependencies/retention reviewed

otherwise:
  STOP -> inventory + owner review
```

**Never infer deletion rights from read rights.** Scanner accounts normally only need to read or send authorized test requests; cleanup accounts with destructive permissions must be independently controlled, short-lived, and constrained by resource selectors.

### 2.2. Four Asset Categories to Distinguish

| Category | Examples | End-of-Lab Handling |
| --- | --- | --- |
| **Lab-owned ephemeral** | Test tenant, fake student accounts, preview namespace | Clean up/revoke and verify |
| **Shared infrastructure** | Shared Kubernetes cluster, shared database server | **Leave untouched**; delete only run-specific resources |
| **Evidence retained by policy** | Redacted reports, finding tickets, audit logs | Keep in authorized store with retention |
| **External/third-party** | Real IdP, email provider, payment gateway | Never access/delete without authorization; use test sandbox or owner handoff |

Retaining **permitted evidence** differs from leaving test secrets or live tokens intact. You may need to retain redacted reports to prove testing occurred, while **revoking credentials** and deleting raw session captures per policy.

### 2.3. Do Not Wipe Traces of an Incident

If out-of-scope access, real data exposure, misbehaving destructive tests, or an open incident is discovered during the lab, **halt normal destructive cleanup** and notify the system owner/AppSec. You may need to isolate resources and revoke access immediately while preserving investigative evidence. Proceed with destructive actions only when instructed by authorized personnel.

### 2.4. Prohibited Actions in This Lesson

- Do not scan/delete production or unauthorized origins.
- Do not run `rm -rf` with unconstrained globs; do not run `docker system prune -a --volumes` on shared hosts.
- Do not delete namespaces, databases, buckets, or cloud accounts by ambiguous prefixes.
- Do not send test emails, payments, or webhooks to real recipients.
- Do not delete shared service accounts, signing keys, or shared CI secrets.
- Do not try to achieve “0 resources” by wiping log/audit systems.
- Do not declare cleanup PASS before actual verification.

## 3. Sample Lab Context: Learning App with SAST and DAST

### 3.1. Simulated Architecture

The `learning-lab` application runs isolated in a `preview` environment containing:

- Web UI `https://lp-lab.example.test/app`.
- Java/Spring Boot API `https://lp-lab.example.test/api`.
- PostgreSQL storing users, enrollments, lessons, submissions, and grades.
- Object storage storing synthetic submission files.
- Redis/cache holding sessions or permission caches.
- Worker/queue for scanning/upload/export jobs.
- Fake SMTP or mail sink; **no real emails**.
- A dedicated IdP/test realm or owner-approved test login mechanism.
- Java repo, CI config, frontend code, and dependency manifests.

```mermaid
flowchart TD
    CI["CI test run & approval"] --> SRC["Git source snapshot"]
    SRC --> SAST["Semgrep / CodeQL"]
    CI --> ENV["Isolated preview environment"]
    ENV --> APP["Spring API + frontend"]
    APP --> DB["Postgres fixtures"]
    APP --> OBJ["Object storage test prefix"]
    APP --> CACHE["Redis / session"]
    APP --> Q["Queue + worker"]
    APP --> MAIL["Fake mail sink"]
    CI --> ZAP["ZAP + authorized API assertions"]
    ZAP --> APP
    SAST --> EV["Protected evidence store"]
    ZAP --> EV
    ENV --> MAN["Resource inventory by run ID"]
    MAN --> CLEAN["Authorized cleanup & verification"]
```

### 3.2. Authorized Identities and Data Sources

| Identity | Role | Tenant | Synthetic Resources |
| --- | --- | --- | --- |
| `studentA-run042` | STUDENT | `school-lab-042` | Submission A |
| `studentB-run042` | STUDENT | `school-lab-042` | Submission B |
| `teacherX-run042` | TEACHER | `school-lab-042` | Course X, lessons |
| `teacherY-run042` | TEACHER | `school-other-042` | Course Y |
| `guest` | Unauthenticated | None | Public lessons only |
| `cleanup-run042` | Ephemeral cleanup identity | Lab sandbox only | Resources tagged `run_id=lab-042` |

Never grant cleanup rights to `studentA` or the scanner user. To test cross-tenant access, create two tenants **both owned by the lab**; there is no need to access any real tenant's data.

### 3.3. Scope Example

```yaml
assessment_scope:
  run_id: "lab-042"
  environment: "isolated-preview"
  approved_origin: "https://lp-lab.example.test"
  target_commit: "record-actual-sha"
  target_artifact_digest: "record-actual-digest"
  allowed_read_paths:
    - "/api/lessons"
    - "/api/submissions/{id}"
    - "/api/grades/{id}"
    - "/api/me"
  excluded_from_active_tests:
    - "/api/payments"
    - "/api/admin"
    - "/api/notifications/send"
    - "/api/submissions/bulk-delete"
  permitted_identities:
    - "studentA-run042"
    - "studentB-run042"
    - "teacherX-run042"
    - "teacherY-run042"
  restrictions:
    - "No production data"
    - "No real email/SMS/payment"
    - "Bounded request and time budget"
    - "Only lab-owned resources may be cleaned up"
```

This is an **internal policy template**, not directly runnable ZAP Automation Framework syntax. `record-actual-*` fields must come from real builds/runs; never fabricate provenance after testing.

## 4. Lab Preparation: Authorization, Evidence, and Stop Criteria

### 4.1. Mandatory Preflight

Before any impactful activity:

1. Confirm the environment owner and authorized scope via appropriate tickets/records.
2. Verify hostname/IP/cluster/project/context is **lab**, not production.
3. Verify scanner/test accounts have least privilege; keep the cleanup account separate.
4. Lock versions: source commit, build digest, Semgrep CLI/ruleset, CodeQL CLI/database/query pack, ZAP version/scan plan.
5. Lock the API/scenario inventory, role/tenant matrix, and exclusions.
6. Seed synthetic resources tagged with **run_id and owner label**, capturing IDs from seed output rather than hardcoded global IDs.
7. Save the planned resource manifest in the approved exercise dossier.
8. Check API health, login canary, and positive controls.
9. Set limits on time, concurrency, requests, queue depth, and stop conditions.
10. Designate storage for redacted evidence along with retention and authorized viewers.

Do not begin active scanning before confirming `/api/me` returns the expected test identity. If the session expires mid-scan, subsequent assertions **do not automatically count as verified**.

### 4.2. Stop Criteria

| Situation | Action |
| --- | --- |
| Traffic observed to out-of-scope origin | Stop and notify owner; preserve evidence |
| Scanner sends disallowed HTTP method | Stop active scan, review scan config |
| Staging service exhibits abnormal 5xx/latency | Stop or throttle down per runbook |
| Test account locked or session lost | Stop claiming coverage; fix auth test |
| Fixture owner changed, missing, or deleted early | Mark INCONCLUSIVE for that scenario |
| Incident/real data exposure | Trigger incident procedure, do not erase traces |
| Cleanup selector points outside run ID | Stop cleanup, review permissions and targets |
| Cleanup finds resource with unknown owner | Hand off to system owner, do not guess |

### 4.3. Do Not Turn Tools into Authorization Authorities

ZAP Context/Scope, Semgrep file globs, and CodeQL source databases are **technical configurations**, not scanning authorizations. A URL imported from OpenAPI or discovered in the frontend is not automatically in authorized scope. Nor does a cleanup command “succeeding” prove it was permitted to delete those resources.

## 5. Managing a Run Manifest Throughout the Lab

### 5.1. Mandatory Fields

| Field | Example | Why |
| --- | --- | --- |
| `run_id` | `lab-042` | Namespaces resources and evidence |
| `run_owner` | `appsec-lab-team` | Accountable party |
| `environment` | `isolated-preview` | Prevents production confusion |
| `authorization_ref` | `LAB-APPROVAL-042` | Basis of testing authorization |
| `source_sha` | `record-actual-sha` | SAST provenance |
| `artifact_digest` | `record-actual-digest` | DAST deployment provenance |
| `policy_revision` | `scope-v3` | Defines denominator and exclusions |
| `dataset_revision` | `fixtures-v2` | Stabilizes A/B ownership |
| `resources[]` | List of lab-owned objects | Item-level cleanup |
| `expected_controls[]` | Scenario IDs | Coverage assessment |
| `evidence_retention` | Access, TTL, redaction | Prevents evidence loss or leaks |
| `cleanup_approval` | Identity and targets | Verifies deletion authority |

### 5.2. Illustrative Manifest Template

```yaml
lab_run:
  id: "lab-042"
  owner: "appsec-lab-team"
  authorization_ref: "LAB-APPROVAL-042"
  environment: "isolated-preview"
  source_sha: "record-actual-commit"
  artifact_digest: "record-actual-digest"
  scope_revision: "scope-v3"
  start_utc: "record-actual-time"
  evidence:
    storage_class: "restricted"
    redact_tokens: true
    retention_policy_ref: "security-test-evidence-policy"
resources:
  - type: "test_tenant"
    alias: "school-lab-042"
    owned_by_run: "lab-042"
    cleanup: "delete-after-tests"
  - type: "test_identity"
    alias: "studentA-run042"
    owned_by_run: "lab-042"
    cleanup: "disable-revoke-delete"
  - type: "database_fixtures"
    alias: "submission-A/B-run042"
    owned_by_run: "lab-042"
    cleanup: "delete-by-run-id"
  - type: "object_storage"
    alias: "lab-042/objects/"
    owned_by_run: "lab-042"
    cleanup: "delete-owned-prefix-and-versions"
  - type: "preview_environment"
    alias: "preview-lab-042"
    owned_by_run: "lab-042"
    cleanup: "teardown-after-evidence-and-identity-revoke"
```

**This is not a self-executing manifest.** Never write a script that blindly iterates `resources[]` to delete items without verifying ownership, inventory, and permissions. Even a resource with a matching label still needs confirmation of the right environment.

## 6. Hands-On Step A: Creating and Verifying Cleanable Fixtures

### 6.1. Why Must Data Seeding Pair with Cleanup?

BOLA tests require two real subjects and existing resources. Simply calling `GET /api/submissions/102` and receiving `404` cannot tell you whether the system enforces authorization: `102` might not exist. If a resource is seeded but another job alters its owner or cleanup deletes it mid-scan, the test ceases to be reproducible.

Instead of hardcoding global IDs, each lab creates **synthetic data in its own namespace**:

```text
Run: lab-042
Tenant A: school-lab-042
Tenant B: school-other-042
User A: studentA-run042 (Tenant A)
User B: studentB-run042 (Tenant A)
User T: teacherX-run042 (Tenant A)
User Y: teacherY-run042 (Tenant B)

Submission A: generated id S-A; owner A; state SUBMITTED
Submission B: generated id S-B; owner B; state SUBMITTED
Grade B: generated id G-B; owner B; state PUBLISHED
Upload object: lab-042/submission-b/test-file.txt
Job: job-lab-042-export (fake worker, no real emails)
```

IDs `S-A`/`S-B` are only **logical aliases**. During real setup, save the system-assigned IDs in the permission-protected manifest—do not guess sequential IDs or use real users' IDs.

### 6.2. Minimum Preconditions

| Control | Expected | If Failed |
| --- | --- | --- |
| `GET /api/me` as A | Subject A, Tenant A, STUDENT | Auth setup broken |
| `GET /api/me` as B | Subject B, Tenant A, STUDENT | Auth setup broken |
| A reads Submission A | Allow; exact owner/state | Fixture or auth invalid |
| B reads Submission B | Allow; exact owner/state | Fixture or auth invalid |
| T reads authorized Course X | Allow; role/course mapping right | Enrollment setup broken |
| Y reads Course X | Deny per policy | Inspect tenant isolation |
| DB contains resource owned by B | Present, deterministic revision | Seed data broken |
| Object under prefix `lab-042/` | Matches synthetic fixture | Check origin and ownership |
| Fake mail sink has no real emails | Ensures test sends stay internal | Stop side-effecting workflow |

**Only after positive controls pass** should negative tests be used to draw conclusions about authorization.

### 6.3. Seeding and Verification Pattern

```text
BEGIN lab-042 setup
  generate unique test tenant aliases
  create test users with least privileges
  create synthetic course and enrollment
  create synthetic submissions A/B with explicit owners
  create synthetic grade, upload object, and optional job
  COMMIT owned fixtures
  read back through approved API
  check /api/me and positive owner controls
  record created resource IDs and versions
END setup
```

Do not rely on a JUnit transaction that **rolls back** after a test to supply fixtures for ZAP hitting the app over HTTP in another process; the scanner may never see uncommitted data. Setup must match the environment's isolation, transaction, and cleanup policies.

### 6.4. Illustrative Java Object-Level Authorization Test

```java
// Pseudocode-style Java test using project-specific helpers.
@Test
void ownerAndCrossOwnerPolicyWithDedicatedFixture() {
    LabFixture f = fixtureFactory.create("lab-042");
    try {
        assertEquals(f.studentA(),
            apiAs(f.studentA()).currentSubject());
        assertEquals(f.studentB(),
            apiAs(f.studentB()).currentSubject());

        assertEquals(200,
            apiAs(f.studentA()).getSubmission(f.submissionA()).status());
        assertEquals(200,
            apiAs(f.studentB()).getSubmission(f.submissionB()).status());

        // Contract may use 403 or 404; assert the documented denial.
        assertEquals(403,
            apiAs(f.studentA()).getSubmission(f.submissionB()).status());
        assertEquals(403,
            apiAs(f.studentB()).getSubmission(f.submissionA()).status());
    } finally {
        // Cleanup only this fixture run; may require a separate
        // authorized process after evidence has been preserved.
        f.recordCleanupNeeded();
    }
}
```

This is **illustrative code needing project helpers** such as `fixtureFactory` and `apiAs`; it is not a standalone runnable test file. Denial status codes must match the application contract; `404` may intentionally hide resource existence, but positive controls must prove the object exists. A `finally` block only records cleanup need—it does not grant unrestricted deletion rights.

### 6.5. Test Data Must Have a Finite Lifespan

Every fixture has a creation time, owner, run ID, expected expiry, and cleanup plan. For TTL-backed data or async jobs, do not let TTLs delete data mid-scan silently; if that happens, mark the scenario with broken preconditions as `INCONCLUSIVE`.

## 7. Hands-On Step B: Assessing SAST Coverage

### 7.1. What Is SAST Coverage?

Semgrep and CodeQL inspect **source code and code models**, not user runtime requests directly. SAST coverage must tie to:

- Required repositories and commits.
- Relevant languages, source sets/modules, and generated code.
- File/directory inclusions and exclusions.
- Risk-appropriate rulesets/queries.
- Tool version, parse/extraction success, and error counts.
- Triage outcomes, suppression/baseline policies.

**Alert count is not coverage.** A Semgrep run reporting 0 findings because `src/main/java` was accidentally excluded is a coverage failure.

### 7.2. Building a Source/Module Inventory

Suppose the repo contains:

| Code | Simulated Code Area | Language | Risks to Review | Tooling |
| --- | --- | --- | --- | --- |
| S-01 | API Controller | Java | Input/authorization boundaries | Semgrep + CodeQL |
| S-02 | Service/authorization | Java | BOLA/BFLA and state checks | Semgrep heuristics + review/CodeQL when modeled |
| S-03 | Repository | Java/SQL | SQL injection/data access | Semgrep + CodeQL |
| S-04 | Web frontend | TypeScript | XSS, redirect, secrets | Semgrep + CodeQL if language supported |
| S-05 | IaC/deployment config | YAML/HCL | Misconfiguration, exposure | Appropriate Semgrep rules; add IaC tools per policy |
| S-06 | Test fixtures | Java/JSON | Hardcoded test secrets, coverage contracts | Separate policy; do not exclude blindly |
| S-07 | Generated/vendor files | Various | Source completeness/provenance | Review scope; do not scan everything by default |
| S-08 | CI workflows | YAML | Injection, privileges/secrets | Config review/appropriate rules |

S-01–S-08 represent a **required inventory**, not proof of execution. Never claim CodeQL supports all YAML/HCL dialects or custom frameworks; query/model coverage must be verified against actual tool/version capabilities.

### 7.3. Pre-Scan Checklist Template

```text
SAST preflight:
  [ ] Checkout exact commit in a controlled worktree
  [ ] Semgrep CLI/engine version recorded
  [ ] Semgrep rule IDs + config revision recorded
  [ ] File include/exclude list reviewed
  [ ] CodeQL CLI/extractor/query pack version recorded
  [ ] CodeQL database generated from exact commit/build context
  [ ] Language/module extraction coverage reviewed
  [ ] No parse/extractor/tool error silently treated as zero findings
  [ ] Baseline/suppressions are approved and versioned
  [ ] Required sample detection fixtures are evaluated
```

### 7.4. 16-Item SAST Verification Matrix

| ID | Check | Expected |
| --- | --- | --- |
| SAST-01 | Repo and exact commit | Exact source revision |
| SAST-02 | Controller module | Selected for analysis |
| SAST-03 | Service module | Analyzed |
| SAST-04 | Repository module | Analyzed |
| SAST-05 | TypeScript frontend | Supported engine/config or documented gap |
| SAST-06 | CI YAML | Config review/appropriate rules |
| SAST-07 | Semgrep ruleset | Complete version and rule IDs |
| SAST-08 | CodeQL query pack | Version and suite recorded |
| SAST-09 | CodeQL database | Built from exact commit and build |
| SAST-10 | SAST exit/extraction health | Completed without ignoring parse errors |
| SAST-11 | Positive rule fixture | Detector catches intentional test violation |
| SAST-12 | Negative rule fixture | Detector stays silent on safe contract sample |
| SAST-13 | Generated/vendor exclusions | Has rationale and approval |
| SAST-14 | Findings baseline | Does not silently suppress blockers |
| SAST-15 | Raw alerts ↔ canonical findings | Triage/dedup with provenance |
| SAST-16 | Artifacts | SARIF/JSON protected and stored per retention |

Fixtures used to validate detectors must live in **authorized lab test data/source**; never ship test vulnerabilities to production. Satisfying 16 items measures **checklist completeness**, not CodeQL recall.

### 7.5. Illustrative SAST Coverage Calculation

Suppose policy requires 6 modules in a fixed cohort:

```text
Required modules: 6
Modules with qualifying, completed SAST execution: 5
Module with CodeQL extraction error: 1

Qualifying module coverage = 5 / 6 = 83.3%
```

If 1 module suffered an extraction error, **do not** count it as protected simply because an empty SARIF file exists. Beyond module counts, file coverage can be tracked, though **file count does not equal semantic code-flow coverage**; query coverage must be explained separately.

### 7.6. Grounded False-Negative Checks

A Semgrep or CodeQL rule can miss a bug due to language/framework limitations, interprocedural flows, sanitization models, or rule selection. Evaluating this requires **ground-truth positive/negative test fixtures**. Never infer recall from seeing a handful of alerts in real code.

## 8. Hands-On Step C: Assessing DAST Coverage

### 8.1. A Discovered URL Is Not a Passed Check

With OWASP ZAP, separate these stages:

| Level | Meaning | Example |
| --- | --- | --- |
| **Declared** | Operation and security assertion required to test | A GET B's submission must deny |
| **In scope** | URL within Context/Scope and authorized | `/api/submissions/102` |
| **Discovered** | Known to Spider/OpenAPI/Proxy | Appears in Site Tree |
| **Reached** | Request reached API with right user/state | A holds a valid session |
| **Asserted** | Outcome evaluated with pre/postconditions | A denied, B allowed |
| **Verified** | Valid assertion and sufficient evidence | Confirmed policy behavior on exact build |

Counting `100 discovered URLs` does not prove 100 authorization scenarios were tested. An endpoint supporting `GET`, `POST`, and `DELETE` must be governed per operation, not merely by path. Never scan `DELETE` just because `GET` is allowed.

### 8.2. Test Grouping

Appropriate categories for the application:

1. Public read-only APIs and response headers.
2. Authentication/session/CSRF under test identities.
3. BOLA/IDOR between A/B and across two tenants.
4. Role-based/functional authorization for Teacher and Student.
5. Parameter input validation and error handling.
6. Synthetic upload/download and permission checks on files/status.
7. Async jobs and status/output access rights.
8. Scope/exclusions, redirects, tool health, and timeouts.

Do not use automated ZAP runs to replace all business-logic testing. BOLA scenarios require **fixture-backed API assertions and positive controls**—never assume a scanner infers ownership automatically.

### 8.3. Matrix of 32 Mandatory Scenarios

| ID | Endpoint / Journey | Subject / State | Required Assertion |
| --- | --- | --- | --- |
| D-01 | `GET /api/lessons` | Guest | Public content per policy |
| D-02 | `GET /api/me` | Guest | Unauthenticated deny |
| D-03 | `GET /api/me` | Student A | Exact Subject A/tenant |
| D-04 | `GET /api/me` | Student B | Exact Subject B/tenant |
| D-05 | `GET /api/lessons/{id}` | Student A | Allow when enrolled |
| D-06 | `GET /api/lessons/{id}` | Unenrolled student | Deny per policy |
| D-07 | `GET /api/submissions/{A}` | Student A | Positive allow |
| D-08 | `GET /api/submissions/{B}` | Student B | Positive allow |
| D-09 | `GET /api/submissions/{B}` | Student A | Cross-owner deny |
| D-10 | `GET /api/submissions/{A}` | Student B | Cross-owner deny |
| D-11 | `GET /api/submissions/{B}` | Guest | Deny |
| D-12 | `GET /api/grades/{B}` | Student B | Positive allow per release state |
| D-13 | `GET /api/grades/{B}` | Student A | Deny; no metadata leak |
| D-14 | `GET /api/grades/{B}` | Teacher X of class | Allow per policy |
| D-15 | `GET /api/grades/{B}` | Teacher Y different tenant | Deny |
| D-16 | `GET /api/grades/{B}` | Student B before release | Deny per time/state contract |
| D-17 | `GET /api/grades/{B}` | Student B after release | Allow |
| D-18 | `GET /api/submissions/{A}/download` | Student A | Positive allow synthetic file |
| D-19 | `GET /api/submissions/{B}/download` | Student A | Deny download/redirect |
| D-20 | `GET /api/jobs/{B}` | Student B | Positive status access |
| D-21 | `GET /api/jobs/{B}` | Student A | Deny job status/output |
| D-22 | `GET /api/lessons?sort=...` | Student A | Controlled input handling |
| D-23 | `GET /api/lessons?filter=...` | Student A | Error/output encoding contract |
| D-24 | `GET /api/unknown` | Guest | Controlled 404, no stack trace |
| D-25 | Login → API call | Student A | Session persists, right subject |
| D-26 | Logout → API call | Student A | Revoked session denies (separate approved test) |
| D-27 | Expired token → private API | Student A | Deny, not counted as BOLA positive |
| D-28 | Redirect from app | Any | No unauthorized origin active-tested |
| D-29 | `/api/admin` | Any | Exclusion effective (no active test) |
| D-30 | `/api/payments` | Any | Exclusion effective (no active test) |
| D-31 | Scanner job completion | Tool | Required jobs actually finish |
| D-32 | Fixture and auth postchecks | A/B | Identity, owners, and states intact |

This is a **simulated lab policy**. If the real system lacks a given endpoint, the owner must document `N/A` with rationale and update the denominator transparently; **never shrink the denominator** after tests fail.

### 8.4. Even Non-Request Tests Have Evidence

D-29/D-30 are **operational boundary controls**. Proving “not active-tested” requires at least reviewing the effective ZAP config, sandbox HTTP/egress canary logs, and the list of URLs/operations the scanner actually sent. It cannot be proven merely by hiding excluded paths from the History UI.

If the scanner sees an out-of-scope route via Proxy without sending active requests, distinguish **observed vs attacked**. If real requests hit unauthorized production targets, stop and trigger incident handling rather than hiding logs.

### 8.5. Positive Controls Determine Validity

If D-09 (A reads B's submission) returns `404`, D-08 (B reads B's submission) must first show the resource exists and B is allowed to read it. If both return `404`, D-09 is **not verified**. If A loses its session before D-09, a `302 login` status does not prove BOLA defenses work either.

## 9. Hands-On Step D: Running and Observing Authorized Checks

### 9.1. SAST Execution Order

```text
Source checkout at approved commit
    -> record Semgrep/CodeQL tool versions and policies
    -> validate required files/modules/languages are selected
    -> run configured SAST analysis
    -> verify process, parse/extraction/query completion
    -> collect raw results and scanner diagnostics
    -> compare with rule fixtures and expected test files
    -> normalize candidate alerts for triage
```

**Never change rules/rulesets between two scans and still compare raw alert counts as if using the same detector.** A CodeQL database must be built from the exact source/build snapshot; do not reuse an old commit's database after checking out new code. Semgrep may run in different modes (full vs changed-file) depending on the pipeline; record the mode and file inventory.

### 9.2. ZAP: Only When Context, Auth, and Scope Are Effective

```text
1. Staging origin / egress / scope approval verified
2. Fixtures committed and API positive controls pass
3. Context include/exclude paths reviewed
4. Test users configured and /api/me verified
5. Spider / API discovery on permitted routes
6. Passive analyses and targeted tests as approved
7. Active scan only if separately authorized and bounded
8. Identity canary during scan; stop on auth loss
9. Scan job health: completed/partial/canceled/error
10. Recheck fixture versions and postconditions
```

ZAP **Context/Scope** is a necessary condition, not a replacement for a network firewall; an imported API spec does not mean behavior was tested. With the ZAP Automation Framework, verify version/add-ons and that YAML jobs took effect; never infer a job actually ran simply because a YAML file has valid syntax.

### 9.3. Never Automatically Fuzz Routes with Side Effects

| Route | Risk | Safe Testing Approach |
| --- | --- | --- |
| `POST /api/payments` | Transactions | Exclude from active scan; test payment stub separately if approved |
| `POST /api/notifications/send` | Sends email/SMS | Use fake SMTP with no real recipients |
| `DELETE /api/submissions/{id}` | Deletes records | Dedicated fixture only, isolated test with cleanup |
| `POST /api/exports` | Spawns async job | Sandbox queue, time budget, terminal state |
| `POST /api/uploads` | Creates files/workers | Synthetic files, quarantine, isolated storage prefix |
| `POST /auth/login` | Account lockout/rate limit | Auth flow on test account, no brute force |
| `GET /auth/logout` | Drops session | Prevent crawler from hitting logout |

If the same path supports both `GET` and `DELETE`, a URL-scope regex does not guarantee the scanner sends only `GET`. Do not active-scan that path without operation-level guardrails and proper authorization.

### 9.4. Managing Scan States

| Execution | Meaning | How to Report |
| --- | --- | --- |
| `COMPLETED` | Mandatory steps finished | Eligible to evaluate coverage/findings |
| `PARTIAL` | Part of scan has evidence, part does not | Record how far it got; gaps are INCONCLUSIVE |
| `CANCELED` | Intentionally stopped or runner aborted | Keep valid evidence and gaps |
| `TOOL_ERROR` | Parse/config/extraction/network error | Never use 0 alerts as PASS |
| `AUTH_LOST` | Test account session expired or wrong subject | Subsequent authenticated scenarios unverified |
| `SCOPE_VIOLATION` | Request left authorized scope | Stop/incident and review |

A `COMPLETED` scanner can still achieve low coverage if it failed to reach critical routes. **Tool execution health** and **security assurance** must be measured separately.

### 9.5. Custom Consolidated Output Example for a Run

```json
{
  "run_id": "lab-042",
  "source_commit": "record-actual-sha",
  "artifact_digest": "record-actual-digest",
  "scans": [
    {
      "tool": "Semgrep",
      "execution": "completed",
      "ruleset_revision": "semgrep-policy-v3",
      "modules_checked": 5,
      "modules_required": 6
    },
    {
      "tool": "CodeQL",
      "execution": "partial",
      "database_commit": "record-actual-sha",
      "failure": "one source module extraction incomplete"
    },
    {
      "tool": "ZAP",
      "execution": "completed",
      "auth_verified": true,
      "scope_revision": "scope-v3",
      "scenarios_required": 32,
      "scenarios_verified": 21
    }
  ]
}
```

This is a **team-designed consolidated report**, not native JSON from individual tools. Illustrative figures must be backed by evidence; for instance, `CodeQL execution=partial` means **never mark overall SAST as PASS** if the failed module falls within mandatory scope.

## 10. Hands-On Step E: Calculating Coverage and Assessing Evidence Quality

### 10.1. Lock the Denominator Before Looking at Results

For DAST with 32 declared scenarios:

```text
Declared scenarios:         32
Approved N/A with rationale: 4
Eligible required scenarios:28
Verified eligible:          21
Eligible not verified:       7

Verified coverage = 21 / 28 = 75%
```

This is a **simulated number set** for calculation practice. `N/A` is valid only when the owner confirms a case does not apply because the feature genuinely does not exist or scope was approved for exclusion with alternate controls—**never** because a test is hard to run. If policy disallows removing items from the denominator, keep 32 and report 21/32.

### 10.2. Breaking Down the Seven Unverified Scenarios

| Gap Type | Cases | Example | Remediation Direction |
| --- | ---: | --- | --- |
| Not reached | 2 | API not imported/hit by spider | Add authenticated API discovery |
| Invalid auth | 2 | ZAP redirected to login mid-scan | Fix session/canary |
| Wrong fixture precondition | 1 | B lacked submission B | Reseed, run positive control |
| Tool timeout | 1 | Worker exhausted time budget | Review budget/runner |
| Assertion not executed | 1 | Job status seen but owner not checked | Targeted API test |
| **Total** | **7** | | |

Do not count all seven cases as `FAIL vulnerability`. They are **assurance gaps** needing owners; meanwhile, a single confirmed blocker from other cases can still fail the gate.

### 10.3. Different Coverage Units

| Metric | Formula | Purpose |
| --- | --- | --- |
| Asset coverage | Qualifying assets / eligible assets | System inventory coverage |
| SAST module coverage | Completed modules / required modules | Source coverage by module |
| SAST file selection coverage | Selected required files / eligible files | Verify file scope |
| Rule readiness | Passed required detection fixture checks / total required checks | Rule configuration quality |
| DAST discovery coverage | Discovered required operations / required operations | What routes the tool found |
| DAST reachability coverage | Required operations reached with right identity / total | Requests reached app as right user |
| DAST verified coverage | Scenarios with valid preconditions/assertions/evidence / eligible scenarios | Policy-grade conclusions |
| Execution completion | Completed qualifying runs / planned runs | Tool reliability |
| Cleanup completion | Verified removed/revoked resources / cleanup-required resources | Run-owned resource cleanup |

**Do not average percentages** across disparate metrics into a single “security score” without stating methodology, limits, and hard blockers. For example, 90% SAST modules never compensates for 0% DAST cross-tenant scenarios.

### 10.4. Another Calculation: Asset Has SAST but Lacks DAST

Suppose 6 Java/TypeScript modules require SAST with 5 completed, and 28 DAST scenarios are eligible with 21 verified.

| Metric | Calculation | Result |
| --- | --- | --- |
| SAST module coverage | `5/6` | **83.3%** |
| DAST verified scenario coverage | `21/28` | **75.0%** |
| DAST assurance gaps | `28-21` | **7 cases** |
| SAST incomplete modules | `6-5` | **1 module** |

These are **two different sample spaces**; do not average `(83.3+75)/2` and announce “79.2% DevSecOps coverage”. Report both separately alongside risk and tool-health caveats.

### 10.5. When There Is No Denominator

If a scenario inventory has not been established, report `NOT MEASURED` rather than `0%` or `100%`. If there are zero eligible assets, report `N/A` with rationale. If a scanner does not output processed file counts, do not fill the denominator with the repo's total file count without verifying file selection.

### 10.6. Comparing Across Runs

Compare runs as a consistent cohort only when:

- Source/build/target scope is accurately recorded.
- Scan policies and Semgrep/CodeQL/ZAP versions are comparable.
- Asset/module/scenario inventories are equivalent.
- DAST auth/fixtures/sessions and business states are valid.
- Execution errors and exclusions are not hidden.
- Runs share the same definition of `verified`.

If ZAP coverage was 90% in the first run and 35% in the next due to logout, a drop in alerts **does not prove the application improved**. Mark `NOT COMPARABLE` and fix auth/fixtures.

### 10.7. False Positives, False Negatives, and Detection Gaps

| Situation | Appropriate Classification |
| --- | --- |
| Semgrep rule alerts on pattern, but code is unreachable | Candidate FP after verification |
| CodeQL reports source→sink with inaccurate sanitizer model | Needs triage/model review |
| ZAP misses route due to expired session | Coverage gap; not conclusively FP/FN |
| ZAP scan completes, rule misses bug with ground truth | Candidate detector FN in expected scope |
| API test confirms Student A reads B's record | Confirmed BOLA if preconditions/policy hold |
| Route excluded with approval | Excluded + alternate evidence/remaining gap |

Raw alerts can duplicate a root cause; never substitute alert counts for canonical findings. Scenarios with real defects must still be recorded even when overall coverage falls short.

### 10.8. Three-State Decision Gate

```text
Security FAIL:
  any confirmed blocker violates release policy

Security PASS (within scope):
  no confirmed blocker
  AND required SAST/DAST controls verified
  AND scanner execution/provenance healthy
  AND no mandatory coverage gap

Security INCONCLUSIVE:
  evidence insufficient or tool/data/auth/coverage incomplete
  AND no independently confirmed blocker
```

In the 5/6 SAST and 21/28 DAST example, if that 1 module and 7 cases are **mandatory**, conclude **INCONCLUSIVE** when no blocker exists—not PASS. If a confirmed BOLA exists, conclude **FAIL + explicitly list remaining gaps**.

## 11. Hands-On Step F: Recording Evidence and Triaging Findings

### 11.1. Minimum Evidence Package

| Component | Contents to Retain |
| --- | --- |
| Build/source | Commit SHA and container/JAR digest |
| Scanner | Tool version, ruleset/query pack, scan policy |
| Execution | Start/end UTC, exit state, errors/timeouts |
| Scope | Approved URLs, roles, scenario IDs, exclusions |
| Auth | Subject alias/tenant, verified identity controls |
| Fixture | Resource alias, owner, state, revision |
| Findings | Canonical ID, triage outcome, root cause, risk |
| Evidence | Redacted request/response, source location, log links |
| Coverage | Declared/eligible/verified, `N/A`/gaps |
| Cleanup | Manifest, actions, verified absence, retention decisions |

When reports must be kept long-term, store **redacted copies**—never store raw cookies/JWTs, passwords, PII, or cloud credentials in artifacts. Evidence stores need RBAC, audit logs, and retention; Burp/ZAP/HTTP project dumps may contain sensitive data you have not noticed.

### 11.2. A Scenario Record

```yaml
scenario_result:
  run_id: "lab-042"
  id: "D-09"
  source_commit: "record-actual-sha"
  artifact_digest: "record-actual-digest"
  operation: "GET /api/submissions/{id}"
  actor_alias: "studentA-run042"
  resource_alias: "submission-B-run042"
  resource_owner: "studentB-run042"
  expected_access: "DENY"
  auth_verified: "record-actual-result"
  fixture_valid: "record-actual-result"
  execution: "record-actual-state"
  observed_status: "record-actual-code"
  assertion_outcome: "record-actual-outcome"
  evidence_ref: "restricted-evidence-reference"
```

This template is not native ZAP output. **Never enter `verified=true` before actually checking identity, owner, response, and postconditions.**

### 11.3. BOLA Confirmation Scenario

```text
Preconditions:
  Student A and B sessions valid
  Submission B exists and belongs to B
  B reads B successfully
  A reads A successfully

Negative test:
  A requests Submission B

If response discloses B data against policy:
  Confirmed BOLA candidate for triage/FAIL

If response denies:
  Verify denial semantics and no data/metadata side effect

If B resource absent or A session expired:
  INCONCLUSIVE, not an authorization pass
```

A ZAP run with no BOLA alerts does not override an API test that shows BOLA when A/B controls are sound. Automated DAST cannot fully replace object- and state-level business logic testing.

### 11.4. Triage Statuses

| Status | Definition |
| --- | --- |
| `CANDIDATE` | Tool signal needing review |
| `CONFIRMED` | Evidence violates policy |
| `FALSE_POSITIVE` | Specific alert does not reflect a real flaw upon triage |
| `NOT_APPLICABLE` | Condition/rule does not apply, with rationale |
| `NEEDS_EVIDENCE` | Missing preconditions, reproduction, or context |
| `FIX_PROPOSED` | PR or config change exists |
| `RETEST_PENDING` | No result yet on exact build/deployment |
| `VERIFIED_FIXED` | Fix and tests meet policy, evidence saved |

Never close a finding just by merging a PR, removing a route from scope, or cleaning up the lab. **Cleanup only terminates test resources**; it does not replace product remediation.

## 12. Hands-On Step G: Inventorying Resources to Clean Up

### 12.1. Do Not Start with Delete Commands

Before cleanup, generate an **inventory snapshot** scoped by `run_id` and reconcile it against the initial manifest. Inventory sources may include:

- Seed fixtures and database queries **within the authorized sandbox**.
- Dedicated lab IdP/test realm.
- Storage objects with matching run prefix/metadata.
- Test-owned queue/job IDs and workers.
- Cache/session keys in the lab namespace.
- Dedicated Kubernetes namespaces/labels or Compose project names.
- CI preview deployments, DNS, ephemeral secrets, and tokens.
- Fake mail sink and test upload/download artifacts.
- Authorized local temporary files and runner workspaces.

Never search company-wide and delete everything containing the word `test`. Require **exact environment, owner, and run ID** simultaneously, along with explicit deletion authorization.

### 12.2. Stateful Cleanup Inventory

| Resource ID / Alias | Type | Owner | Depends On | Planned Action | Status |
| --- | --- | --- | --- | --- | --- |
| `user-A-042` | Test account | lab-042 | API/IdP | Disable/revoke/delete | PENDING |
| `user-B-042` | Test account | lab-042 | API/IdP | Disable/revoke/delete | PENDING |
| `tenant-A-042` | Test tenant | lab-042 | DB rows/users | Delete after child objects | PENDING |
| `submissions-042` | DB records | lab-042 | Workers stopped | Delete by `run_id` | PENDING |
| `objects/lab-042/` | Object prefix | lab-042 | Upload jobs stopped | Delete owned objects and versions | PENDING |
| `queue-jobs-042` | Jobs/messages | lab-042 | Worker scheduling | Cancel/drain safely | PENDING |
| `redis-keys-042` | Cache/session | lab-042 | Revoked accounts | Delete namespaced keys | PENDING |
| `preview-lab-042` | Environment | lab-042 | Evidence saved | Teardown owned resources | PENDING |
| `report-042` | Evidence | restricted store | Retention policy | Retain redacted copy, expire later | RETAIN |

This table **must be populated with actually observed lab data**. Never assume a name prefix alone suffices for deletion; every row needs a source of truth and a verification step.

### 12.3. Distinguishing Cleanup States

```text
DISCOVERED -> OWNERSHIP_VERIFIED -> APPROVED
           -> QUIESCED -> DELETE_REQUESTED
           -> VERIFIED_ABSENT / VERIFIED_REVOKED

Any unexpected target -> BLOCKED_NEEDS_OWNER
Delete request succeeded but item remains -> CLEANUP_FAILED
Evidence retained per policy -> RETAINED_WITH_EXPIRY
```

`DELETE_REQUESTED` does not equal `VERIFIED_ABSENT`. Cloud deletions may be asynchronous; object storage versioning, database replicas, caches, and DNS TTLs can keep resources alive after an API returns success.

### 12.4. Defining Cleanup Completion Criteria

Lab cleanup **PASSES** when:

1. Every resource created under `lab-042` is inventoried (and no unknown owned resources remain).
2. Lab identities/credentials are disabled or deleted under proper authority.
3. No worker/job remains capable of recreating lab resources post-cleanup.
4. Synthetic data is removed from stores per policy, including object versions/incomplete uploads where applicable.
5. Lab-specific preview compute/network/deployments/secrets are revoked.
6. **Readback/negative verification** exists at key control points.
7. Evidence/audit data is retained or purged per retention without unauthorized destruction.
8. No shared resources outside the run were touched.

If any criterion fails, report `CLEANUP_PENDING` or `CLEANUP_FAILED` with owner and action; never self-mark complete to close the lab.

## 13. Hands-On Step H: Ordering Cleanup by Dependencies

### 13.1. Why Does Order Matter?

Suppose the lab creates submissions, workers process uploads, queue messages, and storage objects. If you delete objects while workers still run, workers may **recreate objects** or process old messages. If you delete IdP/test accounts too early, you may lose identities needed to test negative authorization assertions. If you tear down the namespace before exporting reports, critical finding logs may vanish.

The recommended order is a **dependency DAG**, not a rigid command list for every system:

```mermaid
flowchart TD
    A["Freeze run & save permitted evidence"] --> B["Disable new test traffic"]
    B --> C["Stop scheduling / quiesce workers"]
    C --> D["Cancel/drain owned jobs, verify terminal state"]
    D --> E["Revoke lab sessions/tokens, disable test accounts"]
    E --> F["Delete lab DB rows and owned storage objects"]
    F --> G["Delete run-scoped cache, queue remnants and fake mail"]
    G --> H["Remove lab accounts/tenant when safe"]
    H --> I["Teardown preview deployment/compute/network"]
    I --> J["Verify control plane + negative access"]
    J --> K{"No residual owned resources?"}
    K -->|"No"| L["CLEANUP_PENDING/FAILED with owner"]
    K -->|"Yes"| M["CLEANUP_VERIFIED; retain approved audit evidence"]
```

Order may need tuning: to **verify tokens are revoked**, the app/IdP sandbox must still be running during that check; to **clean up the DB**, the environment/database endpoint must remain reachable via the authorized account. Never disable the cleanup account before all steps are verified complete.

### 13.2. Phases and Exit Conditions

| Phase | Actions | Condition Before Next Phase |
| --- | --- | --- |
| **P0 – Freeze** | End scan, stop accepting new test requests | No testers sending mutations |
| **P1 – Preserve evidence** | Save redacted logs/reports per policy | Checksums and access/retention applied |
| **P2 – Quiesce** | Turn off scheduler, new job intake, test-owned workers | No new jobs/objects created |
| **P3 – Settle jobs** | Cancel/drain per contract, handle run DLQ | Run jobs in terminal state |
| **P4 – Revoke credentials** | Revoke sessions/tokens/keys, disable accounts | Test credentials no longer valid |
| **P5 – Delete data** | DB rows, storage versions, fake mail, cache | Zero count for run in relevant stores |
| **P6 – Delete identities/tenant** | Remove run-created test accounts, memberships, tenant | No remaining test identities or permissions |
| **P7 – Destroy preview resources** | Teardown namespace/project/deployment/DNS/secrets | Control plane shows no owned resources |
| **P8 – Verify** | Readback, negative access, inventory, and audit | Cleanup evidence PASS or blocker tickets |

In P4, **do not log raw tokens in reports** to prove revocation; use token aliases and redacted request-control logs.

### 13.3. Resources That Cannot Be Deleted Immediately

Some environments involve:

- Immutable backups and snapshots governed by retention.
- Mandatory audit logs that must be retained.
- Object versions or cross-region replication.
- DNS/TLS caches with remaining TTL.
- Cloud deletions awaiting asynchronous completion.
- Providers managing test identities with async deletion sync.

Never claim “all physical copies deleted immediately” if the system does not support it. State accurately: **deleted from active stores, access revoked, and remaining copies governed by approved retention**, citing deadlines/rules. If policy demands immediate erasure that the provider cannot guarantee, log a blocker for the system owner.

### 13.4. Cleanup Should Be Idempotent

A cleanup job may time out halfway through deleting resources. On retry, it must recognize items already `VERIFIED_ABSENT` and **never widen targets** or touch other runs' resources.

```text
cleanup(resource):
    assert approved_environment()
    assert owner_and_run_match(resource)
    if verified_absent(resource):
        mark_already_cleaned()
        return
    perform_exact_authorized_delete(resource)
    verify_absent_or_revoked(resource)
    write_audit_result()
```

Never “retry until errors go away” using global admin privileges if ownership is unknown or selectors changed.

## 14. Designing Guardrails for Cleanup Commands

### 14.1. Two Steps: Preview First, Act Second

A safe mechanism should **separate inventory/dry-run from deletion**:

```text
PREVIEW:
  Resolve exact environment, project, namespace
  Verify lab run identity and ownership labels
  List candidate resources with IDs and counts
  Check dependencies, active jobs, retained evidence
  Require authorized reviewer approval for this exact list

EXECUTE:
  Recheck identity/labels and target list has not changed
  Delete only approved IDs
  Verify resource absence and negative access
  Record outcomes and blockers
```

An “I agree” checkbox never replaces **verifying destination account/cluster** and **least-privilege enforcement**.

### 14.2. Illustrative Bash Guard

This is a **verification skeleton**, not a complete auto-deletion script. Never run when environment variables have not been supplied by a trusted orchestration system:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Supplied by a trusted lab orchestration process.
: "${LAB_RUN_ID:?missing lab run id}"
: "${LAB_ENVIRONMENT:?missing environment}"
: "${LAB_OWNER:?missing owner}"
: "${APPROVED_CLEANUP_TICKET:?missing approval}"

if [[ "${LAB_ENVIRONMENT}" != "isolated-preview" ]]; then
  echo "BLOCKED: environment is not isolated-preview" >&2
  exit 2
fi

if [[ ! "${LAB_RUN_ID}" =~ ^lab-[0-9]{3,}$ ]]; then
  echo "BLOCKED: unexpected run ID" >&2
  exit 2
fi

# Additional required checks, supplied by the implementation:
# - cloud account / cluster UID matches allowlist
# - actual labels equal LAB_RUN_ID and LAB_OWNER
# - exact resource IDs match the approved cleanup manifest
# - no foreign/shared resources are included
# - users and worker jobs are quiesced
# - report/evidence retention is complete
#
# This deliberately has no deletion command.
echo "PREVIEW ONLY: verify manifest and obtain approval."
```

A regex on the run ID **does not prove ownership**. In production-grade tooling, account/project identity and labels must match an **independent allowlist**, never blindly trusting caller-supplied variables.

### 14.3. Do Not Rely on Blacklists as the Sole Barrier

Command patterns unsuitable for shared environments:

```text
docker system prune -a --volumes
kubectl delete namespace --all
kubectl delete pods --all -A
rm -rf /tmp/*
cloud-cli delete all --force
DELETE FROM users;
```

These are **commands never to execute**, illustrating anti-patterns only. Deleting by a shared prefix is also unsafe if multiple runs share that prefix.

### 14.4. Deletion Error Metrics

Cleanup tests must verify both sides:

- **No missed owned resources:** no resources created by `lab-042` remain except validly justified RETAIN items.
- **No unintended deletion:** all resources belonging to other labs/shared infrastructure **remain intact**.

You may not achieve 100% cleanup by deleting broadly into unowned assets. This serves as a **critical negative control** for automation.

## 15. Cleaning Synthetic Data in Databases Safely

### 15.1. Relational Model

Suppose the test database contains:

```text
lab_runs
  -> test_users
  -> courses / enrollments
  -> submissions
       -> grade_records
       -> upload_metadata
       -> job_records
```

Some tables have foreign keys and triggers. Before deleting, determine **child-to-parent order**, soft-delete behavior, audit/retention rules, and whether workers could still write records.

### 15.2. Read-Only Inventory

PostgreSQL example against a **sandbox database with verified instance ID**:

```sql
-- READ-ONLY inventory, run only against approved lab database.
SELECT lab_run_id, COUNT(*) AS n
FROM submissions
WHERE lab_run_id = 'lab-042'
GROUP BY lab_run_id;

SELECT COUNT(*) AS other_runs_untouched
FROM submissions
WHERE lab_run_id <> 'lab-042';
```

The second query yields a **no-unintended-deletion** verification metric without exporting personal data. Before/after counts alone are unreliable if concurrent writes occur; P2/P3 must stop the run's writers prior to deletion.

### 15.3. Transactional Delete and Row-Count Check Template

**Implementation example for a dedicated test DB only**; table/FK names must match the real reviewed schema:

```sql
BEGIN;

-- Preconditions: correct sandbox DB and exact run ID verified.
SELECT COUNT(*) AS owned_rows
FROM submissions
WHERE lab_run_id = 'lab-042';

-- Child records first, only if schema ownership is verified.
DELETE FROM grade_records
WHERE lab_run_id = 'lab-042';

DELETE FROM upload_metadata
WHERE lab_run_id = 'lab-042';

DELETE FROM submissions
WHERE lab_run_id = 'lab-042';

-- In an initial rehearsal, inspect counts and ROLLBACK.
ROLLBACK;
```

Do not copy this block onto a DB lacking `lab_run_id` or with unverified foreign-key relationships. Especially **never change `ROLLBACK` to `COMMIT`** until cleanup approval, preview counts, transaction semantics, trigger/CDC side effects, and the full table list are reviewed. A transaction rollback may **not reverse** external queue effects triggered by DB triggers.

### 15.4. Soft Deletes, Backups, and CDC

In systems using soft delete, rows may linger with `deleted_at`. Know whether cleanup policy requires logical or physical deletion and sensitive-data handling. For backups/snapshots/CDC, deleting from active tables **does not immediately purge every copy**. Document retained copies with retention and access controls. If test data accidentally contains real PII, escalate to data/incident handling instead of running lab scripts.

### 15.5. Verifying No Unintended Deletion

After authorized execution, verify:

```text
Owned resource count lab-042: 0
Other run resource counts: unchanged
No pending test worker recreates records
No test user can read deleted resource
No unexpected schema-level changes
```

If read replicas lag, inspect the control plane or primary data store and wait within bounded consistency windows; never mark PASS from one 404 read while a worker is still writing records back.


## 16. Cleaning Object Storage, Uploads, and Intermediate Files

### 16.1. One File Upload Can Create Multiple Resources

A synthetic upload in the lab can spawn the original object (`lab-042/uploads/`), thumbnails/previews, DB metadata, quarantine files, incomplete multipart/resumable uploads, object versions/delete markers, unexpired pre-signed URLs, caches, and retention-governed backups.

Thus “deleting the main file” **is not full cleanup**. A `DELETE Object` often just hides the object behind a delete marker on versioned storage; previous versions can still exist.

### 16.2. Safe Procedure

1. Stop/cancel workers that can create or mutate objects.
2. List **owner-confirmed** buckets/tenants/prefixes; never glob entire buckets.
3. Inventory object keys, versions, multipart uploads, and metadata by `run_id`.
4. Reconcile against the manifest and ownership, excluding any non-lab keys.
5. Revoke/expire pre-signed URLs per policy; note signing keys may be shared.
6. Delete exact approved keys/versions/upload parts.
7. Check version listings, active keys, delete markers, and multipart lists per provider.
8. Verify download URLs using revoked test accounts can no longer read data.
9. Confirm no job recreates files; record copies remaining under retention.

**Never delete an entire bucket or shared signing key** just to invalidate a test URL.

### 16.3. Inventory Manifest

```yaml
storage_cleanup:
  run_id: "lab-042"
  bucket_alias: "dedicated-lab-bucket"
  approved_prefix: "lab-042/uploads/"
  expected_keys:
    - "lab-042/uploads/submission-A/test.txt"
    - "lab-042/uploads/submission-B/test.txt"
  include_versions: true
  include_incomplete_multipart: true
  require_owner_and_environment_match: true
  action: "PREVIEW_ONLY"
  reviewer: "authorized-storage-owner"
```

This is a **review manifest**, not a CLI command. With real providers, check pagination, versioning, object retention locks, and account identity. Never assume two keys represent the full inventory simply because the manifest declared two keys.

### 16.4. Verification Criteria

| Check | Required Outcome |
| --- | --- |
| Run-owned active objects | 0 |
| Object versions/delete markers | 0 or retained per approved policy |
| Run-owned multipart uploads | 0 pending |
| Test-signed URLs | Inaccessible beyond policy/expiry |
| Metadata DB | No remaining run-owned records |
| Workers/caches | Do not recreate objects |
| Other prefixes | Unchanged |

If the provider retains versions under WORM/retention locks, do not try to bypass the policy. Record `RETAINED_WITH_EXPIRY` and ensure access is revoked.

## 17. Revoking Test Accounts, Sessions, Tokens, and Secrets

### 17.1. Why Deleting the User Row Is Not Enough

Applications may rely on server-side sessions in Redis/DB, valid JWTs, refresh tokens, IdP test realms, API keys, service account tokens, browser cookies, and pre-signed URLs. Deleting a `test_users` row does not guarantee all tokens stop working immediately; it depends on verification/revocation mechanisms.

You must **revoke via the actual security mechanism and verify behavior**, not merely update a status column.

### 17.2. Recommended Order

1. Prevent new credential issuance: disable lab accounts and the run's login flow.
2. Revoke lab-specific active sessions/refresh tokens/API keys.
3. For stateless JWTs, use revocation or wait out TTL per policy; **never rotate shared signing keys** impacting other systems.
4. Test APIs with revoked session aliases: access must be denied.
5. Clear browser/proxy local session data per retention; never store raw tokens in reports.
6. Delete test accounts, memberships, and realm/tenant **after** handling child resources.
7. Revoke the short-lived cleanup credential once verification completes.
8. Confirm the IdP/API no longer accepts the run's identities.

### 17.3. Account Cleanup Matrix

| ID | Must Invalidate | Related Links | Negative Verification |
| --- | --- | --- | --- |
| `studentA-run042` | Session, refresh token, login | Submission A, enrollment | `/api/me` no longer recognizes A |
| `studentB-run042` | Session, refresh token, login | Submission B, grade | `/api/me` no longer recognizes B |
| `teacherX-run042` | Login/role/session | Course X, grade access | Cannot read Course X |
| `teacherY-run042` | Login/role/session | Test tenant B | Cannot read tenant B |
| `cleanup-run042` | Token post-cleanup | Test admin permissions | Credential no longer usable |

Negative verification **does not require saving raw tokens in reports**. Run small test requests while the sandbox is still up and log redacted session aliases, status codes, and UTC request IDs.

### 17.4. Disabled, Revoked, and Deleted Are Different

| State | Meaning |
| --- | --- |
| **Disabled** | Cannot sign in again through normal login |
| **Session revoked** | Issued session is rejected by the server per contract |
| **Deleted** | Account/tenant record removed from active store |
| **Token expired** | Token lifetime has elapsed |
| **Verified inaccessible** | Control request proves prior privileges no longer work |

A disabled account with a still-valid JWT may retain access; or a deleted account might still allow refresh tokens if the system is buggy. Cleanup PASS requires **verification** and policy alignment.

### 17.5. Secrets and CI Logs

Check all of these as well:

- Lab-specific CI environment variables.
- Runner temporary credentials and artifact credentials.
- Command lines/logs that printed tokens, HTTP histories/ZAP session files.
- Preview namespace Kubernetes Secrets/ConfigMaps.
- Fake webhook URLs embedding auth tokens.
- Tokens embedded in pre-signed URLs or query strings.
- Local test browser profiles and cached tokens.

If a real secret was committed or logged, do not just delete the file: **revoke/rotate per policy and run incident handling**. Shared signing keys or credentials owned by others must be handed over, never rotated/deleted under lab authority.

### 17.6. Separating Test Authority from Cleanup Authority

Scanner users normally lack permissions to delete tenants, revoke system-wide tokens, or destroy cloud deployments. Cleanup accounts should hold **least privilege restricted to the exact sandbox and run namespace**, short lifetimes, approval, and audit logging. Never elevate a scanner account to admin just for cleanup convenience.

## 18. Handling Queues, Workers, and Asynchronous Side Effects

### 18.1. Resources Can Outlive Requests

A `POST /api/exports` may return `202 Accepted` while a worker runs for minutes afterward. Once ZAP stops, workers may still create export files, send fake notifications, write to the DB, retry jobs, emit downstream events, or update caches. Cleaning DB/storage while workers run risks **resource resurrection**.

Therefore the sequence must include **stop scheduling → quiesce workers → cancel/drain run-owned jobs → verify terminal state** before deleting data.

### 18.2. Inventorying Jobs and Dead-Letter Queues

| Source | What to Check | What to Avoid |
| --- | --- | --- |
| Scheduler | Any schedules belonging to `lab-042`? | Disabling shared scheduler |
| Queue | Messages with matching run ID? | Purging whole shared queue |
| Active worker | Any run job still RUNNING? | Killing another team's worker |
| Retry store | Backoffs/retries about to fire? | Ignoring retries and claiming clean |
| Dead-letter queue | Any run-owned messages left? | Wiping shared DLQ |
| Outbox/inbox | Pending events for the run? | Skipping events that recreate data |
| Fake mail sink | Fake emails and attachments remaining? | Sending real SMTP traffic |

### 18.3. Cancel or Drain?

- **Cancel:** appropriate when jobs support safe cancellation without breaking data invariants.
- **Drain:** appropriate when finishing is safe and fits an approved deadline/time budget.
- **Isolate and escalate:** when jobs could send data externally, cannot cancel safely, or have unclear side effects.

```text
if job.side_effects_outside_approval:
    stop scheduling; isolate; consult owner
else if job.supports_safe_cancel:
    cancel; wait for terminal CANCELED
else if job.must_finish_for_consistency:
    wait within approved timeout; monitor effects
else:
    record CLEANUP_PENDING and escalate
```

Never treat `cancel request accepted` as the job having stopped. Verify terminal state and confirm no new messages appear after a reasonable observation window.

### 18.4. Retries Can Recreate Data

Many queue systems use **at-least-once delivery**; a retry can recreate an object if consumers are not idempotent. Cleanup needs to:

1. Record message/job IDs and run IDs.
2. Inspect retry/backoff/outbox/dead-letter queues.
3. Evaluate idempotency keys and processing states.
4. Ensure schedulers/workers spawn no new jobs.
5. Verify no new mutations occur in stores post-cleanup.

Never retry non-idempotent mutations merely to get a 200 response.

### 18.5. Fake Mail and Webhooks

In the lab, use only isolated fake mail sinks/webhook stubs. After testing, record retained message counts (if any), clear run-owned messages/attachments, revoke test webhook tokens, and confirm no outbound deliveries remain pending. If real unauthorized notifications were sent, **report via incident procedure and preserve audit evidence**—never delete provider logs.

## 19. Teardown of Preview Environments and Hidden Resources

### 19.1. Environments Are More Than Containers

A preview deployment can include Kubernetes Namespaces, Deployments/Pods/Jobs/Services/Ingress, PVC/PVs; Docker Compose projects and volumes; load balancers, DNS, certificates, IAM roles/policies, DB schemas, Redis namespaces, buckets, secrets, network policies/security groups, and observability artifacts.

Never delete “the whole cluster” just because the lab deployed one namespace. Maintain a list of **resource IDs with owner/run labels**, distinguishing shared from ephemeral resources.

### 19.2. Kubernetes: Read-Only Inspection

Illustrative commands on an **authorized sandbox cluster**:

```bash
# Read-only examples; inspect current context before any action.
kubectl --context isolated-lab get namespace preview-lab-042 --show-labels
kubectl --context isolated-lab -n preview-lab-042 get all
kubectl --context isolated-lab -n preview-lab-042 get pvc
kubectl --context isolated-lab -n preview-lab-042 get secrets
```

Even secret names can be sensitive; omit secret values and full names from public reports. Before deleting a real namespace, verify cluster UID, namespace labels, owner, resources, PV reclaim/retention policies, and approval. Never run `kubectl delete namespace --all` or cluster-wide wildcards.

### 19.3. Docker Compose: Dedicated Project

In an isolated sandbox you might use Compose project name `lp-lab-042`. A teardown command **can destroy data**:

```bash
# DESTRUCTIVE EXAMPLE: DO NOT RUN until the exact project
# and all owned volumes have been reviewed and approved.
docker compose -p lp-lab-042 down --volumes --remove-orphans
```

Before executing where authorized:
- Exact project and run ID; no other users' containers/volumes present.
- No remaining workers/jobs capable of recreating resources.
- Databases/objects and logs handled per retention.
- Approver authorized for volume deletion confirmed the list.
- Understand that external volumes **are not deleted by this command** and require separate handling.
- Never run Compose from unreviewed configurations supplied arbitrarily by a PR.

### 19.4. DNS, LB, IAM, and Cloud Costs

After compute teardown:
1. Verify no run-specific load balancer/ingress remains.
2. Revoke **lab-only** DNS records/certificates per policy.
3. Verify preview-only cloud projects/accounts and IAM roles are cleaned up.
4. Check for still-billable disks/snapshots/volumes.
5. Confirm test-only network/security-group rules are revoked.
6. Reconcile resource tags, control-plane inventory, and billing by run ID.

Never modify shared DNS/IAM/certificates. For resources with unknown owners, record `BLOCKED_NEEDS_OWNER` instead of trial deletion.

### 19.5. Local Runners and Workspaces

CI runners may hold checkouts, downloaded reports, temporary tokens, caches, screenshots, and HTTP histories. Clean only the exact workspace/run ID—never wipe all of `/tmp` or other jobs' workspaces. Ephemeral runners should be destroyed per policy; persistent runners need defined sanitization and verification. Ensure logs/artifacts remain protected under proper permissions.

### 19.6. Reproducing Environments for Future Retests

You may retain **reproducible configuration** (source commit, image digest, fixture recipe, scan policy, and redacted evidence) in an authorized store; **never keep live accounts or indefinitely valid tokens** just for convenience on future reruns. A new retest gets a new run ID, fresh credentials, and fresh resources with corresponding approval.

## 20. Verifying Cleanup: Check Actual State, Not Just Exit Codes

### 20.1. Two Verification Axes

Cleanup is evaluated along **two axes**:

- **Completeness:** every run-owned resource is deleted/revoked or covered by a valid retention exception.
- **No out-of-scope impact:** resources of other runs, shared infrastructure, and retained evidence remain intact.

A command exiting with code 0 only proves **the system accepted/executed the call to some extent**; it does not prove every resource disappeared across a distributed system.

### 20.2. Per-Store Before and After Verification

| Store | Before Cleanup | After Cleanup | Verification Mechanism |
| --- | --- | --- | --- |
| PostgreSQL | N records tagged `lab-042` | 0 run-owned active rows | Query owner/run ID on exact sandbox DB |
| Object storage | N keys/versions/multipart | 0 active and versions per policy | List object versions + uploads, paginated |
| Test IdP | A/B/T users and sessions | Deleted/disabled/revoked | IdP state + allowed negative auth call |
| Redis/cache | Run-scoped keys | 0 run-owned keys | Authorized namespace/label query |
| Queue/worker | Pending/running test jobs | No run-owned pending/retries | Scheduler/queue/worker source of truth |
| Fake mail sink | Synthetic messages | 0 or retained per policy | Mail-sink inventory |
| Preview compute | Namespace/Compose project | Absent in control plane | Cloud/K8s/Docker resource list |
| DNS/LB/IAM | Preview-only resources | Removed/revoked | Control-plane and policy readback |
| CI secret/token | Short-lived test credentials | Revoked/expired | Credential metadata/negative test |
| Audit/evidence | Permissioned reports/logs | Retained per policy | Checksum, access, expiration record |
| Other runs | M count, state snapshot | Unchanged | Negative-control comparison |

A reported “0” must cite a **recorded data source and query**, not merely an operator saying “done”.

### 20.3. Negative Controls

While the API and test IdP remain active to perform valid checks:
- Revoked session A must no longer return identity A at `/api/me`.
- User A cannot perform a new login once the account is disabled.
- Run object download URLs return no data once permissions are revoked.
- A/B submissions are no longer retrievable from active stores post-cleanup.
- No remaining job can recreate objects.

After preview teardown, `DNS name not found` or `connection refused` **is not enough** to prove DBs, buckets, IAM, or persistent volumes were deleted. Inspect the control plane and data stores independently.

### 20.4. Verifying Other Runs' Data Is Unaffected

Suppose `lab-043` is running concurrently:
- Before cleanup, `lab-043` has 4 submissions.
- After `lab-042` cleanup, `lab-043` still has 4 submissions.
- Test user `studentA-run043` can still access run 043's preview API per policy.
- Bucket prefix `lab-043/`, queue messages, namespace, and IAM of 043 remain unchanged.

This is a **deletion-scope negative control**. If counts differ, stop and inspect audits/events rather than continuing across a shared database.

### 20.5. Verification Status Table

| Resource | Delete/Revoke Request | Readback | Status |
| --- | --- | --- | --- |
| DB fixture A/B | Accepted | Run rows = 0 | VERIFIED_ABSENT |
| Test account A/B | Accepted | No login; sessions denied | VERIFIED_REVOKED |
| Object version B | Accepted | Old version still listed | CLEANUP_PENDING |
| Queue retry job | Cancel requested | Still scheduled | CLEANUP_PENDING |
| Preview namespace | Delete accepted | Resource deletion in progress | PENDING_VERIFICATION |
| Retained audit log | N/A | ACL + expiry verified | RETAINED_WITH_EXPIRY |
| Shared database server | Not targeted | Healthy/unchanged | OUT_OF_SCOPE_PROTECTED |

Never mark `CLEANUP_VERIFIED` while an item requiring immediate cleanup remains `PENDING_VERIFICATION` or `CLEANUP_PENDING`.

### 20.6. Consistency and Deadlines

S3-compatible storage, cloud control planes, and distributed caches have varying propagation delays. Verification retries need an explicit **time budget**, request caps, and consistency expectations. If the deadline expires, file a blocker ticket instead of polling indefinitely or reporting PASS.

```text
for each approved cleanup item:
    verify owner/environment/run
    request operation if needed
    poll actual authoritative state within approved deadline
    if absence/revocation confirmed:
        mark VERIFIED
    else:
        mark PENDING or FAILED with evidence and owner
```

### 20.7. Post-Cleanup Evidence

```yaml
cleanup_verification:
  run_id: "lab-042"
  verified_at_utc: "record-actual-time"
  verified_by: "authorized-reviewer"
  retained_report_ref: "restricted-evidence-reference"
  resources:
    required_cleanup_items: 14
    verified_absent_or_revoked: 12
    pending: 2
    retained_under_policy: 1
  other_runs_untouched: "record-actual-proof"
  status: "CLEANUP_PENDING"
  blockers:
    - "Old object version still exists"
    - "Queue retry job not terminal"
```

With the simulated figures above, **12/14 cleanup cannot be reported as 100%**. RETAIN items are categorized separately; `required_cleanup_items` includes only items policy requires deleted/revoked. To close, resolve both blockers or obtain a valid retention/exception decision.

## 21. Retention and Things Never to Delete Automatically

### 21.1. Security Evidence Differs from Test Data

A finding may require storing **redacted request/response excerpts, source commits, test preconditions, tickets, and triage decisions**. Do not violate policy by deleting these records in the name of “wiping clean”. Conversely, do not retain raw cookies, live tokens, PII, or real files past expiry just “for debugging”.

A classification:
- **Destroy:** synthetic DB data, temporary accounts/tokens, preview compute, test uploads.
- **Retain restricted:** approvals, scan configuration hashes, redacted findings, cleanup audits.
- **Retain pending review:** resources under incident/legal hold per authorized decision.
- **Do not touch:** shared infra or non-run assets.

### 21.2. Interpreting Backups/Snapshots Correctly

When deleting active DB rows or storage objects, backups—including immutable snapshots—may persist per retention. If policy permits, record **retained until expiry**, access protection, and expected expiration timestamp. Never claim “every byte erased immediately” while backups exist. If policy mandates early erasure, hand off to the data owner via an approved mechanism.

### 21.3. Incident/Litigation Holds

During an incident, revoking access may remain a priority, yet **destroying investigative data** must follow incident-response/legal decisions. Cleanup tools must never automatically “override” retention/legal holds just to clear a dashboard.

### 21.4. Residual Data Exposure Risks in Reports

After tearing down the environment, scanner raw HTTP logs/SARIF files may still contain source excerpts, internal URLs, and credentials. Verify:
- Report storage location and who has read access.
- Expiration/retention, encryption, and audit logging.
- Signed share links expired per policy.
- Redaction of Cookie/Authorization headers and query tokens.
- CSV exports do not trigger formula injection when opened in spreadsheets.
- Restricted permissions on evidence links even when main reports show aggregates only.

## 22. Integrating Coverage Assessment and Cleanup into CI/CD

### 22.1. Avoid Conflating Two Independent Quality Gates

Security assessment and cleanup are **related but non-interchangeable** objectives:

| Assessment Gate | Cleanup Gate | Conclusion |
| --- | --- | --- |
| PASS | VERIFIED | Lab can close if dossier is complete |
| FAIL | VERIFIED | Lab cleaned up, but security defects still require fixes |
| INCONCLUSIVE | VERIFIED | Lab cleaned up, but testing gaps remain |
| PASS | PENDING/FAILED | **Do not close lab**; clean up resources |
| FAIL | PENDING/FAILED | Keep finding and escalate cleanup |
| INCONCLUSIVE | PENDING/FAILED | Two distinct blockers needing separate owners |

Never “delete findings via cleanup” or “skip cleanup because tests PASSED”. A confirmed product defect requires a ticket/remediation even after the test environment is destroyed.

### 22.2. Illustrative Pipeline

```mermaid
flowchart TD
    A["Approved lab run & exact scope"] --> B["Build + SAST provenance"]
    B --> C["Deploy isolated preview"]
    C --> D["Seed / verify fixtures + auth"]
    D --> E["ZAP + authorized API tests"]
    E --> F["Compute coverage, triage, store evidence"]
    F --> G["Freeze new work; stop jobs"]
    G --> H["Revoke identities and cleanup data"]
    H --> I["Teardown run-owned infrastructure"]
    I --> J["Verify absence/revocation, protect other runs"]
    J --> K{"All required resources verified?"}
    K -->|"Yes"| L["CLEANUP_VERIFIED"]
    K -->|"No"| M["CLEANUP_PENDING/FAILED + owner"]
    F --> N["Security PASS/FAIL/INCONCLUSIVE"]
```

### 22.3. Using Failure-Safe Cleanup Hooks

CI frameworks typically support running cleanup when tests **fail, cancel, or succeed**. In real logic:
1. Always preserve status/security evidence before shutdown.
2. Quiesce workloads when tests end or cancel.
3. Trigger cleanup using an authorized identity.
4. Verify resource inventory and log cleanup results separately.
5. Alert when cleanup fails without erasing traces.
6. Revoke cleanup credentials per policy after verification.
7. Never run automatic destructive cleanup against unreviewed manifests/targets.

### 22.4. Discussion-Only Workflow Blueprint

```yaml
# Conceptual workflow blueprint, NOT executable CI configuration.
stages:
  - approval_and_scope
  - source_provenance_and_sast
  - deploy_isolated_preview
  - seed_test_data_and_accounts
  - verify_preconditions
  - run_approved_dast_and_api_assertions
  - compute_verified_coverage
  - retain_redacted_evidence
  - quiesce_workers_and_revoke_credentials
  - cleanup_owned_data_and_environment
  - verify_cleanup_and_report
on_test_failure:
  retain_evidence: true
  cleanup_owned_resources: "only-after-approval-and-target-validation"
on_cleanup_failure:
  mark: "CLEANUP_FAILED"
  alert_owner: "lab-environment-owner"
  block_lab_closure: true
```

These keys **are not official syntax for GitHub Actions, GitLab CI, or ZAP**. Real implementations must use the runner's native job/dependency/conditional-cleanup semantics. Never allow code from an unreviewed PR to grant itself permission to delete namespaces or cloud projects.

### 22.5. Do Not Let Cleanup Erase Evidence Sources

If a pipeline runs `teardown` immediately upon a security FAIL before saving scanner outputs, the team can lose evidence. Instead: freeze new operations, restrict environment access, save redacted evidence per policy, and then clean up. For incidents, follow the response team's evidence-preservation protocol.

### 22.6. Retesting After Cleanup

Once cleanup is VERIFIED, never reuse old test accounts/secrets. A fresh retest uses:
- A dedicated Run ID and namespace.
- New temporary credentials.
- Target source/build digest to verify.
- Re-seeded fixtures and positive/negative controls.
- The same scenario/risk policy or explicit version-change notes.
- New results paired with a new cleanup manifest.

Do not keep preview environments alive indefinitely just to “preserve reproducibility”.

## 23. Cleanup Failures and Recovery Procedures

### 23.1. Cleanup Failures Must Never Be Hidden

Common failures:

| Symptom | Likely Cause | Proper Response |
| --- | --- | --- |
| Object DELETEd, version remains | Versioning/delete marker | Inspect version list, retention, permissions |
| Queue job reappears | Scheduler/retry/outbox still running | Quiesce, handle retries with control |
| Test account disabled, JWT still works | Stateless token lacks revocation | Check token/revocation policy; do not rotate shared key |
| DB rows reappear | Worker or CDC syncing | Identify and stop writer, clean in proper order |
| Namespace deleted, PVC remains | Retain reclaim policy | Hand off to storage owner, inventory PV properly |
| Preview DNS still resolves | DNS TTL/record not deleted | Check authoritative DNS and LB |
| Cloud bill keeps rising | Disks/snapshots/LBs/NAT/IPs remain | Reconcile resource IDs/labels |
| Cleanup script reports 0 rows initially | Wrong DB/tenant, missing setup | Do not rush to PASS; compare manifest and environment |
| Item lacks owner label | Incomplete manifest or shared resource | Block, ask owner to confirm |
| Audit evidence deleted | Cleanup selector too broad | Incident/restore per policy, review automation |

### 23.2. Three Response Tiers

**Tier 1 – Safe to retry:** e.g., temporary provider 429 or incomplete operation; perform bounded retries after confirming target IDs, permissions, and idempotency.

**Tier 2 – Requires owner:** shared ownership, retention locks, unknown cloud projects, missing IAM permissions. Never escalate privileges unconditionally; file a ticket with a deadline.

**Tier 3 – Incident:** out-of-scope action, accidental deletion of shared data, leaked real secret, unauthorized emails/payments, or lost audit evidence. Stop destructive actions, protect evidence, notify authorized teams. Never keep running scripts to “cover tracks”.

### 23.3. Classifying Residuals

| Residual Type | Severity | How to Record |
| --- | --- | --- |
| Test token still valid | Security exposure | CLEANUP_FAILED / urgent revoke |
| Synthetic row still in active DB | Data residue | CLEANUP_PENDING |
| WORM object version kept per policy | Retained copy | RETAINED_WITH_EXPIRY |
| Read-only redacted report kept per policy | Expected evidence | RETAINED |
| RUNNING job creating new files | Active recreation risk | CLEANUP_FAILED |
| Shared database server still running | Not lab-owned | OUT_OF_SCOPE_PROTECTED |
| Unknown-owner resource | Unidentified | BLOCKED_NEEDS_OWNER |

A complete residuals table beats an unverifiable blanket “done”.

### 23.4. When Evidence and Cleanup Conflict

If cleanup must immediately protect sensitive data while logs support an investigation:
1. Revoke harmful access privileges first.
2. Isolate resources inside the sandbox.
3. Retain minimal evidence, encrypted with restricted access.
4. Confirm with incident/data owners what must stay vs be deleted.
5. Execute cleanup post-approval and keep an audit trail.

Never delete provider audit logs or evidence of unauthorized traffic to avoid accountability.

## 24. Case Study: 100% URLs Scanned, Yet Lingering Resources and Missing Tests

### 24.1. Context

A development team finishes lab `lab-042` and announces:

> “ZAP saw 80 URLs, Semgrep/CodeQL reported 0 new Highs; we stopped the preview container. Lab complete.”

Upon review, AppSec discovers:
- The API had 28 mandatory scenarios (after 4 approved N/As).
- Only 21 scenarios were verified: 7 lacked complete checks due to session/data/timeout issues.
- A confirmed BOLA finding came from A/B API tests, though automated ZAP emitted no corresponding alert.
- One CodeQL module extraction failed, and Semgrep scanned without checking rule fixtures.
- Two test users could still log in because the IdP test realm was not removed.
- One uploaded object version lingered in storage.
- One retry job remained queued and could recreate the object.
- Docker preview containers were stopped, yet a named DB volume and cloud DNS record remained uncleaned.
- Raw HTTP history still exposed cookies inside an overly permissive CI artifact.

### 24.2. Coverage Assessment

| Metric | Value | Interpretation |
| --- | ---: | --- |
| URLs discovered by ZAP | 80 | Lacks a security assertion denominator |
| DAST eligible scenarios | 28 | Approved denominator |
| DAST verified | 21 | 75% verified coverage |
| DAST gaps | 7 | Insufficient evidence |
| SAST required modules | 6 | Source inventory |
| SAST qualifying completed | 5 | 83.3% module coverage |
| Confirmed BOLA | 1 | Blocker under simulated policy |
| Security gate | FAIL | Confirmed blocker + coverage gaps |

In this case, **one confirmed BOLA** remains a real defect even when automated ZAP flags no rule. Zero High scanner alerts do not erase a verified finding.

### 24.3. Cleanup Assessment

| Resource | Status | Action Needed |
| --- | --- | --- |
| Preview containers | Stopped | Check volumes/networks |
| Named DB volume | Remains | Verify exact project owner then clean |
| Test identities A/B | Still active | Disable/revoke/delete, negative verification |
| Object version | Remains | Review versioned delete/retention |
| Retry queue job | Pending | Stop scheduler/cancel/drain per policy |
| Preview DNS | Remains | Revoke record with proper authority |
| Raw HTTP artifact | Cookies exposed | Restrict access, redact/revoke session, review policy |
| Evidence report | Present | Keep redacted copy per retention |

**Cleanup gate = CLEANUP_FAILED or PENDING**, not PASS. Before closure, resolve each item or obtain a valid owner-approved exception. The team may not delete shared clusters or whole artifact stores just to reach “0 resources”.

### 24.4. Proper Remediation Plan

1. AppSec retains the BOLA finding with evidence and owner; prioritizes fix/retest per release policy.
2. QA repairs the authenticated ZAP session, recreates fixtures, and checks the seven unverified scenarios in a newly approved run.
3. SAST owner fixes CodeQL extraction and validates Semgrep rule readiness.
4. Environment owner stops retry jobs and workers, revoking test tokens/accounts.
5. Storage/DB owner cleans exact run-owned resource IDs.
6. Platform owner tears down named volumes, DNS, IAM, and preview-only resources.
7. Security platform revokes raw artifact permissions and stores the redacted copy.
8. Re-read inventories, negative access checks, and control-plane state; confirm other runs untouched.
9. Report **security findings**, **coverage gaps**, and **cleanup residuals** separately.

### 24.5. Final States Can Differ

Suppose cleanup is fully verified while BOLA remains unfixed:
- Security gate: **FAIL**.
- Cleanup gate: **VERIFIED**.
- Lab status: **cleanup complete; remediation pending**, not overall security PASS.

Suppose BOLA is fixed, yet object versions remain outside approved retention:
- Security gate may **PASS within scope** if retesting and coverage suffice.
- Cleanup gate: **PENDING/FAILED**.
- Lab cannot close under data-cleanup criteria.

### 24.6. Lessons Learned

A successful exercise is not measured by requests sent or stopping one container. It is measured by **verified coverage + triaged risk + evidenced revocation of run-owned resources**. Real security flaws and operational cleanup failures need separate owners—they do not cancel each other out.

## 25. Reinforcement Exercises and Guided Answers

The exercises below are theoretical or sandbox-simulated within authorized scope. Never run destructive commands against real environments just to test an answer.

### Exercise 1 – 100 URLs Seen, 30 Assertions Checked

ZAP Spider finds 100 URLs; policy requires 40 scenarios, but only 30 are verified.

**Answer:** Verified scenario coverage = `30/40 = 75%`. Do not report 100% because 100 URLs are merely discovered URLs and may include routes outside security assertions.

### Exercise 2 – One CodeQL Module Fails Extraction

There are 6 mandatory Java modules. CodeQL extracts 5 modules completely and produces an empty SARIF for the remaining module.

**Answer:** Qualifying module coverage = `5/6 ≈ 83.3%` counting only validly executed modules; log the extraction error and mark the security gate INCONCLUSIVE since the sixth module is mandatory. Never treat an empty SARIF as PASS.

### Exercise 3 – Semgrep Ruleset Changed

Previously 40 alerts; after dropping rules, 10 alerts. Source unchanged.

**Answer:** Do not infer a 75% risk reduction. Because the ruleset changed, trends are not directly comparable; review rule IDs, coverage, approvals, and finding lifecycles.

### Exercise 4 – BOLA Negative Test Returns 404

Student A reading B's submission gets 404, yet Student B reading B also gets 404.

**Answer:** Wrong fixture precondition or missing resource. Seed B, verify positive controls B GET B and A GET A, and then run negative test A GET B.

### Exercise 5 – ZAP Loses Session Mid-Scan

ZAP reports 0 alerts for grades, yet `/api/me` returned a 302 login mid-run.

**Answer:** Authenticated coverage from the point of session loss is unverified; security gate is INCONCLUSIVE for unbacked mandatory parts. Fix the auth flow rather than arbitrarily extending production token TTLs.

### Exercise 6 – Averaging Two Heterogeneous Percentages

SAST module coverage is 90%, DAST scenario coverage is 60%. Someone reports overall coverage as 75%.

**Answer:** Unfounded as a simple average across two different denominators. Report SAST 90% and DAST 60% separately alongside risk/category gaps and hard blockers.

### Exercise 7 – Payment Route Excluded

The team skips active scanning `/api/payments` due to side effects, yet the report marks payment security PASS.

**Answer:** Wrong. Document the approved exclusion, alternate testing (stub/integration), and residual coverage gap per policy. Never mark it verified automatically.

### Exercise 8 – Two Test Jobs Share One User

Job A logs out; Job B running BOLA checks gets 401.

**Answer:** Isolation/auth-context issue. Use separate test accounts/cookie jars or serialize; monitor identity canaries. A 401 does not prove proper authorization denial.

### Exercise 9 – Wildcard Cleanup

Someone proposes `kubectl delete namespace --all` to clean a preview.

**Answer:** No. Verify cluster, namespace UID, owner/run labels, inventory, and approval; act only on exact lab-owned resource IDs.

### Exercise 10 – Test Token Still Valid

After deleting the user DB row, JWT A still calls the API successfully.

**Answer:** Cleanup incomplete. Investigate revocation mechanisms, access token TTL, and server validation; revoke/disable per policy and negatively verify. Never rotate shared signing keys without authority.

### Exercise 11 – Storage Version Lingers

GET object returns 404, yet `ListObjectVersions` still shows an old version.

**Answer:** Cannot claim full deletion. Handle the version under authorized permissions or record `RETAINED_WITH_EXPIRY` per retention. Check delete markers/versions/multipart uploads separately.

### Exercise 12 – Worker Recreates File

Deleted upload in storage, yet a minute later a retry worker recreated the object.

**Answer:** Wrong cleanup order. Quiesce schedulers/workers and settle retries/outboxes/terminal jobs **before** deleting DB/storage, then confirm no reappearance.

### Exercise 13 – Cleaning One Run Breaks Another

`lab-042` cleanup deletes `lab-043` submissions.

**Answer:** Out-of-scope impact; stop and handle as an incident. Fix cleanup selectors/ownership/transactions; preserve before-and-after negative controls for other runs.

### Exercise 14 – Delete Command Exits 0

Cloud CLI accepted namespace deletion, yet the namespace sits in `Terminating`.

**Answer:** Not yet `VERIFIED_ABSENT`. Poll the control plane within a time budget and check PVCs/PVs, LBs, secrets, and jobs; report overdue pending items as blockers.

### Exercise 15 – 14 Items to Clean, Only 12 Verified

Report shows 12/14 deleted; two remain pending.

**Answer:** Cleanup completion = `12/14 ≈ 85.7%`, not PASS. Document both blockers with owners and remediation plans; do not label “done”.

### Exercise 16 – Keep Evidence or Wipe Everything?

AppSec requires keeping redacted finding reports for 30 days per policy; the team wants to wipe logs too for “full cleanup”.

**Answer:** Permitted retained data must be `RETAINED_WITH_EXPIRY` with protected permissions and retention. Revoke unneeded tokens/test data; never destroy audit or incident evidence against policy.

### Exercise 17 – Shared Database Server

Run 042 uses a dedicated schema inside a shared Postgres instance. A tester plans to drop the whole PostgreSQL instance.

**Answer:** Forbidden. Clean only lab-created schema/rows and resources after verifying ownership and dependencies; preserve the shared database service.

### Exercise 18 – Scan FAILS Yet Cleanup Passes

API test confirms BOLA; all lab-owned resources are cleaned up.

**Answer:** Security FAIL (finding needs fix/retest); Cleanup VERIFIED. Two independent conclusions. Never use cleanup PASS to close a finding.

### Exercise 19 – Scan PASSES Yet Cleanup Fails

All required controls verified, no blockers; one test identity can still log in after cleanup.

**Answer:** Security may PASS within scope, yet cleanup is FAILED/PENDING; do not close the lab. Revoke the identity and re-verify access.

### Exercise 20 – Resource Lacks Owner Label

A disk appears in the lab project without a run ID/owner, absent from the manifest.

**Answer:** Never delete based on name or folder alone. Inspect creator/audit metadata and source of truth, consult the owner; mark `BLOCKED_NEEDS_OWNER`.

### Exercise 21 – Pre-Signed URL Still Valid

Main object deleted, yet old version remains and a pre-signed download URL still works.

**Answer:** Cleanup exposure. Determine signing scope, object version/URL validity, and revoke/TTL policy; never delete shared signing keys without approval.

### Exercise 22 – 202 Accepted Without Terminal State

An export test triggers a job and starts cleanup immediately upon seeing 202.

**Answer:** 202 only confirms request acceptance, not job completion. Use bounded polling, quiesce/cancel/drain per policy, and check retries and outputs prior to cleanup.

### Exercise 23 – Production Shares the Same Project Name

A script spots a Compose project named `lp-lab-042` on another machine.

**Answer:** Project name is insufficient. Check exact host/account/cluster ID, owner, and approved manifest; never execute destructive commands on an unverified target.

### Exercise 24 – Cleanup Erases Raw Evidence

A workflow deletes CI artifacts automatically on test FAIL, leaving no reproduction data.

**Answer:** Flawed ordering. Preserve **redacted evidence** per policy first and protect incident holds; cleanup must not erase required dossiers.

### Exercise 25 – Why Not Verify Everything via DAST?

Some Semgrep/CodeQL rules check source-to-sink flows lacking public endpoints; the team demands ZAP prove all of them.

**Answer:** SAST analyzes code and DAST observes runtime; coverage differs. Use appropriate SAST/CodeQL for code paths and API/integration/manual tests for behavior; state limits rather than demanding one tool prove every flaw.

### Exercise 26 – Data Deleted Yet Backups Remain

Active DB has 0 rows; 30-day immutable backups still hold synthetic data.

**Answer:** Report active stores cleaned; backups `RETAINED_WITH_EXPIRY` with policy-compliant ACLs—do not claim every byte is gone immediately. If early erasure is required by policy, escalate to owner/provider decisions.

### Exercise 27 – Finding Vanishes Because of Cleanup

Before cleanup, API tests saw BOLA; after cleanup, GET object B returns 404.

**Answer:** Not remediation. The object is gone, invalidating the BOLA test precondition; fixes must be verified against new code and fresh fixtures with A/B controls.

### Exercise 28 – Is a “100% Cleanup” KPI Accurate?

A script deletes everything labeled `test`, sees 0 test resources left, yet wiped another team's data.

**Answer:** No. Cleanup must measure both **completeness** and **no unintended deletion**. Broad deletion violates authorization even if remaining counts hit 0.

### Exercise 29 – Coverage Gap and Hard Blocker

21/28 scenarios verified and one confirmed High BOLA.

**Answer:** Security gate = **FAIL + 7 coverage gaps**; never downgrade to plain INCONCLUSIVE and hide a confirmed blocker. After fix/retest, coverage must still be completed per policy.

### Exercise 30 – Proper Completion Report

A run has 6 SAST modules with 5 completed, 28 DAST scenarios with 21 verified, cleanup 14/14 verified, and no confirmed blockers.

**Answer:** Security **INCONCLUSIVE** if missing module/scenarios are mandatory; cleanup **VERIFIED**. Handoff describes the 1 SAST module and 7 DAST scenarios to verify in a new run without claiming security PASS.

## 26. End-of-Chapter Exercise Grading Rubric

### 26.1. Criteria Table

| Category | Max Points | Evidence |
| --- | ---: | --- |
| Scope, permissions, guardrails | 15 | Approval, scope matrix, no prod, role separation |
| SAST module/rule coverage | 15 | Source inventory, tool versions, source/extraction evidence |
| DAST scenario coverage | 20 | 32-case matrix, auth/fixture controls, verified denominator |
| Findings/triage and reporting | 10 | Canonical finding IDs, risk/FP/gaps, provenance |
| Cleanup manifest and ordering | 15 | Run-owned inventory, dependency DAG, approval |
| Revoking data/accounts/jobs/env | 15 | Per-store status and authorized operations |
| Cleanup verification | 10 | No residuals, no other-run impact, retention/evidence |
| **Total** | **100** | |

### 26.2. Mandatory Conditions (Non-Compensable)

Regardless of total score, the submission **fails acceptance** if:
- Production or unauthorized resources are scanned/deleted.
- Live tokens/PII appear in public reports.
- Security PASS is declared despite unaddressed mandatory coverage gaps.
- Confirmed blockers are hidden or findings deleted during cleanup.
- Cleanup accidentally deletes shared or other runs' resources.
- Privileged test accounts remain active while marked `CLEANUP_VERIFIED`.
- Ownership verification and cleanup readback evidence are missing.
- Audit/incident evidence is intentionally deleted against retention.

### 26.3. Completion Levels

- **Pass:** complete D1–D8, accurate formulas, all mandatory cleanup verified or governed by valid exceptions/retention, zero safety violations.
- **Needs supplement:** missing some routes/modules/fixtures or verification; must assign owner and retest plan, never self-mark PASS.
- **Fail:** wrong scope/authority, accidental deletion, or unsubstantiated security conclusions.

Scores serve learning evaluation only; **they are not risk scores for a real application**.

## 27. Acceptance Checklists and Lab Closure Report

### 27.1. Before Scanning

- [ ] Ticket/approval specifies host, methods, roles, time window, and permitted impact.
- [ ] Confirmed preview sandbox environment, not production.
- [ ] Network egress allowlist prevents out-of-scope requests.
- [ ] Recorded source commit, artifact digest, Semgrep/CodeQL/ZAP versions, and scan policy revision.
- [ ] Inventory covers SAST modules/languages/files/rulesets, query packs, and extraction requirements.
- [ ] DAST matrix covers route × method × role × tenant × object/state × assertion.
- [ ] N/As and exclusions have rationale, owner, and approval; denominator never shrunk after results.
- [ ] Data seeded in run-ID namespace; every fixture has owner/state.
- [ ] Test accounts are isolated, with no production credentials.
- [ ] Positive controls A GET A and B GET B pass before cross-owner testing.
- [ ] `/api/me` verifies exact subject/tenant/role.
- [ ] Side-effecting routes excluded from active scan or tested via approved stubs.
- [ ] Resource creation, expected cleanup, and retention manifest defined upfront.
- [ ] Cleanup account separated from scanner account.
- [ ] Scan timeout, request-rate limit, and stop conditions configured.
- [ ] Authorized evidence store has redaction, ACLs, and retention.

### 27.2. When Assessing Coverage

- [ ] Semgrep ran against exact source snapshot and ruleset; file scope verified.
- [ ] CodeQL database/query pack tied to exact source/build; extraction succeeded.
- [ ] Parse/tool errors never counted as 0 findings.
- [ ] Raw alerts distinguished from canonical findings.
- [ ] Findings have triage, owner, severity/risk rationale, and evidence.
- [ ] ZAP Context/Scope verified effective for exact host/paths.
- [ ] Discovered URLs distinguished from reached/verified requests.
- [ ] Authenticated controls checked before/during/after scan as needed.
- [ ] Session loss or broken fixtures marked INCONCLUSIVE.
- [ ] Routes with both GET/DELETE never arbitrarily active-scanned.
- [ ] BOLA has owner/tenant positive and negative controls.
- [ ] Async `202` verified only when terminal state/postconditions hold.
- [ ] Eligible and verified scenario counts use unique IDs.
- [ ] SAST file/module coverage and DAST scenario coverage reported separately.
- [ ] Disparate denominators never averaged into an arbitrary security score.
- [ ] Coverage gap list includes clear owners and next actions.
- [ ] Zero-alert scans never called PASS if auth/scope/tool health failed.
- [ ] Confirmed blockers still trigger FAIL alongside other gaps.
- [ ] Security gate reported as PASS/FAIL/INCONCLUSIVE within verified scope.

### 27.3. Before Cleanup

- [ ] No testers or CI jobs still sending new mutations.
- [ ] Redacted evidence and triage tickets saved per policy.
- [ ] No unreviewed incident/legal holds present.
- [ ] DB, storage, identity, queue, cache, env, and secret inventories complete.
- [ ] Resource IDs/labels and run ownership verified from trusted sources.
- [ ] No unknown/shared resources inside deletion targets.
- [ ] Preview/dry-run and approval obtained for exact deletion list.
- [ ] Workers/schedulers quiesced before deleting DB/storage.
- [ ] Run-owned jobs/retries/DLQs/outboxes handled in controlled fashion.
- [ ] Account and token disable/revoke/delete plan approved.
- [ ] Backup/WORM/object version rules and retained evidence confirmed.

### 27.4. After Cleanup

- [ ] Test accounts disabled/deleted; sessions/refresh tokens revoked or expired per policy.
- [ ] Negative API controls confirm identities no longer grant access.
- [ ] Synthetic DB rows deleted/revoked in the right sandbox.
- [ ] Object keys, versions, delete markers, and multipart uploads handled properly.
- [ ] No run-owned test workers, schedulers, retries/outboxes, or queue jobs remain able to recreate data.
- [ ] No fake mail/webhooks/test outputs remain beyond approved retention.
- [ ] Run-owned Redis/session/cache keys deleted/expired.
- [ ] Run-owned preview namespaces/Compose projects/cloud resources torn down.
- [ ] Run-owned PVCs/PVs/volumes/snapshots reconciled with policy.
- [ ] Preview-only DNS, LB, IAM, secrets, and network rules revoked.
- [ ] Local runner workspaces/temporary credentials handled per policy.
- [ ] Control-plane inventory and data-store readback both verify outcomes.
- [ ] No other runs' resources or shared infrastructure impacted.
- [ ] Retained items have owner, ACL, expiry, and rationale.
- [ ] Pending/failed cleanup items have tickets, owners, and deadlines—never hidden.
- [ ] Cleanup credentials revoked once verification completes.
- [ ] Closure report presents security and cleanup statuses separately.

### 27.5. Final Report Template

```yaml
lab_completion_report:
  lab_run_id: "lab-042"
  target: "isolated-preview only"
  source_commit: "record-actual-sha"
  artifact_digest: "record-actual-digest"
  tool_versions:
    semgrep: "record-actual-version"
    codeql: "record-actual-version"
    zap: "record-actual-version"
  scope_policy_revision: "scope-v3"
  sast:
    required_modules: 6
    completed_modules: 5
    coverage_pct: 83.3
    gaps:
      - "Module extraction not complete"
  dast:
    declared_scenarios: 32
    approved_na: 4
    eligible_scenarios: 28
    verified_scenarios: 21
    verified_coverage_pct: 75.0
    gaps: 7
  security_gate:
    state: "INCONCLUSIVE"
    reason: "Mandatory SAST/DAST gaps remain"
    confirmed_blockers: 0
  cleanup:
    required_items: 14
    verified_items: 14
    retained_evidence_items: 1
    state: "VERIFIED"
    other_runs_untouched: true
  evidence_ref: "restricted-report-reference"
  reviewer: "record-actual-authorized-reviewer"
  approved_at: "record-actual-time"
```

**This template uses simulated numbers** only to demonstrate report structure. In real runs, replace every `record-actual` field with real evidence, and never fill `confirmed_blockers: 0` if findings remain untriaged or scans lack coverage. With 1 SAST module and 7 DAST scenarios incomplete, **security INCONCLUSIVE** is accurate; cleanup can still be **VERIFIED** once 14/14 resources are truly revoked.

### 27.6. Sign-Off Rules

- **Developer/QA** confirms test cases, source/build, and coverage gaps.
- **AppSec** confirms triage and in-scope security conclusions.
- **Environment/Data owner** confirms cleanup/readback across stores and infrastructure.
- **Risk owner** decides exceptions/retention/items that cannot be cleaned immediately.
- **Prime or learning coordinator** only aggregates progress; never treat a report as technically signed off without the appropriate domain reviews.

## 28. Glossary and Further Reading

### 28.1. Key Terms

| Term | Meaning |
| --- | --- |
| **SAST** | Analysis of source code/code models without runtime API requests |
| **DAST** | Dynamic testing against a running application |
| **Declared scope** | Inventory of authorized and required assets/conditions |
| **Discovered URL** | URL found by a tool, not necessarily exercised |
| **Reached** | Request hit the target endpoint with desired identity/state |
| **Verified scenario** | Has valid preconditions, assertions, evidence, and postconditions |
| **Rule/query coverage** | Actual detector support scope and test controls |
| **Positive control** | Permitted case expected to succeed per policy |
| **Negative control** | Case expected to be denied or left untouched |
| **BOLA** | Broken Object Level Authorization, object-level access defect |
| **Coverage gap** | Mandatory scenario lacking sufficient pass evidence |
| **INCONCLUSIVE** | Insufficient evidence to declare security PASS or FAIL |
| **Run ID** | Identifier of a lab run used to track resource ownership |
| **Manifest** | Record of resources, permissions, actions, and verification |
| **Quiesce** | Stop accepting/spawning new work so the system settles |
| **Cleanup** | Revoking run-owned resources per policy |
| **Idempotent cleanup** | Reruns cause no out-of-target side effects and handle already-deleted items safely |
| **Tombstone/delete marker** | Deletion marker that does not necessarily erase all versions |
| **Retention/WORM** | Data retention policy that may forbid early deletion |
| **Terminal job state** | Final state such as completed/failed/canceled per contract |
| **Control plane** | Management layer for cloud/K8s/IdP resources |
| **Negative access verification** | Checking that revoked auth/privileges no longer work |
| **Residual resource** | Resource remaining post-cleanup requiring tracking |
| **Artifact provenance** | Evidence tying source commit, build, scanner, and deployment together |

### 28.2. Official References for Exact Version Usage

- [Semgrep documentation](https://semgrep.dev/docs/) – rules, CLI, configuration, findings, and code analysis outputs.
- [CodeQL documentation](https://codeql.github.com/docs/) – database extraction, query packs, code scanning, and SARIF.
- [OWASP ZAP documentation](https://www.zaproxy.org/docs/) – Context, Scope, Spider, Authentication, and Automation Framework.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) – web testing scope and methodology.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) – verification requirement reference.
- [Kubernetes documentation](https://kubernetes.io/docs/) – namespaces, labels, object lifecycles, PV/PVC, and finalizers.
- [Docker Compose documentation](https://docs.docker.com/compose/) – project names, volumes, and teardown semantics.
- [PostgreSQL documentation](https://www.postgresql.org/docs/) – transactions, foreign keys, and query semantics.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) – secure software development and verification practices.

Links serve as technical references; flags, APIs, provider behaviors, and deletion privileges **must be checked against your actual versions**. Never run destructive examples without reviewing host/cluster/project/data retention.

### 28.3. Final Takeaways

**Assessing coverage** answers “which controls were verified, against what denominator, roles, states, and evidence?”. **Full cleanup** revokes what **the lab run actually created and is authorized to handle**, without blindly wiping shared infrastructure.

If scanners report 0 alerts while missing authentication or source extraction, conclude **INCONCLUSIVE**, not “safe”. If BOLA is verified, conclude **FAIL** even after cleanup finishes. If security tests pass while accounts, object versions, queue jobs, or preview environments linger, conclude **cleanup incomplete**.

A properly finished exercise delivers a **transparent coverage matrix and provenance**, **accountable finding/triage**, **a run-ID cleanup manifest**, **readback and negative controls**, **zero out-of-scope resource impact**, and **separately reported security and cleanup statuses**.
