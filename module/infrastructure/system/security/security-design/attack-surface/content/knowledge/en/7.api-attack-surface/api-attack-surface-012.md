# API authorization

API authorization determines which actions an authenticated subject may perform on which resources, and under what conditions. An API may authenticate the caller successfully yet still leak data if it fails to check permissions on individual objects, functions, and properties. Therefore, authorization is a core protective layer of the API attack surface.

The authorization surface encompasses more than endpoints and HTTP methods. It includes user or workload identities, tenants, roles, scopes, ownership relationships, resource states, data properties, batch flows, asynchronous jobs, subscriptions, and internal call paths. A route may be properly protected at the API gateway yet still fail if a backend service trusts client-supplied user IDs or tenant IDs.

This lesson explains how to inventory authorization control points, distinguish authentication from authorization, design function-, object-, and property-level permissions, enforce tenant boundaries, manage scopes and service identities, inspect complex API flows, build scoped tests, and monitor changes.

## 1. Authorization in the API attack surface

**Authentication** answers who a subject is or which identity sent the request. **Authorization** decides what that subject is allowed to do, on which resources, and in what context.

Example:

- Authentication confirms the user signed in as account A.
- Authorization determines whether account A may view order 123.
- Authorization further determines whether A may cancel that order in its current state.
- Authorization can restrict A to viewing only necessary fields without reading internal or payment data.

A request carrying a valid token does not mean every endpoint is callable. An endpoint enforcing authentication does not automatically verify permissions on every object it returns or modifies.

An authorization decision can be modeled as:

| Component | Question |
|---|---|
| Subject | Who or which workload is requesting? |
| Action | Which action does the subject want to perform? |
| Resource | Which object or dataset is affected? |
| Context | Which tenant, environment, time, state, and conditions apply? |
| Policy | Which rules permit or deny the action? |
| Decision | Permit, deny, or require additional verification? |

For example, a user belonging to tenant A may read orders of tenant A if their role and business relationship permit. That same user must never read tenant B's orders merely by changing an ID in the URL.

## 2. Authorization layers to control

Reviewing API authorization requires examining at least three core layers plus extended contexts.

| Layer | Question | Failure Example |
|---|---|---|
| Function-level authorization | Is the subject allowed to call this function or operation? | A regular user invokes an administrative API |
| Object-level authorization | Is the subject allowed to act on the specific object? | A user swaps `orderId` and views another person's order |
| Property-level authorization | Is the subject allowed to read or edit individual attributes? | The API returns `internalNotes` or lets `isAdmin` be modified |
| Tenant-level isolation | Does the subject belong to the resource's tenant scope? | Tenant A user accesses tenant B data |
| Contextual authorization | Do state, time, or risk conditions permit the action? | Canceling an already delivered order or editing a locked profile |
| Service-level authorization | Does a workload calling another service hold proper identity and rights? | Reporting service uses credentials with system-wide admin privileges |

These layers complement one another. Route-level role checks do not replace object ownership checks. Object ownership checks do not replace filtering sensitive attributes. Tenant isolation must be enforced across both data queries and downstream operations.

## 3. Inventorying the API authorization surface

Start by cataloging endpoints and actions, then link each endpoint to the identities, resources, policies, and data it can affect.

### 3.1. Collecting endpoints and operations

Data sources may include:

- OpenAPI or API specifications.
- API gateway, ingress, and reverse proxy configurations.
- Routes and controllers in source code.
- GraphQL schemas and resolvers.
- Legacy API versions or internal endpoints.
- Authorized access logs.
- Service catalogs and workload inventories.
- Integration documentation, webhooks, and vendor APIs.
- Job queues, workers, and asynchronous tasks.

For each endpoint, record method, path, version, service owner, authentication mechanism, business action, resource type, and environment. Do not rely solely on documentation because routes may exist in source code or configs without being updated in specifications.

### 3.2. Building an endpoint and permission matrix

A minimal matrix may include:

| Endpoint | Action | Subject | Resource | Conditions | Owner |
|---|---|---|---|---|---|
| GET /orders/{id} | order.read | customer | order | Same tenant and permitted to view | Commerce API |
| POST /orders | order.create | customer | new order | Active tenant | Commerce API |
| POST /orders/{id}/cancel | order.cancel | customer or support | order | Order in cancelable state | Order service |
| GET /admin/users | user.list | admin | user collection | Appropriate admin role | Identity service |
| PATCH /users/{id} | user.update | user or support | user profile | Editable fields only | Account API |

