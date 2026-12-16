# Designing Security Scenarios from Threats and Trust Boundaries

Within **VALIDATION_TESTING_TEST_DESIGN**, security testing must start from how the system handles data, identities, and permissions across trust boundaries. An endpoint may behave properly on normal requests yet still expose data, accept unauthorized changes, or trigger side effects when inputs come from an untrusted party. Designing tests solely from functional checklists easily misses paths an attacker or compromised component can exploit.

A security test scenario describes an asset to protect, a threat actor or threat condition, a path through the system, a control point, and an expected outcome. A trust boundary is where data, identity, or control passes from a zone of one trust level to another. Every boundary crossing requires explicit assumptions and controls: authentication, authorization, input validation, signature verification, resource limits, encryption, or audit logging.

Threat-driven test design turns risks into concrete cases with inputs, conditions, actions, and expected results. Tests must demonstrate both permitted behavior and denied behavior, while verifying no unintended data leaks or side effects occur.

After this lesson, learners can:

- Identify assets, actors, attack surfaces, and trust boundaries.
- Draw data flows and mark where data or privileges cross boundaries.
- Convert threats into executable, observable test scenarios.
- Use STRIDE or equivalent classifications to uncover threat categories.
- Specify security controls and expected results for each scenario.
- Design tests for authentication, authorization, data integrity, secrets, auditing, and availability.
- Validate inputs from users, webhooks, files, queues, and external services.
- Prioritize scenarios by impact, likelihood, and exposure.
- Create a traceability matrix from assets and threats to requirements, tests, and evidence.

## 1. Starting from Assets and Impacts to Prevent

Not every endpoint or piece of data carries the same risk. Before writing tests, identify what the system must protect and the consequences if an asset is disclosed, modified, lost, or unavailable.

### Common Asset Groups

- Personal data, customer profiles, and identifying information.
- Financial data, transactions, balances, and invoices.
- Credentials, tokens, API keys, and configuration secrets.
- Proprietary business data, reports, and internal documents.
- Administrative privileges, tenant configurations, and access policies.
- Uploaded files, backups, logs, and telemetry data.
- Service continuity and transaction processing capability.

### Impact Assessment

Consider at least three dimensions:

| Dimension | Question | Example |
|---|---|---|
| Confidentiality | Who can read the data? | Exposure of customer profiles or tokens |
| Integrity | Who can alter the data? | Tampering with amounts, owners, or statuses |
| Availability | Can the system keep serving? | Excessive resource consumption |

Some systems also require examining authenticity, traceability, and accountability. For example, a financial approval system must know who approved an action and whether that evidence can be re-verified.

### Data Classification

Specify:

- Public data.
- Internal data.
- Confidential data.
- Personal or sensitive data.
- Authentication secrets or cryptographic keys.

This classification shapes expected results. An endpoint may return a partial profile to support staff while masking sensitive fields; tests must verify the exact visibility level.

## 2. Identifying Actors and Their Capabilities

An actor is any entity that can interact with the system. Do not view only end users as actors; service accounts, partners, workers, and internal components can also send data or requests.

### Types of Actors

- Unauthenticated users.
- Authenticated users with standard roles.
- Administrators within a defined scope.
- Users belonging to another tenant.
- External partners or providers.
- Service accounts or workload identities.
- Queue or background task workers.
- Privileged internal components.
- Actors holding valid privileges who attempt to use them beyond intended purpose.

### Describing Capabilities and Limits

For each actor, document:

- Identity or authentication method.
- Assigned roles and permissions.
- In-scope resources.
- Accessible channels.
- Inputs they can submit.
- Rate or volume of actions they can perform.
- Secrets or information the actor may legitimately know.

Do not assume an actor has full privileges merely because they have internal network access. Trust boundaries must rely on identity, authentication, and actual policy.

### Actor Examples

| Actor | Legitimate Capabilities | Risks to Test |
|---|---|---|
| CUSTOMER | Read and edit parts of own profile | Accessing another user's profile |
| SUPPORT | View limited case-related data | Viewing out-of-scope sensitive fields |
| ORG_ADMIN | Manage users within the organization | Modifying users of another tenant |
| PARTNER_API | Send signed callbacks | Forged or replayed callbacks |
| BACKGROUND_WORKER | Process assigned messages | Malicious or cross-tenant messages |

## 3. Mapping Data Flows and Trust Boundaries

