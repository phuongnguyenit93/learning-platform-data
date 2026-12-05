# Duplicate Authorization Headers

When an HTTP request arrives at an **OAuth 2.0 Resource Server** with two `Authorization` lines, for example two different `Bearer` values, the server must establish **a single, unambiguous credential** before making any authentication decision. An application picking the first token, a gateway picking the last token, and a proxy writing a comma-joined value will create **disagreement across security layers**. This issue is often called a **duplicate Authorization header**, **repeated token header**, or **ambiguous credential source**.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the Resource Server uses **opaque access tokens**: Spring Security's `BearerTokenAuthenticationFilter` extracts the token from the request, `OpaqueTokenIntrospector` queries the Authorization Server (AS) via **RFC 7662**, and only when the token is valid is an `Authentication` created. If the **token selection** step is inconsistent, scopes, audience, expiration, revocation, and data permissions all risk being applied to **the wrong credential**. This lesson focuses on **Bearer token filter → Duplicate Authorization Headers**, without turning header parsing into a lesson on all of OAuth.

> **Defensive rule:** a protected API accepts only one `Authorization` field carrying one valid Bearer credential. **Two Authorization fields — even with identical values — must be rejected under an ambiguity-control policy.** Do not pick "first wins" or "last wins", do not concatenate two tokens, and do not use one token if the other is invalid. Reject early at the first HTTP receiving point capable of observing all fields, then check again inside the Spring Security application.

The Java snippets in this lesson use **Spring Security Servlet/MVC** and `jakarta.servlet` from modern Spring Security. All configurations must be verified against the version in use; critical security conclusions must be proven via **integration tests through real proxies/containers**, not just MockMvc tests.

## 1. Defining "duplicate Authorization header" accurately

Three situations are easily confused:

| Situation | Short example | What to recognize |
| --- | --- | --- |
| **Two lines named `Authorization`** | `Authorization: Bearer T1` then `Authorization: Bearer T2` | **Duplicate header field lines**, which HTTP APIs may expose as two values |
| **One line containing two joined credentials** | `Authorization: Bearer T1, Bearer T2` | May result from a proxy merging duplicate fields; **invalid for Bearer credentials** |
| **Two different access token sources** | Bearer header T1 and `?access_token=T2` | **Multiple token transport methods**, not solely a duplicate header |

The main topic is **two Authorization lines/values in a single HTTP request**, though the third situation shares the same defensive principle: never leave a request ambiguous about its credential.

**Do not treat two separate requests using the same token as a "duplicate header".** Sending T1 in request A and then T1 in request B can be normal Bearer token usage while still valid; that is a separate anti-replay/revocation concern. Here we examine **multiple Authorization values within the same request**.

## 2. HTTP basis: Authorization is not a list-style header

**RFC 9110 section 5.3** describes rules for repeated HTTP fields: senders must not generate multiple field lines with the same field name unless that field's definition allows list-formatted values (or an exception specified by the standard). Some fields validly take multiple values; **Authorization** has credential structure and **is not a list-defined field for concatenating multiple Bearer credentials**.

**Valid** example with one credential:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

**Unacceptable** example:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Authorization: Bearer opq_demo_T2
```

Example with two **identical** lines is still rejected:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Authorization: Bearer opq_demo_T1
```

Why forbid them even when equal? Because allowing duplicates when they "look equal" introduces extra normalization rules (whitespace, encoding, differing parsers), whereas the protocol only needs **one** Authorization credential. Uniform rejection prevents discrepancies across layers.

**Distinguish `WWW-Authenticate` in responses**: that field can contain multiple challenges and is defined with different semantics. Do not apply "every duplicate header is wrong" mechanically to all of HTTP; this lesson's rule applies to **Authorization request headers on protected APIs**.

## 3. Why is duplicate Authorization dangerous?

Several typical risks:

- **Parser differential:** the proxy sees `T1`, the Servlet sees `T2`; auditing, gateway authentication, and RS authorization yield two different results.
- **Credential confusion:** one service treats Bearer as the sole source while another prefers a custom header/query parameter.
- **Security policy bypass:** the gateway authenticates token A, while the backend executes the API with token B because it picked a different value.
- **Wrong audit attribution:** logs record A's client/subject, yet data is returned under B's permissions.
- **Cache mismatch:** auth caching is keyed by a canonicalized token different from the token actually reaching introspection.
- **Hard-to-investigate debugging:** some tools preserve both fields, others join them with commas, or show only the first value.
- **Variants across HTTP versions:** HTTP/2 and HTTP/3 translated to HTTP/1.1 at the edge can alter how duplicate headers are exposed if implementations disagree.

### Trust boundary

```mermaid
flowchart LR
    C["OAuth Client / caller"] -->|"HTTP có thể mang duplicate Authorization"| E["CDN/WAF/Ingress"]
    E -->|"HTTP/2 → HTTP/1.1, normalize"| G["API Gateway"]
    G -->|"Servlet request"| F["Spring BearerTokenAuthenticationFilter"]
    F --> R["BearerTokenResolver"]
    R --> I["OpaqueTokenIntrospector"]
    I --> AS["Authorization Server"]
    AS --> I
    I --> AUTH["Authentication / SecurityContext"]
    AUTH --> API["Scope, audience, object policy"]
    E -.-> LOG["Edge audit"]
    G -.-> LOG
    API -.-> LOG
```

**The ideal place to eliminate ambiguity** is the earliest edge that can observe **all field lines in full before they are merged/reduced to one**. A backend application should still double-check what the Servlet receives, yet cannot recover information a proxy already discarded.

