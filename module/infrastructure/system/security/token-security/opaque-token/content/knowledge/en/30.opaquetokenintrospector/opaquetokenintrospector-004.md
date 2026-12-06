# Sending Introspection Requests

A **Spring Boot Resource Server** receives a request:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_8gKs2...EXAMPLE_ACCESS_TOKEN...
```

If the access token is an **opaque token**, the Resource Server (RS) usually **does not decode it itself or verify the signature itself** from the token string. Instead, it calls the **OAuth 2.0 Token Introspection endpoint** of the Authorization Server (AS) to ask for the token's status and metadata. In Spring Security, the abstraction responsible for this is **`OpaqueTokenIntrospector`**.

The lesson **“Sending Introspection Requests”** belongs to the **OpaqueTokenIntrospector** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. This lesson goes into depth on the **HTTP request from the RS to the AS** itself: when the request is created, where the endpoint is chosen from, the POST method, the `application/x-www-form-urlencoded` data type, the `token` and `token_type_hint` parameters, caller authentication, TLS, timeouts, errors, logging security, caching, and required tests.

The context is **OAuth 2.0 opaque access tokens**, distinguishing them from JWTs, verifying tokens via **RFC 7662**, along with requirements for managing scope, audience, expiration, revocation, caching, and fault tolerance. The Spring Boot examples target **Spring Boot 3.x / Spring Security 6.x** in the lambda DSL style. When using a newer version, you need to check the API and HTTP client of the actual version; this lesson does not assume every implementation has the same class or transport customization approach.

> **Principle:** An introspection request carries **two different groups of security information**: (1) the access token string that the RS receives from the client, and (2) the credential that the RS itself uses to authenticate with the AS. **Both** must be protected. A successful HTTP request does not by itself prove the token is active; the RS can only grant access after receiving and validating a trusted result along with audience, scope, and domain authorization.

## 1. Why Is an Introspection Request Needed?

An opaque access token is usually a **reference or a value without a claims format that can be self-interpreted at the RS**. For example:

```text
opq_f9G0mY3...random-looking-token...
```

Looking at this string, the RS cannot reliably deduce on its own:

- Which AS issued the token?
- Does the token exist and is it still `active`?
- Has the token expired or been revoked?
- Which audience does the token have?
- Which scope does the token have?
- Which subject/client is the token associated with?
- Is there a sender constraint such as DPoP/mTLS?
- Are permissions on the order, tenant, and specific object still valid?

Some information is provided by the AS via introspection; **domain object permissions** are still checked by the RS using its own policy.

### 1.1. Comparison with JWT Access Tokens

| Attribute | Opaque access token + introspection | Locally verified JWT access token |
| --- | --- | --- |
| Token format RS needs to read | Opaque string sent to the AS | JWT with header/payload/signature |
| Primary verification mechanism | AS returns status and metadata | Verify signature, issuer, audience, time, and policy |
| Request to AS for each new token | Usually yes when there is no valid cache | Not required to verify if keys are already available |
| Early revocation | AS can report `active:false` when RS introspects again | Offline signature verification alone does not automatically know revocation |
| Availability risk | AS is a dependency on cache miss | JWKS/key rotation or policy state may still be a dependency |
| Token exposure risk | Exposed Bearer opaque token can still be replayed | Exposed Bearer JWT can still be replayed |
| Audience/scope/object policy | Still must be checked | Still must be checked |

Do not pass an opaque token into a JWT decoder just to “avoid calling the AS”. If the AS issues access tokens under the opaque profile, **the RS must use the authoritative verification source designed by the architecture**.

## 2. Two Different HTTP Requests, Two Different Principals

The flow has two directions:

```text
REQUEST A: Client -> Resource Server
GET https://api.orders.example/api/orders/ord-123
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_T>

REQUEST B: Resource Server -> Authorization Server
POST https://auth.example/oauth2/introspect
Authorization: Basic <RS_INTROSPECTION_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN_T>
```

**Request A** is sent by the client/BFF to access Orders. **Request B** is created by the RS itself to ask the AS about T.

### 2.1. Distinguishing Credentials

| Data | Who owns it? | Meaning |
| --- | --- | --- |
| `Authorization: Bearer T` in Request A | OAuth client/BFF/token holder | Credential used to call the API |
| `token=T` in Request B body | Forwarded by RS to AS | Token to be introspected by the AS |
| `Authorization: Basic ...` in Request B | RS, not the browser client | RS authenticates itself with the AS |
| `client_id` in token metadata | OAuth client that was issued the token | Does not by default equal the introspection caller |
| `scope`/`aud` in metadata | AS | Permission/context information that the RS needs to check |

**Do not use Bearer token T as the RS's Basic password**, and do not return the RS's introspection credential to the client for the client to call the AS itself.

### 2.2. End-to-End Diagram

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client / BFF
    participant F as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant D as Orders Domain Service

    CL->>F: GET /api/orders/ord-123<br/>Authorization: Bearer T
    F->>F: Trích xuất T từ request
    F->>I: introspect(T)
    I->>AS: HTTPS POST /introspect<br/>Basic RS identity; body token=T
    AS->>AS: Authenticate + authorize introspection caller
    AS->>AS: Tra token/grant/revocation state
    AS-->>I: HTTP 200 + JSON active, aud, scope, exp...
    I->>I: Xác minh active và metadata profile
    I-->>F: OAuth2AuthenticatedPrincipal hoặc lỗi
    F->>F: Authentication + GrantedAuthority
    F->>D: Principal đã xác minh
    D->>D: Kiểm tra owner/tenant/ACL
    D-->>CL: 200 hoặc từ chối
```

Here `OpaqueTokenIntrospector` is only **Spring Security's abstraction point**. An implementation may use different HTTP clients, timeouts, certificates/mTLS, and caches; you need to know the execution path of the real application.

## 3. How Does RFC 7662 Define the Introspection Request?

**RFC 7662 — OAuth 2.0 Token Introspection** defines an endpoint for a protected resource to query the AS about the state and metadata of a token.

Standard request specification:

| Component | Requirement |
| --- | --- |
| **HTTP method** | `POST` |
| **Endpoint** | Introspection URL provided by the AS and trusted by the RS |
| **Content-Type** | `application/x-www-form-urlencoded` |
| **Body `token`** | **Required**, contains the token to introspect |
| **Body `token_type_hint`** | Optional, hints at the token type |
| **Client authentication** | Per AS policy; the endpoint must be protected and the caller authorized |
| **Transport** | TLS and verification of the correct AS endpoint |
| **Successful response** | JSON object containing `active` |
| **Caching** | Must consider freshness, expiration, and revocation |

### 3.1. Example of a Valid HTTP Request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <BASE64_OF_RS_CLIENT_AUTH>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

**This is a conceptual example:** The Basic value and token are placeholders, not real runtime credentials.

### 3.2. `token_type_hint` Is Optional

RFC 7662 allows:

```text
token_type_hint=access_token
token_type_hint=refresh_token
```

The hint helps the AS optimize lookup, but:

- **It is not required** to be present in every request.
- The AS must not rely on the hint as proof that the token is of the right type.
- An AS may look up the token by other means if the hint is wrong or unsupported.
- The RS must still use policy to determine that **this is an access token used for the resource**, and must not accept a refresh token as an access token.
- Do not automatically assume Spring's default implementation always sends `token_type_hint`; check the HTTP contract if your AS requires this extension.

A common configuration only needs the **`token` form parameter**.

## 4. The Request Must Use Standard Form Encoding

`application/x-www-form-urlencoded` is the format for transmitting **name/value pairs in the body**, not JSON and not URL query parameters.

Correct:

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_TOKEN
```

Incorrect under the default RFC 7662 protocol:

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/json

{"token": "opq_EXAMPLE_TOKEN"}
```

A custom AS may support JSON, but that is an **extended contract**, not the default wire format per RFC.

### 4.1. Must URL-Encode the Token Properly

An opaque token may contain characters that need to be encoded when placed in a form body:

```text
Original token (ví dụ giả):
  opq+section/2=abc&more

Form-encoded token parameter:
  token=opq%2Bsection%2F2%3Dabc%26more
```

If direct string concatenation is used:

```javascript
// PHẢN VÍ DỤ: không dùng cho raw opaque token.
const formBody = "token=" + token;
```

then the `&` character may be interpreted as starting a new parameter, `+` may be decoded as a space, and the token sent to the AS becomes corrupted. Use the **HTTP form encoder of your framework/library**, and do not concatenate the body manually.

### 4.2. Do Not Send the Token in the URL

Incorrect:

```http
GET /oauth2/introspect?token=opq_SECRET HTTP/1.1
Host: auth.example
```

URLs may be recorded in web server access logs, reverse proxies, browser history, monitoring, and telemetry. RFC 7662 uses a **POST form body**. However, the POST body must still be **redacted in HTTP logging and APM**; POST does not automatically protect the token from debug logs.

### 4.3. Same `Authorization` Name, Different Schemes

Two layers:

```text
Inbound:
  Authorization: Bearer <ACCESS_TOKEN>

Outbound introspection:
  Authorization: Basic <RS_CALLER_CREDENTIAL>
```

Do not forward the Authorization header from the client request to the AS and expect it to replace RS client authentication. Some systems use mTLS or private-key JWT instead of Basic; in those cases caller authentication is still the **RS's own responsibility**.

## 5. HTTP Basic Caller Authentication

With common configuration, Spring Boot Resource Server uses:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
```

The `client-id` and `client-secret` values are **RS → AS** credentials, different from token client metadata.

### 5.1. Why Does the AS Require Credentials?

The AS needs to verify:

1. Who the introspection caller is.
2. Whether the caller is allowed to query tokens of this type/resource/issuer.
3. Which metadata the caller is allowed to receive.
4. Which rate limit/audit applies to that caller.

An RS with valid credentials that **lacks introspection permission for tokens outside its resource** may be rejected per AS policy.

### 5.2. Base64 in Basic Is Not Security Encryption

```text
HTTP Basic header:
  Authorization: Basic <base64-representation>

Transport security:
  HTTPS with valid certificate and hostname
```

`Basic` uses encoding, which does not keep secrets confidential if the channel is unprotected. The AS endpoint should use HTTPS, verify the TLS certificate and hostname; **do not disable TLS verification to “fix” environment errors**.

### 5.3. Other Methods

| Caller authentication | Characteristics | Things to watch out for |
| --- | --- | --- |
| `client_secret_basic` | Client secret via Basic header | Usually corresponds to basic Boot config |
| `client_secret_post` | Secret in form body | Only use if the AS supports/requires it |
| `private_key_jwt` | JWT assertion signed by RS's own key | Requires key rotation, correct algorithm/audience |
| mTLS | RS proves certificate private key via TLS | Requires TLS client config and cert lifecycle |
| Workload identity/extension | System-specific mechanism | Needs an explicit contract, do not assume RFC default |

If the AS requires mTLS or private-key JWT, **the three `opaquetoken` properties may not be enough**; a custom HTTP client/introspector compatible with the profile is needed. Not every auth method is supported by Spring Security opaque-token auto-config simply by changing a single property.

### 5.4. Do Not Share Credentials Between RSs Unnecessarily

```text
orders-resource-server -> AS introspection for Orders
billing-resource-server -> AS introspection for Billing
```

Separating caller ID/secret limits the blast radius when one service is compromised and helps the AS audit per RS. Do not use AS administrator credentials just to call introspection.

## 6. Configuring the HTTP Request in Spring Boot Resource Server

Example Maven dependency:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

Example `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
```

Key points:

- `introspection-uri` specifies a **registered endpoint**, not taken from a URL declared by the client itself.
- `client-id` is the **Resource Server's identity when calling the AS**.
- `client-secret` must come from environment/secret manager, not hardcoded in Git.
- The starter helps Spring Security integrate a Bearer Resource Server, but does not replace the AS and does not manage the AS's token state itself.
- If the application declares a custom `OpaqueTokenIntrospector` bean itself, verify that the bean actually uses appropriate config/HTTP client.

### 6.1. Minimal SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ là ví dụ API stateless không dùng cookie auth;
            // với BFF/cookie phải đánh giá CSRF riêng.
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
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

Spring Security performs token extraction/authentication in the filter chain, then calls `OpaqueTokenIntrospector` to verify the token. **There is no need to write a Controller that calls introspection manually for each request**.

### 6.2. These Properties Do Not Fully Configure Audience

Even when the AS returns `active:true` and `scope=orders.read`, the RS still needs to check whether the token has the right `aud` for the Orders API. This example illustrates HTTP auth and scope at the route level; the audience check needs to be integrated via a validation layer or a verified AS–RS contract.

## 7. When Is `OpaqueTokenIntrospector` Called?

In a servlet Resource Server with opaque token support:

1. A request to a protected route passes through the Spring Security filter chain.
2. The Bearer token is extracted from `Authorization` according to the resolver/configuration.
3. The authentication provider performs token authentication via the introspector.
4. The introspector sends a request to the AS or handles it via a configured delegate/cache.
5. When the AS returns valid information, Spring Security creates the principal and authorities.
6. Route rules and method/domain policy decide access.

### 7.1. Java Interface

Spring Security's main interface has the conceptual form:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

**The signature shows the API's intent**, not a claim that this is the complete source code in every version. The implementation may perform an HTTP POST, authenticate the caller, parse the response, and throw an exception when the token is invalid or a dependency fails.

### 7.2. Introspector Input

`introspect(String token)` receives the **actual token string** (a sensitive credential), not the bearer scheme with its prefix:

```text
Input expected:
  opq_T

Not the whole header:
  Authorization: Bearer opq_T