A data flow shows where data originates, which components it traverses, where it is stored, and where it is sent. Trust boundaries typically lie between client and server, between tenants, between internal services and partners, or between the application and storage layers.

### Elements to Represent

- External entities: users, partners, providers.
- Processes: APIs, services, workers, parsers, or schedulers.
- Data stores: databases, caches, object storage, queues.
- Data flows: requests, responses, events, files, or credentials.
- Trust boundaries: places where trust zones or control change.

### File Upload Flow Example

~~~text
Browser / User
    |
    | file + metadata
    v
[Trust boundary: public API]
    |
    v
Upload API -> Validation -> Object Storage
                    |
                    v
                Scan Worker
                    |
                    v
              Document Service
                    |
                    v
              Internal Database
~~~

Questions to raise at each point:

- Does the API authenticate the uploader?
- Does the user have permission to write to the target folder or tenant?
- Is metadata verified independently of the filename?
- Does the worker verify the file source and status before processing?
- Is the file treated as trusted before scanning completes?
- Does Document Service enforce permissions before returning content?

### Trust Boundaries Are Not Only Network Boundaries

Trust boundaries can appear:

- When data travels from the browser to the backend.
- When a service consumes a message from a queue.
- When one service calls another using a service identity.
- When a user switches tenants or workspaces.
- When data is read from a cache or search index.
- When a file moves from a quarantine zone to a verified zone.
- When user privileges are translated into worker privileges.

An internal service can still receive untrusted data from upstream. Network placement alone does not make data safe.

## 4. Defining Trust Assumptions at Each Boundary

Every boundary requires explicit assumptions. Security tests verify whether those assumptions are enforced.

### Questions for Each Boundary

- How is the sender's identity verified?
- Which side enforces authorization?
- Where are data types, sizes, and semantics validated?
- How are signatures, tokens, or certificates verified?
- Can requests or messages be replayed?
- Are rate, size, and concurrency limits enforced?
- How is sensitive data encrypted or masked?
- How are errors logged without leaking secrets?
- How does the receiver handle invalid data?

### Trust Boundary Table

| Boundary | Data Crossing | Assumptions to Test |
|---|---|---|
| Browser → API | Requests, tokens, files | Authentication, authorization, validation |
| Partner → Webhook | Callbacks, signatures, event IDs | Signatures, freshness, replay protection |
| API → Database | Queries and mutations | Parameterization, tenant scope, transactions |
| Queue → Worker | Messages and metadata | Producer identity, schema, authorization |
| Service A → Service B | Service tokens, payloads | Workload identity, audience, and permissions |
| Quarantine → Document Store | Processed files | Scan outcome, file type, and allowed status |

### Do Not Trust Data Simply Because It Comes from an Internal Service

A worker may consume messages produced by another system, yet the payload still requires validation. If a message carries `tenantId`, `actorId`, or `resourceId`, the consumer must verify those values align with trusted privileges and context.

## 5. Using STRIDE to Identify Threats

STRIDE classifies threats into six categories. It helps teams systematically ask probing questions when reviewing a component or data flow.

| Category | Meaning | Testing Question |
|---|---|---|
| Spoofing | Impersonating an identity | Does the system accept forged identities or tokens? |
| Tampering | Unauthorized data modification | Can data or messages be altered undetected? |
| Repudiation | Denying an action occurred | Is there enough audit evidence to prove who acted? |
| Information Disclosure | Exposing information | Do responses, logs, or files leak out-of-scope data? |
| Denial of Service | Disrupting availability | Can an input or actor exhaust resources excessively? |
| Elevation of Privilege | Gaining higher privileges | Can an actor perform actions beyond granted permissions? |

### Spoofing

Test scenarios:

- Expired tokens or invalid signatures are rejected.
- Tokens with wrong audience or issuer are rejected.
- Service accounts cannot impersonate other services.
- Unsigned or improperly signed webhooks produce no data changes.

Expected: no forged identity is established, no side effects occur, and security events are recorded per policy.

### Tampering

Test scenarios:

- Modifying `tenantId` or `ownerId` in requests.
- Altering server-managed status fields.
- Modifying payloads after signing.
- Sending messages with invalid schemas or versions.
- Altering files after checksum or scan recording.

Expected: data is rejected or discrepancies are detected; no unauthorized updates occur.

### Repudiation

