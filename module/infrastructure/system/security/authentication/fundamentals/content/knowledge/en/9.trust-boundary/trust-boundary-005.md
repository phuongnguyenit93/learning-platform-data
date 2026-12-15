# Tenant and Tenant — Trust Boundaries in Multi-Tenant Systems

> **Chapter:** Trust boundary  
> **Topic:** Tenant and tenant  
> **Scope:** This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, focusing on identity authentication, credentials, tokens, sessions, and identity federation. A tenant is an organizational domain with distinct data, members, and policies; a tenant context is the runtime context that the server must establish and enforce securely on every request.

## 1. What Is a Tenant and Why Is It a Trust Boundary?

A **tenant** is an independent organization, customer, workspace, or usage domain within an application serving multiple organizations. Each tenant can have its own members, resources, roles, configurations, login domains, and security policies. A multi-tenant application shares parts of its infrastructure across many tenants, yet must keep each tenant's data and access rights strictly isolated.

For example, consider a learning platform serving two companies, Alpha and Beta. Both have a user with username **lan**, both create a course with display code **SEC-101**, and each has its own administrators. Lan in Alpha must never view grades, profiles, or internal materials belonging to Beta simply because both organizations share the same application.

In this lesson, two related concepts must be distinguished:

- **Tenant entity:** the persistent record representing the organization/workspace, with a stable internal ID, status, configuration, and lifecycle.
- **Tenant context:** the tenant within which a request, session, or job is currently operating. This is runtime state determined and verified by the server, not an arbitrary string the client can set unilaterally.

The two concepts are related but not identical. One person may belong to multiple tenants; the tenant entity exists independently, whereas the tenant context is chosen for each access attempt. **Identifying a tenant does not mean a user has permissions within that tenant.**

### Learning Objectives

After this lesson, learners will be able to:

1. Explain a tenant as an isolated domain of data, identity, and policy.
2. Distinguish tenant ID, tenant slug, tenant membership, and tenant context.
3. Design tenant resolution from host, URL, or SSO without blindly trusting client data.
4. Keep tenant context consistent from authentication down to database, cache, queue, storage, and APIs.
5. Detect and prevent cross-tenant access, IDOR/BOLA, cache leakage, and confused deputy bugs.
6. Build tests proving that tenant A cannot read or modify tenant B's resources.

## 2. Data Model: Tenant, Account, Membership, and Resource

Tenants should not be conflated with user accounts. One account can belong to multiple tenants, and one tenant can contain multiple accounts. A typical model:

~~~text
Tenant
  id = tenant-alpha
  state = ACTIVE
  policy = policy-alpha

Account
  id = account-1742
  credential(s) = passkey, password, ...
  profile = ...

Membership
  account_id = account-1742
  tenant_id = tenant-alpha
  roles = [LEARNER]
  state = ACTIVE

Resource
  id = course-SEC-101
  tenant_id = tenant-alpha
  owner / ACL = ...
~~~

| Component | Meaning | Security Question |
| --- | --- | --- |
| **Tenant** | Organization or workspace | Is the tenant active? Which policies apply? |
| **Account** | Internal login account | Who controls the account's credentials? |
| **Membership** | Account's participation in a tenant | Is the account still a member? Which roles does it hold in this tenant? |
| **Tenant role** | Role scoped to one tenant | Does the role authorize the specific action and resource? |
| **Tenant context** | Active tenant selected for a request/job | Has the server resolved and verified context from a trusted source? |
| **Resource** | Data belonging to a tenant | Does the resource belong to the tenant context and does the actor have permission? |

For instance, Lan is a single internal account who joins Alpha as `LEARNER` and Beta as `INSTRUCTOR`. Do not attach one global role directly to the account and apply it everywhere. Roles must be evaluated within the **membership of the active tenant**.

### Identifiers Do Not Grant Permissions

A tenant ID, tenant slug, or resource ID is merely a reference value. Knowing an ID does not prove the caller has permission. Unpredictable UUIDs hinder sequential enumeration but never replace authorization.

A request like `GET /tenants/tenant-beta/grades/123` must be verified step-by-step: authenticated account, valid membership in Beta, permission to read grades, and confirming the resource actually belongs to Beta—never solely because the URL includes a valid tenant ID.

## 3. Choosing a Data Isolation Model

