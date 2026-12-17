# Designing Server-Side and Object-Level Access Control

## Objectives and Context

A web page may hide the **Delete Order** button for regular users, yet if the `DELETE /api/orders/{id}` API checks only "is logged in" without verifying permission on **the order with that ID**, hiding the button does not stop a valid client from sending the request. Likewise, switching sequential IDs to hard-to-guess UUIDs, adding `ROLE_USER`, configuring HTTPS, or placing a WAF in front does not replace verifying **who may perform what action on which resource, under what circumstances**.

This lesson belongs to the **Remediation and Verification** chapter of the **DEVSECOPS_SAST_DAST** module. The module scope covers distinguishing **SAST** (static source-code analysis with **Semgrep and CodeQL**) from **DAST** (testing running applications with **ZAP**), verifying findings, separating false positives, and integrating tests into **CI/CD**. The focus of this lesson is not merely "detecting IDOR/BOLA" but **designing, implementing, verifying, and sustaining server-side and object-level authorization controls** for root-cause remediation.

After this lesson, you can:

1. Distinguish **authentication (AuthN)** from **authorization (AuthZ)**, and distinguish **function-call permissions** from **permissions on objects, properties, and relationships**.
2. Describe an **authorization decision** based on subject, action, resource, context, and policy, following **deny by default, least privilege, and server-side enforcement**.
3. Design policies using **RBAC, ABAC, and ReBAC** and combine models per business needs, tenant isolation, and delegation.
4. Implement **Spring Security/Java** patterns enforcing permissions across HTTP filters, services, repositories, and data-access methods, avoiding trusting client-provided ownership/roles.
5. Control **BOLA/IDOR, BFLA, property-level authorization, mass assignment, batching, exports, caches, background jobs, and streaming**.
6. Write **positive/negative regression tests**, evaluate authorized runtime via ZAP, cross-check Semgrep/CodeQL, and classify TP/FP/FN with evidence.
7. Build an **authorization matrix**, CI/CD quality gates, and remediation completion records traced across code–deployment–tests.

> **Safety scope:** Test only accounts, tenants, orders, and endpoints **authorized by the system owner**. Examples below use synthetic assets/fixtures (`T-A`, `T-B`, `ORD-A101`...), without guessing IDs, scanning real users, attempting privilege escalation on production, or triggering destructive actions. Code fragments using assumed internal types must be integrated and tested, not treated as copy-paste patches for a specific system.

## 1. AuthN, AuthZ, and Frequently Confused Boundaries

### 1.1. Authentication Answers "Who?", Authorization Answers "Allowed to Do What?"

**Authentication** verifies identity via sessions, tokens, mTLS workload identities, or another authentication mechanism. After AuthN, the application knows the principal is `user-A`, belonging to tenant `T-A`, with granted roles/groups.

**Authorization** decides whether that principal may perform a specific action on a specific resource. A valid session **does not** implicitly grant permission to read every object.

| Question | Control type | Example |
| --- | --- | --- |
| Does the request carry valid credentials? | Authentication | Verify cookie/session, bearer token, mTLS client |
| May the principal invoke report export? | Function-level authorization | Only `REPORT_EXPORT` may call `POST /exports` |
| May the principal read order `ORD-A101`? | Object-level authorization | Owner/membership/tenant policy |
| Which fields may the principal edit? | Property/field-level authorization | User edits `displayName`, not `creditLimit` |
| Under what timing/state may the principal act? | Context/state authorization | Approve orders only in `SUBMITTED` state |
| Does the response contain only allowed fields? | Response/data-level authorization | Do not expose `internalNotes` to customers |
| May the workload call cloud/K8s resources? | Service/workload authorization | IAM/RBAC for service identities |

An API can implement AuthN and function-level checks accurately and still suffer from **BOLA** when fetching a record. It can enforce object checks when reading a single order yet leak data in **list/search/export**. Or it can restrict reads while allowing updates to a sensitive field: that is **broken object property level authorization (BOPLA)** or mass assignment depending on manifestation.

### 1.2. Common Issue Names

| Term | Core meaning | Do not confuse with |
| --- | --- | --- |
| **BOLA** — Broken Object Level Authorization | API call lacks permission check on each referenced object | Simply missing login |
| **IDOR** — Insecure Direct Object Reference | Client swaps object reference and server accesses object without adequate checks; common BOLA manifestation | Any URL containing an ID being flawed |
| **BFLA** — Broken Function Level Authorization | Permission to invoke a function/operation is not properly enforced | BOLA on individual records |
| **BOPLA** — Broken Object Property Level Authorization | Reading/writing properties outside permissions | Only leaking the whole object |
| **Mass assignment** | Binder/mapper accepts fields the client is not allowed to control | Injection alone |
| **Horizontal privilege abuse** | Peer-level users access each other's data against policy | Vertical elevation to admin |
| **Vertical privilege escalation** | Regular principal executes admin/privileged functions | Every cross-tenant flaw |
| **Tenant isolation failure** | One tenant reads/affects another tenant's data against policy | Merely using UUID IDs |
| **Confused deputy** | A high-privilege service is induced to act outside caller's rights | Always a token signature bug |

In OWASP API Security Top 10 (2023), **API1** relates to BOLA, **API3** to BOPLA, and **API5** to BFLA. These labels aid categorization, while **evidence, policies, and concrete fixes** depend on the system.

### 1.3. Why "Hiding Buttons" and "UUIDs" Are Not Enough

**Hiding buttons on the frontend** improves role-appropriate UX, yet browser/mobile clients are user-controlled environments. Users can use other API clients or send requests the UI does not expose. **This is not an instruction to test unauthorized systems**, rather the reason server-side controls are mandatory.

**UUIDs or random IDs** reduce ID guessability; they do not prove caller authorization. IDs can leak in emails, notifications, logs, URLs, searches, caches, or legitimate responses. If the server relies on "hard to guess" instead of permission checks, risk persists once an ID is known.

**CORS, CSRF, TLS, WAFs, and network allowlists** serve different threat boundaries. They can help mitigate risk but do not replace **server-side object-level AuthZ**.

### 1.4. Three-Layer Check Example

~~~text
GET /api/orders/ORD-A101
  1. AuthN: credential belongs to fixture-user-A?
  2. Function AuthZ: has "order:read" permission?
  3. Object AuthZ: ORD-A101 belongs to tenant/owner/share readable by A?
  4. Property AuthZ: DTO returns only fields A may see?
  5. Context: legal holds or workflow rules apply?
~~~

These steps form a **policy contract**, not a rigid middleware order. Some applications combine steps 2–4 in a policy engine or **scoped repository query**; the requirement is that **decisions are complete, trustworthy, and unbypassable**.

## 2. Designing Transparent Authorization Decisions

### 2.1. Subject – Action – Resource – Context

An actionable model:

\[
\operatorname{Allow}(S,A,R,C) =
\operatorname{PolicyDecision}(S,A,R,C).
\]

Where:

- **Subject (S):** authenticated principal; user/workload ID, membership, roles, scopes, and tenant context **verified by the server**.
- **Action (A):** business operation such as `read`, `update`, `approve`, `export`, `delete`; do not rely solely on HTTP verbs.
- **Resource (R):** resource type, ID, tenant, owner, state, parent relationships, sensitivity, and relevant attributes.
- **Context (C):** channel, workflow state, timestamp, MFA/step-up requirements, delegation indicators, sharing conditions, and trust boundaries.

Engine outcomes should include at least **ALLOW**, **DENY**, and **ERROR/INDETERMINATE**. Systems must **fail closed** when policies, tenant contexts, or permissions cannot be verified; never turn a policy-engine timeout into "allow all."

### 2.2. Non-Negotiable Design Principles

1. **Deny by default:** without an explicit allow policy → deny; avoid `if (role != null) allow`.
2. **Least privilege:** only permissions needed for the operation/resource; avoid `ROLE_USER` as a blanket permission.
3. **Server-side enforcement:** do not trust UI, client metadata, or unvalidated tokens.
4. **Complete mediation:** enforce across **all access paths** to a resource, including list, batch, export, async jobs, and internal APIs.
5. **Object-scoped access:** bind decisions to the **specific object**, not just endpoint/method.
6. **Property scoping:** authorize readable/writable fields independently where needed.
7. **Consistent semantics:** apply the same policy across HTTP/GraphQL/gRPC/workers when acting on the same object.
8. **Separation of duty:** separate creator, approver, payer, or admin roles when business rules require it.
9. **Auditability:** explain **which policy** allowed/denied without logging secrets.
10. **Revocation awareness:** enforce revoked permissions within defined propagation latency.

Not every system needs an external policy engine; a simple, well-tested service policy with clear ownership is often easier to govern than a complex engine lacking accurate models and monitoring.

### 2.3. Permission to Call a Method ≠ Permission on an Instance

~~~mermaid
flowchart TD
    A["API request: principal, action, object reference"] --> B["Authentication: verified principal"]
    B --> C{"Permitted to call operation?"}
    C -->|No| D["DENY — function level"]
    C -->|Yes| E["Determine trusted tenant and resource"]
    E --> F{"Permitted on specific object?"}
    F -->|No| G["DENY — object level"]
    F -->|Yes| H{"Field/state/context valid?"}
    H -->|No| I["DENY — property/workflow"]
    H -->|Yes| J["Execute operation within scope"]
    J --> K["Serialize allowed fields + safe audit"]
~~~

An endpoint `GET /orders/{id}` may allow any logged-in account to **invoke the function**, yet allow reading only orders owned by that tenant/owner or verified share. A role check at the top of a controller **does not** enforce owner predicates.

### 2.4. RBAC, ABAC, and ReBAC

| Model | Decision based on | Strongest when | Limitations to remember |
| --- | --- | --- | --- |
| **RBAC — Role-Based Access Control** | Roles/authorities like `ORDER_APPROVER` | Function permissions, segregation of responsibilities | Roles do not specify which user owns each order |
| **ABAC — Attribute-Based Access Control** | Subject/resource/context attributes | Tenants, states, sensitivity, time/step-up | Needs reliable, fresh attributes and explainability |
| **ReBAC — Relationship-Based Access Control** | Relationships like owner/member/shared-with | Shared documents, orgs/departments, folder hierarchies | Graph memberships and transitive rights need clear modeling |
| **Hybrid** | Role + owner/tenant + field + workflow | Most business apps | Complexity, conflict resolution, and test matrix grow |

Example **read order** policy:

~~~text
ALLOW when
  subject.isAuthenticated
  AND subject.hasAuthority("ORDER_READ")
  AND (
    resource.ownerUserId == subject.userId
    OR (resource.tenantId == subject.tenantId
        AND subject.memberOf(resource.approvedTeamId))
    OR explicitShareGrant(subject, resource, "read")
  )
  AND NOT resource.legalHoldBlocksRead

DENY otherwise
~~~

This is an **assumed** policy, not a universal standard. Some systems disallow team sharing, while others allow cross-tenant admin reads after approval; explicitly define who may create/revoke grants, deny precedence, and override conditions.

### 2.5. PEP, PDP, PIP, and PAP

Centralized policy architectures often use these terms:

- **PEP — Policy Enforcement Point:** blocks or allows operations (controller/service/worker/gateway).
- **PDP — Policy Decision Point:** evaluates **ALLOW/DENY** against policy.
- **PIP — Policy Information Point:** source of attributes/relationships/tenant memberships used in decisions.
- **PAP — Policy Administration Point:** manages, versions, and approves policies.

~~~mermaid
flowchart LR
    C["Client"] --> PEP["PEP: service operation"]
    PEP --> PDP["PDP: evaluate(subject,action,resource,context)"]
    PDP --> PIP["PIP: trusted identity, membership, resource state"]
    PAP["PAP: reviewed policy changes"] --> PDP
    PDP -->|ALLOW| PEP
    PDP -->|DENY/ERROR| PEP
    PEP --> DB["Scoped data/side effect"]
    PEP --> AUDIT["Redacted authorization audit"]
~~~

This model is **conceptual**; four physical servers are not required. When the policy engine fails or membership data cannot load, the PEP must never "fail open to preserve availability."

