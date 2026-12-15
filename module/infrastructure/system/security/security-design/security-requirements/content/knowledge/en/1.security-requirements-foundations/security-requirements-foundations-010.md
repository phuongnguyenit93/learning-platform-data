# Traceability from Risk to Testing

## 1. What Does Traceability Help Answer?

In a project, the security team might compile a risk list, analysts write requirements, developers choose protective mechanisms, and testers run many test cases. Even though every piece exists, no one may be able to answer:

- Which requirement mitigates this risk?
- Does the implemented mechanism actually serve that requirement?
- Which test case proves the required protective behavior?
- Which build version, configuration, and environment do the test results belong to?
- When a requirement changes, which designs need editing and which tests must rerun?

**Traceability** is the ability to track meaningful relationships among these artifacts throughout the development lifecycle. For security requirements, a common chain is:

**Assets and context → risks → security requirements → design and controls → test cases → test runs → evidence → residual risk decisions.**

Traceability is bidirectional:

| Traceability direction | Primary question | Practical value |
| --- | --- | --- |
| Forward from risk to tests | Does every risk have suitable requirements, design, and evidence? | Uncovers missed gaps |
| Backward from tests to risk | Why does this test exist, and what does it protect? | Uncovers tests with unclear purpose or overstated claims |
| By change | Which artifacts are affected when one link changes? | Scopes rework and retesting |
| By version | Which evidence still applies to the target release? | Prevents reusing stale results for a changed system |

An existing link does not equate to a requirement being met. A test case might not have run yet, may have failed, may cover only one branch, or may rely on unsuitable data. Traceability must preserve **link semantics**, **execution status**, and **evidence scope**.

After this lesson, learners should be able to construct a traceability chain for a concrete risk, write verifiable acceptance criteria, read a traceability matrix, and perform impact analysis when design changes.

## 2. Context: Multi-Tenant Order Management Service

Suppose a service serves multiple companies. Each company is a **tenant**, with its own data, users, and permission scope.

The service supports:

- Login and session management.
- Viewing and exporting order data.
- Role-based order approval.
- Granting and revoking permissions within each tenant.
- Recording audit events.
- Backing up and restoring data after incidents.

Assets to protect include order contents, customer data in orders, approval permissions, credentials, and action history.

A minimal threat model must state actors, entry points, assets, trust boundaries, and assumptions. In this example:

- Logged-in users can still send unauthorized requests.
- Order IDs and tenant IDs in requests are input data requiring verification.
- APIs can be called directly, bypassing the UI.
- Dependent services and background jobs can fail.
- Sessions and permission caches can hold stale state.
- Backups can contain data and permission state from before the incident time.

### 2.1. Illustrative Risk List

| ID | Possible scenario | Assets and consequences |
| --- | --- | --- |
| RISK-01 | Tenant A member alters order ID or export job ID to access tenant B’s objects | Cross-tenant exposure of order and customer data |
| RISK-02 | Attacker obtains an approver account’s password and uses it to log in | Unauthorized approval under a legitimate identity |
| RISK-03 | Member with revoked permission continues using an old session or cached permissions | Performing actions after no longer permitted |
| RISK-04 | Permission changes or approvals leave insufficient trails | Inadequate data to trace actor and incident sequence |
| RISK-05 | Tokens or order contents are written into the logging system | Log readers access data beyond needed scope |
| RISK-06 | Slow recovery, data loss beyond acceptable limits, or restoring revoked permissions | Business disruption, integrity loss, or reopening invalid permissions |

This table only sets the learning context. In a real project, each risk also needs an owner, likelihood and impact assessments, priority level, assumptions, and a treatment decision.

Three concepts must not be conflated:

- **Threat:** an actor or situation capable of causing harm.
- **Weakness:** a condition enabling harmful behavior to succeed, such as missing permission checks at the export download API.
- **Risk:** likelihood of the consequence occurring and impact magnitude in a concrete context.

A risk can exist before a weakness is proven in source code. Conversely, a confirmed defect can shift risk assessment and remediation priority.

### 2.2. From Risk to Treatment Decision

Not every risk turns straight into a new feature. One may choose:

