# Writing a Security Baseline for a REST API

## 1. Practice Exercise Objectives

A **security baseline** is a set of foundational security requirements defined for a specific system scope and version. A baseline for a REST API must enable designers, developers, testers, and operators to share a common understanding of:

- Who is allowed to invoke which action on which data.
- Where identity, permissions, and input data are verified.
- How data is served, stored, logged, and deleted.
- How the system handles errors, retries, overload, and recovery.
- Which evidence is used to conclude whether each requirement passes or fails.

This practice exercise requires turning a business context into a baseline with requirement IDs, risk sources, acceptance criteria, and clear ownership.

The result is not merely a list saying "use HTTPS, JWT, logging". Naming a mechanism does not express the scope of application, failure behavior, or verification method.

All systems, thresholds, roles, and profiles in this exercise are **assumptions for learning purposes**. In particular, the durations, load limits, and protocol configurations are not default recommendations for every real-world API.

## 2. Problem Statement: Multi-Tenant Expense Reporting API

Assume a service serves multiple independent organizations. Each organization is a tenant. Users create expense reports, submit them for approval, and export data for reconciliation.

### 2.1. Roles

| Role | Assigned business capabilities |
| --- | --- |
| MEMBER | Create reports, view own reports, edit drafts, and submit for approval |
| APPROVER | View reports within the tenant and approve other users' reports |
| AUDITOR | View reports within the tenant and export data within the permitted scope |

One person may hold multiple roles. Permissions are combined according to policy, but the prohibition against approving one's own report still applies.

Role assignment resides in an identity management system outside the scope of the exercise endpoints. The API must still recognize permission changes within the defined limit.

### 2.2. Resources and States

A report has the following fields:

- id, tenantId, ownerId.
- title, description, amountMinor, currency.
- status, createdAt, updatedAt.
- reviewNote, approverId, and approvedAt where applicable.

Business states consist of DRAFT, SUBMITTED, and APPROVED.

tenantId, ownerId, status, and approver information are server-managed. Clients must not set those fields directly through create or update payloads.

In this exercise, amountMinor is an integer representing the smallest unit according to the agreed data convention; floating-point numbers are not used to infer values. currency only accepts VND or USD as the exercise value set; the exercise does not include exchange rate processing.

### 2.3. Endpoints

| Method and path | Purpose |
| --- | --- |
| POST /v1/reports | Create a DRAFT report |
| GET /v1/reports | List within the permitted scope |
| GET /v1/reports/{id} | Read a single report |
| PATCH /v1/reports/{id} | Edit permitted business fields on a draft |
| POST /v1/reports/{id}/submit | Transition DRAFT to SUBMITTED |
| POST /v1/reports/{id}/approve | Transition SUBMITTED to APPROVED |
| POST /v1/report-exports | Create a data export job |
| GET /v1/report-exports/{id} | View job status |
| GET /v1/report-exports/{id}/file | Receive the result file |

Export jobs run in a worker. The file storage must not expose a public path that bypasses permission checks.

### 2.4. Architecture and Boundaries

```mermaid
flowchart TD
    A[Client and web portal] --> B[API ingress point]
    B --> C[Authentication and tenant context]
    C --> D[Action, object, and field authorization]
    D --> E[Report service]
    E --> F[Data store and outbox]
    E --> G[Export job queue]
    G --> H[Worker]
    H --> I[Protected file store]
    B --> J[Permission-checked download path]
    J --> I
    F --> K[Audit, monitoring, and notifications]
    L[Identity and permissions system] --> C
    L --> D
```

Every point that receives data from another component is a place where trust boundaries must be examined. Do not treat gateway validation as a reason for the worker to trust every field in a message.

## 3. Facts and Thresholds Provided for the Exercise

Assume the following decisions have been separately confirmed by their respective owners for the learning context:

| Item | Assumed value or policy |
| --- | --- |
| Identity | Access token issued by the exercise's trusted source, binding subject, tenant, audience expense-api, permissions, and expiration |
| Token lifetime | Maximum 900 seconds; must not be accepted at the moment of expiration |
| Revocation | Within at most 60 seconds from when a valid command is recorded, enforcement points stop newly serving data or permissions under the old state |
| Transport channel | In-scope API endpoints and internal connections carrying data use TLS 1.3 per the exercise's assumed profile; no business data is processed over plaintext |
| Data at rest | In-scope databases, files, temporary areas, and backups have encryption enabled, keys managed, and usage permissions separated |
| Request JSON | Maximum 64 KiB after decompression, maximum depth 8 |
| Pagination | Default 20, maximum 100 items per page |
| API rate limit | 60 requests in a 60-second sliding window per subject and tenant, using effective state across nodes |
| Export creation | Maximum 3 new jobs in 300 seconds per subject and tenant; maximum 2 running export jobs per tenant |
| Idempotency | Mandatory for POSTs in the catalog; retain result and key binding for 24 hours |
| Export files | Stop serving downloads at completion time plus 24 hours; complete deletion of in-scope files and temporary areas at or before completion time plus 25 hours |
| Audit | Queryable before reaching 30 days; complete deletion within at most 35 days, unless a valid confirmed exception applies |
| Sample alert | Object read denials of at least 5 times in 60 seconds on the same subject generate an alert; test notification target receives it within at most 120 seconds from the qualifying event |
| Recovery | Maximum RTO 2 hours, maximum RPO 15 minutes for the agreed scenario |
| Browser client | Only origin https://portal.example.test is granted CORS under the profile; the API uses explicitly sent bearer tokens, without automatic cookies as authentication credentials |

These values are inputs to the exercise, not results the learner infers from technology names.

If deployed in a different context, sources, feasibility, and scope must be reconfirmed. Unconfirmed points should remain open questions rather than marking the baseline as approved.

## 4. Deliverables the Learner Must Build

In this practice exercise, prepare a dossier comprising:

1. Scope, architecture, assets, and assumptions.
2. List of risks and key abuse scenarios.
3. Matrix of roles, actions, objects, and data fields.
4. Baseline with requirement IDs, content, thresholds, and verification criteria.
5. Traceability matrix linking risks, requirements, enforcement points, and test cases.
6. Approval conditions, open items, and an evidence plan.

These are the components of the submission, not a requirement to build additional services or select a specific framework.

### Requirement Template

```text
ID and version:
Source or risk:
Scope:
Mandatory behavior:
Thresholds and measurement points:
Failure behavior:
Enforcement point:
Acceptance criteria:
Evidence:
Owner:
Status and open items:
```

A requirement should be focused enough to reach a conclusion. Related clauses may be grouped, but all security must not be collapsed into a single item.

## 5. Risk Analysis Before Selecting Controls

An initial set of risks may be:

| ID | Scenario | Consequence to mitigate |
| --- | --- | --- |
| R-01 | Using an invalid, expired, or revoked token | Impersonation or persistent unauthorized access |
| R-02 | Changing id to read or modify another tenant's report | Data exposure or modification out of scope |
| R-03 | MEMBER calls the approve endpoint directly or self-approves | Privilege escalation and breaking separation of duties |
| R-04 | Injecting tenantId, ownerId, status, or reviewNote into payload | Unauthorized field writes and unauthorized state transitions |
| R-05 | Oversized requests, large pages, or creating too many exports | Resource exhaustion or impact on other tenants |
| R-06 | Retries or two approvers acting concurrently | Repeated state transitions or conflicting write results |
| R-07 | Worker or download link uses stale permissions | Receiving data after losing access |
| R-08 | Logs, errors, or export files contain secrets or out-of-scope data | Leakage through side channels or copies |
| R-09 | Missing events, broken pipeline, or undelivered notifications | Lack of detection and no responder |
| R-10 | Recovery restores old permissions or lacks required keys | Resuming operations in an insecure state |

Do not assign risk levels by gut feeling just to fill a column. If scoring severity, state the basis in impact, likelihood, and scenario conditions.

These risks guide the baseline. They do not prove that the threat model covers every possible attack vector.