This table is illustrative. Each system must define actions and conditions around real business logic.

### 3.3. Identifying policy enforcement points

Explicitly document where authorization decisions are enforced:

- API gateway or edge middleware.
- Authentication middleware.
- Route guards or controllers.
- Service layer.
- Repository or data access layer.
- Policy decision service.
- Workers or consumers processing jobs.
- Database row-level security if used.

Never assume the gateway checks permissions on behalf of the service. Gateways can validate tokens or block admin routes, yet usually lack context to know whether a user is allowed to view a specific order or edit a specific field.

## 4. Function-level authorization

Function-level authorization controls which functions a subject can call. It is commonly tied to roles, scopes, or policies for operations such as reading, creating, updating, deleting, approving, exporting data, and administering systems.

For example, an API may have functions:

- `customer.readOwnOrders`
- `customer.createOrder`
- `support.readAssignedCases`
- `support.refundOrder`
- `admin.manageUsers`
- `admin.changeSecurityPolicy`

Avoid bundling all privileges into an overly broad role like `admin` when business duties can be separated more narrowly. A support agent may need to view assigned customer cases without modifying security policies or managing users.

Key controls:

- Enforce deny-by-default for ungranted functions.
- Check permissions server-side on every request.
- Separate permissions for read, create, update, delete, approve, and export.
- Never rely on hiding buttons or routes in the frontend.
- Never treat lightly publicized endpoints as trusted internal endpoints.
- Protect every HTTP method on the same path.
- Review administrative endpoints, debug routes, bulk operations, and legacy API versions.
- Re-check permissions after role or group changes.

HTTP methods do not always map one-to-one with privilege levels. A POST endpoint might only generate a report or execute a funds transfer; a GET endpoint might export sensitive data. Authorization must reflect the actual business action.

## 5. Object-level authorization and BOLA

Object-level authorization determines whether a subject is permitted to access a specific object. **Broken Object Level Authorization (BOLA)** occurs when an API authenticates the caller yet fails to verify their permissions on the requested object.

For example, a user calls `GET /orders/1001` and is permitted to view their own order. If they change the ID to `1002` and the API returns someone else's order without verifying ownership, the system has an object-level authorization flaw.

Points to review:

- Is the ID taken from path, query, body, header, or nested objects?
- Where is the relationship between user, tenant, and object verified?
- Are object checks enforced on every action or only on reads?
- Do list, search, export, and download APIs filter by the same scope?
- Are nested IDs checked?
- Can an object be accessed through multiple routes or services?
- Can ownership relationships change during processing?

Principles:

1. Obtain the subject from the server-side authenticated identity.
2. Determine the object and tenant scope from authoritative data.
3. Evaluate the policy for the specific action.
4. Retrieve or modify the object only after permissions are confirmed.
5. Apply identical rules across every access path to the object.
6. Never rely on unguessable IDs as an authorization measure.

UUIDs or random IDs reduce identifier guessability, yet do not replace authorization. If a caller obtains an ID via logs, links, or another endpoint, the object must still be protected by policy.

## 6. Property-level authorization

A user may be authorized to read an object yet see only a subset of its attributes. Similarly, they may update a profile without modifying roles, verification status, or internal fields.

Property-level authorization governs which fields may be read or written given a subject, action, and context. Common flaws include:

- The API returns extra internal attributes the client does not need.
- Serializers automatically output entire models.
- Mass assignment allows clients to submit fields outside the permitted list.
- Input DTOs map directly onto persistence entities.
- Update APIs fail to separate user-editable fields from system-only fields.
- Sensitive fields leak in nested responses or GraphQL selections.

Example property policy:

| Property | Customer | Support | Admin |
|---|---|---|---|
| `displayName` | Read and edit own | Read for assigned cases | Read and edit per duty |
| `email` | Read and request own change | Read when needed for support | Manage per policy |
| `internalRiskScore` | No | Specialized roles only | Per granted privilege |
| `accountStatus` | View public status only | Requires change workflow | Modify with approval |
| `isAdmin` | Cannot edit | Cannot edit | Dedicated IAM workflow only |

Defenses:

