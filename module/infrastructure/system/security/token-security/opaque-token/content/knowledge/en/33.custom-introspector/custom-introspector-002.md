# Calling via HTTP Client

## 1. Context: why does an introspector need an HTTP client?

In OAuth 2.0, an **opaque access token** is a token string that a **Resource Server (RS)** is not assumed to be able to decode or self-verify like a signed JWT. To check the token, the RS typically calls the **Authorization Server (AS)** via the **token introspection endpoint** per RFC 7662.

For example, a Client sends a request:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

The Tasks API application uses Spring Security. During authentication, an `OpaqueTokenIntrospector` sends an HTTP request to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-tasks-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

The AS returns a JSON response:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

If the token is not confirmed active by the AS, the response may simply be:

```json
{
  "active": false
}
```

Thus, the **HTTP client** is a critical boundary: it forwards the bearer credential to the right AS, authenticates the RS itself to the AS, receives a trusted response, and **does not turn network errors into access permissions**.

This lesson belongs to the **Custom introspector** chapter, topic **Calling via HTTP Client**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module's goal is to understand opaque access tokens, compare them with JWTs, and design introspection, scope, audience, expiration, revocation, caching, and fault tolerance safely.

> **Key takeaway:** Making a successful HTTP POST does not mean the token is valid. `HTTP 200` can carry `active=false`. Conversely, `HTTP 401` from the AS itself may merely indicate that the **RS's introspection caller credential is wrong**, not prove that the caller's bearer token has expired.

## 2. Learning objectives

After this lesson, the reader can:

1. Accurately describe the HTTP request sent to the AS's token introspection endpoint.
2. Distinguish between OAuth Client → RS **Bearer credential** and RS → AS **introspection client authentication**.
3. Create an appropriate HTTP client for Spring Security 6.x / Spring Boot 3.x.
4. Choose when to use a Spring-provided introspector instead of writing an HTTP and JSON parser yourself.
5. Encode `application/x-www-form-urlencoded` bodies and credentials according to the contract.
6. Pin the HTTPS endpoint, verify TLS certificates/hostnames, and prevent SSRF/token exfiltration.
7. Configure connect/read/request timeouts, connection pools, and resource limits.
8. Interpret `active=false`, `active=true`, and HTTP/protocol errors properly.
9. Classify AS HTTP 401/403/429/5xx, network timeouts, and malformed JSON.
10. Maintain **fail-closed authentication** for all cases lacking valid evidence.
11. Check issuer, audience, token type, expiration, scope, and object permissions after introspection.
12. Design safe retries, caching, revocation SLOs, and multi-region failover.
13. Observe the HTTP client without logging raw access tokens, Client secrets, or PII.
14. Write unit tests and HTTP integration tests with a fake AS.
15. Diagnose TLS, AS credential, serialization, timeout, pool exhaustion, and cache incidents.

### 2.1. Version scope

Illustrative code is intended for **Java 17+, Spring Boot 3.x, Spring Security 6.x, Servlet/MVC**. `RestTemplateBuilder` APIs and some introspector constructors may be deprecated/replaced in newer Spring Boot/Security versions: cross-check APIs with your locked version before going to production.

For **WebFlux**, authentication uses the reactive stack (e.g., `ReactiveOpaqueTokenIntrospector`); do not copy Java `HttpSecurity` or synchronous HTTP calls directly onto the reactive event loop.

### 2.2. Two implementation approaches to distinguish

- **Prefer when possible:** Use Spring Security's introspector to handle the protocol, only **customizing the HTTP client and wrapping additional validation**.
- **Write HTTP transport yourself:** Use when the AS has genuine idiosyncrasies or protocol control is desired, while taking responsibility for strict parsing, security, and compatibility.

This lesson focuses on making HTTP calls **correctly and reliably**, without encouraging building an OAuth 2.0 framework from scratch.

## 3. Trust boundary diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server / Bearer filter
    participant INT as Custom OpaqueTokenIntrospector
    participant HTTP as Outbound HTTPS HTTP client
    participant AS as Authorization Server
    participant API as Tasks business service

    C->>RS: Authorization: Bearer opaque-T
    RS->>INT: introspect(T)
    INT->>HTTP: POST trusted introspection URI + RS identity
    HTTP->>AS: form token=T; authenticate RS
    AS-->>HTTP: HTTP status + active/metadata
    HTTP-->>INT: response hoặc verified transport failure

    alt active=false
        INT-->>RS: Authentication failure
        RS-->>C: 401 invalid_token
    else AS unavailable / malformed response
        INT-->>RS: Verification unavailable (không principal)
        RS-->>C: Fail closed; HTTP mapping theo policy
    else active=true
        INT->>INT: Validate expected aud/issuer/type/expiry
        INT-->>RS: OAuth2AuthenticatedPrincipal + authorities
        RS->>RS: Route/scope authorization
        RS->>API: Forward nếu đạt policy
        API->>API: Check object ownership/tenant
        API-->>C: Business result / denied
    end
```

Boundaries to remember:

| Boundary | Where is trusted data from? | Risk |
|---|---|---|
| Client → RS | The Bearer token is **unverified input**. | Garbage tokens, stolen tokens, header injection. |
| RS → AS | Trusted AS URI, TLS, and RS credentials. | Sending raw tokens to a rogue AS, SSRF, secret leakage. |
| AS → Introspector | AS response authenticated via transport and caller authorization. | Malformed response, mixed-up issuer, excessive claims. |
| Introspector → Spring Security | Authenticated principal **only when verification succeeds**. | Fail open, authority escalation, wrong audience. |
| SecurityFilterChain → business API | Principal together with verified scopes. | BOLA/IDOR, cross-tenant access. |

## 4. Distinguishing the two pairs of credentials

**Request 1 — Client calling the Resource Server:**

```http
Authorization: Bearer <opaque-access-token-cua-client>
```

**Request 2 — Resource Server calling Authorization Server introspection:**

```http
Authorization: Basic <resource-server-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-can-kiem>
```

These are **two different kinds of credentials**.

- The Bearer token is the object to be verified, usually placed in the **form body** of the introspection request.
- RS credentials authenticate the **introspection caller** to the AS, typically via HTTP Basic, mTLS, or another Client authentication method supported by the AS.
- **Do not forward the Client's `Authorization: Bearer` header as-is to the AS as the RS's auth credential**.
- **Do not use non-existent public Client secrets** of SPAs/mobile apps as the RS introspection credential.
- **Do not hardcode the RS secret** or place it in exceptions, URLs, logs, or metric labels.

### 4.1. The AS must authenticate and authorize the introspection caller

RFC 7662 requires the introspection endpoint to be protected and the caller to be authenticated/authorized. A Client with valid introspection credentials is not necessarily allowed to view metadata for **every token, every audience, or every tenant**.

### 4.2. HTTP Basic is not the only option

An AS implementation may require Client authentication via **mTLS, private_key_jwt, or another mechanism** depending on the profile. Built-in `client-id`/`client-secret` configuration usually fits certain default authentication forms, but not every custom AS profile supports it.

### 4.3. Do not infer the bearer presenter from `client_id`

`client_id` in the introspection response relates to the OAuth Client/grant; it does not prove that the entity currently holding the token is the original Client. With Bearer tokens, anyone possessing the token string can present it unless the token is bound to a sender proof.

## 5. RFC 7662: endpoint, method, content type

A standard token introspection request uses:

- **HTTP POST** to the introspection endpoint provided by the AS.
- **`Content-Type: application/x-www-form-urlencoded`** for the body.
- Form parameter **`token`** containing the token to check.
- **`token_type_hint`** is optional, not proof of token type.
- Authentication/authorization for the introspection caller per the AS profile.
- HTTPS/trusted TLS channel.
- JSON response containing Boolean `active`.

### 5.1. Example using cURL, with synthetic token only

```bash
curl --fail-with-body --request POST \
  --url "https://auth.example.com/oauth2/introspect" \
  --user "tasks-rs:<synthetic-test-secret>" \
  --header "Accept: application/json" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=opq_SYNTHETIC_TEST_TOKEN" \
  --data-urlencode "token_type_hint=access_token"
```

**Warning:** Do not run this command with production secrets/tokens and then share shell history, CI output, or screen recordings. `--user` on the command line may expose credentials in process lists/shell history depending on the environment. For real environments, use protected client/secret injection and test tooling with an appropriate security policy.

### 5.2. Why not put the token in the URL?

Do not do:

```http
GET /oauth2/introspect?token=opq_REAL_TOKEN HTTP/1.1
```

URLs can be recorded in proxies, access logs, monitoring, browser history, or Referer headers. Standard HTTP form POST over TLS reduces those leak channels, though the body **can still be logged** if instrumentation is misconfigured.

### 5.3. Why is `token_type_hint` only a hint?

The AS may ignore the hint or determine the type based on the token store. The RS must not trust "I sent the access_token hint" as proof that the token is genuinely an access token; token type policy and AS implementation must prevent refresh/ID-token confusion.

### 5.4. The `Accept: application/json` header

`Accept: application/json` can be sent to describe the expected response. Even if the HTTP status is 200, the parser must still verify the JSON structure and `active`. Do not trust the server just because the response body parses as a JSON object.

## 6. Form encoding: do not concatenate unescaped strings

An opaque token may contain characters like `+`, `/`, `=`, or other characters depending on the token format. String concatenation:

```java
// PHẢN VÍ DỤ
String body = "token=" + rawToken + "&token_type_hint=access_token";
```

will be wrong if the token contains `&` or `+`. In `application/x-www-form-urlencoded`, reserved characters have syntactic meaning.

### 6.1. Using a form encoder

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String encodedToken =
    URLEncoder.encode(rawToken, StandardCharsets.UTF_8);

String body =
    "token=" + encodedToken +
    "&token_type_hint=access_token";
```

Example:

```text
Raw token:    abc+def/ghi==
Form value:   abc%2Bdef%2Fghi%3D%3D
```

`URLEncoder` is designed for URL-encoded form components, **not for encoding an entire URI or path**. If using Spring `MultiValueMap` with a suitable HTTP message converter, Spring can perform the encoding for the form body.

### 6.2. Proper charset

UTF-8 is a safe default in many cases. Tokens are typically ASCII strings issued by the AS; nevertheless, follow the agreed profile and avoid transforming/normalizing tokens unless required. **Do not manually trim/lowercase/token-decode**, altering the exact opaque value.

### 6.3. Limiting token length

An attacker can send megabyte-sized tokens to force the RS to build huge HTTP bodies, consume CPU/memory, or overflow header limits. The bearer resolver/edge/RS layer should enforce reasonable limits consistent with the AS contract; a custom HTTP client can also bound token length before sending.

## 7. HTTP Basic in OAuth 2.0: pay attention to Client ID/secret encoding

