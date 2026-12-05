# Insufficient Scope

A **Resource Server (RS)** receives an opaque access token from a client and calls the **Authorization Server (AS)** via **OAuth 2.0 Token Introspection (RFC 7662)**. The AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-web",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

The client sends this token to execute:

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SYNTHETIC_ACCESS_TOKEN
Content-Type: application/json

{"itemId":"item-7","quantity":1}
```

The application requires the `orders.write` scope to create an order. The token **is active**, not revoked, not expired, and intended for the right Orders API, yet was granted only `orders.read`. The RS must reject it with the **insufficient_scope** error: **insufficient scope**.

This seemingly simple issue directly touches HTTP semantics, OAuth 2.0 Bearer errors, introspection responses, Spring Security authority mapping, separating authentication from authorization, what information may be exposed to clients, token retry/refresh, and security incident observability. Returning `401 invalid_token` by mistake makes the client re-login futilely; returning `503` makes ops think the AS is down; granting permissions by default when the AS omits `scope` is **fail open**.

The lesson **"Insufficient Scope"** belongs to the **Error semantics** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. It focuses on **OAuth 2.0 opaque access tokens**, with a brief comparison to JWTs to show that **token format does not alter the semantics of `insufficient_scope`**. Examples draw on RFC 6749, RFC 6750, RFC 7662, RFC 8707, RFC 7009, and how Spring Boot 3.x / Spring Security 6.x construct principals/authorities and handle access denied. Check exact APIs for your library version before production use.

> **Quick rule of thumb:** **Invalid** token → token-validation error, usually **401 `invalid_token`**. **Valid token lacking the required scope to call the resource** → OAuth Bearer authorization error, usually **403 `insufficient_scope`**. **Token with sufficient scope yet user is barred from viewing another tenant's order** → **domain/object authorization** error, usually 403 or 404 per policy, **not necessarily `insufficient_scope`**.

## 1. Two questions that must never be merged into one

For the RS to let a request proceed, two questions must be answered:

1. **Authentication/token validation:** Does a trusted AS confirm the token is `active:true`? Are issuer, audience, expiry, revocation, and sender binding (if any) valid?
2. **Authorization:** Is the verified principal permitted to perform **this operation** on **this resource/object/tenant**?

In an OAuth Resource Server, scope is one of the inputs to the second step, not the entire permission decision.

### 1.1. Processing flow

```mermaid
flowchart TD
    A["Client requests Orders API with Bearer T"] --> B{"Bearer credential structurally acceptable?"}
    B -->|Không| X["Reject malformed/missing credential<br/>400/401 by case"]
    B -->|Có| C["Introspect opaque token at trusted AS<br/>RFC 7662"]
    C --> D{"Trusted response active=true<br/>and token valid for this RS?"}
    D -->|Không| Y["401 invalid_token<br/>or dependency error if AS unavailable"]
    D -->|Có| E{"Required OAuth scope present?"}
    E -->|Không| Z["403 insufficient_scope<br/>RFC 6750"]
    E -->|Có| F{"Tenant/object/domain permission?"}
    F -->|Không| G["403/404 by domain policy"]
    F -->|Có| H["Proceed to application operation"]
```

The diagram intentionally groups certain cases. Specifically, **an AS HTTP 401 caused by wrong RS caller credentials is not proof the Bearer token is invalid**, and AS HTTP 503/timeout is a dependency failure. Classify them separately instead of sending every AS failure down the `invalid_token` branch.

### 1.2. A practical decision table

| Input/state | RS outcome | Reason |
| --- | --- | --- |
| Missing Bearer token on auth-required endpoint | Usually `401`, Bearer challenge | Unauthenticated |
| Bearer header has multiple methods/conflicting values | `400 invalid_request` or profile-appropriate reject | Wrong request token transmission |
| AS returns `200 {"active":false}` | Usually `401 invalid_token` | Token inactive/revoked/expired/not visible |
| Verified `active:true` token yet wrong audience | Deny, usually treated as invalid token for RS | Wrong resource boundary |
| `active:true` token, right audience, missing `orders.write` | **`403 insufficient_scope`** | Token lacks required OAuth permission |
| Sufficient scope, user does not own order | `403` or `404` per domain privacy policy | Not missing OAuth scope |
| AS HTTP 401 due to wrong RS introspection secret | Authentication dependency/integration failure; fail closed | RS→AS caller rejected |
| AS HTTP 503 / connection timeout | No proof token is valid; fail closed | Dependency unavailable, not a scope verdict |
| Token right scope yet wrong tenant | Deny per tenant policy | Scope cannot compensate for tenant authorization |
| Token past `exp` even though still carrying `orders.write` | `401 invalid_token` | Permissions inside token expired |

**Do not rely on status codes alone as the decision source**: understand **who emitted the status code**, which request received it, and whether the token was actually verified.

## 2. RFC 6750 defines `insufficient_scope`

**RFC 6750 — OAuth 2.0 Bearer Token Usage**, error codes section, lists:

- **`invalid_request`:** request is missing a required parameter, includes an unsupported parameter/value, uses multiple token transmission mechanisms, or is otherwise malformed per Bearer protocol; normally `400 Bad Request`.
- **`invalid_token`:** token expired, revoked, malformed, or invalid for other reasons; normally `401 Unauthorized`.
- **`insufficient_scope`:** request requires higher privileges than granted to the token; the RS **SHOULD** return **`403 Forbidden`** and **MAY** include the `scope` attribute specifying the required scope.

An illustrative response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders",
                  error="insufficient_scope",
                  scope="orders.write"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.orders.example/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
```

**Important notes:**

1. `WWW-Authenticate` is the Bearer challenge mechanism header; the example wraps lines for readability, while on the wire it must be serialized in valid header syntax.
2. `error="insufficient_scope"` is the standard code, not an invented string like `missing_roles`.
3. `scope="orders.write"` is **optional** per RFC 6750; disclose only when policy permits exposing the required scope.
4. The JSON body is an **application-chosen Problem Details pattern**, not a body mandated by RFC 6750. If using `application/problem+json`, follow RFC 9457 and the API contract.
5. `Cache-Control: no-store` is a precaution when auth/error responses contain sensitive context; API-wide caching policies should be reviewed separately.
6. Never include **raw access tokens**, RS Basic secrets, internal AS info, or unrelated tenant data in responses.

### 2.1. What does `scope` in the challenge mean?

`scope` in `WWW-Authenticate` states the **scope required for the requested resource**, not all scopes the token currently holds, and not a promise that the client will be granted that scope if it asks again.

Example:

```http
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="orders.write"
```

means: the RS verified the token does not satisfy the `orders.write` requirement for this operation. The client **may** use this information to decide whether to initiate an additional-permission flow, yet the decision to grant the scope rests with AS/consent/policy.

### 2.2. Is including scope in the response mandatory?

**No.** RFC 6750 allows `scope` in `insufficient_scope` without requiring it. When disclosing scope:

- Use canonical scope names agreed upon by AS/client.
- Never place internal role names, SQL permissions, object IDs, or tenant memberships in the challenge.
- Do not return a list of all user permissions or "admin scopes."
- For endpoints with complex multi-condition policies, omit `scope` to avoid misrepresenting rules.

If the response includes `scope`, ensure it is genuinely tied to the operation, not a "hint" for the client to tamper with the Bearer token.

### 2.3. Why not return 401?

In HTTP, `401 Unauthorized` means the client **has not supplied valid authentication** for the resource. Here, the token was already verified as valid; the issue is that the token lacks a specific privilege. `403 Forbidden` expresses this distinction clearly and prevents clients from looping refreshes/re-logins with the same scopes.

### 2.4. When is a 403 **not** `insufficient_scope`?

A user already holds `orders.read` and a valid token, yet the order belongs to tenant Beta while the user belongs only to Alpha. The response can be `403 Forbidden` or `404 Not Found` under an anti-enumeration policy. However, **granting `orders.read` again will not fix object permissions**.

Use `insufficient_scope` only when a defined **OAuth scope** is truly missing, not as a catch-all name for every access-denied error.

## 3. Three error sources commonly mixed up

In an opaque token architecture, the same `401`/`403` numbers can occur on different connections:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server

    C->>RS: POST /orders (Bearer T)
    RS->>AS: POST /introspect (token=T; RS caller auth)
    AS-->>RS: 200, active=true, scope=orders.read
    RS->>RS: Route requires orders.write
    RS-->>C: 403, Bearer insufficient_scope
```

Versus:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server

    C->>RS: POST /orders (Bearer T)
    RS->>AS: POST /introspect (invalid RS client secret)
    AS-->>RS: 401 Unauthorized (RS caller authentication)
    RS->>RS: Cannot validate T
    RS-->>C: Fail closed; mapped dependency error
```

**AS HTTP 401 at `/introspect` is not RS `401 invalid_token` from RFC 6750.** When the AS credential is wrong, every token can be affected; turning it into `invalid_token` triggers mass client logouts/logins and masks the configuration incident.

### 3.1. Three protocol layers

| Layer | Communication | Notable errors |
| --- | --- | --- |
| OAuth Client → AS | Authorization/token endpoint | `invalid_scope`, `invalid_client`, `access_denied` by endpoint/flow |
| RS → AS | RFC 7662 introspection | `active:false`, AS caller `401/403`, `429/5xx` |
| Client → RS | Protected resource | Bearer `invalid_request`, `invalid_token`, **`insufficient_scope`** |

### 3.2. `invalid_scope` differs from `insufficient_scope`

**`invalid_scope`** is an error code in an OAuth authorization/token request context when the client requests an invalid, unknown, unauthorized, or out-of-bounds scope, depending on flow. **`insufficient_scope`** is a Bearer resource-access error code when the client's presented token **lacks sufficient scope** for the API operation.