The storage model affects how tenant boundaries are enforced. No single model fits every scale; choices must balance isolation, operations, cost, recovery, and compliance.

| Model | Organization | Advantages | Risks / Controls Required |
| --- | --- | --- | --- |
| **Shared database, shared schema** | Multiple tenants share tables; each row carries `tenant_id` | Low cost, simple deployment and unified upgrades | Every query must be tenant-scoped; one missed filter can leak cross-tenant data. |
| **Shared database, schema per tenant** | Each tenant has a separate schema in one database | Separates namespaces and schema-level privileges | Complex migrations, dynamic connection routing, DB permissions, and backups. |
| **Database per tenant** | Each tenant has a dedicated database | Stronger data and backup isolation | Higher cost, connection pooling, migrations, monitoring, and multi-DB operations. |
| **Hybrid** | Tenants grouped or tiered onto different models | Flexible for customers with special requirements | Must manage multiple execution paths and consistent validation. |

In a shared schema, `tenant_id` must exist in every tenant-scoped table and participate in keys, queries, indexes, and foreign keys. Database constraints help reduce the risk of application bugs linking resources across tenants.

With separate schemas or databases, application-layer tenant context verification is still mandatory. Routing to the wrong database or selecting the wrong schema from request input carries equivalent risk. Physical or logical database isolation is defense-in-depth, not a replacement for authentication and authorization.

## 4. Where Is Tenant Context Resolved From?

Tenant context is usually resolved when a request enters the system. Sources may include hostname, subdomain, path, UI workspace selection, or IdP claims. Every source requires validation.

### 4.1. Hostname and Custom Domains

Example:

~~~text
alpha.learning.example   -> tenant-alpha
beta.learning.example    -> tenant-beta
learn.alpha-corp.example -> tenant-alpha (verified custom domain)
~~~

The server can map normalized hostnames to internal tenant IDs via a system-managed registry. Reverse proxies and the `Host` header must be handled properly: trust only configured proxies and never let clients spoof forwarded hosts to select tenants. Custom domains require domain-ownership verification before activation; when removed, invalidate mappings and related caches.

Never take an arbitrary `Host` string and auto-create a tenant. If a hostname is not in the valid registry, reject the request or route to a safe tenant-selection flow.

### 4.2. Tenant Slug in URL

For example, path `/t/alpha/courses` shows the user which workspace they are in. A slug is a **selector**, not a credential. The server looks up the slug in the registry, resolves the internal tenant ID, and verifies membership and permissions.

If a user edits `alpha` to `beta`, the server must verify they hold rights in Beta. Never assume that a valid session in Alpha grants access to other slugs.

### 4.3. Tenant Selected in UI

A user may pick a workspace from a list. The UI sends the selection to the server, which must verify active membership. Never store the selection in local storage and treat it as a trusted security context. The server can persist the active tenant in the session or issue a tenant-scoped token after verification.

### 4.4. Tenant Claims from IdP

An IdP may return organization, group, or tenant claims. The RP uses claims only after verifying the token/assertion, issuer, audience, signature, lifetime, and mapping contract. Confirm what the claim actually represents: email domain, group, verified organization, or internal tenant. Never infer membership solely because an email ends with `@alpha.example`.

### 4.5. Client-Sent Headers

A header such as `X-Tenant-Id` may serve as an API selector, yet remains untrusted input. The server must check it against membership and policy. If an architecture uses a gateway to inject a verified tenant header, the gateway must strip client-supplied headers of the same name before inserting the trusted value; downstream services must accept traffic only over authenticated internal channels.

**General rule:** the client may request which tenant to select; the server decides which tenant context is permitted.

## 5. Authentication, Tenant Resolution, and Authorization Are Three Separate Steps

A secure flow must never blur these three stages:

1. **Authentication:** verify the account via password, passkey, MFA, certificate, or IdP result.
2. **Tenant resolution:** establish the request's tenant context from a valid source.
3. **Authorization:** verify membership, roles, permissions, and resource relationships within that tenant.