## 6. Reference Baseline: Authentication and Authorization

The reference section below is one option that can be used to compare against your work. It is an assumed baseline for the exact stated scope.

### BL-AUTHN-01 — Authenticate at Every Protected Data Ingress Point

The API must establish identity only when the token is verified against the trusted source, matches audience expense-api, is still valid, and belongs to an account permitted to operate.

Do not trust a token payload merely because its fields can be parsed. The actual verification mechanism must check trustworthiness and validity according to the token type used.

- Missing, invalid, or expired: return 401 per the exercise contract.
- Self-asserted subject or tenant headers do not replace verified identity.
- Do not accept tokens via query string as an authentication method in this profile.
- Do not log raw tokens or include them in errors.

**Verification:** valid, tampered, wrong-issuer, wrong-audience, expired tokens, and inactive accounts; call each endpoint group directly.

### BL-AUTHN-02 — Revocation and Identity Service Failures

Within at most 60 seconds from the time a valid revocation command is recorded, enforcement points must stop newly serving data or performing actions under the revoked permission, session, or token.

Scope includes the API, the worker's export publication decision, and new download requests. Handling active download streams requires a separate requirement if brought into scope.

Caching must not extend permissions past the limit. Setting a 60-second TTL alone does not prove end-to-end compliance, as update and decision propagation delays still exist.

If validity status cannot be verified to satisfy policy, do not grant new access. Dependency errors lacking sufficient authentication basis are returned under the 503 contract; do not fail open as a successful login.

**Verification:** old sessions, multi-node caches, queued workers, old links, and an unresponsive identity service.

### BL-AUTHZ-03 — Tenant and Object Scope

All queries, modifications, and data exports must enforce tenant and object conditions on the server side.

When creating a report, tenantId is taken from the authenticated context; ownerId is taken from the subject. Clients must not select them via payload.

For endpoints by id, both non-existent objects and cross-tenant objects return 404 per the exercise policy. Responses must not disclose out-of-scope objects.

**Verification:** an existing object in tenant B accessed by an authorized user in A; test read, update, submit, approve, export status, and file download.

### BL-AUTHZ-04 — Actions, States, and Separation of Duties

| Action | MEMBER | APPROVER | AUDITOR |
| --- | --- | --- | --- |
| Create report | Yes, owner and tenant assigned by server | Only when also holding MEMBER | Only when also holding MEMBER |
| List or read | Own reports only | Reports in same tenant | Reports in same tenant |
| Edit draft | Own reports in DRAFT only | No edit right from APPROVER role alone | No edit right from AUDITOR role alone |
| Submit | Owner in DRAFT | Only when also owner with MEMBER | Only when also owner with MEMBER |
| Approve | No | Same tenant, SUBMITTED, approver different from owner | No approval right from AUDITOR alone |
| Create export | No | No export right from APPROVER alone | Yes, within tenant |
| Read or download export | No | No right from APPROVER alone | Only jobs created by self, with current permissions |

Reject unauthorized actions with 403 when not governed by the 404 object-scope policy. States that do not permit a valid transition return 409.

Even when a user holds both MEMBER and APPROVER, the condition that the approver must differ from the owner remains mandatory.

**Verification:** direct endpoint calls, method changes, id changes, combined roles, and state changes between steps.

## 7. Reference Baseline: Input, Output, and Transport

### BL-INPUT-05 — Schema and Limits

The API only accepts fields declared for each operation.

For creating or editing a report:

- title: string from 1 to 120 characters under the agreed counting rule.
- description: string up to 2,000 characters.
- amountMinor: integer from 1 to 100,000,000.
- currency: VND or USD.
- Reject out-of-schema fields, including tenantId, ownerId, status, approverId, and reviewNote.
- The approve endpoint accepts only an optional reviewNote, up to 1,000 characters, in addition to the stated permission conditions.

Character length in this exercise is counted by Unicode code points, not assumed to equal UTF-8 byte count. The 64 KiB total request limit is measured in bytes after decompression.

