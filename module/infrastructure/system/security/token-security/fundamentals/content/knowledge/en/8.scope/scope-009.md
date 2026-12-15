# Checking Scope at the Endpoint

A client successfully logs in and sends an access token to the orders API. The token carries the `orders.read` scope, yet the client calls `POST /api/orders/42/approve` to approve an order. The token signature is valid, the token is unexpired, and the user is authenticated. May the API perform this action? **No**, if the endpoint requires the `orders.approve` scope and the token lacks it. Scope checking is part of the **authorization** decision for **each specific endpoint and action**.

This lesson belongs to the **Scope** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on how the resource server checks access token scopes in OAuth 2.0/OIDC, distinguishes requested scopes from actually granted scopes, and combines issuer, audience, claims, roles, and resource-level permissions; while also handling 401/403 errors, revocation, caching, and risks of stolen or replayed tokens.

## 1. What Does Scope Control at an Endpoint?

**Scope** is an access-boundary identifier string in OAuth 2.0. The authorization server (AS) decides which scopes are granted to a client/token based on the request, grant, client, user, or system policy. The resource server (RS/API) uses verified scopes to determine whether the token meets **API-level permission requirements**.

For example, an orders application defines custom scopes:

- `orders.read`: permitted to request order-reading operations within the principal's allowed scope.
- `orders.write`: permitted to request creating or editing orders per policy.
- `orders.approve`: permitted to request order approval operations.
- `orders.delete`: permitted to request deleting orders when additional business conditions are satisfied.

These names are **conventions of a hypothetical API**, not a standard OAuth 2.0 scope set. A scope like `orders.read` carries only the meaning agreed upon by the issuer and API.

**Having a scope ≠ access to every resource.** A token with `orders.read` can pass the scope check for `GET /api/orders/42`, yet the API must still verify whether the caller is allowed to view **order 42** based on tenant, owner, group, or delegated relationship.

| Condition | Question | Example |
|---|---|---|
| **Authentication/token validation** | Is the token trustworthy, unexpired, the right type, and intended for this API? | Valid `iss`, `aud = orders-api`, valid signature or valid introspection. |
| **Scope authorization** | Was the token granted the boundary required for the endpoint's operation? | `orders.read` for GET, `orders.approve` for approval operations. |
| **Resource-level authorization** | Does the principal have permission on the specific record/tenant/action? | User may read only orders they are authorized to view. |

These three layers complement each other. Skipping token validation lets attackers inject scopes into forged JWTs; skipping scope checks lets read-only tokens call write functions; skipping record-level permission checks lets attackers access others' data by ID.

## 2. Designing an API Scope Matrix Before Writing Middleware

The resource server must clearly define **which action requires which scope**, then enforce it at the right enforcement points. Example:

| Method | Endpoint | Required Scope | Additional Checks |
|---|---|---|---|
| `GET` | `/api/orders` | `orders.read` | Return only order lists within allowed tenant/owner/relationship. |
| `GET` | `/api/orders/{id}` | `orders.read` | Check permission to read order `id`. |
| `POST` | `/api/orders` | `orders.write` | Check principal is permitted to create orders in target tenant. |
| `PATCH` | `/api/orders/{id}` | `orders.write` | Check edit rights, order state, and editable fields. |
| `POST` | `/api/orders/{id}/approve` | `orders.approve` | Check approver role, monetary limits, and state. |
| `DELETE` | `/api/orders/{id}` | `orders.delete` | Check deletion policy, ownership, and business conditions. |

**The matrix above is an illustrative policy.** A system might further split `orders.create` and `orders.update` or restrict the approval API to specialized clients. The essential point is not placing a broad scope like `orders.all` on every route out of habit when each operation carries different rights.

Notes:

1. **HTTP method matters**: `GET /api/orders/{id}` and `DELETE /api/orders/{id}` must have different policies despite sharing a path.
2. **Paths and methods must be normalized consistently** across gateway, security filter, router, and controller so routes are never bypassed.
3. **Endpoints without a declared policy** must have a safe default behavior, typically denying access (*default deny*).
4. **Multiple enforcement points** may check permissions together: passing the gateway does not guarantee downstream services or data are safe.
5. **API-level scopes** can be combined with roles, relationships, attributes, and user policies; avoid turning scope into the sole mechanism for all business rules.