## 4. Threat model: what can an attacker control?

| Attacker capability | Example | What the system must prevent |
| --- | --- | --- |
| Send requests directly to ingress | Two `Authorization` lines with same or different values | Never choose a token arbitrarily by parser |
| Control header capitalization | `Authorization` and `authorization` | HTTP field names are **case-insensitive** |
| Send merged values | `Bearer T1, Bearer T2` | Never parse into a valid single Bearer |
| Add token in query/body | `Authorization: Bearer T1` and `?access_token=T2` | Never accept ambiguous transport |
| Pick tokens with different scopes | T-read + T-admin | Gateway/RS never use differing credentials |
| Pick tokens with different audiences | T-orders + T-billing | Never "pick the valid token" and ignore the rest |
| Trigger proxy/header rewrites | Gateway prefers one value | Backend must not trust normalization lacking a contract |
| Try revoked/expired tokens | T-revoked + T-active | Never let an active token "save" a request with duplicates |
| Control a custom header | `X-Forwarded-Authorization` from Internet | Never turn self-declared headers into trusted tokens |

An attacker **does not need** to break the opaque token algorithm: they exploit **differences in the credential-selection step**. Both JWT and opaque formats carry risk if the proxy and RS see the request differently. Opaque tokens are not inherently immune to duplicate headers.

## 5. Request variants that must be clearly classified

| HTTP input at receiving point | Decision in Bearer-only API | Reason |
| --- | --- | --- |
| **One** `Authorization: Bearer T1` | Proceed to introspection | Single unambiguous credential source |
| **No** Authorization | Authentication not established from Bearer | Protected endpoints typically require 401 |
| **Two** different Bearer Authorizations | **Reject 400** per `invalid_request` policy | Duplicate field |
| **Two** identical Bearer Authorizations | **Reject 400** | Duplicates remain transport-ambiguous |
| Authorization Bearer + Authorization Basic | **Reject 400** on Bearer-only endpoint | Two credential schemes in one request |
| Two fields differing in case | **Reject 400** | Header names are case-insensitive |
| One field `Bearer T1, Bearer T2` | **Reject 400** as ambiguous credential per policy | Bearer credentials have no comma-list syntax |
| One field `Bearer T1` and query access token | **Reject query token** per policy, typically 400 | Never pass OAuth access tokens in URI queries |
| One non-Bearer field, e.g., Basic | Does not become Bearer Authentication | Routes with other schemes need dedicated chains/policies |
| Malformed Bearer token | **401 invalid_token** or appropriate response per resolver/framework | Bad credential syntax, **distinct** from duplicate-field policy |
| One active token yet wrong audience | **Reject** | Wrong RS |
| One active token, right audience, missing scope | **403 insufficient_scope** | Token authentication succeeded yet insufficient permission |

**400/401 here are policy classification suggestions**: RFC 6750 defines `invalid_request` for invalid requests/ambiguous credentials and `invalid_token` for invalid tokens. Final mapping depends on `BearerTokenAuthenticationEntryPoint`, exception handlers, proxies, and Spring Security version. Verify via integration tests rather than promising every default configuration always returns a fixed status.

## 6. How do proxies merge, pre-select, or drop Authorization?

There are at least three shapes a backend may receive from the exact same Internet-side request:

```text
Internet wire request:
  Authorization: Bearer T1
  Authorization: Bearer T2

Backend A thấy hai field:
  getHeaders("Authorization") = ["Bearer T1", "Bearer T2"]

Backend B thấy field đã gộp:
  getHeaders("Authorization") = ["Bearer T1, Bearer T2"]

Backend C thấy chỉ một field sau normalization:
  getHeaders("Authorization") = ["Bearer T1"]  hoặc ["Bearer T2"]
```

In case **A**, code can count fields. In **B**, code can spot a Bearer value containing a comma and reject. Yet in **C**, the backend **no longer has enough information** to prove the input ever had two lines. Therefore:

1. **The earliest edge must have a policy rejecting duplicate Authorization**, not merely normalize and forward.
2. Prove the policy by **testing through each hop and each supported HTTP version**.
3. The backend must still reject duplicates when the Servlet container exposes them and reject merged values.
4. Do not use "gateway already sanitized" to drop all validation in the RS unless the trust boundary is proven and operationally controlled.

Do not assume `request.getHeaders("Authorization")` always reflects the **original number of field lines on the wire**; the Servlet API represents data after the container and proxies **have processed it**.

## 7. Spring Security: what does DefaultBearerTokenResolver do?

On the Servlet stack, **`BearerTokenAuthenticationFilter`** asks a **`BearerTokenResolver`** to extract the Bearer token from `HttpServletRequest`.

**`DefaultBearerTokenResolver`** in current Spring Security:

- Looks for the Bearer credential in the **`Authorization`** header by default.
- Does **not** allow passing access tokens in **form-encoded bodies** and **URI queries** by default.
- Allows enabling form/query via setters, though query should not be enabled per modern OAuth security policy.
- Uses `HttpServletRequest.getHeader(...)` to read Authorization in the default flow, then checks `Bearer ...` syntax.
- Checks **multiple token sources** when other sources are enabled and the resolver receives multiple tokens, yet that **does not mean automatically counting all `Authorization` field lines**.

**Key consequence:** when the container exposes two Authorization fields and `getHeader` returns only **the first value**, default logic may **be unaware of the second field**. When a proxy merges two Bearer tokens with a comma into one field, Bearer syntax usually fails to match and is rejected, though the exact error type may be `invalid_token` rather than duplicate `invalid_request`.

