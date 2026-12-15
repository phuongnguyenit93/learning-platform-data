# PAM API authorization

## 1. Objectives and opening scenario

A deployment pipeline needs to restart the payment service on a production server. The operations team integrates the pipeline with PAM to create a short-lived administrative session. The pipeline authenticates successfully, receives an access token, and calls the PAM API.

If the API only checks "is the token valid" and executes the request, the pipeline might receive far more permissions than the task requires: opening sessions to other servers, retrieving administrative passwords, or approving its own requests. A valid token only proves an identity accepted by the system; it does not prove that identity is permitted to perform every operation.

**PAM API authorization** is the process of deciding whether an identity is permitted to perform a privileged action on a specific resource under specific conditions. The decision must be enforced at the API and execution components, independent of whether a UI displays a button.

In the privileged access control module, API authorization connects least-privilege policies with the actual operations of administrative accounts, service accounts, and automation. It determines who can request access, who can approve, which credentials are used, which sessions are opened, and what evidence must be retained.

After this lesson, learners will be able to:

- Distinguish API authentication from authorization for executing privileged operations.
- Design permissions by identity, action, resource, time, and conditions.
- Combine RBAC, ABAC, scopes, JIT, and JEA without conflating them.
- Prevent cross-tenant access, sensitive attribute tampering, and automation privilege abuse.
- Identify enforcement points, handle approvals, and issue short-lived privileges securely.
- Build negative tests and audit evidence for a PAM API.

The endpoints, permission names, and policy structures in this lesson are design examples, not mandatory protocols of a specific PAM product. When applying them to a real system, map them to the mechanisms supported by that platform.

## 2. Authentication does not replace authorization

### 2.1. Two different questions

Authentication answers: **Who is calling?**

Authorization answers: **What is this identity allowed to do, on which resource, under current circumstances?**

For example, PAM authenticates a workload named `deploy-payments-prod`. This identity might be allowed to create a request to restart the payment service, but not allowed to read the password of the `root` account.

| Component | Example questions to resolve |
| --- | --- |
| Authentication | Is the token valid for this API? Is the workload genuinely the party issued that identity? |
| Functional authorization | Does the workload have permission to call session creation or credential retrieval operations? |
| Object-level authorization | Does that permission apply to the requested target host and account? |
| Attribute-level authorization | Is the caller allowed to set duration, select a command profile, or view this data field? |
| Conditional authorization | Is the approval still valid? Is the maintenance window open? Has the JIT privilege expired? |

An API may authenticate very well yet still have object-level authorization flaws. For example, a user changes `request_id` in the URL and reads another team's request. Unpredictable identifiers help reduce enumeration, but do not replace authorization checks.

### 2.2. Three credential layers that must not be mixed

In PAM integrations, at least three types of access information typically exist:

1. **PAM caller authentication credential:** used to prove the identity of a user or workload.
2. **API access token or certificate:** verified by the PAM API before admitting the request.
3. **Target system privileged credential:** password, SSH key, certificate, or equivalent mechanism used to perform administrative operations.

Possessing the first or second type does not automatically permit receiving the third. A workload may be permitted to use a credential through a PAM proxy without ever receiving that credential's value.

Clearly distinguishing **permission to use a privilege** from **permission to view a secret** is an important step to reduce credential exposure in logs, environment variables, or pipeline artifacts.

## 3. Model of an authorization decision

An authorization request can be described by the tuple:

```text
subject + action + resource + context -> permit or deny
```

In PAM, obligations that must be fulfilled when the decision is `permit` should be added:

```text
permit + obligations
```

For example, allow opening a session only when the system can record the session and bind it to a valid approval. If recording is mandatory but the executor cannot satisfy it, the operation must not silently proceed.

### 3.1. Subject: the human or workload truly accountable

A subject can be:

- An administrator working interactively.
- A CI/CD workload deploying an application.
- An automated incident remediation tool.
- A credential lifecycle management service.
- An intermediary service performing operations on behalf of a user.