```

The Bearer token resolver is responsible for extracting the token first. If writing a custom introspector, **do not log the token parameter** and do not use it as a URL/path.

### 7.3. Introspector Output

An `OAuth2AuthenticatedPrincipal` may contain:

- `name` or subject/identifier per profile.
- `attributes`: token metadata provided by the AS.
- `authorities`: permissions mapped from scope/claims per policy.

If an introspector returns a principal with `SCOPE_admin` due to an arbitrary fallback when the AS fails, Spring Security may treat the request as authenticated. **This extension point is a very sensitive trust boundary**.

## 8. Building the Introspection Request Step by Step

Suppose the RS receives:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_TEST_123
```

### Step 1 — Extract the Token

```text
rawToken = "opq_TEST_123"
```

**Do not take the raw token from arbitrary places** such as custom query/headers when the route does not allow it. A request with multiple conflicting credentials should be handled according to a clear resolver policy.

### Step 2 — Select the Configured AS Endpoint

```text
configuredIntrospectionEndpoint:
  https://auth.example/oauth2/introspect
```

**Do not** trust `X-Issuer-Url`, `introspection_url`, or a caller-controlled token prefix to build a new URL.

### Step 3 — Select the Caller Credential

```text
configuredIntrospectionCaller:
  client_id = orders-resource-server
  client_secret = securely loaded secret reference
```

Keep the secret in the server-side runtime. Choosing different callers per issuer/resource must rely on **trusted configuration**, not on an arbitrary request.

### Step 4 — Build the Form Body

```text
token=opq_TEST_123
```

`token_type_hint=access_token` can be added if supported by the contract/framework; the hint is optional per RFC 7662.

### Step 5 — Build Client Authentication

```text
Authorization: Basic <RS credential representation>
```

If using Basic, the library handles encoding/escaping properly; do not manually base64-concatenate strings containing special characters.

### Step 6 — Send HTTPS POST

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_TEST_123
```

The HTTP client has connect/read timeouts, TLS hostname verification, bounded response, and does not forward credentials across redirects outside trust.

### Step 7 — Read the Response and Classify Errors

- AS returns HTTP 200 and JSON `active:true`: continue checking metadata.
- AS returns HTTP 200 and `active:false`: the token is invalid for access.
- AS returns HTTP 401/403: RS caller authentication/authorization or endpoint policy failed; do not treat as successful introspection.
- AS timeout/5xx/TLS error: no fresh proof of the token; **do not grant access**.
- JSON missing `active` or wrong type: the response does not satisfy the contract.

### Step 8 — Map Principal and Authorization

Once introspection metadata has been verified:

- Check expected audience and token type.
- Parse scopes into exact permission elements.
- Verify expiration and sender constraint if present.
- Create the appropriate authenticated principal/authorities.
- Check owner/tenant/ACL on the `ord-123` object itself.

**The introspection request is one step of authentication, not the entirety of authorization.**

## 9. Valid Introspection Response

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "dashboard-web",
  "sub": "user-42",
  "token_type": "Bearer",
  "scope": "orders.read orders.write",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Per RFC 7662, the `active` field is **required** in a successful JSON response and must be a boolean. Other fields are optional per the standard, but the RS may require them to grant access.

### 9.1. `active: true` Is Not Enough

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

The Orders API must reject a token intended for Billing, even though `active` and scope look favorable.

### 9.2. `scope` Does Not Replace Object Authorization

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

A token may have sufficient permission to call the order read API, but `ord-999` may belong to another tenant. Domain authorization is needed:

```text
allowReadOrder =
    token.active
    AND aud == Orders
    AND scope includes exact "orders.read"
    AND principal has permission for orderId and tenant
