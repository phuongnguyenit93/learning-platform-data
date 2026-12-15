# Authorization at Boundary

Authorization at boundary is the enforcement of permission checks right at the boundary where a subject requests access to a resource or executes an action. A boundary can be an API gateway, service, handler, message consumer, database, object storage, admin interface, or partner system. Each boundary must clearly determine who is requesting, which resource is affected, what action is performed, and what conditions permit the request.

Authentication identifies who the subject is or whether identity proof is valid. Authorization decides what that subject is permitted to do on a specific resource. A valid token, a successful mTLS handshake, or a logged-in user does not mean they are allowed to read every record or invoke every endpoint. Permissions must be evaluated where resources can be protected and actions executed.

In attack surface design, authorization boundaries are often missed when systems assume the gateway already checked once, all services inside the internal network are trusted, or hiding UI buttons suffices to prevent access. Attackers can call endpoints directly, swap IDs in requests, inject forged messages, reuse tokens across audiences, or exploit a high-privilege service to act on a caller's behalf. This lesson covers identifying boundaries, designing policies, enforcing permissions consistently, and testing both allowed and denied access paths.

## Learning Objectives

After this lesson, learners can:

- Distinguish identification, authentication, authorization, and accounting.
- Identify authorization boundaries in APIs, services, queues, databases, storage, and third-party systems.
- Model subject, action, resource, context, and policy decisions.
- Design least privilege using roles, attributes, and relationships.
- Prevent BOLA/IDOR, broken function-level authorization, property-level authorization flaws, and tenant isolation failures.
- Protect service-to-service communication, background jobs, webhooks, and asynchronous flows.
- Determine policy enforcement points, error handling behavior, and permission lifecycles.
- Build negative tests, permission matrix tests, and monitoring for authorization decisions.

## 1. What Is Authorization at Boundary?

Authorization at boundary is the decision of whether to allow a specific request to cross a control point. Decisions must rely on a verified identity, target resource, action, context, and active policy.

A complete authorization decision must answer:

1. **Subject:** Who or what component is making the request?
2. **Action:** Does the subject want to read, create, modify, delete, approve, export, or execute something?
3. **Resource:** Which specific resource is affected?
4. **Context:** From which tenant, environment, device, workflow, or state does the request arrive?
5. **Policy:** Which rule governs whether to allow or deny?
6. **Enforcement point:** Which component actually blocks or permits the action?
7. **Evidence:** How does the system record the decision for auditing?

Example: a logged-in employee wants to view invoice INV-2048. Authentication confirms the employee's identity. Authorization must check whether that person has permission to view this invoice, whether the invoice belongs to the right organization, whether its status allows access, and which fields may be returned.

Checking only `isAuthenticated=true` merely confirms the user holds a valid session. It does not prove they are authorized to read the invoice.

## 2. Distinguishing Authentication and Authorization

The two mechanisms are related but serve distinct responsibilities.

| Mechanism | Question | Example |
|---|---|---|
| Identification | Which identity does the subject claim? | Request declares a user ID or workload ID. |
| Authentication | Does evidence verify that identity? | Valid session, valid token signature, or valid mTLS certificate. |
| Authorization | What can this identity do on which resource? | User may read only invoices belonging to their tenant. |
| Accounting/Audit | What action occurred and by whom? | Logs actor, action, resource, decision, and timestamp. |

Authentication can occur at a gateway or identity provider, yet authorization must still be enforced at boundaries protecting resources. A service receiving an authenticated token must still verify audience, scope, tenant, ownership, and the specific action.

Never use client-asserted claims such as `role=user`, `tenantId=trusted-company`, or `isOwner=true` as authorization proof. Clients can alter payloads, headers, query parameters, or request bodies. The server must derive identity from verified credentials and determine resource scope from trusted sources.

## 3. Mapping Authorization Boundaries

Authorization boundaries exist anywhere data can be read, state modified, side effects triggered, or privileges exercised on another subject's behalf.

Points to inventory:

- API gateways, reverse proxies, and ingress controllers.
- Routes, controllers, handlers, and resolvers inside applications.
- Microservices, internal APIs, and service meshes.
- Message brokers, queues, topics, event consumers, and dead-letter queues.
- Databases, views, stored procedures, search indexes, and caches.
- Object storage, file downloads, uploads, and export jobs.
- Admin consoles, support tools, debug endpoints, and control planes.
- Cron jobs, workers, batch jobs, schedulers, and automation.
- Webhooks, callbacks, OAuth integrations, and partner APIs.
- GraphQL, WebSocket, gRPC, and streaming protocols.
- CI/CD, deployment APIs, secret managers, and KMS.