RFC 6749 `2.3.1 specifies that when using HTTP Basic, `client_id` and `client_secret` are first encoded according to **`application/x-www-form-urlencoded`** rules, then used to form Basic credentials.

Example with two components containing special characters:

```text
Client ID:     tasks+rs
Client secret: a:b&c
```

Do not simply join `tasks+rs:a:b&c` directly, Base64-encode it, and assume the AS will interpret it properly. With an OAuth 2.0 Basic profile, adhere to the server/client authentication contract.

### 7.1. Illustrative function for OAuth Basic encoding

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String oauth2BasicHeader(
    String clientId,
    String clientSecret
) {
    String encodedId =
        URLEncoder.encode(clientId, StandardCharsets.UTF_8);
    String encodedSecret =
        URLEncoder.encode(clientSecret, StandardCharsets.UTF_8);

    String pair = encodedId + ":" + encodedSecret;
    String b64 = Base64.getEncoder().encodeToString(
        pair.getBytes(StandardCharsets.UTF_8)
    );

    return "Basic " + b64;
}
```

**This function is an example for form-encoding credentials per RFC 6749**, not a function providing every Client authentication method. `Base64` is **encoding, not encryption**; credentials are only protected when transmitted over authenticated TLS and not logged.

### 7.2. What needs to be tested with a real AS?

- Client ID/secret containing `+`, `:`, `&`, `%`.
- Does the AS interpret Basic strictly per RFC 6749 or have vendor-specific behavior?
- Is Client authentication via Basic allowed, or does the AS require mTLS/private_key_jwt?
- Credential rotation while the RS still holds pooled HTTP connections.
- Is AS HTTP 401 with `WWW-Authenticate` classified as a caller-auth error?

### 7.3. Do not reuse Client auth headers across other hosts

An HTTP client with a Basic interceptor should **only be used for the trusted introspection endpoint**, not as a singleton RestTemplate used to call arbitrary URLs determined by requests. Do not automatically follow redirects to another host when the body contains a token and Authorization contains RS credentials.

## 8. HTTP outcomes: strictly distinguish request status from token status

### 8.1. HTTP 200, `active=true`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"scope":"tasks:read","aud":"https://tasks-api.example.com"}
```

The AS has responded about the token state. The introspector still needs to check RS policies (aud, issuer/trust, type, expiry, etc.) before passing the principal into Spring Security.

### 8.2. HTTP 200, `active=false`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

This is an **authoritative negative token-state result** per AS/caller policy. The RS must reject the token and not create an authenticated principal. **Do not infer specifically expired/revoked/unknown** from `active=false`.

### 8.3. HTTP 401/403 from the AS

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="token-introspection"
```

Usually relates to **RS introspection caller authentication/authorization**. Not a token-state Boolean, because the AS has not provided a trustworthy introspection result.

### 8.4. HTTP 429 from the AS

An RS being rate-limited may receive `429 Too Many Requests`. This is **dependency throttling**, not an inactive token. Retry logic must be bounded and respect `Retry-After` if policy/latency budget allows.

### 8.5. HTTP 5xx, network timeout, and TLS failure

No evidence that the token is active. Without a **verified positive cache entry still valid under policy**, fail closed. Do not turn this into an authenticated principal or `active=true` to maintain uptime.

### 8.6. HTTP 200 but invalid JSON

```json
{"active":"true"}
```

```json
{"scope":"tasks:read"}
```

```json
{"active":null}
```

The responses above **do not provide a valid Boolean `active=true`**. Do not use truthiness, loose string conversion, or assume HTTP 200 is enough.

## 9. Complete classification table of HTTP client outcomes

| AS / transport outcome | Meaning | Safe RS action | Suggested telemetry |
|---|---|---|---|
| HTTP 200 `active=true`, valid metadata. | AS confirms token is active. | Check resource policy; create principal if passed. | `TOKEN_ACTIVE` |
| HTTP 200 `active=false`. | AS does not confirm active. | Reject token. | `TOKEN_INACTIVE` |
| HTTP 200 missing `active`. | Wrong protocol/schema. | Do not authenticate. | `MALFORMED_RESPONSE` |
| HTTP 200 `active="true"`. | Wrong Boolean type. | Do not authenticate. | `MALFORMED_RESPONSE` |
| HTTP 200 HTML from reverse proxy. | Not a JSON introspection response. | Fail closed; handle dependency/protocol. | `INVALID_CONTENT_TYPE` |
| HTTP 400 as AS rejects form request. | Possible request/Client integration error. | Fail closed; review encoder. | `INTROSPECTION_REQUEST_INVALID` |
| HTTP 401/403 from AS. | Caller auth/permission issue. | Fail closed; alert on credentials. | `CALLER_AUTH_ERROR` |
| HTTP 404/405 from AS. | Wrong URI/method/config. | Fail closed; fix deployment. | `ENDPOINT_MISCONFIGURED` |
| HTTP 408/429 from AS/gateway. | Timeout/throttling. | Fail closed; bounded retry if reasonable. | `THROTTLED_OR_TIMEOUT` |
| HTTP 5xx. | AS/gateway error. | Fail closed; circuit breaker policy. | `DEPENDENCY_ERROR` |
| DNS/connection refused. | Cannot reach AS. | Fail closed; check network. | `CONNECT_ERROR` |
| TLS certificate/hostname mismatch. | Untrusted channel. | Fail closed; do not disable TLS verification. | `TLS_TRUST_ERROR` |
| Read/request timeout. | Result not received on time. | Fail closed if no valid verified cache. | `HTTP_TIMEOUT` |
| Response too large. | DoS risk / AS bug. | Bound bytes; reject. | `RESPONSE_SIZE_EXCEEDED` |
| Valid cache hit. | Verified metadata per policy exists. | May use; still check aud/scope/exp. | `VERIFIED_CACHE_HIT` |
| Expired cache hit. | No longer acceptable evidence. | Do not use; call AS / fail closed. | `EXPIRED_CACHE_ENTRY` |

**An error response at the Tasks API** may have a different HTTP code than the **HTTP status of the AS introspection call**. Do not mix the two status sources in logs/metrics.

## 10. Choosing an HTTP client: framework delegate or custom implementation?

| Option | Suitable when | Be careful about |
|---|---|---|
| Built-in `OpaqueTokenIntrospector` per Spring version. | AS supports standard RFC 7662 and a compatible client auth profile. | Check timeout/transport defaults and custom audience. |
| `NimbusOpaqueTokenIntrospector` with custom `RestOperations` (supported in Spring Security 6.x). | Want to customize connection/Basic auth/tracing while keeping Spring's parser. | Constructor/version compatibility, credential encoding. |
| `SpringOpaqueTokenIntrospector` or replacement API if version provides it. | Framework version provides a new implementation/builder. | Do not guess class/builder signatures; check docs for locked version. |
| Custom `OpaqueTokenIntrospector` using `RestClient`/`RestTemplate`. | Vendor AS has special protocol/client auth. | You are responsible for strict parser/error mapping. |
| Java `java.net.http.HttpClient`. | Want JDK-level or internal SDK control over core HTTP. | No built-in OAuth parser/principal mapping or response limits. |
| `WebClient`/reactive introspector. | WebFlux or async/reactive architecture. | Do not block the event loop; reactive cancellation/backpressure. |

A **custom introspector** does not necessarily require writing a socket/HTTP stack yourself. You can **decorate** the standard introspector, only adding validation and choosing an appropriate HTTP client.

## 11. Spring Boot `application.yml` configuration

Example for a **Servlet Resource Server**:

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

The `spring.security.oauth2.resourceserver.opaquetoken.*` properties are the built-in configuration commonly used in Spring Boot 3.x.

**Do not invent wrong paths** like `resourceserver.opaque-token.introspection-uri` and assume every variant takes effect. Test actual property binding.

### 11.1. Do not commit secrets

`OAUTH2_INTROSPECTION_CLIENT_SECRET` must be injected via a secret manager/Kubernetes Secret/configtree or equivalent secure mechanism. Do not put literal production secrets into YAML, Dockerfiles, CI output, or logs.

### 11.2. The introspection URI is a trusted configuration

Never take the introspection URI from:

```text
X-Introspection-URI
?introspection_url=
unverified claim inside a token
client-supplied tenant name without trusted binding
```

That can become **SSRF and raw bearer-token exfiltration**.

### 11.3. Custom network policy properties

```yaml
app:
  oauth2:
    introspection:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      response-timeout: 3s
      max-response-bytes: 16384
      max-positive-cache-ttl: 5s
```

These are **application-specific properties**, **not Spring Security built-ins**. They **only take effect** if Java code binds/validates and actually uses them. Example timeout/cache values are illustrative and must be tuned to the system.

## 12. Configuring `SecurityFilterChain` to use opaque tokens

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            // Chỉ thích hợp API stateless thuần Bearer;
            // cookie-based browser app cần CSRF policy khác.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

**Important:** If the application defines its own `SecurityFilterChain`, make sure the chain protecting the API **actually enables opaque Resource Server mode**. `application.yml` does not replace declaring the filter chain once defaults have been replaced by a custom chain.

### 12.1. Ensure requests match the chain

If there are multiple chains, `FilterChainProxy` selects the first matching chain. A narrow `/api/**` chain may need a default-deny fallback for other paths. Do not leave new routes outside all chains and unprotected by Spring Security by default.

### 12.2. When a token is invalid, the controller does not run

An invalid Bearer token or one the AS cannot verify must not lead to an authenticated principal. Only afterward are authorization rules evaluated to allow the business controller.

## 13. Customizing the HTTP client of a built-in introspector

For Spring Security 6.x having `NimbusOpaqueTokenIntrospector` and a constructor taking `RestOperations`, a specifically configured HTTP client can be passed in.

```java
package example.tasks.security;

import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestOperations;

@Configuration
class IntrospectionHttpConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        RestTemplateBuilder builder,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        RestOperations restOperations = builder
            .basicAuthentication(clientId, clientSecret)
            .setConnectTimeout(Duration.ofSeconds(2))
            .setReadTimeout(Duration.ofSeconds(3))
            .build();

        return new NimbusOpaqueTokenIntrospector(
            introspectionUri,
            restOperations
        );
    }
}
```

**Scope/limitations:**

- Example is for **Spring Security 6.x API having the constructor above**. Some `RestTemplateBuilder` methods may be deprecated/replaced by other APIs in newer Spring Boot versions; check docs for the locked version.
- `basicAuthentication(clientId, clientSecret)` uses Basic auth. The example assumes credentials compatible with how Spring's HTTP client encodes; **test credentials containing special characters per RFC 6749 `2.3.1** or use an interceptor/client-auth mechanism matching the AS profile, rather than assuming every Basic helper form-encodes automatically.
- No **connection pool** or **circuit breaker** is proven just because two timeouts are declared.
- No **audience validation** or default cache is automatically added by this snippet.
- The HTTP request client here **should only be used for the trusted introspection endpoint**; do not reuse a secret-bearing RestTemplate for arbitrary URLs.
- If the AS requires mTLS/private_key_jwt, configure the HTTP client/authentication matching the profile instead of applying Basic.

### 13.1. Why leverage the framework?

`NimbusOpaqueTokenIntrospector` handles communication and converts the response into `OAuth2AuthenticatedPrincipal` per its implementation. Re-implementing all parsing/form/exception handling yourself usually increases risk, when the actual need is only timeout, TLS, metrics, or post-validation.

### 13.2. When is a custom `RestOperations` needed?

