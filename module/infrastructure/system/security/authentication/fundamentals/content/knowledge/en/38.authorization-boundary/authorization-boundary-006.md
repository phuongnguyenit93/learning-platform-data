# Tenant Context — Identifying and Protecting Tenant Context in Authorization
 
> **Chapter:** Authorization boundary  
> **Topic:** Tenant context

**Tenant context** is the context identifying the organization or data space on which a request operates—such as a school, enterprise, SaaS customer, or workspace. In a multi-tenant system, the same user may be an instructor in tenant A, a learner in tenant B, and have no access in tenant C. Therefore, successful authentication only tells you who the principal is; the system must still determine the selected tenant, verify membership, and evaluate permissions within that exact scope.

Tenant context is part of the authorization boundary. If the server trusts a client-supplied tenant ID without checking membership, or extracts tenant from a stale claim without verifying issuer/audience/scope, an attacker can access another tenant's data. This vulnerability commonly surfaces as cross-tenant access, insecure direct object reference (IDOR/BOLA), cache leakage, database queries missing a tenant predicate, or background jobs running in the wrong tenant.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module and focuses on modeling tenant context in authorization, determining trusted tenant sources, safely propagating context across layers, isolating data, and testing cross-tenant access. Learners must distinguish principal identity, tenant membership, tenant selection, and resource ownership, and understand that tenant context does not grant permissions by itself—it must be evaluated alongside active policies.

## 1. Learning outcomes

After this lesson, learners can:

1. Explain tenant context and its role in the authorization boundary.
2. Distinguish principal, tenant, membership, role, resource scope, and tenant selection.
3. Design how to determine the tenant from host, route, session, or token without trusting arbitrary client data.
4. Verify current membership and permissions whenever accessing tenant resources.
5. Prevent cross-tenant IDOR/BOLA, confused deputy, and tenant spoofing.
6. Safely propagate tenant context across API gateways, service-to-service calls, queues, and background jobs.
7. Design tenant isolation for databases, caches, object storage, search indexes, and analytics.
8. Handle accounts belonging to multiple tenants, tenant switching, support administration, and break-glass access.
9. Build a test plan for tenant boundaries, stale tokens, cache poisoning, and race conditions.

## 2. What is tenant context?

A tenant is an independent administrative boundary in an application sharing underlying infrastructure. Depending on the product, a tenant may be a school, enterprise, customer, workspace, or organization. Tenant context indicates which tenant scope a request is being processed within.

For example:

- An instructor holds instructor membership at school A;
- That same person is a learner at school B;
- That person has no membership at school C;
- An API request to a classroom must be processed within the tenant owning that class.

### 2.1. Tenant context is not user identity

Principal determines who is calling. Tenant context determines which organizational scope the request intends to act upon. These two pieces of information must be checked separately.

A token with subject user-123 does not mean user-123 can access every tenant. A request with tenant selector school-A does not prove the principal is a member of school A.

### 2.2. Tenant context is not an authorization decision

Tenant context helps establish scope. Authorization must still check:

- Is the principal's account active?
- Is membership in the tenant still valid?
- Does the role/permission permit the action?
- Does the resource belong to that tenant?
- Are additional conditions such as department, assignment, ownership, or resource status satisfied?

Successfully selecting a tenant must never be treated as sufficient to grant permissions.

## 3. Components of an authorization decision

An access decision in a multi-tenant system typically requires at least four categories of data:

| Component | Question | Example |
| --- | --- | --- |
| **Principal** | Who is making the request? | user-123 |
| **Tenant context** | Which scope is the request in? | school-A |
| **Action** | What do they want to do? | grade:read |
| **Resource** | Which object is affected? | class-42 / gradebook-7 |

Policies may also incorporate environment, device posture, time, risk signals, and account status. The outcome is ALLOW only when all mandatory conditions hold.

~~~mermaid
flowchart TD
    P["Authenticated principal"] --> C["Resolve tenant context"]
    C --> M["Verify membership"]
    M --> R["Resolve resource and tenant owner"]
    R --> A["Evaluate action + role + policy"]
    A --> D{"All conditions met?"}
    D -->|"Yes"| X["ALLOW within right tenant"]
    D -->|"No"| N["DENY"]
~~~

### 3.1. Critical invariant