Illustrative diagram:

~~~mermaid
flowchart LR
    U[User or client] --> G[API gateway]
    G --> A[Application API]
    A --> O[Order service]
    O --> P[Payment service]
    O --> Q[Message broker]
    Q --> W[Background worker]
    O --> D[(Order database)]
    P --> PD[(Payment database)]
    W --> S[Object storage]
    A --> I[Identity provider]
    G -.-> X[Authorization policy]
    O -.-> X
    P -.-> X
    W -.-> X
~~~

At every arrow carrying data or permissions, ask: which component verifies the subject, which checks action/resource, where do policies come from, and what happens when policy cannot be evaluated?

A diagram showing only a gateway and services is incomplete if workers or databases can be accessed directly. Include operational paths, retries, replays, exports, recovery, and support access.

## 4. Modeling Subject, Action, Resource, and Context

A good policy describes decisions using explicit attributes.

- **Subject:** user, service identity, workload, group, or delegated principal.
- **Action:** business action, e.g., `invoice.read`, `invoice.approve`, `user.disable`.
- **Resource:** specific target, e.g., invoice, tenant, bucket, record, or deployment.
- **Context:** tenant, environment, time, workflow state, request source, or authentication assurance.
- **Effect:** allow or deny.
- **Obligations:** additional conditions when permitted, e.g., masking fields, limiting counts, or audit logging.

Example policy expressed in natural language:

> An employee with `invoice.read` may read only invoices belonging to their assigned tenant; if an invoice contains restricted financial fields, only the Finance group may view those fields.

Policies should not state merely `role=user` or `role=admin` without resources and actions. Roles can be an input to a policy, not the entire decision.

## 5. Access Control Models

### 5.1. RBAC — Role-Based Access Control

RBAC assigns permissions to roles, then assigns roles to subjects. Examples:

- `BillingReader`: read invoices.
- `BillingApprover`: approve invoices within assigned scope.
- `SupportAgent`: view masked support information.
- `PlatformOperator`: operate infrastructure within admin scope.

RBAC is easy to manage when organizational functions are stable. However, roles can explode if used to represent every tenant, state, and relationship. Avoid creating thousands of roles solely to encode individual objects.

### 5.2. ABAC — Attribute-Based Access Control

ABAC evaluates attributes of the subject, resource, action, and environment.

Example conditions:

- Subject belongs to the Finance group.
- Resource belongs to the assigned tenant.
- Action is `invoice.approve`.
- Invoice is in `pending` state.
- Request originates from production with appropriate authentication assurance.

ABAC fits when permissions depend on multiple attributes. Manage attribute data sources, freshness, integrity, and handling of missing attributes.

### 5.3. ReBAC — Relationship-Based Access Control

ReBAC relies on relationships between subjects and resources, such as owner, workspace member, shared collaborator, or manager.

Examples:

- The creator can read their own drafts.
- Workspace members can view documents inside that workspace.
- Collaborators granted editor rights can edit a specific document.
- Project managers can approve changes within that project.

Relationships must be stored and checked in trusted sources. Never infer relationships from client-supplied IDs.

### 5.4. Combining models

Real systems often combine RBAC, ABAC, and ReBAC. Roles identify functional category, attributes constrain environment and tenant, and relationships determine access to specific objects.

Do not pick a model solely for popularity. Choose based on how permissions arise in business logic, auditability, and the ability to update policies safely.

## 6. Least Privilege and Default Deny Principles

Least privilege requires each subject to hold only the minimum permissions needed for its task. Default deny means any request not matching an allow policy must be rejected.

Application:

- Grant permissions at fine-grained actions rather than broad permissions when unnecessary.
- Scope by resource, tenant, project, and environment.
- Separate read, write, approve, export, and admin permissions.
- Do not grant production permissions to workloads serving only staging.
- Separate operator and approver privileges.
- Review excessive and ownerless permissions.
- Set expirations on temporary permissions.
- Revoke permissions when personnel, services, or integrations retire.

Example matrix:

| Subject | Resource | Allow | Deny |
|---|---|---|---|
| `BillingReader` | Invoices in assigned tenant | Read summary | Approve, delete, export all |
| `BillingApprover` | Pending invoices in scope | Approve | Change payment account |
| `SupportAgent` | Support ticket | Read masked fields | View secrets and full payment data |
| `NotificationWorker` | Notification topic | Consume | Read payment topic, administer broker |
| `DeploymentAgent` | Assigned workload | Deploy approved versions | Read customer data, modify cluster-wide policies |

Never use a generic internal role like `trusted-service` to allow all actions. Internal networks, service accounts, or mTLS only establish identity and channel; policies must still constrain actions.

## 7. Placing Enforcement Points Correctly

An enforcement point is the component that carries out authorization decisions. A design typically includes:

- **Policy Administration Point (PAP):** where policies are managed and approved.
- **Policy Decision Point (PDP):** where requests are evaluated against policies.
- **Policy Enforcement Point (PEP):** where actions are blocked or permitted.
- **Policy Information Point (PIP):** where attributes and relationships needed for decisions are supplied.

Components may be centralized, distributed, or hybrid. What matters is that the PEP sits in front of impactful actions and cannot be bypassed via another path.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as API PEP
    participant D as Policy PDP
    participant A as Attribute source
    participant R as Protected resource
    C->>P: Request action on resource
    P->>P: Verify authenticated subject
    P->>D: Subject, action, resource, context
    D->>A: Read trusted attributes and relationships
    A-->>D: Attributes
    D-->>P: Allow or deny
    alt Allow
        P->>R: Execute authorized operation
        R-->>P: Result
        P-->>C: Response
    else Deny
        P-->>C: Forbidden response
    end
~~~

If the PEP exists only at the gateway, callers may bypass the gateway by invoking services directly if network or routes allow. If the PEP exists only in the UI, APIs can still be called directly. If a database lets multiple services connect with one shared admin account, applications may inadvertently bypass data-layer permission boundaries.

## 8. Never Trust Client-Supplied Authorization Data

Clients can supply fields such as:

- `userId`, `ownerId`, `tenantId`, `accountId`.
- `role`, `isAdmin`, `isApproved`.
- `resourcePath`, `bucket`, `objectKey`.
- `scope`, `permission`, `organization`.
- Spoofed internal headers or altered query parameters.

These fields are untrusted inputs only. The server must:

1. Verify credentials and extract the subject from a trusted source.
2. Determine tenant and resource from controlled data.
3. Verify the relationship between subject and resource.
4. Check action and business state.
5. Use only attributes supplied by authorized sources.
6. Log the decision and appropriate correlation ID.

Do not let clients pick tenants simply by changing `tenantId`. If a user belongs to multiple tenants, the system must verify membership and permissions within the selected tenant.

## 9. Object-Level Authorization: BOLA and IDOR

Broken Object Level Authorization (BOLA) occurs when an application authenticates a user but fails to verify they have permission on a specific object. IDOR is a form of direct object access flaw, commonly appearing when altering an ID in a URL or request.

Example:

~~~http
GET /api/invoices/2048
Authorization: Bearer <user-token>
~~~

If the application checks only that the token is valid and queries invoice 2048, the user can swap the ID to view someone else's invoice.

Proper enforcement binds the query to subject and tenant:

~~~sql
SELECT invoice_id, amount, status
FROM invoices
WHERE invoice_id = :requested_invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

`authorized_tenant_id` must originate from a verified context and policy, not an arbitrary value sent by the client. If ownership or sharing relationships exist, the query or domain layer must verify them.

Testing must involve at least two subjects and two resources in different scopes. Test read, update, delete, export, attachments, history, and nested resources alike.

## 10. Function-Level Authorization

Broken Function Level Authorization occurs when users can invoke functions beyond their privileges. For example, a regular user calls an admin endpoint, switches HTTP methods, or sends requests directly even when the UI hides the feature.

Review:

- Admin routes and internal endpoints.
- Approve, refund, disable, delete, export, and impersonate functions.
- Different HTTP methods on the same resource.
- Bulk operations and batch endpoints.
- Legacy API versions or routes.
- GraphQL mutations and resolvers.
- Debug, support, and maintenance endpoints.
- Tasks invoked via queues or job APIs.

Every function needs its own policy by action and resource. Do not rely on one generic authentication middleware and assume every route shares the same permissions.

For instance, a user allowed to view an invoice is not allowed to issue a refund. A support agent may view transaction status without being allowed to change payout accounts.

## 11. Property-Level Authorization and Response Minimization

