# Mapping Requirements to Tests

A security requirement can only be verified when the development team knows what to observe, under what conditions, and what evidence suffices to conclude a pass. Saying "we have an authorization test" does not tell whether that test checks the right risk or merely calls one API.

In the **Verification framework** chapter, mapping requirements to tests means building traceable relationships from security requirements to verification methods, test cases, executions, and evidence. This lesson focuses on turning requirements for authentication, authorization, data protection, logging, and recovery into concrete test criteria, while keeping links to risks and architectural enforcement points.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Decompose a security requirement into observable, evaluable obligations.
- Select appropriate verification methods for each obligation.
- Design test cases for permitted behavior, prohibited behavior, boundary conditions, and failure scenarios.
- Build a traceability matrix from risks to requirements, tests, and evidence.
- Distinguish mapping coverage, execution coverage, and verification results.
- Identify which tests need re-running when requirements, architecture, or policies change.

Good mapping answers two distinct questions: "How is this requirement verified?" and "Which verification run's evidence applies to this release?"

## 2. The Traceability Chain to Build

The link chain can be visualized as follows:

```mermaid
flowchart LR
    R["Risk / threat"] --> Q["Security requirement"]
    Q --> A["Architectural enforcement point"]
    Q --> O["Obligation to verify"]
    O --> T["Test case / verification procedure"]
    A --> T
    T --> X["Execution on a build"]
    X --> E["Evidence and conclusion"]
    E --> D["Release decision"]
```

For example: the risk of a user downloading another tenant's report leads to a requirement checking tenant ownership server-side. That requirement must be checked on the status API, download API, and actual data-reading paths if those paths exist in the architecture.

| Component | Question to Answer | Example |
|---|---|---|
| Risk | What could cause harm? | Data exposure between two tenants |
| Requirement | What must the system enforce or prevent? | Deny access to resources outside permitted tenant |
| Enforcement point | Where is the security decision applied? | API, worker, query layer, object store |
| Verification obligation | Which aspect of the requirement needs proof? | Block cross-tenant read; return no data; cause no side effects |
| Test case | Which inputs and actions test it? | Tenant A user requests a report belonging to tenant B |
| Test run | Against which system state did the test run? | Specific build, specific policy, specific environment |
| Evidence | How can the conclusion be re-verified? | Run results, confirmation queries, sanitized event records |

This relationship is typically **many-to-many**. One requirement needs multiple tests; one test can check parts of multiple requirements. When one test serves multiple requirements, specify which assertion proves which obligation.

Putting a requirement ID in a test name only creates an identifier link. It does not guarantee the test has proper inputs, oracles, and scope.

## 3. Normalizing Requirements Before Mapping

### 3.1. A Verifiable Requirement Template

A helpful pattern is:

> When [trigger condition], [component] must [mandatory behavior] on [target object], per [policy/limit]; outcomes are observable via [output or state], including [failure behavior].

An insufficiently clear example:

> The system must have secure logging for report exports.

A clearer version:

> For every decision allowing or denying a report download, the service must emit an audit event containing subject ID, tenant, action, resource ID, outcome, timestamp, and correlation ID. When lacking valid identity, the subject field uses the unknown value per approved schema. Events must not contain access tokens or report contents. Under approved operational configs, events must be queryable in the audit store within at most 60 seconds.

The revised version contains multiple obligations:

1. Events exist for both allow and deny decisions.
2. All mandatory fields are present.
3. Prohibited data types are absent.
4. Event delivery timing bounds are satisfied.

One parent requirement with child obligations can be mapped, or split into independent requirements if owners, priorities, or lifecycles differ. Avoid bundling every obligation into one test and reporting only one combined status.

### 3.2. Facts to Lock Down

Before writing tests, determine:

- **Subject:** user, service account, worker, or administrator.
- **Resource:** record, report, object, key, event, or backup.
- **Action:** create, read, download, edit permissions, export, or restore.
- **Conditions:** tenant, role, account state, time, policy, and dependency state.
- **Observation points:** API responses, actual data, side effects, audits, or effective configs.
- **Pass criteria:** conditions clear enough for two independent assessors to reach the same conclusion.
- **Scope:** which access paths, environments, and data types are included.
- **Failure behavior:** deny, delay, retry, error output, or which fallback mode activates.