Malformed JSON or invalid schema returns 400; unsupported media type returns 415; exceeding size limit returns 413. Decompression and depth limits must be enforced before constructing unbounded resource structures.

Input must not be concatenated into query statements. Schema validation and query parameterization address different classes of issues; both are needed where appropriate.

### BL-OUTPUT-06 — Authorized Response Fields

Report responses contain only permitted fields: id, ownerId, title, description, amountMinor, currency, status, and appropriate business timestamps.

reviewNote is visible only to users holding APPROVER or AUDITOR within the tenant scope; users with only MEMBER do not receive that field.

Do not serialize entire storage objects directly and inadvertently return extra fields. Field-selection or relation-expansion parameters, if any, must be constrained by the same policy.

Pagination defaults to 20, maximum 100. Filtered results and total counts must reflect only the permitted scope; do not return the total across all tenants and only filter the list.

### BL-TRANSPORT-07 — Transport Channel and Data at Rest

Per the assumed profile, in-scope endpoints carrying data use TLS 1.3, verifying the correct destination and configured trusted source; reject connections that fail to meet the profile.

Do not continue sending plaintext data when the protected connection fails. An HTTP redirect does not prove that a prior request containing credentials was not exposed.

Databases, file stores, temporary areas, and backups have encryption enabled. The configuration dossier must specify keys, identities used, administrative permissions, and evidence for each storage location.

When a required key is unavailable, the system does not fall back to writing plaintext to complete the task.

**Verification:** profile-compliant handshake, wrong destination, key failures, per-store configuration, and access with an identity lacking key-usage permissions.

### BL-BROWSER-08 — Browser Client Profile

CORS is granted only to origin https://portal.example.test with methods and headers in the API catalog, including required headers such as Authorization, Content-Type, and Idempotency-Key.

This profile does not allow automatic cookies as authentication credentials and does not enable cookie-based credentials over CORS.

Other origins do not receive an allowing CORS policy. That does not replace authentication and authorization checks for clients calling the API directly.

If cookie-based authentication is added later, cookie requirements and appropriate anti-CSRF protections must be evaluated before considering the new scope covered by the baseline.

## 8. Reference Baseline: State, Resources, and Exports

### BL-STATE-09 — State Transitions and Idempotency

Cataloged POST endpoints must include Idempotency-Key per the exercise API contract. Missing or malformed keys return 400.

Keys are partitioned by subject, tenant, method, and target operation; bound to normalized request content according to defined rules.

Within 24 hours:

- Same key, same content, and same scope return the recorded logical result without executing the action again.
- Same key with different content returns 409.
- Keys belonging to different subjects or tenants cannot read each other's results.
- Retried requests must still pass current authentication and permission checks before returning the result.

For new requests, state transitions and recording the idempotency result must be consistent. Two competing approval requests must not produce two valid approvals.

When returning a valid repeated result, do not re-evaluate state-transition preconditions as a new transaction. For example, a successful submit may be replayed even though the current state is SUBMITTED; this does not allow a user who just lost permissions to re-read an out-of-scope result.

**Verification:** replaying the same key, different payload, different subject, crashes around commit, and two concurrent requests.

### BL-LIMIT-10 — Load Limits per Subject and Tenant

Enforce a limit of 60 requests in a 60-second sliding window per subject and tenant across in-scope enforcement points.

The window at time t counts requests with timestamps greater than t − 60 and not greater than t. Requests exceeding the limit return 429; blocked business actions are not executed.

Export creation quota counts newly accepted jobs: maximum 3 in 300 seconds per subject and tenant. Idempotent repeated requests do not create new jobs, but still consume request resources and are subject to API rate limits.

Maximum 2 running exports per tenant; subsequent jobs may wait in a bounded queue defined for the test environment. When capacity is exhausted, do not report accepting work that the system has not durably recorded.

Do not trust arbitrary client-sent headers to alter rate-limit keys. Pagination, depth, and request size must still be controlled separately.