A subject may be permitted to read an object while being restricted to only certain fields. If an API returns the entire object and relies on the UI to hide fields, sensitive data has already been sent to the client.

Check permissions per property:

- User profiles: display name, email, phone number, identity documents.
- Invoices: totals, payment details, internal notes.
- Orders: addresses, customer data, internal status.
- HR records: salary, reviews, personal details.
- Cloud resources: secret references, policies, owners, and audit metadata.

Use response DTOs or projections based on permissions. Do not serialize raw entities containing sensitive fields. For updates, allow modifying only fields permitted by policy and business rules; check for mass assignment and over-posting.

Example: `SupportAgent` may view four order status fields but must not read payment tokens, full addresses, or internal notes. The API must construct a server-filtered response.

## 12. Tenant Isolation

In multi-tenant systems, the tenant is a vital security boundary. Bugs commonly appear when tenant context is pulled from untrusted requests, lost in background jobs, or omitted from caches and storage.

Controls:

- Determine tenant from verified memberships or issued workload contexts.
- Attach tenant constraints to all tenant-scoped data queries.
- Check tenant when reading object storage, caches, search indexes, and file exports.
- Never use tenant-less cache keys for tenant-dependent data.
- Attach tenant to events and re-verify at consumers.
- Never trust `tenant ID` inside a message if the producer is unauthenticated.
- Test cross-tenant read, write, delete, search, and export.
- Review cross-tenant admin/support access and log full audits.

A single database query missing a tenant predicate can expose data even when the API properly authenticated the user. Define enforcement across service layers, data access layers, and database policies fitting the architecture.

## 13. Service-to-Service Authorization

Each workload needs its own identity. The receiver verifies caller, audience, issuer, and credentials before applying policy.

Distinguish:

- Workload identity: which service is calling.
- User identity: on behalf of which user the action is performed.
- Delegation: within what scope the workload is authorized to act.
- Service permission: the workload's own permissions on resources.

Do not forward a broad token across every service. If delegation is needed, tokens need a specific audience, narrow scope, short lifetime, and clear actor/subject claims.

Example: Order Service has permission to create payment requests, not to read Payment Service's private keys or alter payment configurations. Payment Service still verifies order status, tenant, and business limits.

## 14. Authorization for Queues, Events, and Background Jobs

Asynchronous flows can lose user context or run after permissions were revoked. Never consider a message trusted solely because it arrived from an internal broker.

Each message or job should include:

- Verified producer identity.
- Event type and resource reference.
- Tenant context from a trusted source.
- Actor or initiating subject if acting on a user's behalf.
- Correlation ID and appropriate timestamp.
- Signature/MAC or provenance mechanism when required by the threat model.
- Consumer-side authorization rules.

Consumers must verify the producer and policy before causing side effects. For long-running jobs, permissions may have changed since enqueueing; define whether decisions are locked at enqueue time or re-evaluated at execution. For sensitive operations, re-checking permissions and business state immediately before acting is usually required.

Do not grant a worker read access to an entire topic just because it needs one event type. Scope topics, subscriptions, actions, and resources.

## 15. Authorization for Files, Object Storage, and Exports

Files are frequently overlooked because download endpoints are auto-generated or direct URLs are used.

Review:

- Upload permissions by tenant and document type.
- Read, preview, download, share, and delete permissions.
- Signed URLs with tight expiration, scope, and specific resource targets.
- Potential to alter object keys or paths to read others' files.
- Access rights on thumbnails, renditions, versions, and attachments.
- Bulk exports and archive generation jobs.
- Object metadata and public ACL access.
- Permissions of support tools and admin consoles.

A signed URL is a bearer capability: anyone holding the URL within its validity window can exercise its attached permissions. Avoid overly long expirations or broad prefix access when only one object is needed. Never log full signed URLs in logs or tickets.

When permissions are revoked, plan how to invalidate already issued URLs—such as short TTLs, proxied checks, or updating object access policies as supported by the platform.

## 16. Authorization in GraphQL, WebSockets, and Complex APIs

GraphQL may expose a single endpoint yet serve many queries, mutations, and nested resolvers. Checking permissions at the single endpoint is insufficient.

- Verify permissions inside resolvers or service layers for each object/action.
- Check nested relationships and field-level access.
- Limit query depth, complexity, and batch size to mitigate abuse.
- Ensure aliases and query batching do not bypass rate limits.
- Never return sensitive fields simply because the parent object is readable.

