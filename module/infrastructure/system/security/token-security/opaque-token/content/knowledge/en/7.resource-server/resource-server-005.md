# Building Authentication Objects

## 1. Why Does the Resource Server Build Authentication?

In OAuth 2.0, a **Resource Server (RS)** is an API that receives access tokens from clients and protects resources. When receiving an **opaque access token**, the RS cannot rely on decoding the token string to know for sure who the caller is, whether the token is still valid, or which permissions it carries. Instead, the RS typically calls **token introspection** at the **Authorization Server (AS)** under RFC 7662 and then turns the trustworthy result into **authentication** for request processing.

In this lesson, *authentication* is understood in the application security layer sense: a **structured verification result** describing the subject/caller, verified attributes, and granted permissions. In Spring Security, the result is commonly represented by an `Authentication` object and stored in the request's `SecurityContext`.

Example: a client calls `GET /api/orders/123` with an opaque token. The AS indicates the token is still valid, issued for Orders API with scope `orders.read`. The RS builds authentication from that result so downstream layers identify the caller and access permissions.

There are three sequential, **non-interchangeable** decisions:

1. **Token authentication:** is the token valid, active, issued by a trusted source, and matching this RS's context?
2. **Endpoint authorization:** does the authentication have the required scope/authority for the operation (e.g., `orders.read`)?
3. **Business authorization:** is the subject allowed to view **specific order 123**?

The AS controls token issuance and status; the RS is responsible for building trustworthy authentication and enforcing permissions at the API. `active: true` **does not mean** permission to access all data.

This lesson sits in the **Resource Server** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, connecting opaque tokens, JWTs, introspection, scopes, audiences, lifetimes, revocation, caching, and fault tolerance.

## 2. How Does Authentication Differ from Access Tokens and Authorization?

| Concept | Role | Example at Orders API |
| --- | --- | --- |
| **Access token** | Credential the client presents to the RS to request access | String `ot_n7K...` in `Authorization: Bearer ...` |
| **Introspection result** | Information confirmed by the AS about token status and metadata | `active=true`, `scope=orders.read`, `aud=Orders API`, `sub=user-42` |
| **Authentication** | RS-accepted representation of the caller and usable permissions within the request | Principal `user-42`, authority `SCOPE_orders.read`, authenticated status |
| **Authorization** | Decision allowing a specific operation based on authentication and business data | Whether `user-42` owns order `123` |

Do not confuse the **RS building authentication from an access token** with the **AS authenticating a user at login**. Access tokens can also be issued via `client_credentials` to a service with **no end user**. In that case, the principal or caller attributes may represent a client/service.

In Spring Security, `Authentication` has several conceptual parts:

- **principal:** identified subject, potentially an `OAuth2AuthenticatedPrincipal` with attributes like `sub`, `client_id`, `scope`, `aud`.
- **authorities:** permissions the framework can check, usually converted from AS-returned scopes to `SCOPE_orders.read`.
- **credentials:** evidence used to authenticate. A Bearer token is a sensitive credential; do not print it to logs or error messages.
- **details:** request context information if provided by framework/configuration; do not use arbitrary data here as permission evidence.
- **authenticated:** status reflecting acceptance by a trusted verification chain, **not** a Boolean sent by the client to be trusted.

`Authentication.isAuthenticated() == true` only states that the framework created and accepted an authentication under current configuration. It **does not automatically prove** that audience, ownership, or every business condition was checked if the application has not configured those steps.

## 3. End-to-End Flow from Bearer Token to SecurityContext

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as Bearer Token Filter
    participant AM as Authentication Manager / Provider
    participant AS as Authorization Server
    participant SEC as SecurityContext
    participant API as Controller / Business Service
    C->>F: GET /api/orders/123 + Authorization: Bearer opaque
    F->>F: Trích xuất token đúng quy tắc
    F->>AM: Authentication request chứa bearer token
    AM->>AS: Introspection qua HTTPS + xác thực RS
    AS-->>AM: active + metadata đã được phép tiết lộ
    AM->>AM: Kiểm tra active, issuer/audience, thời hạn và chính sách
    AM->>AM: Tạo principal + authorities + Authentication
    AM->>SEC: Lưu Authentication đã xác thực cho request
    SEC-->>API: Principal / authorities
    API->>API: Kiểm tra scope và quyền trên đơn hàng
    API-->>C: 200 / 401 / 403 / lỗi hạ tầng