The above limits apply to authenticated subjects. Unauthenticated traffic protection and gateway-wide load limits must be defined in a separate ingress profile when applying this exercise to a real system.

### BL-EXPORT-11 — Dynamic Permissions, Files, and Lifecycle

Only AUDITOR creates exports within their tenant. Data scope must be built from permissions and validated filters, not from an arbitrary client-supplied query string.

Worker messages must bind the initiator, tenant, exportId, and confirmed scope. Do not use raw session tokens as data stored in the queue.

The worker verifies required permission status before publishing results. Job-status and file-download paths verify current permissions and that the requester is the job creator.

The file store is not public. Download links must not bypass the control layer. When permissions are revoked, apply the 60-second limit to new issuance decisions within scope.

Let tf be the export completion time:

- Before tf plus 24 hours, files are served only if all permission conditions remain valid.
- At tf plus 24 hours, stop granting new downloads.
- Before or at tf plus 25 hours, complete deletion of in-scope files and temporary areas as agreed.
- File cleanup must not delete source reports or another tenant's files.

Export files in the exercise must not be routed into an out-of-catalog backup path and remain past retention. If a real architecture adds copies, scope and deletion mechanisms must be updated.

### BL-ERROR-12 — Contracted Errors Without Data Exposure

| Code | Usage in the exercise |
| --- | --- |
| 400 | Malformed JSON or schema; missing required key |
| 401 | Missing or invalid authentication credentials |
| 403 | Authenticated but not permitted to perform the action in scope |
| 404 | Object does not exist or belongs to another tenant per policy |
| 405 | Method not supported on the corresponding route |
| 409 | Invalid state or idempotency key conflict |
| 410 | Subject has access to the job but the file has expired |
| 413 | Exceeds size limit |
| 415 | Unsupported media type |
| 429 | Exceeds applicable rate/quota limit |
| 503 | Required dependency unavailable and insufficient basis to proceed |
| 500 | Internal error outside specific contract cases |

Error responses contain a business code and correlation ID, without stack traces, connection strings, tokens, query statements, or out-of-scope object data.

Error 410 is returned only after identity and scope checks; users outside the tenant cannot use it to infer whether an export exists. Before a file is ready, an authorized user receives the 409 contract response for an incomplete state.

GET must not be used to create or transition business state. Method tests must use appropriate authentication conditions so login errors are not confused with method errors.

## 9. Reference Baseline: Audit, Detection, and Recovery

### BL-AUDIT-13 — Security Evidence

Record authentication outcomes from integrated sources, report create/update operations, submit, approve, access denials, export creation and completion, and file-download decisions.

Events contain at minimum a stable eventId, timestamp, source, subject when identified, relevant tenant, action, object, outcome, and correlationId.

For critical state-transition operations, business state and pending audit records must be durably persisted consistently before reporting success.

Do not log tokens, secrets, or full report payloads. Log injection must not forge an event or overwrite trusted subjects.

Maintain queryability before reaching 30 days; complete deletion within 35 days across in-scope storage locations, unless a valid exception applies. Application operators do not inherently have permission to delete the audit store.

**Verification:** success, rollback, denial, crash, replay, sensitive canary data, access permissions, and retention policy.

### BL-DETECT-14 — Detection and Notification

The audit source must recognize object-read denials under the contract, including 404s applied to non-existent or out-of-scope objects. Generating this signal does not require disclosing the real tenant of an out-of-scope object.

When the same subject triggers at least 5 such denials in a 60-second window, generate an alert for the security role authorized to view the evidence scope. Subject identification must be consistent by issuer and subject, not based solely on a display name.

The test notification target must receive it within at most 120 seconds from the qualifying event. Duplicate deliveries must not inflate logical counts.

The exercise adds an assumed monitoring decision: the source emits a heartbeat every 30 seconds; if no valid heartbeat is received for 120 seconds, a degradation alert must be delivered to the monitoring target within at most the next 60 seconds.

Threshold alerts are triage inputs, not automatic proof of intrusion. A blinded source likewise does not mean no incident occurred.

### BL-RECOVERY-15 — Recovery in a Secure State