- Use response DTOs or field allowlists rather than serializing full entities.
- Use input schemas containing only updatable fields.
- Separate business APIs from administrative APIs.
- Enforce permissions on individual sensitive fields.
- Set system-managed values server-side.
- Reject or ignore out-of-contract fields under an explicit policy and log as needed.
- Test nested objects and bulk updates.

Never rely on data-type validation to replace authorization. An `isAdmin` value may be a valid boolean yet the user remains unauthorized to modify it.

## 7. Tenant isolation and data boundaries

In multi-tenant systems, the tenant is a primary security boundary. Every operation must ensure subjects access data belonging strictly to tenants they are authorized to participate in.

Tenant context may come from:

- Claims in a verified token.
- Membership relationships in the identity system.
- Context constructed by a trusted service.
- Server-side mapping between principal and tenant.
- Delegated access mechanisms checked against policy.

Never pull a tenant ID from headers or bodies and trust it directly. When a client sends a tenant ID to select a workspace, the server must verify the principal holds membership and permissions in that tenant.

### 7.1. Query-layer enforcement

Embed tenant scope directly in data queries or repositories so filtering cannot be overlooked on a single endpoint. Illustrative logic:

~~~text
subject = authenticatedPrincipal()
tenant = resolveAuthorizedTenant(subject, requestedContext)
order = repository.findByIdAndTenant(orderId, tenant.id)

if order is absent:
    return notFoundOrDeniedAccordingToPolicy()

authorize(subject, "order.read", order)
return mapToAllowedResponse(order, subject)
~~~

This example illustrates processing flow only. Whether to return `404` or `403` must stay consistent with policy and never mask authorization errors in internal logs.

### 7.2. Paths where tenant checks are easily missed

- Search, pagination, and filtering.
- CSV exports or reports.
- File downloads and attachments.
- Batch requests containing multiple object IDs.
- Background jobs and scheduled tasks.
- Cache keys and CDN variations.
- Webhooks and event consumers.
- GraphQL nested resolvers.
- Admin impersonation or support access.
- Analytics, auditing, and data warehouses.

Checking the tenant at the entry endpoint is insufficient if downstream services re-query data without carrying verified context.

## 8. RBAC, ABAC, and ReBAC

Authorization models can be used individually or combined.

### 8.1. RBAC – Role-Based Access Control

RBAC assigns permissions to roles, then assigns roles to subjects.

Example:

- `customer`: view and manage own data.
- `support`: handle assigned cases.
- `analyst`: read reports within scope.
- `administrator`: manage designated configurations.

RBAC is straightforward to understand and govern when roles are stable. However, roles can proliferate or spawn excessive variants if every condition gets encoded as a role.

### 8.2. ABAC – Attribute-Based Access Control

ABAC makes decisions using attributes of the subject, resource, action, and environment.

For example, a support agent may read a profile only if:

- The subject belongs to a verified support group.
- The resource belongs to an assigned tenant.
- The case is assigned to that group.
- The action is `read`.
- The support purpose remains active.

ABAC fits scenarios where access depends on dynamic conditions, though policies must be tested, explainable, and version-controlled.

### 8.3. ReBAC – Relationship-Based Access Control

ReBAC relies on relationships between subject and resource, such as:

- User is the owner of a document.
- User is a member of a project.
- Agent is assigned to a case.
- Manager oversees a group.
- Service is authorized to access a resource via a registered relationship.

ReBAC works well for systems with resource sharing, hierarchical organizations, or collaborative permissions.

### 8.4. Combining models

A practical decision may combine:

- RBAC to define functional groups.
- ReBAC to establish object relationships.
- ABAC to enforce tenant, state, time, or sensitivity conditions.

Do not pick a model merely for its name. Base the choice on policy complexity, explainability, attribute data sources, and testability. Every model requires deny-by-default, decision logging, and permission review processes.

## 9. OAuth scopes, tokens, and claims

OAuth scopes typically describe permission groups granted to or requested by a client. Scopes limit which APIs can be called, yet do not automatically prove the client may access every object within that scope.

Example:

- `orders.read`
- `orders.create`
- `reports.export`
- `profile.update`

A token carrying `orders.read` still requires verifying whether the user or workload is allowed to read a specific order. Scopes must never replace object-level authorization or tenant isolation.

When using JWT access tokens, verify:

- Signature using trusted algorithms and keys.
- Issuer matching the issuing system.
- Audience matching the API receiving the token.
- Expiration (`exp`) and time conditions such as `nbf` if present.
- Subject and client identity in context.
- Scopes, roles, or entitlements per policy.
- Key rotation and revoked-key handling.
- Tokens are not accepted by other APIs simply because the signature is valid.

Never trust a claim merely because it appears in a JWT payload. Validate tokens under issuer rules. Never accept client-chosen algorithms or keys outside trusted configuration. When roles or memberships change, understand synchronization lag and how long older tokens remain valid.

For delegated authorization, clearly distinguish the end user, client application, resource server, and delegated rights. A service calling on a user's behalf must never automatically escalate to the service's own full privileges.

## 10. Service-to-service authorization

Internal APIs also require authorization. Private networks or service meshes do not prove every workload is authorized to call every service.

Each workload should hold its own identity with least-privilege permissions scoped by service, resource, and action. Prefer workload identities or short-lived credentials; avoid sharing one API key across multiple services.

Determine:

- Which services call which services?
- At which layer is workload identity verified?
- Does the token audience match the target service?
- Which scopes or roles are granted?
- Does the target service check business permissions or blindly trust the gateway?
- Are privileges scoped by tenant or resource?
- How are credentials and trust relationships rotated?
- Do logs correlate caller, request, and action?

When service A calls service B on behalf of a user, pass delegated identity context securely. Never forward raw user tokens to every downstream service if those services do not need the token or are not authorized to process it.

## 11. Authorization for batch, bulk, and asynchronous APIs

Endpoints processing multiple objects or spawning background jobs easily overlook authorization because checks may occur at request ingestion while execution happens later.

### 11.1. Batch and bulk operations

For requests containing multiple IDs:

- Enforce permission checks on each object or define explicit policies for the entire set.
- Never let one valid object authorize all remaining objects.
- Bound object counts and request sizes.
- Define behavior when a subset of objects is denied.
- Avoid disclosing whether unauthorized tenants' objects exist unless policy permits.
- Log per-object outcomes safely.

### 11.2. Asynchronous jobs

When an API creates a background job, record subject, tenant, action, resource scope, and creation timestamp verifiably. Workers should validate context and policy at execution time per business requirements.

If the requester's permissions are revoked after job creation, define whether the job continues or cancels. Never rely on a mutable message queue payload to assert identity or permissions.

Jobs should carry:

- Requester principal and client identity.
- Tenant and resource scope.
- Policy or decision reference if auditing is needed.
- Status and expiration timestamp.
- Cancellation or revocation mechanism.
- Logs linking the initial request to worker actions.

### 11.3. Webhooks and callbacks

Webhooks usually verify sender source via signatures or credentials. After authenticating the source, still check which resources and tenants the event is permitted to modify. Never let a valid partner webhook pick arbitrary object IDs outside its registered integration relationship.

## 12. GraphQL and nested APIs

GraphQL typically has one endpoint but many queries, mutations, and resolvers. Protecting only the single route misses field- and object-level permissions.

Review:

- Which queries and mutations are supported?
- Do resolvers enforce object-level authorization?
- Do nested resolvers preserve tenant context?
- Are sensitive fields restricted by role or relationship?
- Can aliases, fragments, and batching amplify accessible objects?
- Is introspection configured appropriately for the environment?
- Are depth, complexity, and pagination bounded?
- Do DataLoaders or caches partition keys by subject and tenant?

Authorization must be enforced in resolvers or a service layer with full context. An authorized top-level query does not imply every nested field is readable.

## 13. Caching, derived data, and access rights

Caches can store API responses, objects, or policy results. If cache keys omit essential security context, one user's or tenant's data may be served to another subject.

Questions to verify:

- Are caches partitioned by tenant and user for personalized responses?
- Does revoking permissions invalidate cached entries?
- Do policy decision caches have explicit TTLs and invalidation?
- Do search indices or data warehouses preserve tenant boundaries?
- Are export files protected after generation?
- Are signed URLs or download tokens time- and object-bounded?
- Are sensitive responses cached at CDNs or proxies?

Never share one cache key across identity-dependent responses. If caching shared data, prove the data does not depend on subject or permissions. For file exports, enforce access checks at download time as well as generation time.

## 14. Common authorization flaws