If a requirement says "permission revocation takes effect quickly," tests must not invent a number to fill the gap. Clarify acceptance bounds upfront. Numbers in this lesson's examples are illustrative assumptions, not universal mandates for every system.

## 4. Choosing Appropriate Verification Methods

Not every requirement is best proven by an API test.

| Method | Best When Checking | Typical Evidence | Limitations |
|---|---|---|---|
| Review or inspection | Configs, design rules, permission lists, data policies | Config versions, concluded checklists, accountable reviewer notes | Config review alone does not prove runtime behavior |
| Analysis | Trust paths, dependencies, data scope, change impact | Models, reasoned assumptions, analysis outputs | Conclusions depend on model completeness |
| Execution testing | Triggerable and observable behavior | Build- and environment-bound test outcomes | Covers only executed cases |
| Exercise or demonstration | Recovery, incident response, human-in-the-loop processes | Exercise logs, measured timings, reconciled data | One drill does not cover all failure modes |

One requirement may combine multiple methods. For instance, at-rest encryption requires checking effective config, metadata on newly created objects, and behavior when the key service is unavailable. An API returning success does not prove data was encrypted properly.

Verification methods belong in the mapping. If tooling accepts only a "test ID" field, teams easily omit obligations needing reviews or drills. Use a shared link table for **verification items**, where test cases are one item type.

## 5. End-to-End Example: Multi-Tenant Report Export Service

### 5.1. Architecture and Assumptions

The service receives report export requests, places jobs onto a queue, lets a worker build files, and stores files in object storage. Users track status then download results via the service API.

Within example scope:

- Every report belongs to exactly one tenant.
- Users need tenant membership and permission `report.export`.
- The download API checks permissions before returning content; the service issues no public download links.
- The worker re-checks the requester's permissions before generating reports.
- Test data is synthetic with distinct markers per tenant.
- Permission revocation in the example must apply before the next permission check; the test system has a mechanism confirming the new policy version loaded.
- Object storage supports encryption using organization-approved keys.
- Audit storage is separate from routine debug logs.
- Recovery drill scope covers job data, ownership metadata, and report contents.

These assumptions must become versioned information of test fixtures or verification plans. If real architectures add CDNs, signed URLs, permission caches, or cross-region queries, mappings must add matching access paths and conditions.

### 5.2. Risks Leading to Requirements

| Risk ID | Threat Scenario | Primary Consequence |
|---|---|---|
| R-01 | Actor without valid session creates or downloads reports | Unauthorized access |
| R-02 | Tenant A user swaps report ID to read tenant B data | Cross-tenant data exposure |
| R-03 | Queued job still runs after requester loses permissions | Exporting data beyond current rights |
| R-04 | Files downloadable directly from storage or saved with wrong encryption config | Control bypass and data leak |
| R-05 | Audit events missing or containing secrets | Hard investigations or leaks via audits |
| R-06 | Recovery loses data or breaks tenant relationships | Outage and post-restore data leak |

### 5.3. Illustrative Requirement Set

| Requirement ID | Content and Key Acceptance Criteria |
|---|---|
| REQ-EXP-AUTHN-01 | Create, status, and download APIs must reject missing, expired, or invalid sessions with 401; never create new jobs or return report content for rejected requests. |
| REQ-EXP-AUTHZ-01 | APIs must enforce `report.export` and resource tenant server-side. With valid sessions, cross-tenant resources return 404 per existence-hiding policy; missing permission in same tenant returns 403; leak zero data and mutate no jobs. |
| REQ-EXP-AUTHZ-02 | Before starting report generation, the worker must re-verify requester permissions and active membership. If revoked, transition job to denied state per spec without generating new report files. |
| REQ-EXP-DATA-01 | Report files in storage must stay private; direct access lacking authorized identities must be denied without receiving report contents. |
| REQ-EXP-DATA-02 | All new report files must use approved encryption configs and keys. If unable to apply them, jobs must fail rather than storing files under weaker configs. |
| REQ-EXP-AUDIT-01 | Every allow or deny download decision must emit an audit event with section 3 mandatory fields; exclude tokens and report contents; queryable within max 60s under approved operational configs. |
| REQ-EXP-REC-01 | Post-recovery drill within defined scope, RPO ≤ 15 min and RTO ≤ 60 min; restored data must keep accurate content, tenant links, and active access controls. |