Example:

```text
Client -> AS: request scope=orders.admin
AS -> Client: invalid_scope (depending on endpoint/flow/policy)

Client -> RS: existing T with scope=orders.read
RS -> Client: 403 insufficient_scope for POST /orders
```

Do not turn `insufficient_scope` into `invalid_scope` in a protected-resource response merely because both contain the word "scope."

### 3.3. `invalid_token` differs from `insufficient_scope`

A revoked token:

```json
{"active": false}
```

Even if before revocation the token held `scope="orders.write"`, the RS must not return 403 based on the old scope; it must reject **a token that is no longer valid**.

Conversely, an active token with `scope=orders.read` should not be labeled `invalid_token` just because POST needs `orders.write`.

### 3.4. `401` without a token vs. `401` with an invalid token

When credentials are missing, the RS should challenge the client per security configuration without providing detailed error descriptions. When a token is present and the AS verifies it invalid, `invalid_token` is usually appropriate. If a request attempts to pass two Bearer tokens via different mechanisms, the error may belong to `invalid_request`. **Test the real implementation/framework** since malformed header HTTP statuses can depend on parsing/exception mapping.

## 4. RFC 7662: `active` is step one, `scope` is authorization metadata

A valid response:

```json
{
  "active": true,
  "client_id": "dashboard-web",
  "sub": "user-42",
  "scope": "orders.read orders.export",
  "aud": "https://api.orders.example",
  "exp": 1893456000,
  "iat": 1893452400
}
```

- `active`: conclusion that the token is active per AS policy at introspection time.
- `scope`: list of granted scopes as a **space-delimited string** per OAuth scope syntax.
- `aud`: audience/resource the token is intended for.
- `exp`: expiration time (NumericDate/Unix seconds per response contract).
- `client_id`, `sub`: additional context; do not automatically grant all permissions.

**`scope`, `aud`, and `exp` may be absent from an RFC 7662 response**, depending on the AS token profile/contract. The RS must never invent a scope when metadata is missing. If a route requires `orders.write` and the response lacks scope, conclude **insufficient scope** or deny per policy; never assume "AS omitted scope = all scopes."

### 4.1. What does RFC 7662 say about the type of scope?

In OAuth 2.0, `scope` is a **space-separated string of scope-tokens**, typically mapped by the RS into a set of values. Do not treat:

```json
{"scope": ["orders.read", "orders.write"]}
```

as the RFC 7662 default. If a vendor AS returns an array, that is a **profile/extension** requiring an adapter with explicit schema validation.

### 4.2. Matching scopes accurately

Wrong:

```java
// PHẢN VÍ DỤ:
if (scopeString.contains("orders.read")) {
    allow();
}
```

`orders.readall` or `admin:orders.read:any` can match erroneously.

Conceptually right:

```java
Set<String> granted = Arrays.stream(scopeString.split(" "))
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toUnmodifiableSet());

if (!granted.contains("orders.read")) {
    denyInsufficientScope();
}
```

This is a conceptual parsing example; production should use framework parsers/authorities per the AS contract, strict schema/character validation, and length/cardinality bounds. **Exact matching per scope-token** is the core requirement.

### 4.3. Scopes are case-sensitive

`orders.read`, `Orders.Read`, and `orders.READ` are three distinct strings under standard comparison. If the AS and RS apply custom case-normalization, an explicit contract is required; never blindly lowercase all permissions, as that could turn one token scope into a higher-privileged scope.

### 4.4. Scope is not role

`orders.write` does not automatically equal `ROLE_ADMIN`. Domain or AS roles/permissions may map to Spring authorities by convention, yet that is a **separate policy mapping**. Never automatically give `orders.write` the `billing.refund` permission.

### 4.5. Distinguishing granted token scopes from required endpoint scopes

```text
Token granted scopes:
    orders.read
    orders.export

Route required scopes:
    orders.write

Effective missing:
    orders.write
```

If the token simultaneously holds other unrelated scopes, do not print all of them into WWW-Authenticate; state only the required scope when disclosure policy permits.

## 5. Audience and tenant must be verified before "insufficient scope"

A token has:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.write billing.read"
}
```

sent to `https://api.orders.example`. Even though `orders.write` is present, this token is **not meant for the Orders API**. Treating it as `403 insufficient_scope` masks the audience error and might mislead the client into thinking adding a scope lets a Billing token work at Orders.

**Suggested logical order:**

1. Valid Bearer transport.
2. Trusted AS/issuer, token `active:true`, and right token type.
3. Unexpired/unrevoked token and valid sender binding.
4. Token matches **audience/resource**.
5. Token holds **required OAuth scope**.
6. Domain tenant/object/role/ABAC policy permits the operation.

Steps may be structured differently across frameworks, yet **every condition must be satisfied**. When multiple failures occur together, avoid returning responses that leak token details or tenant info to an attacker.

### 5.1. Audience does not replace scope

`aud=https://api.orders.example` only says the token is intended for Orders. It **does not grant permission** to write orders. Conversely, `scope=orders.write` cannot compensate for a wrong audience.

### 5.2. Tenant does not replace scope

An Alpha token may have the right `aud` and `scope=orders.write` while the user tries to write a Beta order. That is a tenant authorization error, not merely insufficient scope. `403/404` and body must comply with privacy policy so Beta's order existence is not disclosed.

### 5.3. Object ownership cannot be inferred from scope

`SCOPE_orders.read` does not guarantee a subject can read every order. In Spring, `hasAuthority("SCOPE_orders.read")` is only a **route-level gate**; the service layer must check owner/tenant/ACL at operation time.

### 5.4. Cross-resource API gateway

If a gateway checks scopes upfront while a downstream API demands another scope, both need a **unified scope vocabulary and audience mapping**. Never assume a gateway returning 200 makes all downstream permissions automatically valid. Never trust client-supplied `X-Scopes` over the Internet.

## 6. AND/OR permission models: "insufficient scope" is not always one string

An endpoint may have multiple requirements:

```text
POST /api/orders/{id}/approve

Policy:
  orders.approve
  AND orders.read
  AND user is assigned to order's department
```

If the token has only `orders.approve` and lacks `orders.read`, it is a clear OAuth scope error. If both are present yet the user is not in the department, that is a domain policy denial.

### 6.1. AND policy

A route requires all scopes:

\[
\mathrm{Granted}(T) \supseteq \{\text{orders.read},\ \text{orders.approve}\}.
\]

```text
Granted = {orders.approve}
Required = {orders.read, orders.approve}

Missing = {orders.read}
=> insufficient_scope
```

If the `scope` header attribute is added, state the full required set or at minimum the missing ones per API contract. **Never imply the client only needs part of the list if the policy is AND.**

### 6.2. OR policy

A route accepts **any one** scope:

```text
Required:
  orders.read
  OR orders.admin
```

`WWW-Authenticate: ... scope="orders.read orders.admin"` may be interpreted by clients as requiring **both** scopes because the syntax is a space-delimited list, whereas the policy only needs one. When an OR condition cannot be clearly expressed by the Bearer scope attribute, **omit scope from the challenge**, or maintain official route/permission documentation.

### 6.3. Scope hierarchy must be explicit

If AS/RS wants `orders.admin` to imply `orders.read`, an approved policy mapping is required, for example:

```text
orders.admin -> orders.read + orders.write + orders.approve
```

Never assume prefixes:

```text
orders.* includes all scopes
orders.write includes orders.read
SCOPE_admin automatically gives ROLE_ADMIN
```

unless explicitly defined and tested. Token scopes are data; permission interpretation is security policy.

### 6.4. Dynamic required scopes

An endpoint `POST /orders/{id}/refund` might require `billing.refund` only for certain organizations. When policy depends on tenant/order state, **do not dump all internal logic into the `scope` challenge**. Return 403 with a safe error code, storing details in protected audits and client docs.

## 7. HTTP examples: responses to distinguish

### 7.1. Missing Bearer token

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
```

Example response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

Do not disclose `scope` or internal user/tenant data when the request is unauthenticated.

### 7.2. Revoked or inactive token

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_REVOKED_SYNTHETIC
```

AS:

```json
{"active": false}
```

RS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Do not retry `active:false` hoping the AS returns active true. If AS replication lags, trusted deny markers must take precedence.

### 7.3. Active token, insufficient scope

```http
POST /api/orders HTTP/1.1
Authorization: Bearer opq_VALID_READ_ONLY_SYNTHETIC
Content-Type: application/json

{"itemId":"item-7"}
```

AS:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

RS:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders",
                  error="insufficient_scope",
                  scope="orders.write"
Cache-Control: no-store
```

### 7.4. Active token, right scope, wrong object permission

```http
GET /api/orders/beta-secret-order HTTP/1.1
Authorization: Bearer opq_VALID_ALPHA_READ_SYNTHETIC
```

Alpha token has `orders.read`. The domain service determines the object belongs to Beta. Response per privacy policy:

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Not Found","status":404}
```

Here `404` avoids confirming the Beta object exists. Another system might choose `403`. **Do not return `insufficient_scope`** when scope is sufficient and the cause is object/tenant authorization.

### 7.5. Request with malformed Bearer header

Example where the client sends duplicate credentials, multiple token transmission methods, or a malformed header:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer token-A
# Client còn cố gửi access_token=token-B qua form/query
```

Reject per Bearer input handling, typically under `invalid_request`. The snippet above **illustrates an invalid request**, not a wire example allowing comment lines. Never silently accept the first/parseable token.

### 7.6. AS does not respond

```text
RS -> AS: POST /introspect
AS -> RS: timeout/HTTP 503
```

The RS cannot verify the token without policy-valid cached metadata. The response may be `503 Service Unavailable` per custom API mapping (not a standard Bearer OAuth error code for AS outages), yet **never use `403 insufficient_scope`** because the token's scopes have not been verified.

### 7.7. RFC 6750 does not mandate a JSON error body

Some APIs send only `WWW-Authenticate` and status with no body; others use Problem Details. Choose a consistent contract and test with clients. More important than the body is **never converting authentication failures into authorization failures or vice versa**.

## 8. From AS metadata to Spring authorities

Spring Security Resource Server with opaque tokens typically maps OAuth scopes into **GrantedAuthority** instances prefixed with `SCOPE_`.

Example:

```text
RFC 7662 scope:
  orders.read orders.export