**Do not conclude** that every Spring Security version, reverse proxy, or Servlet container behaves identically. Always check the **source/docs of the exact running version**, including custom classes like `HeaderBearerTokenResolver`, gateway authentication plugins, custom filters, and `HttpServletRequestWrapper`.

## 8. When does BearerTokenAuthenticationFilter create SecurityContext?

```mermaid
flowchart TD
    R["HTTP request"] --> B["BearerTokenAuthenticationFilter"]
    B --> S["StrictBearerTokenResolver"]
    S --> M{"Có duplicate/ambiguous header?"}
    M -- "Có" --> E["OAuth2AuthenticationException\ninvalid_request → reject"]
    M -- "Không" --> D["DefaultBearerTokenResolver"]
    D --> V{"Có một Bearer token?"}
    V -- "Không" --> N["Không Bearer Authentication\nchain tiếp tục"]
    V -- "Có" --> AM["AuthenticationManager"]
    AM --> OI["OpaqueTokenAuthenticationProvider\nOpaqueTokenIntrospector"]
    OI --> AS["AS introspection"]
    AS --> P{"Token active và policy đạt?"}
    P -- "Không" --> X["Authentication failure"]
    P -- "Có" --> SC["BearerTokenAuthentication\nSecurityContext"]
    SC --> AU["Scope / audience / object authorization"]
```

**Correct order:** filter out **credential ambiguity** before calling the AS so you do not "try both tokens" and do not expose extra credentials via introspection. If the resolver detects duplicates, it should throw **`OAuth2AuthenticationException` with `BearerTokenErrors.invalidRequest(...)`** so the filter handles it as a Bearer error.

**Do not place a filter that reads Authorization itself and calls `SecurityContextHolder.getContext().setAuthentication(...)`.** Doing so bypasses Spring Security's token authentication, error handling, and cleanup. When a policy checking field count is needed, a **custom `BearerTokenResolver`** is the right integration point in a Bearer-only Resource Server chain; **edge/gateway** still needs its own check.

## 9. Implementing StrictSingleAuthorizationBearerTokenResolver

An illustrative Java class can **count Authorization values visible to the Servlet API**, block comma-joined values, and delegate parsing to `DefaultBearerTokenResolver`.

```java
package example.security;

import java.util.Collections;
import java.util.List;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.BearerTokenErrors;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

public final class StrictSingleAuthorizationBearerTokenResolver
        implements BearerTokenResolver {

    private final BearerTokenResolver delegate = new DefaultBearerTokenResolver();

    @Override
    public String resolve(HttpServletRequest request) {
        // Dữ liệu đã qua các hop/container phía trước; không nhất thiết là raw wire.
        List<String> values = Collections.list(
            request.getHeaders(HttpHeaders.AUTHORIZATION));

        if (values.size() > 1) {
            reject("Multiple Authorization fields are not allowed");
        }

        if (values.size() == 1) {
            String authorization = values.get(0);
            // Dành riêng cho Bearer-only API: token68 không cho phép comma.
            // Có thể do upstream coalescing duplicate Authorization.
            if (authorization == null || authorization.indexOf(',') >= 0) {
                reject("Ambiguous Authorization field value");
            }
        }

        // Giữ parsing Bearer chuẩn của Spring Security:
        // Không tự decode opaque token, không tự chọn token đầu/cuối.
        return delegate.resolve(request);
    }

    private static void reject(String publicReason) {
        throw new OAuth2AuthenticationException(
            BearerTokenErrors.invalidRequest(publicReason));
    }
}
```

**Notes on API and semantics:**

1. Example uses `jakarta.servlet` for Spring Security 6+/modern Servlet. Older versions used `javax.servlet` with corresponding APIs.
2. `getHeaders(...)` can return multiple values or one merged value; **not guaranteed to see the original line count**.
3. The `authorization.indexOf(',')` check fits a **Bearer-only API** because Bearer token68 does not permit commas. If the same chain accepts another scheme whose syntax allows commas, design per-scheme policy instead of copying the check verbatim.
4. `DefaultBearerTokenResolver` remains responsible for recognizing `Bearer`, token68 syntax, distinguishing requests with/without tokens, and framework error behavior.
5. Two identical headers are still blocked because `values.size()>1`; **do not "deduplicate" to accept**.
6. `reject` only creates the error; the **filter/`AuthenticationEntryPoint`** decides the HTTP representation. Never include raw headers/tokens in error messages.
7. Policy blocking `access_token` in queries should be designed **specifically for protected routes**, even though Spring's default resolver does not read query tokens.

**Unignorable limitation:** if the edge **stripped the second field without a trace**, this resolver only sees one field and cannot detect it. Policy is needed at **ingress before the normalizer** and verified across infrastructure.

## 10. Wiring the resolver into Spring Security Resource Server