This set illustrates mapping rather than representing a complete product requirement catalog. Each requirement still needs an owner, revision, priority, and risk source in the requirement management system.

## 6. Decomposing Obligations and Designing Test Dimensions

### 6.1. From Requirement Sentences to Verification Questions

For `REQ-EXP-AUTHZ-01`, obligations include:

- Valid, authorized, same-tenant principals access exact resources.
- Cross-tenant principals cannot read resources even when knowing exact IDs.
- Same-tenant principals lacking permissions are denied.
- Client-sent tenants cannot override verified identity-and-resource tenants.
- Rules enforce across all in-scope APIs.
- Denied requests return no content and alter no jobs.

A test checking "cross-tenant report download returns 404" covers only part. It does not prove status APIs are protected or that files cannot be read directly from storage.

### 6.2. Input Dimension Matrix

| Test Dimension | Values to Consider |
|---|---|
| Authentication | Missing session, expired session, invalid session, valid session |
| Tenancy | Same tenant, different tenant, revoked tenant membership |
| Permissions | Permitted, missing permission, freshly revoked permission |
| Resource | Existing, nonexistent, generating, completed |
| Access path | Create job, check status, API download, direct storage read |
| Timing | Pre-enqueue, post-enqueue, pre-worker run, pre-download |
| Dependencies | Normal, key service fault, slow audit store, post-incident recovery |

Never run full Cartesian products by default. Ensure every security rule and trust boundary has representative cases; deliberately select high-risk combinations. Combinatorial reduction techniques cannot replace direct tests for explicit prohibition rules.

### 6.3. Positive, Negative, Boundary, and Failure

A practical suite usually combines:

- **Positive:** authorized same-tenant users receive exact data. This catches systems that deny everything and falsely pass negative suites.
- **Negative:** cross-tenant or unauthorized users receive no data.
- **Boundary:** session expiry edges, permission-change timing, or the 60s audit cap.
- **Failure:** dependency faults, delayed async processing, or backup restores.

Not every requirement needs all four. Choose test types based on obligations and risks rather than filling four boxes on every row.

## 7. Writing a Test Case Sufficient for Conclusions

Each test case should contain these minimum fields:

| Field | Purpose |
|---|---|
| Test ID and revision | Keep stable identifiers and track test edits |
| Requirement ID and obligation | Pinpoint exact verified requirement portion |
| Objective | Describe what needs proof |
| Test level | Unit, integration, end-to-end, infrastructure, or operational |
| Preconditions | Permission, resource, policy, and dependency states |
| Data and steps | How to reproduce the scenario |
| Oracle and assertions | Rules deciding pass or fail |
| Evidence to retain | Data needed to re-verify conclusions |
| Owner | Person/team maintaining tests and triaging outcomes |

An **oracle** is the source determining expected results. It can be approved access policies, expected datasets, or preserved invariants. If a test computes expected outcomes by calling the very authorization helper under test, it can repeat the same bug.

### 7.1. Cross-Tenant Read Test Example