~~~

This is the **logical flow**; class names and hook order depend on the framework/version and configuration. With Spring Security, a common chain consists of `BearerTokenAuthenticationFilter`, `AuthenticationManager`, an opaque token processor via `OpaqueTokenIntrospector`, and then an `Authentication` placed into `SecurityContextHolder`.

The path has two trust boundaries:

1. **Client → Resource Server:** the token is **untrusted** input; do not read claims from the opaque string.
2. **Resource Server → Authorization Server:** the RS calls an introspection endpoint that is **configured as trusted**, authenticates the RS's identity, and processes the response over TLS. Never take the introspection address from token contents or request parameters.

If the token is invalid, the AS fails to return a trustworthy result, or token policy fails, **a successful authentication must never be placed into SecurityContext**.

## 4. First Step: Extracting the Bearer Token from the HTTP Request

Under RFC 6750, the standard way to present an access token is the HTTP `Authorization` header:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer ot_9Dg3...opaque-example
Accept: application/json
~~~

The string `ot_9Dg3...opaque-example` is a placeholder. With the opaque format, the RS **must not**:

- Decode the string as a JWT, split on dots, or treat length/prefix as proof of validity.
- Take `user_id`, `roles`, or `audience` sent by the client in arbitrary headers and treat them as introspection results.
- Accept multiple concurrent token sources without resolving conflicts, e.g., a Bearer header alongside an access token in query/body.
- Allow tokens to appear in URLs unless strictly necessary: URLs easily leak into history, referrers, proxy logs, and analytics.

If tokens must be accepted via cookies or custom mechanisms, design the protocol and safeguards such as CSRF/cookie policies appropriately; do not treat cookies identically to Bearer headers by default.

Safe input validation includes: verifying there is exactly one Bearer credential per contract, checking header syntax validity, bounding token/request size, and using TLS for communication. **Syntax checking is only a filter step**; it does not produce a successful authentication.

When the token is missing or invalid, the RS typically returns `401 Unauthorized` with `WWW-Authenticate: Bearer` per context. For valid credentials lacking scope, it typically returns `403 Forbidden` and may include a challenge describing `insufficient_scope`.

## 5. Verification Step: Token Introspection

Opaque reference tokens are typically generated by the AS from random data and linked to a record containing status, client, subject (if any), scope, audience, and lifetime. The RS does not directly access the AS's internal tables; it sends the token to the trusted introspection endpoint.

Example request under RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Introspection is server-to-server communication.** The credentials in the example belong to the registered Resource Server or AS-authorized caller, not browser/mobile client secrets. The `token_type_hint` parameter is an optional hint and does not make a token valid.

Example valid response:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders.read orders.history",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

In RFC 7662:

- `active` is the central Boolean, required in successful introspection responses.
- `scope`, if present, is a string containing space-separated scopes; not a JSON array by default.
- `aud` may be a string or an array of strings; `iat`/`exp`/`nbf` times, if present, are represented as Unix timestamps in seconds.
- Fields beyond `active` are **optional per the RFC**. If the RS needs `aud`, `iss`, or specific metadata, that must be an **integration contract** with the AS and the RS must reject when mandatory information is missing.
- `sub` may be absent or may not represent an end user in tokens issued under `client_credentials`.

Example response for an inactive token:

~~~json
{"active": false}
~~~

The RS **must read the `active` value**: HTTP 200 with `active:false` still means the token is rejected. Timeouts, TLS errors, HTTP 5xx, RS authentication errors, or invalid JSON are **verification failures**, not `active:true` results or grant decisions.

## 6. Checks That Must Pass Before Building Authentication

In real systems, checking only `active === true` is insufficient. The RS needs an **acceptance policy** for tokens allowed into this API:

| Check | Question to answer | Result if unmet |
| --- | --- | --- |
| **Trusted source** | Did the response come from the configured AS/introspection endpoint, over a protected channel with authenticated caller? | Reject |
| **Validity** | Is `active` strictly Boolean `true`? | Reject |
| **Lifetime** | Is the token unexpired/past `nbf` when provided; is clock skew controlled? | Reject |
| **Issuer** | Does metadata/issuing source match the trusted AS of the tenant/API context? | Reject |
| **Audience** | Was the token actually issued for the current API? | Reject |
| **Token type / sender binding** | Is the token usable as Bearer at this endpoint or accompanied by valid sender-constrained proof if mandatory? | Reject |
| **Principal/caller** | Is there sufficient trusted data to build the principal per contract? | Do not fabricate a principal |
| **Scope** | Are granted scopes mapped accurately to authorities? | Do not grant nonexistent authorities |

Some systems use a fixed issuer by configuration and only need to verify the response came from that endpoint; others require `iss` in metadata. **There is no single mandatory set of fields across all ASs** beyond `active` under RFC 7662. Policy must be clear upfront and must not "guess" audience or issuer when verification is required.

For example, Orders API is configured with audience `https://api.example.com/orders`. A token with `active:true` yet `aud=https://api.example.com/payments` **must be rejected**, even if issued by the same AS. A familiar `client_id` name does not replace audience checks.

If the AS returns a `scope` field without `orders.read`, the RS may still build authentication with the actually granted authorities, yet **must not** allow the read-order endpoint. A system may also reject the token immediately under its own policy; distinguish **unaccepted token** from **accepted token lacking operation permission**.

### Acceptance Policy Pseudocode

~~~text
function authenticate_request(bearer_token, resource_server):
    if missing_or_malformed(bearer_token):
        return authentication_failure("missing_or_invalid_token")

    result = introspect_from_trusted_server_or_fresh_cache(bearer_token)
    if result == network_or_protocol_failure:
        return verification_unavailable()
    if result.active is not true:
        return authentication_failure("invalid_token")

    if known_expired_or_not_yet_active(result):
        return authentication_failure("invalid_token")
    if not trusted_issuer_and_expected_audience(result, resource_server):
        return authentication_failure("invalid_token")
    if not proof_of_possession_requirements_hold(result, request):
        return authentication_failure("invalid_token")
    if not principal_contract_satisfied(result):
        return authentication_failure("invalid_token")

    principal = map_verified_caller(result)
    authorities = parse_granted_scopes(result.scope)
        .map(scope => "SCOPE_" + scope)
    return AuthenticatedPrincipal(principal, authorities, metadata=result)
~~~

This is **illustrative pseudocode**; `proof_of_possession_requirements_hold` applies only when tokens are sender-constrained (e.g., DPoP or mTLS); `trusted_issuer_and_expected_audience` must operate according to actual AS metadata/contract. Separate errors caused by **rejected tokens** from **unverified infrastructure failures** for accurate retry and monitoring.

## 7. Building Principal, Authorities, and Authentication

Once the token passes all conditions, the RS translates metadata into an authentication model suited to the application:

~~~text
Introspection:
  active = true
  sub    = "user-42"
  client_id = "orders-web"
  scope  = "orders.read orders.history"
  aud    = "https://api.example.com/orders"

Authentication được tạo:
  authenticated = true
  principal.name = "user-42"
  principal.attributes = {sub, client_id, scope, aud, ...}
  authorities = ["SCOPE_orders.read", "SCOPE_orders.history"]
  token = credential được bảo vệ, không đưa vào log
~~~

The model above corresponds to a common case in Spring Security Resource Server. With opaque tokens, Spring Security typically uses `OpaqueTokenIntrospector` to obtain an `OAuth2AuthenticatedPrincipal` and map scopes into `GrantedAuthority` values of the form `SCOPE_<scope>`; it then constructs an authentication for the request, typically `BearerTokenAuthentication`.

**Do not create authorities from self-asserted fields in the request.** For instance, a header `X-Role: admin` must not become `ROLE_ADMIN` unless a separate mechanism proves the header came from an authenticated and explicitly authorized upstream. With opaque tokens, the trusted source of scopes is the AS/introspection or a policy system accepted by the RS.