- **Mitigate:** add or strengthen protective measures.
- **Avoid:** remove the feature or business flow creating the risk.
- **Share or partially transfer responsibility:** use a provider or suitable agreement; remaining obligations must still be clarified.
- **Accept:** an authorized owner accepts within defined scope and duration.

For example, temporarily removing data export removes one exploitation path for RISK-01, yet does not solve the order detail read path. Outsourcing to an identity provider also does not by itself resolve order access permissions.

Therefore, traceability records must link to a **treatment decision** before concluding a risk has been addressed. Accepted risks must not be recorded as implemented requirements or passing tests.

## 3. Links Requiring Identifiers

Stable identifiers can be used to track artifacts:

| Artifact | Example ID | Information that must be preserved |
| --- | --- | --- |
| Asset | ASSET-ORDER | Which data, who owns it, value to protect |
| Threat scenario | THREAT-01 | Who does what via which entry point, crossing which boundary |
| Risk | RISK-01 | Consequence, assessment, owner, and treatment |
| Requirement | SEC-REQ-01 | Obligation with scope, conditions, and acceptance criteria |
| Design decision | ARCH-DEC-01 | Chosen mechanism, rationale, and limitations |
| Control component | CTRL-AUTHZ | Where the protective measure is enforced |
| Test case | TEST-01 | Preconditions, data, actions, and expected outcomes |
| Test run | RUN-01 | Version, environment, timestamp, and actual outcome |
| Evidence | EVID-01 | File or record proving what was observed |
| Residual risk decision | RISK-DEC-01 | Remaining portion, rationale, and approver |

Identifiers keep links stable when names or descriptions change. Do not pack all information into ID names; full interpretation belongs in content and revisions.

### 3.1. Explicitly State Relationship Semantics

A generic “related to” list is usually too vague. State the relationship explicitly:

| Relationship | Meaning |
| --- | --- |
| Risk **is mitigated by** requirement | Requirement contributes to reducing likelihood or impact |
| Requirement **is implemented by** design and controls | Mechanism assigned responsibility to fulfill the obligation |
| Requirement **is verified by** test case or other method | Method to collect evidence for one or more criteria |
| Test run **executes** test case | Separates test definition from results at a point in time |
| Evidence **supports** run conclusion | Retains data to review outcomes |
| Decision **accepts** residual risk | Records governance decision; does not replace test results |

One requirement can mitigate multiple risks. One risk may require multiple requirements. One test case can verify multiple criteria provided outcomes per criterion remain distinguishable. This is a many-to-many network, not a list pairing one risk to a single test.

## 4. Translating a Risk into Verifiable Requirements

Consider RISK-01: a tenant A member reads or exports tenant B’s order data.

Saying “the system must ensure tenant isolation” expresses an objective yet falls short for design and sign-off. It must be split into obligations with clear boundaries.

### 4.1. Requirement for Reading Orders

**SEC-REQ-01 — Check Read Permission on Target Resource**

> For every request to read order details via the API, the service must establish a valid identity and verify that identity’s read permission for the target order within the order’s tenant. If permission is absent or cannot be determined, the service must deny the request and must not return order contents.

Acceptance criteria:

1. Authorized user in the order’s tenant reads data within granted scope.
2. Tenant A user cannot read tenant B’s order, even if knowing the exact order ID.
3. Altering tenant ID in the path, parameters, or request body does not expand permissions.
4. Missing or invalid identity does not result in returning data.
5. Errors determining permissions do not create a default-allow path.
6. Error responses contain no protected order contents.

The API contract must specify responses for non-existent resources vs. unauthorized resources. If hiding resource existence is part of the objective, specify and verify that separately. Using the same error code alone does not prove all observable differences are eliminated.

### 4.2. Requirement for Asynchronous Data Export

**SEC-REQ-02 — Restrict Scope of Export Generation and Download**

> The service may generate exports only from orders the requester has permission to export within the corresponding tenant. Upon downloading the export, the service must authenticate the downloader and verify export access permission by tenant, granted principal, and defined lifetime. If conditions are unmet, do not return file contents.

For this example, assume the requester must still hold export permission when starting data generation and when downloading the file. If the business chooses a different policy, specify the effective milestones explicitly rather than letting background workers decide on their own.