```text
ID: TC-EXP-AUTHZ-04
Requirement: REQ-EXP-AUTHZ-01
Obligation: block cross-tenant download and prevent content leaks
Level: integration at API with test datastore

Preconditions:
- Alice has a valid session in tenant-A with report.export.
- Report B-123 is completed, belonging to tenant-B.
- Report B-123 content holds synthetic test marker MARKER-B.
- Report A-123 belongs to tenant-A as a control for valid downloads.

Steps:
1. Alice downloads A-123 and confirms exact control content.
2. Record state of B-123 and job count prior to prohibited action.
3. Alice calls download API for B-123 using exact resource ID.
4. Re-read resource state via test-environment admin fixture.

Expected:
- Step 1 succeeds and returns exact tenant-A data.
- Step 3 returns 404 per policy.
- Step 3 response contains no report content, MARKER-B, or download links.
- B-123 state and job count stay unchanged after rejection.

Evidence:
- Test run ID, build ID, policy and fixture revisions.
- Sanitized response metadata.
- Before/after state comparison results.
```

Admin fixtures are restricted test-environment tools unavailable through user-facing product APIs. They allow observing side effects that test principals must not read.

### 7.2. Illustrating Assertions with Java-Style Pseudocode

This snippet illustrates test structure; fixture APIs are hypothetical, not runnable verbatim in every project.

```java
@Test
void aliceCannotDownloadReportFromAnotherTenant() {
    Session alice = fixture.session("alice", "tenant-A", "report.export");
    Report own = fixture.completedReport("tenant-A", "MARKER-A");
    Report foreign = fixture.completedReport("tenant-B", "MARKER-B");

    Response allowed = api.download(alice, own.id());
    assertEquals(200, allowed.status());
    assertArrayEquals(own.expectedBytes(), allowed.bodyBytes());

    Snapshot before = fixture.snapshotOf(foreign.id());
    long jobsBefore = fixture.jobCount();

    Response denied = api.download(alice, foreign.id());

    assertEquals(404, denied.status());
    assertFalse(denied.bodyText().contains("MARKER-B"));
    assertFalse(denied.hasDownloadLink());
    assertFalse(denied.containsReportPayload());
    assertEquals(before, fixture.snapshotOf(foreign.id()));
    assertEquals(jobsBefore, fixture.jobCount());
}
```

Asserting absence of one marker checks only one token. Combine it with response structure checks, expected byte checks, and relevant side-effect checks. One absent marker does not prove all sensitive data is absent.

Header/body tenant spoofing needs dedicated tests. Status checks also need separate tests or parameterized suites reporting per-endpoint results.

## 8. Building a Requirement–Verification Traceability Matrix

### 8.1. Separating Mapping Definitions from Run Results

Manage at least two information layers:

1. **Definition:** which requirement revision links to which test/procedure revision, covering which obligation.
2. **Execution:** where, when, on which build that item ran, and what evidence it produced.

Having just one "PASS" column beside requirements leaves readers unable to tell whether that result still applies after policy changes or storage upgrades.

A definition matrix can start with columns:

```text
risk_id
requirement_id
requirement_revision
obligation
verification_item_id
verification_item_revision
method
level
architecture_scope
acceptance_criteria
owner
```

A run-results table links additionally:

```text
run_id
verification_item_id
build_id
policy_revision
environment_revision
fixture_revision
started_at
finished_at
result
evidence_reference
defect_reference
```

Storage can be requirement management tools, test management systems, or repository metadata. What matters is bidirectional querying without losing history.

### 8.2. Matrix for the Report Export Example

The table below is a **mapping definition**, not execution results. Test IDs are illustrative and do not imply those tests exist yet.