For a **Spring MVC/Servlet Resource Server** using opaque tokens:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ResourceServerSecurityConfig {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        return new StrictSingleAuthorizationBearerTokenResolver();
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http, BearerTokenResolver resolver) throws Exception {
        http
            // Chỉ hợp lý với API không dùng cookie để xác thực.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .bearerTokenResolver(resolver)
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

The example assumes `OpaqueTokenIntrospector` is configured by Boot with the **AS introspection endpoint and RS credentials**. If the project uses multiple `SecurityFilterChain`s, wire the resolver **on the chain that actually receives Bearer tokens**. Do not let another chain accidentally permit duplicate Authorization or drop all authentication.

**Do not use `csrf.disable()` mechanically for BFFs or endpoints authenticated by browser cookies.** CSRF policy must match the credential delivery method. `STATELESS` does not remove the need for `SecurityContext` within the scope of a request; it only avoids using HTTP sessions for authentication persistence on Bearer APIs.

## 11. Duplicate headers at the gateway: why is Spring-only not enough?

An architecture with:

```text
Internet
  -> CDN/WAF (TLS termination)
  -> API Gateway (header normalization)
  -> Spring Boot (Servlet container)
  -> Orders API handlers
```

If the CDN receives **two** `Authorization` fields yet the gateway only forwards the first field, `StrictSingleAuthorizationBearerTokenResolver` in Spring cannot know there was a duplicate. Therefore, you need:

- A policy to **reject duplicate Authorization field lines at the earliest receiving point** able to observe raw field representation.
- A policy handling **coalesced comma Bearer credentials** after HTTP/2→HTTP/1.1 or proxy rewrites.
- **Preserved trust boundaries**: clients must not access the backend directly bypassing the mandatory gateway.
- Do not mirror raw Authorization to staging/test services.
- **Do not automatically forward credentials to an upstream that is not the intended RS**.
- Observe discrepancies between edge and backend via **correlation IDs and outcomes**, without logging real credentials.

**Do not drop an arbitrary NGINX config using `$http_authorization` into logs** to "see if there really are two headers". That log can leak tokens. Use synthetic tokens in test environments and counters at the gateway.

Each gateway/CDN/service mesh exposes duplicates differently. Check the **manual/spec of the product and version in use**, rather than promising a generic config variable works across every HTTP server.

## 12. Header names are case-insensitive, yet token values must not be guessed

Requests:

```http
GET /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
authorization: Bearer opq_demo_T2
```

Still constitute **two Authorization fields** in HTTP semantics. Containers/proxies must treat header names **case-insensitively**. This situation should be rejected as a duplicate.

Conversely, a **raw opaque token** is an AS-issued credential; do not arbitrarily:

- Convert to lowercase;
- URL-decode and re-encode heuristically;
- Truncate after `.` or `=` as if it were a JWT;
- Strip characters that look like padding;
- Match "similar" tokens by prefix;
- Accept a token inside an `Authorization` value containing a comma by taking the first part.

**Bearer token grammar** in RFC 6750 permits specific token68 characters, such as letters, digits, `-`, `.`, `_`, `~`, `+`, `/`, and trailing `=`. **Commas are not bearer token characters**; they usually signal an ambiguous value after a proxy merges fields.

Do not confuse **header names being case-insensitive** with **token values being safe to canonicalize**. Changing a single byte of an opaque token can turn it into a different/nonexistent token.

## 13. Authorization, Proxy-Authorization, and self-declared headers

**`Authorization`** is the request's credential to the protected resource. **`Proxy-Authorization`** serves a different purpose: authenticating to a proxy. Spring Security allows customizing the Bearer header name via `DefaultBearerTokenResolver.setBearerTokenHeaderName(...)` in special environments, yet that requires an **explicit trust model**.

| Field | Role | Risk when misused |
| --- | --- | --- |
| `Authorization` | AuthN to origin/Resource Server | Duplicate/ambiguous credentials |
| `Proxy-Authorization` | Credential for proxy | Mistaken for origin credential, proxy secret leak |
| `X-Forwarded-Authorization` | Custom header, not default OAuth evidence | Client self-declares value, backend mistakenly trusts |
| `X-Authenticated-User` | Internal identity assertion only if gateway trusted | Backend bypassed if Internet header not stripped/overwritten |
| `DPoP` | Proof JWT for sender-constrained token | Proof requires checking against token, request, and anti-replay |

**Do not fall back to `Proxy-Authorization` when Authorization has multiple values.** In a trusted gateway architecture, if identity/credentials must move via an internal header, the gateway must **strip client-declared headers**, connect over mTLS, and the backend must trust only the authenticated gateway.

If a single request contains both `Authorization` and a custom token header, a clear **one credential source** policy is required: which header is permitted, whether requests carrying both are blocked, and verifying the policy at both gateway and RS.

## 14. Distinguishing duplicate headers from multiple access-token transmission methods

**RFC 6750** distinguishes presenting bearer tokens via header, form-encoded body, and URI query under specific conditions. It requires clients **not to use multiple access token presentation methods in the same request**. **RFC 9700 section 4.3.2** states OAuth clients **MUST NOT** send access tokens in URI query parameters.

Example request disallowed by policy:

```http
GET /api/orders?access_token=opq_demo_T2 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

Even if T1 and T2 are identical, do not treat this as a valid request. Do not rely merely on `DefaultBearerTokenResolver` **ignoring query tokens by default** and conclude the request is safe: queries can be logged at CDN/WAF and still violate credential transmission policy.

**A subtle point:** `DefaultBearerTokenResolver` by default **disallows** URI query/body tokens, so the "multiple transport methods" detection inside the resolver **does not equate to a policy rejecting every request containing an `access_token` query**. To reject tokens in URLs, enforce a separate policy at the gateway/protected API, inspect normalized queries with a reliable parser, and ensure **edge logs are redacted before the request is rejected**.

**Do not accidentally block AS introspection/revocation**: the `/introspect` (RFC 7662) and `/revoke` (RFC 7009) endpoints pass `token=...` in the **form body** by design, yet those are requests **to the AS** with their own caller authentication policies, not protected APIs receiving OAuth Bearer tokens via query.

## 15. Should HTTP 400, 401, or 403 be returned?

A design should distinguish failure types so clients and operations systems do not misinterpret them:

| Situation | Error nature | Common HTTP direction |
| --- | --- | --- |
| Two Authorization fields | Invalid request / ambiguous credentials | **400 `invalid_request`** |
| Single value `Bearer T1, Bearer T2` | Ambiguous syntax/credential | **400 `invalid_request`** per strict resolver |
| Header + query access token | Multiple sources / forbidden query token | **400 `invalid_request`** per policy |
| Missing Bearer token on protected endpoint | No authentication evidence yet | **401** with Bearer challenge |
| Single malformed Bearer token | Malformed token credential | Usually **401 `invalid_token`** per resolver |
| Token `active:false`/expired/revoked | Token not recognized by AS | **401 `invalid_token`** |
| Active token yet wrong audience | Token not intended for RS | Usually **401 `invalid_token`** |
| Active token right aud yet missing scope | Authenticated, insufficient permissions | **403 `insufficient_scope`** |
| Token has scope yet lacks object permission | Domain authorization denies | **403/404** per policy |
| AS introspection timeout, no unexpired cache | Cannot verify validity | Deny access; possibly **503** |

Duplicate error example:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_request"}
```

**Note:** the exact body/challenge Spring Security returns depends on version and `AuthenticationEntryPoint`. The HTTP response illustrated above is a **policy target**, not a claim that default configuration generates this exact JSON automatically.

Unrecognized token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Do not include raw Authorization, `client_id`, `sub`, or the full bearer token in `error_description`.** If you want the client to know the request is structurally wrong, use stable error codes without echoing credentials.

## 16. Unit testing the resolver with MockHttpServletRequest

Spring Test provides `MockHttpServletRequest`, allowing multiple values for one header at the Servlet level to confirm the resolver **does not arbitrarily pick one token**. JUnit 5 example:

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

class StrictSingleAuthorizationBearerTokenResolverTest {

    private final BearerTokenResolver resolver =
        new StrictSingleAuthorizationBearerTokenResolver();

    @Test
    void acceptsOneBearerField() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer opq_test_T1");

        assertEquals("opq_test_T1", resolver.resolve(request));
    }

    @Test
    void rejectsTwoDifferentBearerFields() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader("Authorization", "Bearer opq_test_T1");
        request.addHeader("Authorization", "Bearer opq_test_T2");

        OAuth2AuthenticationException ex = assertThrows(
            OAuth2AuthenticationException.class,
            () -> resolver.resolve(request));
        assertEquals("invalid_request", ex.getError().getErrorCode());
    }

    @Test
    void rejectsTwoIdenticalBearerFields() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader("Authorization", "Bearer opq_test_T1");
        request.addHeader("Authorization", "Bearer opq_test_T1");

        assertThrows(OAuth2AuthenticationException.class,
            () -> resolver.resolve(request));
    }

    @Test
    void rejectsCommaCoalescedValue() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader("Authorization",
            "Bearer opq_test_T1, Bearer opq_test_T2");

        OAuth2AuthenticationException ex = assertThrows(
            OAuth2AuthenticationException.class,
            () -> resolver.resolve(request));
        assertEquals("invalid_request", ex.getError().getErrorCode());
    }

    @Test
    void returnsNullWhenThereIsNoBearerCredential() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        assertNull(resolver.resolve(request));
    }
}
```

**Additions needed when running real tests:**

- Check how `MockHttpServletRequest.addHeader` represents **two values**, and also test mixed-case header names per container behavior.
- Mock tests **do not prove the CDN/gateway/container preserves both fields** over real connections.
- For requests without credentials, the resolver returns `null`; **Spring authorization** decides which route gets 401, not the resolver returning 401 itself.
- Test a malformed `Bearer` value separately to distinguish `invalid_token` from `invalid_request`.
- Test that the **delegate is not called** on duplicates; if the delegate is a custom test spy, verify zero requests reach the AS.

## 17. Integration testing: must go through the Servlet filter chain and AS stub

Resolver unit tests are not enough. To prove the application actually uses the resolver, send **HTTP requests** through the Spring Security filter chain with an AS introspection test stub.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant GW as Gateway / Embedded Container
    participant F as BearerTokenAuthenticationFilter
    participant R as Strict BearerTokenResolver
    participant AS as Introspection Stub
    T->>GW: 2 Authorization headers (synthetic)
    GW->>F: Forward servlet request
    F->>R: resolve(request)
    alt Duplicates còn quan sát được
        R-->>F: invalid_request
        F-->>T: 400
        Note over AS: Không có introspection request
    else Gateway làm mất một header
        Note over GW: Test phải phát hiện ingress policy chưa đạt
        F->>R: Chỉ thấy một giá trị
        R->>AS: Có thể introspect một token
        Note over T,AS: Cần fix gateway, không đổ lỗi riêng Spring
    end
```