### 14.1. BOLA / IDOR

The API takes a client-supplied object ID without verifying the subject-object relationship, allowing users to read or edit out-of-scope data.

### 14.2. Broken Function Level Authorization (BFLA)

An administrative feature or privileged operation lacks proper role or policy enforcement—for example, an internal route protected solely by hiding it from the UI.

### 14.3. Broken Object Property Level Authorization

The API returns or accepts attributes the subject is unauthorized to read or modify. This category commonly involves excessive data exposure and mass assignment.

### 14.4. Tenant isolation failure

An endpoint, query, or job omits tenant scoping, leading to cross-tenant access.

### 14.5. Privilege escalation

A subject alters their own role, group, permissions, or access-control attributes via an inadequately protected API.

### 14.6. Confused deputy

A broadly privileged service performs an action requested by a caller without verifying whether the caller is authorized to request that action, abusing the service as a privileged proxy.

### 14.7. Stale authorization

Permissions have been revoked, yet tokens, caches, sessions, jobs, or replicated data continue allowing access. Measure propagation lag and invalidation mechanisms.

## 15. Designing policy enforcement

A clean architecture separates policy enforcement from policy decision-making:

- **Policy Enforcement Point (PEP):** intercepts requests and enforces decisions, such as middleware or the service layer.
- **Policy Decision Point (PDP):** evaluates policies and returns decisions.
- **Policy Administration Point (PAP):** manages, approves, and publishes policies.
- **Policy Information Point (PIP):** supplies attributes like membership, ownership, object state, and context.

Not every system needs a standalone policy service. For smaller applications, policy logic can reside in the service layer. What matters is that logic stays consistent, testable, and cannot be bypassed by another route or worker.

Decision flow should follow:

1. Verify principal and identity source.
2. Identify action and resource.
3. Load required attributes from authoritative sources.
4. Evaluate policy in context.
5. Default to deny if policies or required data cannot be verified.
6. Execute action once permitted.
7. Log decision metadata and outcome per logging policy.
8. Monitor policy and permission changes.

If the policy service goes down, failing open grants unintended permissions. For sensitive operations, prefer fail-closed or safe denial states; high-availability requirements need explicit fallback designs with bounded risk.

## 16. Scoped authorization testing

Testing must confirm permissions at every layer, not merely that unauthenticated users are rejected.

### 16.1. Building a test matrix

Create test principals with distinct roles and relationships:

| Test Principal | Relationship to Resource | Expected Result |
|---|---|---|
| User A | Owner in tenant A | Permitted only granted actions |
| User B | Non-owner, same tenant A | Denied owner-only actions |
| User C | Belongs to tenant B | Cannot access tenant A resources |
| Support | Assigned to case | Accesses only assigned case scope |
| Analyst | Report read-only permission | Cannot create, edit, or delete data |
| Service X | Scoped to specific API | Cannot invoke out-of-scope APIs or resources |
| Anonymous | Unauthenticated | Accesses public endpoints only |

Test both positive and negative cases. A system denying all requests is not working authorization; it must allow valid actions and deny out-of-policy actions.

### 16.2. Test categories

- Function-level: regular roles calling admin functions.
- Object-level: swapping object IDs within the same tenant and across tenants.
- Property-level: submitting disallowed fields and inspecting responses for sensitive fields.
- Tenant-level: testing lists, searches, exports, batches, and nested resources.
- Token-level: issuer, audience, scopes, expiry, role changes, and revocation.
- Service-level: caller identity, delegated access, and workload scope.
- Async: permissions at job creation, execution time, and post-revocation.
- Cache: cross-user or cross-tenant access and invalidation after permission changes.
- Versioning: whether legacy APIs enforce equivalent policies.

### 16.3. Safety rules

- Use organization-controlled test tenants and mock data.
- Never use real customer IDs to test cross-access.
- Never read or modify data outside test accounts.
- Never run bulk exports, deletes, or real transactions.
- Limit request rates and object counts.
- Stop immediately if responses reveal out-of-scope data.
- Store evidence with personal data and credentials redacted.
- Record endpoint, principal, action, mock resource, and expected result.

If cross-tenant or cross-object access is observed, stop at the minimal confirmation needed within the authorized environment and notify the owner. Never expand access to harvest real data.

## 17. Logging and monitoring authorization decisions

