# Checking Permissions at Each API's Boundary

An application can authenticate users reliably, use validly signed JWTs, and issue scopes following OAuth 2.0 properly, yet still leak data if **one endpoint skips permission checks**. For instance, Alice is signed in and holds an invoice-reading scope; if `GET /api/invoices/82` only checks scope without verifying who invoice 82 belongs to, Alice can change the ID to read Bob's invoice. This is a **Broken Object Level Authorization (BOLA/IDOR)** flaw, not a password or JWT algorithm bug.

Under **Authorization** in the **Security Token Security Fundamentals** module, "checking permissions at each API's boundary" means: **every entry point capable of executing a protected action must establish a trusted context, verify appropriate permissions, and fail closed before producing side effects or returning data**. The boundary is not solely the API gateway. It encompasses each resource server's endpoints, controllers, resolvers, RPC handlers, event consumers, and sensitive command execution points.

Objectives after this lesson:

- Distinguish **token validation** from **authorization** on actual actions and data.
- Understand control layers at the gateway, API endpoint, service, and data store; define each layer's responsibilities.
- Design policies evaluating **subject, client/actor, action, resource, tenant, and context**, while avoiding granting rights based on unverified claims.
- Apply permission checks to single-object reads/writes, result sets, batch operations, service-to-service calls, and non-HTTP entry points.
- Write a negative test matrix to uncover horizontal privilege escalation, vertical privilege escalation, and cross-tenant access flaws.

## 1. Where Is the "Boundary" and Why Must Each API Protect Itself?

A **trust boundary** is the boundary where data or requests cross from a zone of one trust level to another. Every time a boundary is crossed, the receiving component must determine which evidence can be trusted, which actions are permitted, and which conditions require re-checking.

A typical request:

~~~mermaid
flowchart LR
    C["External client"] --> G["API gateway / edge"]
    G --> A["Invoice API / resource server"]
    A --> S["Service and policy"]
    S --> D[("Database")]
    A -. "Call supporting service" .-> B["Downstream API"]
~~~

| Layer | Controls Typically Placed Here | Cannot Implicitly Replace |
|---|---|---|
| **Gateway / ingress** | TLS, preliminary token validation, rate limiting, path filtering, coarse access policies | Checking invoice ownership, per-record tenant, and deep business permissions inside the API |
| **Endpoint / resource server** | Verifying access token intended for the API, scope, function roles/rights, denying routes lacking policies | Per-record permissions when the endpoint does not yet know actual data |
| **Service / use case** | Action- and object-bound permission decisions, ownership relationships, tenant, resource state | Protecting all entry points if only one caller is checked |
| **Repository / data access** | Constraining queries by tenant and subject, row-level security where suitable, conditional updates | Functional authorization and deciding whether the operation is business-permitted |
| **Downstream API** | Verifying token/evidence meant for itself, checking permissions upon receiving commands | Assuming every internal/gateway request is automatically allowed |

A gateway's benefit is enforcing shared policies and filtering bad requests early before they reach deep into the system. However, if a container, queue, background task, or internal network path can call Invoice API directly, Invoice API itself still needs protection. **"Already passed through the gateway" is not sufficient proof that the caller is permitted to read invoice 82.**

**Enforcement principle:** whichever boundary accepts a request to perform an action must have an appropriate **policy enforcement point (PEP)**. The PEP may consult a centralized **policy decision point (PDP)**, yet remains responsible for enforcing the result and blocking the operation whenever permissions cannot be verified.

### Public APIs Are a Policy Decision, Not an Implicit Exception

Some endpoints like `GET /public/catalog` are permitted without signing in. This must be **explicitly declared in policy**. New endpoints must never accidentally become public simply because a developer forgot to add a rule; default to **deny by default**, then allow intentionally.

## 2. Breaking Down a Permission Decision for a Specific Request

A sufficiently explicit authorization decision examines:

| Component | Question | Example |
|---|---|---|
| **Subject / principal** | Who is the subject described by trusted evidence? | `user:alice` or `service:billing` |
| **Client / actor** | Which app received the token, or which service is acting on a user's behalf? | `accounting-web`, `report-service` |
| **Action** | What actual operation is being requested? | `invoice:read`, `invoice:approve` |
| **Resource** | Which specific object is affected? | `invoice/82` |
| **Context** | Which tenant, role, ownership relation, state, time, and risk apply? | `tenant-a`, unlocked invoice |
| **Policy** | Who may perform this action on this object under those conditions? | Owner or assigned accountant |

Never conflate "is the token valid?", "what scope does this path require?", and "does the subject have rights to record 82?". All three may need to succeed, yet they answer different questions.

One way to express policy:

~~~text
ALLOW(request) =
    valid_access_token_for_this_resource_server
    AND allowed_operation_for_token_context
    AND subject_or_service_may_access_this_resource
    AND tenant_boundary_satisfied
    AND business_constraints_satisfied
~~~

This is a mental pattern for private APIs; not every endpoint needs a token or end user. With OAuth `client_credentials`, the subject may be a **service**, whereas with delegation the subject may be a **user** and the actor a service. Policies must interpret the system's token semantics accurately, never assuming every `sub` is a human user.

### Permission Layers Commonly Combined

**Functional authorization** checks permission to invoke a function: regular staff cannot reach admin-creation or org-deletion endpoints. **Object-level authorization** checks permission on individual objects: Alice can only read her own invoices or assigned invoices. **Field/property-level authorization** checks which fields may be viewed or modified: users can edit their display name, yet cannot set `isAdmin=true`. **Context-based authorization** verifies tenant, approval state, operating hours, or dedicated rules.

**Scope** generally limits API call capabilities granted by the AS to the client; **role** describes organizational duties; **permission** describes allowed operations; **ownership/relation** expresses relationships to the object. No single factor replaces all the others.

## 3. Before Using Privileges From a Token: Verify Trusted Context

Resource servers typically receive OAuth 2.0 access tokens as **JWTs** or **opaque tokens**. These are two ways of representing/verifying tokens, whereas access tokens, ID tokens, and refresh tokens serve **different usage roles**.

| Step | JWT Access Token | Opaque Access Token |
|---|---|---|
| **Identify suitable token** | Check token profile/type accepted by API; avoid confusing with ID token | Identify via protocol/contract with AS |
| **Trust source** | Verify signature using trusted issuer keys; accept only expected algorithms | Call introspection or lookup via trusted channel and authentication |
| **Claims / state** | Verify `iss`, `aud`, `exp`, `nbf` as applicable, plus required claims | Verify `active` status, audience, scope, subject, and lifetime returned per contract |
| **Revocation** | Local signature verification may not detect immediate revocation; requires strategies like short TTL/status checks | Can learn state from AS, though still subject to caching and update latency |
| **Expected output** | Verified context for policy | Verified context for policy |

**JWT payloads can be read without a key**; Base64URL decoding does not prove claims are real. When checking JWTs, the API needs policies binding **issuer**, **audience**, token profile, algorithms, and valid keys; never accept an algorithm chosen by the token outside an allowlist. A validly signed JWT whose `aud` is Profile API must be rejected by Invoice API.

The illustrative payload below is meaningful **only after** being confirmed by the issuer and passing token validation:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:alice",
  "aud": "invoice-api",
  "client_id": "accounting-web",
  "scope": "invoice:read invoice:write",
  "tenant_id": "tenant-a",
  "exp": 1800003600
}
~~~

Custom claims like `tenant_id` and `client_id` have meanings governed by the **token profile/issuance contract**. Never treat a tenant, role, or user ID supplied by the frontend as an authoritative source. If tenant membership rights can change mid-token-lifetime, the system must specify when to look up current data sources rather than relying solely on stale claims.