```

### 9.3. `exp` Is a Unix Timestamp in Seconds

```json
{
  "active": true,
  "exp": 1893456000
}
```

`exp` represents NumericDate/Unix seconds per profile. When the application/custom cache checks it, do not confuse **seconds** with **milliseconds**. If `exp` is not provided by the AS, the cache/validation policy must follow the contract; do not infer that the token has an infinite lifetime.

### 9.4. Inactive Token Example

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

This is an **introspection HTTP success concluding that the token is inactive**, not a connection error. The RS must reject it. Do not write `if (httpStatus == 200) allow()`.

## 10. Response Status and Error Classification Table

| Result AS → RS | Meaning | Behavior at RS |
| --- | --- | --- |
| HTTP 200 + `active:true` | Token is active per AS context | Continue aud/scope/expiry/domain checks |
| HTTP 200 + `active:false` | Token is inactive | Do not create an authenticated principal |
| HTTP 200 + `active:"true"` | Wrong data type | Fail closed |
| HTTP 200 missing `active` | Wrong schema/contract | Fail closed |
| HTTP 400 | Introspection request has wrong parameters/form/contract | Do not grant access; alert on integration |
| HTTP 401 | Introspection caller credential is wrong/expired | Do not grant access; investigate RS→AS |
| HTTP 403 | Caller lacks permission to introspect | Do not grant access; investigate policy |
| HTTP 429 | AS rate limit | Backoff, do not fail open |
| HTTP 500/503 | AS dependency error | Do not grant access if valid cache is lacking |
| Network timeout | No fresh verification response | Bounded retry, fail closed |
| TLS certificate/hostname invalid | Endpoint is untrusted | Reject, fix trust config |
| JSON too large/unparseable | Response anomaly | Reject and bound resources |
| Redirect to unknown host | Risk of leaking token+credential | Do not forward secrets outside allowlist |

### 10.1. 401 Can Occur on Two Connections

**AS returns 401 to RS:**

```text
Orders RS --bad Basic secret--> AS /introspect
AS --> 401
```

This is an RS **caller authentication** error. It does not prove the user's token was revoked.

**RS returns 401 to client:**

```text
Client --Bearer revoked-token--> Orders RS
AS introspection active=false
Orders RS --> 401
```

Only this is a token authentication failure per API policy.

Do not lump these two error types into a single `invalid_token` metric, because operations will not be able to distinguish an **AS credential rotation outage** from a **genuinely expired user token**.

### 10.2. Returning 503 During an AS Outage

If the AS times out and the RS does not have valid introspection data, the RS **must not grant access**. An API may choose `503 Service Unavailable` with a dependency failure classification handler to reflect the incident; Spring Security by default may route exceptions into the auth failure branch, so error mapping needs to be designed according to version/stack.

**Fail closed does not mean every error must return 401.** Never convert an AS outage into a valid principal just to “keep the system running”.

## 11. `client_secret_basic` Mechanism and Encoding

In OAuth 2.0, when using client password authentication, the client ID and secret have appropriate encoding rules before sending the Basic header. A tested HTTP client/library should handle this.

### 11.1. Anti-Example of Manual Base64 Concatenation

```javascript
// PHẢN VÍ DỤ: mã tự ghép có thể sai với ký tự đặc biệt,
// và việc lưu string password trong log rất nguy hiểm.
const basic = base64(clientId + ":" + clientSecret);
```

If `clientId` or `clientSecret` contains special characters, manual string concatenation may not follow proper OAuth client-password encoding. Use the client authentication library supported by Spring/Spring Security/HTTP client, and **do not implement a Basic auth codec yourself if unnecessary**.

### 11.2. Do Not Put Secrets in the Body or Query Just for Debug Convenience

```text
POST /introspect?client_secret=SECRET    // SAI
GET /introspect?token=T                 // SAI
```

With `client_secret_post`, a secret in the form body may be what the AS requires, but that is a **separate client authentication method**. Whether using Basic or body, TLS/logging must be protected and a secret lifecycle must be in place.

## 12. Configuring the HTTP Client for Introspection Requests

A production system should proactively define operational properties:

| Item | Purpose | What needs to be tested |
| --- | --- | --- |
| **Connect timeout** | Prevent requests from waiting indefinitely for a connection | Unresponsive AS host |
| **Read/response timeout** | Limit how long to wait for the AS | Slow AS response |
| **Connection pool** | Avoid opening unlimited connections under high load | Burst throughput |
| **Concurrency/bulkhead** | Protect workers/CPU/threads | Degraded AS |
| **Retry** | Overcome appropriate transient errors | No storm on AS 5xx/429 |
| **Circuit breaker** | Prevent failing dependency from taking down RS | No ALLOW fallback |
| **Maximum response size** | Prevent oversized responses | Malformed JSON |
| **TLS trust store** | Verify the right AS identity | Invalid cert/hostname |
| **Redirect policy** | Do not leak token/Basic header | Redirect to another host |
| **Observability** | Track latency/status | Do not log raw credentials |
| **Cache policy** | Reduce AS load | TTL, exp, revoke-to-deny |

Spring Boot **does not guarantee a single generic `opaquetoken.timeout` property applying across all transport versions**. If timeouts need to be tuned, configure the HTTP client/`OpaqueTokenIntrospector` using the version-appropriate API and verify with contract tests.

### 12.1. Do Not Retry Every Error Code

- **AS 401** due to wrong secret: retrying repeatedly with the same credential is usually unhelpful.
- **AS 403** due to insufficient caller permissions: policy/registration needs to be fixed.
- **AS 400** due to malformed request: code/config needs to be fixed, do not retry blindly.
- **AS 429/5xx/timeout**: can do bounded retries with backoff/jitter, per AS contract and latency budget.
- **HTTP 200 + active:false**: that is a conclusion that the token is inactive, do not retry to turn it into active.

Rate limiting/single-flight can prevent a flood of random tokens from causing an **introspection storm**. However, caching negative results for too long can have an impact when state/token lifecycle changes; TTL needs to be determined per AS semantics.

### 12.2. Avoid Retrying to Untrusted Endpoints

A failover option is only safe when the backup endpoint **is configured/recognized by the AS**, with the same TLS standard, caller authentication, and token issuer policy. Do not forward raw tokens/Basic credentials to URLs from redirect responses or client requests.

### 12.3. Preventing Request Amplification

An attacker may continuously send random tokens:

```text
random-token-1
random-token-2
random-token-3
...
```

If every token causes the RS to POST introspection, the AS can be overloaded. Countermeasures:

- Rate limit at gateway/RS by client/IP/route after considering NAT.
- Limit Bearer token size.
- Concurrency cap for introspection.
- Short negative cache by token fingerprint when appropriate.
- Circuit breaker and dependency backpressure.
- Do not log raw tokens while blocking.
- Do not allow an attacker to control unbounded cache cardinality.

**Load limiting must not become an authentication bypass**.

## 13. Security When Requests Pass Through Proxies and Service Mesh

A real network may include:

```text
Spring RS -> Egress proxy -> AS gateway -> Authorization Server
```

Each hop may handle HTTP metadata differently. You need to know:

1. Where does TLS terminate, and which components can see the Basic header and form body?
2. Does the proxy access-log `Authorization` or the request body?
3. Are there outbound redirects to other hosts?
4. Is there re-encryption/mTLS between the AS gateway and AS backend?
5. Does the egress proxy alter `Host` or TLS SNI causing hostname verification to fail?
6. Do retries at the proxy replay introspection requests against latency/capacity policy?
7. Do requests pass network policy/egress allowlists?

### 13.1. Inbound Header Spoofing Must Not Affect Outbound

The client sends:

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_T
X-Introspection-Uri: https://attacker.example/steal
X-Forwarded-Host: attacker.example
```

**The RS must ignore** these headers when deciding the AS endpoint. If a custom adapter uses them to construct the outbound URL, an attacker can cause **SSRF and leak raw tokens/secrets**.

### 13.2. Multi-Issuer Is a Trusted Routing Problem

An RS may trust AS-A and AS-B, but an opaque token does not self-contain a trusted issuer that can be read offline. If selecting an introspector is needed:

- Use a **verified issuer registry/route config**.
- Do not choose the hostname based on an unverified string from the token.
- Separate caller credentials per AS.
- Separate cache namespaces per issuer/caller/resource.
- Apply audience validation corresponding to the AS.
- Do not send AS-A's token to AS-B unless there is an explicit trust design and appropriate permissions.

## 14. Where Can Requests and Responses Be Logged?

An introspection request contains:

```http
Authorization: Basic <RS_SECRET_REPRESENTATION>

token=<OPAQUE_ACCESS_TOKEN>
```

Both are sensitive data. If they are logged, an observability system can become a credential leak even though the primary request path uses HTTPS.

### 14.1. Data That Must Be Redacted

- Inbound `Authorization: Bearer ...`.
- Outbound `Authorization: Basic ...`.
- Form body `token=...`.
- `client_secret` when using body authentication.
- Refresh tokens and session cookies if they appear in related flows.
- Full introspection response containing `sub`/PII if unnecessary.
- Private key/certificate secret for mTLS/private_key_jwt.
- Credentials in exception stack traces, APM instrumentation, and HTTP wire logs.

### 14.2. Information That Can Be Logged

```json
{
  "operation": "oauth.introspection",
  "issuerAlias": "primary-as",
  "resource": "orders-api",
  "callerId": "orders-resource-server",
  "result": "INACTIVE",
  "latencyMs": 52,
  "httpStatus": 200,
  "cache": "MISS",
  "traceId": "trace-example"
}
```

This is **illustrative data**. `callerId` may also be internal metadata requiring access restriction. Do not use tokens/string proofs as metric labels; if correlation is needed, use an **HMAC fingerprint** with an internal secret key, and do not turn the fingerprint into a new credential.

### 14.3. Do Not Disable Redaction When the AS Errors

A common mistake is that HTTP client/logging middleware only logs raw requests when status != 200. This makes **an AS outage or failed rotation** the time when credentials are most likely to be leaked. Test both the **success path and error path**.

## 15. Caching Introspection Requests and Responses

Not every HTTP request has to go to the AS if the RS has valid cached metadata per policy. However, caching changes the temporal semantics of `active`.

### 15.1. Flow with Caching