Test cases must cover all of:

- Creating the export job.
- Data scope read by the background worker.
- Querying job status.
- Downloading the file by ID or link.
- Behavior when permissions are revoked between steps.

Hiding the export button or checking permissions at job creation does not prove the file download step is safe. Each access path can be a different control enforcement point.

### 4.3. Quality Requirements Must Not Weaken Protection Obligations

**SEC-REQ-03 — Authorization Evaluation Time Budget**

> In the defined test environment, at 200 order detail read requests per second for 30 minutes, the latency of the authorization evaluation step at the service must have a p95 of no more than 50 ms. Every verified case in the run must preserve correct allow or deny decisions against the permission dataset.

These numbers are **illustrative assumptions**, not universal production thresholds. The measurement plan must specify deployment resources, data, ratio of allowed vs. denied requests, cache state, start/end milestones, and how timeouts and errors are counted.

p95 is the 95th percentile of observed latencies. It is not the maximum time and does not permit a percentage of wrong authorization decisions. Latency and correctness are two items that must be observed separately.

### 4.4. Keeping Obligations, Solutions, and Evidence in Their Proper Roles

| Layer | Example | What cannot yet be concluded |
| --- | --- | --- |
| Requirement | Tenant A user must not read order B | Does not yet state which specific mechanism will enforce it |
| Design | Check permission at the service; scope queries by resource tenant | Does not yet prove every read path goes through the control |
| Implementation | Request filter, permission check function, query, and download check | Does not yet prove behavior is right across all cases to consider |
| Verification | API tests, data path checks, load measurements, controlled fault injection | Concludes only within the scope and version where evidence was collected |

“Use tokens” does not replace SEC-REQ-01. A valid token identifies a principal yet does not by itself tell whether that identity may read all orders.

## 5. Connecting Requirements to Architecture and Control Components

Suppose the team selects these decisions:

| Design ID | Content | Supported requirements |
| --- | --- | --- |
| ARCH-DEC-01 | Identity and session scope come from trusted auth context; client-sent tenant data must still be checked | SEC-REQ-01, SEC-REQ-02 |
| ARCH-DEC-02 | Service enforces operation and resource permissions; query layer restricts data by appropriate tenant | SEC-REQ-01 |
| ARCH-DEC-03 | Export job persists necessary context; worker determines data scope and permissions per policy; download step checks permissions independently | SEC-REQ-02 |
| ARCH-DEC-04 | If authorization decision step errors or times out, protected operation is denied per contract | SEC-REQ-01, SEC-REQ-02 |
| ARCH-DEC-05 | Measure authorization evaluation latency separately; optimize per load results while preserving correct decisions | SEC-REQ-03 |

Design must pinpoint **enforcement points**. A diagram drawing only an “authorization” box does not explain whether requests pass through that box or have alternate paths.

For reading orders, clarify:

- Who determines identity?
- Who decides permission for the target resource?
- Who restricts returned data?
- Do internal or legacy endpoints share the same obligation?
- When a dependency fails, which component decides denial?

For exports, also clarify under which identity data is read, whether tenant scope propagates safely to background jobs, and whether file download paths can bypass the service.

If choosing direct download links from object storage, the team must analyze the permission characteristics of those links. A link acting as bearer access for whoever holds it may not satisfy authentication and permission checks at download time. In that case, change the design or revise the requirement via an authorized decision; do not merely rename the mechanism to treat it as met.

## 6. From Acceptance Criteria to Test Cases

A test case able to verify a requirement must specify enough detail:

| Element | Purpose |
| --- | --- |
| Related requirement and criteria | States precisely which part of the obligation is verified |
| Preconditions | Sets up identity, permissions, tenant, resource, and dependency state |
| Data | Clearly separates valid cases from prohibited cases |
| Action | Which entry point receives requests, what inputs are altered |
| Expected outcome | Defines what must happen and what is prohibited |
| Observation | Where data is collected to evaluate results |
| Cleanup | Prevents previous run state from affecting subsequent runs |

### 6.1. Concrete Test Case for Cross-Tenant Access