Test scenarios:

- Sensitive actions include actor ID and correlation ID.
- Permission changes generate audit records.
- Approval events record the actor and timestamp.
- Audit logs cannot be modified or deleted by regular users.

Expected: sufficient evidence exists to trace actions as required; never record the wrong actor or omit essential fields.

### Information Disclosure

Test scenarios:

- Users cannot read another tenant's data.
- Error responses do not return stack traces or secrets.
- Logs do not record tokens or credentials.
- Export files contain only in-scope records.
- Sensitive fields are masked by role.

Expected: only permitted data appears in responses, logs, and artifacts.

### Denial of Service

Test scenarios:

- Oversized payloads are rejected early.
- Repeated requests are throttled per policy.
- Resource-intensive tasks have deadlines and concurrency caps.
- Parsers enforce size and depth limits.
- Retries do not create infinite loops.

Expected: resources remain protected and the service continues handling valid traffic within defined limits.

### Elevation of Privilege

Test scenarios:

- Regular users call administrative APIs directly.
- Narrowly scoped service accounts attempt out-of-scope operations.
- Workers receive messages targeting other tenants or actors.
- Revoked permissions can no longer be used via old sessions per policy.

Expected: unauthorized actions are denied at the server boundary, not merely hidden in the UI.

## 6. Turning Threats into Security Test Scenarios

Conceptual threats must become executable tests with observable outcomes.

### Scenario Structure

A scenario should record:

1. Asset to protect.
2. Actor and capabilities.
3. Trust boundary crossed.
4. Assumed condition or weakness.
5. Action or input data.
6. Control that must trigger.
7. Expected result and forbidden side effects.
8. Evidence to collect.

### Example

**Threat:** a user in tenant A attempts to read an invoice belonging to tenant B.

| Field | Content |
|---|---|
| Asset | Invoice content and financial data |
| Actor | Authenticated CUSTOMER-A |
| Trust boundary | Browser/API and API/Database |
| Entry point | GET invoice by ID |
| Threat category | Information Disclosure, Elevation of Privilege |
| Control | Object-level authorization and tenant scope |
| Input | Invoice ID belonging to tenant B |
| Expected | Denied per API contract; no content leaked |
| Forbidden effect | No misattributed audit events, no data mutations |
| Evidence | Sanitized request, response, principal, tenant IDs, audit record |

### Distinguishing Threat, Vulnerability, and Test Case

- A threat describes what could cause harm.
- A vulnerability is a weakness that could allow a threat to materialize.
- A test case checks whether the system defends against that scenario.

You do not need to prove a vulnerability exists before writing a test. Tests can verify that preventive controls work properly.

## 7. Defining Security Requirements and Expected Results

Security tests need concrete expected results. "Safe" or "cannot be hacked" are not testable expectations.

### Control Categories

- Authentication: verifying identity.
- Authorization: verifying permissions on actions and resources.
- Input validation: verifying type, format, size, and data relationships.
- Integrity: verifying signatures, checksums, versions, or transactions.
- Confidentiality: encryption, masking, and read-scope restrictions.
- Auditability: recording actor, action, resource, time, and outcome.
- Availability: resource, rate, and concurrency limits.
- Recovery: safe error handling, rollback, retry, and recovery.

### Expected Results for a Denied Request

Do not check only the HTTP status code. Verify:

- Decision is DENY per policy.
- Response conforms to API contract.
- No sensitive content or fields are returned.
- No database mutations occur beyond permitted audit records.
- No business events or notifications are emitted.
- No state-changing downstream gateways are called.
- Audit/security events are recorded if policy requires.

### Expected Results for an Allowed Request

Verify:

- Identity and scope are verified.
- Only granted actions are executed.
- Only in-scope fields and resources are modified.
- Audit records capture accurate actor and resource details.
- Privileges are not escalated beyond the request.

### Evidence Must Match the Control

If the control is tenant isolation, evidence must show other tenants' data never appears. If the control is auditing, verify the record is written with mandatory fields. A standalone HTTP 403 does not prove all security requirements are met.

## 8. Testing Untrusted Data Crossing Boundaries

Data crossing boundaries must be validated before being used in queries, commands, templates, paths, or file processing.

### Request and API Inputs

Test:

- Missing required fields.
- Wrong types or enums.
- Out-of-range values.
- Fields clients are not allowed to modify.
- Out-of-scope resource references.
- Untrusted headers or claims.