```mermaid
flowchart TD
    A["RS nhận Bearer T"] --> D{"Authoritative deny marker?"}
    D -->|Có| X["DENY"]
    D -->|Không| B{"Metadata cache còn hạn,<br/>đúng issuer/resource context?"}
    B -->|Có| C["Dùng metadata cached"]
    B -->|Không| E["HTTPS POST /introspect"]
    E --> F{"AS response hợp lệ?"}
    F -->|Không| Y["DENY / dependency error"]
    F -->|Có| G{"active === true?"}
    G -->|Không| X
    G -->|Có| H["TTL theo max config/exp"]
    H --> I["Cache metadata với policy"]
    I --> C
    C --> J{"Đúng audience/scope/<br/>sender proof và domain quyền?"}
    J -->|Không| X
    J -->|Có| K["ALLOW"]
```

### 15.2. Cache Key Needs to Preserve Proper Context

Pseudocode:

```text
tokenFingerprint = HMAC(cacheFingerprintSecret, rawAccessToken)
cacheKey = (
    configuredIssuer,
    resourceOrIntrospectionCallerContext,
    tokenFingerprint
)
```

Do not use a token prefix, `sub`, or client ID as the cache key instead of the token. Two different tokens can belong to the same user yet have different scope/audience/revocation status.

### 15.3. TTL Does Not Exceed Expiration

If the AS returns `exp`:

```text
remaining = max(0, tokenExpUnixSeconds - nowUnixSeconds - skewMargin)
positiveTtl = min(configuredPositiveMaxTtl, remaining)
```

If `exp` is absent, use a finite TTL specified by the AS–RS contract or do not cache for sensitive endpoints. `exp` is optional per RFC 7662; do not infer it to be infinite.

### 15.4. Caching and Revocation

The AS may revoke T immediately after the RS receives `active:true`. If the RS caches for 30 seconds without invalidation, the token may continue to be accepted by the RS within the stale window.

```mermaid
sequenceDiagram
    autonumber
    participant R as Spring RS
    participant C as Cache
    participant AS as Authorization Server
    participant SOC as Incident Controller
    R->>AS: Introspect T
    AS-->>R: active=true
    R->>C: Store metadata TTL 30s
    SOC->>AS: Revoke T
    AS->>AS: Commit T inactive
    R->>C: Lookup T
    C-->>R: Stale active=true nếu chưa invalidate
    AS-->>C: Trusted deny/invalidation event nếu có
    C->>C: Remove active, mark deny
    R->>AS: Revalidate after invalidation
    AS-->>R: active=false
```

**RFC 7009** describes the token revocation endpoint, but an HTTP 200 from revoke **does not guarantee all RSs have cleared their cache**. TTL policy, invalidation, deny overlay, and a **revoke-to-deny SLO** are needed.

### 15.5. Preventing Races When an Old Active Response Arrives After a Deny

```text
T0: RS POST introspection T; AS đọc active=true.
T1: AS revoke T.
T2: RS nhận event deny version=42.
T3: Introspection response active=true từ T0 tới RS.
```

If the cache setter overwrites the deny, the token can be “resurrected” against policy. When trusted events/versions are available, ensure **a newer authoritative deny beats an older stale allow**, supporting idempotency and out-of-order events.

## 16. Introspection Request When a Token Has Been Revoked

If the RS does not cache or the cache has been invalidated:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=opq_REVOKED_EXAMPLE_TOKEN
```

The AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

The Resource Server **does not create an authenticated principal from this token**.

### 16.1. Do Not Modify `active` Yourself in the Application

Incorrect:

```javascript
// PHẢN VÍ DỤ:
if (asTimeout) return { active: true, sub: "guest" };
```

Also incorrect:

```javascript
// PHẢN VÍ DỤ:
if (httpStatus === 200) return { active: true };
```

The right approach is to preserve **the `active` meaning returned by the AS** and not use a dependency failure as success.

### 16.2. Revoking an AT Differs from Revoking an RT/Grant

- Revoking an AT can cause the AS to return `active:false` for that token.
- Revoking an RT may not make all related ATs inactive immediately, depending on AS policy.
- Revoking a grant/family has a different scope; specific AS capability is required.
- Deleting a BFF session/cookie does not by default revoke the AT at the AS.
- Blocking cached active tokens at the RS is a separate architectural responsibility.

## 17. Custom `OpaqueTokenIntrospector`: Checking Policy After the Request

Spring Security allows a decorator to further check metadata verified by the introspection delegate. For example: the API only accepts tokens intended for `https://api.orders.example`.

### 17.1. Audience Validator

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAudienceIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public OrdersAudienceIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải xác minh với AS đáng tin trước.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        boolean matches = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!matches) {
            // Không log raw token.
            throw new BadOpaqueTokenException(
                "Access token not intended for this resource"
            );
        }

        return principal;
    }
}
```

**Limitations of the example:**

- The delegate must actually call the AS/trusted verification source, not a stub that allows every token.
- Check the format/type of `aud` based on the AS–RS contract. Different providers may normalize arrays/strings differently.
- Do not use hostname prefix matching or substring matching.
- The code does not yet fully handle issuer, token type, `cnf`, and domain policy.
- If a required audience is missing, reject it rather than defaulting to “all APIs”.

### 17.2. Appropriate Processing Order

```text
Token T from untrusted client
  -> Delegate introspection (AS trusted)
  -> active check
  -> audience/issuer/type metadata policy
  -> scope authority mapping
  -> sender proof validation if applicable
  -> object/tenant policy
  -> ALLOW / DENY
```

A decorator should not turn an AS 401/timeout into a valid principal simply to avoid having the endpoint return an error.

### 17.3. Integration with `SecurityFilterChain`

A pre-built introspector can be wired in:

```java
// Đoạn wiring minh họa; phải có bean OrdersAudienceIntrospector
// được xây từ một delegate HTTP introspection hợp lệ.
@Bean
SecurityFilterChain ordersChain(
        HttpSecurity http,
        OpaqueTokenIntrospector policyIntrospector
) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(policyIntrospector)
            )
        );
    return http.build();
}
```

This example **is not placed alongside the minimal SecurityFilterChain above as two duplicate chains**. It is necessary to wire a single clear chain/route, avoiding circular bean dependencies if the decorator injects the very `OpaqueTokenIntrospector` bean it is creating.

## 18. When Should You Customize the HTTP Request?

Not every policy change requires writing your own HTTP transport. Customize only when there are specific requirements such as:

- The AS requires `private_key_jwt` or mTLS caller authentication.
- The AS requires additional contract-specific form parameters.
- HTTP client timeouts/bulkheads/proxies/trust stores not available in basic auto-config are needed.
- Choosing a registered AS introspection endpoint via multi-issuer routing is needed.
- Safe caching/introspection instrumentation is needed.
- Validating a signed introspection response per profile is needed.
- Special response error classification is needed.

**Do not write a raw HTTP client yourself just to turn `scope` into `SCOPE_*`**; that belongs in the principal/policy mapping layer.

### 18.1. HTTP Adapter Pseudocode

```text
function introspectOpaqueToken(rawToken, trustedRouteContext):
    issuer = trustedIssuerRegistry.forResource(trustedRouteContext)
    endpoint = issuer.configuredIntrospectionUri

    credential = secretManager.loadAuthorizedCallerCredential(
        issuer.introspectionCallerIdentity
    )

    request = HttpRequest(
        method = POST,
        url = endpoint,
        contentType = "application/x-www-form-urlencoded",
        accept = "application/json",
        body = formEncode({ "token": rawToken }),
        authentication = configuredClientAuth(credential),
        tlsVerification = REQUIRED,
        redirects = DISABLED_OR_STRICTLY_CONTROLLED,
        timeout = boundedTimeout
    )

    result = httpClient.execute(request)

    if result.transportFailure:
        throw DependencyUnavailableError

    if result.status is callerAuthError:
        throw IntrospectionCallerAuthenticationError

    if result.status != 200:
        throw IntrospectionProtocolError

    response = parseBoundedJson(result.body)

    if response.active is not exactly boolean true:
        throw InvalidOpaqueTokenError

    validateIssuerAudienceExpirationAndRequiredClaims(
        response, trustedRouteContext
    )

    return verifiedPrincipalAndAuthorities(response)