### Four test layers to separate

1. **Resolver unit tests:** `MockHttpServletRequest` with two `getHeaders` values → `invalid_request`.
2. **MockMvc filter-chain tests:** test app with real Spring Security config, request with duplicate headers, expected 400; verify controller does not run.
3. **AS-stub integration tests:** with duplicate request, **zero POST introspections**; with one valid token, AS receives one POST and returns `active:true`.
4. **End-to-end proxy/container tests:** send requests through a production-like HTTP stack (HTTP/1.1, HTTP/2, and hops), verifying **ingress does not normalize and pass through** and does not log raw tokens.

**Note on `with(opaqueToken())` in Spring Security Test:** this creates a synthetic `Authentication` for MockMvc, usually **bypassing BearerTokenResolver or introspection**. It is unsuitable for proving duplicate Authorizations are blocked.

## 18. Opaque introspection should only see one unambiguous token

Once the strict resolver returns exact T1, `OpaqueTokenIntrospector` queries the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

AS may return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Or:

```json
{"active": false}
```

**Distinguish two Authorization headers across two different HTTP requests:**

- **Client → RS:** `Authorization: Bearer T1`, requiring the **one Authorization field** policy for API requests.
- **RS → AS:** `Authorization: Basic ...` is the **RS introspection caller's credential** in a separate request to the AS; `token=T1` sits in the form body per RFC 7662.