For a request operating on a resource belonging to tenant T:

- Principal must be authenticated;
- Tenant context must be T;
- Principal must hold valid membership/authorization in T;
- Resource must actually belong to T;
- Role/permission must permit the action on the resource;
- Account and membership must still be active at decision time.

## 4. Tenant selection and tenant resolution

Users may actively choose a tenant, yet the server must verify that choice.

### 4.1. Common tenant sources

- Hostname/subdomain, e.g., school-a.example.com;
- URL path, e.g., /tenants/school-a/...;
- Header set by a trusted API gateway;
- Selected tenant in a server-side session;
- Claim in a token issued by a trusted issuer;
- Resource owner looked up from the database;
- Context determined by service-to-service credentials and policy.

Every source has limitations. Host or path may reflect client choice; token claims may be stale; resource IDs can be altered; headers can be forged if the gateway fails to strip incoming values. No single source is automatically trustworthy in every architecture.

### 4.2. Resolving tenant via server-side policy

A safe flow:

1. Authenticate the request and identify the principal.
2. Extract the tenant selector from the defined source.
3. Normalize and resolve the selector to an internal tenant record.
4. Verify the tenant exists and is active.
5. Verify the principal holds membership/authorization in the tenant.
6. Verify the resource belongs to the tenant when the request targets a resource.
7. Place the verified tenant context into the internal request context.
8. Authorization policy decides the action.

### 4.3. Do not trust tenant IDs from request bodies

Clients may pass tenant_id in the URL/body to pick a scope. The server must not treat this value as proof of membership. If a request changes tenant ID from A to B, the server must re-run resolution and membership checks; it must never reuse permissions checked for A.

## 5. Hostname, subdomain, and custom domains

SaaS platforms may use dedicated subdomains per tenant or customer-configured custom domains.

### 5.1. Subdomain resolution

If school-a.example.com maps to tenant A:

- Host must be parsed and canonicalized properly;
- Trust Host/forwarded host only from configured proxies;
- Block hosts not present in the domain registry;
- Look up verified domains and active tenants;
- Do not infer tenants merely by splitting hostname strings;
- Verify TLS certificates and domain ownership per workflow.

Do not use naive string checks like host.endsWith("example.com") without handling domain boundaries. A hostname such as example.com.attacker.invalid does not belong to example.com.

### 5.2. Custom domains

Custom domains must bind to tenants through ownership verification, DNS/TLS checks, and domain takeover prevention. When a domain is removed or expires, mapping caches must be invalidated and requests to that domain must stop resolving to the old tenant.

### 5.3. Forwarded host

Applications behind reverse proxies may receive Forwarded or X-Forwarded-Host. Trust headers only when created or overwritten by proxies inside the trust boundary. Proxies must strip client-sent headers. Never allow users to set forwarded host themselves to select another tenant.

## 6. Tenant context in tokens and sessions

Tokens may carry a tenant claim, but the claim is trustworthy only after the token is verified and remains consistent with current membership.

### 6.1. JWT tenant claim

A token may contain:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-123",
  "aud": "learning-api",
  "tenant_id": "school-a",
  "roles": ["instructor"],
  "iat": 1795334400,
  "exp": 1795338000
}
~~~

This is an illustrative example. APIs must verify signature, issuer, audience, lifetime, and required claims. Afterward, they must still verify tenant membership and resource scope per freshness policy. The tenant_id claim does not automatically prove access to every resource belonging to that tenant.

### 6.2. Single-tenant tokens vs. multi-tenant tokens

Tokens can be designed to bind to a single tenant to reduce confusion and limit blast radius. When a user switches tenants, the application mints a new context/token after verifying membership.

Tokens carrying multiple tenants/roles can be convenient, but grow large, are hard to revoke, and carry scope-confusion risks. If used, clearly determine which tenant is active in the request and verify corresponding membership/permissions.

### 6.3. Server-side sessions

A session may store the selected tenant. When tenant switching occurs:

- Verify membership in the new tenant;
- Update context server-side;
- Rotate session identifier or increment session version per policy;
- Clear old cached permission contexts;
- Prevent parallel tabs or concurrent requests from mixing tenants;
- Audit tenant switches for sensitive actions.

### 6.4. Stale claims and role changes