Subject information must come from trusted authentication results and system-managed data. Do not take the subject's role or tenant from the client-submitted request body.

If an application performs operations on behalf of a user, both the initiator and the acting service must be known. An intermediary service must not turn a low-privilege user's request into an operation wielding the service's full own privileges.

### 3.2. Action: describing privileged capability, not just HTTP method

`POST` is not a sufficiently clear permission. Under the same HTTP method, there may be operations to create requests, approve, open sessions, or terminate sessions.

Example permission catalog:

```text
request:create
request:read-own
request:read-team
request:approve
session:create
session:terminate-own
session:terminate-managed
credential:use-via-proxy
credential:retrieve
credential:rotate
policy:read
policy:manage
audit:read
```

Separating actions helps clearly answer: does an automated deployment pipeline truly need password retrieval permission? Typically, a job only needs a small set of actions scoped to specific resources.

Permissions must have consistent semantics across public APIs, internal APIs, and background jobs. Changing the request path must not alter privilege limits.

### 3.3. Resource: not just an identifier

A target resource can be a privileged account, system, secret, access request, administrative session, or audit record.

A session should be associated with enough information to make a decision:

```json
{
  "tenant_id": "tenant-a",
  "resource_id": "host-payments-prod-03",
  "account_id": "acct-payments-operator",
  "environment": "production",
  "owner_team": "payments-platform",
  "access_profile": "restart-payments-service"
}
```

Environment labels and owner teams must come from trusted system-managed data. If a client declares a production server as development to receive a lighter policy, the API must ignore or reject that claim.

Also check relationships between objects: does the chosen account belong to the target resource, is the approval for this resource, and does the session reside within the tenant under evaluation?

### 3.4. Context: conditions at decision time

Context typically includes:

- Current time and approved execution window.
- Associated request or change ticket.
- Approval status, approver, and approved limits.
- Current JIT entitlement or standing entitlement status.
- Verified workload identity, deployment environment, and caller origin.
- User step-up authentication conditions when required by policy.
- Risk posture and ability to satisfy monitoring obligations.

An IP address can be an additional signal, but is insufficient to identify a workload. Multiple workloads may share the same egress point. Similarly, the presence of a `ticket_id` field in the body does not mean the ticket exists, is approved, or matches the operation.

## 4. Combining RBAC, ABAC, and scopes

### 4.1. RBAC describes responsibilities

RBAC assigns permissions by role. For example:

| Role | Expected capability | Constraints to add |
| --- | --- | --- |
| Requester | Create and view own requests | Cannot self-approve requests |
| Approver | Approve requests within managed scope | Cannot approve outside team or owned resources |
| Automation operator | Use workload operational profiles | Cannot manage policies or arbitrarily read credentials |
| Credential operator | Execute credential lifecycle | Not permitted by default to read credential values |
| Auditor | Read evidence within assigned scope | Cannot open administrative sessions or modify evidence |

A role name alone is insufficient to guarantee least privilege. A system-wide `operator` role can still be overly broad. Roles must be bound to resource, tenant, and environment scopes.

### 4.2. ABAC enforces granular conditions

ABAC evaluates attributes of subject, action, resource, and context.

For example:

```text
Permit session:create when:
- subject is a registered deployment workload;
- subject and resource belong to the same tenant;
- workload is bound to team payments-platform;
- resource is in the payments production host group;
- profile is restart-payments-service;
- approval matches the request and is still valid;
- requested duration does not exceed the limit;
- session must traverse a monitored proxy.
```

ABAC avoids creating a new role for every combination of situations. In return, attributes must come from trusted sources and policies must be clear enough to test. A misassigned resource label can corrupt authorization results.

Permission to modify labels used for authorization is itself a sensitive permission. Someone who can change `owner_team` or `environment` can indirectly alter access rights without editing policies.

### 4.3. Scope is a constraint, not the entire decision

An access token may carry a scope such as `pam.session.create`. This scope indicates the category of API the token may call under the system's model. It does not prove by itself that the caller is authorized to open sessions to every host.