Do not confuse the AS introspection caller's credential with the OAuth client `client_id=sales-portal` inside token metadata. Do not log the Basic secret or raw `token` of introspection.

**An HTTP 200 from introspection does not automatically prove T1 is active**; you must check `active` and metadata required by the RS. Duplicate headers are handled **before**, while `active`/`aud`/`scope` are checked **after** one unambiguous token is established.

## 19. Audience, scope, and object authorization after resolving the header

A token accurately selected at the HTTP layer still requires authorization steps:

```mermaid
flowchart TD
    H["Một Authorization field Bearer T1"] --> INT["Introspection T1 tại AS"]
    INT --> A{"active=true?"}
    A -- "Không" --> T401["401 invalid_token"]
    A -- "Có" --> AUD{"aud=orders-api?"}
    AUD -- "Không" --> T401
    AUD -- "Có" --> S{"Scope đúng operation?"}
    S -- "Không" --> T403["403 insufficient_scope"]
    S -- "Có" --> O{"User/client có quyền order/tenant?"}
    O -- "Không" --> OBJ["403/404 theo policy"]
    O -- "Có" --> OK["Cho request vào business handler"]
```

Example:

| Token metadata | API request | Conclusion |
| --- | --- | --- |
| `active:true, aud:orders-api, scope:orders.read` | User's own GET `/api/orders/42` | Allowed after ownership check |
| `active:true, aud:billing-api, scope:orders.read` | GET Orders API | **Reject wrong audience** |
| `active:true, aud:orders-api, scope:orders.read` | POST creating order needing `orders.write` | **403 insufficient scope** |
| `active:true, aud:orders-api, scope:orders.read` | GET another tenant's order | **Deny object authorization** |
| `active:false` | Any protected operation | **401** |

**Do not "try T2 if T1 has the wrong audience/scope" when a request has two Authorization fields.** Duplicate handling rules apply regardless of whether tokens are valid. If two credential sources exist, the request **already failed before permission checks**.

## 20. Caching and revocation: duplicates must not alter cache keys

In an opaque-token system, introspection caching can improve latency, yet if misplaced:

- Gateway keys cache by the **first Authorization header**, while Spring introspects the second header.
- Positive `active:true` cached for T1, yet a request carrying T1 and T2 is still accepted because code skips duplicate checks.
- Caching authentication by `sub`, causing tokens from the same user with different audiences/scopes to mix.
- AS revokes T1 yet RS holds a positive cache for too long.

**Proper design:**

1. Reject duplicate Authorization **before cache lookup**; never create cache entries for ambiguous requests.
2. Key introspection cache (if any) by **issuer/AS, protected token fingerprint, RS caller/policy context**.
3. TTL must not exceed AS-provided `exp` (if present) and must not exceed the designed **revocation SLO**.
4. On AS error, never assume `active:true` or extend TTL-expired cache entries.
5. Each request must still check **scope, audience, object permissions**; if sender-constrained, verify **current proof**.

**Do not use raw tokens as cache keys appearing in logs/metrics.** Protected-secret HMAC token fingerprints can be used; fingerprints still require access control and privacy controls.

## 21. DPoP and mTLS: duplicate tokens/headers do not disappear

**Bearer tokens** rely on possession of the token string. **Sender-constrained tokens** add a proof-of-key-possession requirement:

- **DPoP (RFC 9449):** access token bound to public key `cnf.jkt`; client sends `Authorization: DPoP T1` and header `DPoP: <proof-jwt>`.
- **mTLS certificate-bound (RFC 8705):** token bound to `cnf["x5t#S256"]`; RS compares the certificate verified by the TLS stack or trusted gateway.

**Do not use a strict Bearer resolver as proof that DPoP/mTLS tokens were verified.** `DefaultBearerTokenResolver` handles the **Bearer** scheme; an application genuinely supporting `Authorization: DPoP` must use RFC 9449-compliant authentication/validation integration.

Scenarios to test:

| Case | Safe outcome |
| --- | --- |
| Two `Authorization: DPoP ...` fields | Reject duplicate per DPoP authentication layer policy |
| One Bearer and one DPoP Authorization field | Do not permit "picking whichever scheme is valid" |
| One Authorization DPoP yet two `DPoP` proof headers | Reject ambiguous proof; do not pick one |
| Valid DPoP token yet proof has wrong `ath`/`htu`/`htm` | Reject |
| Replayed DPoP proof `jti` | Reject per replay store/nonce policy |
| mTLS-bound token passing through gateway with self-declared client certificate header | Do not trust header; verify authenticated cert |

**Do not confuse:** DPoP `jti` addresses **proof replay across multiple requests**, whereas **duplicate Authorization** addresses **multiple credentials within a single request**. The two checks complement, not replace, each other.

## 22. Logging, alerting, and privacy when rejecting duplicates

A request with two Authorization values may carry **two real credentials**. If middleware logs the full request for analysis, the security check itself causes **token leakage**.

**Safe** audit event example:

```json
{
  "event_type": "security.ambiguous_authorization",
  "timestamp": "2026-12-05T08:45:00Z",
  "component": "orders-api-ingress",
  "route_group": "/api/orders/{id}",
  "outcome": "invalid_request",
  "field_name": "authorization",
  "observed_values": 2,
  "correlation_id": "req-demo-532"
}
```