- Setting environment-specific proxy/TLS trust/certificates.
- Using a connection pool with size/max-per-route.
- Setting appropriate timeouts/bulkhead/circuit breaker.
- Adding correlation IDs, tracing, and **sanitized** logs.
- Using a special Client authentication method if required by the AS.
- Blocking redirects or untrusted egress.
- Using a compatible wire mock to test accurate requests.

### 13.3. Do not configure HTTP clients with application-wide side effects

A RestTemplate carrying Basic introspection credentials should not accidentally be injected into a payment/notification SDK or call URLs from request input. Separate the bean/qualified transport for the AS, restricting base URL and egress permissions.

## 14. Decorator: adding validation after the HTTP call

An introspector can **delegate** calling the AS and then check the audience before returning the principal.

```java
package example.tasks.security;

import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingOpaqueTokenIntrospector
    implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Nếu delegate xác nhận inactive hoặc lỗi, phải propagate failure.
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        if (!hasExactAudience(
            principal.getAttribute("aud"),
            expectedAudience
        )) {
            throw new BadOpaqueTokenException(
                "Token is not intended for this resource"
            );
        }
        return principal;
    }

    private static boolean hasExactAudience(
        Object aud, String expected
    ) {
        if (aud instanceof String value) {
            return expected.equals(value);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

**This is a regular decorator class, not a new bean.** To combine it with the HTTP client configuration in section 13, replace `return new NimbusOpaqueTokenIntrospector(...)` in the **same** `@Bean` method with:

```java
OpaqueTokenIntrospector delegate =
    new NimbusOpaqueTokenIntrospector(introspectionUri, restOperations);
return new AudienceCheckingOpaqueTokenIntrospector(
    delegate,
    "https://tasks-api.example.com"
);
```

Thus there is only **one** final `OpaqueTokenIntrospector` bean and no circular dependency between two beans of the same type. In real products, the resource audience should be loaded from validated configuration, not hardcoded for all environments.

### 14.1. Why after `delegate.introspect(token)`?

Because metadata like `aud` must come from a **verified AS response**, not a self-asserted Client HTTP header/JSON. If the AS returns `active=false`, the delegate must not create a principal and let `hasAuthority` run.

### 14.2. Audience exact match

`https://tasks-api.example.com` is **not** equal to `https://tasks-api.example.com.attacker.test`; do not compare with `startsWith` or substring. `aud` may be a String or Collection depending on response mapping.

### 14.3. Validations still missing from the snippet

- Trusted issuer/AS context and token type.
- Expiration/revocation policy, cache TTL.
- Tenant/principal type and OAuth Client restrictions.
- Sender-bound proof for DPoP/mTLS when required.
- Domain object authorization (Task ownership/tenant).
- Production-grade error handling and observability.

**`active=true` does not mean the token is allowed to call every API**.

## 15. Writing Java 17 transport yourself: proper structure before parsing

When the AS requires custom wire-level behavior, JDK `java.net.http.HttpClient` can be used. This example only performs the **outbound request**, without turning HTTP 200 directly into an authenticated principal.

```java
package example.tasks.security;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class IntrospectionHttpTransport {

    private final HttpClient http;
    private final URI introspectionUri;
    private final String basicAuthorization;
    private final Duration requestTimeout;

    public IntrospectionHttpTransport(
        URI introspectionUri,
        String rsClientId,
        String rsClientSecret
    ) {
        if (!"https".equalsIgnoreCase(introspectionUri.getScheme())) {
            throw new IllegalArgumentException(
                "Trusted introspection endpoint must use HTTPS"
            );
        }
        if (introspectionUri.getUserInfo() != null) {
            throw new IllegalArgumentException(
                "Introspection URI must not carry credentials"
            );
        }

        this.introspectionUri = introspectionUri;
        this.requestTimeout = Duration.ofSeconds(4);

        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            // Không tự follow 302 sang host khác cùng token/secret.
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        String encodedId = URLEncoder.encode(
            rsClientId, StandardCharsets.UTF_8
        );
        String encodedSecret = URLEncoder.encode(
            rsClientSecret, StandardCharsets.UTF_8
        );
        String pair = encodedId + ":" + encodedSecret;
        this.basicAuthorization = "Basic " +
            Base64.getEncoder().encodeToString(
                pair.getBytes(StandardCharsets.UTF_8)
            );
    }

    public HttpResponse<String> send(String rawToken)
        throws IOException, InterruptedException {

        String encoded = URLEncoder.encode(
            rawToken, StandardCharsets.UTF_8
        );
        String formBody =
            "token=" + encoded + "&token_type_hint=access_token";

        HttpRequest request = HttpRequest
            .newBuilder(introspectionUri)
            .timeout(requestTimeout)
            .header("Authorization", basicAuthorization)
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                formBody, StandardCharsets.UTF_8
            ))
            .build();

        return http.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8
            )
        );
    }
}
```

### 15.1. What this example gets right

- Uses HTTPS; does not take the URI from the request.
- Bounds connect/request timeouts.
- Does not automatically follow redirects.
- Sends `POST` with a form-encoded body.
- Separates RS Basic credentials from the token in the body.
- Encodes Basic credentials per OAuth 2.0 client authentication.
- Returns `HttpResponse<String>` **for another layer to analyze status/body**; does not create a principal solely from HTTP 200.

### 15.2. What this example does **not** yet do adequately for production

- No **response body size limit**: `BodyHandlers.ofString` can read large bodies into memory.
- No network egress allowlist/SSRF defense against DNS rebinding and host/IP resolution.
- No custom TLS trust/mTLS, proxy constraints, or pool/resource metrics.
- No handling of `IOException`, `InterruptedException`/cancellation, and error classification.
- Does not parse Boolean `active`, metadata types, and content-type.
- Does not build `OAuth2AuthenticatedPrincipal` or implement `OpaqueTokenIntrospector`.
- Does not check issuer/audience/scope/expiry/tenant/sender binding.
- No retry budget, circuit breaker, or caching.
- No response sanitization and secure audit.

**This is a transport demonstration; never treat the class as-is as a full secure introspector.** In particular, production should bound body bytes before accumulating the whole response and ensure Basic credentials do not leak via redirects, interceptors, or HTTP diagnostics.

### 15.3. Why choose `HttpClient.Redirect.NEVER`?

If the AS returns 302 to `https://attacker.test/introspect`, do not automatically POST the raw token and RS credentials to another host. Treat **redirects as configuration/protocol errors**, resolving new trusted endpoints via configuration approval rather than following automatically.

### 15.4. Request timeout differs from read-idle timeout

Java HTTP client's `HttpRequest.timeout(Duration)` is a timeout for the request per the client API, not necessarily identical to read/idle timeouts of all HTTP libraries. Verify semantics and measure in tests, rather than labeling it a "3-second read timeout" if only a different timeout was configured.

## 16. At which layer is the HTTP client response analyzed?

A clear separation of duties:

```text
IntrospectionHttpTransport:
    URI, TLS, POST form encoding, RS credentials,
    timeout, response size, HTTP status.

ProtocolIntrospectionParser:
    JSON schema, active boolean, metadata types,
    invalid vs dependency/protocol errors.

ResourceTokenPolicy:
    trusted AS/issuer, audience, token type, exp,
    allowed scopes and sender constraints.

SpringOpaqueTokenIntrospector:
    return verified OAuth2AuthenticatedPrincipal
    or throw authentication/verification failure.

SecurityFilterChain / Service:
    HTTP method/route/authority + object/tenant access.
```

Separating layers makes testing easier and avoids a single method catching `Exception` and returning "anonymous-but-authenticated" to preserve availability.

### 16.1. Strict response handling pseudocode

```text
function parseIntrospectionResponse(httpResponse):
    status = httpResponse.status

    if status == 401 or status == 403:
        fail CALLER_AUTH_OR_PERMISSION_ERROR

    if status == 429:
        fail INTROSPECTION_THROTTLED

    if status >= 500:
        fail INTROSPECTION_DEPENDENCY_ERROR

    if status != 200:
        fail INTROSPECTION_PROTOCOL_OR_CONFIG_ERROR

    ensure responseContentTypeIsJsonAndBodyIsBounded()

    json = parseJsonStrictly()
    ensure json is object
    ensure json.active is BOOLEAN

    if json.active == false:
        fail BAD_OPAQUE_ACCESS_TOKEN

    validate trustedIssuerOrTrustedEndpointBinding
    validate exactResourceAudience
    validate accessTokenTypeAndExpiration
    validate metadataTypes/tenant/senderConstraints

    return verifiedPrincipalWithLeastPrivilegeAuthorities
```

This is **pseudocode**, not runnable Java syntax. Metadata beyond `active` is optional under RFC 7662, yet **if an RS needs it to make a safe decision, the contract must have a trusted source**; do not default-grant when missing.

### 16.2. Do not use exception strings to classify status

Internal error classes `CALLER_AUTH_ERROR`, `AS_TIMEOUT`, `MALFORMED_RESPONSE` can be maintained, but do not parse `exception.getMessage().contains("401")`. Use typed status from HTTP transport/exception mapping appropriately.

### 16.3. Do not return all metadata to the Client

Introspection responses can contain `sub`, `client_id`, `aud`, roles, or PII. The RS uses metadata to decide; do not automatically expose the entire principal under a public `/debug/me`.

## 17. AS HTTP status and RS status are two different things

```mermaid
sequenceDiagram
    participant Client as OAuth Client
    participant RS as Tasks Resource Server
    participant AS as Authorization Server

    Client->>RS: GET /api/tasks, Bearer T
    RS->>AS: POST /introspect(T), Basic RS credentials

    alt AS returns HTTP 200, active=false
        AS-->>RS: HTTP 200 {"active":false}
        RS-->>Client: HTTP 401 invalid_token
    else AS rejects RS credential
        AS-->>RS: HTTP 401 (RS client unauthorized)
        RS-->>Client: Fail closed; status by safe error mapping
    else AS returns active true but scope is insufficient
        AS-->>RS: HTTP 200 {"active":true,"scope":"tasks:read"}
        RS-->>Client: HTTP 403 insufficient_scope on DELETE
    end
```

**Do not create a single metric named `oauth_401_total` mixing AS 401 and RS 401**. Use an `emitter=AS|RS|EDGE` label or separate metrics, with bounded cardinality.

### 17.1. 401 for invalid token

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

This is a Bearer authentication failure from the RS to the Client, not the HTTP status of the AS introspection call.