OIDC **ID tokens** convey authentication info to the client; never use them as bearer access tokens to call resource APIs. **Refresh tokens** are used at the authorization server to obtain new access tokens; never pass them to business APIs as proof of permission. With stolen bearer tokens, whoever holds the token can try using it; thus signature and `sub` alone do not prove the immediate request sender is Alice.

### Boundary Between AuthN and AuthZ

Once the token passes validation, the API can answer "this is an accepted access token for Invoice API, tied to subject Alice and invoice read/write scopes." The API **still does not know** whether Alice is allowed to edit invoice 82. From here proceed to object-level permission checks and business policies.

## 4. Placing Policies at the Boundary: Checking From API Route Down to Record

A clean design typically has two complementary layers:

1. **Endpoint policy** answers who can invoke which function. For instance, `GET /api/invoices/{id}` requires `invoice:read`, while `POST /api/invoices/{id}/approve` requires `invoice:approve` and an appropriate role. Every new endpoint must be declared or denied by default.
2. **Resource policy** answers whether the subject has permissions on the **specific object** and its current state. For instance, a tenant A accountant cannot approve a tenant B invoice; the invoice creator cannot self-approve if workflows enforce separation of duties.

An illustrative matrix:

| Endpoint | Minimum Functional Privilege | Object / Context Rights to Check |
|---|---|---|
| `GET /api/invoices/{id}` | `invoice:read` | Matching tenant and owner, assignee, or role with view rights |
| `GET /api/invoices` | `invoice:read` | Return only records caller may view; filter tenant and relationships |
| `POST /api/invoices` | `invoice:create` | Disallow picking unauthorized tenant/owner; validate creation data |
| `PATCH /api/invoices/{id}` | `invoice:write` | Permitted to edit that exact invoice; allow only permitted fields; editable status |
| `POST /api/invoices/{id}/approve` | `invoice:approve` | Matching tenant, approver role, no separation-of-duties violation |
| `DELETE /api/invoices/{id}` | `invoice:delete` | Matching tenant, delete permission, invoice not in non-deletable status |
| `POST /api/admin/users/{id}/roles` | Appropriate admin privilege | Modify roles only within tenant scope and never grant above permitted levels |

Scope and role names in the table are **example conventions**, not universal OAuth standards. The AS can grant scopes to call endpoints; the API's own policies still govern conditions on specific resources.

### Example BOLA Flaw When Checking Only Scope

Suppose Alice has a token with `sub=user:alice`, `tenant_id=tenant-a`, and `scope=invoice:read`. The API implements:

~~~text
GET /api/invoices/{id}:
    claims = verifyAccessToken(request.bearer)
    requireScope(claims, "invoice:read")
    return database.findInvoice(id)      // WRONG: missing owner/tenant checks
~~~

Alice can simply swap `id` from 41 to 82, or pass arbitrary IDs, to view documents outside her permissions.

The proper flow adds checks on actual data:

~~~text
GET /api/invoices/{id}:
    ctx = verifyAccessToken(
        request.bearer,
        issuer = "https://auth.example.test",
        audience = "invoice-api",
        purpose = "access"
    )
    if ctx.invalid:
        return 401

    if not ctx.scopeContains("invoice:read"):
        return 403

    invoice = database.findInvoiceWithinTenant(id, ctx.verifiedTenant)
    if invoice == null:
        return 404

    if not policy.mayReadInvoice(ctx.subject, ctx.client, invoice):
        return 403_or_404_by_policy

    return 200, projectFieldsAllowedFor(ctx.subject, invoice)
~~~

Key points:

- **Querying within the verified tenant** at the data layer reduces cross-tenant leakage risk. The tenant in the URL is only a **request parameter**, not automatically an authorized tenant.
- **Check relationship to the real record**, such as owner, team member, assignee, or tenant accountant role.
- **Filter output fields as well** if certain fields are restricted to separate privilege groups.
- **403 or 404** can be chosen to limit disclosing object existence. Response codes must be applied consistently per policy; returning 404 does not replace permission checks.