Expected: validation and authorization occur server-side; invalid data causes no side effects.

### File Uploads

Test:

- Unsupported file types.
- Sizes exceeding limits.
- Metadata mismatching actual content.
- Truncated or corrupted files.
- Filenames with path segments or special characters.
- Unscanned files accessed as approved documents.

Expected: files are rejected, quarantined, or handled per policy; unverified content is neither executed nor distributed.

### Webhooks and Callbacks

Test:

- Missing or invalid signatures.
- Timestamps outside acceptance windows.
- Already-processed event IDs.
- Payloads belonging to another merchant or tenant.
- Out-of-order events.
- Bodies altered after signing.

Expected: only valid callbacks are processed; replays and invalid payloads produce no duplicate or out-of-scope effects.

### Message Queues

Test:

- Messages lacking valid producer identity.
- Unsupported schema versions.
- Mismatched tenant contexts.
- Duplicate message deliveries.
- Oversized payloads or missing fields.

Expected: consumers validate source and data, handle errors per retry/DLQ policy, and perform no unauthorized side effects.

## 9. Testing Authentication, Authorization, and Service Identity

Authentication and authorization are the most critical trust-boundary controls in many APIs.

### Authentication

Check:

- Missing, invalidly signed, or expired tokens.
- Incorrect issuer, audience, or scope.
- Revoked credentials.
- Old sessions after logout.
- Invalid refresh tokens.
- Untrusted service identities.

Expected: invalid identities are never established and no sensitive data is returned.

### Authorization

Check:

- Valid role accessing out-of-scope resources.
- Revoked permissions.
- Actions exceeding role privileges.
- Unauthorized reading/writing of sensitive fields.
- Users swapping resource IDs in path, query, or body.
- Service accounts using permissions beyond scope.

Expected: decisions are enforced server-side without relying on the client.

### Service-to-Service Trust

For inter-service calls, verify:

- Correct workload identity.
- Token has appropriate audience.
- Least-privilege scopes or permissions.
- Broadly privileged credentials are not shared unnecessarily.
- Receiving service still validates resource-level permissions.

Do not treat internal requests as implicitly trustworthy just because they originate from a private network.

## 10. Testing Secrets, Encryption, and Information Leakage

Secrets can leak through many channels beyond the primary response body.

### Places to Inspect

- Response bodies and headers.
- Application and gateway logs.
- Trace and span attributes.
- Error messages and stack traces.
- Export files and artifacts.
- Cache keys or cached values.
- URL queries and redirects.
- Message queues and dead-letter records.

### Data Controls

Tests can verify:

- Tokens or passwords do not appear in logs.
- Sensitive data is returned only to appropriate roles.
- Sensitive fields are masked when required.
- Transport uses policy-compliant protection configurations.
- Stored data is encrypted as required.
- Keys or secrets are not exposed via configuration endpoints.

### Do Not Verify Encryption Simply by Seeing Different Strings

An encrypted string looks different from plaintext yet may still use weak settings or flawed key management. Application-level tests should verify configurations and contract behavior; deep cryptographic, key-rotation, and infrastructure checks require appropriate testing layers.

### Error Handling

On failure, responses should give callers enough information to recover without exposing:

- Internal stack traces.
- Server file paths.
- Database queries or schemas.
- Tokens, secrets, or credentials.
- Other users' data.

## 11. Testing Integrity, Auditing, and Traceability

Integrity ensures data and actions cannot be modified without authorization. Auditing establishes who did what, on which resource, and when.

### Data Integrity

Test:

- Clients cannot modify server-managed fields.
- Payloads with bad signatures are rejected.
- Checksum mismatches are detected.
- Stale versions do not overwrite newer updates when optimistic locking is required.
- Transactional data commits or rolls back per rules.

### Audit Records

For sensitive operations, verify:

- Actor or service identity.
- Action.
- Resource ID and scope.
- Timestamp and timezone or UTC.
- Correlation/request ID.
- Outcome: allow, deny, success, or failure.
- Reason code if policy requires.

### Audits Must Not Become a Leak Channel

Logs must suffice for investigation without recording credentials or unnecessary sensitive payloads. Tests can check masking and audit read permissions.

### Repudiation and Evidence