### When a Token Represents a Service Instead of a User

With the `client_credentials` grant, introspection may return `client_id=nightly-worker` and have no `sub` representing a user. Do not default to:

~~~text
principal.userId = introspection.sub      # có thể thiếu
load_user(principal.userId)               # sai ngữ cảnh service principal
~~~

Instead, the RS contract should distinguish two caller types:

~~~text
if trusted_user_subject_present(result) and grant_context_allows_user:
    principal = UserPrincipal(subject=result.sub, client=result.client_id)
else if trusted_service_client_present(result) and policy_allows_service:
    principal = ServicePrincipal(client=result.client_id)
else:
    reject_token()
~~~

The contract may use metadata other than `sub`/`client_id` to identify token type. Crucially, do not map a service into a fake user and do not allow a service principal to access user-only endpoints. If the same API supports both caller types, business authorization must handle each type properly.

### Why Authenticated Does Not Replace Authorization

Authentication has scope `orders.read`, yet subject `user-42` might only own order 123. When a request hits `/api/orders/999`, the RS still needs queries/policies to check ownership or role for order 999. Scope only indicates the granted operation group, **not permission on every record**.

## 8. Implementing with Spring Security Resource Server

The Spring Boot/Spring Security example illustrates an RS receiving opaque tokens and calling introspection. Specific APIs may vary by framework version; verify dependencies and documentation for the actual deployed version.

### 8.1. Configuring Introspection

The typical dependency is `spring-boot-starter-oauth2-resource-server` and corresponding Web security components. `application.yml` configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
~~~

The environment variables in the example are supplied from a secret manager or secure runtime config; never commit real values to source code. **Introspection credentials belong to the Resource Server**, never placed in the frontend or returned to clients.

If the AS requires `private_key_jwt`, mTLS, or a custom method to authenticate the RS, configure the corresponding HTTP client/introspector; do not assume every AS supports HTTP Basic.

### 8.2. Automatic Authentication Creation in the Filter Chain

Example API configuration:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

The code assumes required Spring Security/Spring Web types are imported. When a request carries a bearer token, the framework runs the corresponding authentication step and provides `Authentication` to subsequent layers. Under standard configuration, scope `orders.read` is mapped to authority `SCOPE_orders.read`.

**The configuration above only illustrates scope checking.** The system still needs to configure/implement **audience and issuer checks per contract** because one cannot assume the framework checks all metadata fields by default to prevent token substitution. Verification steps must occur **before** authentication succeeds or at the mandatory access-control boundary of every relevant endpoint.

### 8.3. Reading the Principal in a Controller

Example of an endpoint receiving `Authentication` provided by Spring Security:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    String caller = authentication.getName();
    return orderService.getOrderVisibleTo(caller, orderId);
}
~~~

This is a simple example for tokens carrying a **user principal**; service principals require separate handling. The `getOrderVisibleTo` function **must** actually check order permissions in the business layer. If `getOrderVisibleTo` merely loads the order by ID without checking the user, authority `SCOPE_orders.read` will not prevent accessing others' data.

The framework may also provide `@AuthenticationPrincipal` or access to `OAuth2AuthenticatedPrincipal` to read **verified** attributes. Avoid passing the raw authentication, token, or entire introspection response into logs and client responses.

### 8.4. Customizing Mapping or Validation

When the AS returns non-default metadata, or the API requires explicit audience, a validation/mapping layer can wrap `OpaqueTokenIntrospector`:

~~~text
class ValidatingIntrospector implements OpaqueTokenIntrospector:
    delegate = trusted_introspector

    introspect(token):
        principal = delegate.introspect(token)
        require principal contains expected audience
        require principal belongs to trusted issuer / configured AS
        require principal attributes satisfy caller contract
        return principal with authorities mapped only from trusted scope
~~~

This is **design-oriented pseudocode**, not compilable Java. Whether customized at the introspector, authentication provider, or authorization layer, the requirement is that **no code path bypasses validation**. If the AS returns `aud` as a string or array, mapping must properly handle all agreed formats. If required metadata is missing or wrong-typed, never substitute request data.