~~~mermaid
flowchart TD
    A["Client request"] --> B["Verify session/token"]
    B --> C{"Valid principal?"}
    C -- "No" --> X["401 / reject"]
    C -- "Yes" --> D["Resolve tenant selector"]
    D --> E{"Tenant valid and active?"}
    E -- "No" --> Y["Reject"]
    E -- "Yes" --> F["Check principal's membership"]
    F --> G{"Membership active?"}
    G -- "No" --> Y
    G -- "Yes" --> H["Load resource in tenant context"]
    H --> I["Check action + resource permission"]
    I --> J{"Allowed?"}
    J -- "No" --> Z["403 / reject"]
    J -- "Yes" --> K["Execute and audit"]
~~~

A session proves an account authenticated, not that it belongs to every tenant. Nor does membership grant every permission: a `LEARNER` member can view assigned courses without being allowed to modify tenant settings.

### Example

Lan authenticated with a passkey and holds membership in Alpha. Lan sends a request selecting Beta. The passkey authentication remains valid for Lan's account, yet the server must check Beta membership. Without membership, the request is denied before querying Beta's data.

If Lan holds membership in Beta as a `LEARNER`, a request to delete Beta users must still be rejected at authorization. **Strong authentication does not elevate roles.**

## 6. Tenant Context Must Be Established Once and Propagated Consistently

For each request, the server should construct an immutable context—or one mutable only through controlled transitions:

~~~text
TenantContext {
  tenantId: tenant-alpha
  actorAccountId: account-1742
  membershipId: membership-882
  roles: [LEARNER]
  policyVersion: tenant-policy-v4
  requestId: req-...
}
~~~

This is a conceptual structure. Never let any handler read a different tenant ID from the body and overwrite the verified context. Switching tenants requires a new resolution and membership check, producing a new request/session context appropriately.

A request lifecycle may look like:

1. Verify session/token and extract the principal.
2. Resolve the selector to an internal tenant ID.
3. Verify the tenant is active and the principal holds membership.
4. Construct `TenantContext` containing tenant ID, actor, membership, and policy version.
5. Pass context explicitly to services/repositories as parameters or a request-scoped dependency.
6. Verify resource ownership and permissions right before executing the operation.
7. Write audit logs with the verified tenant ID and actor ID.

Never use global or static mutable variables to store the current tenant in a concurrent server. Requests A and B may interleave on the same thread pool or coroutine; shared state can be overwritten and cause cross-tenant leakage.

### Example of a Shared-Context Bug

~~~text
Request A: set currentTenant = Alpha
Request B: set currentTenant = Beta
Request A: query courses using currentTenant
           -> accidentally queries Beta
~~~

Use framework-managed request-scoped context, explicit parameter passing, or context-local mechanisms with strict lifecycle cleanup. For async jobs, never rely on `ThreadLocal` state surviving thread-pool reuse.

## 7. Database Isolation: Embed Tenant in Queries and Constraints

In a shared schema, the straightforward rule is that every tenant-scoped table includes `tenant_id` and every query filters by the verified context.

~~~sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    state TEXT NOT NULL
);

CREATE TABLE memberships (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    account_id UUID NOT NULL,
    state TEXT NOT NULL,
    UNIQUE (tenant_id, account_id),
    UNIQUE (tenant_id, id)
);

CREATE TABLE courses (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    id UUID NOT NULL,
    title TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE lessons (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    course_id UUID NOT NULL,
    title TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, course_id)
      REFERENCES courses (tenant_id, id)
);
~~~

The key benefit of composite foreign keys: a lesson in Alpha cannot reference a course in Beta merely by supplying Beta's `course_id`. The database checks both `tenant_id` and `course_id`. Likewise, links among users, projects, invoices, or documents should carry tenant scope in their keys.

Queries must incorporate tenant context:

~~~sql
SELECT id, title
FROM courses
WHERE tenant_id = :verified_tenant_id
  AND id = :requested_course_id;
~~~

`:verified_tenant_id` must originate from the server-established `TenantContext`, never directly from an unchecked JSON body or query string.

### 7.1. Per-Tenant Unique Constraints

If every tenant can have a user named `lan`, a global unique constraint on username breaks business rules. Instead, you may need:

~~~sql
CREATE UNIQUE INDEX uq_username_per_tenant
ON tenant_login_names (tenant_id, canonical_username)
WHERE active = TRUE;
~~~

Similarly, course codes or invoice numbers may be unique per tenant rather than globally. Define namespaces before designing unique keys.

### 7.2. Row-Level Security