WebSockets and streaming maintain long-lived connections. Authenticate during the handshake, verify permissions for each subscription/channel, and handle token expiration, role changes, or session revocation throughout the connection lifecycle. Never assume permissions valid at socket open remain valid until close.

For gRPC, enforce authorization per method and resource, not just service name. For legacy API versions, ensure policies are not missed when new routes are added.

## 17. Confused Deputy and Delegated Permissions

A confused deputy occurs when a high-privilege component executes requests on behalf of a low-privilege subject without verifying original permissions. An intermediate service may inadvertently use its own credentials to access data or perform operations the caller is not permitted to perform.

Example: an Export Service has permission to read all data to generate reports. A user submits an export request with a `tenantId` they chose. If the service trusts that tenant ID and uses its own broad privileges, the user can export another tenant's data.

Controls:

- Bind the original actor/subject to the request.
- Verify the caller's permissions before exercising service privileges.
- Constrain resource and tenant using verified policies.
- Limit the scope of service credentials.
- Validate audience and delegation chains.
- Never accept arbitrary URLs, object keys, or resource IDs without verification.
- Audit both the original caller and the executing workload.

A service holding broad privileges needs stricter protective policies because it can become a privilege escalation path.

## 18. Policy Conflicts, Denies, and Error Handling

Multiple rules in a policy may match simultaneously. Define explicit conflict resolution and test it.

A common rule set:

- Default deny if no explicit allow rule matches.
- Deny takes precedence when mandatory deny rules apply.
- Allow rules apply only when all relevant conditions are verified.
- Missing attributes, data source failures, or unreadable policies must fail safely.
- Never fall back to broad default permissions when the PDP fails.

Conceptual logic:

~~~text
if subject is not authenticated:
    deny
if resource or action is unknown:
    deny
if required attributes cannot be verified:
    deny
if an explicit deny rule matches:
    deny
if an allow rule matches all required conditions:
    allow
otherwise:
    deny
~~~

Never let an exception in the policy engine turn into an allow. For low-sensitivity operations, the system may use short-lived controlled decision caches; for sensitive or high-impact actions, explicitly enforce denial when the PDP is unavailable.

## 19. Caching, Revocation, and Race Conditions

Authorization decisions may be cached to reduce latency, yet caches can retain stale permissions after a user is disabled, tenant membership is revoked, or resource ownership changes.

Cache keys must include every attribute affecting the decision—such as subject, action, resource, tenant, policy version, and relevant context. TTLs must match risk levels. Implement invalidation or versioning when policies or relationships change.

Race conditions can occur when permissions are checked and resource state changes before the operation completes (TOCTOU). For sensitive actions:

- Check policy and state within the same transaction when possible.
- Use optimistic concurrency or appropriate row-level locks.
- Re-verify state transitions before committing.
- Never rely on stale decisions if resource ownership just changed.
- Ensure retries do not turn a denied operation into an allowed one.

Example: an invoice is checked as pending, yet someone else approves it before the first request commits. The system must guarantee only one valid transition succeeds.

## 20. Protecting Admin Privileges and Support Access

Admin consoles and support tools often carry broad privileges, sometimes spanning multiple tenants. Treat them as high-impact boundaries.

Apply:

- MFA and step-up authentication for sensitive operations.
- Role separation across read-only, operator, approver, and security administrator.
- Just-in-time access and time-bound privileges.
- Multi-party approval for high-impact actions.
- Scoping tenant/resource access to tickets or tasks.
- Data masking when support does not need full values.
- Auditing for impersonation, exports, resets, disables, and policy changes.
- Break-glass procedures with expiration, owner, and post-incident review.

Impersonation must clearly display both the support actor and the represented user. Never log all actions solely under the impersonated user's identity, hiding which employee executed them.

## 21. Testing Authorization

Testing must verify both allow and deny cases. A test proving an authorized user can read their own data does not prove they cannot read someone else's.

### 21.1. Subject-resource-action matrix

Create a matrix covering key roles and resources:

| Subject | Resource | Action | Expected Result |
|---|---|---|---|
| Owner | Own resource | Read/update | Allow per policy |
| Owner | Another user's resource | Read/update | Deny |
| Viewer | Shared resource | Read | Allow |
| Viewer | Shared resource | Delete | Deny |
| Support | Assigned ticket | Read masked data | Allow |
| Support | Payment credential | Read | Deny |
| Worker A | Topic A | Consume | Allow |
| Worker A | Topic B | Consume | Deny |
| Tenant A user | Tenant B object | Export | Deny |
| Anonymous | Admin endpoint | Execute | Deny |