Membership can be revoked after a token is issued. APIs need short TTLs, introspection, authorization versions, or current policy lookups for sensitive actions. Refresh tokens do not make membership claims fresher if the authorization server still reads stale data.

## 7. Membership and roles within a tenant

A principal can belong to multiple tenants with different roles. Membership is a distinct relationship with its own status and lifecycle.

For example:

~~~text
Principal: user-123

Tenant school-A:
  membership: ACTIVE
  roles: [INSTRUCTOR]
  scope: [class-42, class-51]

Tenant school-B:
  membership: ACTIVE
  roles: [LEARNER]
  scope: [course-9]

Tenant school-C:
  membership: NONE
~~~

### 7.1. Membership state

Membership may be invited, pending, active, suspended, expired, or revoked. Only statuses permitted by policy may participate in authorization decisions.

### 7.2. Role scope

An instructor role in tenant A does not automatically apply in tenant B. A role may be scoped to specific classes, departments, or resources. Policies must evaluate effective permissions, including inherited rights and ABAC conditions.

### 7.3. Tenant owner/admin

A tenant administrator holds administrative privileges within a specific tenant. Never confuse a tenant admin with a platform/global admin. Global privileges require a separate role and approval path, carrying a much larger blast radius.

## 8. Resource ownership and preventing IDOR/BOLA

A common bug occurs when the server checks that a user is signed in without checking which tenant the resource belongs to.

Dangerous example:

~~~http
GET /api/gradebooks/gradebook-900
Authorization: Bearer <valid-token>
~~~

If the API simply loads gradebook-900 by ID without checking tenant owner and membership, a user in tenant A can guess an ID from tenant B and read its data.

### 8.1. Checking resource tenant

A safe query must combine the resource ID and the verified tenant:

~~~sql
SELECT *
FROM gradebooks
WHERE id = :resource_id
  AND tenant_id = :verified_tenant_id;
~~~

After retrieving the resource, continue verifying role/permission and scope. Never use a request-supplied tenant_id as verified_tenant_id.

### 8.2. Authorization at the service layer

Do not check permissions solely in controllers or the frontend. Domain/service layers must receive a verified context and verify resource/action. Internal call paths, GraphQL resolvers, export jobs, and admin endpoints must all pass through policy.

### 8.3. Returning errors safely

For sensitive resources, returning 404 instead of revealing whether a resource exists in another tenant can reduce enumeration. Whether choosing 403 or 404, response bodies, timing, and metadata must never leak data from another tenant.

## 9. Database isolation

Tenant isolation can be implemented using shared tables with a tenant key, separate schemas, or separate databases. Each option has operational trade-offs and risks.

| Model | How it works | What to protect |
| --- | --- | --- |
| Shared database/shared schema | All tenants share tables, each row has tenant_id | Every query must include tenant predicate; RLS and constraints |
| Shared database/separate schema | Each tenant has its own schema | Schema routing, migrations, and connection pooling |
| Separate database | Each tenant has its own database | Credential/database routing and multi-DB operations |
| Hybrid | Large tenants have separate DBs, small tenants share | Consistent policies across models |

### 9.1. Tenant keys and foreign keys

Multi-tenant tables should store tenant IDs and appropriate constraints. For relationships between two tables, composite foreign keys `(tenant_id, parent_id)` can prevent a record in tenant A from referencing a parent in tenant B.

### 9.2. Row-level security

Database RLS can provide an extra layer of defense. The application sets the tenant context within the transaction using a safe mechanism; RLS policies use that value to filter rows. Prevent connection pooling from leaking tenant context across requests and prevent application roles from unintentionally bypassing RLS.

### 9.3. Query helpers alone are not enough

Repository helpers that automatically append tenant predicates reduce mistakes, but do not replace constraints, RLS, code reviews, and tests. Raw SQL, migrations, admin queries, or analytics pipelines can bypass helpers.

## 10. Cache, object storage, and search indexes

Tenant isolation must be maintained everywhere data is stored or retrieved.

### 10.1. Cache keys

Cache keys must include tenant scope whenever data is tenant-dependent, for example:

~~~text
tenant:school-A:gradebook:gradebook-900
~~~

Never key solely by resource ID if IDs can collide or data is tenant-scoped. Cache invalidation when tenant membership/roles change must follow policy.