## 3. Requested Scope Differs from Actually Granted Scope

A typical OAuth 2.0 flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Orders API
    C->>AS: Authorization request: scope=orders.read orders.approve
    AS->>AS: Verify client, grant, policy, and consent when needed
    AS-->>C: Access token with actually granted permissions
    C->>API: GET /api/orders with access token
    API->>API: Verify token and granted scopes
    API-->>C: Allow if valid and permitted on data
    C->>API: POST /api/orders/42/approve with same token
    API->>API: Granted scopes lack orders.approve
    API-->>C: 403 Forbidden / insufficient_scope
```

The client **may request** `orders.read orders.approve`, yet the AS might grant only `orders.read`. In the token response per RFC 6749, the `scope` field must be returned when the granted scope differs from the client's requested scope; if identical, it may be omitted per standard. Clients must not assume a scope was granted merely because they put it in the authorization request.

Example token endpoint response when the AS restricts permissions:

```json
{
  "access_token": "AT_OPAQUE_EXAMPLE",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The access token here is a placeholder, not an active token. **The resource server evaluates permissions based on the access token and verification info from the AS**, not a `scope` value self-declared by the client in the API call.

In OIDC, scopes like `openid`, `profile`, and `email` function under OIDC authentication and claim-request semantics. **`openid` does not grant permission to read a business API.** APIs should define their own resource scopes, e.g., `orders.read`.

With OAuth 2.0 Resource Indicators (RFC 8707), clients can specify the target resource intended to receive the token. Granted scope and audience together bind the token to a resource, yet **scope and audience serve different roles**: one expresses permissions, the other identifies the intended recipient.

## 4. In What Form Does Scope Live Inside an Access Token?

OAuth 2.0 does not mandate that access tokens use the JWT format. Issuers may use JWT or opaque tokens; the resource server must validate using the proper mechanism.

### 4.1. JWT Access Token

Example payload per the API's contract:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "iat": 1795410000,
  "exp": 1795410900,
  "scope": "orders.read orders.write",
  "client_id": "orders-web"
}
```

The timestamps simply illustrate a token valid for 900 seconds. A `scope` claim formatted as a **space-separated string of scopes** is the representation of the RFC 9068 JWT access token profile. Some providers may use an `scp` claim in a different format, such as a string array:

```json
{
  "scp": ["orders.read", "orders.write"]
}
```

This is a **provider-specific** example, not a statement that every AS must issue `scp`. The API must know the issuer's profile and never arbitrarily merge permission claims of unknown origin.

A JWT's payload is readable due to Base64URL encoding; **reading the payload is not verifying signature and claims**. Allowed algorithms, signature against trusted issuer keys, `iss`, `aud`, `exp`, `nbf` if present, and token type must all be checked before using `scope`.

### 4.2. Opaque Access Token

When the token is an opaque string, the API cannot decode scopes itself. A common option is calling **OAuth 2.0 Token Introspection** at an AS configured as trusted. Illustrative response:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

The resource server must verify the introspection source, transport channel, and authorization to call the endpoint, then check `active` and necessary attributes. RFC 7662 includes the `scope` field, yet does not force every AS to return all optional metadata. If the API cannot confirm the required scope, **never allow by default**.

**Never send refresh tokens or ID tokens to a resource API in place of an access token.** Refresh tokens are for the AS token endpoint; ID tokens in OIDC are for the client to confirm authentication results.

## 5. Endpoint Scope-Checking Workflow

A clear implementation separates into two phases: **credential verification** and **authorization decision**.

```mermaid
flowchart TD
    A[Request to protected endpoint] --> B{Access token present?}
    B -- No --> U[401 Unauthorized]
    B -- Yes --> C{Verify token with trusted issuer}
    C -- Invalid / expired --> U
    C -- Valid --> D{Right audience, token type, and time?}
    D -- No --> U
    D -- Yes --> E[Read verified scopes]
    E --> F{Does scope satisfy endpoint policy?}
    F -- No --> V[403 Forbidden / insufficient_scope]
    F -- Yes --> G{Does principal have rights on specific resource?}
    G -- No --> V
    G -- Yes --> H[Execute permitted action]