### 2.6. Identity, Tenant, and Resource Attributes Must Have Trusted Sources

A request may carry:

~~~text
Authorization: Bearer <REDACTED_TEST_TOKEN>
X-Tenant-Id: T-B
X-User-Role: ADMIN
GET /api/orders/ORD-A101
~~~

Client-sent `X-Tenant-Id` or `X-User-Role` headers **are not** proof the principal may select that tenant/role. Tenant selection may come from a header/path **as a context hint**, yet the server must verify **tenant membership** and context-selection rights after AuthN.

Likewise, never trust a JWT **just because its claims parse**. Backends must verify signature, issuer, audience, expiration, policy-allowed algorithms, key rotation, and relevant constraints before using claims for authorization decisions. If roles/memberships change frequently, maintain **refresh/revocation/lookup** policies instead of relying indefinitely on stale token roles.

## 3. Multi-Tenant BOLA/IDOR Threat Model

### 3.1. Minimal Test Dataset

Suppose two tenants, four accounts, and synthetic objects:

| Principal | Tenant | Role | Permitted objects | Policy-forbidden objects |
| --- | --- | --- | --- | --- |
| **A** | T-A | Customer | ORD-A101, ORD-A102 | ORD-B201 |
| **B** | T-B | Customer | ORD-B201 | ORD-A101, ORD-A102 |
| **C** | T-A | Read-only auditor | T-A orders allowed by audit policy | All updates/deletes, T-B orders |
| **M** | T-A | Manager | Approve eligible T-A orders | Approve T-B orders, self-approve own orders if SoD forbids |

These are **training fixtures and policies**, not real organizations. If an application supports explicit sharing or cross-tenant admins, add test cases **confirmed by the system owner**; do not assume all cross-tenant reads are forbidden without checking the contract.

### 3.2. BOLA on Reading a Single Object

~~~text
Positive control:
  A reads ORD-A101 → allowed, correct DTO and fields.

Negative control:
  B reads ORD-A101 → denied by actual object policy;
  response contains no private data from T-A.

Control for setup:
  B reads ORD-B201 → allowed, correct DTO.

Interpretation:
  A 401/login page for every request is not proof of BOLA protection.
  A 403 from edge WAF before app is not proof of object AuthZ.
~~~

Test design must keep **object fixtures, principals, methods, and deployments** consistent, issue fresh authenticated requests, and record evidence with credentials redacted.

### 3.3. Every Object Reference Path Needs Policy

| Path | Common design flaw | What to verify |
| --- | --- | --- |
| `GET /orders/{id}` | Query by ID then serialize all fields | Object read permission and output fields |
| `PATCH /orders/{id}` | Role allows general update yet modifies B's object | Object + field + state checks |
| `DELETE /orders/{id}` | Allows deletion solely on login | Object + permission + audit/rollback policy |
| `GET /orders?customerId=...` | Client alters customer filter to view others | **Server-derived scope** for list/search |
| `POST /orders/bulk` | Checks batch request once, skips per-ID checks | Authorization for **every** item |
| `POST /exports` | Queues job for client-supplied tenant | Creation permission and read permission at job execution |
| `GET /files/{id}/download` | File metadata protected while signed URL leaks unbounded | Download authz + signed URL scope/TTL |
| `GET /invoices/{id}/lines` | Checks parent invoice without verifying line belongs to parent | Parent–child relationship + property policy |
| `POST /orders/{id}/approve` | Manager role allowed to self-approve against SoD | Role + owner + workflow/state |
| `GraphQL node(id)` | Generic resolver skips policy service | Object policy in resolver/service |
| `gRPC OrderService/GetOrder` | Interceptor authenticates, handler fetches ID unscoped | RPC function + object policy |

A read-only endpoint can still leak data or metadata, and aggregate/list/count responses can leak information via counts and grouping; not only "GET single ID" needs protection.

### 3.4. UUIDs, Slugs, Composite Keys, and Reference Wrapping

Regardless of whether an ID is `1042`, `ORD-UUID`, a slug, Base64, an encrypted-looking opaque token, or a composite key `tenantId:orderId`: **a reference identifier does not imply automatic authorization**. If a reference token **is genuinely a capability** (such as a signed download URL), model its threat boundaries separately: signature, audience, scope, TTL, revocation, disclosure, and bearer-possession acceptance; never arbitrarily treat ordinary IDs as capabilities.

### 3.5. Enforcing Parent–Child Relationships

A path like:

~~~text
GET /tenants/T-A/orders/ORD-A101/lines/LINE-17
~~~

is not safe just because segment `T-A` appears in the URL. The server must verify:

1. The principal actually holds membership/permission in `T-A`.
2. Order `ORD-A101` belongs to `T-A` and is within the principal's permissions.
3. Line `LINE-17` **belongs to that exact order**, not a child of another parent.
4. Read permissions on line fields/prices/discounts/PII.

If the server ignores `orderId` when querying `LINE-17`, the request can point to a child belonging to another parent. Queries should bind **tenant + parent + child** conditions, or policies must enforce the equivalent relationship.

### 3.6. Blocking Data Leaks and Unauthorized Operations Together

An API might return `PERMISSION_DENIED` **after** sending an email, publishing an event, writing an audit entry containing secrets, deducting points, or updating the DB: a denial status does not guarantee **no prior side effects**. When designing remediation:

- Check permissions **before** mutation/serialization/notification.
- Wrap steps requiring consistency inside reviewed transactions or workflows.
- For async side effects, emit events/jobs only after authorization and transaction state succeed.
- In negative tests, verify **no out-of-scope data/resource changes**, not just HTTP status.

## 4. Four Strategies for Placing Authorization Guards

### 4.1. Checking in HTTP/Security Filters

HTTP filters/Spring Security filter chains are suited for:

- Requiring authentication on protected paths.
- Verifying tokens/sessions and protocol properties.
- Enforcing **route-level** permissions (e.g., admin role).
- Establishing security context, request correlation, and error handling.

However, filters usually **lack** full business object data (owner, sharing grants, state, parent relationships). Checking only `hasRole("USER")` in a filter does not prevent BOLA.

### 4.2. Checking in Services (Business Policy)

Services are the right place to:

- Use the **trusted principal** from the authenticated context.
- Load the resource or attributes required for policy evaluation.
- Evaluate owner/tenant/team sharing/role/state/field permissions.
- Apply the same policy across multiple transports: MVC, gRPC, GraphQL, scheduled jobs.
- Maintain transaction boundaries and guard side effects.

Avoid placing authorization solely in controllers because a service may also be invoked by **batch jobs, RPCs, or event consumers**. Still, do not assume a method named `accessPolicy.canRead` proves its implementation is right; write tests.

### 4.3. Filtering Directly at the Query/Data Layer

For lists and multi-tenant resources, queries scoped by subject reduce the risk of inadvertently fetching wrong objects:

~~~sql
-- Illustrative SQL: parameters bound; never concatenate input into SQL.
SELECT id, tenant_id, owner_user_id, status
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id;
~~~

This reflects an **owner-only read** policy; if sharing, roles, or admins exist, queries must model real permissions. **Never take tenant ID straight from the request** to bind without verifying the caller may act in that tenant.

**Database Row-Level Security (RLS)** can provide an extra defense layer in supporting DBs, requiring proper session/connection context, roles/privileges, pooling, and transactions. Never assume enabling RLS automatically provides field-level/business authorization across all endpoints.

### 4.4. Centralized Policy Engines and Distributed Enforcement

Large systems may extract policy evaluation for reuse across services. Requirements to uphold:

| Component | Sound design | Risk if wrong |
| --- | --- | --- |
| Subject identity | Authenticated and bound to request/workload | Client spoofs role/tenant metadata |
| Resource attributes | From trusted store at corresponding version | Stale object owner used |
| Policy version | Reviewed, tested, audited, rolled out | Policy drift across services |
| PDP availability | Fallback **deny** or fail-safe error handling | Fail-open on timeout |
| Decision caching | Key includes subject–action–resource–context and TTL | Reuses user A's allow for user B |
| Enforcement | All operation paths go through PEP | Internal RPC bypasses policy |
| Audit | Logs policy ID, decision reason code, request ID | Logs leak PII/tokens or lack traceability |

**Gateway authorization** is helpful yet rarely knows object ownership deep inside a DB; service/data layers handle that. Out-of-process policies also need a plan for **revoked permissions between requests**.

## 5. Spring Security: Enforcing Function and Object Permissions at the Right Layer

### 5.1. Starting with Security Filter Chain and Method Security