Spring authorities:
  SCOPE_orders.read
  SCOPE_orders.export
```

An endpoint requiring `hasAuthority("SCOPE_orders.write")` will deny because the principal lacks that authority.

### 8.1. Scope strings and authority strings differ

| OAuth scope | Spring authority convention |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |
| `billing.refund` | `SCOPE_billing.refund` |

Do not send `scope="SCOPE_orders.write"` in the Bearer challenge when the actual OAuth scope name is `orders.write`. `SCOPE_` is a Spring convention, not a mandatory part of RFC 6749.

### 8.2. `hasRole` and `hasAuthority`

`hasRole("ADMIN")` usually checks `ROLE_ADMIN`; `hasAuthority("SCOPE_orders.write")` checks the corresponding scope authority. Do not replace:

```java
.hasAuthority("SCOPE_orders.write")
```

with:

```java
.hasRole("orders.write")
```

and assume the same meaning. If a custom introspector maps roles and scopes differently, an explicit mapping policy is needed to prevent privilege escalation.

### 8.3. Custom introspectors can drop authority mapping

If you write a custom `OpaqueTokenIntrospector` and return an `OAuth2AuthenticatedPrincipal` without `SCOPE_*` authorities even when the AS response has scopes, every route will 403. Here **the client does not need to request a new scope** — it is an **RS mapping bug**.

Do not "fix" it with:

```java
// PHẢN VÍ DỤ NGUY HIỂM:
return new DefaultOAuth2AuthenticatedPrincipal(
    attributes,
    List.of(new SimpleGrantedAuthority("SCOPE_orders.write"))
);
```

for every token. Parse scope metadata verified by the AS, map accurately, and review default/custom mappings.

## 9. Spring Boot Resource Server opaque token configuration

An illustrative `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

- `introspection-uri` must be a trusted HTTPS endpoint configured server-side.
- `client-id`/`client-secret` are the RS's identity when calling the AS; not a user's Bearer token.
- Secrets must come from a secrets manager or protected environment.
- No property in the snippet configures `orders.write` itself; that is **authorization policy** in Spring Security/the application.
- Never use client request headers to override AS URI, secret, expected audience, or required scope.

### 9.1. Route authorization in Spring Security MVC

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurityChain(HttpSecurity http)
            throws Exception {

        return http
            // Suitable only for this stateless Bearer API example.
            // Cookie/session apps need a separate CSRF assessment.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {})
            )
            .build();
    }
}
```

**Meaning:**

- A client with an `orders.read`-only token can GET when passing auth/domain checks, yet is denied on POST.
- `anyRequest().denyAll()` prevents new routes from accidentally becoming public.
- Opaque token configuration requires proper dependencies and `introspection-uri`/client auth.
- Public `/actuator/health` is a demo assumption; restrict health details/exposure per environment.
- `csrf.disable` suits only truly stateless Bearer-header endpoints, not a universal rule for browser/BFF apps.
- Route policy does not yet check tenant/order object permissions or expected audience if the AS/RS contract does not enforce it; a validator/domain layer is still needed.
- Whether the `WWW-Authenticate: Bearer error="insufficient_scope"` header appears depends on the Spring Security Bearer access denied handler and authentication context; verify on your exact Spring version.

### 9.2. Why not throw `BadOpaqueTokenException` on missing scope?

A design flaw:

```java
// PHẢN VÍ DỤ: đặt scope gate sai lớp.
OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
if (!principal.getAuthorities().contains(
        new SimpleGrantedAuthority("SCOPE_orders.write"))) {
    throw new BadOpaqueTokenException("Insufficient scope");
}
```

Because the introspector throws an invalid-token error, Spring usually handles it as an **authentication failure (401)**, whereas an active token lacking permission on POST should be an **authorization failure (403)**.

**Cleaner architecture:**

1. Introspector verifies token active, audience, exp, issuer/profile, mapping **only granted scopes**.
2. Spring authorization layer requires `SCOPE_orders.write` for the operation.
3. When a validly authenticated principal lacks the authority, access-denied handling produces `403` and proper Bearer semantics.

If an application chooses to enforce a minimum scope "for a token to be considered valid for the API" at the authentication layer, it must understand the status/error semantics impact; never silently call every scope mismatch an invalid token.

### 9.3. AccessDeniedHandler in Spring Security

Spring Security provides **`BearerTokenAccessDeniedHandler`** when an authenticated OAuth2 resource access is denied; under appropriate conditions, the handler can emit a Bearer challenge with `insufficient_scope`.

Intentional configuration example:

```java
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;

// Inside HttpSecurity configuration, when handler override is needed:
http.exceptionHandling(exceptions ->
    exceptions.accessDeniedHandler(
        new BearerTokenAccessDeniedHandler()
    )
);
```

**Warnings:**

- The Resource Server DSL may already configure a suitable Bearer handler; **no override is needed if the default is already right**.
- When overriding `ExceptionTranslationFilter`/access-denied handling in the app, verify Bearer headers are not lost.
- The handler does not automatically know which specific scope string is needed in method/object policies; the `scope` attribute in the response **is not guaranteed to be generated**.
- The handler may behave differently depending on whether the user authenticated via OAuth2 or not; test both authenticated and anonymous.
- Ensure tenant/object authorization errors do not emit a misleading "insufficient_scope" if one handler covers all `AccessDeniedException`s.

### 9.4. Method security for operations requiring multiple scopes

```java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize(
    "hasAuthority('SCOPE_orders.read')"
)
public OrderView getOrder(String orderId) {
    return orderService.readAuthorizedOrder(orderId);
}

@PreAuthorize(
    "hasAuthority('SCOPE_orders.approve')"
    + " and hasAuthority('SCOPE_orders.read')"
)
public void approveOrder(String orderId) {
    orderService.approveAuthorizedOrder(orderId);
}
```

For method annotations to take effect, the app must enable method security such as `@EnableMethodSecurity`. Those service methods must also check object/tenant policies inside `orderService`, not scope alone.

### 9.5. Controllers returning 403 manually can drop the Bearer challenge

Inconsistent pattern:

```java
@PostMapping("/api/orders")
ResponseEntity<Void> create(...) {
    if (!someScopeCheck()) {
        return ResponseEntity.status(403).build();
    }
    ...
}
```

A controller manually returning 403 may omit `WWW-Authenticate`, making it hard to distinguish missing OAuth scope from domain 403. **Prefer Spring authorization mechanisms** for route/method scope gates, using tested handlers/response contracts when standard headers are needed.

## 10. Spring WebFlux: reactive authorization keeps the same semantics

In WebFlux, configure `SecurityWebFilterChain`:

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveOrdersSecurity {

    @Bean
    SecurityWebFilterChain ordersChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {})
            )
            .build();
    }
}
```

- Spring Reactive Resource Server uses `ReactiveOpaqueTokenIntrospector` when customizing introspection.
- Never call `block()` on the Netty event loop.
- An active read-only token sent to POST must be denied by authorization, never restarting AS introspection.
- When needing a custom reactive `ServerAccessDeniedHandler`, preserve Bearer semantics and test responses at the HTTP level.
- Reactive `SecurityContext` attaches to the Reactor Context; never store authorities/tenants in a shared mutable `ThreadLocal`.
- Expected audience, tenant, and object authorization remain required as applicable.

### 10.1. Risk in custom reactive introspectors

If `ReactiveOpaqueTokenIntrospector` returns `Mono.just(principalWithAdminAuthority)` when the AS times out, the system fails open. If it catches `BadOpaqueTokenException` and returns `Mono.empty()` without proper handling, the request can lose authentication-failure semantics. **Never turn network errors into extra scopes.**

### 10.2. Scope gates and the event loop

Scope checks are normally in-memory authority operations, yet domain permissions may need DB queries. Do not block the event loop to read ACLs; use reactive persistence or bounded blocking boundaries per architecture. Never drop domain authorization to reduce latency.

## 11. Custom scope mapping from opaque introspection

An internal AS may return scope metadata in a vendor-specific field, such as `permissions`. When converting into Spring authorities, determine **which source is authoritative**.

### 11.1. Standard metadata and extensions

RFC 7662 defines `scope` as a space-delimited string. Some ASs add extensions:

```json
{
  "active": true,
  "scope": "orders.read",
  "permissions": ["orders.write"],
  "aud": "https://api.orders.example"
}
```

**Do not automatically merge `permissions` into `scope`** unless the AS–RS contract states those permissions were issued for the resource, the caller is permitted to see them, and semantics match.

### 11.2. Scope escalation risk during mapping

Wrong:

```text
scope = orders.read
role = tenant-admin
mapper combines all roles into SCOPE_orders.write
```

If the role comes from an untrusted source or another tenant, you granted an OAuth operation scope the AS never issued. Converting roles into authorities can be valid under a dedicated policy, yet must never be silently misrepresented as "the token has scope orders.write."

### 11.3. Illustrative mapping

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