```

This is **pseudocode**, not a standard Java/Spring API. **Do not skip** form encoding, TLS trust, caller authorization, response schema, token profile, and cache/revocation. Exceptions may need to be mapped to HTTP 401/403/503 per gateway/Spring handler.

### 18.2. Extension Points and Versions

In Spring Security, `OpaqueTokenIntrospector` is a relatively stable public interface for organizing validation. However, the underlying HTTP implementation, builder methods, and custom transport constructors **may differ between Spring Security 6.x and newer versions**.

Choose an implementation by:

1. Reading the project's actual BOM/version.
2. Checking the Spring Security documentation for the exact version.
3. Writing contract tests on the HTTP request received by the AS.
4. Not copying internal framework code directly into the application.
5. Not upgrading dependencies just to use an unverified API.

## 19. Signed Introspection Response: When the AS Supports RFC 9701

**RFC 7662** defines a JSON introspection response over a protected endpoint. An AS may support **RFC 9701 — JWT Response for OAuth 2.0 Token Introspection**, returning information as a signed JWT per profile.

In this case, the RS needs to check:

- The JWT response is received from the right AS.
- The signature is valid with the appropriate key/trust.
- `iss` and **the audience of the JWT response** match the expected RS/caller.
- Time, token type, and nested metadata per profile.
- **The audience of the access token** still matches the target API.

**Two different audiences**:

```text
Introspection response JWT audience:
  "ai được nhận thông tin này?"

Access token audience:
  "API nào được token dùng để gọi?"
```

Verifying the response signature **does not replace** `active`, the access token's `aud`, or object authorization. **Do not assume Spring opaque token support automatically verifies the RFC 9701 response profile unless configured and tested**.

## 20. DPoP/mTLS and the Introspection Request

An opaque token may be bound to a holder key/certificate via sender-constraining. The introspection response may provide **confirmation metadata `cnf`**.

### 20.1. DPoP

Metadata example:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

The RS needs to verify the DPoP proof in the **client → RS request**: signature, public JWK thumbprint matching `cnf.jkt`, `htm`/`htu`, `iat`/`jti`, `ath`, and nonce if required per **RFC 9449**.

**The RS → AS introspection HTTP request** with Basic caller authentication **is not the client's DPoP proof**. Even if the AS returns `active:true` and `cnf.jkt`, the RS must still verify the proof of the current request.

### 20.2. mTLS Certificate-Bound Token

Metadata example:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

The trusted RS/gateway needs to compare the client certificate thumbprint **authenticated on the client→RS/gateway connection** against the metadata.

**The mTLS certificate that the RS uses to authenticate itself with AS introspection** may be a **different certificate** from the certificate of the client presenting the access token. Do not confuse the two trust boundaries:

```text
Client -> RS:
  holder certificate/proof for access token binding

RS -> AS:
  RS caller authentication for introspection
```

### 20.3. Do Not Fall Back Sender-Constrained Tokens to Bearer

If the API requires DPoP/mTLS, an active introspection response **is not enough** to let a request lacking proof or cert through. A client sending only the token string must be rejected per token profile.

## 21. Reactive WebFlux: The Introspection Request Is Still an HTTP POST

Spring Security has a reactive counterpart:

- `SecurityWebFilterChain` and `ServerHttpSecurity`.
- `ReactiveOpaqueTokenIntrospector`.
- An HTTP client can perform introspection without blocking the event loop when configured properly.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http
    ) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            )
            .build();
    }
}
```

**Notes:**

- The reactive illustration snippet has no separate CSRF configuration; it must be decided based on the API/cookie type and actual contract.
- If implementing a custom reactive introspector, do not call a blocking HTTP client directly on the event-loop.
- Timeouts, backpressure, connection pooling, and bounded retries are required.
- The RFC 7662 wire format is still **POST form-urlencoded with the token**, and caller authentication is still the RS's responsibility.

## 22. Testing the HTTP Request with a Mock AS

A unit test that only mocks `OpaqueTokenIntrospector` returning a principal **does not prove** the RS sends the HTTP introspection request properly. To test the request, use a **mock HTTP server or AS test instance** with synthetic credentials.

### 22.1. Minimum Contract Tests

The mock AS must verify:

1. The request uses `POST`.
2. The URL/path matches the configured endpoint.
3. The request has `Content-Type: application/x-www-form-urlencoded`.
4. The body has the exact `token` parameter after decoding.
5. `token_type_hint`, if present, is optional and matches the contract.
6. Caller auth uses the right method/synthetic credentials.
7. No token is present in the URL.
8. The request goes over TLS during integration/trust testing.
9. Credentials are not forwarded across redirects to another host.
10. Timeout/error semantics are handled fail closed.

### 22.2. Testing Tokens Containing Special Characters

```text
Synthetic token:
  opq+abc/def==&suffix

Expected decoded form field:
  token == "opq+abc/def==&suffix"

Not:
  token == "opq abc/def=="
  suffix == ""
```

The test point is **form encoding**, not any structured token value. A real random token may have a different charset; the RS must pass it intact.

### 22.3. Sample AS Response Test

Mock AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

The RS must continue enforcing the right route/tenant policy, not automatically allow every resource just because the token is active.

### 22.4. Wrong AS Caller Secret Test

Mock AS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

**Expectation:** The RS does not create a valid principal; operations identifies this as an **introspection caller credential** or integration error rather than marking the user token inactive.

### 22.5. Revocation After Caching Test

The AS initially returns `active:true`, then after revocation returns `active:false`. If the RS caches active, measure when the RS actually denies, not just test the AS database. Test event order inversion and multi-replica propagation if applicable.

## 23. Comprehensive Test Matrix