**Do not log:**

- Raw `Authorization` values, including token fragments before/after commas.
- Introspection form body `token=...`, RS client secrets, refresh tokens.
- Full URLs/queries if the client sent `?access_token=...`.
- DPoP proof JWTs, mTLS private keys, unnecessary subject/tenant/client details.
- `SecurityContext` or `Authentication.getCredentials()`.

**Useful metrics** include `security_duplicate_authorization_total` by route group, HTTP version, and edge/backend outcome, plus `bearer_invalid_request_total`. Never attach tokens, raw URLs, `client_id`, or user IDs as metric labels.

**Observability boundary:** do not log raw tokens to see how a proxy merged them. Use **synthetic test tokens** and record **observed field count, rejection status, where rejected**, or non-sensitive trace IDs at each hop.

## 23. Runbook if duplicate header tokens are detected in production

Not all duplicates are attacks: an SDK might attach Authorization twice or a proxy might "append headers" instead of overwriting. Regardless of cause, **do not let ambiguous requests proceed**.

### Step 1 — Pinpoint where it was detected

Check **redacted** ingress/CDN, gateway, container, `BearerTokenResolver`, and RS logs to see which layer caught the error. Do not assume from a `401` that the gateway blocked duplicates.

### Step 2 — Compare canonicalization across hops

In a test environment, send two Authorization fields (both identical and different values), over both HTTP/1.1 and HTTP/2 if supported. Determine whether the edge **rejects**, **merges**, or **picks one**. Never create debug dumps of raw production traffic.

### Step 3 — Check for credential misuse

If there is evidence a token leaked into logs/proxies or was sent to the wrong upstream, assess **scope, audience, TTL, client/grant, and access signals** and potentially **revoke the corresponding token/family/credential**. A duplicate alone **does not prove a token leaked**; incident scope must rest on evidence.

### Step 4 — Fix the source without lowering policy

Fix the SDK/interceptor attaching the header twice, the reverse proxy appending instead of overwriting, or a custom authentication filter reading the wrong header. **Never allow duplicates "temporarily" to restore availability**; fix upstream.

### Step 5 — Deploy anti-regression tests

Test identical values, differing values, Basic + Bearer, case variations, comma-coalesced, header + query, AS outages, caches, and authorization. Add alerts on rejection rates without logging raw tokens.

**If a token leaked and is active**, the AS can revoke it per RFC 7009 or corresponding administrative mechanisms. The RS may still have positive introspection caches predating revocation, so verify the **revoke reflection SLO** across all regions.

## 24. End-to-end scenario: gateway and Spring choose different tokens

Suppose client `sales-portal` has two test opaque tokens:

```text
T_READ:
  aud=orders-api
  scope=orders.read
  active=true

T_BILL:
  aud=billing-api
  scope=billing.read
  active=true
```