### 21.2. Test categories

- Authentication failure: missing, invalid, expired, or revoked credentials.
- Object-level: altering ID, owner, tenant, parent ID, or object path.
- Function-level: invoking methods or endpoints outside privileges.
- Property-level: requesting sensitive fields or submitting uneditable fields.
- Tenant isolation: cross-tenant access via API, cache, search, and export.
- Service identity: spoofed callers, wrong token audience, or overly broad scopes.
- Async: forged messages, replays, wrong tenant context, or permissions revoked before job execution.
- Admin/support: impersonation, bulk exports, and break-glass access.
- Policy errors: PDP timeout, missing attributes, policy version mismatch.
- Concurrency: ownership/state changing between check and commit.

Use test accounts and synthetic data in authorized environments. Never attempt to alter production permissions or access real customer data outside clearly authorized testing scopes.

## 22. Monitoring and Auditing Authorization

Logs should answer:

- Who or which workload made the request?
- Which action was requested?
- Which resource and tenant were affected?
- Which policy version or rule was evaluated?
- What was the allow/deny decision and classification reason?
- Did the actual action succeed?
- Which correlation ID links the services?

Monitor:

- Spikes in denies or access-denied responses by user, service, or endpoint.
- A subject accessing many out-of-baseline resources or tenants.
- First-time invocations of admin or export actions.
- Changes to roles, groups, relationships, and policies.
- PDP failures, attribute source failures, or stale cache decisions.
- Workloads calling new endpoints or out-of-scope resources.
- Impersonation and break-glass sessions.
- Jobs executing after the initiating subject's permissions were revoked.

Never log access tokens, passwords, private data, or full payloads in audit logs. Handle resource identifiers per data policies. Logs must have integrity protection, retention, and appropriate access controls.

## 23. Authorization at Boundary Review Process

When reviewing a service or data flow:

1. Identify protected resources and the impact of each action.
2. Map all boundaries from clients to services, queues, databases, storage, and vendors.
3. Inventory subjects, workload identities, roles, relationships, and tenant contexts.
4. Specify actions and resources for every API, method, resolver, job, and event.
5. Identify PDP, PEP, PIP, and policy sources.
6. Verify enforcement at resource-owning services and direct access paths.
7. Review object-level, function-level, property-level, and tenant isolation controls.
8. Check delegation, confused deputy risks, service tokens, and audiences.
9. Review caching, revocation, race conditions, and PDP failure handling.
10. Test the allow/deny matrix and alternative access paths.
11. Verify auditing, alerts, and provisioning/revocation workflows.
12. Record findings, owners, priorities, deadlines, and retest evidence.
13. Update diagrams and policies whenever endpoints, resources, or services change.

### Evidence table

| Item | Question | Evidence |
|---|---|---|
| Boundary inventory | Are all enforcement points listed? | Data flow and endpoint inventory. |
| Identity | How is the subject verified? | Token/certificate validation and workload identity. |
| Policy model | Are permissions expressed by subject/action/resource/context? | Policies and role/relationship model. |
| Enforcement | Can the PEP be bypassed? | Route maps, network paths, and direct-call tests. |
| Object access | Are owner and tenant checked? | Query constraints and BOLA tests. |
| Function access | Does every action have an appropriate policy? | Endpoint matrix and negative tests. |
| Property access | Are sensitive fields filtered server-side? | DTOs/projections and field-level tests. |
| Async | Do consumers verify producers and context? | Queue ACLs, event schemas, and consumer tests. |
| Delegation | Is the original actor preserved? | Delegation claims and audit records. |
| Failure mode | Do PDP errors lead to allows? | Fault injection and deny tests. |
| Lifecycle | How are stale permissions revoked? | Access reviews, revocation records, and cache invalidation. |
| Monitoring | Are access decisions traceable? | Audit events, alerts, and correlation. |

## 24. Practical Scenario

A multi-tenant document management platform serves multiple tenants. The API Gateway validates tokens and forwards requests to the Document Service. Document Service has permission to read all objects in storage. The `GET /documents/{id}` endpoint checks only that the user is logged in. A Background Export Worker consumes queue messages containing `tenantId` and a list of document IDs to create a ZIP archive.

A customer reports downloading another tenant's documents by changing the ID in the URL. Operations also discovers the Export Worker can build archives from any object key.

