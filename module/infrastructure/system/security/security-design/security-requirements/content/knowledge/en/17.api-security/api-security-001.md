# API security requirement

## 1. API security requirements are commitments about behavior

An API is the point where a principal requests the system to read data, change state, or consume resources. That principal may be a user through a web application, a mobile application, an internal service, or an integration partner. The interface does not determine the level of trust: a call from an internal network still requires an identity and permissions appropriate for the operation.

An **API security requirement** is a requirement that specifies what an API must allow, what it must deny, how it must protect data and resources, and what evidence it must produce to verify those decisions. A requirement needs to be tied to a specific operation and risk, rather than merely naming a technology.

For example:

> The API must use HTTPS and JWT.

This is only part of a design choice. A token may be valid, yet the token holder still must not read another organization's report. A clearer requirement is:

> When a member reads a report, the service must authenticate the identity, determine the permitted organization, and verify read permission for that report. Changing `reportId`, `projectId`, or client-sent headers must not expand the scope of returned data.

The latter requirement states the asset to protect, the conditions for allowance, and the behavior to test. It also helps assign responsibilities across the identity team, gateway, business service, and testing.

In the security requirements design module, the goal is not to apply the same set of configurations to every API. The goal is to turn a threat model into a contract with scope, owners, and acceptance evidence. A public API for viewing weather data differs from a payment approval API; both still need appropriate requirements for resources, integrity, and lifecycle management.

## 2. Identify the target before choosing controls

### 2.1. Start from the operation, not just the URL

An endpoint may have multiple execution paths: direct calls, batch calls, background job creation, or retrieving results from cache. A capability can also appear across multiple API versions. If you only inventory URLs shown in the latest documentation, older paths are easily missed.

An API inventory entry should contain:

| Information | Question to answer |
| --- | --- |
| Operation and version | What action is this, and which version does it belong to? |
| Owner | Which team is responsible for requirements and operations? |
| Calling principal | Which users, services, or partners are allowed to call it? |
| Data | Which fields are sensitive, and which organization or user do they belong to? |
| Impact | Read-only, data mutation, financial disbursement, or calling paid services? |
| Authentication mechanism | How is identity proved and verified? |
| Authorization policy | What are the function-level, object-level, and field-level permissions? |
| Dependencies | Which identity provider, database, queue, and external APIs are involved? |
| Lifecycle | Active, about to be retired, or administrative-only? |