### 17.2. 403 for insufficient scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:delete"
```

Applies when the token is valid but lacks the required authority. Business object denials can return 403 or safe 404 depending on domain policy.

### 17.3. 503 can fit AS outages

When the AS times out / returns 5xx and the RS has no valid verified cache, it can return `503 Service Unavailable` if the error contract requires it so the Client distinguishes a dependency outage from an invalid token. **Default Spring Security does not necessarily map every introspection timeout to 503 automatically**; exception translation must be wired and tested.

Do not turn dependency failures into "token revoked" or pass requests through just to increase uptime.

## 18. Fail closed is the most important invariant

Suppose the transport returns an exception:

```java
// PHẢN VÍ DỤ - KHÔNG SỬ DỤNG
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return fakeAuthenticatedAdminPrincipal();
}
```

This is a severe security bug: during an AS outage, any Bearer token (even forged ones) could be granted privileges.

### 18.1. Rules

- `active=false` → reject.
- Malformed JSON → reject.
- AS 401/403 for RS → reject/fail closed.
- AS 5xx/timeout/TLS failure → reject/fail closed if no valid verified cache exists.
- Cached principal past `exp` or revocation TTL → **do not** use.
- Do not create a principal from an HTTP response merely because status is 200.
- Do not catch all exceptions and `return null` or `permitAll`.

### 18.2. A circuit breaker is not a permission grant

A circuit breaker can stop calling the AS when the AS is failing, but when the circuit is open it must **return unverifiable** or use valid verified cached evidence. There is no "circuit open => skip introspection, allow".

### 18.3. Retries do not replace authentication

If the third retry still times out, the conclusion remains **no valid evidence**. Bounded retries, backoff, and circuit breakers only protect availability; they do not grant additional scope.

## 19. Response size, time budget, and memory safety

A custom HTTP client must defend against both **AS bugs** and **abnormal responses** (reverse proxy returning a large HTML page, AS bug, compromised endpoint).

### 19.1. Limiting response body

For example, a contract sets the maximum introspection body to **16 KiB** for the Tasks API; this is an illustrative number, not an RFC limit. If the response exceeds the limit, abort reading/close the stream and fail closed; do not put the raw body into logs.

```text
max_response_bytes = 16384
if receivedBytes > max_response_bytes:
    close response stream
    record RESPONSE_TOO_LARGE
    fail verification
```

`HttpResponse.BodyHandlers.ofString` in the JDK example **does not enforce this byte limit automatically**; a corresponding bounded stream/subscriber/parser must be used.

### 19.2. Limiting response JSON complexity

Do not accept deeply nested metadata, collections with millions of elements, or overly long strings if unnecessary. Configure parser limits and schema validation, especially when AS responses pass through proxies or contain extensible claims.

### 19.3. HTTP compression

A compressed response may be small on the wire yet expand massively upon decompression. If compression is enabled, bound **decoded bytes** and reasonable ratios, not just `Content-Length`.

### 19.4. Thread/connection pool

Synchronous introspection in Servlet requests can occupy threads until the HTTP call finishes. Increasing AS latency increases waiting threads/connections, easily causing queueing/cascading failures. Balance:

```text
Max concurrently authenticated requests
≈ incoming arrival rate * average introspection waiting time
```

This is an approximate Little's Law for a steady stage, not a formula for automatically picking max pool size. In practice, account for cache hits, request bursts, timeouts, retries, and load shedding.

### 19.5. Connection pool must be bounded

- Max total connections/host.
- Connection acquisition timeout.
- Idle connection eviction, keep-alive policy.
- TLS session lifecycle.
- Max in-flight introspection requests.
- Metrics for pool wait/acquisition failures.
- Do not let 1000 concurrent requests open 1000 sockets when the AS is slow.

## 20. Timeout: connect, read/response, pool-acquisition, and total deadline

| Parameter | Solves | Does not solve |
|---|---|---|
| DNS resolution policy | Failure/latency resolving AS. | Does not guarantee redirect/trust by itself. |
| Connect timeout | Waiting too long for TCP connection. | Does not guarantee AS returns responses quickly. |
| TLS handshake timeout/policy | Slow/failed TLS channel verification. | Does not verify token metadata. |
| Pool acquisition timeout | Not waiting indefinitely on connection pool. | Does not replace total request budget. |
| Response/read timeout | AS slow or stops sending response. | Does not create retries/bulkhead by itself. |
| Overall deadline | Bounds total validation time. | Does not replace authentication evidence. |
| Retry budget | Avoids storms/unbounded duration. | Does not turn an invalid token active. |

### 20.1. Example budget allocation

Suppose the Tasks API targets `<500 ms` p99 request latency. If introspection alone times out at 3 seconds, the p99 target cannot be met during a cache-miss outage. Allocate timeouts, caching, and capacity based on actual SLOs.

Do not copy `2s/3s` into production without measuring AS latency, network RTT, backend latency, and peak concurrency.

### 20.2. Retries add latency

Three attempts at 2 seconds each can take over 6 seconds before counting backoff. Retries need a total deadline, not just per-attempt timeouts.

### 20.3. InterruptedException/cancellation

With synchronous `HttpClient.send`, handle `InterruptedException` by restoring the interrupt flag at the appropriate layer or propagating per contract; do not swallow interrupts and continue granting a principal.

### 20.4. Connection leaks

If using a streaming response handler to enforce body size, ensure the body stream is closed even when the parser throws; otherwise, the connection pool can drain. Test file descriptor/socket counts under malformed/timeout load.

## 21. HTTP redirects, DNS, and egress security

### 21.1. Redirects are failures by default

An introspection endpoint returning 301/302/307/308 requires review. With the Bearer token in the body and RS credentials in headers, **do not automatically follow redirects to another host**. Only change the URL after trusted AS configuration is re-verified.

### 21.2. DNS resolution and host allowlist

Simply checking `url.startsWith("https://auth.example.com")` can be bypassed by `https://auth.example.com.attacker.test`. Check exact URI scheme/hostname and deployment trust policy; egress/proxy/AS DNS systems must defend against SSRF/DNS rebinding per the threat model.

### 21.3. Is certificate pinning always mandatory?

No. TLS certificate chain/hostname verification with an appropriate truststore and PKI policy is foundational. Pinning can reduce certain risks but increases outage risk during certificate rotation; if pinning is used, a separate lifecycle/backup plan is needed.

### 21.4. Proxy authentication

If the RS calls the AS via an HTTP proxy, the proxy may require separate credentials; do not mix proxy credentials with AS introspection credentials. HTTPS tunnels must authenticate the destination and not leak tokens at unauthorized proxies per the trust model.

### 21.5. Request headers must not be logged in full

APM/HTTP logging interceptors, verbose curl, test recorders, and reverse proxies can log `Authorization` and body `token`. Log only method, **allowlisted host alias**, HTTP status, latency, and request ID; do not log raw headers/body.

## 22. Sender-constrained access tokens and limits of HTTP introspection

A DPoP/mTLS-bound token may return `active=true` with `cnf` metadata from AS introspection. But the RS must still verify the **proof/key/certificate binding** from the Client→RS request.

### 22.1. DPoP

In DPoP, the proof requires signature, key thumbprint binding, `htm`/`htu`, `iat`, `jti`, `ath`, and nonce/replay policy per profile. **The RS→AS HTTP introspection client does not automatically verify DPoP proofs** merely because it sent the token and read metadata.

### 22.2. mTLS-bound tokens

If an access token is bound to a Client certificate, the RS must have verified certificate context matching the token binding. If TLS terminates at a gateway, forwarded certificate headers may only be trusted over an authenticated trusted hop with header sanitization.

### 22.3. When Bearer token replay must be prevented

Opaque tokens do not automatically prevent replay just because their contents cannot be read; any bearer presenter holding the token can still call the API. Sender-constrained tokens, short token TTLs, AS revocation, and anomaly detection provide distinct layers of protection.

## 23. Multi-issuer/tenant: do not build dynamic introspection URLs from tokens

A custom introspector sometimes needs to support two ASs:

```text
AS-A: https://auth-a.example.com/oauth2/introspect
AS-B: https://auth-b.example.com/oauth2/introspect
```

Do not do:

```text
POST /api/tasks
X-Introspection-URL: https://attacker.test/introspect
Authorization: Bearer T

RS: send T to X-Introspection-URL
```

This is exfiltration/SSRF.

### 23.1. Trusted routing

- Trusted issuer registry from configuration/IAM.
- Tenant routing based on **already-authenticated** information.
- Separate credentials per AS.
- TLS/host allowlist per endpoint.
- Cache keys containing issuer/tenant/recipient context.
- AS metadata response scoped to the authenticated introspection caller's permissions.
- Do not send the same T sequentially to every AS until one returns `active=true`.

### 23.2. Opaque tokens lack an unambiguous issuer to decode

Because an opaque token is a reference/handle, the RS should not parse substrings to guess the issuer unless the AS provides a trusted, tightly controlled format/routing contract. Prefer tenant/resource context from verified routing or separate AS designs.

### 23.3. Do not use one Basic HTTP client for multiple ASs

A client with AS-A's Basic credentials sending requests to AS-B can leak secrets and break caller authentication. Separate HTTP clients/credentials by trust domain.

## 24. Audit and observability of outbound HTTP calls

Information that can be logged:

| Field | Purpose |
|---|---|
| `request_id` | Correlate Client→RS→AS requests. |
| `resource_server` | Identify which RS instance/service. |
| `issuer_partition` | Trusted AS identifier from config, not raw dynamic URL. |
| `introspection_http_status` | Distinguish AS 200/401/403/429/5xx. |
| `active_result_class` | `ACTIVE`/`INACTIVE` when status 200 + valid JSON. |
| `duration_ms` | Latency of entire outbound call. |
| `connect_timeout_count` | Network incidents. |
| `pool_acquisition_wait_ms` | Pool exhaustion. |
| `response_size_class` | Detect oversized responses. |
| `cache_source` | HIT/MISS/STALE_REJECTED. |
| `authz_denied_reason_class` | Wrong aud/scope/object. |

Example safe log:

```json
{
  "event": "oauth.introspection_http_result",
  "request_id": "req-test-401",
  "resource_server": "tasks-api",
  "issuer_partition": "auth-main",
  "as_http_status": 401,
  "outcome": "CALLER_AUTH_FAILURE",
  "latency_ms": 36,
  "cache_source": "MISS"
}
```

**Do not** put raw access tokens, token tails/prefixes, Basic credentials, full response bodies, `sub`/email, full IPs, or token fingerprints into metric labels.

### 24.1. Protected fingerprint

If forensic correlation truly needs to identify the same token across requests, consider an HMAC fingerprint with a dedicated key, retention, and access control. Fingerprints can still link requests/users and are unsuitable for public metric labels.

### 24.2. HTTP wire logging

Libraries may enable request/response tracing; **redact both outbound body token and Authorization header**. Masking only the header while logging `token=...` in the form body still leaks the bearer credential.

### 24.3. Correlation ID

`X-Request-ID` or standard trace headers can be propagated to the AS per contract, without putting raw user/tenant PII into unprotected trace baggage. The AS must also sanitize bodies and Basic auth logs.

## 25. Why not cache every HTTP response automatically?

A custom HTTP client can be wrapped in a cache to avoid calling the AS repeatedly. However, not all responses share the same semantics:

```text
HTTP 200 {"active":true}  -> verified positive result theo policy
HTTP 200 {"active":false} -> confirmed inactive, có thể negative-cache bounded
AS HTTP 401/403            -> RS caller auth issue, không cache như token inactive
AS HTTP 429/5xx/timeout    -> dependency failure, không cache như token inactive
HTTP 200 malformed JSON    -> protocol failure, không cache như token inactive
```

### 25.1. Positive caching