Some databases support Row-Level Security (RLS). Policies can restrict rows based on a transaction-scoped tenant context:

~~~sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;

CREATE POLICY courses_tenant_isolation
ON courses
USING (tenant_id = current_setting('app.tenant_id')::uuid)
WITH CHECK (tenant_id = current_setting('app.tenant_id')::uuid);
~~~

This is a conceptual PostgreSQL example; you must check table owners, roles with `BYPASSRLS`, superusers, variable assignment, connection pools, and all related tables. RLS is not automatically safe if the application can set arbitrary tenant IDs on the DB session.

With connection pooling, tenant settings must be transaction-scoped and properly reset before returning connections to the pool. Avoid session-level state leaking from prior requests, and test connection reuse across tenants A and B.

### 7.3. Database Constraints Are Layered Defense

The application layer must still enforce authorization, while database composite foreign keys, unique constraints, RLS, and least-privilege DB roles reduce the impact of code bugs. Avoid running all user requests through a database role that bypasses every policy unless strictly necessary.

## 8. Authorization Must Check Both Tenant and Resource

A frequent mistake is checking tenant membership and then trusting any submitted resource ID. That still leads to **Broken Object Level Authorization (BOLA/IDOR)**.

API example:

~~~http
GET /api/tenants/tenant-alpha/invoices/invoice-900
Authorization: Bearer <token>
~~~

The server must verify:

- The token is valid, has the right issuer/audience, and has not expired.
- Tenant context resolves to `tenant-alpha`.
- The principal has active membership and the tenant state permits access.
- `invoice-900` actually belongs to `tenant-alpha`.
- The principal has permission to read this invoice per role/ownership/ACL.

If `invoice-900` belongs to `tenant-beta`, the server must never return it merely because the ID exists. It may return `404` to hide existence per policy, but the essential invariant is blocking unauthorized actions.

Never fetch an invoice solely by ID and return it directly. Query by both tenant ID and resource ID, then check action permissions for the actor. Tenant filtering in repositories lowers error rates, while authorization remains required at the service/domain layer.

## 9. Tokens, Sessions, and Tenant Scope

A person can belong to multiple tenants. Tokens/sessions must explicitly state **which tenant is in use**, or pair with a mechanism that validates membership/tenant on every request.

Illustrative JWT access token:

~~~json
{
  "iss": "https://auth.example",
  "aud": "learning-api",
  "sub": "account-1742",
  "tenant_id": "tenant-alpha",
  "scope": ["course:read"],
  "iat": 1795320000,
  "exp": 1795320900
}
~~~

The `tenant_id` claim is trusted only after the API validates signature, issuer, audience, timestamps, allowed algorithms, and issuance rules. The API must know under what policy the token was minted and whether membership remains active. Never let clients alter JWT payloads and trust `tenant_id`; signatures must be verified properly.

Architectural options:

- **Tenant-scoped token:** after the user selects a tenant and the server verifies membership, a token is issued with that tenant ID and scoped permissions. Switching tenants requires a new token/context flow.
- **Account-scoped session with separate tenant context:** the session identifies the account; each request selects a tenant and the server validates membership. Guard against context tampering mid-way through sensitive multi-step flows.
- **Token carrying multiple memberships:** usable for small apps, though claims quickly go stale if roles or memberships are revoked; requires short lifetimes, introspection, or server-side state checks.

Never confuse account ID with tenant ID, and never copy client-sent tenant fields into the principal. A valid token does not mean the actor can access every resource listed under that tenant claim.

### Switching Tenants

When a user switches workspaces, the server must resolve the new tenant, verify membership and permissions, apply the new tenant's policies, and only then update context or mint a new token. A pending action initiated in tenant Alpha must never continue under Beta's context. For sensitive transactions, bind step-up transactions to account, tenant, session, action, and resource to block mid-flow tenant switching.

## 10. SSO and Identity Federation in Multi-Tenant Environments

In OpenID Connect, external identities are typically mapped via **(issuer, subject)**. In multi-tenant systems, you must also govern which tenants that identity may join.