For business permissions, use method security or check directly in the service per project conventions. Avoid stuffing fine-grained per-record permissions into token scopes.

## 9. How Is Authentication Used in SecurityContext?

In a stateless HTTP model, each request must pass through the configured authentication mechanism (optionally using cached introspection results). Successful authentication is placed into the request's **SecurityContext** so controllers/services/authorization rules can use it.

~~~mermaid
flowchart TD
    R[HTTP Request + Bearer token] --> F{Token được xác minh?}
    F -->|Không hợp lệ| E401[401 / invalid_token]
    F -->|Không thể xác minh| E503[Lỗi hạ tầng, fail closed]
    F -->|Hợp lệ| A[Authentication + authorities]
    A --> SC[SecurityContext của request]
    SC --> S{Có scope cần thiết?}
    S -->|Không| E403[403 / insufficient_scope]
    S -->|Có| B{Được phép trên bản ghi?}
    B -->|Không| DENY[403 hoặc 404 theo chính sách]
    B -->|Có| OK[200 / Xử lý nghiệp vụ]
~~~

**Do not use a custom global variable to store the "current user" across requests.** In multithreaded or async systems, authentication data must follow the framework's context propagation; if a background thread carries no SecurityContext, never grab authentication from the most recent user request.

When the request ends, the request context must be cleared per the framework's mechanism. If using an HTTP session or a custom security context repository, explicitly design session lifecycle and the ability to update token state when revoked; never accidentally retain a once-verified authentication forever.

## 10. Distinguishing Authentication, Authorization, and Introspection Errors

| Case | Meaning | Typically appropriate response |
| --- | --- | --- |
| No bearer token on endpoint requiring authentication | Credential not provided | HTTP 401 and `WWW-Authenticate: Bearer` |
| Fake, expired, or `active:false` token | Token not accepted | HTTP 401 with `invalid_token` when appropriate |
| Token `active:true` but wrong audience/issuer | Token not meant for current RS | Usually HTTP 401 / `invalid_token` |
| Valid token but missing `orders.read` | Authentication succeeded, **missing endpoint permission** | Usually HTTP 403 / `insufficient_scope` |
| Right scope but subject lacks permission for order 123 | Missing business permission | HTTP 403 or 404 per resource-protection policy |
| Introspection returns 200 + `active:false` | Negative verification result | HTTP 401; do not create successful authentication |
| AS returns 5xx, TLS error, corrupted response, or timeout | Token **could not be verified** | Do not fail open; application may map to HTTP 503 |
| RS used wrong introspection credential and AS returns 401 | RS configuration/credential error | Do not assume token invalid; fix config and return appropriate infra error |

Example challenge when token is invalid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Example when token is accepted yet lacks scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
~~~

Headers and error details must comply with RFC 6750 and information-disclosure policies; never include raw tokens, sensitive introspection contents, or internal account reasons in responses. Frameworks may map certain AS errors to HTTP 401 by default; to separate infrastructure errors into 503, configure **explicit exception translation** and test to ensure tokens are never mistakenly accepted.

## 11. Introspection Caching: How Long Is Stale Authentication Trusted?

If every request called introspection, latency and AS load would scale with API traffic. The RS can **cache `active:true` results for a bounded time**, yet every cached entry is a point-in-time decision on token state.

Suppose internal policy permits caching for at most 20 seconds, with a 2-second clock safety margin:

~~~text
if exp is known:
    ttl_seconds = max(0, min(20, exp - now - 2))
else:
    ttl_seconds = policy_ttl_without_exp  # ngắn, hoặc không cache

cache_key = HMAC_SHA256(local_cache_key, token) + trusted_rs_context
cache_value = validated_introspection_data
~~~

If the token has 9 seconds left before expiration, the maximum TTL in the example is **7 seconds**. Values like 20/2 seconds are illustrative only, **not limits mandated by OAuth 2.0**.

Items to control:

- **Lifetime:** do not cache past `exp`, and do not use an expired-TTL cache to construct successful authentication just because the AS is failing.
- **Scope/context:** results must be tied to issuer, audience, and RS context if the AS restricts metadata by caller. Orders API cache must not grant access to Payments API.
- **Negative results:** `active:false` may be cached very briefly when policy allows, yet never cache timeouts/5xx as inactive token responses.
- **Security:** never use raw tokens as visible keys in logs/metrics; restrict cache read access since metadata may contain `sub`/scope and private data.
- **Revocation:** when the AS revokes a token, an RS with an `active:true` cache may still accept it until cache expiration; measure and bound **revocation lag**.
- **Dynamic authorization:** caching token status **does not automatically cache order ownership**. Business permissions can change independently and need their own refresh mechanism.

Do not equate caching introspection results with keeping `Authentication` permanently in a session. When a subsequent request arrives, the RS must still apply **current policy** against the freshly validated result and current resource state.

## 12. Handling Authorization Server Unavailability

An RS may encounter timeouts, DNS/TLS errors, connection refused, AS overload, or an unsynced Token Store. Design **fail closed**: never construct successful authentication without a trustworthy verification result.

| Scenario | Can authentication be created? | How to handle |
| --- | --- | --- |
| AS returns `active:true` + metadata meeting policy | Yes | Create Authentication, proceed to authorization |
| Positive cache **not yet past TTL** and sufficient metadata | Yes, if policy permits | Still check `exp`, audience, scope, and business permissions |
| AS error and **no valid cache** | No | Fail closed, return appropriate infrastructure error |
| AS returns `active:false` | No | Return 401 |
| Expired cache present and AS still failing | No | Do not silently extend TTL |
| AS returns malformed metadata/missing required fields | No | Reject or treat as integration error per policy classification |

Operational measures: controlled short timeouts, connection pooling, **bounded** retries for transient errors, circuit breakers, HA for introspection/Token Store, and concurrency limits on requests. Never retry infinitely when the AS is overloaded. In multi-region environments, consider replication lag: a token just issued in region A might not yet be visible at a replica in region B.

Minimum observability: introspection p50/p95/p99 latency, success/failure rates, `active:false` rate, cache hits, HTTP 401/403/503, wrong-audience token rate, count of failures to build authentication, and **observed revocation lag**. Do not put access tokens, client secrets, or full responses containing personal data into logs.

## 13. Differences When Building Authentication from a JWT Access Token

With a **signed, unencrypted JWT access token**, the RS can typically verify the signature with trusted keys and check `iss`, `aud`, `exp`, scope, and required claims **without introspecting every request**. After verification, the RS similarly constructs principal/authorities and Authentication for the application.

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| How metadata is read | RS cannot read from string; usually via introspection | Payload is readable, yet **trustworthy only after signature and claim verification** |
| Building Authentication | After AS confirms status and token policy passes | After signature, issuer/audience/time, and token policy pass |
| Early revocation | AS changes status; RS sees via introspection/cache | Offline-verifying RS needs extra mechanisms to detect revocation before `exp` |
| Network dependency at request time | Yes if no valid cache exists | Not necessarily when verification keys are already available |
| Data inside token | Opaque string has no claims for client to read | JWS JWT can expose unencrypted claims to token holders |

A JWT is **not valid by default just because it Base64url-decodes**. Signatures protect integrity, **not payload confidentiality**; an RS building authentication while skipping signature or audience checks is a vulnerability. JWTs can also be introspected if the system is designed that way.

When switching between the two formats, the API can keep a similar internal contract (principal + authorities), yet the **token verification chain** must change properly. Do not configure an RS to accept both JWT and opaque via "try whichever succeeds" without clear token-classification rules and trust policies.

## 14. Case Study: Orders API Building Authentication

Suppose:

- AS: `https://auth.example.com`, issuing opaque reference tokens.
- RS: `https://api.example.com/orders`, requiring this audience.
- Client: `orders-web` requests scope `orders.read` for user `user-42` to view orders.
- Order `123` belongs to `user-42`; order `999` belongs to someone else.

### Successful Flow