When business rules require non-repudiation, specify evidence mechanisms such as protected audit logs, signatures, or multi-step approvals. Tests verify records cannot be altered by unauthorized actors and remain queryable per policy.

## 12. Testing Availability and Resource Limits

Even valid inputs can exhaust resources without limits. Availability testing must rely on specified thresholds.

### Limits to Consider

- Request rates.
- Concurrent requests.
- Payload sizes.
- File sizes and file counts.
- Nested structure depth.
- List item counts.
- Processing durations.
- Retry counts.
- Queue depth and worker concurrency.

### Test Scenarios

- Requests exceeding rate limits.
- Payloads exceeding maximum size.
- Multiple concurrent requests within bounds.
- Slow dependencies triggering retries.
- One tenant consuming resources past quota.
- Repeated poison messages growing queue backlogs.

Expected: the system enforces limits properly, responds per contract, shields other tenants from excessive impact, and recovers once load subsides.

### Do Not Turn Availability Tests into Uncontrolled Load Generation

Use approved environments, loads, and limits. Record request counts, durations, concurrency, and stop thresholds. The goal is verifying controls, not causing out-of-scope disruptions.

## 13. Practical Example: Partner Webhooks

Suppose the system receives payment callbacks from a partner. Callbacks contain event ID, transaction ID, amount, merchant ID, timestamp, and signature.

### Assets and Boundaries

- Asset: payment status and transaction data.
- Actor: payment partner.
- Boundary: Internet/partner → public webhook API.
- Data stores: payment database and event queue.
- Trust assumptions: valid signature, event belongs to a configured merchant, and not replayed.

### Test Scenarios

| Test ID | Input/Condition | Expected |
|---|---|---|
| TC-SEC-WH-01 | Valid signature, new event, matching merchant | Processed per payment contract |
| TC-SEC-WH-02 | Missing or invalid signature | Rejected; payment state unchanged |
| TC-SEC-WH-03 | Already-processed event ID | No duplicate side effects created |
| TC-SEC-WH-04 | Mismatched merchant ID | Rejected; transaction not updated |
| TC-SEC-WH-05 | Timestamp outside allowed window | Rejected or handled per policy |
| TC-SEC-WH-06 | Modified payload with old signature | Signature verification fails |
| TC-SEC-WH-07 | Valid callbacks arriving out of order | State machine handles per rules |

### Evidence to Retain

- Sanitized request.
- Signature verification result.
- Event ID and correlation ID.
- Merchant/transaction mapping.
- Timestamp and clock source.
- Payment state before/after.
- Emitted or blocked messages.
- Audit/security events.

Tests must verify both responses and database/event side effects. A webhook returning 401 while still updating payment status is a critical defect.

## 14. Practical Example: Document Upload and Processing

Suppose users upload documents, the system stores them in a quarantine area, scans them, and then moves them to readable document storage.

### Assets and Boundaries

- Asset: document content and metadata.
- Actor: authenticated user.
- Boundary 1: browser → upload API.
- Boundary 2: upload API → object storage.
- Boundary 3: queue → scan worker.
- Boundary 4: scan worker → document service.

### Test Scenarios

| Test ID | Scenario | Expected |
|---|---|---|
| TC-SEC-FILE-01 | User uploads valid file to own tenant | File enters quarantine and follows workflow |
| TC-SEC-FILE-02 | User uploads to another tenant's resource | Rejected; no object created |
| TC-SEC-FILE-03 | File exceeds size limit | Rejected before costly processing |
| TC-SEC-FILE-04 | Declared metadata mismatches actual content | Validation/scan detects; file not published |
| TC-SEC-FILE-05 | Worker receives message without valid context | Not processed or routed to error per policy |
| TC-SEC-FILE-06 | Unscanned file is accessed | Content is not returned |
| TC-SEC-FILE-07 | Another user guesses object ID | Object-level authorization denies access |

### Security Expectations

- Unverified files cannot be downloaded via public URLs.
- Object keys alone do not grant access control.
- Workers verify messages and file states.
- Files and metadata belong strictly to the authorized tenant.
- Logs do not expose content or unnecessary secrets.

## 15. Practical Example: Multi-Tenant Boundaries

Suppose a multi-tenant platform stores customer profiles, invoices, and export files. Each request carries a principal and tenant context.

### Scenario