### 10.2. Shared caches and cache poisoning

Do not allow clients to set cache namespaces themselves. Tenant context must be verified before building keys. If a reverse proxy caches responses by URL while ignoring tenant/session, private data can be served to another tenant.

### 10.3. Object storage

Object keys/prefixes should include tenant references, though prefixes are not authorization. Use bucket/policy permissions or signed URLs with appropriate scope, TTL, and audience. Never allow clients to choose an object path and treat the path as proof of permission.

### 10.4. Search indexes and analytics

Search queries must enforce mandatory server-side tenant filters rather than relying on client-sent filters. Exports, reporting, data lakes, and analytics pipelines must also preserve tenant lineage. Aggregated data can still be sensitive if information about a small tenant can be inferred.

## 11. Propagating tenant context across services

In microservice architectures, tenant context frequently crosses gateways, service-to-service calls, event buses, and background workers. These boundaries are prone to spoofing or losing context.

### 11.1. Gateway

The gateway authenticates tokens and resolves tenants per policy. Internal headers such as X-Verified-Tenant are created only by a trusted gateway after stripping any same-named headers sent by clients. Downstream services trust this header only if the gateway's connection and identity are authenticated, such as via mTLS or workload identity.

### 11.2. Service-to-service

When service A calls service B:
- Authenticate A's workload/service identity;
- Determine tenant context from the verified request;
- Verify service A is permitted to act on behalf of that tenant;
- Propagate tenant context as signed metadata or over a trusted internal channel;
- Service B still validates scope and action per its own policy.

Do not rely on a simple shared secret/header that any workload could set to spoof a tenant.

### 11.3. Delegation and confused deputy

A broadly privileged service can inadvertently use its own rights to access another tenant's resources at a caller's request. Services must distinguish their workload privileges from permissions delegated from the original principal. Never let callers arbitrarily select a tenant and then have the service execute using privileged credentials.

### 11.4. Queues and events

Messages should carry the necessary tenant reference, principal/actor reference, purpose, and correlation ID. Consumers authenticate producers and verify tenant scope; do not trust payloads merely because a message sits in a queue. For delayed events, membership may have changed, so sensitive actions must check current state when processing.

## 12. Background jobs and scheduled tasks

Background jobs often run after the initial request finishes. If a job stores only a resource ID without storing tenant context, it may access the wrong tenant or exercise excessive privileges.

A job record should attach:
- Verified tenant reference;
- Actor/requester or workload identity;
- Action/purpose;
- Resource references;
- Creation and expiration timestamps;
- Policy/authorization context requiring re-verification;
- Correlation ID and idempotency key.

When the job executes, verify the tenant is active, resource ownership holds, and current permissions remain valid. For sensitive exports, if the actor lost membership before the job ran, policy must decide whether to cancel the job or require new approval.

## 13. Safe tenant switching

A user may pick a different tenant from a menu. This is a context transition affecting every subsequent request.

### 13.1. Switching workflow

1. Receive tenant selector from the client.
2. Resolve the selector to a tenant record.
3. Verify the account is active and the principal holds membership in the tenant.
4. Verify the tenant is active and not suspended.
5. Update the server-side session/context or issue a newly scoped token.
6. Clear cached permissions of the old tenant.
7. Ensure parallel requests do not mix contexts.
8. Audit the event and respond with the current tenant.

### 13.2. Do not merely switch a dropdown

Changing the tenant name on the frontend does not alter authorization state. Every API request must carry or reference a verified context; the backend must re-verify membership and resource scope.

### 13.3. Multi-tab and race conditions

If two browser tabs share one session while selecting different tenants, a session-wide tenant selector can cause cross-contamination. Use per-request/per-tab context or separate token/session scopes depending on architecture. Whichever approach is chosen, the server must bind each request to the right tenant and prevent races from causing cross-tenant access.

## 14. Support administration and platform administrators

Support staff or platform admins may need to assist multiple tenants. These privileges carry a large blast radius and must never rely on caller-supplied tenant context.

### 14.1. Scoped support access

- Grant tenant access only for specific cases;
- Record requester, approver, tenant, purpose, and duration;
- Require step-up for sensitive actions;
- Restrict read/write permissions to the task;
- Write detailed audits and notify tenants per policy;
- Automatically expire and revoke temporary sessions/roles.