Cache verified principal/metadata with a TTL not exceeding remaining `exp` and the revocation staleness budget. Even on a cache hit, the Resource Server still must check audience, scope, and tenant/authorization per policy.

### 25.2. Negative caching

Only consider negative caching for **confirmed `active=false`** with bounded TTL and cardinality. Attackers can send millions of distinct fake tokens to cause memory DoS if every negative response is cached.

### 25.3. Cache key

Do not use the raw token. A protected HMAC digest of the token combined with issuer/RS audience/trust context can be used. A cache entry the Billing introspection caller is allowed to see is not automatically valid for the Tasks caller.

### 25.4. Expiry vs revoke

- `exp` is the token deadline.
- `revoked` is a token/grant invalidated early.
- The RS cache may still hold a positive entry after AS revoke commit.
- The AS token store/replicas may also have lag.

To guarantee "revocation takes effect in at most X seconds", measure the **end-to-end revoke propagation SLO**, not just `/revoke` returning HTTP 200.

## 26. Revocation propagation: the HTTP client cannot guarantee it instantaneously

An active token may be revoked by the AS after the RS has cached the introspection result.

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Security Admin
    participant AS as Authorization Server
    participant RS as Resource Server
    participant Cache as RS Verified Cache
    Admin->>AS: Revoke access token T
    AS->>AS: Commit revoked state
    AS-->>Admin: Revoke processed
    Note over Cache: Có thể còn cache active=true
    RS->>Cache: Lookup T
    Cache-->>RS: Cached active=true (TTL còn)
    Note over RS: Có thể còn chấp nhận theo budget cache
    AS-->>Cache: Invalidation/version event, nếu có
    RS->>Cache: Lookup T sau invalidation
    Cache-->>RS: Miss/tombstone
    RS->>AS: POST introspect(T)
    AS-->>RS: active=false
    Note over RS: Từ chối token
```

### 26.1. Do not equate revoke commit with RS denial

A proper HTTP client can query the AS immediately, but **RS positive cache**, **AS internal cache**, **database replica lag**, and event propagation all affect when all RSs begin rejecting T.

### 26.2. An example of a revocation SLO

If a product requires "a revoked token must be blocked by all RSs within 5 seconds", this is a **system-specific requirement**, not an RFC 7662 default. Measure from **AS authoritative revoke commit** to **the last RS stopping token acceptance**, across all regions.

### 26.3. Stale-write race

```text
T0: RS-A bắt đầu introspection T trên AS replica (active=true).
T1: AS commit revoke(T), version=12.
T2: Event invalidation xóa cache(T).
T3: AS response cũ active=true/version=11 về RS-A.
T4: RS-A ghi active=true cũ vào cache nếu không có fencing.
```

Solutions may need token/grant versions, epochs, tombstones, compare-and-swap, or appropriate authoritative channels. Do not assume `DEL Redis key` is enough.

### 26.4. When an AS outage coincides with revocation

If an RS `active=true` cache is still valid per policy, the RS **may** continue accepting the token within the allowed budget; however, extremely sensitive actions may require fresh on-demand verification. This tradeoff must be threat-modeled, not decided via a YAML line `allow-stale=true`.

## 27. Cache stampede and single-flight introspection

A token T may be presented across hundreds of concurrent requests. If the RS cache just expired, 500 threads could call the AS simultaneously:

```text
500 simultaneous API requests for T
  -> 500 cache misses
  -> 500 outbound HTTP POST /introspect
  -> AS connection pool exhaustion
  -> more timeouts/retries
  -> cascading failure
```

### 27.1. Single-flight/coalescing

You can limit to one in-flight introspection per **trusted token cache key**, so other requests wait on the result within a deadline.

### 27.2. Do not share results across trust domains

If Tasks/Billing introspection callers have different metadata views, the single-flight key also needs recipient/issuer context. Do not use `rawToken` alone as a global key and return Billing's metadata to Tasks.

### 27.3. Bounded waiter count

An overly hot token can still be abused to make many requests wait on the same Future. Limit in-flight/queue/waiters, timeouts, and rate limits. Do not let a single Client exhaust the thread pool of the entire RS.

### 27.4. Reading results after cancellation

If the requesting Client disconnected, do not assume the AS response must still be cached; depending on policy, the shared flight may complete, while avoiding races and stale writes upon revocation.

### 27.5. Negative caching against token enumeration DoS

If an attacker sends 100,000 different token strings, single-flight for the **same token** helps little. Global per-client/IP/risk rate limits and cache admission policies are needed; never print token strings to logs.

## 28. Retry matrix for HTTP introspection

| Situation | Retry immediately? | Reason |
|---|---|---|
| HTTP 200 `active=false` | **No**. | Authoritative token-state result already returned by AS. |
| HTTP 200 `active=true`, full metadata | **No**. | Result obtained; proceed to authorization. |
| AS HTTP 400 malformed form | **Do not auto-retry identically**. | Fix encoder/request contract. |
| AS HTTP 401/403 caller auth | **Do not loop indefinitely**. | Credentials/permissions may be wrong; needs rotation/ops. |
| AS HTTP 429 | May retry **bounded** if budget/`Retry-After` fits. | AS is throttling; immediate retry may worsen load. |
| AS HTTP 500/502/503 | May retry briefly, with backoff/circuit breaker. | Transient dependency failure, must obey deadline. |
| Connect timeout | May retry bounded if trusted endpoint and policy permit. | No token-state result; avoid retry storms. |
| Read timeout | Must consider idempotency/side effects of introspection implementation. | Do not assume zero side effects at the AS. |
| TLS certificate/hostname mismatch | **Do not retry with TLS disabled**. | Trust issues are not solved by disabling verification. |
| JSON malformed/schema mismatch | **Do not loop indefinitely**. | Likely bug/protocol error; needs investigation. |
| Wrong audience/issuer | **No**. | Resource policy rejected; retrying will not forge audience. |
| Token expired/revoked | **No**. | Client must refresh/reauthorize per grant, not loop requests. |

### 28.1. Introspection is read-like yet still has cost

The protocol request is not meant to mutate token state, but the AS may log/audit/rate-limit each call. Infinite retries still have operational side effects and can overload the AS.

### 28.2. Backoff and jitter

When multiple RSs encounter AS failures simultaneously, fixed retry intervals cause a **thundering herd**. Use exponential backoff with jitter and a total time budget, bounding concurrent retries.

### 28.3. Do not retry to "another AS that returns active=true"

If a token belongs to AS-A, sending it to AS-B to see who recognizes it is not valid HA and can leak bearer tokens. Failover is only allowed among **trusted endpoints of the same issuer/auth domain** with matching contracts and credentials.

## 29. Rate limits and `Retry-After` on the introspection endpoint

The AS may protect the endpoint with rate limiting per RS Client identity.

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"error":"slow_down"}
```

This snippet is a **vendor/profile HTTP example**, not a mandatory RFC 7662 response body. `Retry-After` can be seconds or an HTTP date per HTTP semantics.

### 29.1. What must the RS do?

- Do not treat HTTP 429 as confirmed `active=false`.
- Do not return an authenticated principal on a cache miss.
- Throttle new introspection calls within budget.
- Use a verified cache if still valid/compliant with policy.
- If unable to verify, fail closed.
- Record AS throttling metrics and alert on capacity/dependency.

### 29.2. Clients should not react with a refresh storm

If the RS returns 503 due to AS throttling, the OAuth Client should not immediately refresh tokens dozens of times. At the token endpoint, the AS may also apply rate limits, causing a cascade.

### 29.3. Balancing preloading/caching

Do not pre-introspect millions of unpresented tokens just to "warm cache" while the AS is throttling. Cache policies must respect privacy/retention and avoid unnecessary background traffic.

## 30. Pool isolation and bulkhead

A Java application may call many dependencies: introspection AS, tasks database, payment service, analytics. **Isolate resources** that could cause cascades.

### 30.1. Dedicated HTTP client for introspection

- Endpoint and Client authentication scoped to a single trusted domain.
- Dedicated connection pool and timeouts.
- Dedicated circuit breaker/bulkhead.
- Dedicated latency/outcome metrics.
- Independent secret rotation/redeployment.

### 30.2. Do not let introspection exhaust the API thread pool

When the AS is slow, many unauthenticated requests concurrently can tie up servlet threads. Countermeasures: request admission, rate limiting, bounded HTTP client pools, bulkheads, and controlled short caching.

### 30.3. Do not use a shared Basic auth interceptor

If a default HTTP client attaches Basic credentials to **every outbound call**, a request calling an arbitrary URL can leak the RS Client secret. Use qualified clients with explicit base URIs/allowlists.

### 30.4. ThreadLocal and security context

In the Servlet stack, Spring Security manages the security context per request. If a custom introspector runs in a separate executor, do not copy `SecurityContextHolder` and assume an authenticated identity exists before token verification completes. Separate transport correlation context from authorization context.

## 31. Where do exceptions come from in Spring?

A custom HTTP client has many exception categories:

- HTTP 4xx/5xx responses with status codes.
- Network/DNS/connect exceptions.
- SSL/TLS handshake/trust exceptions.
- Request timeout/cancellation.
- JSON parsing/response schema exceptions.
- Domain validation exceptions after parsing `active=true`.

### 31.1. Do not catch `Exception` and lump everything into "invalid token"

```java
// PHẢN VÍ DỤ
try {
    return introspect(token);
} catch (Exception ex) {
    throw new BadOpaqueTokenException("Token revoked");
}
```

Expired AS certificates or wrong Client secrets would be misreported as revoked tokens. This makes incidents harder to diagnose and may cause Clients to refresh/re-login futilely.

### 31.2. Do not catch and return a fake principal

```java
// PHẢN VÍ DỤ NGHIÊM TRỌNG
catch (Exception ex) {
    return authenticatedPrincipal("guest", "SCOPE_tasks:read");
}
```

This is **fail-open**.

### 31.3. Classification should be based on typed outcomes

At the transport layer, **internal outcome classes** can be kept:

```text
ACTIVE_VERIFIED
INACTIVE_CONFIRMED
CALLER_AUTH_ERROR
MALFORMED_INTROSPECTION_REQUEST
THROTTLED
DEPENDENCY_5XX
CONNECT_TIMEOUT
RESPONSE_TIMEOUT
TLS_TRUST_ERROR
BAD_RESPONSE_SCHEMA
OVERSIZED_RESPONSE
WRONG_AUDIENCE
WRONG_ISSUER
EXPIRED_OR_WRONG_TYPE
```

These are not exact Spring exception names; they form a **self-defined taxonomy for telemetry and safe error mapping**.

### 31.4. Spring Security exception names may vary by version

You may encounter `BadOpaqueTokenException`, `OAuth2IntrospectionException`, `OAuth2AuthenticationException`, or HTTP client exceptions. **Do not build production handlers on message strings** or assume one class is always thrown for all errors; test on your locked version.

## 32. Mapping outbound failures to API responses