- User A belongs to tenant A.
- User B belongs to tenant B.
- A has permission to read profiles in tenant A.
- A attempts to swap resource ID, tenant ID, or filters to access B's data.
- A initiates an export and tries using the download URL in another context.

### Expected

- Detail API denies tenant B resources.
- List API returns only tenant A data.
- Search, sort, pagination, and counts do not leak tenant B data.
- Updates cannot change owner or tenant.
- Exports contain no tenant B records.
- Download URLs enforce appropriate scope and expiration.
- Audits log actor A and the deny decision, never misrecording success.

### Evidence

- Sanitized principal and tenant context.
- Request path/query/body.
- Resource ownership.
- Response body and metadata.
- Database state before/after.
- Generated export file if any.
- Audit record and correlation ID.

## 16. Prioritizing Scenarios by Risk

Every combination cannot be tested. Prioritize by impact if exploited, likelihood, exposure, and detectability.

### Evaluation Approach

An internal scoring model can be used:

\[
Risk = Impact \times Likelihood \times Exposure
\]

This is a relative ranking method, not an exact probability. Teams must define scoring scales and priority thresholds.

### Priority Examples

| Scenario | Impact | Suggested Priority | Rationale |
|---|---|---|---|
| Reading another tenant's data | High | Very High | Cross-tenant data breach |
| Unauthorized payment state tampering | Very High | Very High | Financial impact |
| Logs containing tokens | High | High | Can expose credentials |
| Oversized file uploads | Medium/High | High | Resource and file handling impact |
| Error message revealing internal class name | Low/Medium | Per policy | Assess information value and exploitability |

### Factors That Increase Priority

- Public or partner-facing endpoints.
- Sensitive data or financial actions.
- Administrative privileges or broad service identities.
- Shared multi-tenant infrastructure.
- History of incidents or recent changes.
- Low detectability or difficult recovery upon failure.

### Do Not Prioritize Solely by Nominal Severity

An issue with modest single-event impact that can be repeated at scale or cross tenant boundaries may warrant higher priority. Record assumptions and ranking rationale for team review.

## 17. Designing Datasets and Environments for Security Tests

Security tests need data realistic enough to exercise policies without exposing real data.

### Synthetic Data

Create:

- Multiple users with distinct roles.
- At least two tenants when testing isolation.
- Resources with clear owners and scopes.
- Test tokens or credentials.
- Messages and webhooks with test signatures.
- Benign files representative of required types and sizes.

Never use production tokens or real personal data in routine test suites.

### Environment Isolation

- Use sandboxes or controlled test environments.
- Separate secrets and credentials per environment.
- Restrict network egress when testing file or URL inputs.
- Never trigger real emails, payments, or external notifications out of scope.
- Clean up data and artifacts after tests.

### Verifying Observability

Ensure tests can collect:

- Allow/deny decisions.
- Audit/security events.
- Data states.
- Side effects.
- Required metrics or logs.

If a test cannot observe the control under evaluation, add evidence collection at the appropriate boundary.

## 18. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only valid functional flows | Misses threats and abuse cases | Start from assets, actors, and trust boundaries |
| Treating all internal services as trusted | Skips message and service identity checks | Validate data at every boundary |
| Checking only HTTP status codes | Misses leaks or side effects | Inspect body, state, events, and audits |
| Not creating cross-tenant actors | Misses isolation defects | Use multi-user/multi-tenant fixtures |
| Testing only through the UI | APIs remain directly callable | Test server-side enforcement |
| Failing to classify data | Unclear masking expectations | Assign sensitivity/classification to assets |
| Listing threats without expected results | Cannot determine pass/fail | Specify controls, responses, and forbidden effects |
| Testing with unsanitized production data | Information exposure | Use synthetic or redacted data |
| Neglecting audits | Cannot investigate sensitive actions | Verify actor, action, resource, and outcome |
| Ignoring resource limits | Misses DoS or retry storms | Set size, rate, concurrency, and deadline thresholds |
| Running out-of-scope security tests | Risks impacting external systems | Use approved environments and boundaries |
| Not tracing threats to tests | Hard to prove coverage | Maintain an asset-threat-control-test matrix |

## 19. Security Scenario Template and Traceability Matrix

### Threat Record Template