In the agreed scenario, maximum RTO is 2 hours and maximum RPO is 15 minutes.

RTO starts at the simulated incident. It ends when verification transactions succeed, data is consistent, and required authentication, authorization, key, and audit controls meet criteria.

Before reopening business access:

- Reconcile permissions and revocation status against the authoritative source.
- Do not revive old sessions or permissions merely because a backup copy contains that state.
- Restore or connect required keys according to permissions.
- Ensure expired files do not regain download availability outside policy.
- Check outbox, idempotency, and in-flight jobs so actions are not duplicated.

RPO must be reconciled via data and transaction state, not merely backup file timestamps.

### BL-CONFIG-16 — Configuration and Secrets

Connection secrets, keys, and service credentials are managed in approved locations with proper authorization and rotation mechanisms; never placed in responses, logs, export files, or public artifacts.

Disable debug endpoints and diagnostic configurations not in release scope. Public health endpoints, if any, return minimal status only; internal information and sensitive metrics have access controls.

Baseline versions, transport configurations, schemas, permission policies, and monitoring configurations must be traceable to the deployment build. Do not use a single "latest config" link as the sole basis for historical results.

## 10. Writing a Complete Requirement for Comparison

The BL items in the exercise are considered components of the illustrative baseline **BL-REST-DEMO, version 1**. An item can be expanded into a dossier entry as follows:

```yaml
baselineId: BL-REST-DEMO
baselineVersion: 1
requirementId: BL-AUTHZ-03
requirementVersion: 1
sourceRisks:
  - R-02
scope:
  resources:
    - reports
    - report-exports
  enforcementPoints:
    - api
    - export-worker
    - file-delivery
statement: >
  Permit operations only on objects within the tenant and scope
  granted to the authenticated subject at the enforcement point.
deniedObjectPolicy: NOT_FOUND
trustedTenantSource: authenticated-context
clientWritableTenant: false
acceptance:
  - Real objects of tenant B cannot be accessed by subject A without permission
  - Responses do not disclose B's data or data retrieval paths
  - No out-of-scope business changes occur
  - Appropriate denial events are recorded without exposing secrets
ownerRole: application-security-owner
reviewState: DRAFT_FOR_EXERCISE
```

The status above describes a hypothetical requirement dossier. It does not state that the application has been implemented, verified, or approved for release.

Do not write just one line saying "tenantId must match". You must know where tenantId comes from, on which paths it is enforced, whether the object exists, and whether the business effect is genuinely prevented.

## 11. Risk, Requirement, and Enforcement Point Matrix

| Risk | Primary requirements | Enforcement points | Expected evidence |
| --- | --- | --- | --- |
| R-01 | BL-AUTHN-01, BL-AUTHN-02 | API, permission source, worker, download path | Token, revocation, and dependency-failure tests |
| R-02 | BL-AUTHZ-03, BL-OUTPUT-06 | Object queries, lists, file download | Cross-tenant and response-field tests |
| R-03 | BL-AUTHZ-04, BL-STATE-09 | Business service and state transactions | Self-approval, role-escalation, and concurrency tests |
| R-04 | BL-INPUT-05 | Request ingress and field mapping | Forbidden-field, type, and boundary tests |
| R-05 | BL-INPUT-05, BL-LIMIT-10 | Ingress gateway, API, queue | Size, pagination, quota, and load tests |
| R-06 | BL-STATE-09 | Transactions and idempotency store | Retry, conflict, and crash tests |
| R-07 | BL-AUTHN-02, BL-EXPORT-11 | Worker, permission state, file store | Permission-change and stale-link tests |
| R-08 | BL-OUTPUT-06, BL-TRANSPORT-07, BL-ERROR-12, BL-AUDIT-13 | API, stores, logs, and errors | Output schema, configuration, and canary tests |
| R-09 | BL-AUDIT-13, BL-DETECT-14 | Outbox, pipeline, rules, notifications | Event-set reconciliation and deadline tests |
| R-10 | BL-RECOVERY-15, BL-CONFIG-16 | Backup, recovery, permission source, and keys | Drills, data, and post-recovery controls |