| HTTP client outcome | RS authentication state | Usually appropriate response to Client |
|---|---|---|
| `active=false`. | Unauthenticated/invalid token. | **401** Bearer `invalid_token`. |
| Missing Bearer on protected endpoint. | No credentials. | **401**, possibly `WWW-Authenticate: Bearer`. |
| Malformed Bearer transport. | Invalid request/credential. | **400 `invalid_request`** or resolver/contract behavior. |
| `active=true`, missing scope. | Authenticated but forbidden. | **403 `insufficient_scope`**. |
| `active=true`, object policy deny. | Authenticated but forbidden. | **403** or safe 404 per domain. |
| AS HTTP 401/403 for RS. | Unable to verify due to caller config/permission. | Fail closed; may map to **503** per contract. |
| AS 429/5xx/timeout/TLS. | Unable to verify. | Fail closed; may map to **503** per contract. |
| AS HTTP 200 malformed JSON. | Unable to verify per protocol. | Fail closed; dependency/protocol error per contract. |
| Wrong audience/issuer/token type. | Token not accepted by RS. | Usually **401 invalid_token**, per policy. |

**There is no guarantee that default Spring Security automatically turns every AS HTTP 5xx into an RS HTTP 503.** If the Client needs to distinguish invalid tokens from dependency outages, custom exception handling/failure mapping matching the Spring version and integration tests are required.

### 32.1. Bearer challenges must not leak internals

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Do not add `error_description` containing full AS URLs, Client secrets, user emails, or detailed revocation timestamps.

### 32.2. Public responses and protected audits differ

The Client only needs to know the request was rejected and how to recover safely. Operators/SREs need AS status, transport category, latency, and config version. The AS security team has authorization to inspect deeper token/grant audits.

## 33. Testing HTTP requests with `MockRestServiceServer`

With `RestTemplate`, Spring Test provides `MockRestServiceServer` to **verify outbound requests at the HTTP client abstraction layer** without opening real sockets.

Test example structured for Spring Security 6.x having `NimbusOpaqueTokenIntrospector(String, RestOperations)`:

```java
package example.tasks.security;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class IntrospectionHttpClientTest {

    @Test
    void inactiveResponseRejectsToken() {
        String endpoint =
            "https://auth.example.test/oauth2/introspect";

        RestTemplate restTemplate = new RestTemplate();
        MockRestServiceServer server =
            MockRestServiceServer.createServer(restTemplate);

        server.expect(requestTo(endpoint))
            .andExpect(method(HttpMethod.POST))
            .andRespond(withSuccess(
                "{\"active\":false}",
                MediaType.APPLICATION_JSON
            ));

        var introspector = new NimbusOpaqueTokenIntrospector(
            endpoint, restTemplate
        );

        assertThrows(
            BadOpaqueTokenException.class,
            () -> introspector.introspect("synthetic-token")
        );

        server.verify();
    }
}
```

**Limitations:** This test only checks the delegate's protocol parser and request method against a fake HTTP response. It **does not verify AS Client Basic authentication**, as the illustrative `restTemplate` has no credentials attached. In a real application, test Basic/mTLS per AS profile and TLS/network integration separately.

### 33.1. Testing form-encoded bodies

Assertions can be added at the test server for:

```text
Content-Type: application/x-www-form-urlencoded
Form field token == exact original token
Optional token_type_hint == access_token
```

Test with tokens containing `+`, `/`, `=`, `&` to catch encoding bugs. **Do not print raw production tokens in assertion failures**; use synthetic strings.

### 33.2. Testing Basic auth

The mock AS should check test-only RS Client ID/secret; use request matchers for the `Authorization` header per client config without logging the full header. Test credentials with special characters to ensure RFC 6749 encoding compliance.

### 33.3. Testing no redirect following

Mock AS returns HTTP 302/307 with `Location: https://attacker.test/introspect`. Verify the transport **does not send the token/Basic credential** to another host and the request fails closed.

### 33.4. Testing size limits

Fake AS returns a JSON response larger than the cap. Introspection must reject/close the stream, not attempt to parse the whole body, and not log the body.

## 34. Integration testing over real TCP with a fake AS

`MockRestServiceServer` is suitable for testing `RestTemplate` internals, but does not prove real-world DNS/TCP/TLS, connection pools, redirects, and proxies.

Use a local fake HTTP server (such as WireMock, MockWebServer, or equivalent), running the RS with a test-only endpoint:

```text
Resource Server
    spring.security.oauth2.resourceserver.opaquetoken.introspection-uri
        = https://trusted-local-mock-as.test/introspect
        (or controlled localhost HTTP in test-only environment)

Fake AS
    checks POST + form token + authorized RS credentials
    returns planned status/body/latency
```

**Test-only localhost HTTP** can be used when there are no real credentials/tokens, but production configuration must use HTTPS/trusted TLS. Do not carry TLS verification bypasses from tests into production.

### 34.1. Verifying real requests go through the filter

Send:

```http
GET /api/tasks/me HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_TEST_TOKEN
```

Verify:

- `SecurityFilterChain` matches the route.
- Bearer token filter extracts the token.
- RS sends POST to the exact introspection URL.
- Fake AS receives proper Client authentication + form token.
- RS parses `active` and metadata accurately.
- Controller runs only when both token and authorization pass.

### 34.2. `spring-security-test.opaqueToken()` vs raw Bearer HTTP tests

The `opaqueToken()` MockMvc request post-processor creates a **simulated authenticated principal**, helping test scope/request authorization. It **does not guarantee the custom HTTP client actually called the AS**. To verify the HTTP call, use a raw `Authorization: Bearer T` with a mock AS or HTTP transport test.

### 34.3. Checking startup configuration

A custom `OpaqueTokenIntrospector` bean may replace default auto-configuration. Test that the Spring context injected the right bean/URI/client credentials/call timeouts, not merely that `application.yml` contains `introspection-uri`.

### 34.4. TLS/mTLS tests

For production ASs requiring TLS/mTLS, integration tests need to verify certificate chain/hostname trust and Client certificate binding. A plaintext mock server cannot prove a secure production handshake.

## 35. HTTP status test suite for the fake AS

```text
A. 200 {"active":true, "aud":"Tasks", "scope":"tasks:read"}
B. 200 {"active":false}
C. 200 {"active":"true"}
D. 200 {} / null / array
E. 200 HTML (Content-Type:text/html)
F. 200 JSON body exceeding size cap
G. 400 malformed request
H. 401 invalid RS client credentials
I. 403 RS not authorized to introspect
J. 404 incorrect endpoint
K. 405 wrong HTTP method
L. 429 Retry-After: 2
M. 500 / 502 / 503
N. TCP connection refused
O. TLS certificate invalid/hostname mismatch
P. Connect/read/request timeout
Q. 302 Location: attacker host
R. 200 active=true, audience Billing
S. 200 active=true, token expired
T. 200 active=true, scope missing
U. 200 active=true, enough scope, wrong tenant/object
```

**Expected:** A may be permitted after full policy checks; B invalid token; C–Q fail closed by group; R/S rejected by RS validation; T/U rejected by authorization/domain policy. Do not write `if status == 200 -> allow`.

## 36. 64-test matrix for Custom Introspector HTTP clients

| # | Group | Scenario | Expected outcome to verify |
|---|---|---|---|
| 1 | Transport | RS sends **POST** to the right trusted introspection URI. | Exact URL and method. |
| 2 | Transport | Form body has `token` exact value. | AS receives token intact, unchanged. |
| 3 | Transport | Token contains `+`. | Encoded as `%2B`, AS decodes properly. |
| 4 | Transport | Token contains `/` or `=`. | Accurate form encoding/decoding. |
| 5 | Transport | Token contains `&`. | Not split into another form field. |
| 6 | Transport | Optional `token_type_hint` absent. | AS still processes per contract. |
| 7 | Transport | `token_type_hint` is sent. | Hint is not treated as type proof. |
| 8 | Transport | Wrong `Content-Type`. | Test fails or AS rejects safely. |
| 9 | Transport | Client token in URL query. | RS does not use credential-leaking paths. |
| 10 | Transport | Introspection URI supplied by request header. | Attacker cannot pick AS host. |
| 11 | Transport | URI has forged hostname prefix. | Exact trusted-host validation rejects. |
| 12 | Transport | HTTP scheme in production. | Startup/config validation rejects. |
| 13 | Transport | 302 to attacker host. | Does not follow or send token/secret. |
| 14 | Transport | 307 redirect preserving POST/body. | Does not follow redirect by default. |
| 15 | Client auth | Valid RS Basic credentials. | AS accepts and allows introspection. |
| 16 | Client auth | Client ID contains `+`. | OAuth Basic encoding complies with contract. |
| 17 | Client auth | Secret contains `:`/`&`. | AS verifies credentials properly. |
| 18 | Client auth | AS requires mTLS, RS sends only Basic. | Fail closed; config/profile test catches. |
| 19 | Client auth | AS returns HTTP 401. | Caller auth error, do not treat token as inactive. |
| 20 | Client auth | AS returns HTTP 403. | Caller permission error, fail closed. |
| 21 | Client auth | Secret rotates mid-rollout. | No fail open, proper alert/rollout. |
| 22 | AS response | HTTP 200, Boolean `active=true`. | Passes parsing; continues policy checks. |
| 23 | AS response | HTTP 200, Boolean `active=false`. | Reject token, no principal. |
| 24 | AS response | String `active="true"`. | Reject malformed response. |
| 25 | AS response | Missing `active`. | Do not default true. |
| 26 | AS response | `active=null`. | Reject protocol/schema. |
| 27 | AS response | JSON array instead of object. | Reject schema. |
| 28 | AS response | HTML body/invalid content-type. | Reject, no login redirect. |
| 29 | AS response | Empty response body. | Reject protocol failure. |
| 30 | AS response | Body exceeds `max-response-bytes`. | Abort/close, no memory DoS. |
| 31 | AS response | Excessively deep JSON/huge metadata fields. | Parser limits and schema checks. |
| 32 | AS response | AS HTTP 400. | Transport/protocol failure; fail closed. |
| 33 | AS response | AS HTTP 404/405. | Wrong URI/method, fail closed. |
| 34 | Dependency | AS HTTP 429. | Throttled, do not negative-cache as inactive. |
| 35 | Dependency | AS HTTP 500/502/503. | Fail closed, bounded retry. |
| 36 | Dependency | DNS failure. | Fail closed, alert network. |
| 37 | Dependency | TCP connect timeout. | Bounded wait, no principal. |
| 38 | Dependency | Read/response timeout. | Bounded wait, no stale permit. |
| 39 | Dependency | Expired TLS cert. | Fail closed, no trust-all. |
| 40 | Dependency | TLS hostname mismatch. | Fail closed, do not disable hostname verify. |
| 41 | Dependency | Connection pool exhausted. | Bounded queue/wait and deny or 503. |
| 42 | Dependency | 500 concurrent cache misses. | Single-flight/bulkhead handles load. |
| 43 | Dependency | Circuit open. | Do not create authenticated principal on your own. |
| 44 | Dependency | Retry exceeds deadline. | Requests terminate cleanly. |
| 45 | Dependency | Retry on `active=false`. | Do not retry. |
| 46 | Trust | Token `active=true` aud Billing at Tasks. | Reject wrong audience. |
| 47 | Trust | Audience has `.attacker.test` URL prefix. | Exact match rejects. |
| 48 | Trust | Metadata missing `aud` per contract. | Reject or equivalent verified binding. |
| 49 | Trust | Untrusted issuer. | Reject. |
| 50 | Trust | Refresh token presented as access token. | Reject token type. |
| 51 | Trust | Expired token yet old `active=true` in cache. | Reject expiration. |
| 52 | Trust | DPoP-bound token missing proof. | RS refuses. |
| 53 | Trust | mTLS-bound token missing cert binding. | RS refuses. |
| 54 | Trust | Missing `tasks:delete` scope. | 403 on DELETE. |
| 55 | Trust | Valid scope, object belongs to another tenant. | Domain deny 403/safe 404. |
| 56 | Cache | HTTP 200 active false bounded negative-cached. | No permit, right TTL/size. |
| 57 | Cache | AS timeout cached as inactive. | Test fails; fix classification. |
| 58 | Cache | Positive TTL exceeds `exp`. | Test fails; do not extend token. |
| 59 | Cache | Positive TTL exceeds revoke SLO. | Propagation test fails. |
| 60 | Cache | Stale write after AS revoke invalidation. | Version/tombstone/fencing prevents. |
| 61 | Privacy | HTTP logs contain outbound form `token=...`. | Redaction test blocks leak. |
| 62 | Privacy | HTTP logs contain `Authorization: Basic ...`. | Redaction test blocks secret. |
| 63 | Test | MockMvc `opaqueToken()` passes while HTTP client is broken. | Raw Bearer + mock AS integration catches bug. |
| 64 | E2E | Issue → introspect active → revoke → multi-region RS deny. | Measure end-to-end revocation SLO. |