The risk categories in the [OWASP API Security Top 10 2023 edition](https://api-security.owasp.org/editions/2023/en/0x11-t10/) can be used to review missing questions, including object-level authorization, property-level authorization, function-level authorization, resource consumption, and API inventory management. A risk list does not automatically become a set of acceptance criteria for a specific system.

### 2.2. Running scenario: Organization-scoped reporting API

Suppose a report management platform serves multiple organizations, called tenants. Each project belongs to exactly one tenant; each report belongs to one project. Within a tenant, there are business permissions:

- `REPORT_VIEWER`: read authorized reports.
- `REPORT_EDITOR`: create and edit draft reports within project scope.
- `REPORT_APPROVER`: approve submitted reports in assigned projects.
- `TENANT_ADMIN`: manage members of the tenant, not implicitly allowed to approve every report.

An illustrative set of operations:

```text
GET   /v1/projects/{projectId}/reports/{reportId}
PATCH /v1/projects/{projectId}/reports/{reportId}
POST  /v1/projects/{projectId}/reports/{reportId}/approvals
POST  /v1/projects/{projectId}/report-exports
GET   /v1/report-exports/{jobId}
```

The names, permissions, and limits in this lesson are choices for this scenario, not mandatory standards for every product. In particular, member administration and report approval are separated to illustrate that a role name containing "admin" does not automatically determine every permission.

Assets to protect include report content, tenant boundaries, approval state, report export cost, and decision history. A requirement that only says "users must log in" does not sufficiently cover those assets.

## 3. Write requirements in a verifiable structure

A sufficiently clear requirement typically includes these components:

```text
Requirement ID + applicable scope
Principal + operation + resource
Conditions that must be satisfied to allow
Behavior when conditions are missing or dependencies fail
Permitted data and side effects
Acceptance criteria + owner
```

An example that is not clear enough:

> The system must check user permissions when calling the API.

An example that can be turned into test cases:

> For the report read v1 API, the service must only return a report when the report's tenant matches the tenant established in the identity context and the principal has read permission on the project containing the report. Cases outside the permitted scope must not return content, sensitive fields, or information about another tenant.

It is not necessary to cram every control into one long sentence. You can split them into requirements for authentication, object authorization, and response content, and link them to the same operation.

| Illustrative ID | Mandatory outcome | How to observe |
| --- | --- | --- |
| API-ID-01 | Requests to private operations must carry a valid identity per the published profile | Missing credential, invalid credential, and valid credential |
| API-AZ-01 | Permissions must apply to the exact tenant, project, and report | Swap each identifier in the path and input data |
| API-AZ-02 | Only principals with approval permission may call the approval operation | Matrix of roles, scopes, and states |
| API-DATA-01 | Clients must not write fields managed by the service | Send extra `tenantId`, `ownerId`, `approvalStatus` |
| API-COST-01 | Report exports must not exceed published task and size limits | Boundary cases and concurrent call cases |
| API-AUD-01 | Sensitive decisions must have audit records with specified fields | Correlate request, outcome, and audit event |
| API-FAIL-01 | Failure to determine permissions must not turn into allowed access | Fault-inject dependency and observe side effects |

A requirement stating "fast", "secure", or "sufficient logs" still has unresolved decisions. Replace these with conditions and thresholds with units, or explicitly record the pending decision, responsible owner, and due date. Do not let an unagreed value appear as an approved standard.

## 4. Identity: How does the API know who is requesting what?

### 4.1. Distinguish users, applications, and services

A request may involve both a user and an application acting on the user's behalf. The API needs to know which principal the policy applies to. A service account for data synchronization should not be treated as a user with administrative permissions across the entire tenant.

Identity requirements need to specify:

- Supported principal types and which operations allow anonymous access.
- Trusted identity sources, verification mechanisms, and credential scope.
- How to determine the tenant or set of tenants in which the principal is allowed to operate.
- Credential lifetime, rotation, and behavior after account lock or permission revocation.
- Behavior when identity cannot be verified or authentication configuration fails.

Do not accept `X-User-Id`, `X-Tenant-Id`, or roles in the body as proof of identity just because those headers or fields have convenient names. If a gateway forwards authenticated context, there must be a trust boundary: the gateway strips client-sent values, protects the channel to the backend, and the backend only accepts context from an authorized source.

When a user can select one tenant among multiple tenants they belong to, the selected value is an input requiring membership verification. It does not automatically become a trusted tenant. It must be clearly stated where this context is established to avoid each endpoint interpreting it differently.

### 4.2. Specify a credential profile instead of just writing "use token"

If choosing a JWT access token, the requirement must specify the issuer, audience, allowed algorithms, token type, lifetime, and set of claims to validate according to the profile. Signature verification does not replace checking whether the token is intended for this API. An ID token meant for login must also not be accepted by default as an access token at every resource server. Issues regarding algorithm, issuer, and audience validation are discussed in [RFC 8725, JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).

If choosing an opaque token, the API needs a verification or lookup mechanism suited to that design. Do not enforce a JWT decode step for a credential that does not have JWT structure. For certificate authentication or workload identity mechanisms, the requirement needs to bind the technical identity to specific business permissions.

Credentials should not be placed in the query string because URLs can pass through browser history, access logs, and multiple intermediary layers. The transport channel must be protected and client-side secret storage defined; recommendations on HTTPS and credential handling are presented in the [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

### 4.3. When does a newly revoked permission take effect?

A requirement to "revoke permissions immediately" is insufficient if the service accepts cached tokens or cached authorization decisions. It is necessary to specify the observable revocation window, the scope of in-flight tasks, and how to handle inability to update state.

Example specification for the reporting scenario:

> After approval permission is revoked, all new approval decisions must reflect the revocation within the agreed maximum time limit. Caching mechanisms must not retain permissions beyond that time limit. Tasks that have entered the commit phase are handled according to published transaction and audit rules.

The specific number must match the risk and actual synchronization capability. Do not write a shorter time limit than the architecture can prove just to make the requirement look strict.

## 5. Authorization must cover functions, objects, and properties

### 5.1. Having permission to call a function does not guarantee permission on the object

Checking `REPORT_VIEWER` only answers part of the question. Someone with read permission in project P1 cannot automatically read a report in P2, even if both projects belong to the same tenant. You must fully specify:

```text
Which principal?
Which operation?
Which tenant?
Which project and report?
Which business state or relationship?
Which data fields may be read or modified?
```

An illustrative matrix for the business domain:

| Principal | Report in assigned project | Report outside assigned project | Report in another tenant | Approval |
| --- | --- | --- | --- | --- |
| Viewer | Read permitted set of fields | Deny | Deny | Deny |
| Editor | Read; edit permitted parts while still draft | Deny | Deny | Deny if lacking approver permission |
| Assigned approver | Read per granted scope | Deny | Deny | Allow when state and separation-of-duties rules are satisfied |
| Tenant admin | Per separately granted data permissions | Per separately granted data permissions | Deny | Not automatically allowed |
| Report export service account | Only dataset per service grant | Deny | Deny | Deny |

The matrix does not replace detailed policy, but it helps uncover cells without decisions. An empty cell should not be interpreted as allow. The principle of deny by default and per-request permission checks are explained in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 5.2. Unpredictable identifiers are not access control

UUIDs or random identifiers can make guessing harder, but users can still learn an identifier from a shared link, log, or message. The API must verify permissions even when the identifier is already known, not only when an attacker has to guess it.

For paths containing both `projectId` and `reportId`, the service must verify the relationship between the two objects. Do not check permission on project P1 and then read a report from P2 just because `reportId` exists. One implementation approach is to query the resource within the permitted tenant and project scope, then apply the remaining business policy.

Listing, search, statistics, and batch operations must also maintain the same scope. Blocking reading an individual report while letting a search endpoint return its name and content is still a data leak. For batch operations, the contract needs to choose clearly between rejecting the whole batch or partial processing; partial error results must also not disclose out-of-scope data.

### 5.3. Field-level read and write permissions

Suppose the report edit API only allows `title` and `description`. The client also sends:

```json
{
  "title": "Quarterly Report",
  "description": "Proposed content",
  "tenantId": "other-tenant",
  "ownerId": "other-user",
  "approvalStatus": "APPROVED"
}
```

In the illustrative contract, fields outside the allowlist must trigger a validation error and no update may be committed. If a product chooses to ignore unknown fields for compatibility reasons, this must be explicitly documented and proven that they are never bound to sensitive fields. Do not let behavior depend implicitly on mappers or ORM entities.

Responses must also be designed field by field. Just because the client does not display `internalRiskScore` does not mean that field is not sent over the network. The API needs an appropriate response model instead of serializing the entire storage object and relying on the UI to hide data.

## 6. Business state is part of the API requirement

A request with valid identity and permissions may still not be executed if the business state is inappropriate. For example, only a `SUBMITTED` report may be approved; the creator must not self-approve if separation of duties is required.

```text
DRAFT --submit--> SUBMITTED --approve--> APPROVED
                        |
                        +--reject--> REJECTED
```

The specification needs to define who may perform each state transition, which data may be changed, and which conditions must still hold at commit time. Do not let clients directly modify `approvalStatus` via the text update API to bypass the approval operation.

An illustrative requirement:

> The approval operation must only be committed when the principal has approval permission on the project, is not the report creator, the report is in `SUBMITTED` state, and the data version still matches the published concurrency condition. Two concurrent requests must not produce two state transitions or two equivalent business effects.

Checking state and then updating in two steps without concurrency protection may fail to meet the requirement. The design may use transactions, conditional updates, versioning, or other mechanisms, but must prove the property at the commit boundary. Permission checks may also depend on policy synchronization mechanisms; data atomicity does not by itself solve every concurrent permission revocation case.

For background tasks, the job creation request, worker execution, and result download request are separate checkpoints. It must be stated when permissions are re-evaluated, under which identity the job runs, and whether results may be downloaded after the requester loses permission. Protecting only the job creation endpoint is not enough to protect the final artifact.

## 7. Input and output data contracts

### 7.1. Validation must cover shape and semantics

Requirements should specify method, media type, schema, required fields, allowed values, and limits. For a JSON API, illustrative choices might be:

- Accept only `application/json` for operations with a body per the contract.
- Reject bodies exceeding the allowed size before expensive business processing.
- Limit string lengths, array element counts, and structure depth.
- Accept only writable fields; handle unknown fields according to the chosen policy.
- Reject duplicate keys if the contract requires a unique value and parsing layers might interpret them differently.
- Validate business relationships, such as the reporting period belonging to the project and the end date not preceding the start date.

Limits at the gateway and limits in the application need to be compatible. If the front layer accepts a request form that the back layer interprets differently, validation requirements must clarify the supported representation rather than letting the two layers guess.

Validation does not replace protection at the point where data is used. Data that passes schema validation still needs parameterized queries when querying the database, context-aware encoding when displayed, and destination controls when used to call URLs. Those requirements need to be linked to the exact usage step, rather than lumping everything into "filter dangerous characters."

### 7.2. Responses, caching, and pagination

The report read API must return the authorized set of fields and preserve tenant scope across caching. A cache keyed solely on `reportId` when permissions depend on tenant, principal, or field set can return the wrong data. The design needs to determine whether the cache can be shared, the key components, and invalidation conditions when permissions change.

For sensitive data in this scenario, the contract may choose to disallow storage in shared caches and set an appropriate cache policy at the HTTP boundary. This is a data- and infrastructure-specific decision; do not replace cache analysis with a header copied identically onto every endpoint.

Pagination needs to limit page size and preserve query scope. A cursor must not be treated as access permission. If a cursor carries tenant, filters, or data position, its integrity must be verified and matched against the current request's identity. Do not let swapping a cursor become a way to bypass tenant filtering conditions.

## 8. Resources, business abuse, and retries

### 8.1. Rate limits are not the only resource limit

A report export request might read millions of records or call paid services. Limiting the number of requests per minute does not by itself block an overly expensive request, a long-running task, or thousands of jobs already sitting in the queue.

An illustrative limit profile for the report export operation:

| Quantity | Example choice | What needs verification |
| --- | --- | --- |
| Post-decompression body | Max 64 KiB | Enforced where post-decompression content is actually read |
| Selected reports | Max 500 identifiers | Not expanded via nested fields or sub-batches |
| Unfinished jobs | Max 2 per tenant | Counts both queued and running jobs across all instances |
| Job creation rate | Max 5 accepted in a 60-second sliding window per tenant | Rejected requests do not create new jobs |
| Artifact | Max 20 MiB | Do not publish a truncated artifact when hitting the limit |

The numbers above serve as an example, not production configuration. They must be chosen based on business needs, capacity testing, cost, and consumer agreements. A sliding window also differs from a fixed per-minute counter; algorithm names and boundary behaviors need to be aligned if acceptance criteria depend on them.

For tenant-wide limits, scaling out more instances must not unintentionally multiply the quota. The specification must state whether the limit is global or per-instance and what margin of error is acceptable. IP-based limits can be added at the edge but do not replace principal or tenant quotas, because multiple users can share an IP and a principal can change IPs.

When applying `429 Too Many Requests`, the contract needs to describe how clients know when to retry. `Retry-After` can be used if the system can calculate an appropriate duration; do not assume every type of quota automatically has a time-based recovery point. Status code 429 and the use of this header are defined in [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html).

### 8.2. Restricting abuse of a legitimate flow

Authorized users can still invoke an operation too many times to exhaust resources or cause business harm. For example, resending approval requests, creating multiple exports, or triggering bulk notifications. The cost and impact of the entire flow must be determined, not just a single request.

Requirements may include per-tenant quotas, concurrency limits, budgets for external services, anti-automation conditions, or step-up confirmation for high-risk operations. Every control must tie to a real problem; do not force every public data read operation through the same workflow as a funds transfer.

### 8.3. Idempotency must have scope and lifetime

If a job creation API accepts an `Idempotency-Key`, the contract should specify:

- Which principal or client, tenant, and operation the key is bound to.
- How identical request content is identified and how a duplicate key with different content is handled.
- Retention time for results, in-progress state, and behavior after expiration.
- How two requests with the same key arriving concurrently or hitting two different instances are handled.
- Re-checking current permissions before returning a stored result.

For example, within the same tenant and operation, key K with the same content may return the previous job identifier; key K with different content is rejected with a published error code. Another tenant must not receive the first tenant's result even if sending the same string K.

Do not use idempotency as an unbounded "exactly once" promise. If a job calls an external service and the process stops before recording the result, appropriate coordination, reconciliation, or deduplication mechanisms are required. Requirements should describe business effects and recovery rather than just asking to add a header.

## 9. Boundaries between gateway, services, and external systems

### 9.1. The gateway does not know every business policy

The gateway can handle TLS, credential verification, request rate limiting, and ingress normalization. Business services typically know which project a report belongs to, who the creator is, and which states allow approval. Requirements must place verification responsibility where sufficient context exists.

```text
Client
  |
  v
Gateway: transport channel, credentials, edge limits
  |
  v
Service: tenant, object, data fields, business state
  |
  v
Data store / queue / partner API
```

Every layer is not required to repeat every step in the exact same way. What must be proven is that no path to the business function bypasses mandatory controls. If the backend is only called through the gateway, connections and caller authentication must be restricted accordingly. If the backend is also called directly by other services, those paths must also have clear identity and authorization policies.

### 9.2. Partner data must still be validated

Responses from partner APIs can violate schema, be oversized, be slow, or contain inappropriate URLs. Do not treat that data as trusted just because the connection uses TLS or the partner has a commercial contract.

Integration requirements need to state timeouts, response size limits, format validation, error code handling, retry counts, and behavior when the outcome is unknown. If the service fetches a client-provided URL, policies for allowed destinations, redirects, and network connections are needed; this is a separate outbound control requirement and must not be replaced by simple URL string validation.

### 9.3. CORS and CSRF must match client types

CORS controls certain cross-origin browser access behaviors; it does not grant business access permissions to all client types. A call from an HTTP tool or background service is not blocked just because its origin is absent from the CORS configuration.

If the API uses cookies that browsers automatically attach, requirements for state-changing operations need to address CSRF according to that authentication architecture. If using credentials in headers explicitly attached by the application, the threat model and protections differ; do not infer that all browser-side risks have vanished. Specify client types and credential transport mechanisms before choosing requirements.

## 10. Errors, auditing, and behavior when dependencies fail

### 10.1. Error codes are part of the contract

An illustrative choice for the reporting API:

| Case | Contract response |
| --- | --- |
| Missing or invalid credential | `401` and appropriate authentication challenge |
| Valid identity but lacking function permission | `403`, no side effects |
| Report not within permitted scope | `404` per existence-hiding policy |
| Request violates contract structure | `400`, stable error code for clients |
| Unsupported media type | `415` |
| Payload too large | `413` |
| Conflicting business state | `409` |
| Exceeds defined request rate limit | `429` per rate-limit policy |
| Cannot determine permission because mandatory dependency failed | Specified temporary service error; do not execute operation |

The semantics of 401, 403, and the option of using 404 to avoid disclosing resource existence are stated in [RFC 9110, Section 15.5 Client Error 4xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5). A 401 response needs `WWW-Authenticate` with the challenge applicable to the resource. Specific choices on validation codes and error structure still need alignment in the API contract.

If deciding to hide existence, error content, headers, and caching behavior must also align. Do not return `404` while writing "report belongs to tenant B" in the message. Also do not promise protection against all timing inference solely by changing status codes; if that is a requirement, separate modeling and measurement are needed.

An error body might contain only a stable code and correlation identifier:

```json
{
  "code": "REPORT_NOT_AVAILABLE",
  "message": "Cannot access the requested report.",
  "requestId": "req-example-001"
}
```

Do not return stack traces, queries, tokens, secrets, or internal configuration to the client. Public error codes and detailed audit reasons can differ depending on each party's access rights.

### 10.2. Auditing must prove what happened

For the approval operation, auditing needs to record who requested, which tenant, which operation, which resource, what decision, when, and the correlation identifier. Policy version, before/after state, and authentication source can be added as needed for traceability.

Illustrative event example:

```json
{
  "eventType": "REPORT_APPROVAL_DENIED",
  "actorId": "user-A",
  "tenantId": "tenant-A",
  "projectId": "project-A",
  "reportId": "report-A",
  "decision": "DENY",
  "reasonCode": "SELF_APPROVAL_NOT_ALLOWED",
  "requestId": "req-example-001"
}
```

In the example, the identifiers are dummy data; in a real product, logs must be classified and protected accordingly. Do not log full authorization headers or sensitive bodies. Audits also need read-access restrictions, tamper resistance, and an appropriate retention policy.

A requirement to "log every request" can create high costs or major data risks. Distinguish mandatory business audits, security events, and operational telemetry; specify which fields must not be sampled and which may be aggregated. If detecting resource enumeration or spikes in permission errors is a goal, describe alert conditions and destinations rather than just creating more log lines.

### 10.3. Fail-closed must come with recovery behavior

If mandatory permissions cannot be verified, the API must not automatically switch to allow. However, the requirement needs to also state what the client receives, whether retries are allowed, whether the system records the event, and whether data could be partially modified.

When auditing is unavailable, a separate decision is also required. For sensitive operations, the requirement might mandate writing an audit record or durable outbox within the same transaction before returning success. For non-mandatory telemetry, the design may choose different handling. Do not assume a single log-shipping timeout means halting the entire API, nor assume losing approval evidence is acceptable.

## 11. A complete requirement profile for the approval operation

The following YAML snippet illustrates how to document requirements, not a module configuration file or automated execution config:

```yaml
id: API-APPROVE-001
title: Only approve reports within granted scope
scope:
  method: POST
  path: /v1/projects/{projectId}/reports/{reportId}/approvals
asset:
  - tenant_isolation
  - approval_integrity
preconditions:
  - authenticated_subject_is_valid
  - active_tenant_context_is_verified
allow_when:
  - report_belongs_to_active_tenant
  - report_belongs_to_requested_project
  - subject_has_current_project_approval_permission
  - subject_is_not_report_creator
  - report_status_is_SUBMITTED
effect:
  - one_committed_transition_to_APPROVED
  - durable_audit_record_for_committed_transition
deny_effect:
  - no_report_state_change
  - no_approval_notification
  - no_disclosure_of_other_tenant_data
failure_policy:
  authorization_dependency_unavailable: no_approval_commit
verification:
  - cross_tenant_request
  - mismatched_project_and_report
  - wrong_function_permission
  - self_approval
  - invalid_report_state
  - concurrent_approval_requests
owner: report_service_team
```

This profile still needs to link to shared decisions on token profiles, permission update latency, error codes, auditing, and concurrency handling. Referencing a shared requirement helps avoid duplicating parameters that may change across every endpoint.

A requirement specification is only considered ready for implementation once those references have owners and finalized values. If a choice remains unclear, record it as an open issue rather than assuming implementations will make identical decisions across all services.

## 12. Acceptance plan: verify both allowed and denied cases

The cases below are a verification plan for the illustrative scenario, not test results from a deployed application.

| Case | Setup | Mandatory observed outcome |
| --- | --- | --- |
| Valid | Assigned approver, `SUBMITTED` report, not creator | One valid state transition and corresponding audit |
| Missing identity | No credential sent | No business execution; error per authentication profile |
| Wrong token audience | Token not intended for this API | Rejected before using business permissions |
| Cross-tenant | Tenant A principal uses tenant B's report | No tenant B data, no tenant B state transition |
| Mismatched project | Path project P1 but report belongs to P2 | Cannot use P1 permission to act on P2 report |
| Wrong function | Editor without approver permission | No approval despite being allowed to edit draft reports |
| Self-approval | Creator also holds approver role | Rejected per separation-of-duties rule |
| Writing forbidden field | PATCH including `approvalStatus` or `tenantId` | Error per contract; sensitive fields unchanged |
| Invalid state | Report is `DRAFT`, `APPROVED`, or `REJECTED` | No out-of-contract state transition |
| Concurrency | Two approval requests at the same time | No duplicate approval effects or notifications outside contract |
| Revoked permission | Change grant and call at specified time marks | Behavior matches permission update latency limit |
| Dependency failure | Unable to obtain reliable authorization decision | No fallback to allow; no partial update |
| Resource exceeded | Create job exceeding limit or send oversized payload | Rejected per contract; no extra work created beyond quota |
| Job and artifact | Another user or tenant uses `jobId` | Cannot read sensitive status or download unauthorized results |
| Cache | Two principals with different permitted field sets | No response reuse leaking out-of-scope fields |

### 12.1. A correct error code is not enough to prove safe denial

A `403` response might appear after data has already been updated or a notification already sent. Therefore, negative cases need to verify storage state, queues, external side effects, and responses, depending on the operation.

For approval requirements, evidence should cross-check report status, approval record count, notification events, and audit records. For read-only requirements, check responses and whether out-of-scope data surfaces via cache, total record counts, or metadata.

Positive cases are also necessary. A system that rejects every request can pass many negative cases yet fail functional requirements. The acceptance matrix must include authorized principals, unauthorized principals, and critical boundary conditions.

### 12.2. Testing across boundaries and versions

Cross-check the same requirement across every entry path that actually exists: public gateway, service integration, batch, and background tasks. Do not create new access permissions just for testing, but you must know which paths exist in the architecture that need coverage.

When v1 and v2 operate concurrently, each version must be linked to its own applicable policy and evidence. A patch on the new endpoint does not prove the old endpoint is protected. Deprecated documentation and routes need a decommissioning process rather than just being removed from the documentation page.

### 12.3. Distinguish metrics from coverage evidence

You can track the percentage of operations with owners, the percentage of requirements linked to acceptance cases, and the number of active endpoints without a security profile. These metrics aid progress tracking, but quality depends on how the inventory is defined.

"100% test pass" does not prove all resources and entry paths are tested if the inventory is incomplete. Therefore, maintain links from assets and risks to operations, requirements, execution design, and evidence. Any newly discovered entry path must update this traceability chain.

## 13. Integrating API requirements into the development lifecycle

Before implementation, the team needs to lock down scope, permission matrix, identity profile, schemas, limits, and error behavior. In design, identify enforcement points at the gateway, service, data layer, and background workers; avoid leaving an important requirement purely in documentation with no responsible component.

When changing an API, assess security impact even when the change is called "just adding a field." A new field can leak data, create mass assignment exposure, or alter query cost. Adding search filters, export modes, or nested relationships can also open another object access path.

In operations, manage versions, credentials, permissions, quotas, alerts, and API retirement. Any temporary exception needs justification, scope, owner, expiration date, and compensating controls; do not turn skipping a check on one endpoint into the new default for the entire service.

A concise traceability chain for this scenario is:

```text
Asset: tenant data and approval integrity
    -> Threats: ID manipulation, permission misuse, state bypass, export abuse
    -> Requirements: identity + object scope + fields + workflow + limits
    -> Design: controls at the right boundaries and protection at commit
    -> Verification: positive/negative matrix, concurrency, dependency faults, side effects
    -> Operations: auditing, alerting, permission updates, version management
```

API security requirements are valuable when implementers know where to enforce, testers know what to observe, and operators know what the system must do when conditions change. Valid identity, proper resource permissions, scoped data, and clear recovery behavior must together form the contract of each API operation.