## 5. Three Common Bugs From Broken Boundary Checks

### 5.1. BOLA/IDOR: Horizontal Privilege Escalation

Alice may read Alice's resource, yet swaps `id` to view Bob's resource. Hard-to-guess IDs do not replace authorization. Systems must check permissions on **every ID**, whether objects are identified by sequential integers, UUIDs, or random keys.

### 5.2. Broken Function Level Authorization: Vertical Privilege Escalation

A regular account calls `DELETE /api/admin/tenants/7` directly or switches HTTP method from `GET` to `POST`. If an app only hides the admin button in UI without restricting functional permissions on the backend, regular accounts can still execute it. Routes, methods, API versions, and equivalent paths must follow explicit policies.

### 5.3. Broken Object Property Level Authorization: Field-Level Escalation

An API lets Alice edit her profile name via `PATCH /api/users/me`, yet binds the entire JSON into the entity:

~~~json
{
  "displayName": "Alice",
  "isAdmin": true,
  "tenantId": "tenant-b"
}
~~~

Without an allowlist of editable fields and per-property permission checks, Alice can elevate privileges even though the "edit profile" endpoint checked scope. The service layer must update only permitted fields, **never** copying raw request objects into sensitive entities.

## 6. Implementation Pattern With Spring Security

In Java/Spring apps, separate **endpoint invocation rights** from **record-level rights**. The example below is an illustrative structure for a resource server using JWT access tokens with Spring Security 6.x:

~~~java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/public/catalog").permitAll()
            .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoice:read")
            .requestMatchers(HttpMethod.POST, "/api/invoices/*/approve")
                .hasAuthority("SCOPE_invoice:approve")
            .requestMatchers(HttpMethod.PATCH, "/api/invoices/**")
                .hasAuthority("SCOPE_invoice:write")
            .anyRequest().denyAll()
        );
        http.oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This is a **partial configuration**, not complete production setup. Mapping scopes to `SCOPE_...` authorities by default is standard Spring Security JWT behavior, though customizable. Configure trusted **issuer** and an **audience validator** for this exact API; enabling signature verification without checking `aud` is insufficient. Also validate token profile/access token type where applicable, configure CSRF appropriately for client/credential types, and ensure no security filter chain leaves routes uncovered.

The rules above separate functions; they **do not yet** decide whether Alice may read invoice 82. The service layer must check object permissions:

~~~java
@Service
public class InvoiceQueryService {
    private final InvoiceRepository invoices;
    private final InvoicePolicy policy;

    public InvoiceDto readInvoice(UUID id, VerifiedPrincipal principal) {
        Invoice invoice = invoices
            .findByIdAndTenantId(id, principal.tenantId())
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));

        if (!policy.canRead(principal.subjectId(),
                            principal.clientId(), invoice)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        return InvoiceDto.fromAllowedFields(invoice, principal);
    }
}
~~~

`VerifiedPrincipal` is an **illustrative context type** built by the app from a verified token and trusted entitlement data; it is not a built-in Spring class. The controller retrieves the trusted context from `SecurityContext` and invokes the service. Never let frontends construct `VerifiedPrincipal` via body/headers.

If using `@PreAuthorize` or method security, those annotations act as an extra PEP. However, **checking scope on controllers/methods cannot replace record checks** inside use cases. Ensure other call paths like scheduled jobs, queue consumers, RPC handlers, and internal invocations still go through matching policies, even when method security proxies do not trigger on certain internal calls.

### Note on Audience When Configuring a Resource Server

Suppose a token was issued for `profile-api`, yet also holds scope `invoice:read`. Invoice API must reject it right at the token validation step, before reaching service logic. Spring Security must be configured to validate `aud=invoice-api` per issuance contract, using an `OAuth2TokenValidator<Jwt>` or equivalent mechanism for the framework version in use. **Never treat matching scope or issuer as a substitute for audience.**

## 7. Lists, Search, Batch Operations, and Multi-Tenant Data

