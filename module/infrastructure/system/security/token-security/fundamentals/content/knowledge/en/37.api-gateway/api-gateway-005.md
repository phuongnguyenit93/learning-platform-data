# Gateway Authorization and Resource Authorization

## 1. The Problem: Is a Valid Token Enough to Access Data?

In an architecture with an **API gateway**, applications send requests to the gateway, which then routes them to backend services. A request may be properly authenticated yet still not permitted to read or modify a specific resource. For example, account A is authorized to call the API to read orders, yet that does not permit reading orders belonging to account B.

This is the **Gateway authorization and resource authorization** topic in the **API gateway** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Understanding this mechanism requires connecting trust models and the token lifecycle: OAuth 2.0/OIDC, access tokens and refresh tokens, JWTs and opaque tokens, signatures, issuer, audience, claims, scopes, permission checks, token revocation, and preventing theft or replay.

Three concepts to distinguish:

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Authentication | Who or which application is calling? Are the identity attributes trustworthy? | A valid access token representing subject user-42 |
| Gateway authorization | Is this subject permitted to pass through this API route and perform this type of operation? | Token is permitted to call GET /v1/orders/** with scope orders:read |
| Resource authorization | Is this subject permitted to act on a **specific record/resource**, in the current context? | user-42 only reads their own orders or orders assigned within an allowed tenant |

**Principle:** the gateway enforces entry control and API-level permissions; the service owning the data must enforce policies over specific objects, actions, and business relationships. Both layers can share a policy engine, but there must be clear trust boundaries. Having sufficient scope to pass the gateway **does not automatically** grant permission on every resource.

## 2. Roles and Trust Boundaries

A typical system consists of:

- **Client:** web app, mobile app, or another system sending requests.
- **Authorization Server / Identity Provider (AS/IdP):** authenticates and issues tokens under OAuth 2.0; OIDC adds identity claims for login.
- **API gateway:** API entry point that verifies tokens, applies route and scope rules, and then forwards requests in a controlled manner.
- **Resource server:** service owning resources such as Orders API or Payments API; enforces business authorization.
- **Data and Policy Decision Point:** database, membership permissions, ownership relationships, resource state, or policy evaluation service.

Example flow for GET /v1/orders/O-77:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant S as Orders API
    participant DB as DB / Policy
    C->>G: GET /v1/orders/O-77 + access token
    G->>G: Verify token, issuer, audience, expiry, scope
    opt Need JWKS or introspection
        G->>AS: Fetch trusted keys / look up token status
        AS-->>G: JWKS / introspection result
    end
    alt Invalid token or insufficient API-level permission
        G-->>C: 401 or 403
    else Permitted past gateway
        G->>S: Request + trusted identity / access token
        S->>S: Verify trust boundary from gateway
        S->>DB: Look up O-77 in valid tenant; query current permissions
        DB-->>S: Data and ownership/assignment relationships
        S->>S: Evaluate read permission for O-77
        S-->>G: 200 or 403/404
        G-->>C: Response
    end
~~~

Authorization is not tied solely to a token; it is a decision over a set of facts: **subject/principal + action + resource + context + policy**. The token provides part of the evidence; the current state of the resource and organization typically resides in the service or policy store.

## 3. What Does Gateway Authorization Check?

The gateway is typically where relatively stable rules per API route are enforced. For the route GET /v1/orders/{id}, the rule might require a token intended for Orders API and the orders:read permission.

### 3.1. Access Token Verification

For a **JWT access token**, a gateway acting as a resource server must verify at minimum:

1. **Trusted issuer:** the iss value must match the configured issuer exactly; accept public keys only from a trusted JWKS source.
2. **Signature and algorithm:** the signature must be valid under an allowed algorithm. Never trust an algorithm, key URL, or key path arbitrarily specified by the token itself; reject unsigned tokens if the API requires signed tokens.
3. **Audience:** aud must contain the resource/API identifier authorized to use the token. A token issued for Payments API must not be used to call Orders API merely because it shares an issuer or has similar scopes.
4. **Expiration and validity window:** check exp, nbf (if present), and other time constraints; allow only a small, configured clock skew.
5. **Token type and context:** ensure this is an access token per the system contract, not confused with an ID token, refresh token, or JWT for another purpose. Claims such as typ, azp, client_id, or token_use must only be interpreted according to the actual profile and issuer.
6. **Route-level permissions:** verify the scope/permission required for the method and route, such as orders:read to read and orders:write to modify.

Example of a **verified JWT payload** (illustrative only; the payload by itself does not prove a signature):

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant_id": "tenant-A",
  "iat": 1893456000,
  "exp": 1893456300
}
~~~

From this token, the gateway can conclude that the presented access token is valid, represents subject user-42, and carries scope orders:read for Orders API **if all verification checks succeed**. The gateway cannot yet conclude that the person holding the bearer token is user-42 or that this subject owns order O-77.

With an **opaque access token**, the gateway cannot decode it locally to infer permissions. The gateway calls the AS's **token introspection** endpoint using an appropriate authentication mechanism, checks the active result and attributes returned by the AS (scope, audience, subject, expiration, etc.), and then applies route policy. Never treat an opaque string as a JWT simply because it appears to contain dots.

### 3.2. Rules by Route and HTTP Method

The following table gives examples of perimeter policies, not complete business policies:

| Request | Expected Audience | Minimum Permission at Gateway | Final Decision at Resource Server |
| --- | --- | --- | --- |
| GET /v1/orders/{id} | orders-api | orders:read | Permitted to view specific order {id}? |
| POST /v1/orders | orders-api | orders:create | Permitted to create order for selected tenant/customer? |
| PATCH /v1/orders/{id} | orders-api | orders:write | Permitted to edit order and modified fields in current state? |
| POST /v1/orders/{id}/refund | orders-api | orders:refund | Permitted to refund, within limits and order status? |
| GET /v1/admin/reports | reporting-api | reports:read | Permitted to view that report type and data scope? |

Scope represents delegated capability at the API level; role, ownership, relationships, tenant membership, resource status, and limits provide additional facts. You can combine RBAC (role-based), ABAC (attribute-based), and ReBAC (relationship-based). Even a broad role should not automatically bypass tenant boundaries or sensitive data checks.

### 3.3. The Gateway Should Not Infer Permissions from Context-Poor Data

The gateway typically does not know who owns O-77, whether its status is locked, or whether the caller has left the organization. Pushing all per-record decisions up to the gateway forces it to continuously query service databases and blurs business ownership. If a common policy must be checked early at the gateway, the gateway can call a Policy Decision Point; **the service must still maintain resource authorization enforcement at its own trust boundary**.

## 4. Resource Authorization: Decisions on Individual Objects

With the same access token that passed the gateway, two requests can produce different results:

- GET /v1/orders/O-77: O-77 belongs to user-42 in tenant-A → allow.
- GET /v1/orders/O-88: O-88 belongs to user-99 even within tenant-A → deny, unless user-42 holds an appropriate business permission.
- GET /v1/orders/O-99: O-99 belongs to tenant-B → deny right at the tenant-scoped query step, even if the ID is valid.

Resource policy must answer:

1. **Who is the subject?** Distinguish users, service accounts, and applications calling via client_credentials; do not assume every sub is a user ID.
2. **Which resource?** Extract the ID from the route, yet always query and verify the real resource. A client-supplied ID is not proof of ownership.
3. **Which tenant?** Determine the tenant from verified context, verify active membership, and scope queries by tenant. For multi-tenant users, the selected tenant must pass membership verification.
4. **Which action?** read, update, delete, refund, and export may each have distinct policies.
5. **Are permissions still active?** Assignments, roles, order states, sharing rules, monetary limits, or time windows may change after the token was issued.
6. **Are there field-level restrictions?** Being allowed to view an order does not guarantee permission to view payment details or update price fields; protect both reads and writes at the field level when needed.

A pragmatic verification pattern is **scope first, object second**:

~~~text
allow(request, principal, resource):
  require valid access-token identity at this service boundary
  require scope permits request.action
  require principal is currently allowed in resource.tenant
  require resource exists inside authorized data boundary
  require current policy permits (principal, action, resource, context)
  return allow; otherwise deny
~~~

For multi-tenant APIs, you can query using `(resource_id, tenant_id)` before loading the record. This reduces the risk of accidentally fetching another tenant's data, though ownership/relationship and action-specific permissions must still be checked after retrieval.

## 5. Spring Security Example at Orders API

Suppose the gateway already required scope orders:read. Orders API is still configured as an OAuth 2.0 resource server, verifying the appropriate access token (including issuer, signature, expiration, and **audience orders-api**) before establishing an authenticated identity.

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderRepository orders;
    private final OrderPolicy policy;

    OrderController(OrderRepository orders, OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    OrderResponse read(@PathVariable UUID id,
                       JwtAuthenticationToken authentication) {
        Jwt token = authentication.getToken();
        String subject = token.getSubject();
        String tenantId = token.getClaimAsString("tenant_id");

        if (tenantId == null
                || !policy.hasActiveMembership(subject, tenantId)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }

        Order order = orders.findByIdAndTenantId(id, tenantId)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));

        if (!policy.mayRead(subject, order)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }

        return OrderResponse.from(order);
    }
}
~~~

This is illustrative logic code; a real project must supply beans, repositories, and the OrderPolicy implementation. Method security (such as @EnableMethodSecurity) must be enabled. The SCOPE_ convention applies when configuring the corresponding scope-to-GrantedAuthority converter. **Configuring issuer-uri alone is not enough to enforce the desired audience by default in every Spring Security setup**; you must explicitly check/configure an audience validator and test with wrong-aud tokens.

Checks are separated by responsibility:

- **Spring Security / resource-server filter:** verifies token signature, issuer, expiration, audience, and authentication mechanism; rejects before reaching the controller if the token is invalid.
- **@PreAuthorize:** requires operation-level permission orders:read, creating an immediate guard at the service layer.
- **findByIdAndTenantId:** restricts retrievable data within an authorized tenant.
- **OrderPolicy:** verifies active membership, ownership, assignment, currently valid roles, and business rules.

If roles or memberships can be revoked immediately, OrderPolicy should consult a live permission source, or a cache with a bounded TTL and proper invalidation. Never allow access solely because roles or tenant_id claims appear inside an unexpired JWT.

## 6. Propagating Identity Between Gateway and Service

Two common implementation patterns:

| Pattern | How It Works | Security Requirements |
| --- | --- | --- |
| **Forward access token** | Gateway forwards the access token to the backend; the backend verifies and authorizes independently. | Backend checks issuer, signature/introspection, exp, aud, scope; every internal API enforces policy; limit logging and token spread. |
| **Trusted identity context** | Gateway verifies the token and sends confirmed subject/permission context over an internal channel. | Backend only accepts context with proof of a trusted source (e.g., mTLS + gateway identity, signed internal token); gateway strips client-sent identity headers, and the network blocks direct access. |

In the second model, headers such as X-User-Id, X-Tenant-Id, and X-Roles are **not trustworthy merely because they appear in the request**. Clients can supply those headers themselves unless the gateway strips and regenerates them. The backend must verify the origin, scope, and integrity of the context; direct access bypassing the gateway must not be allowed. This model still requires checking resource ownership.

If service A calls service B downstream, do not automatically forward an access token whose aud is restricted to A onto B. You can use **OAuth 2.0 Token Exchange**, an appropriate delegation token with restricted audience/scope, or a separate service identity per delegation design. When acting on behalf of a user, effective permissions must be bounded by the permissions of the user, the calling application, and the target service's policy.

## 7. How Does the Token Lifecycle Affect Authorization?

| Token / Mechanism | Purpose | Key Considerations at Gateway and Service |
| --- | --- | --- |
| **JWT access token** | Carries AS-issued claims; verifiable locally via signature. | Verify issuer, audience, signature, expiration, and scope. An unexpired JWT does not guarantee business permissions have not been revoked. |
| **Opaque access token** | Reference string whose state/attributes reside at the AS. | Use introspection; verify active, audience, scope, and related constraints; protect credentials used during introspection. |
| **Refresh token** | Requests a new access token from the AS when permitted. | Intended for client/AS per the designated flow; **never use refresh tokens to access resource APIs**. Support rotation, client binding, and reuse detection where appropriate. |
| **OIDC ID token** | Provides login event info to the OIDC client. | Never accept an ID token as an access token at an API. An ID token's audience is typically the client application. |
| **Token introspection / revocation** | AS reports token status or receives revocation requests. | Introspection result caches must have TTLs and risk policies; self-contained tokens may still verify as valid until exp if the resource server lacks revocation signals. |

Permission revocation latency matters greatly: an employee is stripped of privileges in the database, yet a JWT containing old roles remains valid for another 10 minutes. Combined mitigations include short-lived access tokens, live permission lookups for sensitive resources, permission or session version checks, revocation/introspection, cache invalidation events, and session controls. Choose solutions based on sensitivity and revocation requirements; do not promise that deleting a refresh token will immediately invalidate all already-issued JWT access tokens.

If caching authorization decisions, the cache key must include subject, tenant, resource, action, and relevant policy version. Caching solely by subject or scope can easily cause a decision for order O-77 to apply to order O-88. Bound TTLs, invalidate caches on permission changes, and handle policy service failures by **failing closed** for protected actions.

## 8. Typical Vulnerabilities and Mitigations

### 8.1. Broken Object Level Authorization (BOLA/IDOR)

A client changes /orders/O-77 to /orders/O-88; the gateway sees a valid token with scope orders:read and allows it through, while the backend checks only login state without checking ownership.

**Mitigation:** for every operation accepting a client-supplied resource ID, verify permissions on that exact object. Combine tenant-scoped queries, ownership/assignment checks, and policy evaluation. Never treat hard-to-guess IDs or UUIDs as authorization controls.

### 8.2. Audience Confusion and Token Type Confusion

A token issued for another service or an OIDC client's ID token is used as an access token.

**Mitigation:** configure audience per resource/route, token profile, and trusted issuer; reject wrong-aud tokens even when the signature is valid. Across multiple resource servers, clearly define who belongs in the audience and whether token exchange is needed.

### 8.3. Trusting Identity Headers or Internal Bypass Paths

A client sends X-User-Id: admin; the backend trusts the header and skips authentication, or an attacker calls the backend directly over the network.

**Mitigation:** the gateway strips external identity headers and regenerates protected context; the backend verifies gateway identity or validates tokens directly; restrict traffic to backends using private networks, mTLS, and service-to-service policies.

### 8.4. Stale Permissions Remaining in Tokens

A JWT containing roles=manager was issued before the user was demoted; the service simply reads the stale claim.

**Mitigation:** check live permission status for sensitive workflows, enforce bounded TTLs/invalidation, keep access tokens short-lived, and maintain a revocation flow as required. Never assume an unexpired JWT guarantees roles are still current.

### 8.5. Stolen or Replayed Tokens

A **bearer** access token can normally be used by anyone else if exposed. A JWT signature prevents payload tampering, **not** replay of an intact token.

**Mitigation:** TLS end-to-end, avoid placing tokens in URLs/logs/analytics, restrict scopes and lifetimes, protect client-side storage, use DPoP or mutual-TLS sender-constrained tokens where supported, and verify proofs properly. DPoP checks may require method/URL binding, freshness, and proof replay protection; adding jti to a JWT without tracking state **does not prevent replay by itself**. For browsers, consider the BFF pattern and HttpOnly/Secure/SameSite cookies with CSRF protection as appropriate.

### 8.6. Authorization Only in the UI or Only at the Gateway

Hiding the Edit Order button in the UI does not stop clients from calling APIs directly. The gateway may check route-level permissions while the backend still exposes another endpoint or internal call path.

**Mitigation:** every service entry point enforces action and resource policies—including background jobs, GraphQL resolvers, internal APIs, and service-to-service flows. Test direct bypass routes, legacy API versions, and batch operations.

## 9. Returning Error Codes and Reducing Information Leakage

| Scenario | Typical HTTP Status | Explanation |
| --- | --- | --- |
| Missing, expired, or invalid access token | **401 Unauthorized** | No valid authenticated API identity; may return WWW-Authenticate per the Bearer scheme. |
| Valid token lacking the route's scope | **403 Forbidden** | Authenticated, but lacks permission for the API operation; may include insufficient_scope per applicable standards. |
| Valid scope, but no permission on the record | **403 Forbidden** or **404 Not Found** | 404 may be used consistently to avoid revealing resource existence. |
| Non-existent ID or belongs to a tenant invisible to caller | **404 Not Found** | Avoid cross-tenant data disclosure via status codes or response timing where possible. |
| Permission granted and valid resource | **200/201/204** | Success code depending on HTTP method and action. |

Never return JWT contents, secrets, keys, access tokens, or sensitive policy details in client error messages. Observability systems may log decision ID, route, pseudonymized subject, generic reason code, latency, and correlation ID; enforce strict access control on logs.

## 10. Combined Scenario: Order Read Access in a Multi-Tenant System

Suppose user-42 logs in via OIDC and the client receives an access token intended for orders-api with scope orders:read. This user belongs to tenant-A, owns order O-77, and is not assigned to handle O-88. Both orders are real records.

| Request / State | Gateway | Orders API | Outcome |
| --- | --- | --- | --- |
| user-42 reads O-77 | Valid audience, unexpired, has orders:read | Same tenant, valid owner | Allow |
| user-42 reads O-88 | Passes scope check | Same tenant, but not owner/not assigned | Deny |
| user-42 reads tenant-B order | Passes scope check | Query in tenant-A finds no valid record | Deny, typically 404 |
| user-42 sends PATCH with only orders:read | Lacks orders:write | Does not need to run | 403 |
| Token with aud=payments-api calls Orders API | Wrong audience | Does not need to run | 401 because token is invalid for this resource |
| user-42 removed from tenant-A, JWT still unexpired | May still pass if live membership is not checked | Membership has been revoked | Deny |
| Client sends header X-Roles: admin | Gateway strips untrusted header | Uses only verified identity | No privilege escalation |

If the application permits a manager to read all orders within the same tenant, the rule must be stated explicitly: the user has an **active** manager role, belongs to the same tenant, and the read action applies. Never infer privileges from an arbitrary issuer's role=admin claim or from an endpoint name.

## 11. Designing Tests Using an Authorization Matrix

To ensure both layers coordinate properly, test both allowed and denied cases:

1. **Token:** missing token; bad JWT signature; unknown issuer; wrong audience; expired/before nbf; wrong token type; inactive opaque token or failed introspection.
2. **Gateway policy:** valid/invalid scope per HTTP method and route; undeclared routes; bypass via differently encoded paths; direct backend calls.
3. **Resource policy:** owner/other user, same tenant/different tenant, granted/revoked permissions, locked objects, sensitive actions, per-field read and update access.
4. **Context:** intentional spoofing of X-User-Id/X-Roles, using another service's token, calling with client_credentials, service-to-service, and token exchange.
5. **Operations:** signing key rotation, JWKS/introspection/policy service failures, cache TTL expiration, membership changes, proof replay with DPoP, and checking for token leaks in logs.

Specifically test **horizontal authorization** (user A accessing user B's record) and **cross-tenant access**, because testing solely with admin accounts easily masks BOLA bugs. For PATCH/PUT, also test mass assignment: callers must only be able to update permitted fields, even if the JSON payload adds tenantId, ownerId, or status.

## 12. Implementation Rules and Standards to Reference

A design can be considered satisfactory when:

- APIs accept only valid access tokens matching the right issuer, audience, purpose, lifetime, and verification mechanism.
- The gateway applies deny-by-default for routes and scopes; backends also enforce permissions at their own boundaries.
- Services decide based on **subject + action + resource + tenant + current state**, including field-level permissions when necessary.
- There is no way to spoof user context via headers or bypass the gateway to gain elevated privileges.
- Token/permission caching, renewal, and revocation follow policies aligned with sensitivity; tokens and proof-of-possession credentials are protected from exposure/replay.
- Negative tests cover every layer, especially BOLA/IDOR, wrong audience, missing scope, revoked permissions, and tenant changes.

Relevant standards for deeper study: **RFC 6749** (OAuth 2.0), **RFC 6750** (Bearer Token Usage), **RFC 7519** (JWT), **RFC 7662** (Token Introspection), **RFC 7009** (Token Revocation), **RFC 8725** (JWT Best Current Practices), **RFC 9068** (JWT Profile for OAuth 2.0 Access Tokens), **RFC 8693** (Token Exchange), **RFC 8707** (Resource Indicators), **RFC 9449** (DPoP), and **OpenID Connect Core**. Every implementation must consult the profile and documentation of the Authorization Server in use; claim structures and permission mappings vary across providers.

**Key takeaway:** an access token tells you what permissions a subject was granted for which API and during which time window. The gateway uses that information to decide whether a request may enter the API; the resource server combines it with live data and policies to decide whether an operation on a specific resource is permitted.