A request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_T_READ
Authorization: Bearer opq_test_T_BILL
```

| Layer behavior | If implemented wrongly | Correct design |
| --- | --- | --- |
| CDN/WAF | Only logs the second line and forwards both | **Rejects duplicate** before logging raw credentials |
| Gateway | Uses last line to authenticate yet forwards first line | Rejects, never picks a token |
| Spring `DefaultBearerTokenResolver` | Might only see first line via `getHeader` | `StrictSingleAuthorizationBearerTokenResolver` checks all still-visible values |
| Introspection | AS receives T_READ, returns active | **Does not call AS** if request is ambiguous |
| Authorization | Read scope passes, despite ambiguous request | Request gets **400 invalid_request** before scope check |
| Audit | Attributes token B at gateway and token A at backend | Logs duplicate event only, claims no principal |

**If the gateway already picked one token and discarded duplicate info**, a resolver in Spring cannot fix that incident. **The gateway must reject before normalizing.** Putting strict policy at both edge and RS provides **defense in depth**, yet does not replace real deployment tests.

## 25. Full test matrix

| Test | Expected result |
| --- | --- |
| Single valid Bearer Authorization | Resolver returns exact token for introspection |
| Missing Authorization on protected route | 401, no principal created |
| Two different Bearer headers | 400 `invalid_request` per strict policy |
| Two identical Bearer headers | 400, no deduplication |
| Two headers `Authorization`/`authorization` | 400 after case-insensitive field handling |
| Authorization Bearer + Basic | 400 on Bearer-only API |
| Authorization with comma-coalesced Bearer values | 400, does not pick part before/after comma |
| Authorization value with comma inside a Bearer token | Rejected per grammar/policy |
| Single Bearer token with valid `=` padding | Does not strip padding; handles per grammar |
| Single malformed Bearer token | Rejected, does not call AS with invalid format |
| Mixed-case Bearer scheme | Default resolver handles per spec, does not normalize token value |
| Duplicate header name over HTTP/2 → HTTP/1.1 | Edge rejects before losing information |
| HTTP/1.1 raw duplicates reaching container | Edge or servlet guard rejects |
| Proxy merges duplicates into comma | Backend guard rejects |
| Proxy picks one and drops the other field | **E2E test fails** until ingress is fixed |
| Request with Authorization + `?access_token` | Protected API rejects query token |
| Normalized query `access%5Ftoken`/duplicate params | Parser policy not bypassed |
| AS introspection request form body containing `token` | Does not wrongly block AS API per RFC 7662 |
| Token `active:false` | 401 `invalid_token` |
| AS returns HTTP 200 with `active:false` | Does not treat token as active |
| Active token wrong audience | Rejected |
| Active token missing scope | 403 `insufficient_scope` |
| Active token right scope yet different tenant | 403/404 per object policy |
| AS timeout, no valid cache | Never fail-open, classified as dependency |
| Cache T1 created before revocation | TTL expires/invalidated within revocation SLO |
| Tokens T1 and T2 sharing `sub` with different scopes | Do not share cached Authentication by user ID |
| Resolver unit test two headers | `OAuth2AuthenticationException.invalid_request` |
| MockMvc test with `with(opaqueToken())` | **Must not** be considered a duplicate resolver test |
| AS stub on duplicate request | Receives **zero** introspection calls |
| Two DPoP Authorization fields | DPoP layer rejects duplicates |
| Two DPoP proofs in one request | Request-level DPoP policy rejects |
| mTLS-bound token sending fake client cert header | Never trusts client-declared proxy header |
| Structured logs/traces on rejection | Contain no raw tokens or full sensitive URIs |
| Client SDK sends duplicates via interceptor | Detect and fix SDK, never relax security policy |
| Two `Authorization` fields on public route | Ingress policy still rejects if protecting all endpoints by design |

**Scoped testing:** use test/staging environments with synthetic tokens, AS stubs, and real proxies matching production versions. Never expose production access/refresh tokens in logs/monitoring or traffic generators.

## 26. Implementation checklist and self-check questions

### Pre-release checklist

- Define **"one Authorization field, one Bearer credential"** for protected APIs and enforce consistently at edge/RS.
- Never pick first/last, never deduplicate two identical headers, never split commas to choose a token.
- Check field names **case-insensitively**, including the possibility of containers/proxies merging or dropping fields.
- Gateway/CDN **rejects before normalizing** if possible; backend additionally checks `getHeaders(...)`.
- Use a custom `BearerTokenResolver` instead of a filter manually creating authenticated principals.
- `DefaultBearerTokenResolver` still handles grammar and keeps form/query tokens off unless an appropriate policy requires them; **query tokens are forbidden per RFC 9700**.
- Block credentials in queries on protected routes, rather than merely ignoring them when a header has a value.
- Only call AS introspection after resolving **one** structurally valid token.
- AS introspection is authenticated with RS credentials and checked for `active`.
- After authentication, the RS checks **audience, scope, expiration/revocation, tenant/object authorization**.
- Never let AS unavailability or positive caching past TTL cause the system to fail-open.
- If DPoP/mTLS, handle duplicates/PoP in the appropriate authentication layer; do not treat a strict Bearer resolver as replacing proof verification.
- Protect `Authorization`, `DPoP`, raw tokens, and introspection bodies from logs/traces/cache metrics.
- Have unit, MockMvc filter-chain, AS-stub integration, and **E2E tests through real gateways/containers** for duplicate variants.
- Monitor `invalid_request` and duplicate events via **counts/correlation IDs**, never token values.
- Have a runbook to fix faulty SDK/proxy normalization, audit leaks, and revoke within the right scope if real tokens leaked.

### Self-check questions

1. How do "two Authorization fields" differ from "one Bearer token used across two requests"?
2. Why must two **identical** `Authorization: Bearer T1` fields still be rejected under a safe policy?
3. How does RFC 9110 explain repeating HTTP field lines, and why can two Bearer credentials not be merged into a comma-list?
4. How do `getHeader("Authorization")` and `getHeaders("Authorization")` differ?
5. If a gateway picks the first token and drops the second, can the Spring backend still detect the original duplicate?
6. Why must `DefaultBearerTokenResolver` not be assumed to block **all** duplicate Authorization headers?
7. Why should duplicates be rejected before introspection, even if one of the two tokens is active?
8. When an `Authorization` contains `Bearer T1, Bearer T2`, should tokens be split or rejected?
9. If a request has a Bearer header and `access_token` in the query, why is merely "ignoring the query" not safe enough?
10. When the AS returns HTTP 200 with `active:false`, did authentication succeed?
11. When a token is active yet has a different audience, or lacks scope, how do the responses differ?
12. Why does MockMvc's `with(opaqueToken())` not prove `BearerTokenResolver` checked for duplicates?
13. Why does a DPoP `jti` replay check not replace a duplicate Authorization check?
14. What should be measured at CDN/gateway/Servlet to know the duplicate policy is truly effective without logging raw tokens?
15. If a token leaked into logs during a duplicate incident, is fixing the proxy alone enough?

**Remember:** **duplicate header tokens are a request-structure and credential-selection boundary bug, not an opaque-token content bug**. A protected API should accept only **one Authorization field with one Bearer token**, reject repeated fields even when identical, and never "repair" a request by picking the first/last token. In Spring Security, `DefaultBearerTokenResolver` typically reads one value via `getHeader(...)`, so **one must not assume it catches all duplicate field lines**; a strict `BearerTokenResolver` can check `getHeaders(...)` and comma-coalesced values, yet **ingress must block before proxies lose information**. Only after that should the RS introspect and check **`active`, audience, scope, revocation/caching, and data permissions**.

**Standards and Spring Security references:**

- **RFC 9110** — *HTTP Semantics*, especially section 5.3 Field Order/Multiple Field Lines: https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 6750** — *OAuth 2.0 Bearer Token Usage*, sections 2 and 3: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*, section 4.3.2: https://www.rfc-editor.org/rfc/rfc9700.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- Spring Security — *OAuth 2.0 Resource Server Bearer Tokens*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *DefaultBearerTokenResolver API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html
- Spring Security source — *DefaultBearerTokenResolver.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.java