Analyze:

1. Where do authorization boundaries lie across the gateway, Document Service, database, storage, broker, and Export Worker?
2. Why is gateway authentication insufficient to protect document objects?
3. What checks are required for object-level and tenant-level authorization?
4. How should Document Service restrict its storage permissions?
5. How must Export Worker verify the producer, initiating subject, tenant, and each document?
6. If a user's membership is revoked after enqueueing an export, should the job proceed? How should policy decide?
7. How can cache keys and signed URLs keep stale permissions alive?
8. What negative tests and audit records are needed before deploying fixes?

An appropriate remediation derives tenant from verified membership, checks the user's relationship to each document inside Document Service, scopes queries and storage access by tenant, binds messages to verified producer identity and original actor, re-checks permissions before creating archives, scopes signed URLs by object and short TTL, and audits both requester and executing workload. Tests must prove a tenant A user cannot read, modify, delete, or export tenant B documents.

## 25. Common Mistakes

**Checking only login status.** Valid users can still access resources outside their permissions. Verify action and resource at enforcement points.

**Only hiding UI buttons.** Endpoints can still be called directly. Enforce policies on the server.

**Trusting client-supplied tenant ID or owner ID.** Clients can alter values. Derive context from trusted sources and check relationships.

**Enforcing authorization only at the gateway.** Services may be reachable via other routes or internally. Protect at the resource-owning service.

**Overly broad roles.** A generic `admin` or `internal-service` role invites excess privileges. Scope by action, resource, tenant, and context.

**Omitting field-level checks.** APIs may return sensitive fields in an object when users only need a subset. Filter responses on the server.

**Trusting queue messages.** Consumers can be abused via compromised producers or forged messages. Verify source and policy at the consumer.

**Using service credentials instead of user permissions.** Services can become confused deputies. Preserve actor context and constrain delegation.

**Caching permissions for too long.** Revoked permissions may remain accepted. Use appropriate TTLs, versioning, and invalidation.

**Failing open on policy engine errors.** Un-evaluated requests get allowed. Enforce default deny on protected operations.

**Ignoring secondary paths.** Exports, downloads, nested resources, and background jobs may bypass primary policies. Test all impactful paths.

## 26. Completion Criteria

A system demonstrates solid authorization at boundaries when it can prove:

- Authorization boundaries from clients to data stores and workers are inventoried.
- Subjects are verified via trusted identities.
- Policies clearly specify subject, action, resource, and context.
- Every sensitive action is protected at an unbypassable enforcement point.
- Permissions adhere to least privilege and default deny.
- Object-level, function-level, property-level, and tenant-level access are controlled.
- Service-to-service calls, queues, webhooks, and background jobs verify actor and producer.
- Delegation does not create confused deputies or out-of-scope access.
- PDP errors, missing attributes, stale caches, and race conditions behave safely.
- Admin, support, and impersonation access are controlled and audited.
- Tests cover allow, deny, cross-tenant, direct-call, and async paths.
- Logs enable decision traceability without exposing credentials or sensitive data.
- Processes exist to review, rotate, revoke, and update policies as systems change.

If a service cannot explain why a caller is permitted to perform an action on a specific resource, or if an alternate path bypasses the enforcement point, that is an authorization gap requiring remediation.

## Key Terms

- **Authorization:** deciding whether a subject is permitted to perform an action on a resource.
- **PEP:** Policy Enforcement Point, where requests are allowed or denied.
- **PDP:** Policy Decision Point, evaluating subject, action, resource, and context.
- **PAP:** Policy Administration Point, where policies are managed and approved.
- **PIP:** Policy Information Point, supplying attributes and relationships for decisions.
- **RBAC:** Role-Based Access Control.
- **ABAC:** Attribute-Based Access Control.
- **ReBAC:** Relationship-Based Access Control.
- **BOLA:** Broken Object Level Authorization.
- **IDOR:** Insecure Direct Object Reference lacking permission checks.
- **Tenant isolation:** isolating data and actions across tenants.
- **Least privilege:** granting only minimum required permissions.
- **Default deny:** denying by default when no explicit allow policy applies.
- **Confused deputy:** high-privilege component tricked into acting on behalf of an under-privileged caller.
- **TOCTOU:** Time-of-Check to Time-of-Use race condition where state changes between verification and execution.
- **Delegation:** authorizing one subject to act within a defined scope on another's behalf.