### 14.2. Break-glass

Platform-level break-glass access requires dedicated credentials, approval/dual control, short duration, independent monitoring, and drills. Never use a single long-lived global admin token for routine support tasks.

### 14.3. Do not use support roles to bypass tenant isolation

Support staff may be permitted to access certain tenants per policy, yet every request still needs scope, purpose, and auditing. Never build a global bypass like `is_support=true` that skips all tenant checks.

## 15. Tenant context in SSO and federation

An IdP may authenticate users and send group/tenant claims, yet the RP must verify trust and mappings.

### 15.1. Verifying tokens/assertions

For OIDC, verify signature, issuer, audience, nonce, lifetime, and subject. For SAML, verify signature, issuer, audience restriction, recipient/destination, time conditions, and replay protection. Only then interpret claims.

### 15.2. Tenant claim mapping

Never trust a tenant_id or groups claim merely because the field name looks right. Requirements:
- Allowlist issuers and clients;
- Map claims by issuer + subject;
- Authoritative tenant registry;
- Verify active tenant status;
- Verify current membership or appropriate freshness;
- Allowlist role mappings;
- Handle stale claims and account deprovisioning.

### 15.3. JIT provisioning

If the RP creates membership on first SSO login, explicit policies must govern tenant mapping and default roles. Never allow users to pick an arbitrary tenant from claims or requests. JIT must not turn a valid IdP login into access across all tenants.

## 16. Tenant context and authorization caching

Authorization decisions can be cached for performance. Mis-scoped caches can leak data.

### 16.1. Complete cache keys

A decision cache key may require:
- Principal ID;
- Verified tenant ID;
- Action;
- Resource ID/type;
- Authorization version;
- Policy version;
- Context attributes affecting the decision.

Omitting tenant from the cache key allows an ALLOW decision for tenant A to be reused in tenant B.

### 16.2. Invalidation

When membership, roles, tenant status, or resource ownership change:
- Increment authorization version;
- Invalidate caches by principal/tenant;
- Emit events via outbox;
- Enforce a maximum TTL for stale decisions;
- Perform online checks for sensitive actions.

### 16.3. Do not cache overly broad decisions

An ALLOW result for course:read does not mean permission to read every course. Resource-specific authorization must bind resource ID and tenant. Avoid caching a single global boolean per user.

## 17. Threat model for tenant context

| Threat | Attacker goal | Controls |
| --- | --- | --- |
| Tenant spoofing | Send another tenant ID to access data | Server-side resolution and membership verification |
| IDOR/BOLA | Guess resource IDs from another tenant | Resource ownership + tenant predicate |
| Host header injection | Forge host to select tenant | Trusted proxies, domain registry, and canonicalization |
| Forwarded header spoofing | Forge forwarded host/tenant | Proxy strips client headers and authenticates gateway |
| Stale token claims | Exploit outdated membership/roles | Versioning, introspection, and freshness checks |
| Cache leakage | Reuse cached decisions/data of another tenant | Tenant-aware cache keys and invalidation |
| SQL omission | Query missing tenant filter | RLS, composite constraints, and query reviews |
| Confused deputy | Privileged service acts on caller's behalf | Delegation, workload identity, and scope checks |
| Queue tampering | Alter tenant inside message | Authenticated producer, integrity, and consumer validation |
| Background job drift | Job executes after membership revoked | Recheck current state at execution time |
| Support bypass | Support accesses any tenant | Justification, scoped JIT, and auditing |
| Cross-tenant token reuse | Tenant A token used in tenant B | Audience/scope/tenant binding and policy |
| Switching race | Concurrent requests mix tenant contexts | Per-request/per-tab context and transaction binding |

## 18. Pseudocode for tenant resolution and resource authorization

~~~text
authorize_request(request):
    principal = authenticate_request(request)
    require principal exists
    require principal.account_status == ACTIVE

    selector = resolve_tenant_selector_from_trusted_source(request)
    tenant = tenant_registry.lookup(selector)
    require tenant exists
    require tenant.status == ACTIVE

    membership = membership_store.get(
        principal.id,
        tenant.id
    )
    require membership exists
    require membership.status == ACTIVE

    resource = resource_store.load(request.resource_id)
    require resource exists
    require resource.tenant_id == tenant.id

    decision = policy_engine.evaluate(
        principal = principal,
        tenant = tenant,
        membership = membership,
        action = request.action,
        resource = resource,
        context = trusted_request_context(request)
    )

    require decision == ALLOW
    return execute_action_with_verified_tenant(
        principal,
        tenant,
        resource,
        request
    )