static List<GrantedAuthority> scopesToAuthorities(String scopeString) {
    if (scopeString == null || scopeString.isBlank()) {
        return List.of();
    }

    return Arrays.stream(scopeString.split(" "))
        .filter(s -> !s.isEmpty())
        .distinct()
        .map(s -> (GrantedAuthority)
            new SimpleGrantedAuthority("SCOPE_" + s)
        )
        .toList();
}
```

This demo assumes input already passed schema validation. Production should validate scope-tokens per RFC 6749, bound string lengths, reject bad schemas, and avoid trimming characters in ways that merge two distinct scopes into one. **No scope in metadata → empty scope authorities**, never grant wildcards.

### 11.4. Denial order in custom validators

If the AS returns `active:true` with the wrong `aud`, **do not return a principal** first and rely on route scope gates to "catch the error." For a wrong-audience token, the validator must reject the token for misusing the resource; only then do route scope/authorization checks make sense.

## 12. Does 403 necessarily prove the token is active?

**No**, if looking solely at the raw status code from the API. HTTP 403 can come from:

- Active token lacking OAuth scope.
- Domain/tenant ACL denial.
- Gateway policy.
- Network/API access policy (IP restriction, contract).
- CSRF protection.
- WAF/security middleware.
- Client barred from performing a type of request.
- Custom error handler misclassifying errors.

Clients must rely on the **documented API contract**, Bearer `WWW-Authenticate` error, and issuer/endpoint identity; never infer solely from the number 403 that they must request more scopes.

### 12.1. When does the challenge contain `insufficient_scope`?

When the Resource Server knows a **valid OAuth2-authenticated principal** was denied by a scope authorization policy. In Spring Security, the default handler may rely on authenticated context, rather than a fully automatic classification of business reasons.

If an application shares one handler for every AccessDeniedException, attaching `insufficient_scope` to tenant/object denials can be inaccurate. You may need to **separate scope authorization denials from domain authorization denials**, or pick less-disclosing response headers/bodies per contract.

### 12.2. Upstream HTTP 403 must not be proxied blindly

If an RS calls a downstream internal service and gets `403`, do not blindly copy:

```text
WWW-Authenticate: Bearer error="insufficient_scope"
```

back to the user when downstream used a **different token/identity** (a service credential or exchanged token). The downstream error may be the scope of the **service-to-service token**, not the original client token's scope. Separate token owners and responsibility boundaries.

### 12.3. States by `WWW-Authenticate`

Example internal classification:

```text
status=401, bearer_error=invalid_token:
  token validation failed

status=403, bearer_error=insufficient_scope:
  scope authorization failed (subject to handler correctness)

status=403, bearer_error absent:
  could be business ACL or some other denial

status=503, no bearer_error:
  could be AS dependency outage mapped by application
```

Documenting the API contract avoids forcing clients to guess via substring matching on error descriptions.

---

## 13. What should the client do on receiving `insufficient_scope`?

A client may receive:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="orders.write"
```

That **does not mean** the client should immediately resend the same request with the same token. The scopes of the **current access token** do not change just because the client retries, opens a new connection, or switches HTTP methods.

### 13.1. Client-side decision tree

```mermaid
flowchart TD
    A["Client receives HTTP response"] --> B{"Bearer error code?"}
    B -->|insufficient_scope| C{"Operation truly requires additional OAuth scope?"}
    C -->|Không rõ| D["Show appropriate no-permission state<br/>inspect documented API contract"]
    C -->|Có| E{"Is incremental authorization permitted by product/AS?"}
    E -->|Có| F["Begin explicit authorization/consent flow<br/>with scope/resource restrictions"]
    E -->|Không| G["Explain operation not permitted<br/>do not retry unchanged token"]
    B -->|invalid_token| H["Token lifecycle handler<br/>refresh/re-auth if policy allows"]
    B -->|Không có Bearer error| I["Handle documented domain/dependency error"]
    F --> J["Obtain NEW token from AS"]
    J --> K["Retry only original intended operation<br/>with replay/idempotency safeguards"]
```

Do not auto-escalate permissions merely because the API returned `scope="orders.write"`. Scopes must fit within **client registration, user consent, AS policies, tenant entitlements, and resource constraints**.

### 13.2. OAuth authorization request needing a new scope

Descriptive example (state/code challenge values are synthetic):

```http
GET /oauth2/authorize?response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fclient.example%2Fcallback&scope=orders.read%20orders.write&state=synthetic_state&code_challenge=synthetic_pkce_challenge&code_challenge_method=S256 HTTP/1.1
Host: auth.example
```

This is an **illustrative authorization code + PKCE flow**, not a copy-paste production URL. The client must generate `state`/`code_verifier`/`code_challenge` via real cryptographic procedures, verify callbacks/state, and obey redirect URI policies. If the AS approves, a **new** token may be issued with broader scopes; there is no guarantee.

### 13.3. Does refreshing a token expand its scopes?

**Not by default.** The OAuth 2.0 refresh token grant does not allow a client to arbitrarily demand broader privileges than the original grant. If a token was issued with only `orders.read`, refreshing normally will not turn it into `orders.write` just because the client sends `scope=orders.write`. The AS may return `invalid_scope`/denial per policy.

Wrong:

```text
403 insufficient_scope
    -> refresh existing token forever
    -> retry POST /orders forever
```

Better:

```text
403 insufficient_scope
    -> assess whether additional permission is possible
    -> obtain user/admin consent through appropriate flow
    -> AS decides new authorized scopes
    -> use only newly issued token when authorized
```

### 13.4. Machine-to-machine clients

With client credentials:

```text
client_id=invoice-worker
requested scope=orders.write
```

If AS registration allows only `orders.read`, the worker **cannot manufacture permissions** by retrying. Approved changes to client registration/role policy are required before requesting a new token via the appropriate grant. Avoid suggesting login UIs for background workers.

### 13.5. Token exchange does not grant extra rights by default

If the backend calls downstream Billing via **OAuth 2.0 Token Exchange (RFC 8693)**, the exchanged token must have **appropriate audience and scopes per AS policy**. Never "exchange" a read-only token into write on another resource without verified delegation/authorization.

### 13.6. Do not blindly retry write operations

If the client got 403 before business logic ran, a newly authorized token may be used to **re-submit the request once permission is granted**. Yet if a network response leaves commit status ambiguous (timeout at another step), **never repeat POST create-order** without idempotency keys/transaction semantics.

`insufficient_scope` is a policy error, not a signal that every business operation is safe to auto-retry.

## 14. Introspection cache: when could "insufficient" scope be due to caching?

Opaque token RSs often call AS introspection and cache results to reduce latency. A record:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

may be retained for up to a few seconds per security policy. When calling POST requiring `orders.write`, the RS returns 403. In most models where token scopes are fixed for their lifetime, **do not expect the old token's scopes to expand**; the client needs a new token.

### 14.1. Do not "fix" 403 by evicting cache and polling the AS repeatedly

Wrong:

```text
scope_missing(T, orders.write)
  -> evict cache
  -> retry introspection 5 times
  -> maybe allow if some AS replica differs
```

When the AS already returned valid metadata with `orders.read`, this is an **authorization denial**. Re-introspecting repeatedly to hunt for a replica returning higher scopes causes state inconsistency, retry storms, and policy bypasses.

### 14.2. What if the AS updates scopes dynamically?

Some ASs can modify token entitlements before expiration. If the contract permits it, require:

- Explicit metadata/version/freshness rules.
- Authenticated introspection revalidation or event invalidation.
- Short token-scoped cache TTL aligned with security SLOs.
- Never adding scopes to a cached principal ahead of an AS decision.
- Separating domain ACL permissions from OAuth scopes.

**Do not assume all opaque ATs support dynamic scope elevation**, since scopes are normally permissions granted at token issuance.

### 14.3. Cache keys must isolate resource/issuer/tenant

Wrong:

```text
cache[rawToken] -> principal
```

if an RS trusts multiple issuers/resource contexts and caller permissions differ. Keys must include:

```text
(
  trustedIssuer,
  tenantOrTrustedContext,
  targetResource,
  introspectionCallerProfile,
  HMAC(rawToken)
)
```

A cache hit of `orders.write` from another RS **must never** turn into `SCOPE_orders.write` for the current token when AS caller/resource policies are incompatible.

### 14.4. `exp` bounds positive cache lifetime

\[
TTL_{\mathrm{positive}}
=
\max(0,\min(TTL_{\max},exp-now-skew)).
\]

RFC 7662 does not mandate `exp`; if omitted, pick a finite TTL per AS–RS contract or disable caching. Never use sliding TTLs to keep a principal active indefinitely on cache hits.

### 14.5. Revoked token yet cache retains old scope

A token with `orders.write` in cache is still **invalid** after revocation; old permissions cannot "save" the token. Trusted deny markers/revocation events must invalidate/fence. If a request gets 403 for missing scope when the token was actually revoked, inspect AS state/caching correctness, not just the response label.

### 14.6. Cached data is not authorization by itself

Cached verified metadata must still be checked against the current operation. For example, a read-only token cached during GET, then the client calls POST. The RS **must never cache "authenticated" as meaning authorized for every route**. Separate:

```text
Token validation cache:
  active + verified metadata for T

Request authorization:
  (T, HTTP method, route, tenant, object, current policy)
```

## 15. Revocation and expiration beat scope checks

A token with `orders.write` yet expired:

```json
{
  "active": false
}
```

or past its trusted expiration time. It must be rejected under **token validation**, never saying "scope is sufficient so ALLOW."

### 15.1. Evaluation order prevents information leakage