| ID | Input/scenario | Expected outcome |
| --- | --- | --- |
| 01 | Protected request without Bearer token | 401/challenge per policy |
| 02 | Bearer token in header with right scheme | Extract token, introspect |
| 03 | Token only in `access_token` query parameter when route forbids it | Not accepted by default |
| 04 | Two conflicting Bearer credentials | Reject per resolver |
| 05 | Abnormally long opaque token | Size guard/rate limit |
| 06 | AS URI self-declared by client header | RS does not send token to that URL |
| 07 | AS URI has HTTP instead of HTTPS in prod | Security review/config blocks it |
| 08 | Introspection HTTP method GET | Contract test detects error |
| 09 | Introspection HTTP method POST | Compliant with RFC 7662 |
| 10 | JSON body instead of form-urlencoded | Contract test detects error |
| 11 | Body without `token` | AS/contract rejects |
| 12 | Body `token` containing `+`, `&`, `=`, `/` | Encode/decode intact |
| 13 | `token_type_hint` omitted | AS handles per RFC/contract, not treated as a mandatory error |
| 14 | Wrong `token_type_hint` | Do not turn hint into proof |
| 15 | Correct Basic caller credential | AS authenticates RS |
| 16 | Wrong Basic caller credential | AS 401, RS fails closed |
| 17 | RS Client ID differs from token `client_id` | Not treated as a mismatch by default |
| 18 | RS secret rotated but old pod still uses A | Caller auth 401, configuration alert |
| 19 | AS requires mTLS, RS sends Basic | Test detects auth method mismatch |
| 20 | AS requires private_key_jwt, RS does not sign assertion | Test detects profile mismatch |
| 21 | Secret appears in URL | Test blocks leakage |
| 22 | AS redirects to attacker host | HTTP client does not forward secret/token |
| 23 | Wrong AS TLS hostname | Do not trust response |
| 24 | Invalid AS certificate chain | Do not disable TLS verification |
| 25 | Egress proxy logs Basic Authorization | Redaction test detects it |
| 26 | AS HTTP 200 + `active:true` | Continue metadata checks |
| 27 | AS HTTP 200 + `active:false` | RS rejects token |
| 28 | AS HTTP 200 + `active:"true"` | Reject wrong type |
| 29 | AS HTTP 200 + `active:1` | Do not coerce to true |
| 30 | AS HTTP 200 missing `active` | Reject |
| 31 | AS HTTP 200 + malformed JSON | Reject |
| 32 | AS HTTP 200 + oversized body | Bounded response handling |
| 33 | AS HTTP 400 due to malformed form | Integration error, do not grant access |
| 34 | AS HTTP 401 due to caller secret | Do not infer user token revoked |
| 35 | AS HTTP 403 due to caller policy | Do not escalate caller permission by default |
| 36 | AS HTTP 429 | Bounded backoff, do not fail open |
| 37 | AS HTTP 503 | Do not grant access without valid metadata |
| 38 | AS timeout | Fail closed, dependency metrics |
| 39 | Slow AS responses across many requests | Bulkhead/timeout does not exhaust workers |
| 40 | Infinite retries on AS 401 | Test detects storm |
| 41 | Random token spraying | Rate limit/concurrency controls |
| 42 | Active token with Billing audience sent to Orders | RS rejects |
| 43 | Audience with same prefix but different hostname | Exact match, reject |
| 44 | Scope `orders.readall` when route requires `orders.read` | Exact scope match, reject |
| 45 | Token has `orders.read` for POST requiring `orders.write` | 403 |
| 46 | Token has right scope but different tenant | Domain policy rejects |
| 47 | Token past `exp` while cache still active | Do not extend past expiration |
| 48 | AS revokes token, subsequent response returns inactive | RS rejects |
| 49 | Cached active after revoke | Measure revoke-to-deny latency |
| 50 | Deny event arrives before old introspection response | Deny beats stale allow |
| 51 | Multi-region RS has not received invalidation | Detect propagation gap |
| 52 | Cache key based only on token prefix | Test collision/cross-token contamination |
| 53 | Cache of issuer A used for issuer B | Block cross-trusted-context reuse |
| 54 | HTTP client follows redirect to unknown host | Do not leak secret/token |
| 55 | Introspection endpoint taken from request body | Do not select URL from attacker |
| 56 | Inbound Bearer header forwarded as Basic caller | Contract test detects it |
| 57 | Custom introspector skips `active` check | Negative test blocks it |
| 58 | Custom introspector turns AS outage into admin principal | Fail-open test detects it |
| 59 | Custom introspector logs raw token | Security test detects it |
| 60 | DPoP-bound token missing proof | Do not downgrade to Bearer |
| 61 | DPoP proof has `cnf.jkt` mismatch | Reject |
| 62 | DPoP proof replays `jti` | Reject per policy |
| 63 | mTLS-bound token sends different cert | Reject binding mismatch |
| 64 | RS→AS mTLS cert confused with client→RS cert | Test distinguishes the two connections |
| 65 | Tampered signed introspection response | Reject per RFC 9701 profile |
| 66 | Signed response with valid signature but wrong access-token audience | Still reject |
| 67 | Spring MVC custom introspector sends blocking request with timeout | Does not hang workers indefinitely |
| 68 | WebFlux custom introspector blocking event-loop | Architecture/test detects it |
| 69 | Mock principal test passes while actual HTTP Basic is wrong | Additional contract test detects it |
| 70 | AS 401 after secret rotation | Metric distinguishes dependency from invalid user token |
| 71 | Raw `Authorization` leaks to APM on exception | Redaction test blocks it |
| 72 | Introspection response contains unnecessary PII | Data minimization/redaction |
| 73 | RS logs token fingerprint without tenant context scope | Audit checks correlation per policy |
| 74 | Admin/debug route bypasses SecurityFilterChain | Integration test detects it |
| 75 | Object authorization changes while token cache is still active | RS still enforces domain policy |
| 76 | Client uses RT instead of AT while AS returns metadata | Route policy does not accept RT |
| 77 | AS outage, cache expired | RS does not ALLOW |
| 78 | AS outage, cache valid for right context | Only handle per documented policy |
| 79 | Client reads HTTP error containing raw introspection secret | Do not expose |
| 80 | AS HTTP 200 + active true, request from unauthorized tenant | Deny object/tenant |

Run tests through the **Spring Security filter chain and a real mock AS HTTP server**, with synthetic tokens. Do not send production access tokens/secrets to public testing tools. With proxies/multi-region setups, test the actual ingress and network path, not just validator unit tests.

## 24. Example Test Cases in Given–When–Then Thinking

### Test A — Form Encoding

```text
Given:
  raw token = "opq+abc/def==&suffix"
When:
  Spring RS introspects
Then:
  AS mock receives POST /oauth2/introspect
  Content-Type is application/x-www-form-urlencoded
  decoded token form value exactly matches raw token
  no token appears in URL
```

### Test B — Basic Authentication

```text
Given:
  introspection caller ID = orders-resource-server
  secret = synthetic secret S
When:
  Spring RS introspects T
Then:
  AS receives caller auth for orders-resource-server
  AS rejects wrong secret
  test reports caller-auth failure, not inactive user token
```

### Test C — Token Inactive

```text
Given:
  AS returns HTTP 200 {"active": false}
When:
  Client calls GET /api/orders/ord-123
Then:
  RS does not construct authenticated principal
  Protected resource is not returned
```

### Test D — Wrong Audience