```

**Step A — Check token against trust model.** Accept only tokens from permitted issuers meant for the current resource server. A token with `orders.read` scope yet `aud = payments-api` must be rejected at `orders-api` even if the signature is valid.

**Step B — Determine endpoint policy.** Read required scopes from trusted security configuration, such as `orders.read` for GET or `orders.approve` for approve. Never accept a "required scope" sent by the client in an arbitrary header.

**Step C — Exact scope matching.** Parse scopes per the known token profile, compare **each scope strictly**, and apply **all** or **at least one** logic where policy explicitly specifies.

**Step D — Check business permissions.** Having sufficient scope only clears the first gate. The API must still check owner, tenant, limits, order state, and other conditions.

**Step E — Enforce and write safe audit logs.** Log appropriate reason codes such as `INVALID_TOKEN`, `MISSING_SCOPE`, `CROSS_TENANT`, or `PERMIT`, without logging raw tokens.

## 6. Exact Scope Matching: Avoiding Substring Bugs

Under OAuth 2.0, scope is a case-sensitive list of values separated by spaces when represented as a string. Scopes are **atomic values per contract**, not paths with an implicit hierarchy.

Example token with `orders.read-all`:

```text
Scope in token:    "orders.read-all orders.export"
Endpoint requires: "orders.read"

Wrong:
  scopes.contains("orders.read")      -> true (substring match)

Right:
  parse into set {"orders.read-all", "orders.export"}
  check set contains "orders.read"    -> false
```

Do not infer that `orders.*` automatically covers `orders.read`, `orders.write`, and `orders.approve` unless API policy **explicitly defines** and strictly controls such expansion. Likewise, `orders.Read` does not equal `orders.read`.

Rules can be expressed using sets:

- Requires **all**: `required ⊆ granted`.
- Requires **at least one**: `required ∩ granted ≠ ∅`.

For example, a data-export endpoint needs **both** `orders.read` and `orders.export`. Having only `orders.export` is insufficient if policy specifies an **AND** condition.

```java
// Illustrates only the check after the token has been verified.
// 'granted' is a scope set normalized per a trusted token profile.
static boolean hasAllScopes(Set<String> granted, Set<String> required) {
    return granted != null && granted.containsAll(required);
}