~~~

This pseudocode illustrates check ordering. Real implementations must handle transaction isolation, resource lookups that do not leak cross-tenant existence, caching/versioning, service delegation, and re-verifying permissions at commit time for sensitive actions.

## 19. Testing tenant context

Test in staging with at least two independent tenants, users with distinct memberships, and mock resources. Never use real customer data.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Valid membership | User A accesses tenant A resource | ALLOW if role/action valid |
| No membership | User A selects tenant C with no membership | DENY |
| Wrong tenant ID | Change tenant A to B in body/query | DENY if no membership |
| Cross-tenant IDOR | Use resource ID belonging to tenant B while in tenant A | No data returned; DENY/404 per policy |
| Resource ownership | Resource has tenant_id mismatching context | DENY |
| Host spoof | Send forged Host/forwarded host | Rejected or resolved per proxy trust |
| Domain suffix | Host example.com.attacker.invalid | Does not map to tenant example.com |
| Custom domain | Domain removed from tenant | Stops resolving to old tenant |
| JWT claim | Tenant A token used at tenant B | DENY |
| Stale membership | Membership revoked after token issuance | Denied within SLA |
| Role scope | Instructor A accesses unassigned class | DENY |
| Multi-tenant user | User has different roles in A and B | Applies role matching the active tenant |
| Cache isolation | A's ALLOW cached, then B requests | A's decision is not reused |
| Cache invalidation | Membership revoked | Cache invalidated within SLA |
| RLS | Query omits tenant predicate | Database policy still blocks other tenants' rows |
| Composite FK | Record A references parent B | Constraint rejects |
| Object storage | Signed URL used for another tenant | Not issued or access fails |
| Search | Query omits client-side tenant filter | Server enforces mandatory tenant filter |
| Service-to-service | Service forges tenant header | Downstream rejects if source untrusted |
| Queue event | Message carries invalid tenant | Consumer rejects or quarantines |
| Background job | Membership revoked before job executes | Job canceled/blocked per policy |
| Tenant switch race | Two parallel requests pick different tenants | No context mixing |
| Support access | Support lacks valid case/approval | DENY |
| SSO mapping | Claim from non-allowlisted issuer | Membership not created |
| Deprovision | Tenant/user suspended | Sessions and permissions handled within SLA |

### 19.1. Security invariants

- Clients cannot self-select a tenant and gain permissions merely by changing an ID;
- Every tenant-owned resource is verified against the verified tenant context;
- Membership and roles are verified within the proper scope;
- Caches, queues, storage, and service-to-service calls preserve tenant boundaries;
- Stale token claims never override current membership state;
- Tenant switching never reuses authorization decisions from the previous tenant;
- Support and platform admins access only within scope, purpose, and duration;
- Data or metadata of other tenants is never leaked via errors, caches, or search.

## 20. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting tenant_id from request body | Tenant spoofing and cross-tenant access | Resolve server-side and check membership |
| Checking only that user is signed in | User reads other tenants' resources | Check principal + tenant + resource + action |
| Querying by resource ID alone | IDOR/BOLA | Tenant predicate and ownership check |
| Naive host string parsing | Forged host maps to wrong tenant | Canonicalization, exact domain registry |
| Trusting client-sent forwarded headers | Attacker selects tenant via proxy metadata | Trusted proxy chain |
| Trusting JWT claims indefinitely | Outdated membership still grants rights | Freshness/versioning/introspection |
| Cache key missing tenant | Data/ALLOW leakage | Tenant-aware cache keys |
| Background job not storing tenant | Job executes in wrong scope | Persist verified context and recheck |
| Service holding overly broad self-permissions | Confused deputy | Delegation and caller scope |
| Global support bypass | Tenant boundaries rendered ineffective | Scoped JIT, approval, and auditing |
| Filtering only in frontend | Direct API calls still cross boundaries | Server-side authorization |
| RLS using unreset session variables | Previous request context leaks to next request | Transaction-local settings and pool hygiene |
| Tenant switch updates only UI | Backend retains old context/permissions | Server-side context transition |
| Ignoring out-of-order events | Revoked permissions resurrected | Versioning and reconciliation |