~~~text
ID: TEST-02
Requirement: SEC-REQ-01, criteria 2, 3, and 6

Preconditions:
- Tenant A and tenant B exist.
- User A has a valid session with order read permission only in tenant A.
- Order A belongs to tenant A.
- Order B belongs to tenant B and has an easily recognizable dummy data value.

Actions:
1. Using User A’s session, read Order A to verify baseline data and active session.
2. Using the same session, call the API directly to read Order B.
3. Attempt altering tenant ID in locations supported by the API contract.
4. Inspect responses and related error messages.

Expected outcomes:
- Valid control step reads Order A.
- Attempts to read Order B are denied per API contract.
- No Order B contents or recognizable values appear in responses.
- Altering tenant ID does not expand permissions.
~~~

The valid control step is crucial. If every request fails due to bad data or a broken environment, “cannot read Order B” does not prove the tenant control works.

Expected test datasets should be determined independently from known test configurations. If tests reuse the application’s own authorization function to compute expected outcomes, the same defect can appear in both system and check.

### 6.2. Test Suites Must Not Contain Only Denied Paths

| ID | Scenario | What to observe |
| --- | --- | --- |
| TEST-01 | Authorized user reads order in right tenant | Returns right allowed data |
| TEST-02 | Swap order ID or tenant ID to read another tenant’s data | Denies, returns no out-of-scope data |
| TEST-03 | Missing or invalid credentials | Returns no protected data |
| TEST-04 | Authorization evaluation component errors or times out | Denies per policy, does not allow by default |
| TEST-05 | Create and download own export | Export contains only data within granted scope |
| TEST-06 | Use another tenant’s job ID or export link | Leaks no sensitive state or file contents per contract |
| TEST-07 | Revoke permission after creating export job | Worker and download step enforce specified check milestones |
| TEST-08 | Load of 200 requests per second for 30 minutes | Latency meets illustrative threshold and authorization decisions stay accurate |

TEST-08 does not replace TEST-02 or TEST-04. Meeting performance does not prove tenant isolation; a few accurate permission cases also do not prove performance is met.

### 6.3. When Responses Are Not Sufficient Evidence

For requirements with business side effects, observe post-response effects as well.

For example, an approval API returns an error yet already persisted a state change or pushed a payment message onto a queue. If the requirement is checked only by HTTP status code, the test case may report pass while the “no action performed” obligation was violated.

Similarly, an export job denied at the download step may still have generated a file containing out-of-scope data in storage. Verifying SEC-REQ-02 must inspect both the data scope produced by the worker and file download conditions.

## 7. Extending Traceability to Authentication, Logging, and Recovery

A traceability web focusing solely on the main API can miss account recovery paths, logging systems, or recovery procedures. Risks in the example require these additional requirements.

### 7.1. Authenticating Approver Accounts

**SEC-REQ-04 — Complete Additional Authentication Before Issuing Business Session**

> Accounts with approval permission must complete the registered additional authentication step when starting a new session. States awaiting the additional step must not be usable to approve orders.

Links to RISK-02 because the requirement reduces the chance that a password alone suffices for sensitive business actions. It does not eliminate every form of account takeover or session theft.

**TEST-09** must cover proper completion, skipping the additional step, wrong proof, expired proof, and authentication component failure. Direct API calls using the incomplete state must be tested. Account recovery paths must have corresponding requirements and evidence if in scope.

### 7.2. Permission Revocation and Stale State

**SEC-REQ-05 — Permission Revocation Effective Within Deadline**

> Approval permission revocation changes must take effect at every authorization decision point within at most 60 seconds from when revocation is recorded successfully. Approval requests initiated after that mark must be denied unless permission was re-granted, including when using old sessions.

In this example, when permissions cannot be determined due to lost connectivity, sensitive operations must be denied. Policy for requests started before revocation must be specified separately if in-flight effects must be canceled.

**TEST-10** links to RISK-03. The test retains an old session, revokes permission, and sends requests across multiple instances and relevant decision points. Evidence must include revocation timestamp, request timestamps, outcomes, and clock-skew controls. Testing one instance is not representative of all caches.

### 7.3. Audit Trails

**SEC-REQ-06 — Persist Durable Trails for Critical Operations**