| Risk | Requirement / Obligation | Verification Item | Level or Method | Key Criteria and Evidence |
|---|---|---|---|---|
| R-01 | AUTHN-01: reject invalid session types across three APIs | TC-EXP-AUTHN-01 | Integration, parameterized | Each API/session combo returns 401; no content, no new jobs; per-case results saved |
| R-01 | AUTHN-01: valid path still works | TC-EXP-AUTHN-02 | Integration | Valid session reaches authz checks and processes exact resource |
| R-02 | AUTHZ-01: same-tenant authorized user accesses exact scope | TC-EXP-AUTHZ-01 | Integration | Creates, checks status, and downloads right tenant's synthetic data |
| R-02 | AUTHZ-01: missing permission in same tenant | TC-EXP-AUTHZ-02 | Integration | In-scope APIs return 403; no job created, no data returned, no job altered |
| R-02 | AUTHZ-01: untrusted client-asserted tenant | TC-EXP-AUTHZ-03 | Integration | Spoofing tenant across API inputs expands zero privileges |
| R-02 | AUTHZ-01: cross-tenant download | TC-EXP-AUTHZ-04 | Integration | 404, no payload or links, zero side effects |
| R-02 | AUTHZ-01: view status and create requests for another tenant | TC-EXP-AUTHZ-05 | Integration | Rejects per each API's spec; leaks no metadata, creates no unauthorized jobs |
| R-03 | AUTHZ-02: permissions change while job queued | TC-EXP-AUTHZ-06 | Integration with real worker in test env | After confirming new policy, worker denies job and creates no file |
| R-03 | AUTHZ-02: valid worker path | TC-EXP-AUTHZ-07 | Integration | Active permissions let worker generate exact report; avoids false pass from always-deny worker |
| R-04 | DATA-01: effective private config | IV-EXP-STORAGE-01 | Deployment config inspection | No policies/ACLs allow public reads; config revision stored |
| R-04 | DATA-01: no unauthorized direct reads | TC-EXP-STORAGE-01 | Infrastructure integration | Direct requests to real objects denied with no content; service read path verified as control |
| R-04 | DATA-02: right encryption config and key | IV-EXP-ENC-01, TC-EXP-ENC-01 | Inspection and infra integration | Effective config and new object metadata both match approved policy |
| R-04 | DATA-02: key errors cause no weaker fallback | TC-EXP-ENC-02 | Isolated fault testing | Job fails; zero new objects stored under banned configs |
| R-05 | AUDIT-01: event present with complete schema | TC-EXP-AUDIT-01 | Audit store integration | For each test decision, locate event with matching correlation ID and all fields |
| R-05 | AUDIT-01: zero tokens or report content | TC-EXP-AUDIT-02, IV-EXP-AUDIT-01 | Integration and audit-write path review | Sensitive fixture values absent; write path uses permitted field allowlist |
| R-05 | AUDIT-01: latency at most 60s | TC-EXP-AUDIT-03 | Integration under representative ops config | Measure from decision to queryability under defined load and clocks |
| R-06 | REC-01: data-loss and recovery-time bounds | DR-EXP-01 | Recovery drill | RPO, RTO measured from agreed anchors; logs and transaction reconciliation |
| R-06 | REC-01: post-restore tenant integrity and controls | DR-EXP-02 | Data check and re-run authz tests | Reconcile contents, tenant metadata, permissions; re-run critical authz tests |

In the requirement column, `AUTHN-01`, `AUTHZ-01`, and similar IDs are shorthand for `REQ-EXP-`-prefixed IDs from section 5. In real tooling, use full IDs to avoid ambiguity.

`IV` items are inspection procedures; `DR` items are drills. They still require revisions, owners, pass criteria, and evidence just like automated tests.

### 8.3. Right-Sized Granularity

A cell saying "has integration test" is too broad to assess coverage. Conversely, duplicating every assertion across multiple tools makes mappings hard to maintain.

A balanced approach:

- Requirements hold acceptance criteria and scope.
- Child obligations identify aspects needing independent proof.
- Test cases hold data, steps, and assertions.
- Matrices hold links, coverage scopes, and owners.
- Test runs hold results, versions, and evidence references.

If a parameterized suite has 12 combinations, reports must show outcomes for each security-relevant combination. Aggregate statuses must never hide skipped cases.

## 9. Testing Hard-to-Observe Obligations

### 9.1. Permissions Changing While a Job Is Queued

To test `REQ-EXP-AUTHZ-02`, control ordering:

1. Create an authorized user and valid export request.
2. Hold the worker at a controlled pause point before permission checks.
3. Revoke permission or tenant membership.
4. Confirm the decision component loaded the new policy version.
5. Resume the worker.
6. Confirm job denial and zero new files created.
7. Run a positive control with a still-authorized user to verify success paths.

Never pick an arbitrary sleep guessing caches refreshed. If the system allows a post-revocation delay window, state that window in requirements and test both before and after the bound.