If a token is unverified yet the server returns:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="billing.admin"
```

based solely on the route, an attacker can harvest the scope vocabulary/operation existence without credentials. Normally, **verify the token first before disclosing scope details**, and consider omitting required scopes on sensitive routes.

### 15.2. AS outage is not missing token scope

```text
AS /introspect times out
RS has no fresh trusted cache
=> cannot determine whether token active or what scopes it has
=> fail closed (often dependency error)
```

Never record `Scope missing` simply because metadata could not be fetched.

### 15.3. Revoke-to-deny and stale scopes

The AS may revoke a token while the RS is running introspection/cache hits. If an old active response arrives after a revoke event, **deny-wins/fencing** is needed so caches do not re-store the principal. Calling `cache.evict` alone may be insufficient if an in-flight active response writes after eviction.

To verify correctness, track the **revoke-to-deny SLO**: the time from AS revocation commit until all relevant Resource Server paths consistently reject the token, even after late `active:true` responses. A revoked token must not become an HTTP 403 `insufficient_scope` based on a stale principal; the accurate conclusion is that the token is no longer valid for authentication. This metric measures security state, not merely cache eviction counts.

### 15.4. Signs of stale policy

An endpoint just changed its required scope from `orders.write` to `orders.approve`. RS pod A still holds old policy while pod B updated. The same token may get 200 or 403 depending on pod. This is **policy deployment/version skew**, not a token "occasionally losing scope." Coordinate policy rollouts, test contracts, and monitor versions.

## 16. Sender-constrained tokens: proof failure is not insufficient scope

Opaque tokens can be bound via **DPoP (RFC 9449)** or **mTLS certificate-bound access tokens (RFC 8705)**.

### 16.1. DPoP tokens

AS introspection metadata may return `cnf.jkt`:

```json
{
  "active": true,
  "scope": "orders.write",
  "aud": "https://api.orders.example",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

The RS must verify the holder proof of the **current request**: signature, key thumbprint, `htm`/`htu`, `ath`, `iat`/`jti`, and nonce/replay policy. If the token is presented under the DPoP auth scheme, challenge/error handling must follow the **DPoP profile**, rather than forcing every error into `WWW-Authenticate: Bearer`. This lesson uses Bearer tokens as baseline.

**A wrong or missing proof even with sufficient scope** is a token presentation/sender authentication error, **not `insufficient_scope`**.

### 16.2. mTLS-bound tokens

With introspection `cnf["x5t#S256"]`, the RS must check the client certificate authenticated by the TLS layer on **client→RS**. The certificate the RS uses to call AS `/introspect` is not proof of the holder.

A token with `orders.write` yet a mismatched holder certificate must still be rejected; do not tell them to "request another scope."

### 16.3. Replaying the same token cannot elevate scope

An attacker stealing a read-only Bearer token cannot turn it into a write token simply by replaying it repeatedly, unless AS/RS has validation/mapping/cache bugs. What matters is preventing token leakage, downgrades, scope confusion, and acceptance of revoked tokens — never assume `403 insufficient_scope` means "the system is completely secure."

## 17. Multiple Resource Servers and scope vocabulary

A system with Orders and Billing:

| API | Audience | Scope for operation |
| --- | --- | --- |
| Orders GET | `https://api.orders.example` | `orders.read` |
| Orders POST | `https://api.orders.example` | `orders.write` |
| Orders approve | `https://api.orders.example` | `orders.approve` |
| Billing GET | `https://api.billing.example` | `billing.read` |
| Billing refund | `https://api.billing.example` | `billing.refund` |

A token:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.write billing.refund"
}
```

must not be used at Billing when `aud` contains only Orders. **Never return insufficient_scope implying that to use this token at Billing it just needs `billing.refund`**; the token also lacks audience/resource binding.

### 17.1. Scope naming conflicts

If every team defines a generic `write`, a token holding `write` for Orders might be accepted by Billing as refund permission. Use scope names specific enough to distinguish resource/operation or manage a clear scope registry/version. **Scope naming does not replace audience enforcement.**

### 17.2. API gateway returning 403 vs. downstream returning 403

Gateway may require `orders.read` while Orders requires `orders.write`. If a user calls POST with a read-only token:

```text
Gateway:
  may pass if it checks broad authentication only

Orders:
  denies with insufficient_scope
```

If the gateway intercepts upfront and emits a challenge itself, ensure it knows the **real downstream required scope** or omits scope. The gateway must not emit `scope=orders.read` on a POST whose actual operation requires `orders.write`.

### 17.3. Downstream service-to-service scopes

Orders may call Billing with a **separate client-credentials/token-exchange token**. If Billing returns `403 insufficient_scope`, that may be the scope of the **Orders→Billing service token**, not the end-user's original Bearer token. Gateway/Orders must not tell the browser that adding `billing.refund` to the end-user token will fix a service account lacking scope.

### 17.4. Tenant isolation

If the resource URL contains `/tenants/beta` and a tenant Alpha token has `orders.write`, denial is a tenant-policy mismatch. Challenges should avoid revealing that Beta has a specific object or needs a "special scope to read Beta."

## 18. Returning safe and consistent error bodies

Alongside status and `WWW-Authenticate`, the application may return **RFC 9457 Problem Details**.

### 18.1. An illustrative application schema

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
WWW-Authenticate: Bearer error="insufficient_scope"
Cache-Control: no-store

{
  "type": "https://api.orders.example/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE",
  "traceId": "synthetic-trace-42"
}
```

The `type` URI here is only an illustrative error identifier; no live endpoint need exist there. `code` and `traceId` are **application extensions**. Never echo raw `Authorization`, introspection responses, or client secrets in Problem Details.

### 18.2. Should the error description state "requires orders.write"?

Depends on risk/UX:

- For public developer APIs with a published scope catalog, it can be helpful.
- For sensitive internal operations or multi-tenant APIs, exposing full internal permissions can enable enumeration.
- Never source `error_description` from exception stack traces or AS caller auth errors.
- Never disclose record counts or tenant memberships to an unauthorized principal.

RFC 6750 permits error metadata in the header within syntax and privacy constraints. **Disclosing internal details is not mandatory.**

### 18.3. CORS and frontends

On browser SPAs/BFFs, frontends wanting to read `WWW-Authenticate` may need CORS `Access-Control-Expose-Headers: WWW-Authenticate` under an appropriate origins/credentials policy. Never set wildcard CORS and never reflect tokens to untrusted origins just for debugging convenience.

**With a BFF**, the server-side BFF can read the API challenge and display "You do not have permission to perform this action" without exposing raw tokens to the browser. Never push access/refresh tokens into browser logs/storage unnecessarily.

### 18.4. Reverse proxies can alter status/headers

Gateways or WAFs sometimes:

- Turn upstream 403 into 401/200 with error JSON.
- Strip `WWW-Authenticate`.
- Add the wrong Bearer error.
- Convert insufficient scope into a `302` login redirect.

Every alteration can break client semantics. Test **end-to-end on the public path**, not MockMvc at the backend alone.

### 18.5. Do not return HTTP 200 for "business denied"

Wrong:

```http
HTTP/1.1 200 OK

{"success":false,"reason":"INSUFFICIENT_SCOPE"}
```

Client intermediaries/metrics view this as success. If API documentation calls for an authorization error, return HTTP 403 with the proper contract, unless the API explicitly designs another protocol.

### 18.6. Avoid HTML login pages for Bearer APIs

A stateless API accepting Bearer tokens should not redirect clients to an HTML login page when the token lacks scope. A BFF can guide UI navigation via a **separate flow**, while upstream protected resources preserve programmatic status/error semantics.

## 19. Observability and logging: scope denials must be classified separately

Useful metrics:

| Metric | Meaning | Note |
| --- | --- | --- |
| `resource_requests_total` | Inbound API requests by route/method | Do not label raw URL object IDs |
| `oauth_insufficient_scope_total` | Active token missing required scope | Separate from invalid_token |
| `oauth_invalid_token_total` | Token expired/revoked/malformed | Separate from AS outage |
| `oauth_invalid_request_total` | Malformed Bearer transport | By parser classification |
| `oauth_access_denied_domain_total` | Tenant/object/ACL denied | Do not label insufficient scope |
| `oauth_audience_mismatch_total` | Token intended for another resource | Detects token confusion |
| `introspection_active_false_total` | AS confirmed token inactive | Do not count as AS dependency failure |
| `introspection_caller_auth_failure_total` | AS HTTP 401/403 on RS credential | Alert deployment/rotation |
| `introspection_dependency_errors_total` | AS 429/5xx/timeout | SLO, retry/circuit breaker |
| `scope_authority_mapping_error_total` | Metadata→authorities mismatch | When identifiable |
| `oauth_required_scope_policy_version` | Route/scope policy version | Detect deployment skew |
| `oauth_token_revoke_to_deny_latency` | Token revocation correctness | Security SLO |
| `oauth_403_response_without_challenge_total` | 403 missing WWW-Authenticate when needed | API contract monitoring |

### 19.1. High cardinality and token leakage

Never use as metric labels:

```text
access_token=opq_SECRET
authorization_header=Bearer opq_SECRET
user_email=user@example
order_id=ord-123456789
client_secret=secret-value
```

Use allowlisted `resourceAlias`, `routeTemplate`, `method`, `errorCategory`, `issuerAlias`, and safe policy ID. Scope names can form a finite enum yet still need review since custom dynamic scopes can inflate cardinality and reveal internal permissions.

### 19.2. Safe structured logging

```json
{
  "event": "oauth.authorization_denied",
  "route": "POST /api/orders",
  "resourceAlias": "orders",
  "issuerAlias": "as-primary",
  "reason": "INSUFFICIENT_SCOPE",
  "requiredScopeKey": "ORDERS_WRITE",
  "status": 403,
  "traceId": "synthetic-trace-42",
  "token": "REDACTED",
  "introspectionSecret": "REDACTED"
}
```

`requiredScopeKey` is a safe application enum; no need to log every scope the user holds. Especially **never log raw introspection JSON**, as it may contain `sub`, `username`, `client_id`, tenant details, and PII.

### 19.3. Spikes requiring different alerts