| Field | Content |
|---|---|
| Threat ID | Threat identifier |
| Asset | Asset to protect |
| Actor | Subject and capabilities |
| Entry point | API, file, queue, webhook, or service call |
| Trust boundary | Boundary crossed |
| Threat category | STRIDE or equivalent group |
| Threat event | Threatening action or condition |
| Weakness assumption | Weakness to verify |
| Security control | Control expected to operate |
| Impact | Consequence if realized |
| Likelihood/exposure | Probability and exposure level |
| Evidence | Verification evidence |

### Security Test Case Template

~~~text
Test ID:
Threat ID:
Requirement / Security Control / Risk ID:
Scenario name:

Asset:
Actor:
- Identity:
- Role/permission:
- Tenant/scope:

Entry point:
Trust boundary:
Threat category:

Preconditions:
Initial state:
Input / request / event:
Action:
1.
2.

Expected security decision:
Expected response:
Expected data state:
Expected audit/security event:
Forbidden disclosure:
Forbidden side effects:
Resource limits:

Evidence:
Cleanup:
~~~

### Asset-Threat-Control-Test Matrix

| Asset | Threat | Boundary | Control | Test ID | Evidence |
|---|---|---|---|---|---|
| Payment state | Spoofing/Tampering | Partner → Webhook API | Signature, replay check, idempotency | TC-SEC-WH-02 | Signature result, payment state |
| Customer documents | Information Disclosure | API → Object Store | Tenant/object authorization | TC-SEC-FILE-07 | Response, owner/tenant, audit |
| Tenant records | Elevation of Privilege | Client → API | Server-side authorization | TC-SEC-TENANT-01 | Principal, resource scope, response |
| Audit records | Repudiation/Tampering | Service → Audit Store | Append-only access and audit policy | TC-SEC-AUDIT-01 | Audit record and access decision |
| API capacity | Denial of Service | Public client → API | Rate, size, and concurrency limits | TC-SEC-AVAIL-01 | Metrics, rejection, and recovery |

IDs are illustrative examples. In real projects, link to actual threat models, security requirements, risk registers, and test management systems.

## 20. Security Scenario Design Process

1. **Identify assets:** data, functions, identities, and resources to protect.
2. **Identify actors:** users, services, partners, and subjects with varying privileges.
3. **Map data flows:** requests, responses, events, files, and storage locations.
4. **Mark trust boundaries:** everywhere data or privileges cross into a different trust zone.
5. **List assumptions:** authentication, authorization, validation, signatures, limits, and auditing.
6. **Classify threats:** use STRIDE or an appropriate taxonomy.
7. **Write scenarios:** asset, actor, entry point, action, and conditions.
8. **Define expected results:** allow/deny, response, state, audit, and forbidden side effects.
9. **Prioritize:** based on impact, likelihood, exposure, and recoverability.
10. **Prepare environment:** synthetic data, test credentials, and scope boundaries.
11. **Collect evidence:** requests, responses, states, logs, traces, and audits.
12. **Trace:** link Threat ID, Control ID, Requirement ID, Risk ID, and Test ID.

## 21. Pre-Completion Checklist

- [ ] Assets and sensitivity levels are identified.
- [ ] Actors and each actor's capabilities are described.
- [ ] Data flows and trust boundaries are drawn or explicitly documented.
- [ ] Trust assumptions at every boundary are specified.
- [ ] Threats are classified using STRIDE or an equivalent method.
- [ ] Every threat has concrete security controls and expected results.
- [ ] Tests exist for both allowed and denied behaviors.
- [ ] Tests cover client, webhook, file, queue, and service inputs as applicable.
- [ ] Authentication and authorization are verified at server boundaries.
- [ ] Tenant/object/field scopes are tested where relevant.
- [ ] No sensitive data or unauthorized side effects occur on denial.
- [ ] Audits capture required actor, action, resource, time, and outcome.
- [ ] Rate, size, concurrency, and deadline limits are checked per policy.
- [ ] Fixtures and credentials use safe synthetic test data.
- [ ] Test environment and execution scope are controlled.
- [ ] Evidence is sufficient to prove controls operated properly.
- [ ] Threats, controls, requirements, risks, and tests are linked.

## Conclusion

Security scenarios gain value when rooted in assets, actors, data flows, and trust boundaries. STRIDE helps systematically surface threat categories; security requirements and expected results turn them into executable, observable, and traceable tests. By testing both valid requests and denied behaviors while verifying data, side effects, audits, and resource limits at every boundary, test suites address real risks rather than merely verifying standard functional paths.