Authorization logs should answer who requested which action on which resource, which policy governed the decision, and what resulted—without logging unnecessary sensitive data.

Fields worth recording:

| Field | Purpose |
|---|---|
| Request ID | Correlate requests across services |
| Subject / client | Verified identity |
| Tenant context | Resolved tenant scope |
| Action | Business action |
| Resource type and ID | Affected object; may use masked or tokenized IDs |
| Decision | Permit or deny |
| Policy reference | Applied version or rule |
| Reason code | Safe-level decision reason |
| Timestamp | Timestamp and timezone |
| Result | Succeeded, failed, or denied |
| Source service | Component performing the check |

Never log access tokens, session cookies, or full payloads merely for investigation. Avoid letting reason codes reveal to callers whether objects exist in another tenant; detailed diagnostics belong strictly in access-controlled internal logs.

Alerts can focus on:

- Repeated denials across multiple objects or tenants.
- Unusual role, membership, or policy changes.
- Service accounts invoking out-of-scope endpoints.
- Sudden spikes in bulk requests.
- Traffic returning to legacy API versions.
- Successful requests continuing after privilege revocation.
- Policy decision service errors or fallbacks.
- Exports, downloads, or sensitive data accesses deviating from normal patterns.

## 18. Permission lifecycle and API change management

Authorization changes when users change roles, leave the organization, switch tenants, objects change owners, contracts end, or APIs add features.

Events that should trigger reviews:

- Creating or modifying roles and permissions.
- Adding endpoints, methods, fields, or API versions.
- Changing schemas or data models.
- Adding service-to-service integrations.
- Changing tenant memberships or relationships.
- Creating export, batch, or asynchronous job features.
- Changing policy engines or attribute sources.
- Changing caches, gateways, or service meshes.
- Revoking credentials or terminating vendors.

Every API change must update the endpoint and permission matrix. Pull requests or change reviews should ask: what is the new action, which resources are impacted, who may call it, what is the tenant boundary, which fields are read or edited, and which tests prove the policy works.

Metrics to track:

- Percentage of endpoints with recorded owners and policies.
- Percentage of endpoints covered by negative authorization tests.
- Count of endpoints lacking clear permission checks.
- Count of unused roles or permissions.
- Time to revoke access after membership changes.
- Count of BOLA, BFLA, or tenant isolation findings.
- Percentage of legacy API versions enforcing equivalent policies.
- Count of failed or fallback authorization decisions.
- Time to remediate authorization findings.

Do not treat test pass rate alone as full proof. Tests must cover diverse subjects, resources, actions, and contexts.

## 19. Example: multi-tenant order API authorization

Suppose a platform serves customers, support agents, and shipping services. Each order belongs to a tenant; customers view only their own orders; support agents view only assigned cases; shipping services update delivery status per integration contract.

Policy matrix:

| Subject | Action | Resource | Conditions |
|---|---|---|---|
| Customer | `order.read` | Order | Owner and tenant match |
| Customer | `order.cancel` | Order | Owner, tenant match, and cancelable state |
| Support | `order.read` | Order | Assigned case and authorized tenant |
| Carrier service | `shipment.update` | Shipment | Valid workload identity and integration scope |
| Admin | `order.override` | Order | Privileged role, approval, and audit |

Illustrative processing flow:

~~~mermaid
flowchart TD
    C[API request] --> AUTH[Verify token and principal]
    AUTH --> CTX[Resolve tenant and client context]
    CTX --> ACT[Identify action and resource]
    ACT --> PDP[Evaluate authorization policy]
    PDP -->|Deny| DENY[Return safe denial]
    PDP -->|Permit| PEP[Enforce at service layer]
    PEP --> DATA[Read or change scoped data]
    DATA --> RESP[Filter allowed response fields]
    PDP --> LOG[Authorization audit event]
    PEP --> LOG
~~~

When a customer requests `GET /orders/{id}`, the service validates the token, extracts principal and tenant from trusted sources, queries objects scoped by tenant, verifies ownership or relationship, and returns only permitted fields.

When a support agent requests to read an order, the policy verifies case assignment and support privileges. When a shipping service updates status, the API validates workload identity, audience, scopes, and the relationship between that shipment and the partner. Each path enforces its own policy despite touching the same resource type.