- **Spike in 403 insufficient_scope on POST Orders** after deployment: route policy may have changed or BFF is requesting the wrong scope.
- **Simultaneous spike in 401 invalid_token**: token expiration/revocation, clock skew, AS state.
- **Spike in AS caller 401 across all tenants**: secret rotation/integration issue.
- **Spike in AS 503**: dependency outage, causing cache misses to fail closed.
- **Spike in tenant/object 403/404**: domain policy change or attempted IDOR.
- **Gateway returns 401 while backend logs 403**: proxy is normalizing status wrongly.

Never fix any spike by loosening scopes or removing `hasAuthority` checks.

## 20. Rate limits, token spraying, and error oracles

If an unauthenticated attacker can probe:

```text
POST /orders with random T -> "need orders.write"
POST /refund with random T -> "need billing.refund"
```

the system inadvertently reveals route permissions before verifying the token. Scope names are often public in developer portals, yet not every permission/internal route should leak via errors. Policies should balance developer experience and confidentiality.

### 20.1. Disclose required scope only when appropriate

A safe design:

1. Reject malformed credentials.
2. Verify token from AS or valid cache.
3. Verify token matches audience/issuer/tenant context.
4. Scope gate detects missing permission.
5. Return 403/`insufficient_scope` and optional `scope` if disclosure policy allows.

### 20.2. Do not overload the AS due to scope errors

An attacker holding a read-only token can still flood POST requests. Once the token is verified/cached, the RS can deny quickly via scope policy. Do not re-introspect the token on every 403 to "ask the AS again" when the result is already fresh per security policy.

### 20.3. Rate limit attribution

Do not compute quotas purely on client-claimed `X-Tenant-Id`. Use verified principal/tenant when available, alongside anonymous/IP/edge rate limits for unauthenticated traffic; prevent one noisy-neighbor tenant from exhausting AS verification for other tenants.

### 20.4. Scope catalog versioning

If an API abruptly changes scope requirements when older clients cannot yet be issued the new scope by the AS, clients will suffer widespread 403s. Enforce contract/version reviews, deprecation policies, staged rollouts, and monitoring rather than allowing all old tokens by default.

## 21. Scope errors in multi-tenant and conditional-permission systems

A token has `orders.write` yet lacks tenant Beta membership. There are two failure axes:

```text
OAuth scope:
  Allows class of action? yes

Domain entitlement:
  Allows target tenant/object? no
```

Return domain access denied per contract; never emit `scope="tenant-beta-admin"` as if requesting a new OAuth scope would fix it when the AS has no such scope.

### 21.1. Row-level permissions

To read an order:

```sql
SELECT id, tenant_id, owner_id, status
FROM orders
WHERE tenant_id = :verifiedTenantId
  AND id = :orderId;
```

Querying by `id` alone can leak cross-tenant data even when token authentication and scope are both accurate. This is **Broken Object Level Authorization**, not insufficient scope.

### 21.2. Roles from multiple sources

A Spring principal may carry:

```text
SCOPE_orders.read
ROLE_SUPPORT_AGENT
TENANT_alpha
```

Do not infer `ROLE_SUPPORT_AGENT` grants permission to read Beta orders if the role is not scoped. Domain role policies must include a tenant/object dimension and verify provenance.

### 21.3. Sufficient scope yet suspended account

If the AS token still has `active:true` yet tenant/account status is suspended, the service must deny per current policy. Do not report insufficient scope if adding scopes cannot cure suspension. If the AS contract marks suspended accounts as `active:false`, then the token-validation denial can be `invalid_token`. Classify by the actual source of state.

## 22. Negative tests in Spring Security

A common mistake: unit tests invoke the controller with a mock principal holding `SCOPE_orders.write` and pass, while real AS integration fails to map `scope` into authorities.

Test all of:

- **MockMvc/WebTestClient** authorization gates.
- **HTTP contract** between RS and mock AS introspection endpoint.
- **Principal authority mapping** from real responses.
- **Expected audience/issuer/tenant validation**.
- **Bearer challenge/status** through the gateway.
- **Revocation/caching** and failure paths.

### 22.1. Spring MockMvc with mock opaque tokens

Spring Security Test provides authentication construction for opaque tokens via the `opaqueToken()` request post-processor to test route policies.

Example (imports/test fixtures must match your version):

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readOnlyTokenCannotPostOrder() throws Exception {
    mockMvc.perform(
        post("/api/orders")
            .with(opaqueToken()
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                ))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"itemId\":\"item-7\"}")
    )
    .andExpect(status().isForbidden());
}
```

**Note:** the `opaqueToken()` mock creates an Authentication for tests and may **skip HTTP introspection**. This test verifies **route policy**, yet **does not prove** the RS calls the AS properly, AS `active:false` is rejected, secrets are valid, or scope mapping from actual JSON works. Separate HTTP integration tests are required.

### 22.2. Testing HTTP 403 and Bearer challenge

```java
// Conceptual assertion in integration test:
// expect HTTP 403
// expect WWW-Authenticate contains error="insufficient_scope"
// optionally expect scope="orders.write" IF configured by app
// ensure no raw Bearer token in response or logs
```

Do not assert `scope="orders.write"` if the handler/framework contract does not configure that header, since RFC 6750 allows omitting scope.

### 22.3. Scope mapping unit test

```text
Input:
  {"active":true,"scope":"orders.read"}

Expected:
  Authentication has SCOPE_orders.read
  Authentication does NOT have SCOPE_orders.write
  POST /api/orders -> 403
```

### 22.4. AS introspection contract test

Mock AS requires:

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <ORDERS_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
```

Verify HTTP method, content type, form-encoding, Basic caller authentication, and TLS/trust settings in an appropriate test environment. An AS response of `active:true` + `scope=orders.read` must map the exact authorities; `active:false` must never enter route scope policy as a valid token.

### 22.5. Mocking isolates bugs but does not replace end-to-end

A MockMvc `opaqueToken().authorities("SCOPE_orders.write")` test will pass a route even if the production AS never issues that scope. At least one end-to-end staging test must verify AS issuance/introspection, Spring mapping, and scope denial after deployment.

## 23. Error semantics test matrix: Insufficient Scope