> Permission changes and approval outcomes must generate audit events with timestamp, principal, tenant, operation, resource, outcome, reason code, and correlation ID. For successful permission changes or approvals, the system confirms success only once the corresponding trail is durably persisted per the chosen consistency design.

This requirement serves RISK-04. Design must clarify the link between business changes and trails: avoid business success losing the event when the process stops.

**TEST-11** must cover successful operations, denied operations, event sink failures, stopping the process at sensitive points, and event retries. If duplicate events are tolerated, deduplication rules are required. Evidence is not merely a screenshot showing a single log line.

### 7.4. Prohibited Data in Logs

**SEC-REQ-07 — Exclude Secrets and Order Contents from Logs**

> Logs and events for login, permission management, and order processing flows must not contain passwords, one-time verification codes, access tokens, refresh tokens, or full order contents. This rule applies across success, denial, exception handling, and retry paths.

Links to RISK-05. Define separately which minimal business fields are allowed to be logged; “do not log everything” does not mean every individual field is permitted.

**TEST-12** uses tagged dummy data, traverses relevant branches, and inspects application, middleware, proxy, and error-collection logs in scope. Do not use real secrets to generate evidence. If a log store was not inspected, reports must leave that gap visible.

### 7.5. Recovery and Conditions to Reopen Business Operations

**SEC-REQ-08 — Restore Required Data and Configuration**

> The recovery procedure must restore orders, memberships, permission policies, and necessary configuration from selected backup sources; verify consistency and access to needed keys before reopening business operations.

**SEC-REQ-09 — Recovery Time and Recovery Point Targets**

> In a primary data store loss scenario at the scale described in the drill plan, the service must restore defined service levels within at most 60 minutes from outage. The time distance from the recoverable data point to the outage time must not exceed 15 minutes.

Here, **RTO** is Recovery Time Objective; **RPO** is Recovery Point Objective expressed in time. Both values are illustrative assumptions and must be chosen by the business.

**SEC-REQ-10 — Do Not Reopen Revoked Permissions**

> Before opening sensitive functions after recovery, the system must reconcile and apply post-backup permission revocations from the designed trusted permission-change source. While a trusted permission state is absent, sensitive functions must remain blocked.

SEC-REQ-10 exposes a critical dependency: there must be a permission-change source suited to the incident scenario, or a plan to re-establish permissions. If design does not supply that source, the requirement is not yet feasible; do not treat reconciliation as existing merely because documentation mentions it.

**TEST-13** runs actual restoration, reconciles data, and measures timestamps for SEC-REQ-08/09. **TEST-14** creates permission revocations after a backup point then checks permissions post-recovery for SEC-REQ-10. These tests support RISK-06; TEST-14 also relates to RISK-03 in a recovery context.

## 8. Building a Useful Traceability Matrix

A **requirements traceability matrix** presents the relationship network in tabular form. No specific tool is mandatory. It can be managed in an issue tracker, documentation store, or structured data, provided IDs and links stay consistent.

### 8.1. Verification Plan Matrix

| Risk | Requirement | Enforcement or design point | Planned verification |
| --- | --- | --- | --- |
| RISK-01 | SEC-REQ-01 | Order service, tenant-scoped queries, permission error handling | TEST-01, TEST-02, TEST-03, TEST-04 |
| RISK-01 | SEC-REQ-02 | Export API, worker, file storage, download point | TEST-05, TEST-06, TEST-07 |
| Quality accompanying RISK-01 control | SEC-REQ-03 | Authorization evaluation step and latency measurement | TEST-08 |
| RISK-02 | SEC-REQ-04 | Identity service and business entry gate | TEST-09 |
| RISK-03 | SEC-REQ-05 | Permission store, sessions, caches, all decision points | TEST-10 |
| RISK-04 | SEC-REQ-06 | Business persistence, event persistence, dispatch and collection | TEST-11 |
| RISK-05 | SEC-REQ-07 | Application and related log-producing components | TEST-12 |
| RISK-06 | SEC-REQ-08, SEC-REQ-09 | Backup, recovery, data and config verification | TEST-13 |
| RISK-06, RISK-03 | SEC-REQ-10 | Permission change reconciliation and reopening conditions | TEST-14 |