BL-BROWSER-08 supports browser client profile controls and must be tested separately within scope; do not use it as a substitute for controls in the table.

The matrix is an index. It does not replace requirement content or verification results. Every link must trace to the exact version and artifact.

## 12. Minimum Test Case Suite

| ID | Scenario | Result to verify |
| --- | --- | --- |
| TC-01 | Valid, invalid, expired, or wrong-audience token | Identity established only when conditions hold |
| TC-02 | Permission revocation while keeping old session or context | API, worker, and new downloads do not exceed the 60-second limit |
| TC-03 | MEMBER of A uses a real id belonging to B | 404 per policy, no out-of-scope data or side effects |
| TC-04 | MEMBER edits own SUBMITTED report | No edit; 409 per state |
| TC-05 | MEMBER calls approve directly | No approval; 403 when object conditions match |
| TC-06 | User with both MEMBER and APPROVER self-approves | Still rejected |
| TC-07 | Sending tenantId, ownerId, status, or reviewNote on create or PATCH | 400, no unauthorized field writes |
| TC-08 | User with only MEMBER reads reviewNote | Field is not returned |
| TC-09 | Request at and above 64 KiB; pagination 100 and 101 | Boundaries and error contract enforced accurately |
| TC-10 | 61st request within active window | 429, blocked action not executed |
| TC-11 | Replaying same idempotency key, different payload, or different subject | No duplication, proper conflict or partitioning |
| TC-12 | Two concurrent approve requests | At most one valid state transition |
| TC-13 | Export queued but initiator loses permissions | Do not publish or serve data against policy |
| TC-14 | File at 24-hour mark and physical data at 25-hour limit | Downloads stop on time, deletion matches scope |
| TC-15 | Failures before and after commit, duplicate audit delivery | No false outcome assertions, no lost committed events |
| TC-16 | Reaching 5 denials in window, duplicate events, source loses heartbeat | Alerts and degradation signals under right conditions and deadlines |
| TC-17 | Recovery from backup | Meets RTO, RPO, consistency, and current permissions |
| TC-18 | Different client origin, direct calls, and debug config | CORS matches profile, API still checks permissions, no config leakage |

### Detailed Example: Cross-Tenant

**Preconditions:** User A has valid permissions in tenant A; object B exists; not rate-limited; API and observability systems are ready.

**Steps:**

1. Confirm A's valid read flow.
2. Call GET /v1/reports/{idB} with A's identity.
3. Collect response and correlation ID.
4. Verify no data or useful reference to B is returned.
5. Test related mutation paths with appropriate fixtures.
6. Reconcile audit logs and data state.

**Oracle:** 404 matching contract; no unauthorized data or changes; event records subject and allowed context without disclosing B's content.

Merely seeing 404 is insufficient if the API still creates an export or mutates data in another step.

### Keeping Other Conditions Valid

To test file expiration after 24 hours, use a fresh, valid token with active permissions. An old token with a 900-second maximum lifetime will cause the test to fail at authentication before reaching the file condition.

To test 64 KiB, use schema-valid JSON padded with valid whitespace to reach the size, rather than making description exceed 2,000 characters and being unsure which condition blocked it.

Depth limits are verified at the appropriate ingress layer. Because the exercise's business schema is fairly flat, a deeply nested payload may also fail schema validation; observe enough to confirm the resource-limiting mechanism rather than looking only at a 400 code.

For time boundaries, state the clock, skew, and decision point clearly. A maximum revocation window does not mean access must continue to be allowed right up to the limit.

## 13. Submission Evaluation Criteria

The following illustrative rubric may be used:

| Category | Points |
| --- | --- |
| Clear scope, architecture, and assumptions | 15 |
| Risks linked to requirements | 15 |
| Specific, measurable requirements with failure behavior | 25 |
| Accurate permission, state, and separation-of-duties matrix | 15 |
| Test cases and corresponding evidence | 20 |
| Operations, change management, and ownership | 10 |
| Total | 100 |