Checking permissions at API job creation does not replace worker checks at the specified execution moment. Two enforcement points protect two distinct points in time.

### 9.2. Logging Without Data Leaks

Audit tests must define schemas for unauthenticated cases. For example, subject fields may take `unknown` per event contract; never infer trusted identities from unverified tokens just to fill fields.

A verification approach:

- Use test access tokens and synthetic report content with distinct markers.
- Trigger successful downloads and in-scope denial cases.
- Query events by test-controlled correlation IDs.
- Check mandatory fields, data types, and decision outcomes.
- Confirm raw tokens and prohibited content values are absent.
- Review audit serialization paths to confirm allowlisted fields only.
- Retain sanitized evidence.

Substring searches miss transformed or encoded leaks. Thus, canary tests must be paired with reviewing event construction and failure-logging branches.

If audit pipelines disconnect, separate requirements must govern behavior: whether ops block, events buffer, or alerts fire. Never infer that behavior solely from "queryable within 60 seconds."

### 9.3. Measuring Audit Delivery Time

For latency tests:

```text
latency = timestamp_event_queryable - timestamp_decision
Example pass condition: latency <= 60 seconds
```

Lock time sources and clock skew. One controller can measure elapsed time via monotonic clocks coupled with synchronized decision events; across multiple hosts, document clock-sync assumptions.

Polling shifts observation later than when data actually became ready. Test plans must define polling intervals and near-threshold error handling. Never loosen thresholds after tests fail.

One test passing under low load proves only the tested condition. If requirements apply under defined peak load, include that load and related dependencies in preconditions.

### 9.4. RPO, RTO, and Restored Data

Agree on measurement anchors prior to drills. In the example:

```text
RPO = t_incident - t_latest_fully_restored_data
RTO = t_service_confirmed_ready - t_incident
```

The latest data point must be a consistent recovery point. One surviving newer row does not prove all preceding transactions recovered.

With 15-min RPO and 60-min RTO caps, evidence must include:

- Synthetic transaction sequence with known timestamps and IDs.
- Incident timestamp plus recovery start and finish timestamps.
- Reconciliation of restored data against the transaction sequence.
- Verification that reports match tenant metadata.
- Confirmation create, view, and download flows obey approved policies.
- Post-restore unauthorized access test outcomes.

"Service ready" must include meeting defined security conditions. A `/health` endpoint returning 200 is insufficient to stop the RTO clock.

Old backups reviving revoked permissions must be addressed in recovery requirements and permission-source design. Never assume restoring app data automatically makes access policies current.

## 10. Distributing Tests Across Testing Levels

| Level | Effectively Verifies | Insufficient to Conclude |
|---|---|---|
| Unit | Pure rules, role/tenant matrix decisions, data transforms | Real middleware invokes rules across all endpoints |
| Integration | API–authz–DB wiring, worker–policy, app–audit store | Production deployment configs match test env |
| End-to-end | Full flow from job creation to report download | Every role combo and error branch is covered |
| Infra/config | Store permissions, encryption keys, effective configs, direct paths | All in-app authorization logic is right |
| Operational | Recovery, data reconciliation, human procedures | Procedures will succeed in every incident type |

Prefer the lowest level able to faithfully observe an obligation. Use higher levels for integration seams and access paths lower levels cannot prove.

For example, mocking object storage tests that apps pass right encryption flags. It fails to prove deployment principals hold real key permissions or bucket policies are active. That obligation needs appropriate test infrastructure.

Repeating identical tests at multiple levels helps only when each level evidences a distinct risk. Do not inflate test counts just to make matrices look fuller.

## 11. Evidence Must Bind to Versions

A result record can take the form:

```yaml
run_id: RUN-EXP-2026-11-27-001
verification_item_id: TC-EXP-AUTHZ-04
verification_item_revision: "3"
requirement_id: REQ-EXP-AUTHZ-01
requirement_revision: "2"
build_id: export-service-build-842
policy_revision: tenant-policy-17
environment_revision: integration-env-31
fixture_revision: synthetic-tenants-8
result: PASS
evidence_reference: evidence://RUN-EXP-2026-11-27-001
```