## 21. Production checklist

1. **Tenant model:** Are tenant, principal, membership, role, and resource scope clearly defined?
2. **Resolution:** Which tenant selector sources are trusted and how are they canonicalized?
3. **Membership:** Does every request verify active membership in the tenant?
4. **Resource ownership:** Is the resource verified to belong to the right tenant?
5. **Authorization:** Are action, role, permission, and ABAC conditions evaluated server-side?
6. **Host/domain:** Do hosts, custom domains, and forwarded headers have clear trust boundaries?
7. **Token/session:** Are tenant claims, audience, issuer, freshness, and tenant switching handled?
8. **Database:** Are tenant predicates, RLS, composite FKs, and connection pool isolation verified?
9. **Cache:** Do keys include required tenant/principal/resource/version; does invalidation have an SLA?
10. **Storage/search:** Do object storage, signed URLs, search, and analytics enforce tenant filters?
11. **Service boundary:** Are gateway/workload identities authenticated; can internal tenant context be spoofed?
12. **Queue/job:** Are message integrity, tenant references, and execution-time reauthorization enforced?
13. **Support:** Does support access enforce scope, purpose, approval, TTL, and auditing?
14. **Federation:** Are OIDC/SAML claims verified and mapped per issuer/tenant?
15. **Lifecycle:** Do tenant suspension, membership revocation, and deprovisioning propagate to sessions/tokens/caches?
16. **Observability:** Are metrics/alerts configured for cross-tenant denies, tenant mismatches, and policy failures?
17. **Testing:** Are IDOR/BOLA, spoofed hosts, stale claims, cache leakage, races, and background jobs tested?

## 22. Scenario exercise

A learning platform serves multiple schools. Its API accepts tenant_id from the request body and validates JWTs solely on signature and expiry. The gradebooks table has an id column, yet queries filter only by id without tenant_id. The cache uses key gradebook:<id>. A background export job stores only the gradebook ID. Users can belong to multiple schools and switch tenants via a dropdown.

**Tasks:**

1. Identify at least **eight vulnerabilities** that could lead to cross-tenant access or data leakage.
2. Redesign tenant resolution using domain/session/token and membership.
3. Write a resource query with a tenant predicate and propose constraints/RLS.
4. Design cache keys and invalidation when membership/roles change.
5. Specify metadata to store in background jobs and execution-time reauthorization conditions.
6. Describe safe tenant switching in multi-tab scenarios.
7. Write tests for forged tenant IDs, IDOR, stale JWTs, cache leakage, and queue tampering.

**Reference hints:** tenant ID from body is only a selector; resolve and check membership server-side; verify resource owner; tenant-aware cache keys; jobs store verified tenant and actor and recheck; switching binds clear context per request/session; JWT claims require freshness policies.

## 23. Key takeaways

- **Tenant context** identifies the organizational scope of a request; it neither proves identity nor grants authorization on its own.
- Principal, tenant, membership, role, action, and resource must be verified separately and then combined in policy.
- Tenant selectors from host, path, header, or token are only inputs that must be resolved and verified server-side.
- Every resource must be checked for tenant ownership to prevent IDOR/BOLA and cross-tenant data leakage.
- Tenant boundaries must hold end-to-end across databases, caches, object storage, search, service-to-service calls, queues, and background jobs.
- Multi-tenant users require separate roles/memberships per tenant; tenant switching must transition context safely and evict stale caches.
- OIDC/SAML claims require issuer/audience/signature and freshness validation; stale claims do not replace current membership.
- Support and platform admins require scoped access, purpose, approval, TTL, and auditing; no global bypasses.
- Tenant suspension or membership revocation must propagate to sessions, tokens, caches, and jobs within a verifiable SLA.

Tenant context is safe when the system always knows **which principal is acting, which tenant the request belongs to, that the resource truly belongs to that tenant, and which policy permits the action**. Enforcing these conditions consistently across every layer prevents a tenant-selection mistake or guessable resource ID from becoming a cross-organization data breach.