Per-object permissions are not needed solely for `GET /{id}`. APIs returning multiple objects or mutating batches can leak data far more severely if permission filtering is omitted.

### List APIs

Wrong:

~~~text
GET /api/invoices?tenantId=tenant-b:
    verifyScope("invoice:read")
    return repository.findAllByTenant(request.tenantId)
~~~

Correct behavior restricts queries to **permitted tenants** and relationship conditions:

~~~text
GET /api/invoices:
    ctx = verifyAndAuthorizeRequest()
    allowedTenantIds = policy.allowedTenantsFor(ctx.subject)
    return repository.search(
        tenantId IN allowedTenantIds,
        visibleTo = ctx.subject,
        filters = validateSafeFilters(request.filters)
    ).map(projectAllowedFields)
~~~

If users may view invoices belonging to an accounting group rather than only self-owned invoices, the `visibleTo` condition must represent that policy and be verified directly against real data. **Never load all records and filter in Java after pagination** if doing so skews totals, leaks metadata, breaks limits, or wastes resources. Permission constraints should be applied before or inside trusted queries.

### Batch Update APIs

For `POST /api/invoices/batch-approve` containing multiple IDs, explicitly decide **all-or-nothing** vs. **partial success** policy. Both must:

1. Verify token and functional permission for the batch operation.
2. Check permissions on **each ID** and each tenant under trusted context.
3. Check state/approval rules for **each invoice**.
4. If atomic, reject the entire batch if any object is invalid; if partial, operate only on permitted objects and never leak details of denied objects.
5. Re-check critical conditions inside a transaction, or use conditional updates, to prevent permissions/state from changing between check and write.

### Multi-Tenancy and Row-Level Security

In multi-tenant systems, checking only `ADMIN` role while forgetting tenant is perilous: tenant A admin is not automatically tenant B admin. Tenant-scoped queries or database row-level security (RLS) can strengthen isolation. However, RLS does not inherently understand rules like "invoice creator cannot self-approve"; the business layer still must enforce them.

## 8. API-to-API, Gateways, and Non-REST Entry Points

### Service-to-Service and Delegation

If Report Service A calls Invoice API B on behalf of Alice, B needs to know the token/evidence **is meant for B** and what effective privileges apply. Never take an `aud=report-api` token, forward it to B, and expect B to accept it because "both are internal services". Use **OAuth 2.0 Token Exchange** or a trusted downstream token-issuance mechanism to mint an appropriate token for B, within AS support and policy bounds.

Distinguish two cases:

- **`client_credentials`:** the token generally represents **client/service permissions**. The API applies service-targeted policies and never assumes a user identity from a header.
- **Delegation / on-behalf-of:** the token/context may represent the user as subject and the service as actor. The API must verify user permissions on data **and** actor/client delegation limits per token contract.

Headers like `X-User-Id` or `X-Tenant-Id` populated by a client are not authorization proof. In trusted infrastructure, a gateway may forward authenticated context via a dedicated mechanism, yet backends must **verify origin, integrity, transport, and privilege bindings** instead of trusting any header carrying that name.

### GraphQL, gRPC, WebSockets, and Queues

| Entry Point Type | Common Gap | Required Control |
|---|---|---|
| **GraphQL** | Single query fetches multiple nodes/fields; resolvers skip per-object checks | Check at resolver/service, object, and field levels; bound query complexity, not just `/graphql` endpoint |
| **gRPC** | Interceptor checks identity, yet a method skips role/tenant checks | Check in method handlers and use cases; verify metadata/credentials over trusted channels |
| **WebSocket** | Token checked only on connect, yet subscriptions to other rooms go unchecked | Check subscribe/action and per-channel permissions; account for entitlement changes in long sessions |
| **Webhook** | Public endpoint receives partner commands and trusts self-asserted payloads | Verify signature/mTLS per design, prevent replay, enforce partner → resource/permission mapping |
| **Queue consumer / async job** | Job receives message carrying upstream `userId` and executes with admin rights | Verify message provenance, service rights, minimal authz context; re-check rights when needed |
| **Admin/maintenance endpoint** | Separate path bypassing gateway or security filters | Define explicit policies and restrict access at actual entry points |