One design pattern is to permit only when all mandatory conditions hold:

```text
token is accepted for this API
AND token permits the category of action being called
AND subject holds a suitable active entitlement
AND resource lies within the granted scope
AND approval and context satisfy policy
AND enforcement obligations can be met
```

Not every platform expresses these layers under the same names. The core principle is never using a broad flag or scope to bypass object-level and contextual authorization.

Permissions embedded in a token can also lag behind current entitlement state. For sensitive operations, there must be a strategy to check current state or use appropriate lifetimes to limit revocation lag.

## 5. Permission matrix for a specific integration

Suppose the `deploy-payments-prod` integration only needs to restart the payment service using a predefined administrative profile.

| Action | Resource | Allowed? | Conditions |
| --- | --- | --- | --- |
| Create request | Payments production host group | Yes | Right workload and right profile |
| Read request | Integration's own requests | Yes | Same tenant |
| Approve request | Any | No | Approved by an independent principal per policy |
| Create session | Approved resource | Yes | Valid approval, duration within limits |
| Use credential via proxy | Account bound to profile | Yes | Do not return credential value to workload |
| Retrieve password | Any | No | Outside deployment needs |
| Modify policy | Any | No | Outside integration responsibilities |
| Read audit | Integration's own events | Limited | Only necessary fields and scope |
| Cross-tenant access | Any | No | No cross-tenant entitlement |

This matrix should be translated into evaluable tests and configurations. A vague description like "pipeline has deploy permissions" is too ambiguous to determine whether password retrieval, approval, or policy management was accidentally granted.

Do not share one service principal across multiple pipelines with different scopes if doing so prevents per-workload permission binding and tracing. If a shared intermediary service must be used, it must preserve request origin and enforce authorization per initiator.

## 6. Authorization flaws to block at the API

### 6.1. Accessing objects by changing IDs

A caller sends:

```http
GET /pam/v1/tenants/tenant-a/requests/req-101
```

Then replaces `req-101` with someone else's `req-202`. The API must load the object within a controlled scope and check read permission on that object.

Do not check only that the caller is logged in or holds the `request:read` permission. Determine whether they are allowed to read their own requests, their team's requests, or which tenant's requests.

Listing and searching must apply the same restrictions. Blocking the detail endpoint while letting a search endpoint return all requests still leaks information.

### 6.2. Accessing administrative functions outside one's role

Hiding the "Approve" button from the UI does not protect the endpoint:

```http
POST /pam/v1/tenants/tenant-a/requests/req-101/approve
```

The API itself must check approval permission, span of responsibility, and separation-of-duties conditions. An integration permitted to create requests must not automatically gain approval permission just because both use `POST`.

Internal APIs not directly exposed by the gateway must also be checked. Reachability over an internal network is not evidence of authorization to execute a function.

### 6.3. Modifying sensitive attributes in the body

Example client-submitted body:

```json
{
  "resource_id": "host-payments-prod-03",
  "profile": "restart-payments-service",
  "duration_seconds": 600,
  "approved": true,
  "requester_role": "platform-admin",
  "recording_required": false
}
```

The API should only accept designated input fields. `approved`, `requester_role`, and disabling recording cannot become reality simply because the client included them in the body.

One approach is rejecting out-of-schema fields so integration bugs are caught early. Whether rejecting or ignoring them, unpermitted fields must not alter privileged state.

Attribute-level authorization also applies to returned data. Someone allowed to view credential metadata is not permitted by default to view the field containing the secret.

### 6.4. Cross-tenant access

Do not trust `tenant_id` in the URL, header, or body as a granted permission. That is the resource or scope the client is requesting.

The API must verify against the authenticated identity, entitlements, and object ownership relationships. If the system supports multi-tenant administration, that requires an explicit entitlement; never infer it from an admin role inside a single tenant.

Data paths, caches, and background jobs must all preserve tenant context. Two identically named objects in two tenants must never share an authorization result or a cache entry.

### 6.5. Abusing an overly privileged intermediary service