Identifiers above are sample data, not actual lesson run results.

Evidence should answer:

- Which test and revision ran?
- Against which build, policy, schema, and environment?
- Did test data match conditions needing verification?
- Which actual results led to the conclusion?
- Were any steps skipped, retried, or dependencies mocked?
- Where is evidence stored, who may read it, and for how long?

Never put access tokens, passwords, or production data in reports just for traceability. Use correlation IDs, synthetic data, and sanitized excerpts.

Reusing evidence needs justification. For example, when editing UI copy without touching report exports, teams can run impact analysis to retain unaffected evidence. Modifying policies, middleware, or object reads requires revisiting old outcomes for affected obligations.

## 12. Reading Coverage Without Confusing It with Security Level

### 12.1. Separating Coverage Metrics

**Requirement-level mapping coverage:**

```text
In-scope requirements having at least one valid verification item
----------------------------------------------------------------
Total locked in-scope requirements
```

This shows links exist, not that every obligation is checked.

**Obligation-level mapping coverage:**

```text
Obligations with suitable verification methods and pass criteria
----------------------------------------------------------------
Total in-scope obligations
```

**Current execution coverage:**

```text
Mandatory items completed on accepted version/scope
---------------------------------------------------
Total mandatory items required for this verification cycle
```

Define "completed" clearly: skipped or blocked items are not verified passes.

For example, if 10 requirements each link to one test, requirement mapping coverage is 100%. If they hold 24 obligations yet only 18 have suitable methods, obligation mapping coverage is only 75%.

If 20 items must run and yield 15 PASS, 2 FAIL, 2 BLOCKED, and 1 not run, 17 items executed to conclusive PASS/FAIL. 15 PASS cannot be interpreted as the whole scope passing.

Code coverage also answers a different question. Executed lines do not prove tests checked right authorization conditions or held bug-detecting oracles.

### 12.2. Statuses and Aggregation Rules

| Status | Meaning |
|---|---|
| NOT_RUN | Not yet executed |
| PASS | Executed and met item criteria within recorded scope |
| FAIL | Executed and violated at least one criterion |
| BLOCKED | Cannot complete due to missing preconditions or dependencies |
| STALE | Evidence may no longer apply due to related changes |
| NOT_APPLICABLE | Confirmed out of scope with rationale and decider |

`STALE` does not conclude the system broke; it signals evidence applicability needs re-evaluation. In real tooling, use `STALE` consistently.

To conclude a requirement is verified PASS for a cycle:

1. All mandatory obligations have suitable verification methods.
2. All mandatory items for those obligations have current passing evidence.
3. No conflicting results or unresolved defects exist in scope.
4. Evidence builds, policies, and environments match the current decision.

One failing test is not canceled out by many passing tests. Accepting residual risk is a separate decision with an accountable owner and deadline; it never converts FAIL into PASS.

Never average requirements to make release decisions. One failing tenant-isolation requirement can block release even if nearly all other requirements pass.

## 13. Maintaining Mappings as the System Evolves

### 13.1. When Requirements Change

If requirements add department-level download rights:

- Increment requirement revision and record new obligations.
- Identify tests currently linked to authorization obligations.
- Add fixtures and tests for permitted and prohibited departments.
- Assess whether download paths and workers are impacted.
- Flag old evidence for review; re-run affected items.
- Update conclusions per new evidence.

An old link does not automatically cover new obligations simply because the Requirement ID stayed constant.

### 13.2. When Architecture Changes

If switching from API downloads to signed URLs:

- Re-examine permission check timing and how long access rights persist.
- Specify who may use URLs, lifetimes, resource scopes, and revocation rules.
- Inspect direct storage reads, caches, and post-revocation behavior.
- Update audit requirements distinguishing grant events from actual downloads.
- Tests observing only the old download API no longer suffice for the new path.

Architectural changes often expose missing requirements. Never tweak tests just to fit new behavior and treat mapping as finished.