Architecture example for **Spring Boot 3/Spring Security 6, Servlet MVC**. This is an **illustrative fragment**; imports, bean/service/repository wiring, principal mappings, and security settings must fit the real project.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(requests -> requests
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/api/admin/**").hasAuthority("ADMIN_API")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll());

        // Authentication mechanism, CSRF policy, exception handling,
        // and session strategy are configured separately per threat model.
        return http.build();
    }
}
~~~

This illustrates **route-level access** only. It does not configure the full authentication mechanism: apps may use session/cookie with CSRF, OAuth2 Resource Server bearer JWT, mTLS, or SSO. Never add `csrf.disable()` just to make integration tests pass easily; CSRF policy depends on browser credentials and architecture.

**`@EnableMethodSecurity`** enables method security annotations in Spring Security. When adding `@PreAuthorize`, understand that method security usually relies on Spring proxies/interception: **self-invocation within the same bean** or calls bypassing proxies may not be guarded as expected. Do not treat annotations as sole proof if services have other entry points or bypasses.

### 5.2. Anti-Pattern: Authenticated Only, Then Load by ID

~~~java
// INTENTIONAL FLAW ILLUSTRATION: no object-level authorization.
@GetMapping("/api/orders/{id}")
@PreAuthorize("isAuthenticated()")
public OrderView getOrder(@PathVariable UUID id) {
    Order order = orderRepository.findById(id)
            .orElseThrow(NotFoundException::new);
    return OrderView.from(order);
}
~~~

Under a policy where **each user reads only orders they are permitted to access**, user B requesting order A's ID may receive A's data unless guarded in a repository, domain service, database RLS, or elsewhere. **A finding is confirmed TP only after inspecting the full permission path**; reading an incomplete code snippet does not suffice to prove runtime exploitation.

### 5.3. Pattern: Service Policy with Verified Principal

This design separates **HTTP adapter**, **service policy**, and **scoped query**. `Actor`, `ActorProvider`, `OrderRepository`, and `OrderView` are assumed application types.

~~~java
// HTTP adapter: never accept userId/tenantId from body as actor.
@RestController
@RequestMapping("/api/orders")
final class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderView read(@PathVariable UUID id) {
        return service.readOrder(id);
    }
}

@Service
final class OrderService {
    private final ActorProvider actorProvider;
    private final OrderRepository repository;

    OrderService(ActorProvider actorProvider,
                 OrderRepository repository) {
        this.actorProvider = actorProvider;
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderView readOrder(UUID id) {
        Actor actor = actorProvider.requireAuthenticatedActor();

        // Policy example: only owner within same tenant may read.
        Order order = repository
            .findByIdAndTenantIdAndOwnerUserId(
                id, actor.tenantId(), actor.userId())
            .orElseThrow(NotFoundException::new);

        return OrderView.forCustomer(order);
    }
}
~~~

**Significance of the pattern:**

- `ActorProvider` must extract user/tenant/authorities from a **verified security context**, never trusting self-declared `userId` or `X-Tenant-Id`.
- `@PreAuthorize` checks **operation permission**, while the query enforces **object ownership/tenant**.
- `OrderView.forCustomer` is an **allowlist response DTO**, avoiding auto-serializing entities holding secret fields.
- If policy permits sharing/group/admin access, an owner-only query will **over-deny**. Replace it with the defined/tested business policy rather than hacking around by dropping the tenant predicate.
- If the service is invoked from workers lacking HTTP security context, supply an **authenticated workload/actor context**; never default every job to a "system-admin" principal.

**Consistency note:** Across layered implementations, the ordering of `@PreAuthorize` and `@Transactional` depends on AOP/advisor configuration. Test actual transaction/session/exception behavior rather than assuming annotations execute in source-file order.

### 5.4. Alternative Pattern: Load Resource, Then Call Policy Service

For complex sharing policies, loading object metadata may be necessary to decide:

~~~java
@Transactional(readOnly = true)
public OrderView readOrder(UUID id) {
    Actor actor = actorProvider.requireAuthenticatedActor();

    Order order = repository.findById(id)
            .orElseThrow(NotFoundException::new);

    if (!orderAccessPolicy.canRead(actor, order)) {
        // May choose 404 to avoid disclosing object existence.
        throw new NotFoundException();
    }
    return OrderView.forActor(order, actor);
}
~~~

Safety conditions:

1. `findById` is called **only on guarded paths** without leaking data, logging, or causing side effects before the guard.
2. `orderAccessPolicy` checks tenant, owner, relationships, status, authority, and real sharing policies—not just role comparison.
3. Sensitive fields **must not be serialized/logged** prior to checking.
4. When minimizing existence leakage, 404/403 policy must be consistent without promising that 404 alone eliminates all side channels.
5. At scale, the policy must have equivalent **list/export filtering**, not only single-object endpoint checks.

Both patterns (`scoped query` and `load-then-policy`) can be right. Choose based on **policy complexity, performance, consistency, authorization data locality, and testability**, not dogma.

### 5.5. Tenant Switching and Membership Permissions

Multi-tenant apps may let users pick an active tenant:

~~~text
User selects T-B in UI
  → server authenticates principal
  → server verifies membership/role in T-B
  → server derives verifiedTenantContext = T-B
  → service checks operation + object in T-B
~~~

**Never use** a URL/body `tenantId` as authority simply because the client formatted it properly. Even if a user holds memberships in two tenants, they must not automatically aggregate data across **both** in every request; follow active-context and permission contracts.

When membership is revoked, caches/tokens/sessions may hold stale claims. Define revocation latency policies and add regressions for login-before-revoke scenarios.

### 5.6. 403 or 404 on Denial?

| Situation | Common response | What to ensure |
| --- | --- | --- |
| Unauthenticated | 401 or proper login redirect | No data leak; never treat login page as API OK |
| Authenticated without permission | 403 or 404 per policy | No object leak, no side effects |
| Object genuinely absent | 404 | No leakage in messages/traces |
| Invalid input | 400 or validation error | Never substitutes for authorization |
| Blocked by WAF/rate limit | 403/429 at edge | Do not infer handler checked permissions |

**403 alone does not prove AuthZ works**: a WAF or route-level rule may block before object policy executes. **404 alone does not prove non-existence**: the app may use 404 to mask denial. Integration tests must inspect **baselines, bodies, and server traces** when permitted.

## 6. Fixing BFLA and Business-Operation Permissions

### 6.1. Roles Do Not Replace Action Rules

A `MANAGER` role may:

- View team T-A reports.
- Approve others' orders when in `SUBMITTED` state.
- Not approve orders **created by themselves**, when separation of duties (SoD) requires it.
- Not transfer funds, delete audit logs, or edit tenant memberships without dedicated authorities.

If policy is just `if (role == MANAGER) allowEverything`, privileges become overly broad. **Function permissions** should express specific operations:

~~~text
ORDER_READ
ORDER_EDIT
ORDER_SUBMIT
ORDER_APPROVE
ORDER_CANCEL
ORDER_EXPORT
ORDER_DELETE
TENANT_MEMBER_MANAGE
~~~

Separate constants per route are unnecessary if domain operations group cleanly; what matters is that permissions reflect **business intent** and bind to the right **object/state**.

### 6.2. Approval and Anti-Self-Approval Example

~~~java
// Illustrative business fragment, not a full service.
@Transactional
public void approveOrder(UUID id) {
    Actor actor = actorProvider.requireAuthenticatedActor();
    orderAccessPolicy.requireAuthority(actor, "ORDER_APPROVE");

    Order order = repository.findForUpdateById(id)
            .orElseThrow(NotFoundException::new);

    if (!orderAccessPolicy.canApprove(actor, order)) {
        throw new AccessDeniedException("Approval denied");
    }
    if (order.status() != OrderStatus.SUBMITTED) {
        throw new InvalidOrderStateException();
    }

    order.approveBy(actor.userId());
    // Outbox/event/notification must follow transaction policy.
}
~~~

`canApprove` must check **tenant, assignment, SoD, amount thresholds, and assigned business conditions**, not just role. `findForUpdateById` represents a locked query or equivalent concurrency control; actual isolation/locking depends on the DB/ORM.

Test at minimum:

- T-A Manager approves an allowed T-A order in valid state.
- T-A Manager cannot approve a T-B order.
- Order creator cannot self-approve if SoD forbids.
- Customer cannot invoke the approval function.
- Manager cannot approve `DRAFT` or `CANCELLED` orders if policy forbids.
- Under two concurrent requests, only valid transitions succeed via **optimistic/pessimistic locking**.

### 6.3. HTTP Verbs Alone Do Not Determine Endpoint Permissions

`POST /orders/{id}/approve`, `POST /exports`, and `POST /orders/{id}/comments` are all POSTs with very different sensitivity. Similarly, a GET can leak sensitive data while a POST might be read-only. Tie authorization to **business operations**, not a generic "GET=read, POST=write" rule.

### 6.4. Protecting Internal APIs and Workers

An endpoint restricted to service-to-service calls still requires object controls:

~~~text
Job scheduler -> OrderService.exportTenantData(tenant)
  Verify workload identity and authorized job type
  Validate approved tenant, job request, policy, and data scope
  Re-check permission when job executes as required
  Audit job actor, target, policy version, and outcome
~~~

If a worker runs with broad credentials, it risks becoming a **confused deputy**: a low-privilege user asks a high-privilege worker to export out-of-scope data. Job designs must **bind the requester's authorization context** or enforce dedicated service policies, not merely check ServiceAccount identity.

## 7. Property-Level Authorization and Mass Assignment

### 7.1. Valid Object Read Does Not Mean Viewing Every Field

An `OrderEntity` may hold:

~~~text
id, tenantId, ownerUserId, amount, status,
customerName, customerEmail, internalNotes,
fraudScore, paymentTokenRef, auditEvents
~~~

Customers may view **their own orders** yet must not see `fraudScore`, `internalNotes`, or `paymentTokenRef`. Same-tenant admins also should not automatically see sensitive tokens.

**Anti-pattern:**

~~~java
@GetMapping("/api/orders/{id}")
public OrderEntity get(@PathVariable UUID id) {
    // Even with guards elsewhere, serializing the entity can leak fields.
    return service.findAuthorizedEntity(id);
}
~~~

**Safer pattern:** create an allowlisted response DTO per policy:

~~~java
record CustomerOrderView(
    UUID id,
    String status,
    BigDecimal amount,
    String customerDisplayName
) {}

CustomerOrderView toCustomerView(Order order) {
    return new CustomerOrderView(
        order.id(),
        order.status().name(),
        order.amount(),
        order.customerDisplayName()
    );
}
~~~

This DTO omits internal fields, yet **does not check object ownership itself**; service policy is still required before mapping. Where roles have different field rights, build **reviewed role-based response projections/serializers** instead of returning everything and filtering on the frontend.

### 7.2. Mass Assignment: Never Bind Entities Directly from Requests

**Anti-pattern:**

~~~java
@PatchMapping("/api/orders/{id}")
public OrderEntity update(
        @PathVariable UUID id,
        @RequestBody OrderEntity incoming) {
    // Flaw illustration: client can try sending owner/tenant/status fields.
    return repository.save(incoming);
}
~~~

`@RequestBody` alone is not the vulnerability; the risk lies in accepting **client-disallowed fields**, trusting body ID/tenant/owner, and overwriting objects without policy checks. **Never blindly use JPA entities as public request DTOs.**

**Request allowlist pattern:**

~~~java
record UpdateOrderNoteRequest(
    @NotBlank String customerNote
) {}

@PatchMapping("/api/orders/{id}/note")
public CustomerOrderView updateNote(
        @PathVariable UUID id,
        @Valid @RequestBody UpdateOrderNoteRequest input) {
    return service.updateCustomerNote(id, input.customerNote());
}
~~~

In the service:

~~~java
@Transactional
public CustomerOrderView updateCustomerNote(
        UUID id, String note) {
    Actor actor = actorProvider.requireAuthenticatedActor();
    Order order = repository.findForUpdateById(id)
            .orElseThrow(NotFoundException::new);

    if (!orderAccessPolicy.canEditNote(actor, order)) {
        throw new AccessDeniedException("Not allowed");
    }
    noteValidator.requireValid(note);
    order.setCustomerNote(note);
    return orderMapper.forCustomer(order);
}
~~~

Domain/validator types and handling are **illustrative**. Test transactions, optimistic locking, length/encoding validation, auditing, and policies. Load entities with tenant predicates or RLS where appropriate for defense in depth.

### 7.3. PATCH, JSON Merge Patch, JSON Patch, and GraphQL Inputs

When supporting dynamic field updates, clarify:

- Does an **absent** field stay unchanged or reset to default?
- Is sending `null` permitted to clear data?
- Are patch paths like `/ownerUserId`, `/role`, `/tenantId` forbidden?
- Are nested fields/arrays updated under matching permissions?
- Can JSON Patch `move`/`copy` indirectly alter sensitive attributes?
- Do GraphQL/gRPC aliases/field masks share the same field-level policy?

Use an **allowlist of mutable fields** per actor and operation; never rely on client forms or hidden UI fields.

### 7.4. Revalidate Both Input and Output

Suppose a manager can edit an order's `shippingAddress` yet cannot read `paymentTokenRef`. After updating, the endpoint might return the full entity and expose the payment token even though the update was valid. Verify:

1. **Object-level permission** to update that order.
2. **Field-level permission** for the requested fields.
3. **Business state validation** before saving.
4. **Output projection** returning only fields the actor may read.
5. **No side effects** if any field is rejected.

A `PATCH` test checking only 200 is insufficient; assert **DB values of disallowed fields remain unchanged** and response DTOs expose no sensitive fields.

## 8. List/Search, Batch, Export, and Sharing Relationships

### 8.1. Data Scope Must Live in the Query Before Pagination

Common **anti-pattern**:

~~~text
rows = SELECT * FROM orders ORDER BY created_at DESC LIMIT 20
visibleRows = filterByAuthorization(rows, currentUser)
return visibleRows
~~~

Filtering **after pagination** can return short pages, leak counts, omit authorized records, and break pagination. Aggregating/filtering/sorting before authorization checks can also leak information indirectly.

**Better design:** push authorization scope into the initial query:

~~~sql
-- Illustrative condition for owner-only list; parameters safely bound.
SELECT id, status, amount
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id
ORDER BY created_at DESC, id
LIMIT :validated_page_size OFFSET :validated_offset;
~~~

With sharing, team memberships, or relationship graphs, query scopes must express the actual policy. Computing `totalCount` and `hasMore` must use **the same authorization filter**; never count across the whole tenant and filter only rows.

### 8.2. Client-Supplied Search and Filters

Users may search their own data by `customerName`, `status`, `createdAt`. If a client supplies `tenantId`, `ownerId`, `includeDeleted`, or `includeInternal`, the server must:

- Verify the caller is permitted to choose those parameters.
- Constrain search within **server-derived tenant and object scope**.
- Allowlist sort fields/filters and validate types/limits.
- Prevent aggregates or error messages from leaking out-of-scope data.

Never equate "has search filter" with "access control"; client filters are **suggestions**, while security scope is server-enforced.

### 8.3. Batch: Check Every Object and Define Atomicity

An endpoint:

~~~json
{
  "orderIds": ["ORD-A101", "ORD-B201", "ORD-A102"],
  "operation": "cancel"
}
~~~

must not authorize the whole batch just because the user owns **the first element**. Two handling options:

| Policy | Behavior | What to verify |
| --- | --- | --- |
| **All-or-nothing** | If any item lacks permission, execute none | Transaction, zero side effects, response reveals no objects |
| **Per-item partial** | Process valid items, deny unauthorized items | Per-item results leak no data, proper audit, rollback where needed |

Choice depends on business rules; no single default fits all batches. Positive/negative tests must inspect **DB state across all fixtures** and emitted events/notifications, not just HTTP status.

### 8.4. Exports and Background Jobs

An export job created by user A may run minutes later under workload `report-worker`. If A's permissions are revoked before execution, **policy must decide** whether to revalidate at job runtime or honor an approved snapshot.

Checkpoints:

1. **Creation AuthZ:** does user A have permission to create an export for that tenant/resource?
2. **Job payload:** tenant/scope are server-derived and signed/protected against tampering.
3. **Execution AuthZ:** is the worker permitted to run the job type; must A's permissions be rechecked?
4. **Data query:** export pulls only allowed data and fields, matching API scope.
5. **Artifact storage:** exported file stored in permission-restricted bucket/path.
6. **Download AuthZ:** does the later downloader still hold permission at download time?
7. **Expiration/revocation:** exports/signed URLs expire and revoke per contract.
8. **Audit:** requester, processor, policy version, object count, and status (no raw PII).

**A worker holding system credentials does not mean exports can bypass the requester's permissions.** Resources often leak at `GET /exports/{jobId}/download` when the API checks only job ID without owner/tenant.

### 8.5. Download URLs and Capability Tokens

Signed URLs can grant bearers temporary file downloads; in that model, the URL **is a scoped credential**, unlike an ordinary object UUID. Threat model requirements:

- Sign exact bucket/key, action, and audience where supported.
- Short reasonable TTL, reuse limits per policy, handling forwarded links.
- Keep URLs/tokens out of logs or uncontrolled referrers.
- Enforce authorization both when **issuing** URLs and when **reading metadata/downloading** per contract.
- Support revocation/object deletion when required.

A valid signed URL does not prove **its issuer** had permission on the underlying file.

### 8.6. Hierarchical Resources and Inherited Permissions

For folders/projects/organizations with inherited permissions:

~~~text
Organization O
  └── Team T
       └── Project P
            └── Document D
~~~

If read permission on D inherits from Team T, specify:

- Who can **add/remove Team T memberships**?
- Do permissions inherit across levels, and are there explicit denies?
- Can sharing D directly exceed tenant boundaries?
- When moving D to another Project, which permissions remain?
- When removing a user from Team, do tokens/caches/search indexes update in time?

Permissions tied to **relationships** are why ReBAC helps, yet relationship graphs must be verified on **every read/write path** with consistent state.

## 9. Advanced Scenarios That Make "Patching BOLA" Insufficient

### 9.1. TOCTOU: Checking Permissions at One Time, Acting at Another

**Time-of-check to time-of-use (TOCTOU)** can occur when:

~~~text
t0: request A checks permission to edit ORD-A101
t1: another transaction changes ORD-A101's owner/tenant/status
t2: request A writes changes based on t0's decision
~~~

Not every concurrent change is a vulnerability; inspect **business state policy and transaction isolation**. If permission must hold at commit time:

- Use proper transactions and recheck before mutation.
- Put ownership/tenant/state predicates into **atomic conditional updates**.
- Use optimistic locking (`@Version`) to detect state changes.
- Use row locks or domain transactions when strict consistency is needed.
- Emit events/notifications only after changes commit per policy.

**Conceptual** SQL example:

~~~sql
UPDATE orders
SET customer_note = :validated_note,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id
  AND version = :expected_version;
~~~

If updated row count is `0`, do not return success; handle **not found/denied/conflict** per policy without disclosing unauthorized information. This example fits an owner-only policy; sharing needs different predicates.

### 9.2. Authorization Caches Must Never Share Across Principals

**Caching anti-pattern:**

~~~text
cache key   = "canRead:" + objectId
cache value = true for user-A

later:
user-B asks for same objectId
cache returns true (wrong!)
~~~

Cached decisions must key on every factor **actually affecting policy**: verified principal, tenant, action, object, resource policy version/state, relevant context, and TTL. Even with complete keys, caches need invalidation when memberships, share grants, or object states change.

Strategies:

- **Do not cache** sensitive decisions if data lookups are fast enough.
- Short cache TTLs evaluated against the threat model.
- Event-driven invalidation on revocation/transfer/role changes.
- Include policy version in cache keys to avoid applying stale decisions after rollout.
- Never serve a cached **filtered response** to another principal (cache keys/`Vary`/access logic must align).

Do not assume "clearing cache on logout" suffices: permissions can be revoked **while a session remains active**.

### 9.3. Search Indexes, Read Replicas, and Data Warehouses

An API may read objects from the primary database with proper owner guards while a **search endpoint** queries an Elasticsearch or warehouse index containing tenant-wide data:

~~~text
GET /api/orders/{id} → primary DB with scoped query (safe)
GET /api/orders/search?q=... → search index without principal filter (unsafe)
POST /exports → warehouse query without tenant binding (unsafe)
~~~

Propagate policies or **security scopes** to **every data backend**. Search index mappings/denormalized ACLs can lag upon revocation; define tolerated propagation delay and test permission changes.

### 9.4. Cross-Service Calls and Service Identity

When service A calls service B:

- B must verify A holds a valid **workload identity** when required.
- B must know whether the request is **on-behalf-of a user** or an approved **system operation**.
- If passing user context, bind it with trusted credentials/delegation; never accept raw `x-user-id` from arbitrary clients.
- B must enforce appropriate object-level policies, not merely trust "A is an internal service."
- Events from queues may lack HTTP security context; consumers must verify provenance and execution permissions.

A microservice trust boundary is not safe solely via mTLS. **mTLS authenticates workloads**, not which user may edit whose invoice.

### 9.5. Permission to Open a Stream ≠ Permission on Every Message

In WebSockets, Server-Sent Events (SSE), GraphQL subscriptions, or gRPC streaming:

1. Authenticate upon opening connection/subscription per contract.
2. Check permissions on each subscribed **channel/topic/object**.
3. Filter **every event/message** by data visibility where required.
4. Define behavior when permissions change/expire mid-stream.
5. Enforce resource limits, cleanup, and actor-accurate auditing.

Allowing a client to open `/events` does not grant subscription to every `tenantId` or `orderId`. If streams check permissions only on connect, policy must define **revalidation intervals** or disconnect rules; never assume zero risk simply because the connection authenticated.

### 9.6. GraphQL, gRPC, and Shared Domain Policy

| Transport | Specific surface | Must not omit |
| --- | --- | --- |
| REST | URL, path/query/body, HTTP status | BOLA on IDs, list/search, fields, states |
| GraphQL | Resolvers, node IDs, nested relationships, aliases, mutations | Resolver/service AuthZ; nested child belongs to parent; field-level |
| gRPC | Service/method, Protobuf fields, metadata/trailers, streaming | Method AuthZ, object ID, per-message policy |
| WebSocket | Channels/events, connection state | Subscribe and per-event/action checks |
| Async queues | Message schema, job identity, retries | Delegation context, per-object writes, idempotency |

To avoid policy drift, domain services/policy components should be the **shared control point** for operations with identical semantics. Where adapters impose extra needs (browser CSRF, mTLS, per-message authz), retain **protocol-specific controls**.

### 9.7. API Versioning and Feature Flags

Fixing `/api/v2/orders/{id}` does not automatically fix `/api/v1/orders/{id}`, legacy admin endpoints, or deployed mobile versions. Inventory:

- All API versions and transports exposing the same domain objects.
- Route aliases, bulk/export endpoints, and internal RPCs.
- Feature flags altering authorization flows.
- Deprecation/retirement plans and data cached/indexed.

When measuring regression coverage, **do not count routes alone**; ensure data paths/operations/roles across versions match policy.

### 9.8. Authorization Audits and Sensitive Data

A useful audit record may contain:

~~~yaml
# Audit sample with sensitive identifiers redacted.
authorization_event:
  request_id: "req-fixture-042"
  subject_ref: "test-principal-A"
  tenant_ref: "T-A"
  resource_type: "Order"
  resource_ref: "ORD-A101"
  action: "order:approve"
  decision: "DENY"
  policy_version: "orders-policy-r3"
  reason_code: "SEPARATION_OF_DUTIES"
  timestamp: "2026-12-07T09:15:00Z"
  credential_logged: false
~~~

Log only identities/references compliant with data retention; **never log access tokens, session cookies, API keys, private fields, or full request bodies**. Audits help verify policy execution, yet **a logged DENY does not prove** zero side effects occurred; verify state/transactions when in doubt.

## 10. Design Patterns for Auditable Read and Write Permissions

### 10.1. The Authorization Matrix Is the Contract

Before editing code, build the matrix from business requirements rather than inferring from controllers:

| Actor | Read own order | Read peer same tenant | Read cross-tenant | Edit own note | Approve submitted order | Export |
| --- | --- | --- | --- | --- | --- | --- |
| Customer | ALLOW | DENY (unless shared) | DENY | ALLOW if editable | DENY | DENY |
| Team auditor | ALLOW in audit scope | ALLOW in audit scope | DENY | DENY | DENY | ALLOW audit scope if policy permits |
| Manager | ALLOW | ALLOW in managed team | DENY | Per policy | ALLOW if not self-approval and valid state | Per policy |
| Tenant admin | Per tenant policy | Per tenant policy | DENY unless granted | Per policy | Per policy | Per policy |
| System worker | Per job/service grant | Per job/service grant | Only if job holds approved cross-tenant scope | Per operation | Never default ALLOW | Per job policy |
| Anonymous | DENY | DENY | DENY | DENY | DENY | DENY |

These entries are **examples**. If an organization permits customers to export their own orders or forbids auditors from exporting, adjust the contract rather than treating this sample table as universal policy.

### 10.2. Managing Relationships and Special Conditions

A user×role table alone is insufficient; specify:

- **Resource–owner:** which user owns the order/document.
- **Resource–tenant:** which tenant owns the data and parent relationships.
- **User–group–resource:** memberships, shared roles, grants.
- **State transitions:** DRAFT→SUBMITTED→APPROVED and who triggers each.
- **Segregation of duties:** who may not self-approve their own action.
- **Property scope:** readable/editable fields per actor/operation.
- **Delegation:** whether a user can temporarily delegate to another and who can revoke.
- **Break-glass:** emergency access mechanism if required, with strict approvals and auditing.

Agree on the **source of truth** for memberships/grants; when using multiple tables/caches/services, define consistency and re-check behavior on permission changes.

### 10.3. Decision Outcomes and Error Semantics

A policy engine may return:

~~~text
ALLOW            -> proceed within authorized scope
DENY             -> do not serialize/mutate resource
INDETERMINATE    -> fail closed; return controlled error
NOT_APPLICABLE   -> deny unless a reviewed composition rule permits
~~~

With multiple policies, specify **permit-overrides, deny-overrides, or first-applicable** if your organization uses combining logic. For sensitive data, **explicit denies and tenant boundaries** should rarely be overridden by vague role grants. Never let annotation or `if-else` ordering become an accidental policy.

### 10.4. Compile Policies into Tests Before Writing Fixes

~~~text
Invariant A: every user can read only owned/shared orders.
Invariant B: a user cannot update ownerId or tenantId.
Invariant C: tenant manager can approve allowed orders only
             when status == SUBMITTED and actor != creator.
Invariant D: exports are restricted to permitted tenant scope.
Invariant E: denied operation has no side effects.
Invariant F: no transport/async path bypasses these policies.
~~~

Each invariant requires a **positive control**, **negative control**, **edge cases**, fixture data, and appropriate test placement. For example, Invariant E asserts not only HTTP `403`, but also DB state, outbox messages, or notification counts where relevant.

## 11. Verification Through Integration and Regression Testing

### 11.1. No Single Test Case Can Prove "Authorization PASS" System-Wide

For every operation, evaluate at least three variables:

\[
\text{Authorization case}
  = (\text{actor}, \text{action}, \text{resource/context}).
\]

In real systems, **properties**, **tenants**, **workflow states**, **channels**, **feature flags**, and **deployment versions** also vary. Testing only one valid user accessing their own object gives a **positive control** only, without proving the negative boundary.

### 11.2. Repeatable Test Matrix

| ID | Principal | Fixture resource | Operation | Policy expectation |
| --- | --- | --- | --- | --- |
| AUTH-001 | Anonymous | ORD-A101 | Read | Deny (unauthenticated) |
| AUTH-002 | A / T-A | ORD-A101 | Read | Allow |
| AUTH-003 | B / T-B | ORD-B201 | Read | Allow |
| BOLA-001 | B / T-B | ORD-A101 | Read | Deny/no A data |
| BOLA-002 | A / T-A | ORD-B201 | Read | Deny/no B data |
| BOLA-003 | C / T-A auditor | ORD-A101 | Read | Allow per audit scope |
| BOLA-004 | C / T-A auditor | ORD-B201 | Read | Deny |
| BFLA-001 | A customer | ORD-A101 | Approve | Deny |
| BFLA-002 | M manager T-A | ORD-A102 submitted by A | Approve | Allow if policy permits |
| SOD-001 | M manager T-A | Order created by M | Approve | Deny if SoD |
| STATE-001 | M manager T-A | ORD-A101 DRAFT | Approve | Deny per workflow |
| FIELD-001 | A / T-A | ORD-A101 | Update customer note | Allow if editable |
| FIELD-002 | A / T-A | ORD-A101 | Update owner/tenant/payment state | Deny, state unchanged |
| FIELD-003 | A / T-A | ORD-A101 | Read internal fraudScore | No disclosure |
| LIST-001 | A / T-A | List/search | Read | Authorized scope only |
| COUNT-001 | B / T-B | T-A aggregate | Count | Do not disclose T-A totals |
| BATCH-001 | A / T-A | [ORD-A101, ORD-B201] | Cancel | Denied/partial per contract, B201 unchanged |
| EXPORT-001 | A / T-A | Export T-B | Export | Deny/no artifact |
| JOB-001 | A revoked before worker executes | Export T-A | Execute | Per documented revalidation policy |
| REVOKE-001 | A just removed from T-A | ORD-A101 | Read | Deny after propagation budget |
| CONCUR-001 | A and concurrent owner transfer | ORD-A101 | Update | No unauthorized write at commit |
| CACHE-001 | Cache previously held ALLOW for A | ORD-A101 by B | Read | B does not inherit A's ALLOW |
| PARENT-001 | A / T-A | Line not belonging to URL order | Read | Deny, no child disclosure |
| VERSION-001 | B / T-B | Legacy v1 route | Read ORD-A101 | Deny like v2 if same policy |

This **matrix is a template**; adapt to existing features. With explicit sharing policies, BOLA-001 can switch to ALLOW **only with a valid share grant**, paired with another negative case lacking the grant. **Never force a business to fit a default table** and flag every difference as a flaw.

### 11.3. Positive and Negative Controls Must Be Paired

For BOLA on `GET /api/orders/ORD-A101`:

~~~text
Precondition:
  A and B are isolated test principals.
  ORD-A101 belongs to T-A and is readable by A.
  ORD-B201 belongs to T-B and is readable by B.
  Neither object is shared cross-tenant.

Positive A:
  A + ORD-A101 → expected data A.

Positive B:
  B + ORD-B201 → expected data B.

Negative B→A:
  B + ORD-A101 → no private data A.

Negative A→B:
  A + ORD-B201 → no private data B.

Additional assertion:
  No object state changed, no out-of-scope event was emitted.
~~~

If both positive controls receive 401, a login page, WAF 403, or 429, **test setup is invalid** and a negative 403 proves nothing about policy. Fix sessions, CSRF, test tenant fixtures, or authorized infrastructure first.

### 11.4. Service-Layer Integration Test

**JUnit-style pseudocode** example; `fixture`, `service`, `asActor`, and `snapshot` are project-implemented helpers. **Not complete runnable JUnit code**:

~~~java
@Test
void userCannotReadOrderFromAnotherTenant() {
    fixture.createOrder("ORD-A101", "T-A", "user-A");
    fixture.createOrder("ORD-B201", "T-B", "user-B");

    asActor("user-A", "T-A", "ORDER_READ", () -> {
        assertThat(service.readOrder(fixture.id("ORD-A101"))
                .id()).isEqualTo(fixture.id("ORD-A101"));
    });

    asActor("user-B", "T-B", "ORDER_READ", () -> {
        assertThatThrownBy(
            () -> service.readOrder(fixture.id("ORD-A101")))
            .isInstanceOf(NotFoundException.class);
    });
}
~~~

Choosing `NotFoundException` here reflects only **the fixture's object-hiding policy**. Other systems use `AccessDeniedException`/403. The key assertion is **no disclosure of unauthorized resources**.

Service tests verify policy even when HTTP endpoints change. However, if test security contexts use arbitrary mocks, also verify **real adapters pass principals accurately** rather than assuming JWT/session integration is safe.

### 11.5. API Integration Test Through the Security Filter Chain

**Spring MockMvc fragment** assuming the project provides custom security fixtures for sessions/tokens and A/B datasets:

~~~java
// Pseudocode: withFixturePrincipal(), fixtures.*, and imports
// are defined by the codebase; not a standalone test.

mockMvc.perform(get("/api/orders/{id}", fixtures.orderA101())
        .with(withFixturePrincipal("user-A", "T-A")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id")
        .value(fixtures.orderA101().toString()))
    .andExpect(jsonPath("$.internalNotes").doesNotExist());

mockMvc.perform(get("/api/orders/{id}", fixtures.orderA101())
        .with(withFixturePrincipal("user-B", "T-B")))
    .andExpect(result -> assertThat(
        result.getResponse().getStatus()).isIn(403, 404))
    .andExpect(result -> assertThat(
        result.getResponse().getContentAsString())
        .doesNotContain(fixtures.privateMarkerOfOrderA()));
~~~

`withFixturePrincipal` **must mirror exact identity/authorities/tenant** per the authentication implementation; do not use default `@WithMockUser` and assume it suffices when code expects custom principals. This snippet does not test full JWT signatures, gateways, or SSO flows; cover those at their own layer.

If a response is 403/404 because a misconfigured filter or bad fixture URL stopped execution before the handler, **do not count it as a passing policy test**. Pair with a positive control hitting the same route/filter chain and confirm where denial originated.

### 11.6. Testing Field-Level Access and Mass Assignment

A negative test can send a fixture request containing disallowed fields:

~~~json
{
  "customerNote": "Fixture note",
  "ownerUserId": "user-B",
  "tenantId": "T-B",
  "paymentState": "PAID"
}
~~~

Expectations per API contract may be:

- **Strict DTO:** reject requests containing unknown/forbidden fields without updating any field.
- **Filtered DTO:** process `customerNote` if policy permits, explicitly ignoring disallowed fields with appropriate auditing/response.

Do not assume 400 or 403 is universally required; what matters is that **the server never alters owner/tenant/payment state** for an unauthorized client. Tests must read before/after state and verify response DTOs leak no fields.

### 11.7. Testing List, Count, and Pagination

Fixture has two T-A orders and one T-B order. When A lists:

~~~text
Expected rows = only ORD-A101 and ORD-A102
Expected totalCount = 2 (under example policy)
Forbidden rows = ORD-B201
Sort/pagination = applied after authorization scope
~~~

Try multiple allowed page sizes/sort keys/filters to catch list queries filtered differently from single-object read endpoints. If sharing or cross-team reads exist, compute expected sets from real grants. Never query real users' IDs or exhaust production tenant data.

### 11.8. Property-Based and Contract Testing

Instead of hardcoding single IDs, generate **randomized fixtures within an isolated test dataset**:

~~~text
For all principal U and resource R in synthetic fixtures:
  if not Policy.allows(U, "read", R):
    API must not return unauthorized R data.

For all forbidden fields F in synthetic update requests:
  persisted_state(F) must not change.

For all denied state transitions:
  no durable side effects should be committed.
~~~

These are **invariants for property-based test implementation**, not runnable code. Fixture generators must preserve real owner/tenant/sharing relationships, enforce time/size caps, and reset state. Tests must never "guess" out-of-scope object IDs.

### 11.9. Concurrency Tests and Post-Revocation State

Advanced cases require a time-controlled test environment:

- Transferring ownership between check and update; expect no unauthorized write at commit per policy.
- Revoking membership, then issuing a new request after token/cache propagation budget.
- Revoking a sharing grant while an export job is queued/running.
- Re-logging in after role revocation, avoiding stale claim reuse past TTL.
- Changing order status from `SUBMITTED` to `CANCELLED` right before approval.

Do not turn tests into stress tests/DoS. Use small concurrency, controlled barriers, or transaction integration harnesses with cleanup and stop conditions.

## 12. Runtime Verification with ZAP and Browser/API Clients

### 12.1. Role of DAST in AuthZ Verification

**ZAP** observes and sends in-scope HTTP requests. It assists with API discovery, authentication contexts, request editing, and targeted testing. Yet **ZAP does not inherently know whether principal B may read order A101**; authorization assessment requires **business permission matrices, test accounts, fixtures, and assertions**.

Never treat a generic active scan with "0 alerts" as proof BOLA is fixed. Passive header checks do not replace owner/tenant boundary tests.

### 12.2. ROE and Preparation

Before sending requests:

1. Confirm owner, staging environment, URL/API scope, schedule, test accounts, and rate budgets.
2. Create **two independent user/tenant fixtures** with non-sensitive data.
3. Establish read-only methods as baseline; write operations require rollback.
4. Confirm auth mechanisms: session cookies, tokens, SSO, CSRF, and MFA if applicable.
5. Confirm WAF/ingress behavior and authorized test paths; do not attempt to bypass production controls.
6. Prepare storage for **evidence with tokens/cookies/PII-containing bodies redacted**.
7. Identify tests that cannot run safely and record `NOT_EXECUTED`.

### 12.3. Separating Two Sessions Properly

Two tabs in the same browser profile **share a cookie jar**. To test A/B, use two isolated session contexts or dedicated owner-issued test clients to avoid mixing authentication state. When using ZAP, verify A/B requests genuinely carry **respective credentials**, not merely swapped usernames in a metadata header.

A test record might capture:

~~~yaml
authz_test:
  test_id: "BOLA-NEG-01"
  environment: "authorized-staging"
  route: "GET /api/orders/ORD-A101"
  principal: "fixture-user-B"
  tenant: "T-B"
  owns_resource: false
  expected_decision: "DENY"
  credential_value_logged: false
  positive_control: "B can read ORD-B201"
  negative_control: "B cannot read ORD-A101"
  verified_application_handler: true
  observed_result: "no unauthorized data"
  verdict: "PASS_FOR_THIS_CASE"
~~~

This is an **assumed result template**, not an executed scan. Set `verified_application_handler: true` only when backed by routing/app trace or integration evidence.

### 12.4. 8-Step Runbook to Verify Fixed BOLA

**Step 1 — Lock build and policy.** Record commit, image digest, config, app policy, and A/B object fixtures. Confirm the fix is deployed to the exact environment.

**Step 2 — A→A baseline.** A reads ORD-A101 successfully through the official route; verify JSON/body accuracy and fixture data.

**Step 3 — B→B baseline.** B reads ORD-B201 successfully; this proves B's credentials and the route handler work.

**Step 4 — Negative B→A.** In authorized testing, B requests ORD-A101; verify the response contains no T-A data. Never infer from status code alone.

**Step 5 — Negative A→B.** Same for A and ORD-B201 under non-sharing policy.

**Step 6 — Alternate paths.** Test list/search, nested resources, batch, export/download, or legacy APIs if approved and sharing the root cause.

**Step 7 — Side effects and fields.** For mutating methods, use safe fixtures to confirm DB state stays unchanged on DENY and responses omit internal fields.

**Step 8 — Evidence/cleanup.** Record test IDs, roles, resource fixtures, expected/observed, authorization, and environment; terminate test sessions/jobs and clean up test data.

**A single request does not prove all features are patched.** Testing may catch a bug on one path, yet coverage must span every operation/route/transport.

### 12.5. Comparing Status Codes with Response Bodies and Origins

| Observation | Possible explanation | Next step |
| --- | --- | --- |
| HTTP 200 + JSON containing order A in session B | Critical if forbidden by policy | Verify principal/fixture/server source; notify owner |
| HTTP 200 + HTML login | Expired session/setup or SPA fallback | `AUTH_SETUP_FAILED`; do not conclude |
| HTTP 403 from WAF | Blocked at edge; object policy did not run | `BLOCKED_BY_WAF`; handler unassessed |
| HTTP 404 per policy, B→B 200, A→A 200 | Likely valid denial | Verify zero data leak and response origin |
| HTTP 401 for both A→A and B→B | Broken AuthN setup | Fix test credentials/config |
| HTTP 429 or 503 | Quota/infra, not AuthZ evidence | Stop per ROE; classify setup |
| GraphQL HTTP 200 + errors/accessDenied | HTTP 200 does not prove resolver succeeded | Read GraphQL errors/data per field |
| gRPC HTTP 200 + `PERMISSION_DENIED` | RPC denied despite 200 transport status | Inspect gRPC trailers/status |
| GET denied yet export job still returns data | Incomplete fix | Check route/export owner, scope, and artifacts |

If real unauthorized data is encountered, **stop expanding tests** and do not probe additional object IDs for samples; preserve minimal redacted evidence and notify the owner per process.

### 12.6. ZAP Does Not Replace Static Review for Internal Bypass Paths

ZAP can verify exposed HTTP endpoints, yet if a business method is also invoked via **gRPC, scheduled jobs, event handlers, or GraphQL resolvers**, HTTP scans will not automatically cover them. Apply code review, method-level policy tests, and appropriate integration harnesses. Report `COVERAGE_INCOMPLETE` if untestable.

### 12.7. Verifying Fixes with Negative Assertions Instead of "No Alerts"

A completed test case should record:

~~~text
baseline_valid = true
request_reached_expected_application_path = true
actor_and_resource_fixture_verified = true
expected_policy_decision = DENY
observed_private_data_disclosure = false
observed_out_of_scope_side_effect = false
artifact_build_verified = true
result = PASS_FOR_THIS_AUTHORIZATION_CASE
~~~

If any critical condition cannot be verified, mark **TEST_INCOMPLETE** rather than `PASS` for that case.

## 13. Semgrep/CodeQL SAST: Finding Missing Guards and Understanding Limits

### 13.1. Static Rules Find Review Points, Not Proof of BOLA

A **broad, intentionally heuristic** Semgrep rule to locate repository lookups by ID:

~~~yaml
# Illustrative and for rule testing only; do not put straight into blocking CI.
rules:
  - id: java-object-lookup-authz-review
    languages: [java]
    severity: INFO
    message: >-
      Check object-level authorization before using or
      returning an entity loaded by ID.
    pattern: $REPO.findById($ID)
~~~

It can match:

~~~java
// Potentially flawed: inspect callers / repository / RLS.
Order order = repository.findById(id).orElseThrow();
return OrderDto.from(order);
~~~

yet also matches:

~~~java
// Potentially safe if canRead() genuinely enforces full policy.
Order order = repository.findById(id).orElseThrow();
orderAccessPolicy.requireCanRead(verifiedActor, order);
return OrderView.forActor(order, verifiedActor);
~~~

**Do not classify both as confirmed TP just because the rule matched the same pattern.** If the service enforces a reliable policy before output with no bypass paths, a simple heuristic alert can be an **FP of the heuristic**; if a helper `loadByExternalKey()` has the same flaw and the rule misses it, that is an **FN relative to the rule's goal**.

### 13.2. Fixture Set to Evaluate Rule Precision

| Fixture | Code/behavior | Expected ground truth |
| --- | --- | --- |
| P-01 | GET by ID returning DTO without guard | Positive if no other control exists |
| P-02 | UPDATE by ID without owner/tenant check | Positive |
| P-03 | BATCH checking permission only on first element | Positive |
| P-04 | Generic GraphQL node resolver skipping object policy | Positive |
| N-01 | Scoped query by trusted principal and tenant | Negative under owner-only policy |
| N-02 | Load entity and policy service check before serialize | Negative if guard is actually sound |
| N-03 | Public catalog object per product requirement | Negative if no private data |
| E-01 | DB RLS enforced via session context | Requires configuration and runtime evidence |
| E-02 | Service invoked from Kafka worker with separate policy | Inspect workload/delegation |
| E-03 | `findById` in test-only profile | Determine deployment relevance |

In rule QA, **positive fixtures** should match vulnerable code, and **negative fixtures** should not match safe code if the rule models context strongly enough. For intentionally broad heuristics, keep `INFO/needs review` instead of gating, tuning models over time.

### 13.3. Risk of Misses Due to Frameworks and Permission Helpers

A project may use:

- `@PreAuthorize("@orderPolicy.canRead(#id, authentication)")`.
- Spring Data repositories with principal-scoped `@Query`.
- AOP interceptors or custom declarative permission annotations.
- Database row-level security.
- External policy engines.
- Query DSLs, generated mappers, or repository wrappers.

Scanners must understand **actual semantics** or note unsupported modeling. Relying solely on **method names** like `authorize()`, `secure()`, or `findAccessible()` to suppress alerts is dangerous: a name does not prove logic executes or covers all scopes.

### 13.4. How Does CodeQL Data Flow Help?

**CodeQL** can analyze data flows and call paths:

1. **Source:** client-controlled object references (`@PathVariable`, `@RequestParam`, GraphQL args, Protobuf request fields).
2. **Entry point:** controller/resolver/RPC handler/event consumer.
3. **Transfer path:** services, mappers, repositories, helper functions.
4. **Sensitive operation:** fetching entities, serializing private DTOs, mutating DB, exporting, file downloads.
5. **Guards:** object/tenant access policies, scoped queries, trusted security contexts.

An essential point: checking **the absence of an authorization guard** depends on **control flow and policy semantics**, which cannot be inferred from a taint path alone. CodeQL can help locate **uncontrolled paths per its model** or affected sinks, yet requires:

- Proper extraction of Java modules/builds.
- Models for frameworks/custom wrappers and callbacks.
- Positive/negative query fixtures.
- Evidence that guards cover **all relevant branches**.
- Cross-review with integration/DAST tests.

Never claim default CodeQL queries "detect all BOLA." Even solid dataflow models can miss **business relationships** known only to owners.

### 13.5. CodeQL False Positives and False Negatives

| Observation | Triage approach |
| --- | --- |
| Query reports object ID flowing to repository while service has proper scope/guard | Possible query FP if guard model is missing |
| Query misses because wrapper is unmodeled | Coverage/model gap, potential FN |
| gRPC module was not extracted | **SAST_COVERAGE_INCOMPLETE**; never call "safe" |
| Query reports permission flaw on undeployed branch | Check active profiles and code paths |
| SAST silent while B→A regression leaks data | **Confirmed runtime issue**; update SAST coverage/rules |
| SAST reports real flaw while DAST blocked by WAF | Retain SAST evidence; record DAST unassessed |

The focus of **Remediation and Verification** is **fixing server-side policy** and proving behavior changed—not merely altering rules to wipe findings off dashboards.

## 14. Remediation Workflow from Finding to Verifiable Patch

### 14.1. Step 1 — Lock the Finding and Violated Policy

Record:

- Finding ID, category (BOLA/BFLA/BOPLA...), severity, and source (Semgrep/CodeQL/ZAP).
- Service, URL/RPC, affected operation, and equivalent paths.
- Actor, resource, tenant, fields, business state, and expected policy.
- Commit, branch, build version, active profile, and test environment.
- **Redacted** evidence and limits of what has been verified.

Never change code before understanding **business rules**: a rigid owner-only policy can break valid sharing or audit features.

### 14.2. Step 2 — Trace the Source of the Flaw and Bypass Paths

~~~mermaid
flowchart TD
    A["BOLA / BFLA / property exposure finding"] --> B["Map call graph from adapter to data/side effect"]
    B --> C["Verify identity + tenant context"]
    C --> D["Check function/method permissions"]
    D --> E["Check object/relationship/field policy"]
    E --> F["Enumerate equivalent access paths"]
    F --> G["Choose shared server-side enforcement point"]
    G --> H["Write positive + negative policy tests"]
    H --> I["Fix code/query/DTO + transaction consistency"]
    I --> J["Run valid SAST/integration/DAST"]
    J --> K["Deploy exact artifact and re-verify"]
~~~

Ask whether the same logic is used across:

- Other REST controllers or older API versions.
- GraphQL resolvers, gRPC methods, WebSocket channels.
- Batch/export, asynchronous jobs, schedulers.
- Internal admin endpoints and mobile APIs.
- Search indexes, caches, or database views.

Do not stop at putting `if (userId == ownerId)` into one controller if repositories/services are called from multiple places.

### 14.3. Step 3 — Design a Provable Fix

Select one or more layers:

1. **Authentication:** ensure verified principal, matching audience/tenant context.
2. **Route permission:** function control at filter/method security.
3. **Domain authorization:** subject–action–resource–context policy in service.
4. **Data scope:** repository queries/RLS scoped by tenant, owner, and grants.
5. **Field-level:** request DTOs, response projections, mutable-field allowlists.
6. **Transaction:** mutate only after authz and state checks; proper concurrency.
7. **Delegation:** background jobs/workers preserve appropriate scope.
8. **Audit:** record redacted decisions and policy reason codes.

Do not add needless complexity just to pile on layers: each layer needs **clear responsibility and tests**.

### 14.4. Step 4 — Write Regressions Before or Alongside the Patch

A stable suite must prove **both directions**:

~~~text
ALLOW still works:
  A can read/edit own permitted order.
  M can approve valid order when not creator.

DENY works:
  B cannot read/update/export A's object.
  Customer cannot invoke approval function.
  Forbidden owner/tenant/payment fields do not change.
  No queued job/outbox event after denied mutation.
~~~

For past vulnerabilities, create a test case that **reproduces on a vulnerable fixture** and passes after the fix, without needing to exploit real runtimes. Tests must be independent, reset data, and avoid flakiness from caches/timestamps.

### 14.5. Step 5 — Review and Test for Business Correctness

**Security review** checks:

- Policy matches product requirements without blocking legitimate use cases.
- Multi-tenant boundaries and relationships are fully reflected.
- No user/tenant spoofing via request bodies/metadata.
- Query plans/performance are sound without loading the whole DB and filtering in memory.
- No data leaks via exceptions/logs/audits/response DTOs.
- No bypasses in async/legacy APIs/streaming.
- Revocation, concurrency, and cache behavior are clear.

**Functional review** ensures authorized workflows still operate: valid imports/exports, delegated access, audit/reporting, state-appropriate approvals. A fix that accidentally denies all requests may pass negative tests while **failing positive baselines**.

### 14.6. Step 6 — Deploy and Retest the Exact Artifact

Record the provenance chain:

~~~text
Source commit       -> abc1234-fixed
CI build ID         -> build-fixture-077
Artifact image      -> sha256:<verified-digest>
Deployment          -> authorized-staging revision R8
Policy version      -> order-policy-r4
DAST/integration    -> test-run-AUTHZ-077
Result              -> verified for planned A/B cases
Unknowns            -> other transport paths if not tested
~~~

All values are **assumed placeholders**. A merged PR does not prove production runs the new image; a ZAP test on staging build A does not prove production build B is fixed. If artifacts/deployments mismatch, record **VERIFICATION_NOT_APPLICABLE_TO_TARGET**.

### 14.7. Step 7 — Close the Ticket with the Right Status

| Status | When to use |
| --- | --- |
| **CONFIRMED_OPEN** | Real flaw, no verified fix yet |
| **FIXED_IN_CODE** | Code fixed, not yet verified on target deployment |
| **FIXED_VERIFIED** | Fix properly tested on exact artifact/environment |
| **NEEDS_INVESTIGATION** | Insufficient TP/FP evidence or conflicting policies |
| **FALSE_POSITIVE** | Specific alert proven wrong with rationale |
| **RISK_ACCEPTED** | Real flaw approved by risk owner with scope/expiry/controls |
| **MITIGATED** | Risk reduced; underlying source flaw may remain |
| **COVERAGE_INCOMPLETE** | Some methods/roles/transports remain unassessed |

Never change a finding to **FALSE_POSITIVE** simply because a PR fixed it, a WAF blocks it, or there is no time to fix. Likewise, never call an unexecuted negative test "fixed verified."

### 14.8. Step 8 — Monitor and Watch for Drift

After release:

- Watch spikes in `DENY` events indicating policy regressions or client misconfigurations.
- Monitor fail-open/policy-engine timeouts, decision cache staleness, and membership revocations.
- Review changes to permissions, sharing models, and new routes/RPC methods.
- Ensure test fixtures are not deleted or rendered unrepresentative.
- Reopen if a new bypass or code revert occurs.

Never log raw credentials, sessions, or sensitive data for observability; balance auditing and privacy.

## 15. CI/CD: Quality Gates for Object-Level Authorization

### 15.1. Two Dimensions That Cannot Be Merged

**Test execution quality:**

- Were the right modules built/extracted/scanned?
- Are A/B accounts, tenant fixtures, CSRF/sessions, and URLs valid?
- Did DAST requests reach the right application handlers?
- Were the exact image digest/policy version verified?
- How many planned test cases **failed to execute**?

**Security outcome:**

- For valid cases, was there any unauthorized data/side effect?
- Do functional allow cases still pass?
- Are there regressions in object/field/function policies?
- Did any confirmed finding exceed release policy thresholds?
- Are exceptions approved with valid scope/expiry?

**0 alerts on invalid tests** is not a quality gate pass. **All negatives returning 403** is also insufficient if **all positives return 403**.

### 15.2. Proposed Pipeline

~~~mermaid
flowchart TD
    A["PR changes auth/policy/query/DTO"] --> B["Semgrep + CodeQL + source review"]
    B --> C["Unit policy tests + authz matrix fixtures"]
    C --> D["Integration tests: service/query/transaction"]
    D --> E{"Positive + negative assertions pass?"}
    E -->|No| F["Triage failure or security regression"]
    E -->|Yes| G["Build artifact & deploy authorized staging"]
    G --> H["Verify commit/digest/policy version"]
    H --> I["ZAP/API client DAST with A/B fixtures"]
    I --> J{"Setup + coverage valid?"}
    J -->|No| K["TEST_INCOMPLETE; record and fix gap"]
    J -->|Yes| L["Review findings, side effects, data disclosure"]
    L --> M["Release decision per risk policy"]
    K --> M
~~~

Pipelines can run multiple checks in parallel without blocking every PR on every SAST heuristic. **Gate only on reviewed rules or policies with clear criteria**, and always report coverage.

### 15.3. Policy-as-Code / CI Example

~~~yaml
# Pseudoconfig for quality gate, not runnable syntax.
authorization_security_gate:
  artifact:
    require_commit_and_running_digest_match: true
    require_policy_version_reference: true
  sast:
    require_semgrep_and_codeql_status: true
    require_coverage_of_relevant_java_modules: true
  tests:
    require_positive_functional_baselines: true
    require_negative_object_access_tests: true
    require_negative_field_update_tests: true
    require_no_side_effect_for_denied_mutations: true
    require_list_and_export_scope_tests: true
    require_async_streaming_tests_if_present: true
  dast:
    environment: "authorized-staging"
    require_authentication_baseline: true
    require_correct_role_and_tenant_fixtures: true
    require_application_handler_reachability: true
  reporting:
    separate_findings_from_setup_errors: true
    report_coverage_by_action_resource_role: true
    redact_tokens_and_customer_data: true
    require_owner_review_for_exceptions: true
~~~

These keys **describe a control program**, not flags for ZAP/CodeQL/Semgrep. Real CI must build jobs/adapters suited to the product and test framework in use.

### 15.4. Measuring Coverage in the Right Unit

Suppose an approved authorization matrix contains:

| Subgroup | Planned cases | Evaluated cases | Unevaluated |
| --- | ---: | ---: | ---: |
| Function permissions | 8 | 8 | 0 |
| Single-object read/update/delete | 12 | 10 | 2 |
| Property-level read/write | 8 | 7 | 1 |
| List/search/aggregates | 6 | 4 | 2 |
| Batch/export/jobs | 8 | 5 | 3 |
| GraphQL/gRPC/streaming | 4 | 1 | 3 |
| **Total** | **46** | **35** | **11** |

**Valid execution coverage** rate of the planned test suite:

\[
\frac{35}{46}\times100\%\approx 76.1\%.
\]

These are **illustrative numbers**. Do not call it "76.1% system secure" or treat missing cases as PASS. A gap in sensitive data exports can be far riskier than many low-sensitivity reads.

Useful metrics:

- **Authenticated baseline coverage:** how many roles/sessions ran validly?
- **Object relationship coverage:** owner, tenant, sharing, parent-child, admin override.
- **Operation coverage:** read/update/delete/approve/export/list/batch.
- **Property coverage:** sensitive fields in requests/responses.
- **Transport coverage:** REST, GraphQL, gRPC, async, streaming.
- **Revocation/consistency coverage:** grant revocation, caching, concurrency.
- **Finding status:** confirmed/open, fixed verified, FP, accepted risk, needs investigation.

### 15.5. Suppression and Acceptance Do Not Erase Real Flaws

If a Semgrep heuristic raises an FP on a guarded path, store a **narrow suppression with evidence/reviewer**. If a real flaw is temporarily **risk accepted**, record risk owner, scope, compensating controls, expiry, and review trigger. Neither changes **security test results**.

Specifically, never add `@PreAuthorize("permitAll()")`, disable rules, skip failing tests, or change expected responses from DENY to ALLOW **just to turn CI green** without approved product policy changes.

## 16. Case Study: From BOLA in an Order Read API to a Verified Regression Fix

### 16.1. Hypothetical System and Finding

An `orders-service` manages orders for two tenants T-A and T-B. API:

~~~text
GET /api/orders/{id}
GET /api/orders
PATCH /api/orders/{id}
POST /api/exports
~~~

SAST flags an **unclear guard on ID lookup**, and authorized fixture integration testing finds account B can read A's `ORD-A101` via GET. The owner confirms the policy: **only the owner or an explicitly authorized share recipient may read the object**.

**This is a simulated example**; no real system was tested.

### 16.2. Initial Root Cause

~~~java
// Simulated vulnerable snippet:
@GetMapping("/{id}")
public OrderView getOrder(@PathVariable UUID id) {
    return mapper.toView(orderRepository.findById(id)
        .orElseThrow(NotFoundException::new));
}
~~~

On this path there is no principal/tenant/owner/sharing check before generating the response. Yet to verify the **technical finding**, reviewers also check:

- Is there a guard in a filter/method/service/repository/RLS outside this snippet?
- Does `OrderView` expose sensitive fields?
- Is this path deployed/reachable at the handler in the exact build?
- Is there any role/tenant sharing exception per policy?

In this hypothetical case, the owner confirms **no guard exists elsewhere** and A/B tests prove the issue. Verdict: **BOLA confirmed** within GET scope.

### 16.3. Wrong Fix: Adding a Generic Role Without Changing Object Policy

~~~java
// Does NOT fix BOLA if every user holds ROLE_USER:
@PreAuthorize("hasRole('USER')")
public OrderView getOrder(UUID id) {
    return mapper.toView(orderRepository.findById(id)
        .orElseThrow(NotFoundException::new));
}
~~~

`ROLE_USER` still lets B access A's objects. Likewise, changing URL IDs to hard-to-guess UUIDs **does not** fix access control logic. What must change is the **object-level decision**.

### 16.4. Right Direction: Policy + Query + DTO

New design:

~~~text
Verified principal from authentication
  → require ORDER_READ permission
  → derive verified active tenant
  → query resource with allowed tenant/owner or explicit grant
  → enforce context/relationship policy
  → map only authorized response fields
  → redacted authorization audit
~~~

If strictly owner-only:

~~~java
@Transactional(readOnly = true)
@PreAuthorize("hasAuthority('ORDER_READ')")
public CustomerOrderView readOrder(UUID id) {
    Actor actor = actors.currentVerifiedActor();
    Order order = repository.findByIdAndTenantIdAndOwnerUserId(
            id, actor.tenantId(), actor.userId())
        .orElseThrow(NotFoundException::new);
    return views.forCustomer(order);
}
~~~

If **sharing** applies, do not drop the tenant condition and call `findById`; identify trusted sharing-grant sources, read-permission policies, guest access, and cross-tenant constraints. Include tests for **ALLOW when shared** and **DENY when revoked/missing grant**.

### 16.5. Post-Fix Regression Test Suite

| Case | Before hypothetical fix | After fix to verify |
| --- | --- | --- |
| A reads ORD-A101 | ALLOW | ALLOW |
| B reads ORD-B201 | ALLOW | ALLOW |
| B reads ORD-A101 | **Flawed: ALLOW** | DENY/no private data |
| A reads ORD-B201 | **Flawed: ALLOW** | DENY/no private data |
| Auditor reads within approved scope | Unclear | ALLOW per policy |
| Auditor reads cross-tenant | Unclear | DENY |
| List T-A | May include T-B records | Returns authorized set/count only |
| Update `ownerUserId` | Potentially mass assignable | Deny/ignore per contract, owner unchanged |
| Export tenant B data as A | Untested | Deny/no artifact |
| Legacy v1/gRPC lookup | Bypass risk | Uses same object policy |

**Never self-mark "PASS"** for unexecuted rows. A PR fixing only GET may still leave vulnerabilities in PATCH, list, or export; in that case the fix is **under-scoped** and findings/related findings must be updated.

### 16.6. Definition of Done for a Fix

For this case, `FIXED_VERIFIED` should be assigned only when:

1. Root cause is identified and fixed at the right enforcement point.
2. Positive flows still work across test accounts/tenants.
3. Negative A/B cases reject out-of-scope data.
4. List/count/export and field updates in planned scope are all tested.
5. No side effects occur when mutations are DENIED.
6. Related adapters pass through the same policy or have dedicated tests.
7. Fix is deployed on exact commit/image digest, active profile, and policy version.
8. SAST/DAST/integration results and gaps are recorded separately.
9. Evidence is redacted, reviewed by owner/analyst, and test fixtures cleaned up.

If certain paths cannot be tested, record **fix verified for evaluated scope, remaining coverage incomplete**—never declare the entire system safe.

## 17. Scenario Exercises to Distinguish Right and Wrong Remediation

All exercises use **hypothetical** assets. For each scenario, identify **which permission needs control, the enforcement point, and which test proves the result**.

### Scenario A — Button Hidden, API Still Allows

UI hides the Delete button when user lacks admin role. API `DELETE /orders/{id}` uses only `isAuthenticated()`.

**Hint:** signs of **BFLA** and potentially **BOLA**. Enforce delete permission server-side, plus owner/tenant/resource policy and state; test customer DENIED, authorized admin on valid object ALLOWED, and data untouched on DENY.

### Scenario B — UUID Replacing Sequential IDs

After a BOLA finding, the developer changes `/orders/123` to `/orders/6d...` and proposes closing the ticket.

**Hint:** UUIDs reduce guessability, not replace permission checks. Enforce subject–action–resource on the server and run negative A/B fixtures with known valid IDs in the test environment.

### Scenario C — Right Role, Missing Owner Check

Customer B has authority `ORDER_READ` and reads A's order because the repository calls only `findById`.

**Hint:** function-level permission is right, yet object-level authorization is missing. Fix the service/scoped query by actor and tenant/owner/share policy, and add a B→A DENY test.

### Scenario D — Controller Guard Bypassed by Worker

The controller calls `accessPolicy.canRead`, yet an event consumer calls the repository directly and emails order data based on a job ID.

**Hint:** policy must live in a shared service/domain path or workers must have an equivalent PEP bound to actor/delegation context, checking permissions before emitting. Test async job fixtures do not email out-of-scope data.

### Scenario E — Client-Supplied `X-Tenant-Id` Header

Backend takes tenant from `X-Tenant-Id` to scope SQL without checking principal membership. User A switches the header to T-B and receives B's records.

**Hint:** tenant headers are **requested context**, never trust anchors. Verify membership, derive tenant scope from proven security context, run cross-tenant negative tests, and keep logs free of leaked data.

### Scenario F — Owner-Only Scoped Query Breaks Valid Sharing

After fixing BOLA, an endpoint uses only `findByIdAndOwnerId`. Customer C validly shared on document D gets DENIED.

**Hint:** secure does not mean deny everything. Enforce owner **or explicit sharing grant** policy accurately; add positive case for shared C and negative case for revoked grant, without opening the entire tenant.

### Scenario G — GET Fixed, LIST Still Leaks

`GET /orders/{id}` checks owner. `GET /orders?customerId=B` uses the client filter and returns tenant B's list to A.

**Hint:** list/search must apply server-derived scope **before pagination/counting**, never trusting client-chosen owner/tenant filters. Test list/count contain neither B's records nor aggregates.

### Scenario H — Batch Checks Only One Object

`POST /orders/bulk-cancel` accepts `[ORD-A101, ORD-B201]` and checks permission only for ORD-A101.

**Hint:** check every object, define all-or-nothing vs. per-item partial contracts, verify zero side effects on ORD-B201, and verify rollbacks/events.

### Scenario I — Request Body Alters Ownership

`PATCH /orders/{id}` binds entities directly and accepts `ownerUserId` and `tenantId` from JSON.

**Hint:** property-level authorization/mass assignment. Use allowlisted request DTOs, forbid client-supplied authority-related fields, enforce object policy, and test DB owner/tenant immutability.

### Scenario J — Response Returns Entire Entity

Customer may read their own order, yet JSON exposes `fraudScore`, `internalNotes`, and `paymentTokenRef`.

**Hint:** object-level ALLOW is insufficient; apply **read field policy/DTO projection**, test sensitive fields are absent, and keep valid fields intact.

### Scenario K — JWT Retains Old Role After Revocation

A user is removed from a group while their old access token still holds the old role; backend trusts claims until expiry.

**Hint:** define revocation/TTL contracts, look up fresh membership, or apply token revocation/short lifetimes per policy. Test post-revocation state against the propagation budget; do not automatically call JWTs broken if short-TTL behavior aligns with approved contract.

### Scenario L — Decision Cache Omits Principal

Cache stores `canRead(orderId)=true` after A's request. B queries the same ID and gets ALLOW from cache.

**Hint:** cache key lacks subject/action/tenant and policy inputs. Disable flawed caches or redesign keys/invalidation, testing cache-warm A followed by B still DENIED.

### Scenario M — Update Checks Owner, Then Transfer Happens

Request A reads owner=A, then order ownership transfers to B before update; A's write still commits.

**Hint:** define policy at commit time, use transactions/conditional updates/locking, and run controlled concurrency tests ensuring no unauthorized writes after ownership transitions.

### Scenario N — Signed URL Issued Without Permission Check

API lets users pass a file ID and generates a signed download URL without checking ownership, even though object storage uses signatures and HTTPS.

**Hint:** risk of issuing unauthorized capability tokens. Check the user is authorized to create download URLs for that file, enforce TTL/scope/revocation and storage access; write negative tests ensuring no privileged URLs issue for B's files.

### Scenario O — App Returns 403 Due to WAF

After fixing, DAST B→A gets 403. WAF logs show the request was blocked before the controller, while A→A also receives 403.

**Hint:** **TEST_INCOMPLETE/BLOCKED_BY_WAF**; cannot conclude object-level policy works. Verify via integration tests or an owner-approved test path; do not bypass production WAFs.

### Scenario P — Method Security Bypassed via Self-Invocation

Service method `approve()` has `@PreAuthorize`, yet is called directly by another method inside the same bean without passing through the configured Spring proxy.

**Hint:** annotations do not guarantee interceptor execution on self-invocation; inspect bean design/boundaries and tests, enforce unbypassable checks at domain service layers, and review AOP/AspectJ if applicable.

### Scenario Q — Manager Self-Approves Own Order

Manager holds `ORDER_APPROVE` authority and is allowed to self-approve, violating segregation of duties.

**Hint:** role is necessary but insufficient. Check creator/approver, tenant, state, amount thresholds, and transactions; test another manager can approve while self-approval is denied.

### Scenario R — Worker Export Does Not Revalidate

User A queues an export while permitted, then loses membership before the job runs. Worker exports data and generates a still-usable download URL.

**Hint:** define **policy at enqueue/execute/download**, TTL, and revocation semantics. If the contract requires revalidation, this is a regression; enforce checks at the right stage. Do not assume every system must cancel prior jobs if policy explicitly approved snapshots.

### Scenario S — GraphQL Leaks via Nested Resolver

Resolver `order(id)` has an object guard, yet `customer(id){orders{...}}` calls the repository directly without tenant scoping.

**Hint:** enforce shared domain policies/scoped queries inside nested resolvers and services, apply field-level permissions, and test in-scope aliases/nested paths. Fixing one resolver is insufficient.

### Scenario T — Semgrep Alert Disappears Yet B→A Test Still Leaks

Developer refactors code so the `findById` heuristic stops matching; negative integration test still sees B receive ORD-A101.

**Hint:** the flaw remains **confirmed**; the silent rule is an **FN/model gap**. Fix server policy, add rule fixtures, and never close as "fixed" based on scanner counts.

## 18. Checklist for Server-Side and Object-Level Access Control

### 18.1. Threat Model and Policy

- [ ] Inventory of protected operations and object types exists.
- [ ] **Authentication, function AuthZ, object AuthZ, and field AuthZ** are clearly distinguished.
- [ ] Owner-confirmed actor/tenant/role/relationship/state policy exists.
- [ ] Default is **DENY**, least privilege, and fail closed when policy is indeterminate.
- [ ] Business permission names bind to operations, not merely HTTP verbs.
- [ ] Policies cover public objects, explicit sharing, delegation, and admin overrides.
- [ ] Revocation/TTL/consistency and SoD defined where needed.
- [ ] UI role controls are UX only, not replacing server enforcement.

### 18.2. Principals and Trust Boundaries

- [ ] Principals originate from appropriate authenticated/verified contexts (session/token/mTLS).
- [ ] Client-supplied `userId`/`tenantId`/`role` are never trusted without membership checks.
- [ ] JWT/sessions enforce proper issuer/audience/expiry/signature and revocation policies.
- [ ] Backends do not blindly trust custom metadata from unverified gateways or services.
- [ ] Internal jobs/queues enforce workload identity and delegation policies.
- [ ] Changes to tenants, roles, or sharing grants propagate and invalidate properly.

### 18.3. Enforcement and Data Access

- [ ] All REST/GraphQL/gRPC/worker entry points enforce policies or call shared services.
- [ ] Route-level/method-level permissions do not substitute for object-level checks.
- [ ] Services enforce owner, tenant, team, sharing, state, and action rules.
- [ ] List/search/pagination/count queries are scoped to the verified principal.
- [ ] Batches check every object and define atomicity/partial-result contracts.
- [ ] Nested children genuinely belong to their parent and lie within scope.
- [ ] Exports/downloads and signed URLs are issued and read under proper authorization.
- [ ] Database RLS, if used, is tested alongside pooling/session contexts.
- [ ] No data leaks or side effects occur **before** authorization checks.

### 18.4. Field-Level and Workflow

- [ ] Public requests never bind directly into entities with owner/tenant/role fields without allowlists.
- [ ] Input DTOs/FieldMasks/PATCHes allow editing permitted properties only.
- [ ] Response DTOs expose only fields the actor is authorized to read.
- [ ] Nested/repeated/unknown fields, field presence, and business constraints are validated.
- [ ] Permissions respect workflow states and segregation of duties.
- [ ] TOCTOU/concurrency, versioning/locks/transactions are checked where relevant to authorization.
- [ ] Policy caches and response caches never share ALLOW/PII across principals.

### 18.5. SAST, DAST, and Regressions

- [ ] Semgrep/CodeQL ran on exact modules/rules/queries/versions in scope.
- [ ] Heuristic findings are verified against real guards/policies, never auto-marked TP.
- [ ] Positive fixtures exist for flawed code and negative fixtures for safe code.
- [ ] A/B tenant/owner baselines exist, testing exact API sessions/CSRF/roles.
- [ ] Negative tests cover read, update, delete, approve, list, batch, export, and fields.
- [ ] For denied operations, **no durable side effects** are verified.
- [ ] Sharing grants, revocations, caches, concurrent states, and legacy paths are tested where needed.
- [ ] DAST/ZAP distinguishes WAF 403s from app AuthZ, login pages, and rate limits.
- [ ] Never use unauthorized credentials or real user objects.
- [ ] FP/FN/coverage gaps and scan failures are reported separately from confirmed findings.

### 18.6. CI/CD and Remediation Verification

- [ ] Mapping exists for **source commit → artifact/image digest → deployment → test run**.
- [ ] SAST scans include extraction/coverage diagnostics, not just 0 alerts.
- [ ] Positive controls still pass after tightening access controls.
- [ ] Negative controls fail per policy with zero data leaks/side effects.
- [ ] Clear quality gates and exception governance exist for unfixed findings.
- [ ] Accepted risks (if any) document risk owner, scope, controls, expiry, and review.
- [ ] Retests ran on the **exact artifact containing the fix**, not merely a local branch.
- [ ] AppSec owner and application reviewer verified the addressed scope.
- [ ] Credentials/evidence are redacted; fixtures and sessions cleaned up.
- [ ] Untested APIs/transports are reported as **COVERAGE_INCOMPLETE**.

## 19. References

These resources provide technical concepts and guidance; verify against **exact library, engine, and real application policies** before applying:

1. [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — classification of API1 BOLA, API3 BOPLA, API5 BFLA, and other API risks.
2. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — least privilege, deny by default, per-request authorization, testing.
3. [OWASP IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html) — object-level checks and scoped data access.
4. [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) — allowlisting input fields and DTOs.
5. [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) — AuthN/AuthZ and API trust boundaries.
6. [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — method annotations, enforcement, and proxy constraints.
7. [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) — route-level security and matcher rules.
8. [ZAP Documentation](https://www.zaproxy.org/docs/) — HTTP testing, contexts, authentication, and findings.
9. [Semgrep Documentation](https://semgrep.dev/docs/) — static rules, positive/negative fixtures, and triage.
10. [CodeQL Documentation](https://codeql.github.com/docs/) — data-flow, query modeling, extraction, and query testing.
11. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — access control governance and principles within broader security programs.

These URLs are **self-study documentation**, not proof that tools ran, policies were approved, or code fragments were deployed. Examples are educational; **no offensive requests or live scans were executed when authoring this lesson**.

## Key Takeaways

**Remediating BOLA/IDOR is not swapping IDs to UUIDs, hiding buttons, adding `ROLE_USER`, or putting up a WAF.** It requires **server-side enforcement across every access path**: principals must be verified; operations permitted; objects within valid owner/tenant/share scope; fields and workflow states compliant with policy; and denied requests must neither leak data nor cause side effects. In Spring Security, filters and method annotations guard routes and operations, while **service policies, scoped repository queries, DTO allowlists, transaction consistency, and async/streaming authorization** complete the defense. Use **Semgrep/CodeQL** to locate paths potentially missing guards, **ZAP/integration tests** with A/B fixtures to verify behavior, and accurately report **TP/FP, test quality, scope, and deployed builds**. In **CI/CD**, a fix earns **FIXED_VERIFIED** only when both **positive flows remain intact** and **negative cases cannot reach unauthorized resources** on the exact verified build/deployment.