An internal portal is permitted to call PAM for multiple teams. A low-privilege user submits a request targeting another team's administrative account. If the portal calls PAM using its full service privileges without checking the initiator, the portal becomes a tool for exercising privileges beyond the user's scope.

To control this situation:

- Authorize the initiator before accepting the operation.
- Propagate initiator identity through a verified mechanism, not an arbitrary client header.
- Limit the portal's own permissions to service needs.
- Bind audit records to both the initiator and the acting service.
- Do not turn an origin-verification failure into an execution with system privileges.

If a task runs under independent service authority, clearly define who may trigger the task and which parameters they may select. Do not let users turn a fixed task into an arbitrary access tool.

## 7. Authorization across the request and session lifecycle

A single permission check at request creation is insufficient for the entire lifecycle.

```mermaid
sequenceDiagram
    participant W as Workload
    participant A as PAM API
    participant P as Policy engine
    participant R as Approval service
    participant E as Session executor
    W->>A: Create request for resource and profile
    A->>P: Check request:create
    P-->>A: Permit with constraints
    A->>R: Store request pending approval
    R-->>A: Approval bound to specific request
    W->>A: Request to open session
    A->>P: Evaluate current permissions and approval
    P-->>A: Permit with enforcement obligations
    A->>E: Issue short-lived grant for right target
    E->>E: Verify grant and apply limits
    E-->>W: Session via proxy
```

### 7.1. At request creation

Check at minimum:

- Subject is permitted to request that action and profile.
- Target resource and account are within valid scope.
- Requested duration is within the allowed request limit.
- Ticket or justification has valid format and association.
- Client did not self-set approval state or bypass conditions.
- Data is canonicalized before associating with approval.

Creating a request only records an access need. It does not yet grant permission to perform administrative actions.

### 7.2. At approval

Approval must be bound to the specific request, including resource, action or profile, duration, and usage window. If decision-critical attributes change after approval, the system must require re-approval or deny per policy.

Do not allow the requester to self-approve when policy requires separation of duties. For two distinct machine identities controllable by the same integration, merely comparing two different IDs may not establish true independence. Governance processes must identify the accountable principal and control over those identities.

Approval for request A must not be used to execute request B. A ticket approved for a development server must not be reused for production.

### 7.3. When opening a session or retrieving credential usage rights

Re-evaluate conditions that can change:

- Is the subject still active and still holding the entitlement?
- Is the approval still valid, uncancelled, and matching the request revision?
- Is the resource still within granted scope?
- Is the maintenance window still open?
- Does the session duration fit within the remaining limit?
- Can the executor satisfy mandatory obligations?

This controls the gap between **time of check** and **time of use**. If a user's privileges are revoked after creating a request, the old request must not become a bypass around revocation.

### 7.4. While the session is active and upon revocation

API token expiration does not automatically prove an SSH or RDP session has ended. Session lifecycle is controlled by the executor and the target system.

The design must specify:

- Does an expired grant terminate running sessions or only block opening new sessions?
- How does entitlement revocation affect existing sessions?
- When an approval is cancelled, who issues the command and who executes session termination?
- If a password was disclosed, does revoking in PAM require rotating the credential on the target system?
- What is the maximum time from revocation decision until effective privilege ends?

If the product does not yet support immediate revocation, state the operational limitation clearly and shorten privilege lifetimes. Do not describe deleting a request in the database as proof that the session was terminated.

## 8. JIT and JEA in API authorization

### 8.1. JIT limits privilege lifetime

JIT provides privileges when needed and for a defined period. An integrated API might support a 10-minute grant for a single task.

Privilege lifetime should not exceed any mandatory bound:

```text
grant_expiry = earliest timestamp among:
- policy limit;
- approval end time;
- maintenance window end time;
- JIT entitlement expiration time.
```

If the client's requested duration exceeds the limit, the API should reject or return the capped duration per an explicit contract. Never silently grant more than the limit.

API access tokens and execution grants do not always share the same lifetime. What matters is that each is checked at its point of use, and the effects of expiration or revocation are clearly defined.