### 36.1. Verify each layer, not just the HTTP status code

An integration test should verify:

- **AS request count** (0 if no Bearer, 1 if cache miss and no retry).
- HTTP method/URI and **form encoding**.
- RS authentication to the AS.
- Strict response type/body validation.
- Whether token principal/authorities are created.
- Route + domain object authorization.
- Latency budget, retries, circuit breaker.
- No tokens/Client secrets in logs/traces.
- Revoke consistency after cache invalidation.

### 36.2. Do not use live tokens in unit tests

Use `synthetic-token-T` with a test-controlled mock AS. Do not put production tokens/RS secrets into assertion errors, snapshot tests, or CI logs.

## 37. Case study A — Token with `+` sign mis-encoded in form

### 37.1. Context

The AS issues an opaque token containing `+`. A developer builds the form manually using `"token=" + rawToken`.

### 37.2. Symptom

The AS receives the token string with a space instead of `+` and returns `active=false`. Dashboards report the token as revoked even though the real token is active.

### 37.3. Root cause

`application/x-www-form-urlencoded` decodes `+` as a space. The body was not escaped.

### 37.4. Fix

Use `URLEncoder.encode(rawToken, UTF_8)` or an appropriate Spring form converter; do not normalize the token. Test `+`, `&`, `=`, `/`, and Unicode if permitted by the AS contract.

### 37.5. Lesson

**HTTP encoding bugs can look like invalid tokens.** Do not investigate AS revocation before checking the wire contract.

## 38. Case study B — Redirect leaks Bearer token and RS secret

### 38.1. Context

The AS just changed URLs. A proxy returns 307 Location to an unapproved host. The HTTP client is configured to auto-follow redirects along with the form body and Authorization header.

### 38.2. Impact

The raw token in the form body and RS Basic credentials **risk being sent to an untrusted host** if the client forwards them across redirects.

### 38.3. Fix

Do not auto-follow redirects on introspection. Use a trusted endpoint allowlist, block network egress outside the domain, review TLS/hostname, and rotate credentials if evidence of exposure exists.

### 38.4. Lesson

**An HTTP redirect is a trust-boundary change**, not just an ordinary 3xx response.

## 39. Case study C — AS changes secret, all tokens treated as invalid

### 39.1. Context

The AS rotates the RS introspection Client secret. RS pods have not yet reloaded/rolled out the new secret.

### 39.2. Symptom

`POST /introspect` receives HTTP 401 on every request. The RS may return 401/500/503 depending on handlers. Customers think access tokens all expired at once.

### 39.3. Root cause

**RS caller-authentication failure** with the AS, completely different from `HTTP 200 {"active":false}`.

### 39.4. Fix

- Check secret manager, deployment revision, and AS Client registration.
- Do not pass through protected APIs.
- Separate AS 401 from RS 401 in metrics.
- Run synthetic smoke tests after secret rotation.
- Do not log old/new secrets.

## 40. Case study D — AS timeout, retry storm exhausts Servlet threads

### 40.1. Context

The AS experiences a sudden p99 latency spike. Every protected API request calls introspection 3 times with no shared deadline.

### 40.2. Impact

The RS opens many HTTP connections, Servlet threads block, queues grow, the AS suffers heavier load, and Clients keep retrying.

### 40.3. Fix

Budget-aligned timeouts, bounded retries/backoff, connection pool, circuit breaker, bulkhead, rate limits, and short single-flight/verified caching. On cache misses when the AS cannot verify, **fail closed**.

### 40.4. Lesson

HTTP client resilience must be designed as **admission control**, not adding unbounded retries.

## 41. Case study E — Token revoked yet RS cache still holds `active=true`

### 41.1. Context

The AS commits revocation at 10:00:05. The RS has a 30-second positive cache TTL, whereas the security SLO requires rejection within 5 seconds.

### 41.2. Impact

A stolen access token can continue being used after revoke commit until the TTL expires or invalidation arrives.

### 41.3. Fix

SLO-aligned bounded TTL, versioned/tombstoned invalidation events, authoritative AS consistency, and per-region e2e tests. Sensitive actions may require fresh introspection.

### 41.4. Lesson

**A correct HTTP call cannot compensate for misconfigured cache staleness policy.**

## 42. Case study F — Client-controlled multi-tenant endpoint

### 42.1. Context

The RS deploys multi-AS and accepts `X-Tenant` from the Client to pick the introspection URI from an unverified mapping.

### 42.2. Risk

An attacker controls the tenant/URI or sends tokens into another trust domain, causing credential exfiltration or cross-tenant principal confusion.

### 42.3. Fix

Trusted AS registry, authenticated tenant context binding, separate Client credentials, exact issuer/audience verification, and cache partitioning. Do not use raw request headers to choose hosts.

## 43. Runbook when custom introspector HTTP calls fail

### Step 1 — Distinguish the failure source

Determine whether the API response came from **edge/WAF**, **Spring Security**, or a business controller. Record request ID, route template, status class, and deployment region; do not record the token.

### Step 2 — Check if the Spring chain actually calls the introspector

If the request has no Bearer or the route is `permitAll`/does not match the chain, the AS may never be called. Do not debug the HTTP client when the no-token path never reaches it.

### Step 3 — Check the trusted endpoint

Inspect the effective introspection URI from trusted config, profile/env overrides, TLS host, and certificate chain. Do not use a Client-supplied URL to retry.

### Step 4 — Check outbound request schema

Does the AS receive `POST`, form-encoded token, proper `Content-Type`, and valid Client authentication? Test with a synthetic token and sanitized logs.

### Step 5 — Classify the HTTP result

```text
HTTP 200 active=true  -> kiểm audience/scope/expiry tiếp
HTTP 200 active=false -> token không được AS xác nhận active
AS HTTP 401/403        -> RS Client credential/permission error
AS 429                 -> throttling
AS HTTP 5xx            -> dependency error
TLS/timeout/connection -> transport failure
JSON malformed         -> protocol failure
```

### Step 6 — Check timeouts/pool/circuit breaker

Observe p95/p99 latency, in-flight count, connection pool wait, retry rate, and circuit state. Distinguish connect timeout from read timeout and total timeout.

### Step 7 — Check response parsing/metadata

If AS HTTP 200 yet RS rejects, check Boolean `active`, response types, exact audience, issuer/trust, type/expiration, and authority mapping. Do not enable a permissive parser to pass mis-typed JSON.

### Step 8 — Check positive/negative cache

Inspect cache hit/miss/entry age, issuer/recipient partition, TTL, `exp`, and revocation consistency. Do not negative-cache AS outages as inactive.

### Step 9 — Recover safely

Fix Client secret/URL/network/TLS/AS capacity or perform a controlled rollback. **Do not disable certificate validation, change to `anyRequest().permitAll()`, or fabricate principals**.

### Step 10 — Smoke test after recovery

Use synthetic tokens: active, inactive, wrong audience, missing scope, AS timeout, revoked token. Assert no controller side effects on failures and proper HTTP challenge/mapping.

### Step 11 — Assess leaked information

If logs/APM contain `token=...` bodies, Authorization Basic headers, or redirects to the wrong host, handle per incident policy: restrict access, rotate/revoke credentials, check audits/retention, and notify owners per permissions.

### Step 12 — Postmortem

Record whether the root cause belonged to **HTTP transport**, **caller auth**, **AS state**, **resource policy**, **cache**, or **domain authorization**. Add regression tests and ownership for each control.

## 44. Code review checklist for custom HTTP introspection clients

1. Does the RS call **POST** on the exact RFC 7662 endpoint, without URL query?
2. Is the token form-encoded, rather than concatenating raw values?
3. Is `Content-Type` set properly?
4. Is `token_type_hint` treated strictly as a hint, not type proof?
5. Does RS Client authentication match the exact AS profile?
6. Are special chars in Basic credentials encoded/tested per RFC 6749?
7. Is the URI a trusted HTTPS endpoint, not taken from the request?
8. Does the HTTP client block redirects outside the trust boundary?
9. Is TLS certificate/hostname verification kept enabled?
10. If using mTLS/private_key_jwt, is the credentials/cert lifecycle sound?
11. Does the connection pool have bounded size and acquisition timeout?
12. Are there connect, response, and total time budgets?
13. Are response bytes/JSON complexity bounded?
14. Are there bounded retries, jitter/backoff, and circuit/bulkhead policies?
15. Are AS 429/5xx/timeouts classified separately from `active=false`?
16. Are AS HTTP 401/403 for the RS treated as caller-auth issues?
17. Is HTTP 200 `active` parsed as a strict Boolean?
18. Does `active=false` avoid creating an authenticated principal?
19. Is `aud`/`iss`/`exp`/`token_type` metadata checked per contract?
20. Is `scope` mapped to exact `SCOPE_` authorities and object policies?
21. Do AS outages/cache misses fail closed?
22. Is positive cache TTL bounded by `exp` and the revocation SLO?
23. Does negative caching only hold confirmed inactive entries with bounded cardinality?
24. Do cache/flight keys have safe issuer/recipient/tenant namespaces?
25. Are stale writes after revoke invalidation handled?
26. Are Bearer tokens in request bodies and Basic credentials in headers omitted from logs?
27. Are token metadata/PII omitted from error responses?
28. Are there unit tests for form encoding/client auth/status parsing?
29. Are there integration tests for raw Bearer → RS → mock AS?
30. Are there TLS/redirect/timeout/429/connection pool tests?
31. Are there e2e revoke propagation tests across multiple RS nodes?
32. Is there a dependency-version review for constructor/RestTemplateBuilder APIs?
33. When swapping implementations, is the exact trust/security contract preserved?
34. Are there runbooks/synthetic probes and clear on-call owners?