| ID | Scenario | Expected result |
| --- | --- | --- |
| 01 | Missing Authorization header | `401` and appropriate Bearer challenge |
| 02 | Active Bearer token + `orders.read` calling GET Orders | Passes scope gate |
| 03 | Active Bearer token + `orders.read` calling POST Orders | **403 insufficient_scope** |
| 04 | Active Bearer token + `orders.write` calling POST Orders | Passes scope gate if other checks pass |
| 05 | AS returns `active:false` | 401 invalid_token, not 403 scope |
| 06 | Revoked token yet old metadata had `orders.write` | Do not use old scope to allow |
| 07 | Token past `exp` yet still carrying scope | Invalid token |
| 08 | Token wrong issuer | Reject as invalid for RS |
| 09 | Token wrong audience despite having `orders.write` | Reject audience, not merely 403 scope |
| 10 | Token right audience yet empty scope | 403 if route requires scope |
| 11 | RFC 7662 missing `scope` | Do not grant wildcard automatically |
| 12 | RFC 7662 returns `scope:null` | Strict contract handling, no authority escalation |
| 13 | RFC 7662 `scope` wrong array type off-contract | Reject/strict adapter |
| 14 | RFC 7662 `scope` contains duplicate tokens | Grant no new permissions |
| 15 | `orders.readall` on route requiring `orders.read` | Exact-match deny |
| 16 | `Orders.Read` on route requiring `orders.read` | Case-sensitive deny |
| 17 | `orders.write` scope mapped into `ROLE_ADMIN` | Security mapping test blocks |
| 18 | `hasRole("orders.write")` instead of `hasAuthority` | Mapping test detects |
| 19 | `SCOPE_orders.read` yet POST requires `SCOPE_orders.write` | 403 |
| 20 | Route missing anyRequest denyAll | Test ensures new endpoint is not public |
| 21 | Endpoint policy AND of two scopes, token lacks one | 403 |
| 22 | Endpoint policy OR of two scopes, token holds one | Allowed by scope policy |
| 23 | OR policy emitted in scope challenge as if AND | API contract review blocks confusion |
| 24 | Undefined scope hierarchy `orders.admin` | Does not auto-match `orders.read` |
| 25 | Custom introspector throws BadOpaqueTokenException for missing scope | Test detects semantically wrong 401 |
| 26 | Custom introspector forgets to map scopes to authorities | Test detects RS mapping bug |
| 27 | Default opaque mapping `orders.read` | `SCOPE_orders.read` |
| 28 | Custom mapping adds `SCOPE_orders.write` when AS issued read only | Fails privilege escalation test |
| 29 | AS returns HTTP 200 + `active:"true"` | Invalid response, no principal |
| 30 | AS returns HTTP 200 missing `active` | Invalid response, no principal |
| 31 | AS HTTP 401 due to wrong caller Basic secret | Fail closed; do not report insufficient_scope |
| 32 | AS HTTP 403 caller not allowed to introspect | Integration failure, no principal |
| 33 | AS HTTP 429 | Bounded retry/dependency handling, not scope denial |
| 34 | AS HTTP 503/timeout | Fail closed, do not fabricate scope metadata |
| 35 | TLS AS certificate mismatch | Do not retry trust error/fail open |
| 36 | Malformed Client Bearer header | Reject per Bearer input policy |
| 37 | Client sends token via header and query simultaneously | `invalid_request` / reject |
| 38 | Client sends Bearer token in URL query | Reject according to transport policy |
| 39 | Unauthenticated client yet API exposes required admin scope | Sensitive disclosure test |
| 40 | Active token missing scope, HTTP 401 response | Regression test detects |
| 41 | Active token missing scope, HTTP 200 error JSON response | Regression test detects |
| 42 | 403 returns `error="invalid_scope"` | Wrong protected-resource semantics |
| 43 | 403 returns `error="insufficient_scope"` | Correct Bearer error when scope is truly missing |
| 44 | `scope` header absent | Still valid per RFC 6750 |
| 45 | `scope` header contains only required safe scopes | Matches disclosure policy |
| 46 | `scope` header exposes dynamic internal permissions | Security review blocks |
| 47 | `scope` header in OR policy misleads callers | Omit or document clearly |
| 48 | WWW-Authenticate stripped by gateway | End-to-end test detects |
| 49 | Gateway converts backend 403 into login 302 | API contract regression |
| 50 | Gateway converts 403 into 401 | Client handling regression |
| 51 | Browser cannot read challenge due to CORS | Expose headers per trusted CORS policy |
| 52 | Problem Details body contains raw token | Redaction test blocks |
| 53 | Problem Details body contains RS Basic secret | Redaction test blocks |
| 54 | Body omits `scope` yet standard 403 | Client still handles properly |
| 55 | AS issuance request scope disallowed | AS `invalid_scope`/policy error, not RS insufficient_scope |
| 56 | Client refreshes RT and token stays read-only | Does not auto-loop infinitely |
| 57 | Client requests expanded scope via consent flow | AS decides new grant |
| 58 | Client injects `orders.write` into opaque token string | Invalid token |
| 59 | Client credentials grant lacks write permission | Does not self-elevate scope |
| 60 | Downstream token exchange lacks Billing scope | Handled by downstream policy only |
| 61 | Downstream 403 uses different service credential | Do not blindly copy challenge to browser |
| 62 | Tenant Alpha token with sufficient scope calls Beta object | Domain/tenant deny, do not call insufficient_scope when scope suffices |
| 63 | Token with sufficient scope yet does not own order | Domain 403/404 |
| 64 | Token with sufficient scope yet account suspended | Domain/AS state deny per contract |
| 65 | Token with sufficient scope yet ABAC location/time denies | Business authorization deny |
| 66 | Token with sufficient scope yet missing DPoP proof | Sender-auth failure |
| 67 | DPoP proof wrong `ath` | Sender-auth failure |
| 68 | DPoP proof `jti` replay | Sender-auth failure |
| 69 | mTLS-bound token wrong certificate | Sender-auth failure |
| 70 | mTLS-bound token read-only scope | Scope 403 if holder valid and write requested |
| 71 | Cache key by `sub` only causes scope bleed | Cache isolation test blocks |
| 72 | Cache key does not isolate issuer/resource | Cross-resource test blocks |
| 73 | Cached read token calls POST | Must not auto-ALLOW from cache hit |
| 74 | Cached token revoked yet has write scope | Deny marker wins |
| 75 | Late active response after revoke event | Must not re-cache ALLOW |
| 76 | Positive cache TTL exceeds `exp` | Cap TTL |
| 77 | Cache sliding TTL on every hit | Test blocks indefinite staleness |
| 78 | AS error negative-cached as inactive token | Test detects dependency bug |
| 79 | AS scope metadata differs across replicas | Consistency contract/test |
| 80 | Deployment scope policy skew between pod A/B | Policy-version monitoring |
| 81 | MockMvc `opaqueToken()` test passes while AS mapping is broken | Add HTTP integration test |
| 82 | MockMvc read-only POST denies 403 | Route scope gate verified |
| 83 | WebTestClient read-only POST denies 403 | Reactive gate verified |
| 84 | Custom Spring exception handler drops Bearer header | Handler contract regression |
| 85 | Default handler challenge omits `scope` | Not treated as RFC violation |
| 86 | AccessDenied handler attaches insufficient_scope to all domain ACLs | Semantics review/test |
| 87 | Scope mismatch metric spikes after deploy | Distinguish policy vs. AS outage |
| 88 | AS 401 caller credential spikes after secret rotation | Do not treat client AT as invalid |
| 89 | Metric labels contain raw Bearer token | Security test blocks |
| 90 | Metric labels contain unbounded dynamic scope | Cardinality policy |
| 91 | Error logs contain full introspection JSON PII | Redaction test blocks |
| 92 | Invalid token spraying causes heavy AS requests | Edge rate limit/bulkhead |
| 93 | Cache miss on every 403 creates introspection storm | Reuse fresh metadata, no scope retry |
| 94 | Browser auto-retries POST infinitely on 403 | Client loop test blocks |
| 95 | BFF exposes raw security response to frontend | Sanitize according to UX policy |
| 96 | 403 contains another tenant ID | Enumeration/privacy regression |
| 97 | HTTP 403 wrongly cached by shared intermediary | Response cache-policy test |
| 98 | HTTP status 503 from AS outage converted into 403 | Dependency observability regression |
| 99 | Resource server returns Bearer challenge for DPoP-only profile | Token-type/profile test |
| 100 | End-to-end active token missing scope | Stable 403, zero business side effects |

**Run tests using synthetic tokens, test credentials, and authorized mock/staging ASs**; never place production client secrets in fixtures, and never paste raw access tokens into public online inspection tools. Negative tests matter more than merely checking "valid-scoped token returns 200."

## 24. Practical exercise: building an Orders API that handles insufficient scope properly

Goal: a client holding an `orders.read`-only token cannot create an order and receives **403 insufficient_scope**, while revoked/expired tokens are handled as **invalid tokens**.

### Step 1 — Define OAuth policy

```text
Resource:
    https://api.orders.example

GET /api/orders:
    orders.read

POST /api/orders:
    orders.write

POST /api/orders/{id}/approve:
    orders.approve AND orders.read
```

Document the scope catalog and API contract without assuming automatic hierarchies.

### Step 2 — Mock RFC 7662 AS

For test token `T_READ`:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

For `T_WRITE`:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

For `T_REVOKED`:

```json
{"active": false}
```

**Set the test clock to match the `exp` fixture**: if the test run time has passed `exp`, the token should not be treated as valid.

### Step 3 — Configure Spring Resource Server

Configure trusted AS URI, RS caller credentials, and `OpaqueTokenIntrospector` for your exact version. Route/method authorization uses `hasAuthority("SCOPE_orders.read")` or `hasAuthority("SCOPE_orders.write")`.

### Step 4 — Test GET with read-only token

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer T_READ
```

Expected: passes scope gate, then domain policy decides the result. If valid mock domain data exists, 200.

### Step 5 — Test POST with read-only token

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer T_READ
Content-Type: application/json

{"itemId":"item-7"}
```

Expected: 403, Bearer error `insufficient_scope` if handler/profile supports and is configured; **no order is created**. `scope` header is optional, not mandatory.

### Step 6 — Test write token

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer T_WRITE
Content-Type: application/json