### 8.2. JEA restricts the set of operations

JEA restricts a user or workload to only the necessary actions. In the deployment example, a profile might allow only restarting a specified service.

Restricting the API to `session:create` while handing out an unrestricted administrative shell still fails to achieve JEA for that task. Limits must be enforced where the operation executes: proxy, broker, constrained administration mechanism, or target account permissions.

Profiles must also be designed to prevent escaping restrictions. An allowed command that accepts arbitrary arguments or can spawn another shell can expand privileges beyond the intended goal. The API cannot fully compensate for an overly permissive execution profile.

### 8.3. Emergency access must have a dedicated authorization path

Break-glass should not be a `force=true` parameter any client can send.

If the API supports emergency workflows, it requires dedicated permissions, clear scope, short lifetime, justification, and appropriate verification. Usage must generate evidence and alerts per policy, along with post-use review and credential handling.

Policy engine errors or approval service timeouts do not automatically create emergency access. Behavior when authorization infrastructure is unavailable must be designed upfront and must not default to granting broad access.

## 9. Authorization enforcement architecture

### 9.1. Enforcement points and decision points

In a model with a policy engine:

- **Policy Enforcement Point:** component that blocks or allows requests, such as the API handler and session executor.
- **Policy Decision Point:** component that evaluates policies and returns decisions with constraints.
- **Attribute sources:** provide subject, resource, approval, and privilege state data.
- **Policy governance:** where policies are modified, tested, approved, and published.

An API gateway can validate tokens, scopes, and rate limits. The backend still needs object-level and business-state authorization because the gateway may not know which account belongs to which host or whether an approval has been cancelled.

Rate limiting helps prevent abuse but does not replace authorization. A single unauthorized operation remains unauthorized even below rate limits.

### 9.2. Grants between API and executor

Once the API authorizes access, it can issue a bounded grant for the executor to enforce. The grant must protect authenticity and carry attributes such as:

```json
{
  "grant_id": "grant-410",
  "subject_id": "workload-deploy-payments",
  "tenant_id": "tenant-a",
  "request_id": "req-101",
  "request_revision": 3,
  "resource_id": "host-payments-prod-03",
  "account_id": "acct-payments-operator",
  "profile": "restart-payments-service",
  "expires_at": "2030-04-10T02:10:00Z",
  "recording_required": true,
  "intended_executor": "pam-session-executor"
}
```

The timestamp in the example only illustrates data structure. The executor must validate the grant per system mechanisms, including issuer, audience, expiration, permitted target, and revocation state if applicable.

Do not convert a grant limited to restarting a service into permission to open a full shell. Do not allow clients to change `resource_id` after the grant is issued.

If a grant is single-use, marking it used and opening the session require concurrency control against simultaneous use. Merely adding a `one_time=true` field does not stop two executors from using the same grant concurrently.

### 9.3. Decision caching

Caching can reduce latency, but also extends the validity of stale decisions.

Cache keys must sufficiently distinguish subject, tenant, action, resource, and relevant conditions. Do not cache a result that "this user is an operator" and apply it to every resource.

Cache TTL must not exceed mandatory expiration timestamps. When approvals are cancelled or entitlements revoked, there must be cache invalidation or an evaluated, published lag tolerance.

When the cache or policy engine fails, sensitive operations must follow predetermined failure behavior. Do not turn a technical error into a default `permit`.

## 10. Policy example and server-side processing flow

### 10.1. Policy expressing intent

The example below is an illustrative representation, not the syntax of a specific policy engine:

```yaml
policyId: payments-deploy-session
effect: permit
subject:
  kind: workload
  integrationId: deploy-payments-prod
actions:
  - request:create
  - session:create
resource:
  tenantId: tenant-a
  ownerTeam: payments-platform
  environment: production
  profile: restart-payments-service
conditions:
  approvalRequired: true
  requesterCannotApprove: true
  maxDurationSeconds: 600
  maintenanceWindowRequired: true
obligations:
  - use-session-proxy
  - record-session
  - audit-decision
```