When an operation can be triggered from multiple entry points, reuse **policies in the use case/service** to minimize the risk of one path bypassing authorization. Gateways, controllers, and interceptors add early-rejection layers but cannot replace business-level policies.

## 9. Permission Changes, Token Revocation, and In-Transaction Checks

Entitlements can change after an access token is issued: a user is removed from a tenant, an admin role is revoked, or an invoice transitions to locked status. With locally verified JWTs, a resource server may accept tokens until `exp` even after external privileges changed, if relying solely on issuance-time claims. With opaque tokens/introspection, validity can update sooner, still subject to AS caching and update delays.

Ways to reduce permission lag:

- Keep **access token lifetimes** aligned with risk; never treat refresh tokens as resource access proof.
- For sensitive or volatile rights, **query current policy/entitlements** while handling requests, or use entitlement versioning, revocation lists, or introspection as appropriate.
- When removing roles or locking accounts, define revocation policies for sessions/refresh tokens and the impact of live access tokens.
- Before writing data, **re-verify critical conditions** inside transactions or conditional updates. Checking at read time and writing seconds later without re-checking creates **TOCTOU** (time-of-check/time-of-use) risks.
- For operations prone to duplicate submissions, use **idempotency keys** or appropriate anti-replay controls; they complement authorization and never permit skipping token validation.

Example invoice approval:

~~~text
transaction:
    invoice = lockAndLoadInvoice(id, verifiedTenant)
    if invoice is missing:
        reject
    if not currentPolicy.mayApprove(subject, actor, invoice):
        reject
    if invoice.status != "PENDING":
        reject
    invoice.status = "APPROVED"
    audit(subject, actor, invoice.id, "APPROVE")
commit
~~~

Updates must fail safely if permissions, tenant, or state no longer qualify. Audit entries should reflect **subject, client/actor, action, resource, and outcome**, never logging full access tokens or secrets.

## 10. HTTP 401, 403, 404, and Safe Responses

| Condition | Common Response | Interpretation |
|---|---|---|
| Missing or invalid access token for a private API | **401 Unauthorized** | API lacks acceptable authentication context; for bearer tokens, send suitable `WWW-Authenticate` challenge |
| Valid token, yet lacking scope or functional permission | **403 Forbidden** | Token verified, but insufficient permissions |
| Valid token and function, yet unauthorized for the object | **403** or **404** per policy | 404 can reduce disclosing object existence; not a mandatory rule |
| Object not found within permitted data scope | **404 Not Found** | No matching visible resource |
| Data no longer in a state allowing updates | **409 Conflict** or appropriate business code | State condition unmet; must still verify permissions before revealing details |
| Public request permitted by policy | **200** or appropriate success code | Allowed without token per declared rule |

Example bearer token challenges:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
Cache-Control: no-store
~~~

Never return stack traces, sensitive claim contents, search results from another tenant, or full internal privilege lists in error messages. **CORS is not an authorization mechanism**: CORS mainly governs whether browsers allow JavaScript from another origin to read responses; attackers can still call APIs outside browsers. Likewise, hiding buttons in the frontend is not proof that the backend checked permissions.

## 11. Permission Testing Plan Using a Negative Matrix

Security testing should focus on **syntactically valid requests with wrong permissions**, as that is where APIs leak unintended data.