static boolean hasAnyScope(Set<String> granted, Set<String> alternatives) {
    return granted != null
            && alternatives.stream().anyMatch(granted::contains);
}
```

These methods **only check scope sets**, not token validity or business permissions. In production, ensure scope sets originate from verified info, enforce sensible length/format limits, and handle empty `required` sets explicitly. For sensitive routes, never let missing configuration turn into "no scope needed."

## 7. Implementing Route-Level Scope Checks in Spring Security

In **Spring Security OAuth2 Resource Server** using JWTs, an appropriate `JwtAuthenticationConverter` maps scopes from the `scope` or `scp` claim into `GrantedAuthority` entries prefixed with `SCOPE_`. When a token has `scope = "orders.read orders.write"`, the principal usually receives these authorities:

```text
SCOPE_orders.read
SCOPE_orders.write
```

These authorities are a **Spring Security convention**, not raw OAuth 2.0 RFC scope names requiring a prefix. For apps using custom converters or opaque-token introspection, inspect the actual mapping behavior of your configuration.

Example protecting routes by HTTP method and path:

```java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/orders", "/api/orders/*")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.POST,
                    "/api/orders/*/approve")
                    .hasAuthority("SCOPE_orders.approve")
                .requestMatchers(HttpMethod.DELETE, "/api/orders/*")
                    .hasAuthority("SCOPE_orders.delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

This configuration illustrates Spring Security 6.x and omits `import` statements; real applications need JWT decoder/issuer configuration, **`orders-api` audience verification**, trusted algorithms, CORS/CSRF handling, and filter chains suited to the architecture. In the example, unlisted endpoints are blocked by `denyAll()`; this fits the illustrated API protection policy rather than being a universal configuration for all apps.

**Do not assume `issuer-uri` alone verifies the expected audience.** The resource server must apply an audience validator per token profile and API requirements. A `JwtDecoder` can be configured with an additional validator, for example:

```java
// Illustrative decoder setup: add matching imports for
// Spring Security OAuth2 Resource Server / OAuth2 Core.
@Bean
JwtDecoder jwtDecoder() {
    String trustedIssuer = "https://id.example.test";

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withIssuerLocation(trustedIssuer).build();

    OAuth2TokenValidator<Jwt> standard =
        JwtValidators.createDefaultWithIssuer(trustedIssuer);

    OAuth2TokenValidator<Jwt> audience =
        new JwtClaimValidator<List<String>>(
            JwtClaimNames.AUD,
            values -> values != null && values.contains("orders-api")
        );

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(standard, audience));

    return decoder;
}
```

The decoder above illustrates **issuer and audience binding**; checking token type, headers, algorithms, and other claims must follow the deployment profile and assurance level. The issuer URL and audience are placeholders for a hypothetical system. Real configurations should come from protected config sources rather than hardcoding across environments. Verify code compatibility with your Spring Security version.

### Combining Method Security with Object-Level Permission Checks

Even when the route layer requires `SCOPE_orders.read`, the service must still verify data access scope:

```java
@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView findOrder(UUID orderId,
                               JwtAuthenticationToken authentication) {
        String subject = authentication.getToken().getSubject();

        return repository.findVisibleToSubject(orderId, subject)
            .map(OrderView::from)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

This is an **illustrative protection mechanism**, with `OrderRepository`, `OrderView`, and `findVisibleToSubject` defined by the application. With multiple issuers or tenants, `sub` alone is usually insufficient: map the principal from a trusted source and enforce tenant/relationship constraints in the query. A service may also be invoked by background jobs or internal callers without going through HTTP; method/data authorization prevents relying exclusively on gateway middleware.

## 8. When to Return 401 vs. 403?

With OAuth 2.0 Bearer Tokens, **RFC 6750** defines error reporting via `WWW-Authenticate`. Two error groups must be separated:

| Case | Typical Code | Explanation |
|---|---|---|
| No credential for an endpoint requiring authentication. | `401 Unauthorized` | Request lacks authentication info. |
| Expired, forged, wrong issuer/audience, or wrong-type token. | `401 Unauthorized` | API cannot accept the access token. |
| Malformed bearer token request or multiple invalid delivery methods. | May be `400 Bad Request` with `invalid_request` per RFC 6750. | Invalid request structure, unlike a valid token lacking rights. |
| Valid token yet missing required scope. | `403 Forbidden` | Can return `insufficient_scope`. |
| Has scope yet disallowed on specific resource. | `403` or `404` per policy | Avoid disclosing record existence if needed. |

Example expired token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example valid token lacking `orders.approve`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.approve"
```

The `scope` parameter in an `insufficient_scope` challenge **can** tell the client which scope is needed, though the API should weigh exposing sensitive permission names externally. For requests with **no credentials at all**, the challenge generally should not include `invalid_token` details since no token was provided to verify.

**403 does not automatically mean the client only needs to log in again.** When scope is insufficient, the client may need to request additional permissions through an appropriate authorization flow, or policy may forbid it even when logged in. The client must never modify scope inside an access token or create a new claim to self-escalate.

## 9. How Should Scope and Role Be Combined?

Scope does not necessarily replace roles. For example, to approve orders, `orders-api` policy states:

```text
Valid access token present:
  aud = orders-api
  scope contains orders.approve

AND principal satisfies:
  role ORDER_MANAGER within the order's tenant
  belongs to the assigned approval group/unit
  approval limit >= order amount
  order status permits approval
```

In Spring Security, the method condition can be written as:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.approve') and hasRole('ORDER_MANAGER')"
)
public void approveOrder(UUID orderId) {
    // Still must check permissions on order/tenant/limit
    // at transaction execution time.
}
```

This illustrates placement for method authorization, **not a complete business method**. Role `ORDER_MANAGER` takes effect only if the resource server maps the role claim from a trusted issuer to authority `ROLE_ORDER_MANAGER`; Spring Security does not automatically understand arbitrary `roles` fields in JWTs. Business data checks are still required, not just annotations.

Some systems use scope instead of route permissions, while others use a policy engine for complex rights. Every design must clearly establish where verified scopes are received and where resource policies are enforced.

## 10. Multi-Tenant, Multi-Issuer, and Service-to-Service

### Multi-Tenant

An access token with `orders.read` may be used to read orders in **tenant A**, yet must not read tenant B. Even if the JWT contains `tenant_id`, the API must verify the claim's source and match against the actual resource. Never accept a client-supplied tenant header as an authoritative permission source.

Example:

| Request | Token Scope | Data Permission | Outcome |
|---|---|---|---|
| User A reads an order in tenant A they may view. | `orders.read` | Yes | Allow. |
| User A reads an order in tenant B. | `orders.read` | No | Reject per policy. |
| User A approves an order in tenant A. | Only `orders.read` | May hold manager role | Reject due to missing `orders.approve`. |
| User A approves an order in tenant A. | `orders.approve` | Lacks role/limit | Reject due to business permissions. |

### Multiple Authorization Servers

With multiple issuers, the resource server trusts only **explicitly configured permitted issuers**, each bound to the right key source or introspection endpoint. Two tokens with the same scope string `orders.read` **do not necessarily** carry the same rights if issuer, audience, or scope contract differs.

Never fetch arbitrary JWKS from an `iss` inside an unverified token and trust its scopes. That unintentionally expands trust anchors.

### Client Credentials

In `client_credentials`, an access token typically represents a client/service rather than an interactive user. For instance, `inventory-worker` holds `orders.read` to look up shipping-related orders. The API must still verify the client is allowed to call the endpoint, appropriate audience, and data conditions. Never assume `sub` is a user or apply user ownership policies to a service account without explicit delegation rules.

## 11. Scope Changes, Token Revocation, and Permission Freshness

A JWT access token's scope typically reflects **the boundary at issuance time**. If an administrator revokes permissions while the token remains valid, a resource server validating JWTs locally may continue seeing the old scope until expiration.

Operational strategies:

| Mechanism | Effect | Limitation |
|---|---|---|
| Short-lived access tokens | Limits how long stale-permission tokens remain usable. | Does not guarantee immediate revocation. |
| Current ACL/policy lookup | Applies current business rights at request time. | Adds query/latency; requires handling permission-source failures. |
| Opaque tokens and introspection | Can receive updated token status from the AS. | Introspection cache may serve stale results. |
| Revocation or denylist | Invalidates tokens per security policy. | Requires synchronization across AS, gateway, and APIs. |
| Refresh token revocation/rotation | Restricts issuing further new access tokens. | Does not invalidate already-issued access tokens on its own. |

When caching introspection results, TTL must not exceed the token's remaining lifetime and must fit acceptable revocation latency. On introspection timeout, the API **must never assume `active=true`** to keep serving. Whether to rely on a still-valid verified cache or deny must follow risk policy.

A stolen yet unexpired **Bearer token** can still be used. Least-privilege scope limits blast radius; however, `scope=orders.read` alone does not prevent attackers from reading data the token is genuinely permitted to read. Combine TLS, secure token storage, excluding tokens from logs/URLs, anomaly detection, and **sender-constrained tokens** like DPoP or mTLS when architecturally appropriate.

## 12. Designing Scopes Granular Enough Yet Operable

A good naming strategy balances **least privilege** with **understandability and maintainability**:

1. Use clear names based on resource and action, e.g., `orders.read`, `orders.write`, `orders.approve`.
2. Document every scope: which endpoints require it, which actions it grants, and additional business conditions.
3. Avoid overly broad scopes like `admin` across all APIs if that turns rights on one resource into rights on another.
4. Do not create a scope for **every individual order record** when object-level authorization can be handled via owner/tenant/relationship; avoid unbounded scope growth.
5. Separate scopes of independent APIs when needed to prevent token misuse: a token issued for `billing-api` must not be accepted at `orders-api` just due to matching permission strings.
6. Govern policy changes: when renaming or deprecating scopes, coordinate updates to authorization server, clients, APIs, docs, and regression tests.
7. Prefer **deny by default** for new endpoints; avoid accidentally exposing routes by missing matchers.
8. Consider requiring **AND conditions** (scope and role/data permission) on sensitive endpoints instead of assuming one scope grants absolute authority.

For multi-version APIs, review route changes and scope mappings together. For instance, splitting `POST /orders/approve` into `POST /orders/{id}/approve` must not accidentally leave the new endpoint missing the `orders.approve` check.

## 13. Testing and Auditing Scope Decisions

Testing scope does not stop at "JWT with `orders.read` makes GET succeed." Useful scenarios:

| Scenario | Expected Outcome | Reason |
|---|---|---|
| GET with token carrying `orders.read`, right issuer/audience, permitted to view record. | Allow. | Satisfies token, scope, and data policy. |
| POST approve with token holding only `orders.read`. | 403. | Missing `orders.approve`. |
| Token has `orders.read-all`, endpoint requires `orders.read`. | Reject unless explicit equivalence policy exists. | Prevent substring matching. |
| Token has `orders.read` yet `aud=payments-api`. | 401. | Token not intended for this resource server. |
| ID token carrying a `scope` claim matching an API scope name. | 401. | ID token is not an accepted API access token. |
| Valid token, right scope, yet record belongs to another tenant. | 403/404 per policy. | Scope does not replace data-permission checks. |
| Token has one of two scopes when endpoint requires both. | 403. | Properly enforces AND condition. |
| Expired access token with full `scope`. | 401. | Scope cannot rescue an invalid credential. |
| Introspection returns `active=false`. | 401. | Reject invalidated tokens. |
| New endpoint with no policy defined yet. | Reject per default deny. | Avoid missed routes. |
| `client_credentials` calls user-only endpoint. | Reject if policy requires user principal. | Distinguish subject/client semantics. |

### What Should Be Logged in Audits?

For a decision, log:

- `trace_id`/`decision_id`, UTC timestamp, service/endpoint, and HTTP method;
- verified principal reference (issuer + subject or client), confirmed audience;
- **required scope** names and **granted scopes needed to explain the decision**, if data policy allows;
- `PERMIT`/`DENY` outcome, reason codes like `MISSING_SCOPE`, `INVALID_TOKEN`, `CROSS_TENANT`, and policy version when helpful.

**Never log raw access tokens, refresh tokens, ID tokens, authorization codes, `Authorization` headers, or unnecessary JWT payloads.** If requests using the same credential need correlation, use a safe audit reference identifier per design instead of turning logs into a token-replay source.

### Case Exercise

Given the scope matrix in Section 2 and access token:

```json
{
  "iss": "https://id.example.test",
  "aud": "orders-api",
  "sub": "user-a",
  "scope": "orders.read orders.write",
  "exp": 1795410900
}
```

Assume the token is unexpired, validly signed, and the user belongs to tenant A. Predict:

1. `GET /api/orders/100` when order 100 belongs to tenant A and user has read permission.
2. `POST /api/orders` when user is allowed to create orders in tenant A.
3. `POST /api/orders/100/approve` when user holds manager role yet token lacks `orders.approve`.
4. `GET /api/orders/200` when order 200 belongs to tenant B.
5. The same token sent to another API with audience `payments-api`.

Results must distinguish **missing scope**, **missing data permission**, and **wrong audience**, rather than relying solely on the user having logged in successfully.

## 14. Takeaways

- **Access token scopes are checked per endpoint, HTTP method, and action**, based on resource-server-controlled policy.
- **Trust only verified scopes** from valid JWT access tokens or trusted authorization server introspection. Client-requested `scope` does not equal actually granted scope.
- **Audience differs from scope:** `aud` defines which API may accept the token; scope defines access boundaries within that context.
- **Match scopes by intact, case-sensitive value**; never use substring searches or infer wildcards.
- **401** usually fits missing/invalid credentials; **403** usually fits valid tokens lacking scope/permissions.
- **Scope does not replace roles or resource-level permissions**: owner, tenant, limits, and business state must still be verified.
- **Token lifecycle affects effective permissions**: permissions can change after issuance, and tokens can be revoked or stolen. Designs must minimize rights, protect storage, and apply appropriate anti-replay controls.

### Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): defines scope, requested vs. actually granted boundaries.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status/metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): identifying intended recipient resources.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `aud`, `scope`, and validating JWT access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token security, privilege limits, and anti-replay.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC boundaries and ID token role.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) and [Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): mapping scopes to `GrantedAuthority` and protecting routes.