In a real system, conditions may differ per action. For instance, `request:create` is permitted to create an unapproved request, whereas `session:create` requires approval. The policy engine or separate rules must express this distinction; do not apply the "already approved" condition to the request creation step itself.

The action list in the example excludes `credential:retrieve`, `request:approve`, and `policy:manage`. Those actions must be denied unless a separate, valid policy allows them. Policy combination and deny precedence must be clearly defined in the system.

### 10.2. Pseudocode for handling session open requests

```text
function createSession(httpRequest):
    identity = authenticateForPamApi(httpRequest)
    input = parseAllowedFields(httpRequest.body)

    tenant = resolveAuthorizedTenant(identity, httpRequest.path.tenantId)
    request = loadRequestWithinTenant(tenant.id, input.requestId)
    resource = loadResourceWithinTenant(tenant.id, request.resourceId)
    account = loadAccountWithinTenant(tenant.id, request.accountId)

    assertAccountBelongsToResource(account, resource)
    assertRequestRevisionMatches(input.requestRevision, request.revision)

    approval = loadApprovalForRequest(tenant.id, request.id, request.revision)
    entitlement = loadCurrentEntitlement(identity, resource)
    context = buildTrustedContext(identity, request, approval, entitlement)

    decision = authorize(identity, "session:create", resource, context)
    if decision.isDenied:
        auditDeniedDecision(identity, request, decision.reasonCode)
        return safeDeniedResponse()

    assertObligationsSupported(decision.obligations)
    grant = atomicallyReserveAndIssueGrant(
        identity,
        request,
        approval,
        decision.constraints,
        decision.obligations,
        scopedIdempotencyKey(httpRequest)
    )

    return sessionExecutor.open(grant)
```

These functions illustrate required responsibilities; they are not production-ready code. Actual implementations must handle transactions, errors, timeouts, and retries.

The atomic grant-issuing function must ensure decision conditions have not changed in a way that invalidates authorization at issuance time. Version checks, transactions, or architecture-appropriate consistency mechanisms can be used. Reading an approval and waiting a long time before issuing a grant leaves state-change races unaddressed.

The executor still must validate the grant upon use. API-level checks do not replace target, expiration, and constraint checks at the executor.

### 10.3. Idempotency must not shortcut authorization

A client may resend a request due to a timeout. Idempotency avoids creating multiple sessions for the same operation, but the key must be bound to subject, tenant, operation type, and canonicalized payload.

Cases to prevent:

- Two subjects using the same key and receiving each other's results.
- Resending an old key with a new resource and receiving a mismatched grant.
- A subject whose privileges were revoked still retrieving a grant or session info from a cached result.
- Retries consuming approvals or opening extra sessions beyond limits.

Before returning a stored result, the API must still verify that the caller is authorized to access that result. For grants or short-lived access data, check current status and return rules, and never replay expired secrets.

## 11. API responses and audit evidence

### 11.1. Clear responses without over-disclosure

An API needs a consistent error contract. Typical examples:

| Situation | Applicable response pattern |
| --- | --- |
| Unauthenticated or credentials not accepted | 401 per API authentication mechanism |
| Authenticated but insufficient privileges | 403 |
| Not found or intentionally hiding existence of out-of-scope objects | 404 per information disclosure policy |
| Conflicting request state or revision | 409 |
| Invalid input | Input error code per API contract |

This table should not be treated as a substitute for a protocol specification. A system must align error responses with its authentication mechanism, security requirements, and clients.

Stable business error codes help automation handle outcomes properly:

```json
{
  "code": "PAM_ACCESS_DENIED",
  "message": "Request is not permitted under current conditions.",
  "correlation_id": "corr-701"
}
```

Details such as sensitive account names, internal policies, or other tenants should appear only in controlled logs. Never return passwords, tokens, or full approval data in error responses.

### 11.2. Decision audit and execution audit

A `permit` decision does not prove the operation succeeded. Conversely, an executor starting work must be linked to its corresponding `permit` decision.