## 45. Common mistakes

| Mistake | Why it is wrong |
|---|---|
| “Opaque tokens must be decoded like JWTs to verify.” | Opaque tokens are references; introspection goes through an authoritative AS. |
| “HTTP 200 means the token is valid.” | HTTP 200 can contain `active=false`. |
| “AS HTTP 401 proves the token was revoked.” | The RS's Client credential may be wrong. |
| “`active=true` works for every API.” | Still requires issuer, audience, type, expiry, scope, and object rights. |
| “Getting the introspection URL from a token header is fine.” | Causes SSRF and token exfiltration. |
| “Just Base64-encoding raw Client ID:secret is always standard OAuth Basic.” | RFC 6749 requires form-encoding components before Basic; test special chars. |
| “Concatenating `"token=" + rawToken` is safe.” | Characters `+`/`&`/`=` can corrupt form encoding. |
| “Sending raw tokens in query params makes debugging easy.” | URLs easily leak into logs/history/analytics. |
| “Disable TLS verify to make the AS work.” | Breaks the trust boundary and risks leaking tokens/secrets. |
| “Auto-following 307 is still safe because the method doesn't change.” | Token body and credentials may be sent to another host. |
| “Just putting timeouts in custom YAML is enough.” | Must bind and apply them to the specific HTTP client. |
| “`RestTemplateBuilder.basicAuthentication` handles every OAuth Basic profile automatically.” | Check encoding and AS auth methods, especially special chars/mTLS. |
| “Having timeouts prevents running out of threads.” | Retries/pools/queues can still overload. |
| “Retry as much as possible.” | Causes retry storms and deadline overruns. |
| “429 means the token is inactive.” | 429 is throttling/dependency, with no token state result. |
| “Cache every non-200 as `active=false`.” | Outages/caller auth errors are not confirmed inactive. |
| “Positive cache can live as long as desired.” | Must not exceed `exp` and the revocation SLO. |
| “Deleting the cache key revokes instantaneously.” | In-flight stale writes/replica lag can resurrect state. |
| “Spring provides an optimal introspection cache out of the box.” | Do not assume without building/deploying/testing a cache. |
| “`opaqueToken()` MockMvc helper tests the network call.” | Helper creates a simulated principal; HTTP mock AS integration is needed. |
| “A custom parser can accept `active="true"`.” | Violates Boolean schema and easily becomes fail-open. |
| “An HTTP client can use a singleton Basic auth for all URLs.” | Leaks RS secret when calling other hosts. |
| “Once introspected, DPoP/mTLS proof is automatically verified.” | Sender-bound proof is a separate check at the RS. |
| “Rotated Client secrets reload automatically from env/files.” | Verify actual refresh/restart/rollout mechanics. |
| “Logs only contain opaque tokens so they aren't sensitive.” | Raw opaque bearers are reusable credentials. |

## 46. Self-check questions

**1.** Why does a Custom `OpaqueTokenIntrospector` need an HTTP client?  
**Answer:** To send the opaque access token to the AS introspection endpoint, authenticate the RS caller, receive verified token state/metadata, and build a principal per policy.

**2.** What HTTP method and body format does an RFC 7662 request typically use?  
**Answer:** HTTP POST, `application/x-www-form-urlencoded` with parameter `token` and optional `token_type_hint`.

**3.** Is `Authorization: Bearer` in the Client→RS request the same as the Basic header of RS→AS?  
**Answer:** No. Bearer is the token to inspect; Basic/mTLS/private_key_jwt is the RS's caller authentication at the AS.

**4.** Why must a token containing `+` be form-encoded?  
**Answer:** In form encoding, `+` means a space, so not encoding it causes the AS to receive the wrong token.

**5.** How might OAuth Basic require processing Client ID and secret before Base64?  
**Answer:** Form-encode each component per RFC 6749 `2.3.1, then join encoded `id:secret` and Base64-encode.

**6.** What does AS returning HTTP 200 `{"active":false}` mean?  
**Answer:** The AS does not confirm the token is active; the RS rejects it without creating a principal.

**7.** Does AS returning HTTP 401 to POST introspection prove the access token is invalid?  
**Answer:** No. RS Client authentication or permission may have failed; there is no trustworthy token-state result yet.

**8.** Should AS HTTP 429 be negative-cached as inactive?  
**Answer:** No. That is throttling, not proof the token is inactive.

**9.** When the AS TLS cert mismatches, should hostname verification be disabled to reduce outage?  
**Answer:** No. Fix the endpoint/certificate/truststore; fail closed.

**10.** Why not auto-follow 307 redirects?  
**Answer:** Redirects can forward the token body and RS credentials to a host outside the trust boundary.

**11.** Should a response `{"active":"true"}` be parsed as an active token?  
**Answer:** No; Boolean schema must be enforced.

**12.** Why is a response size limit needed?  
**Answer:** AS/proxy bugs or malicious huge responses can exhaust memory/JSON parsers; reject boundedly.

**13.** When using `NimbusOpaqueTokenIntrospector` with a custom `RestOperations`, why must audience still be checked?  
**Answer:** An `active=true` token may be meant for another resource; the RS has its own expected audience.

**14.** Does `RestTemplateBuilder.setReadTimeout` guarantee the entire end-to-end authentication deadline?  
**Answer:** Not necessarily. Pool wait, connect, retries, TLS, and business stages also consume time; an overall budget is needed.

**15.** Does an open circuit breaker mean "skip Bearer auth"?  
**Answer:** No. Without a valid verified cache, fail closed.

**16.** Is a positive cache allowed to live longer than token `exp`?  
**Answer:** No, and it is also bounded by the revocation staleness policy.

**17.** Why must a negative cache not store AS timeouts as `active=false`?  
**Answer:** Timeouts are dependency failures, not authoritative token-state results; doing so causes false negatives and hides outages.

**18.** Why must the cache key include issuer/recipient context?  
**Answer:** To avoid reusing verified metadata across different ASs/RSs or leaking info across tenants/resources.

**19.** Does a `MockRestServiceServer` test prove a real TLS handshake?  
**Answer:** No. It checks HTTP abstraction with fake responses; integration tests over appropriate sockets/TLS are needed.

**20.** Does a MockMvc `opaqueToken()` test prove custom HTTP introspection?  
**Answer:** No. The helper injects a principal; raw Bearer headers + fake AS integration are required.

**21.** Is a DPoP-bound token with active true enough to let a request into the API?  
**Answer:** No. The RS must also verify DPoP proof/key/ath/method/URI/replay binding per profile.

**22.** Do an RS 401 and an AS 401 differ?  
**Answer:** Yes. AS 401 may mean RS caller unauthorized; RS 401 is the response the RS returns to the Client for authentication/token failure.

**23.** Why is picking an introspection URI from an unverified `X-Tenant` dangerous?  
**Answer:** It can make the RS send raw bearer tokens to untrusted hosts and break issuer/tenant trust.

**24.** When the AS revokes a token, does the RS necessarily reject the very next request?  
**Answer:** Not if there is positive cache/replication lag. Systems need bounded TTL, invalidation consistency, and end-to-end SLO measurement.

**25.** What is the most important thing when calling an HTTP client in a Custom Introspector?  
**Answer:** **Send a proper RFC 7662 request to a trusted HTTPS AS with appropriate RS authentication, interpret `active` strictly, never create a principal on verification failure, enforce resource authorization, and keep timeouts/caching/revocation/logging within the security budget.**

## 47. Suggested lab exercises

### 47.1. Lab A — Form encoding and OAuth Basic

Create a fake AS with test token `abc+def/ghi==` and RS credentials containing `+`/`:`/`&`. Write an integration test verifying the fake AS receives exact form values and caller authentication.

### 47.2. Lab B — Delegate vs custom transport

Implement a RestOperations-based introspector per your locked Spring version, and then a standalone Java `HttpClient` transport following the example. Compare who handles response parsing, exception mapping, TLS/tracing, and audience validation.

### 47.3. Lab C — 200 active false, 401 AS, 429, 5xx

Have the fake AS alternate returning these responses. The RS must grant no permissions without verified evidence; telemetry must distinguish groups accurately.

### 47.4. Lab D — Timeouts and pool exhaustion

Simulate AS delays, high concurrency, and a bounded HTTP pool. Measure threads, queues, p95/p99, in-flight calls, and circuit breaker outcomes; avoid retry storms.

### 47.5. Lab E — Redirects and TLS trust

Have the fake AS return 307 to an untrusted host and present a bad certificate in tests. Confirm the RS does not send tokens/Basic credentials to the new host and does not disable TLS checks.

### 47.6. Lab F — Revoke and stale cache

Issue a synthetic token, introspect active, cache the result, revoke at the AS, and then produce a delayed active response from an in-flight request. Test cache fencing and measure the revoke SLO across two RS nodes.

### 47.7. Lab G — Privacy and forensics

Enable HTTP logging in test configuration, run synthetic requests, and check that traces/logs contain no raw outbound form `token=` values, Basic headers, secrets, or unnecessary PII.

### 47.8. Lab H — Multi-AS trust boundaries

Configure two trusted AS endpoints in tests. Verify the RS does not send AS-A tokens to AS-B based on request input, Client credentials do not mix, and wrong issuer/audience are rejected.

## 48. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint, `POST` form request, `active`/metadata, and introspection caller authentication/authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, Client authentication, especially `2.3.1` on HTTP Basic and form-encoding credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer transport, `invalid_token`, `insufficient_scope`, and risks of tokens in URLs.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): grant/token revocation and propagation considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access token leakage, refresh tokens, and sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience scoping.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof/key/replay verification for sender-constrained tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT vs opaque access-token validation strategy.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, defaults, customization, and authorities.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain` and request processing.
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer token resolution and authentication handling.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): OAuth2 Resource Server auto-configuration.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): YAML, variables, profiles, and secret injection.
- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`/`RestTemplate`/`WebClient` and HTTP client customization per version.
- [Spring Framework Reference — Spring MVC Test, MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): mocking HTTP requests/responses for REST clients and testing approaches.

**Conclusion:** **Calling an HTTP client in a Custom `OpaqueTokenIntrospector`** is not merely sending a `POST` and parsing JSON. It is a **security boundary**: transmitting an opaque bearer token properly formatted as `application/x-www-form-urlencoded` to a **trusted HTTPS introspection endpoint**, authenticating the **Resource Server caller** per the AS profile, and protecting tokens/secrets from redirects, URLs, logs, and proxies. The HTTP client must enforce **timeouts, pools, response limits, bounded retries, TLS/host verification**, and distinguish **`active=false` from AS caller 401/403, 429, 5xx, timeouts, or malformed responses**. Create a principal only after **verified `active=true` and resource policies** including issuer/audience/type/expiry/scope, continuing with domain authorization; all cases lacking trustworthy evidence must **fail closed**. Positive/negative caching and revocation propagation require dedicated TTL/consistency policies verified by **unit, HTTP integration, and end-to-end tests**.