{"itemId":"item-7"}
```

Expected: passes scope gate; domain validation and business logic decide appropriate 2xx/4xx.

### Step 7 — Test revoked token

```text
AS returns active:false for T_REVOKED
```

Expected: 401 `invalid_token` per Bearer contract, does not invoke create-order controller, does not return `insufficient_scope`.

### Step 8 — Test wrong audience

AS returns `active:true`, `scope=orders.write`, yet `aud=Billing`. Expected: token rejected before scope is treated as permission at Orders.

### Step 9 — Test object policy

Token `T_WRITE` has the right scope yet user cannot write another tenant's order. Expected: domain access denied, zero side effects. Choose 403/404 per privacy contract.

### Step 10 — Test AS outage

Mock AS times out and no fresh valid cache exists. Expected: fail closed; dependency error info does not become `insufficient_scope` and creates no order.

### Step 11 — Test frontend/BFF

Client receives 403 insufficient_scope. Instead of infinite refresh/retry, show "You have not been granted permission to create orders," or redirect to an AS/consent-supported authorization flow. Never send access tokens to frontend logs.

### Step 12 — Test public gateway path

Ensure the gateway does not convert 403 into 401/302, drop challenges, or add wrong scopes. Test CORS exposed headers when browser clients need to read them.

### Step 13 — Test observability

Compare `invalid_token`, `insufficient_scope`, domain-denied, and AS dependency error metrics. Verify logs/traces contain no raw tokens, RS Basic secrets, or full introspection metadata.

### Step 14 — Test cache and revocation

Populate a fresh cache entry for `T_WRITE`, have AS revoke T, send a trusted revoke event, and verify the RS denies even while write scope remains in the old cache. Verify late active responses do not resurrect the token.

## 25. Runbook: why is the API returning 403 insufficient_scope?

When the product sees a sharp spike in 403s:

1. **Identify the 403 source:** gateway, RS AuthorizationManager, method security, domain service, or downstream?
2. **Check `WWW-Authenticate`:** is `error="insufficient_scope"` genuinely present?
3. **Check token validation:** `active:true`, issuer/audience/expiration valid? Do not read raw tokens in logs.
4. **Compare verified scopes against route required scopes** in a test environment or authorized trace.
5. **Check Spring authorities:** did `orders.write` map to `SCOPE_orders.write`?
6. **Check `hasAuthority`/`hasRole`:** were `SCOPE_` and `ROLE_` confused?
7. **Check route method matching:** was POST accidentally configured to require GET scopes, or caught by a catch-all deny?
8. **Check policy rollout:** do pods/regions share the same policy version and scope catalog?
9. **Check AS token issuance:** which scopes is the client requesting; is the AS granting them?
10. **Check BFF/client:** is it refreshing an old token and repeatedly receiving read-only scopes?
11. **Check audience/resource:** is the client using a Billing token at Orders?
12. **Check domain ACL:** if scope suffices, 403 may be due to owner/tenant, not insufficient_scope.
13. **Check token caches:** stale mapping or wrong issuer context?
14. **Check AS caller credentials:** if AS is returning 401, the issue is not the user's scope.
15. **Check gateway response transforms:** were status/headers normalized wrongly?
16. **Fix at the right owner:** client consent/registration, AS scope mapping, RS policy, handler, or domain entitlements.
17. **Add regression tests** for the fixed bug, ensuring no accidental fail-open.
18. **Never temporarily remove `hasAuthority`** just to lower the 403 rate.

### 25.1. Client says "I already logged in"

A successful login or `active:true` token does not guarantee the token holds every permission. Inspect the scopes **of the presented token** and the AS grant; the user may be logged in while the app was never granted `orders.write`.

### 25.2. Some pods return 200, some pods return 403

Likely policy version skew, cache contamination, or differing filter chains. Gather safe policy-version/route/issuer metrics and verify deployments. Never route tokens to "more lenient" pods to dodge policy.

### 25.3. GET succeeds yet POST gets 403

This can be completely right: `orders.read` and `orders.write` are distinct permissions. Inspect route mappings and business scope design before changing anything.

### 25.4. 403 after secret rotation

If the RS loses introspection rights because a Basic secret rolled out unevenly, **AS caller authentication** errors typically occur; do not map everything as missing scope. Check AS 401/403, secrets manager, and deployment epoch.

### 25.5. 403 after switching tenant

If a token scoped to Alpha targets Beta, domain authorization must deny even when scopes match. Requesting `orders.read` again will not resolve it; proper tenant membership/grant per AS/domain policy may be needed.

### 25.6. 403 from method security

If the HTTP route passes `orders.read` yet the service method additionally requires `orders.approve`, a 403 from the method interceptor is valid. Trace policy IDs and distinguish required OAuth scopes from domain roles so challenges are not misleading.

### 25.7. Token scopes "changed" yet cache has not updated

If the AS allows dynamic scopes within the same token lifetime per an extension contract, freshness-bounded revalidation/invalidation is required. If the AS uses immutable token scopes, the client must obtain a new token; clearing caches will not make the AS expand permissions on its own.

### 25.8. Frontend login loop

If the frontend treats every 403 as "session expired" and refreshes/re-authenticates immediately, users can get trapped in an infinite loop. Client handling must separate `401 invalid_token`, `403 insufficient_scope`, `403 business-denied`, and `503 dependency-unavailable`.

## 26. Sample API error contract for engineering teams

| HTTP status | `WWW-Authenticate` | Client action | Owner |
| --- | --- | --- | --- |
| 401 missing credentials | Bearer challenge (error may be absent) | Attach authorized token/login flow | Client/API |
| 401 `invalid_token` | Bearer error `invalid_token` | Refresh/re-auth if policy permits | Client/AS |
| 400 `invalid_request` | Bearer error `invalid_request` if applicable | Fix token transport/request | Client |
| **403 `insufficient_scope`** | Bearer error `insufficient_scope`, optional `scope` | Show insufficient permission or appropriate consent flow; do not auto-retry same token | Client/AS/policy |
| 403/404 domain deny | May omit insufficient_scope | Check membership/owner/object entitlements; do not self-escalate OAuth scopes | Domain |
| 401/403 at AS introspection | Do not proxy raw AS headers to user | Fix caller credentials/permissions; fail closed | Platform/AS |
| 429 from AS | Dependency/rate-limit policy | Bounded retry/backoff at RS, no scope escalation | Platform |
| 503 AS unavailable | Dependency error per API contract | Backoff/temporary UX, no auto login loop | Platform |

**Never guess Bearer error codes from HTTP status alone.** Attach `insufficient_scope` only when the principal is validly authenticated and the real cause belongs to OAuth scope policy.

## 27. Production checklist

1. Separate **token validation** from **OAuth scope authorization**.
2. AS `active:false` must never be interpreted as insufficient scope.
3. AS caller HTTP 401 is not user `invalid_token`.
4. Valid `active:true` token lacking operation scope → 403 per RFC 6750.
5. Challenge contains `error="insufficient_scope"` when matching Bearer error semantics.
6. `scope` in the challenge is **optional**, not mandatory.
7. If `scope` is present, use canonical OAuth scope names, not the `SCOPE_` Spring prefix.
8. Do not expose scope/tenant/internal role details beyond disclosure policy.
9. `invalid_scope` at AS differs from `insufficient_scope` at RS.
10. Do not return 401 simply because an active token lacks scope.
11. Do not return 403 insufficient_scope when the AS has not verified the token.
12. Never turn AS timeout/503 into a principal or default scopes.
13. Maintain explicit HTTP error mapping for dependency failures.
14. Do not retry `active:false`/scope denied once policy has concluded.
15. Do not refresh tokens expecting scopes to expand automatically.
16. Incremental authorization must go through AS/consent/client-registration policy.
17. Do not auto-retry business POSTs infinitely after 403.
18. Use exact-match scope tokens, not substring/prefix matching.
19. Scopes are case-sensitive unless the AS–RS contract specifies otherwise.
20. Govern AND/OR policies without making `scope` challenges misleading.
21. Scope hierarchy exists only under an explicit policy.
22. `SCOPE_` Spring authority differs from raw OAuth scope strings.
23. Do not use `hasRole` instead of `hasAuthority` when intending scopes.
24. Custom introspectors must never inject admin/write scopes.
25. Custom introspectors must not throw token-invalid exceptions for missing permissions.
26. Configure default/custom access denied handlers matching the Bearer profile.
27. Test `WWW-Authenticate` headers through the public gateway.
28. Test response bodies leak no tokens/secrets/PII.
29. Stateless Bearer APIs maintain separate CSRF policies from cookie/session apps.
30. Route/method policies and method-level policies do not conflict.
31. Token audience matches the resource before applying scopes.
32. Tenant/object/ACL authorization is never replaced by scope gates.
33. Never accept a tenant A token for tenant B data.
34. DPoP/mTLS proof failures are not treated as insufficient scope.
35. Cached principals/metadata are scoped by issuer/resource/caller/context.
36. Positive cache TTL does not exceed `exp` when present.
37. Revocation/deny markers beat cached authorities.
38. Never use stale AS responses to resurrect revoked tokens.
39. Clients handle 401/403/503 by cause and API contract.
40. BFF never leaks raw Bearer tokens into browser logs.
41. Gateway never unexpectedly turns 403 into 302/200.
42. CORS exposes WWW-Authenticate when needed and only to trusted origins.
43. Metrics separate scope denials, invalid tokens, object denials, and AS outages.
44. Never metric-label raw tokens, emails, order IDs, or unbounded dynamic scopes.
45. Alert when policy-version skew causes differing 403s across replicas.
46. Use synthetic tokens/credentials in tests.
47. MockMvc/WebTestClient verify authority gates.
48. Mock AS HTTP integration tests verify RFC 7662 response mapping.
49. End-to-end tests cover 403 scope, 401 revoke, 403/404 domain, and 503 outage.
50. Test negative cases and zero side effects when scope is missing.
51. Test custom AccessDeniedHandlers do not break RFC 6750 challenges.
52. Test header disclosure policies and Problem Details if used.
53. Test clients do not auto-loop on insufficient_scope.
54. Test AS `invalid_scope` in the issuance flow separately.
55. Review exact Spring Security/AS version behavior before release.
56. Maintain runbooks to investigate 403s using safe traces.
57. Never temporarily add `permitAll`/disable scope checks to mitigate incidents.
58. Never copy challenges from downstream services with different identities/tokens.
59. Never treat a cache hit as authorization for every route.
60. Document required scopes per operation and possible errors in API docs.

**Conclusion:** **"Insufficient Scope"** is an **authorization error of a validly verified access token**. Per **RFC 6750**, the Resource Server normally responds **HTTP 403** with Bearer error **`insufficient_scope`**, optionally including the required `scope` if disclosure policy permits. **Never confuse** this error with `invalid_token` on expired/revoked tokens, `invalid_scope` at the AS during token issuance, RS caller credential failures during introspection, or domain/tenant/object access denials. For opaque access tokens, the RS reads `scope` from a **trusted RFC 7662 introspection response**, maps it to Spring `SCOPE_*` authorities, and enforces accurate route/method/domain policies. The client may request extra permissions through the AS when permitted, yet **retrying/refreshing the same token will not turn read-only into write**. A sound system does not just return the right status: it **leaks no secrets, causes no business side effects, never skips audience/revocation, and never fails open** when dependencies fail.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scope syntax, authorization/token endpoint errors `invalid_scope`, client authorization.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer challenges, `invalid_request`, `invalid_token`, **`insufficient_scope`**, HTTP status guidance.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, space-delimited `scope`, `aud`, `exp`, protected introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token invalidation/revocation semantics.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8693 — OAuth 2.0 Token Exchange:** audience- and scope-constrained downstream tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof/nonce/replay constraints and token presentation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security guidance and token misuse prevention.
- **RFC 9110 — HTTP Semantics:** HTTP 401/403 and `WWW-Authenticate` semantics.
- **RFC 9457 — Problem Details for HTTP APIs:** standard Problem Details representation, optional for an API's error body.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector`, scope-to-authority mapping.
- **Spring Security Reference — Servlet OAuth 2.0 Resource Server:** bearer authentication entry point and access denied behavior.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`, `SecurityWebFilterChain`.
- **Spring Security API — BearerTokenAccessDeniedHandler:** Bearer access denied response semantics.
- **Spring Security Test Reference — MockMvc / WebTestClient / opaqueToken():** scope-authorization tests, not a replacement for HTTP introspection contract tests.
- **OWASP API Security Top 10:** Broken Object Level Authorization (BOLA) and broken authentication.
- **OWASP Logging Cheat Sheet:** never recording raw access tokens, secrets, and PII metadata in logs/tracing.
- **OWASP Secrets Management Cheat Sheet:** AS introspection caller secret lifecycle and rotation.