Example decision event:

```json
{
  "event_type": "pam.authorization.decision",
  "decision": "deny",
  "reason_code": "APPROVAL_EXPIRED",
  "tenant_id": "tenant-a",
  "subject_id": "workload-deploy-payments",
  "action": "session:create",
  "resource_id": "host-payments-prod-03",
  "request_id": "req-101",
  "request_revision": 3,
  "policy_version": "policy-v12",
  "correlation_id": "corr-701"
}
```

Beyond timestamps and the fields above, recording the initiator, acting service, grant ID, and applied obligations may be needed. Never put raw access tokens, private keys, or target system credentials into audit logs.

The evidence chain should link:

```text
request -> approval -> authorization decision -> grant -> session -> outcome -> revocation
```

Audit read access also requires authorization. A team auditor is not permitted by default to view every session in the organization. Recordings or command transcripts may contain sensitive data and require corresponding access controls.

If policy requires evidence to be durably stored before starting an operation, the executor must guarantee that condition. Do not report "audited" merely because an event was placed in an in-memory buffer without required durability guarantees.

## 12. Testing authorization

### 12.1. Start from allowed and denied cases

A test suite confirming only "the pipeline can open a session" does not prove authorization works correctly.

| Test case | Change from valid request | Required result |
| --- | --- | --- |
| Valid path | Correct workload, target, profile, and approval | Session granted within limits |
| Different resource | Change server outside group | Denied, no grant created |
| Different tenant | Change tenant in URL | No access to other tenant's data |
| Different account | Select admin account outside profile | Denied |
| Credential retrieval | Call password retrieval endpoint | Denied |
| Self-approval | Requester calls approve | Denied per policy |
| Expired approval | Open session after approved window | Denied |
| Wrong request approval | Use approval from another request | Denied |
| Excessive duration | Request session longer than limit | Denied or capped per contract |
| Sensitive inputs | Send `approved=true` or `role=admin` | No change to privileges or approval state |
| Revoked entitlement | Use previously created request | No new privilege issued |
| Policy engine error | No valid decision available | No session opened outside designed behavior |

Do not check only HTTP status codes. Verify no session was created, no grant issued, no credential returned, and no unauthorized state modifications occurred.

### 12.2. Testing lists, data fields, and secondary paths

Test authorization across:

- List, search, export, and detail-read endpoints.
- Create, update, cancel, and approve endpoints.
- APIs reading background task status or downloading artifacts.
- Sensitive fields in responses.
- Internal APIs and paths through the executor.
- Retry mechanisms, idempotency, and cached results.

For example, a caller without credential-read permission must not receive secrets from either detail endpoints or export endpoints. If the same data has multiple access paths, each path requires appropriate controls.

### 12.3. Concurrency and state-change tests

Critical cases for PAM:

1. Concurrently send two requests using a single-use approval.
2. Cancel an approval right as a worker is preparing to issue a grant.
3. Revoke an entitlement and reuse an unexpired API token.
4. Modify the profile or resource in a request after approval.
5. Retry with the same idempotency key but a different payload.
6. Use an expired grant or wrong executor.
7. Terminate a session and attempt to reuse old session info.

Expected results must follow specified semantics. If an approval allows multiple sessions, test the session count limit or cumulative time limit rather than assuming it is single-use.

### 12.4. Testing in controlled environments

Use test resources and mock credentials whenever possible. Do not test password-retrieval or privilege-escalation cases in production without an approved test plan.

This is verification testing of authorization in an organization-managed system. The goal is to prove unauthorized operations are blocked with no side effects, not to execute unnecessary real administrative operations.

## 13. Operating and investigating authorization failures

### 13.1. When an integration is denied

Follow the evidence chain:

1. Identify the actual subject from authentication results and correlation ID.
2. Identify the action the endpoint maps to.
3. Verify tenant, resource, account, and their relationships.
4. Check current entitlements, scopes, and policy version.
5. Check request revision, approval, and validity timestamps.
6. Check enforcement obligations such as proxy, recording, or audit.
7. Check whether the decision used stale cached data.