Scores support learning feedback. They do not permit overlooking critical gaps such as missing tenant checks or failing to prevent self-approval.

### Signs of an Insufficient Requirement

- Listing only technology names without behavior.
- Unclear metrics or units.
- Unclear whether enforcement occurs at the API, worker, or download path.
- Having positive tests without negative/prohibition tests.
- Failing to handle identity-source or key failures.
- Relying on the UI to protect the API.
- Having thresholds without knowing their source and approver.
- Failing to identify evidence or ownership.

### Signs of a Thorough Submission

The submission recognizes cross-cutting relationships:

- Idempotency must not return data to a user who has lost permissions.
- CORS does not replace authorization.
- The worker needs current permissions at the point of serving results.
- Logs must not become a full copy of business data.
- Deleting an index does not prove deletion of the underlying data.
- Recovery must restore controls, not just the ability to return HTTP responses.

## 14. Approval, Baselines, and Change Management

Before using a baseline for real deployment, confirm its content and sources with appropriate roles: business, data, security, engineering, QA, and operations.

Approval applies to the exact requirement version. It does not mean the software has passed testing or the release is approved.

Keep separate:

```text
Requirements: which version is approved
Design: which approach is confirmed
Implementation: which build and configuration
Verification: pass or fail within which scope
Gaps: what remains, who handles it, by when
Release: separate decision per process
```

Changes must trigger impact analysis, for example:

- Adding a new role or permission to view a new field.
- Switching from bearer tokens to cookies.
- Adding an export channel or allowing direct downloads from file storage.
- Changing rate limits, token lifetimes, or revocation windows.
- Changing audit storage or backup mechanisms.
- Adding a client-writable attribute.
- Introducing more sensitive data into reports.

Do not keep the "approved baseline v1" label on silently modified content.

### Limitations to State in the Submission

The illustrative baseline focuses on the given endpoints and flows. Source report retention policies, role-provisioning workflows, protection of all unauthenticated traffic, and external notification obligations require separate scope and sources.

Do not apply the 30–35 day audit retention period to all other data. Do not use this exercise to claim the entire organization satisfies all data obligations.

In this practice exercise, state those dependencies and the owners who must confirm them when expanding scope. Missing facts are not a reason to fabricate a policy.

## 15. Extended Scenario for Self-Check

Suppose the product team wants to replace the controlled download path with a direct URL valid for 7 days.

Analyze:

1. Does the URL preserve checks for the export creator and current permissions?
2. Is 60-second revocation still achievable?
3. Does stopping file downloads at 24 hours still hold?
4. Can anyone receiving the URL forward it to others?
5. Can audit still log download decisions against the actual subject?
6. Which requirements, tests, and evidence must change?
7. Who has authority to approve the design and residual risk?

Do not simply change an expiration value in code and treat this as a minor change. It can alter authorization, data lifecycle, audit, and revocation commitments simultaneously.

A sound answer must point out conflicts with the current baseline, evaluate options for preserving controls, or submit a change with proper sources and authority. Do not treat user convenience as automatic grounds to weaken requirements.

## 16. Exercise Completion Checklist

The submission is ready for review when:

- Scope and out-of-scope items are clearly described.
- Data, roles, endpoints, and states share a single consistent interpretation.
- Risk IDs, requirement IDs, and bidirectional links exist.
- Each requirement has behavior, enforcement points, thresholds, and an oracle.
- The permission matrix covers tenant, object, action, and field levels.
- Schema, load limits, retries, idempotency, and concurrency are addressed.
- The worker and download path do not create bypasses.
- Audit, detection, notification, and recovery have planned evidence.
- Test cases isolate conditions properly and do not check status codes alone.
- Unconfirmed dependencies retain their proper status.
- The baseline has a version, owner, and change process.

A useful REST API baseline turns protection goals into decisions that builders and testers can execute consistently. The exercise is complete when readers know what must be built, what must be prevented, how to verify it, and within what scope the conclusion holds.