If the API offers bulk order exports, policy checks must apply across the entire dataset and enforce tenant limits. If creating background jobs, workers must carry verified requester and scope and re-validate preconditions at execution time.

## 20. Common mistakes

**Validating tokens without checking permissions.** A valid token confirms identity or client, not automatic access to every object. Enforce authorization for specific actions and resources.

**Checking roles only at the route level.** Roles may allow a function without confirming object relationships. Add object-level policies.

**Trusting client-supplied IDs.** IDs identify objects, not permissions. Verify ownership, tenant, and relationships server-side.

**Relying on UUIDs to stop BOLA.** Unguessable IDs are not an authorization mechanism. Always enforce policy.

**Serializing full models.** Responses can leak internal fields. Use response schemas and field allowlists.

**Binding bodies directly to entities.** Mass assignment can alter sensitive roles or states. Use input DTOs and per-field permission checks.

**Trusting tenant IDs in headers or bodies.** Clients can forge values. Determine tenants from verified identities and memberships.

**Treating OAuth scopes as object permissions.** Scopes typically restrict API groups or actions. Resource and tenant checks remain required.

**Forgetting batches and workers.** A request permitted to spawn a job does not authorize workers to touch every object in the payload. Carry verified context and enforce policy at execution time.

**Failing to invalidate caches or sessions after permission changes.** Stale permissions can remain usable. Define lifetimes and invalidation mechanisms.

**Testing only anonymous users.** Test different users, roles, objects, and tenants.

**Treating the gateway as the sole authorization layer.** Services can be called via other paths or require object context. Enforce policies where sufficient context exists and protect all call paths.

## 21. API authorization review checklist

- [ ] Inventory covers endpoints, methods, versions, and owners.
- [ ] Every endpoint is mapped to actions, resources, and policies.
- [ ] Authentication and authorization are clearly separated.
- [ ] Function-level authorization covers all privileged functions.
- [ ] Object-level authorization verifies ownership or relationships.
- [ ] Property-level authorization restricts readable and writable fields.
- [ ] Tenant context comes from trusted sources and is enforced in all queries.
- [ ] List, search, export, batch, and download paths share identical data boundaries.
- [ ] RBAC, ABAC, or ReBAC policies are explicit and tested.
- [ ] OAuth scopes and JWT claims are verified for issuer, audience, and lifetime.
- [ ] Service-to-service communication uses workload identities and least privilege.
- [ ] Delegated access preserves end-user identity and privileges.
- [ ] Workers and async jobs verify context at execution time.
- [ ] GraphQL resolvers and nested fields enforce permissions.
- [ ] Cache keys and invalidation respect subject, tenant, and policy.
- [ ] Legacy API versions do not bypass newer policies.
- [ ] Positive and negative authorization tests exist.
- [ ] Decision logs exclude tokens, cookies, and sensitive payloads.
- [ ] Role, membership, and policy changes trigger revocation workflows.
- [ ] Owners, evidence, priorities, and review schedules are assigned.

## 22. Required deliverables

An API authorization review should produce:

1. **API inventory:** endpoints, methods, versions, owners, environments, and resource types.
2. **Permission matrix:** subjects, actions, resources, tenants, contexts, and expected decisions.
3. **Enforcement point map:** gateways, middleware, services, repositories, workers, and policy engines.
4. **Tenant and relationship model:** tenant context sources, ownership, memberships, and sharing relationships.
5. **Property matrix:** readable and writable fields by role and condition.
6. **Token and service identity catalog:** issuers, audiences, scopes, clients, workloads, and lifecycles.
7. **Test plan:** positive/negative cases for function, object, property, tenant, batch, async, and caching.
8. **Findings report:** evidence, impact, confidence, owners, and recommendations.
9. **Monitoring plan:** authorization decision logs, alerts, metrics, and retention windows.
10. **Change management workflow:** updating policies when adding endpoints, fields, roles, tenants, or integrations.

Deliverables must trace endpoints to actions, actions to resources, resources to tenants and relationships, and onward to policies and test evidence. When new APIs deploy or permissions change, teams can determine precisely who is allowed to do what, on which data, and where decisions are enforced.

API authorization is a continuous control across the lifecycle of requests and resources. When every layer verifies subject, action, object, property, and context accurately, organizations curb unauthorized access, prevent cross-tenant leaks, and catch excessive privileges before they become attack paths.