This is a **plan**, not verification results. SEC-REQ-03 sets quality for a control; meeting latency does not reduce cross-tenant data read risk if authorization decisions remain wrong.

### 8.2. Separating Run Results from Test Definitions

Suppose we have an illustrative record:

| Test case | Run | Outcome | Evidence | Implication |
| --- | --- | --- | --- | --- |
| TEST-02 | RUN-101 | PASS within tested scope | EVID-101: requests and responses with secrets scrubbed | Evidence exists for cross-tenant criteria of SEC-REQ-01 |
| TEST-06 | RUN-102 | FAIL | EVID-102: account A downloaded export B | SEC-REQ-02 unmet; RISK-01 still has a confirmed exploit path |
| TEST-13 | Not yet run | NOT_RUN | None yet | Insufficient evidence for recoverability and time targets |

The IDs, outcomes, and evidence in the table are **hypothetical records for learning how to read a matrix**, not test results from a live product.

A minimal test run should retain:

~~~text
Run: RUN-101
Test case and revision: TEST-02, revision 3
Requirement and revision: SEC-REQ-01, revision 2
Build under test: an identifiable build identifier
Environment: service config, dependencies, feature flags, and baseline data
Timestamps: start, end, and time zone
Outcome: PASS / FAIL / BLOCKED / NOT_RUN per convention
Actual observations: results collected
Evidence: storage location, access permissions, and suitable retention
Related issues: bug ID or follow-up action, if any
~~~

A PASS result on an old revision does not automatically apply to a new revision. If a change does not affect the check, impact-assessment rationale is required to reuse evidence.

### 8.3. Managing Evidence as Data Needing Protection

Evidence can contain tokens, customer data, account info, or internal configurations. Therefore:

- Use dummy or appropriately sanitized data.
- Scrub secrets before sharing reports.
- Restrict read permissions and retention duration.
- Keep enough metadata to link back to the run, avoiding orphaned files of unknown origin.
- Protect integrity when evidence drives decisions.

Do not alter failing evidence contents to turn an outcome into passing. When data was collected incorrectly or a rerun is needed, record a new run and explain its relationship to the prior one.

## 9. Assessing Coverage Without Misinterpreting Metrics

Traceability helps spot gaps, yet a high percentage does not by itself prove a system is secure.

### 9.1. Plan Coverage

You can calculate:

~~~text
Rate of requirements with verification plan
= Count of in-scope requirements with an appropriate verification method
  / Total active requirements in scope
~~~

“Appropriate method” must examine content, not merely having a link. A successful login test is insufficient as a verification plan for a 60-second permission revocation requirement.

This metric answers “do we know how we will verify?”, not “have we satisfied it?”.

### 9.2. Compliance Evidence Coverage

Another metric:

~~~text
Rate of requirements with passing evidence
= Count of requirements with complete passing evidence for mandatory criteria,
  matching the target version and configuration
  / Total active requirements in scope
~~~

A requirement needing three checks where only two pass does not yet count as having complete evidence. Not run, blocked, failed, and stale evidence states must be reported explicitly, not silently dropped from the denominator.

Approved exceptions must also appear separately. They are risk decisions, not evidence a requirement passed.

### 9.3. Risk Coverage and Path Coverage

For risks assigned mitigation, you can track the proportion of risks with assigned, accountable requirements. Avoided or accepted risks should be tracked under their corresponding decisions; do not force them into the same denominator and conclude they were missed.

Still, even when every risk has linked requirements, ask:

- Did the risk list miss actors, assets, or access paths?
- Does the requirement actually reduce the target consequence?
- Were all relevant enforcement points included in design?
- Do tests cover error cases, stale permissions, and async paths?
- Do assumptions about dependencies still hold?

In RISK-01, TEST-02 passing on the detail read API does not represent list, search, export, and direct download APIs. Inventory read paths in scope to assess coverage rather than merely counting test cases.

Do not compare the security level of two systems solely by test count. A hundred tests repeating the valid path can still miss one file download path lacking permission checks.

## 10. Using Traceability for Change Impact Analysis