```text
Given:
  AS returns active=true
  aud=https://api.billing.example
  scope=orders.read
When:
  Client calls Orders API
Then:
  RS denies token despite valid introspection caller auth
```

### Test E — AS Outage

```text
Given:
  AS timeout and no valid cached metadata
When:
  Client presents opaque token
Then:
  RS denies access or returns dependency error
  RS never fabricates active=true
```

### Test F — Revocation Race

```text
Given:
  AS commits revoke(T)
  RS receives authenticated deny event v42
  old active=true introspection response arrives later
Then:
  RS remains DENY for T
```

### Test G — Token Leakage

```text
Given:
  AS returns 401 during client-secret rotation
When:
  HTTP client logs error
Then:
  Basic credential and raw token are absent
  callerId and safe error code may be recorded
```

## 25. Runbook for Diagnosing Failed Introspection Requests

### 25.1. Client Always Receives 401

Check in order:

1. Is the RS extracting the Bearer token correctly?
2. Are the AS endpoint/introspection URI correct?
3. Is the AS returning HTTP 200 `active:false` or HTTP 401 caller auth?
4. Does the RS credential have the right secret version and auth method?
5. Is the AS returning metadata missing required audience/scope?
6. Did a Spring custom introspector replace auto-config while dropping credentials?
7. Is a Spring Security chain/route rule denying the request before the Controller?
8. Is the domain policy returning 403/404 even though the token is active?

Do not disable `oauth2ResourceServer` or enable `permitAll` to “fix” the error.

### 25.2. AS Returns 401 After Deployment/Rotation

Possibilities: RS is using an old client secret, wrong profile, custom HTTP client not attaching the Basic header, secret manager not yet updated, or expired credential. Compare secret versions **via reference metadata**, do not print plaintext.

Check all replicas/regions. A single pod still using A while the AS has disabled A can cause random 401s across the load balancer.

### 25.3. AS Returns 200 Yet the Application Still Rejects

Need to inspect the **body**:

- `active:false`?
- `aud` wrong resource?
- `scope` missing?
- `exp` expired?
- Domain object belongs to a different tenant?
- DPoP/mTLS proof missing/incorrect?
- Response schema/type incorrect?

AS HTTP 200 only means **successful introspection communication**, not the RS's final decision.

### 25.4. Latency Spikes Sharply When the AS Is Slow

- Measure introspection QPS/latency/error rate.
- Check connection pools and timeouts.
- Check if token spraying is causing AS load.
- Check if caching TTL and invalidation follow policy.
- Apply concurrency caps/backoff and scale the AS if appropriate.
- Do not cache `active:true` indefinitely.
- Do not skip token validation to achieve latency.

### 25.5. Revoked Token Can Still Be Used

Possible causes:

- The RS is still caching active.
- Invalidation events were lost.
- One region has not updated yet.
- The gateway/RS has a bypass path.
- The AS does not support revoking ATs in the way you assumed.
- Another token under the same grant has not been revoked.
- A long-running request was already authorized before revocation.

Measure **revoke-to-deny** across all involved RSs; do not only check the AS database or revocation HTTP 200.

## 26. Production Checklist for Sending Introspection Requests

1. **Use POST `application/x-www-form-urlencoded`** per RFC 7662.
2. **Include the `token` form parameter** with the exact value; `token_type_hint` is optional.
3. **Use a form encoder**; do not concatenate token strings manually.
4. **Do not put tokens or caller secrets in the URL**.
5. **Get the AS endpoint from trusted configuration**, not from client requests/headers.
6. **Authenticate the RS caller with the AS** using Basic/mTLS/private_key_jwt per profile.
7. **Separate RS introspection credentials from OAuth client issuing credentials**.
8. **Store client secrets in a secret manager/protected env**, do not commit to Git.
9. **Protect TLS trust/hostname**, do not disable certificate verification.
10. **Do not forward Basic/Bearer credentials across redirects to other hosts**.
11. **Apply egress controls and rate limits** to mitigate SSRF/token spraying.
12. **Bound connect/read timeouts and response sizes**.
13. **Use bounded retries/backoff**, do not retry 401/403 indefinitely.
14. **Distinguish `active:false` from caller 401/403 and AS outage**.
15. **Do not create an authenticated principal without trusted metadata**.
16. **Verify audience matches the RS**, do not use substring/prefix matching.
17. **Verify exact scopes and expiration**, do not grant access when policy fields are missing.
18. **Domain authorization with owner/tenant/ACL** is mandatory after token validation.
19. **DPoP/mTLS binding must be verified on the client→RS request** if the token requires it.
20. **Cache metadata with a finite TTL**, not exceeding `exp` and scoped to trusted issuer/resource context.
21. **Have revocation-aware invalidation/deny overlay** when required by SLO.
22. **Do not let an old active response overwrite a newer deny**.
23. **Do not log raw tokens/Basic secrets or full introspection bodies** at any hop.
24. **Separate environment/issuer/Resource Server caller credentials**, applying least privilege for introspection.
25. **Custom introspectors must be contract-tested against a mock AS HTTP server**, not just mocked principals.
26. **Test AS HTTP 401/403/429/5xx, timeouts, and malformed JSON**.
27. **WebFlux uses non-blocking transport** if reactive.
28. **Check the actual HTTP client and Spring Security version**.
29. **Measure introspection latency/errors, cache hit/miss, and revoke-to-deny**.
30. **Have runbooks for rotation, AS outage, and token leakage** without failing open.

**Conclusion:** For **opaque access tokens**, Spring Security's `OpaqueTokenIntrospector` is the bridge for the Resource Server to perform an **RFC 7662 request to the Authorization Server**, usually via **HTTPS POST**, with an **`application/x-www-form-urlencoded`** body containing **`token`**, along with the RS's own caller authentication. Correct HTTP formatting is a necessary condition, but **not sufficient**: the AS must authenticate/authorize the caller, the RS must handle `active` with strict type checking, distinguish 401/403/5xx errors, and continue checking audience, scope, expiration, sender binding, and object/tenant authorization. TLS, secret management, timeouts, retries, redaction, caching, and revocation-aware state determine whether a system is secure in production or only works on the happy path.

### Reference Standards and Documentation

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client authentication, confidential/public clients, and access tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** how to present a Bearer token to a Resource Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** POST request, `token`, optional `token_type_hint`, caller authorization, and `active` response.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access/refresh tokens and post-revocation state.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** token resource/audience.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client auth and binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens and proofs.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** comparing public JWK thumbprints for DPoP.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** security guidance for tokens/grants.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection response when the profile applies.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector`, servlet/reactive, and integration.
- **Spring Boot Reference — OAuth 2.0 Resource Server Auto-configuration:** configuring `spring.security.oauth2.resourceserver.opaquetoken`.
- **OWASP Secrets Management Cheat Sheet:** secrets lifecycle and least privilege.
- **OWASP Logging Cheat Sheet:** avoiding token/credential exposure in logs and traces.
- **OWASP API Security Top 10:** domain object authorization and API security.