Do not fix errors by granting a global admin role to the integration. If a legitimate action is missing, add only the needed action and scope, then re-run both positive and negative tests.

### 13.2. When privileges are over-provisioned

Indicators may include a workload accessing unexpected resource groups, calling credential-retrieval endpoints when it only needs to open sessions, or creating approvals for itself.

Remediation depends on incident scope:

- Block issuance of new grants for the affected identity or binding.
- Revoke tokens, entitlements, and grants using the system's actual mechanisms.
- Verify termination of active sessions.
- Rotate target system credentials if they may have been disclosed.
- Preserve audits and correlate events by subject, resource, request, and grant.
- Fix policies, perform controlled recovery, and test the discovered exploit path.

Revoking the PAM API token does not automatically invalidate credentials already retrieved from PAM. Both the API layer and permissions on target systems must be handled.

### 13.3. When changing policies

Manage policies as changes that directly affect privileged access capabilities:

- Have an owner and reason for change.
- Have versioning to correlate with audits.
- Have privilege-scope tests before release.
- Have appropriate rollout and rollback mechanisms.
- Monitor changes in permit/deny rates and resource scopes.
- Control who can edit policies and the input attributes policies depend on.

Do not use a drop in 403 errors as the sole metric. A falling denial rate caused by overly permissive rules is a bad sign, even if pipelines run more smoothly.

## 14. Design exercise

You manage an automated incident remediation tool for the orders system. The tool may only restart the `orders-worker` service on a group of production servers for at most 5 minutes.

### Expected deliverables

Design a permission matrix and describe an API flow meeting these requirements:

- Workload has a dedicated identity and does not use personal accounts.
- Permitted only to create requests and execute the service-restart profile.
- Must not read passwords, modify policies, or self-approve.
- Approval must be bound to resource, profile, and duration.
- Modifying a request after approval invalidates the old approval per policy.
- Expired or revoked grants must not open new sessions.
- Sessions and audits must trace back to the workload and initial request.

### Solution hints

Minimal permissions may include `request:create`, permission to read the workload's own requests, `session:create`, and `credential:use-via-proxy`. Map these to the actual product; do not add permissions simply because names match examples.

Resource scope must be the system-managed orders production host group. The `restart-orders-worker` profile must execute via a mechanism allowing only the required operation, without granting an arbitrary admin shell.

Issue grants with durations not exceeding 5 minutes or the remaining approval limits. When opening a session, re-verify approval and entitlement. When policy requires revoking running sessions, the executor must support it and record execution results.

A minimal test suite should include switching to payments hosts, retrieving passwords, self-approving, requesting 15 minutes, reusing an old approval after editing a request, reusing a grant, and retrying from a different workload.

### Self-assessment questions

1. Why isn't the `pam.session.create` scope enough to allow opening sessions to every server?
2. Who is permitted to modify attributes like tenant, environment, and owner team that policies rely on?
3. What data must an approval be bound to so it cannot be reused for another operation?
4. If the API token expires while the session remains active, which component is responsible for terminating the session?
5. How can you prove a denied request created no grant or side effect?
6. If the system already returned a password to the workload, what step is missing if you only delete the entitlement in PAM?

## 15. Principles to remember

PAM API authorization must simultaneously control function, object, attribute, and conditions of privilege use. Successful authentication is an input to the decision, not a conclusion that all operations are permitted.

Good design binds identity to the right resource, action, approval, and duration; re-verifies at actual privilege issuance; and propagates constraints to the executor. JIT reduces how long a privilege exists, while JEA reduces what that privilege can do.

An integration that only needs to perform administrative tasks via proxy should not be permitted by default to read credentials. Permissions to request, approve, execute, and manage policies must be separated by responsibility.

Finally, verify with negative tests and end-to-end evidence from request to actual session. The system succeeds only when valid operations execute within bounds, out-of-scope operations are blocked, and every use of privilege is traceable.