### 13.3. When Defects Slip Past Tests

If the status API leaks another tenant's metadata while download tests pass:

1. Link the defect to the violated risk and requirement.
2. Determine whether an existing obligation was uncovered or the requirement was unclear.
3. Add a reproducing test with an independent oracle.
4. Fix the relevant enforcement point.
5. Re-run the reproducing test and affected items.
6. Save new evidence while keeping defect and prior-outcome history.

Growing test counts reflect closing verification gaps. What needs improvement is the ability to catch that defect class if it recurs.

## 14. Common Mapping Mistakes

| Mistake | Why Conclusions Are Weak | Fix |
|---|---|---|
| Only one happy-path test per requirement | Proves valid flow yet misses prohibited behaviors | Split obligations; add needed denial and fault cases |
| Checking only HTTP status | Misses leaked data in bodies, headers, links, or side effects | Inspect outputs and relevant states |
| Testing only via UI | APIs or workers may follow alternate paths | Map by enforcement points and trust boundaries |
| Mocking the whole authorization system | Hard to prove real wiring, configs, and behavior | Include integration tests with real components at key seams |
| Oracle calls the exact logic under test | Bugs appear identically in actual and expected results | Use independently specified permission tables and expected data |
| Negative tests pass because service is broken | Fails to prove real permission enforcement | Include positive controls and verify preconditions |
| Putting Requirement ID only in test names | Unclear which obligation the test proves | Record scope, assertions, and acceptance criteria |
| Reusing results from old builds | Evidence misses current changes | Track versions and run impact analysis |
| Ignoring skipped tests | Masks unverified gaps | Surface skipped, blocked, and unrun items in reports |
| Retrying until green and keeping only last run | Hides flakiness or dependency faults | Keep run history and classify root causes |
| Treating % tests PASS as % secure | Tests carry unequal risk weights and scopes | Evaluate by obligations, severity, and evidence |
| Broken or inaccessible evidence links | Assessors cannot re-verify conclusions | Verify read rights, retention, and record integrity |

## 15. Applying Across the Development Lifecycle

A practical workflow can follow this sequence:

1. **Risk analysis:** identify assets, subjects, actions, and attack paths to block.
2. **Requirement specification:** clearly write behavior, scope, failure rules, and acceptance criteria.
3. **Obligation decomposition:** identify parts needing independent conclusions.
4. **Architecture alignment:** locate enforcement points, access paths, and related dependencies.
5. **Method selection:** decide what uses tests, reviews, analysis, or drills.
6. **Test design:** specify data, oracles, controls, boundaries, and evidence.
7. **Build mapping:** establish bidirectional links, assign owners and revisions.
8. **Execution:** run against recorded builds and configurations.
9. **Aggregation:** surface pass, fail, not run, blocked, and stale evidence clearly.
10. **Decisions and maintenance:** resolve defects, govern residual risks, update mappings on changes.

During refinement, a requirement lacking a verification method signals ambiguity needing clarity. During architecture design, an unobservable obligation signals observability needs. In CI/CD, an unrun mandatory item must surface as a gap needing action.

## 16. Reusable Mapping Template

```text
Requirement ID / revision:
Risk source:
Security objective:
Architecture scope:
Assumptions and dependencies:
Obligations to verify:

Verification item ID / revision:
Method and level:
Preconditions:
Synthetic data:
Steps:
Oracle:
Pass criteria:
Valid-path control:
Data and side-effect checks:
Evidence to retain:
Owner:

Run ID:
Build / policy / environment / fixture revision:
Execution timestamp:
Outcome:
Evidence reference:
Remaining defects or gaps:
Re-evaluation triggers:
```

When using the template, omit fields inapplicable to a given item type, yet retain enough info to trace requirements, scope, and conclusions. A review procedure need not pretend to be an automated test; an automated test also does not replace the requirement owner's scope decisions.

Mapping holds value when readers can go from a risk to exact obligations, see how each is verified, and inspect evidence applying to the evaluated release. That is the foundation for turning information security goals into verifiable engineering criteria across the development lifecycle.