1. Client presents Bearer token with `GET /api/orders/123`.
2. RS extracts token, calls introspection using RS credentials over HTTPS.
3. AS returns `active:true`, `sub=user-42`, `scope=orders.read`, `aud=https://api.example.com/orders`, and unexpired `exp`.
4. RS verifies conditions per contract, builds `Authentication(principal=user-42, authorities=[SCOPE_orders.read])`, and puts it in the request's SecurityContext.
5. Endpoint checks `SCOPE_orders.read`; business layer checks ownership of order `123`. RS returns HTTP 200.

### Cases That Must Be Rejected

- Using the same token to call `GET /api/orders/999`: authentication may be valid, yet **no permission on order 999**, returning 403/404 per policy.
- Token `active:true` with only `orders.write`: if the endpoint needs `orders.read`, **insufficient scope**, returning 403.
- Token audience is Payments API: **not intended for Orders API**, do not build successful authentication.
- AS just revoked token: fresh introspection returns `active:false`; cached RS must still respect TTL/revocation limits.
- AS unresponsive and no valid cache: **do not build authentication by guessing**; return an appropriate infrastructure error.

### Implementation Test Suite

| Input / condition | Authentication | Expected API result |
| --- | --- | --- |
| Missing or malformed Bearer header | Not created | 401 |
| Introspection HTTP 200 with `active:false` | Not created | 401 |
| `active:true` but wrong or missing `aud` when policy requires it | Not created | 401 or safely handled integration error |
| `active:true` but token past `exp` | Not created | 401 |
| Token with right audience and scope `orders.read`, right order owner | Creates user principal | 200 |
| Token with right audience but only `orders.write` | Created from valid metadata, no added scope | 403 for GET needing `orders.read` |
| Token `orders.read`, right audience, yet does not own order | Creates user principal | 403/404 per policy |
| Client credentials token without user `sub` calling user-only endpoint | No fake user created; caller policy applied | Reject if endpoint requires a user |
| AS timeout/5xx, empty or expired cache | Not created | Infrastructure error, e.g., 503 |
| AS timeout, valid cache within TTL | May be created per policy | Proceed to check scope and business logic |
| Token revoked, cache past TTL, introspection returns `active:false` | Not created | 401 |
| Spoofed header `X-Role: admin` alongside token with `orders.read` | Authorities taken only from trusted source | No admin permission outside token |

## 15. Production Readiness Checklist

1. **Bearer extraction:** Does the RS read tokens from the designated channel, prevent tokens in URLs/logs, and reject ambiguous input?
2. **Trusted AS:** Are introspection endpoint, TLS, and RS credentials configured from a trusted source?
3. **Token acceptance:** Does the RS check `active`, lifetime, issuer, audience, and sender constraints when applicable before building authentication?
4. **Principal mapping:** Are user principals separated from service principals, without fabricating `sub`/roles from client input?
5. **Authorities:** Are scopes mapped accurately from AS metadata without granting permissions beyond token scope?
6. **Endpoint and business logic:** Are both endpoint authorities and permissions on specific resources checked?
7. **SecurityContext:** Does authentication exist only for the proper request context; are async/session flows properly managed?
8. **Revocation/caching:** Are cache TTLs bounded, not exceeding `exp`, RS-context separated, and expired caches blocked during AS errors?
9. **Resilience:** Do AS/introspection failures fail closed, with timeouts and monitoring separated from invalid tokens?
10. **Testing:** Are there tests for `active:false`, wrong audience, wrong scope, revoked tokens, service principals, AS outages, and verifying credentials are not logged?

When all steps are followed, **the Resource Server builds authentication from a trustworthy verification decision**, then applies scope/audience and business permissions per request. With opaque access tokens, **introspection is the source of status**, while Authentication/SecurityContext is how the application layer safely represents and consumes that result.

## Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, AS, RS, and role of access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending Bearer tokens, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying tokens via AS, `active`, metadata, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation mechanism and status validity.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): indicating the target Resource Server.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to the sender at the application layer.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens in OAuth 2.0.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection pipeline, principal, and scope mapping in Spring Security.