| Test Group | Input | Expected Outcome |
|---|---|---|
| **No token** | Call private endpoint without Authorization | **401**, zero side effects executed |
| **Wrong issuer / signature / algorithm** | JWT issued by untrusted party or tampered | Reject before reading claims for authorization |
| **Wrong audience** | Valid token meant for another API | Reject |
| **Wrong token purpose** | Use ID token or refresh token to call resource API | Reject |
| **Expired / not-yet-valid token** | Past `exp` or future `nbf` | Reject |
| **Missing scope** | Call `POST /approve` with only `invoice:read` | **403** or equivalent denial |
| **Vertical privilege escalation** | Regular user calls admin API via direct URL | Deny even though UI hides feature |
| **Horizontal privilege escalation** | Alice reads Bob's invoice ID in same tenant | Deny or 404 per policy |
| **Cross-tenant access** | Tenant A admin calls ID belonging to tenant B | Deny or 404 per policy |
| **Sensitive fields** | Send `isAdmin=true`, another `tenantId`, another `ownerId` in JSON | Never persist disallowed fields; deny appropriately |
| **List/batch** | Query mixes permitted and unauthorized IDs | Never return/modify unauthorized objects; follow defined batch semantics |
| **Alternate entry points** | Call backend directly, GraphQL resolver, gRPC, consumer, or legacy API version | Every entry point enforces appropriate policy |
| **Improper delegation** | Token with `aud=service-A` calls service B or spoofs `X-User-Id` | Reject |
| **Revoked permissions** | Role/tenant membership changes after token issuance | Honor current entitlement policy; never grant stale access on sensitive ops |
| **Race / replay** | Two concurrent requests approve the same invoice | Never execute wrongly or duplicate due to non-atomic check/transaction |

### Composite Scenario

An API receives:

~~~http
PATCH /api/invoices/82 HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...redacted...
Content-Type: application/json

{"description":"Reviewed","status":"APPROVED","tenantId":"tenant-b"}
~~~

The access token has been verified and contains:

~~~json
{
  "sub": "user:alice",
  "aud": "invoice-api",
  "scope": "invoice:read invoice:write",
  "tenant_id": "tenant-a"
}
~~~

Invoice 82 actually belongs to **tenant B**, is awaiting approval, and Alice only has permission to edit **description** for assigned invoices in tenant A.

**Question:** Can the request be allowed because the access token is valid and holds `invoice:write`?

**Answer:** No. Although the token is valid for Invoice API and has write functional scope, the request **crosses tenants**, attempts to alter `status` (which belongs to the approve action), and self-asserts a `tenantId` contradicting verified rights. The boundary must simultaneously enforce **tenant**, **object permissions**, **field permissions**, and **business state**. Return 403 or 404 per policy without updating any field. Even a valid request to edit description still requires permissions on that exact invoice.

## 12. API Design Checklist Before Production

1. **Enumerate all entry points** (REST/methods, GraphQL, gRPC, WebSockets, webhooks, jobs, queues) and define policies for each action.
2. **Deny by default**, explicitly declare public endpoints; never depend on frontend-hidden buttons or a one-time gateway check.
3. **Validate tokens for exact purpose**: issuer, signature/key or introspection, audience, token type/profile, lifetime/status, and appropriate revocation mechanisms.
4. **Distinguish subject, client, and actor**; never assume every access token represents a user, and never trust self-asserted user/tenant headers.
5. **Check functional permissions** using scope/permission/role matching the endpoint and HTTP method.
6. **Check object and tenant permissions** on real data; apply permission predicates to list queries, batches, and updates.
7. **Check field and action permissions**, preventing mass assignment, response field leakage, and unauthorized status edits.
8. **Re-verify critical policies before commit**; handle entitlement changes, race conditions, replay, and atomicity.
9. **Standardize denial responses** (401/403/404), limit information disclosure, record safe audits, and monitor anomalies.
10. **Test negative cases thoroughly**, especially swapping IDs, swapping tenants, swapping methods, altering claims, hitting backend directly, and calling rarely used entry points.

**Key Takeaway:** A valid access token only establishes part of a **trusted context**. Every API must verify tokens meant for itself and enforce policies at its boundary; the business layer continues verifying **who can perform which action, on which exact object, in which tenant and state**. This is how valid tokens are prevented from turning into unauthorized access.