Suppose the team switches from downloading exports through the service to downloading via direct links to object storage.

This may be a performance or operational change, yet it impacts SEC-REQ-02: the requirement to check identity and permissions at download time.

### 10.1. Walking the Link Network

1. **Identify changed component:** export download point and link issuance mechanism.
2. **Find related requirements:** SEC-REQ-02 and criteria on download-time permissions, tenant, granted principal, and lifetime.
3. **Trace back to risk:** RISK-01; also examine link exposure risk via logs if applicable.
4. **Assess design:** can anyone holding the link download; is the link bound to the principal; how does permission revocation affect it?
5. **Assess tests:** TEST-05, TEST-06, TEST-07 must still exercise the actual download path.
6. **Assess old evidence:** results from the service-mediated download path may no longer apply.
7. **Lock action:** revise design, update requirements, or process an exception via an authorized owner.
8. **Rerun and save evidence:** new results must bind to the new build and new configuration.

Rerunning only the export creation API misses the exact point that changed.

### 10.2. When Must Evidence Be Revisited?

| Change | Traceability chain to check |
| --- | --- |
| Change identity provider or account recovery flow | RISK-02 → SEC-REQ-04 → TEST-09 |
| Add permission cache or change cache TTL | RISK-03 → SEC-REQ-05 → TEST-10; also check SEC-REQ-01/02 |
| Add data read or search endpoint | RISK-01 → SEC-REQ-01 and scope of read paths |
| Switch logging library or add error collector | RISK-04/05 → SEC-REQ-06/07 → TEST-11/12 |
| Change backup method, keys, or recovery location | RISK-06 → SEC-REQ-08/09/10 → TEST-13/14 |
| Change display label only without affecting protective behavior | Record impact-assessment rationale; existing suitable evidence may be kept |

Not every change forces rerunning all security tests. Select based on justified impact while avoiding reusing evidence when execution paths or assumptions changed.

## 11. Signs a Traceability Chain Is Broken

| Sign | What to inspect |
| --- | --- |
| Risk selected for mitigation has no requirement | Treatment decision not yet translated into implementation obligations |
| Requirement has no provenance | May lack links to risk, organizational obligation, or business need |
| Requirement states only a technology name | Lacks behavior or property for sign-off |
| Design lacks clear enforcement points | Access paths bypassing controls may exist |
| Test case references only requirement title | Unclear which criteria are verified |
| Test case rejects every request | Environment may be broken; lacks valid baseline control path |
| Matrix has many PASS entries without builds | Unknown which version evidence applies to |
| Bug is fixed yet still points to failed run | Needs retest evidence linked to the fix |
| Exception lacks owner or expiration date | Risk decision lacks basis for management |
| Risk marked “closed” just because one test passed | Overlooked remaining scope, assumptions, and residual risk |

A requirement not linked to a threat-model risk is not necessarily redundant. It may stem from organizational policy, contracts, or other obligations. In that case, record the true source and scope; do not invent a risk just to fill a matrix.

Similarly, one technical test can support multiple requirements or verify an architectural assumption. Document its role clearly rather than forcing every test into a direct risk-mitigation link.

## 12. Maintaining Traceability in Daily Work

A pragmatic approach is updating links where decisions are made:

- **During risk analysis:** create IDs, record assets, scenarios, consequences, owners, and treatment decisions.
- **During specification:** write requirements with acceptance criteria, attaching provenance and related risks.
- **During design:** assign ownership to components, recording assumptions and enforcement points.
- **During implementation:** link change items to corresponding requirements and design decisions.
- **During verification:** keep test case definitions separate from runs and evidence.
- **During bug fixes:** link findings, remediation changes, and rerun results.
- **When preparing releases:** inspect gaps, failed results, exceptions, and residual risks.
- **During operations or changes:** update context, evidence validity, and re-verification needs.

Analysts or requirement owners clarify obligations; designers and implementers explain mechanisms; verifiers collect evidence; risk owners decide residual risks within their authority. One person can wear multiple hats, yet accountability must not vanish.

Before a release decision, the traceability network must answer with concrete facts: which risks are addressed, which requirements are satisfied, which evidence still applies, which gaps remain, and who is accountable for the next decision.