~~~text
(issuer = https://id.alpha.example, subject = 00u-123)
   -> account-1742
   -> membership (tenant-alpha, account-1742)

(issuer = https://id.beta.example, subject = 00u-123)
   -> may be a different identity
   -> not automatically account-1742
~~~

Never treat an email domain as sole proof of membership. A tenant may require verified corporate email domains to support invite workflows, yet still needs domain verification and membership rules. Former employees may retain personal access or email addresses may be recycled or transferred.

When an IdP returns a tenant/organization claim:

1. Verify issuer, audience, signature, expiration, flow `nonce`/`state`, and protocol rules.
2. Interpret the claim per the IdP contract: is it an organization, group, or profile attribute?
3. Map to an internal tenant via a trusted registry; never use an arbitrary claim string directly as a tenant ID.
4. Check membership, tenant status, and internal policies.
5. Create the principal/session with the verified tenant context.
6. Audit the login and handle membership/IdP changes over their lifecycle.

If one IdP serves multiple tenants, bind connection configs and issuer/audience to prevent confused deputy bugs. Never let clients pick an arbitrary issuer and accept its tokens as valid logins.

## 11. Tenant Isolation Must Span Cache, Files, Queues, and Search

Tenant leaks do not happen solely in SQL. Any storage or messaging layer can leak data across boundaries.

| Component | Common Mistake | Protection |
| --- | --- | --- |
| **Application cache** | Key is just `course:123`; another tenant reads cached data | Include tenant ID in cache key; verify authorization before serving cached data. |
| **Distributed cache** | Cache entries or invalidation events lack tenant scope | Namespace by tenant; verify event origin and eviction rights. |
| **Object storage** | User guesses file paths belonging to another tenant | Verify metadata/owner, tenant scope, and issue short-lived signed URLs after authorization. |
| **Search index** | Query omits tenant filter or filters only in UI | Mandatory tenant filter in server/index policy; run cross-tenant tests. |
| **Message queue** | Consumer processes event without tenant context or falls back to default | Include tenant ID, actor/system identity, schema/version; consumer re-verifies and re-scopes. |
| **Background job** | Post-request job loses tenant context | Pass explicit tenant ID in trusted payload; check tenant status and service permissions. |
| **Analytics/export** | Aggregate reports mix out-of-scope records | Check export rights, tenant filters, masking, and approvals on sensitive aggregates. |
| **Logs/traces** | Logs expose another tenant's data or spoofed tenant IDs | Attach verified tenant ID; restrict log access; minimize PII and secrets. |

### 11.1. Cache Keys Must Include Tenant

Unsafe example:

~~~text
cache key = "course:SEC-101"
~~~

If both Alpha and Beta have course code `SEC-101`, the cache can return the wrong tenant's content. Use a tenant-scoped key:

~~~text
cache key = "tenant:tenant-alpha:course:SEC-101"
~~~

Yet a tenant-scoped key alone is not enough: the server must still check membership/permissions before serving cached entries. Caching is a performance optimization, not an authorization source.

### 11.2. Object Storage and Signed URLs

A signed URL allows downloading a file without re-sending an application session. Therefore, signed URLs must have short lifetimes, minimal permissions, strict object binding, and be minted only after verifying tenant/resource authorization. Never rely on guessable file paths as access control.

### 11.3. Queues and Background Workers

An event such as `CourseExportRequested` should contain tenant ID, resource ID, request ID, and appropriate service/actor identity. The consumer must verify the tenant exists and is active, the resource belongs to the tenant, and the service has permission to process it—never relying on stale tenant variables left over from an earlier job.

## 12. Common Cross-Tenant Attacks

| Attack / Flaw | How It Happens | Defense |
| --- | --- | --- |
| **Tenant IDOR/BOLA** | Tampering with tenant/resource ID in URL or body | Per-resource membership and authorization; tenant-scoped queries. |
| **Tenant spoofing** | Forging headers, `Host`, tenant slug, or claims | Resolve only from trusted registry/config; check origin and membership. |
| **Confused deputy** | Over-privileged service runs caller requests without preserving tenant context | Pass explicit actor/tenant/action; service authorization and least privilege. |
| **Cache poisoning/leak** | Cache key omits tenant or invalidation is mis-scoped | Tenant-namespaced keys; check permissions before cache hits; interleave tenant tests. |
| **Connection pool leakage** | DB session setting from request A persists into request B | Transaction-local context, cleanup resets, connection-reuse testing. |
| **Async context loss** | Job/consumer lacks tenant ID or uses a default | Tenant-scoped payloads, re-verification inside workers. |
| **SSO mapping collision** | Same `sub` across two issuers or matching emails auto-merged | Map by `issuer + subject` and separate memberships. |
| **Custom domain takeover** | Domain no longer belongs to tenant, yet stale mapping remains active | Domain verification, lifecycle checks, revalidation, and mapping revocation. |
| **Privilege escalation** | Admin role in Alpha mistakenly applied to Beta | Bind roles to membership and tenant; check active policy. |
| **Cross-tenant export** | Batch/report query misses filter or uses overly broad service account | Scoped exports, approvals, row-level checks, and auditing. |

### Confused Deputy Example

An export service holds privileges to read all tenants to generate reports. An Alpha user requests an export of an Alpha course while injecting a resource ID belonging to Beta. If the export service verifies only that the caller is logged in and then executes a broad DB query, it becomes a confused deputy leaking Beta's data.

Solution: the service must receive verified actor and tenant context, validate the actor's membership/permissions, verify the resource belongs to that tenant, and use appropriately scoped service credentials. Broad service privileges must never transfer to callers.

## 13. Tenant Lifecycle: Create, Invite, Transfer, and Close

Trust boundaries evolve across the lifecycle. Creating a tenant, verifying a domain, inviting members, rotating an IdP, or closing a tenant are all security events.

### Provisioning

When creating a tenant, the server generates internal IDs, initializes config and state, applies default policies, and establishes the owner through verified workflows. Never let clients pick tenant IDs that could collide with or hijack other tenants. For custom domains, require proof of domain control prior to activation.

### Invitations and Membership

Invitations must bind to tenant, inviter, intended roles, recipient or acceptance criteria, expiration, and usage status. Invite tokens should be unpredictable, purpose-bound, short-lived, and single-use. Upon acceptance, the server verifies the account and creates the tenant membership per policy. Knowing a tenant slug is never an invitation.

### Role Changes

Role assignment changes privileges. Verify the actor has permission to manage memberships in a valid tenant context, and that the new role lies within grantable bounds. High-privilege roles may require step-up authentication, dual approval, and audit logging.

### Transferring Users Across Tenants

Never mutate an account's tenant ID directly to drag all data and roles into a new tenant. Transfers should create new memberships, migrate eligible resources through controlled business flows, and revoke old memberships—preserving provenance, ownership, and audit trails.

### Suspend and Deprovision

When a tenant is suspended or a contract ends, define exact behavior for sessions/tokens, APIs, custom domains, IdPs, queue jobs, exports, caches, and backups. A suspended tenant must not continue accessing the system merely because a JWT hasn't expired if policy demands immediate cutoff—requiring short TTLs, introspection, or denylist/version checks on sensitive actions.

## 14. Designing APIs and Services Without Dropping Tenant Context

Tenant context should be passed explicitly across layers. Pseudocode example:

~~~java
Response getCourse(Request request, Session session) {
    Principal actor = sessionVerifier.requirePrincipal(session);

    TenantId tenantId = tenantResolver.resolve(request.tenantSelector());
    Membership membership = membershipService.requireActive(
        tenantId, actor.accountId());

    TenantContext context = new TenantContext(
        tenantId, actor.accountId(), membership.id(), membership.roles());

    Course course = courseRepository.findByTenantAndId(
        context.tenantId(), request.courseId())
        .orElseThrow(NotFoundException::new);

    authorizationService.requireAllowed(
        actor, membership, "course:read", course);

    return courseMapper.toResponse(course);
}
~~~

This pseudocode illustrates order of responsibility. In production, ensure `TenantContext` cannot be fabricated arbitrarily in controllers, repositories always accept tenant scope, permissions are checked against current policy, and state is rechecked before commit under concurrency.

Key principles:

- Tenant-scoped repositories should require explicit `TenantContext`/`TenantId`; avoid generic `findById` methods on sensitive data where callers can omit filters.
- Service-to-service calls must carry tenant scope alongside service identity; service auth does not grant access across all tenants.
- Never write records using a body-supplied tenant ID without reconciling it against verified context.
- For batch operations, validate every item against the same tenant or shard batches by tenant; never pool mixed IDs into a global query.
- Legitimate cross-tenant operations (e.g., platform operations) require dedicated system permissions, clear justification, auditing, and policy approvals.

## 15. Testing Tenant Isolation

Tests verifying only that Alpha users can read Alpha data are insufficient. You must test **negative cases** proving Alpha users cannot read or alter Beta data by manipulating any selector or identifier.

| Test Case | Expected Result |
| --- | --- |
| Alpha user accesses Alpha resource with valid membership and role | Allowed. |
| Alpha user edits tenant URL to Beta without membership | Rejected before returning data. |
| Alpha user holds Beta membership but lacks resource permission | Rejected by authorization. |
| Same resource ID exists in both Alpha and Beta | Returns only the resource in current tenant context; no cache cross-talk. |
| Forged `X-Tenant-Id` header submitted | Server resolves/re-verifies; no privilege escalation. |
| Spoofed `Host` or forwarded host from untrusted proxy | Rejected or resolved strictly by verified host. |
| Token with invalid signature/audience/issuer on tenant claim | Token rejected. |
| Valid Alpha token sent to Beta endpoint | Membership and tenant scope verified; rejected if unauthorized. |
| `ADMIN` role in Alpha, `LEARNER` in Beta | `ADMIN` never leaks into Beta. |
| Query missing tenant filter | Caught by RLS/DB constraints or tests; returns zero cross-tenant rows. |
| DB connection reused from A to B | No leftover session settings from A in request B. |
| Cache hit for shared resource key across two tenants | Namespaced cache keys keep data separated. |
| Object storage URL for Beta file sent to Alpha | No new URL minted; expired/revoked URLs fail per policy. |
| Queue message lacks tenant ID or targets suspended tenant | Consumer rejects/quarantines per policy. |
| Membership revoked while access token remains unexpired | Access revoked within policy SLA, not blindly honored. |
| Used or expired invite token | Cannot recreate membership. |
| Custom domain removed or verification expired | No longer resolves to old tenant. |
| Concurrent background jobs for Alpha and Beta | Each job keeps isolated context without mixing data. |
| Tenant suspended mid-way through sensitive operation | Commit point rechecks status and rejects per policy. |

### Test Invariant

We can define a test invariant:

~~~text
For every request R with TenantContext T:
  every resource read/written must belong to T
  or be accessed via an explicitly approved cross-tenant policy.

Without valid actor membership in T:
  the request must never access tenant-scoped resources of T.

Every cache, queue, storage, report, and log:
  must preserve tenant scope equivalent to the primary request path.
~~~

Include integration tests running two tenants concurrently to expose context leaks; repository/SQL/RLS tests; API tests tampering with tenant IDs; cache hit/miss tests; queue consumer tests; and membership/token revocation tests. Security tests must verify both responses and **absence of side effects**: a rejected request must never generate exports, mutate records, or emit events for another tenant.

## 16. Auditing, Monitoring, and Cross-Tenant Incident Response

Audit logs should record verified tenant ID, actor account ID, active membership/roles at action time, action, resource ID, outcome, request/correlation ID, policy version, and relevant authentication source. Avoid logging passwords, OTPs, secrets, private keys, bearer tokens, or unnecessary personal data.

When a cross-tenant leak is detected:

1. Identify affected tenants, data types, resources, and timeframe.
2. Revoke relevant sessions/tokens or credentials if takeover is suspected; disable endpoints/jobs that could keep leaking.
3. Close the faulty access path: query, cache, search, object URL, queue, export, or custom domain.
4. Preserve logs and forensic evidence; determine which requests/actors/services accessed the data.
5. Assess both reads and writes: data viewed, modified, exported, or transmitted externally.
6. Execute notifications and incident response duties per organizational/legal obligations.
7. Add regression tests for the root cause and audit similar paths across other tenants.

Never patch a single query and declare the incident closed. If the root cause was a dropped `TenantContext`, audit all services, caches, jobs, and repositories sharing that pattern.

## 17. Design Review Checklist

- [ ] Tenant entity has a stable ID, status, and managed lifecycle.
- [ ] Account, membership, role, and tenant context are modeled separately.
- [ ] Tenant selector sources are verified; `Host`/proxy/header/IdP claims are never trusted blindly.
- [ ] Every request verifies active tenant and principal membership.
- [ ] `TenantContext` is built server-side, immutable within requests, and passed explicitly to async/jobs.
- [ ] Database enforces tenant scope, composite keys/foreign keys, and RLS where appropriate.
- [ ] Cache, search, object storage, queues, exports, and logs all carry tenant namespaces/context.
- [ ] Tokens/sessions include issuer, audience, expiry, tenant scope, and suitable revocation mechanisms.
- [ ] SSO maps via issuer + subject; membership is verified separately.
- [ ] Authorization checks actor, action, tenant, and resource in every API.
- [ ] Negative cross-tenant, race condition, cache, pool-reuse, and background-job tests exist.
- [ ] Provisioning, invitation, role change, suspend, and deprovision flows are audited.
- [ ] Detection, isolation, and response procedures exist for cross-tenant incidents.

## 18. Case Study Exercise

A SaaS platform hosts two tenants: **Northwind** and **Contoso**. Both have a user named **alex**, course code **SEC-101**, and invoice code **INV-009**. Alex holds `LEARNER` membership in Northwind and `ADMIN` in Contoso. One API reads tenant from header `X-Tenant-Id`, caches by resource ID alone, and an invoice export worker uses a service account with read privileges across all tenants.

**Tasks:**

1. Explain why username, course code, and invoice code cannot uniquely identify resources globally.
2. Design how to resolve tenant context and verify membership on every request.
3. Fix the caching model so data cannot cross between the two tenants.
4. Define the export worker's permissions and how to prevent a Northwind caller from requesting a Contoso invoice export.
5. Propose a database schema and required constraints.
6. Write negative tests proving `ADMIN` in Contoso never applies to Northwind.

**Analysis Guide:**

- Account Alex is a single internal identity; roles belong to memberships, so `ADMIN` in Contoso never implies `ADMIN` in Northwind.
- The header is only a selector. The server resolves it, checks active tenant and membership, and creates `TenantContext`.
- Cache keys must include both tenant ID and resource ID; authorization still runs before returning cached entries.
- The worker must verify actor, tenant, action, and resource before exercising service privileges; broad worker rights must never pass through to callers.
- The database embeds `tenant_id` in keys and relations, using composite foreign keys so resources cannot reference another tenant.
- Tests tamper with headers, resource IDs, cache keys, roles, queue payloads, and token claims to prove every path upholds the tenant boundary.

### Self-Assessment Questions

1. How does a tenant entity differ from a tenant context?
2. Why is a tenant ID not proof of authentication or access permission?
3. Why should a user belonging to multiple tenants not have a single global role?
4. If a client sends `X-Tenant-Id`, what must the server check?
5. Why can composite foreign keys block cross-tenant resource references?
6. Under what conditions can RLS be bypassed or misconfigured?
7. Why do cache keys lacking a tenant ID leak data?
8. When switching tenants, why must a pending step-up transaction stay bound to the original tenant?
9. Is an SSO claim about an email domain sufficient to auto-grant membership?
10. How can a service account with read access across all tenants become a confused deputy?
11. When membership is revoked while a JWT remains unexpired, how should the system respond per policy?
12. Why are integration tests running two tenants concurrently necessary?

**Answer Hints:** (1) entity is the persistent organization record, context is the tenant active for a request/job; (2) an ID is just a reference; (3) permissions vary per tenant; (4) resolve tenant, verify status, membership, role, and resource; (5) foreign keys check both tenant ID and resource ID; (6) roles with `BYPASSRLS`, owners/superusers, or DB context not set/reset properly; (7) two tenants can share the same resource ID; (8) stops a challenge from tenant A from authorizing an action in B; (9) no, requires verification and membership policy; (10) the service executes requests exceeding the caller's authority; (11) short-lived tokens/introspection/versioning/revocation depending on SLA; (12) detects shared request context or connection pool leaks.

## 19. Takeaways

**A tenant is an organizational and data domain requiring isolation; a tenant context is the runtime context the server establishes for each request or job.** A sound design authenticates the principal, resolves the tenant, checks membership, authorizes the resource, and carries the same tenant scope across databases, tokens, sessions, caches, storage, queues, search, and audit logs. Any layer that drops tenant context can become a cross-tenant leak path.

When reviewing any request, ask: **Who is calling? Which tenant are they selecting? What source does the server rely on to trust that selection? What membership and permissions does the actor have in that tenant? Does the resource genuinely belong to the tenant context? Does context stay intact across databases, caches, and background jobs?**
