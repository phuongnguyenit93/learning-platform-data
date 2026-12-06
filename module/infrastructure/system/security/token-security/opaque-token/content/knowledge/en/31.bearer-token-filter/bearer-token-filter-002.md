# BearerTokenResolver

## 1. Context: who reads the token from an HTTP request?

Suppose `orders-api` is a **Resource Server (RS)** written with **Spring Boot and Spring Security**, and the **Authorization Server (AS)** issues an **opaque access token** to the Client. Request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_8N9x
Accept: application/json
```

Spring Security needs to extract the **access token value** from the HTTP request before verifying whether the token is valid. The component dedicated to **extracting the Bearer token** in the Servlet stack is **`BearerTokenResolver`**. A common implementation is **`DefaultBearerTokenResolver`**.

Different concerns must be kept separate:

- **Resolver:** Finds the Bearer credential in the request and detects certain invalid ways of presenting the token.
- **Bearer authentication filter:** Passes the found token into Spring's authentication flow.
- **Opaque token introspector:** Queries the AS to see whether the token is `active` and retrieves the necessary metadata.
- **Authentication/authorization:** Builds the principal/authorities and decides whether the request has permission to proceed.

**The resolver does not know whether the token has been revoked, what scopes it has, or which audience it is intended for.** A string with valid Bearer syntax is **not yet** a trustworthy access token.

In the **Bearer token filter** chapter, the **"BearerTokenResolver"** lesson belongs to the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The content guides how to choose where tokens are accepted, control HTTP headers and proxies, configure Spring Security for opaque tokens, handle errors, restrict credential sources, and connect to **introspection, issuer, audience, scope, expiration, revocation, caching, and fault tolerance**.

> **Principle:** Only extract credentials from **configured and trusted sources**, do not infer identity/permissions by parsing the token string, and do not expand how Bearer tokens are accepted without a genuine need and anti-leakage controls.

## 2. Position of BearerTokenResolver in the Servlet flow

```mermaid
flowchart TD
    C[OAuth Client] -->|HTTP request + Bearer credential| S[Spring Servlet SecurityFilterChain]
    S --> F[BearerTokenAuthenticationFilter]
    F --> R[BearerTokenResolver]
    R -->|Token string hoặc null / lỗi| F
    F --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I -->|Authenticated RFC 7662 introspection| A[Authorization Server]
    A -->|active + metadata| I
    P --> T[BearerTokenAuthentication]
    T --> X[SecurityContext]
    X --> Z[Scope / route / object authorization]
    Z --> B[Controller / service]
```

In Spring Security **6.x Servlet** (and versions with equivalent integration), the flow typically proceeds as follows:

1. `FilterChainProxy` selects the matching `SecurityFilterChain`.
2. `BearerTokenAuthenticationFilter` uses `BearerTokenResolver` to read the credential.
3. If a token is found, the filter creates a **`BearerTokenAuthenticationToken`** and calls `AuthenticationManager`.
4. For an opaque resource server, **`OpaqueTokenAuthenticationProvider`** uses `OpaqueTokenIntrospector` to verify via the AS.
5. If successful, Spring creates an authenticated `Authentication`, usually **`BearerTokenAuthentication`**, containing the principal/authorities and places it into `SecurityContext`.
6. The **route/method authorization** layer and business policy decide whether access to the resource is allowed.

Spring Security allows customizing the filter chain, authentication manager, and error handling. **The exact order of all filters is not an immutable list** across all applications and versions.

## 3. Contract of the BearerTokenResolver interface

In a Servlet Resource Server, the interface has the general form:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;

public interface BearerTokenResolver {
    String resolve(HttpServletRequest request)
        throws OAuth2AuthenticationException;
}
```

The snippet above is intended to explain the **API contract**: the actual import of the interface is in the `org.springframework.security.oauth2.server.resource.web` package. There is no need to redefine the interface when writing a Spring Security application.

| `resolve(request)` result | Meaning to the filter |
| --- | --- |
| Returns a **token string** | There is a credential to pass to the next authentication step |
| Returns **`null`** | No Bearer credential found in the sources/syntax recognized by the resolver |
| Throws **`OAuth2AuthenticationException`** | Request presents credentials improperly, inconsistently, or violates resolver policy |

**Do not return `""` or a fake principal in place of an absent token.** `null` signals that no token was extracted; whether the request can proceed is decided by other filters and authorization rules.

**Do not place network introspection calls inside the resolver** unless there is a special architectural reason: that is the responsibility of the authentication provider/introspector. Putting lookups in the resolver easily causes **double verification, hard-to-control exception mapping, or bypassing the Spring pipeline**.

## 4. DefaultBearerTokenResolver: the safest default behavior to start with

`DefaultBearerTokenResolver` is Spring Security's standard implementation for **Servlet**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    return new DefaultBearerTokenResolver();
}
```

Key behavior of the default resolver in Spring Security 6.x:

- Reads the access token from the **`Authorization` header using the Bearer scheme**.
- **Does not allow by default** tokens presented via the `access_token` form field in the HTTP request body.
- **Does not allow by default** tokens presented via the `access_token` URI query parameter.
- If a request presents a malformed token or uses multiple accepted methods simultaneously, the resolver can throw the corresponding OAuth Bearer error.
- **Does not introspect** and **does not validate JWT signatures**. The resolver only extracts the credential.

Example accepted with respect to token placement:

```http
Authorization: Bearer otk_example_8N9x
```

Example the default resolver **does not treat as an equivalent way to present a Bearer token**:

```http
GET /api/orders/42?access_token=otk_example_8N9x HTTP/1.1
Host: orders-api.example.test
```

The query case above usually causes the resolver **not to read the token from the query**; if the request requires authentication, authorization will reject it because there is no valid Bearer credential from the configured source. Malformed or conflicting cases can produce an error from the resolver; **do not rely on a fixed HTTP status without testing the running configuration**.

## 5. RFC 6750: Bearer token transmission methods

**RFC 6750** describes using OAuth 2.0 Bearer tokens in HTTP, including:

| Method | Form | Recommendation for Spring RS |
| --- | --- | --- |
| **Authorization header** | `Authorization: Bearer <token>` | **Default preference** over TLS |
| **Form-encoded body** | `access_token=<token>` in an appropriate HTTP form POST | Enable only for compatibility reasons and when all conditions are met |
| **URI query** | `?access_token=<token>` | **Avoid** due to logs, history, Referer, and leaks |

**Do not present a token via multiple methods at the same time.** RFC 6750 requires Clients **not to use more than one method to transmit the token in the same request**. If a gateway accepts both a Bearer header and a query token and picks "the valid one", it creates the possibility of **credential confusion** and can break auditing.

RFC 6750 describes the option of form/query transmission under specific conditions; **that does not mean every Spring RS must accept all three methods**. A header-only configuration reduces the leakage surface and is easier to control.

## 6. Bearer header syntax: scheme name vs. token value

Per the Bearer token syntax in RFC 6750, the credential part is formatted as:

```text
Authorization: Bearer <b64token>

b64token:
  ký tự được cho phép theo RFC 6750:
  chữ cái, chữ số, "-", ".", "_", "~", "+", "/"
  và dấu "=" ở cuối theo cú pháp.
```

**Distinctions:**

- The **authentication scheme** name `Bearer` must not be used to infer that the token is case-insensitive; **the access token value must generally be treated as a case-sensitive opaque string**.
- **Do not trim, lowercase, split, or Base64-decode** the raw token and send a different value to the AS.
- Whitespace, commas, newlines, or concatenated header values can create a malformed credential.
- An `Authorization: Basic ...` header **is not a Bearer credential**; it may be handled by a different authentication mechanism if configured.
- A `DPoP` header of a sender-constrained token **must not be automatically treated as Bearer**; it belongs to a profile with a different proof.

`DefaultBearerTokenResolver` checks syntax according to the Spring implementation. If the system has unusual compatibility requirements, verify against the **exact Spring version**, rather than silently modifying the string in a Controller to "self-support" it.

## 7. Request examples and extraction outcomes

| Request | What does a header-only resolver usually do? | Security implication |
| --- | --- | --- |
| `Authorization: Bearer otk_A1` | Returns `otk_A1` | **Not yet a valid token**, needs introspection |
| Missing `Authorization` | Returns `null` | Protected routes still require authentication |
| `Authorization: Basic abc...` | Does not extract Bearer | Does not convert Basic into Bearer |
| `Authorization: DPoP token...` | Does not extract Bearer under default resolver | DPoP requires its own profile verifier |
| `GET /api?access_token=otk_A1` | Does not read query by default | Avoids credentials in URLs |
| Form POST with `access_token=otk_A1` | Does not read form by default | Reduces request body leakage paths |
| `Authorization: Bearer` without token | Missing/invalid credential per parser | Does not grant access |
| `Authorization: Bearer A1 B2` | Malformed | Do not pick part of the string as the token |
| `Authorization: Bearer A1` and query `access_token=B2` | Query is ignored by default | When multiple sources are enabled, conflicts must be rejected |
| Multi-line or duplicate headers | Depends on Servlet/proxy normalization and Spring implementation | Test to block ambiguity/header smuggling |

**Do not claim that the resolver always detects every duplicate header variant across all Servlet containers and reverse proxies.** Upstream infrastructure may normalize/merge headers before Java sees them. You need an **edge canonicalization policy**, hop-by-hop testing, and rejection of ambiguous cases.

## 8. From `resolve()` to `BearerTokenAuthenticationToken`

A common misconception is thinking `BearerTokenResolver` "logs in" the user. In reality:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    C->>F: GET /api/orders/42, Authorization Bearer T1
    F->>R: resolve(request)
    R-->>F: T1 (raw credential)
    F->>M: BearerTokenAuthenticationToken(T1)
    M->>P: authenticate(request token)
    P->>A: Introspection T1 bằng credential của RS
    A-->>P: active + metadata theo caller policy
    P-->>M: Principal và GrantedAuthorities
    M-->>F: Authenticated result
    Note over F: Authentication được đặt vào SecurityContext
```

The resolver does not:

- Issue access tokens or refresh tokens.
- Verify JWT signatures.
- Call `/introspect` or `/revoke`.
- Distinguish issuer/audience/scope from an opaque token string.
- Create `sub` from an HTTP header or infer permissions for the request.
- Check permissions against orders, tenants, or objects.

Separating responsibilities allows **independent testing of the HTTP parser**, **testing of introspection responses**, and **testing of business authorization** without mixing failures.

## 9. Configuring a Spring Boot Resource Server with opaque tokens

Example environment: **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
# application.yml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

- `client-id` and `client-secret` here are the **RS's credentials for the AS introspection endpoint**, not the Client's access token.
- Real secrets must be supplied via a **secret manager/runtime injection**, not committed to YAML.
- `introspection-uri` must be a **trusted configured AS endpoint**, over TLS; not taken from the Client's request.
- These properties help Spring connect to **introspection**, but **do not automatically guarantee that all application issuer/audience/tenant or sender-binding rules are checked**.

`BearerTokenResolver` only determines **where the token lives in the HTTP request to the RS**; the Spring Boot properties above determine **where the RS queries the AS and with which credentials**. These are two independent trust boundaries.

## 10. Configuring SecurityFilterChain with the default Bearer header

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

  @Bean
  BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);
    return resolver;
  }

  @Bean
  SecurityFilterChain apiSecurity(
      HttpSecurity http,
      BearerTokenResolver bearerTokenResolver) throws Exception {
    return http
        .securityMatcher("/api/**")
        // Chỉ phù hợp với API stateless thực sự dùng bearer header,
        // không sao chép vào ứng dụng browser dựa vào session cookie.
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(bearerTokenResolver)
            .opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

**Why explicitly set both flags to `false`?** That is also the commonly used default behavior, but explicit declaration helps when reviewing **credential acceptance policy**. If another library or legacy code snippet enabled query/form parameters, this configuration expresses the **header-only** intent.

**Limitations of the example:**

- `securityMatcher("/api/**")` only protects routes matching this chain. A **fallback chain or deny-by-default policy** is needed for other routes.
- It does not include **contract-specific issuer/audience validation**, object authorization, or a DPoP/mTLS verifier.
- `csrf().disable()` is a decision dependent on an **API accepting only Bearer headers**; do not copy it blindly into BFF/session-cookie apps.
- `SCOPE_orders.read` comes from **GrantedAuthority after authentication**, not granted by the resolver.
- DSL names may vary by Spring version; verify against the actual running API.

## 11. Spring scope mapping: the resolver does not grant GrantedAuthority

AS introspection may return:

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "sub": "orders-sub-24",
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "exp": 1893456000
}
```

Spring opaque-token support typically maps scopes to authorities such as:

```text
SCOPE_orders.read
SCOPE_orders.write
```

Then `hasAuthority("SCOPE_orders.read")` permits the read route if authentication is valid. **The resolver does not know the contents of `scope` and does not generate authorities.**

You should distinguish:

- **Requested scope**: what the Client asks from the AS.
- **Granted scope**: what the AS actually grants per the grant.
- **Required scope**: what the RS demands for a specific endpoint.

Scope is a space-delimited list of tokens per OAuth, **case-sensitive and without automatic hierarchy**. `orders.readall` is not `orders.read`; an `orders.read` token does not automatically receive `orders.write`.

Finally, **route scope still does not replace object-level permissions**: `orders.read` does not by default allow viewing everyone's or every tenant's orders.

## 12. Why are issuer, audience, and expiry checked after the resolver?

Before introspection, the RS only has an **opaque** string:

```text
raw token = otk_example_8N9x
```

The resolver cannot reliably read:

```text
issuer      = ?
audience    = ?
scope       = ?
subject     = ?
expiration  = ?
revoked     = ?
```

That information must come from an **authenticated and trusted AS**, and then be verified by the RS per contract:

| Metadata | Meaning | If missing/wrong per RS policy |
| --- | --- | --- |
| `active` | Token is currently active in the introspection context | Do not create principal if not true |
| `iss` | Issuer accepted by the RS | Reject if required by contract and missing/wrong |
| `aud` | Token intended for `orders-api` | Reject tokens meant for another resource |
| `scope` | Permissions actually granted | Do not grant access if `orders.read` is missing |
| `exp` | Time when token expires | Do not allow expired tokens; bound cache by lifetime |
| `sub`/`client_id` | Subject/Client identity | Do not mix up user with Client or issuer |
| `cnf` if applicable | Sender-binding metadata | Do not skip mandatory DPoP/mTLS proof |

Per **RFC 7662**, `active` is a required field of a successful response, while the remaining fields are **optional per the standard** but may be required by the **AS–RS contract**. Therefore, the RS must ensure **sufficient evidence per policy**, without assigning absent fields a default value of "allow".

## 13. Header-only reduces the Bearer token leakage surface

A Bearer token is a **credential that whoever possesses it can use**, unless there is sender-binding or additional controls. Placing the token in multiple locations increases risks:

| Where the token appears | Typical leakage surface |
| --- | --- |
| `Authorization` header | Reverse proxy/APM debug logs if not redacted |
| URI query `access_token` | Access logs, browser history, analytics, Referer |
| Form body `access_token` | Request body logging, error reports, tracing |
| Cookie | Browser sends automatically, CSRF/session/cookie scope, and logging |
| Custom header | Gateway/client mismatches, spoofing, and log collectors |
| URL path | Route logging, cache keys, history, shared links |

**Header-only does not guarantee safety on its own.** The Gateway still needs to **strip tokens from access logs, traces, error responses, and support tickets**. The Client must store tokens safely and use HTTPS.

Do not write middleware that "looks for a token anywhere": e.g., trying `Authorization`, then query, then cookie, then an internal header; this makes the **credential source ambiguous** and opens bypass paths when those sources have different trust levels.

## 14. Why does Spring not enable form-body tokens by default?

`access_token` in a **form-encoded body** is a conditional RFC 6750 method. Spring allows enabling the corresponding option:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowFormEncodedBodyParameter(true);
resolver.setAllowUriQueryParameter(false);
```

Example solely to understand the mechanism:

```http
POST /api/legacy-operation HTTP/1.1
Host: orders-api.example.test
Content-Type: application/x-www-form-urlencoded

access_token=otk_example_A1&operation=status
```

**Do not enable it just to support a Client that is capable of sending an Authorization header.** Per RFC 6750, form transport has conditions on **HTTP method, content type, and body encoding**; do not treat arbitrary JSON/multipart bodies as valid ways to present a Bearer token.

Specifically:

- Form body is not used for **GET**, and must follow RFC/form handling conditions.
- A token must not be presented **simultaneously** in both the header and body.
- Reverse proxies/HTTP middleware may read/log the body, so redaction is required.
- File upload, webhook, or BFF APIs may have different body semantics; do not open the token parser system-wide just to serve one legacy route.
- If compatibility must be maintained, restrict **duration, Client, endpoint, TLS, and tests**.

Enabling form support does not make the token more trustworthy: **after extraction, introspection and authorization are still mandatory**.

## 15. Why should tokens via URI query not be enabled?

Setter API:

```java
// Chỉ minh họa API có tồn tại, KHÔNG KHUYẾN NGHỊ cho production.
DefaultBearerTokenResolver unsafeResolver = new DefaultBearerTokenResolver();
unsafeResolver.setAllowUriQueryParameter(true);
```

If a Client sends:

```http
GET /api/orders/42?access_token=otk_example_A1 HTTP/1.1
Host: orders-api.example.test
```

the token can be exposed to:

1. Reverse proxies, CDNs, and access logs that record the **full URL**.
2. Browser history or bookmarks.
3. Analytics and error tracking that receive URLs.
4. `Referer` in certain navigation/resource-loading flows.
5. Copied links, screenshots, chats, or support tickets.
6. Cache keys/URL replay and telemetry across intermediate layers.

RFC 6750 **does not recommend** using the URI query parameter; only consider it in restricted cases when better methods are unavailable. For modern Spring APIs, **prefer the Authorization header** instead of enabling query fallback.

If a legacy system already uses query tokens, there must be a plan to **migrate Clients, eliminate raw URL logging, and revoke exposed tokens when needed**, not just "flip a flag" on the resolver.

## 16. Sending tokens via multiple sources simultaneously is ambiguity

Suppose the request is:

```http
POST /api/orders HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer T_header
Content-Type: application/x-www-form-urlencoded

access_token=T_body&action=read
```

If the RS enables both form parameters and headers, the two credentials **T_header** and **T_body** create a conflicting situation. The safe outcome is to **reject the request due to multiple token presentation methods**, not to pick "whichever introspects as active" or "the first one".

Other anti-patterns:

- Gateway picks `Authorization` while the application picks the `access_token` query.
- Service mesh prefers a custom header while the Servlet container prefers the original header.
- One framework filter parses Bearer, another parses cookies/sessions and combines identities incorrectly.
- Client sends two different `Authorization` fields, and the proxy merges them into a string that each hop's parser interprets differently.

**Define exactly one authoritative credential source per security profile.** If multiple authentication forms exist on the same endpoint, there must be a vetted **precedence and conflict policy**, never silently picking the result with the highest privileges.

## 17. Custom headers: when must the header name be changed?

Spring allows changing the header that `DefaultBearerTokenResolver` reads, for example when a system has a **trusted, fully controlled** reverse proxy that forwards the credential in an internal header:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver gatewayBearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName("X-Gateway-Authorization");
    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);
    return resolver;
}
```

The resolver still processes the Bearer credential in the **chosen header**, without turning it into new permissions. **This code is dangerous if deployed without protecting the gateway's boundary.**

Only use if:

- External Clients **cannot access the RS directly**, bypassing the gateway.
- The Gateway **removes any Client-sent `X-Gateway-Authorization`** and **rewrites it** from a controlled source.
- Gateway→RS uses **TLS/mTLS or an authenticated, integrity-protected channel**.
- Proxy/RS logs **redact both `Authorization` and the custom header**.
- Documentation explicitly states the RS will **not fall back** to `Authorization`, query, or cookie if the trusted header is absent.
- Actual tests confirm header spoofing, duplicates/conflicts, and gateway bypass are blocked.

**Do not change the header just because the frontend hits CORS preflight.** CORS is handled by configuring appropriate origins/methods/allowed headers, **not a reason to move credentials to an untrusted source**.

## 18. Trusted gateway contract: avoiding header spoofing and auth bypass

```mermaid
flowchart LR
    U[Untrusted internet Client] --> G[Trusted API Gateway]
    G -->|Remove client-supplied internal header| K[Rewrite internal credential header]
    K -->|Authenticated network channel| R[Spring RS]
    U -. Direct connection must be denied .-> R
    R -->|BearerTokenResolver reads trusted header| F[Bearer authentication filter]
    F --> A[AS introspection]
```

**Threat:** if an attacker sends on their own:

```http
X-Gateway-Authorization: Bearer stolen_or_attacker_token
```

and the RS directly trusts that header, the attacker can **bypass the gateway's forwarding flow**. If the gateway also forwards the Client-sent header as-is without overwriting it, the custom header is simply **a second Bearer header**.

Additional controls:

1. At the edge: **strip/overwrite**, do not append.
2. On the network: **block direct-to-RS** and restrict internal callers.
3. In the gateway: maintain single-credential-per-request semantics, rejecting duplicate/ambiguous fields.
4. In the RS: only read the signed-off header, without enabling insecure fallbacks.
5. In auditing: record request ID and policy outcome; **do not log token/header values**.

Having the gateway inject a header only protects **credential transport**; **the RS must still verify the token via the AS** and check scope/audience/permissions, unless the architecture alters the trust boundary and undergoes a separate security review.

## 19. When is a custom BearerTokenResolver implementation needed?

Most applications should use **`DefaultBearerTokenResolver`**. Writing a custom `BearerTokenResolver` should only be done when there is a **clear requirement not met by standard configuration**, such as:

- Limiting the **maximum length** of the credential before performing network introspection.
- Adding a **rejection policy** for a multi-header case already normalized at the edge.
- Integrating a **trusted proxy contract** that cannot be solved solely with `setBearerTokenHeaderName(...)`.
- Supporting a controlled migration profile with a deprecation schedule for the old transport.

A custom resolver should not:

- Parse an opaque string into `sub`/`scope` using regex.
- Use `Base64.getDecoder()` to decide who gets access.
- Call `/introspect` itself and return `"active"` or create a principal.
- Read cookie/query/header "whichever comes first" without defining conflicts.
- Return a fixed fallback token when input is missing.
- Log raw tokens for debugging.

In production, a custom resolver requires **unit tests with malformed/duplicate requests, integration tests through a real proxy, and a security review** because mistakes here affect every protected route.

## 20. Custom resolver example: length limit before introspection

A custom resolver can **delegate extraction to `DefaultBearerTokenResolver`**, then apply a length policy. Do not rewrite the RFC 6750 parser:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.BearerTokenError;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

public final class LengthLimitedBearerTokenResolver implements BearerTokenResolver {
  private final BearerTokenResolver delegate = new DefaultBearerTokenResolver();
  private final int maxLength;

  public LengthLimitedBearerTokenResolver(int maxLength) {
    if (maxLength <= 0) {
      throw new IllegalArgumentException("maxLength must be positive");
    }
    this.maxLength = maxLength;
  }

  @Override
  public String resolve(HttpServletRequest request)
      throws OAuth2AuthenticationException {
    String token = delegate.resolve(request);
    if (token == null) {
      return null;
    }
    if (token.length() > maxLength) {
      throw new OAuth2AuthenticationException(
          new BearerTokenError(
              "invalid_request",
              HttpStatus.BAD_REQUEST,
              "Bearer token exceeds the accepted length",
              null));
    }
    return token;
  }
}
```

Register **in place of the default resolver**:

```java
@Bean
BearerTokenResolver bearerTokenResolver() {
    // Chỉ là giới hạn ví dụ; cần dựa trên token format của AS.
    return new LengthLimitedBearerTokenResolver(4096);
}
```

**Limitation:** 4096 is only an **illustrative value**, not an RFC limit. Some token formats or gateways may use longer values; capping too short will reject valid Clients. A custom resolver does not replace header/body limits at the **web server and reverse proxy**, nor does it perform policy-compliant introspection.

Spring Security has version-specific exception/error classes; verify imports/constructors against the **actual Spring Security version** and test HTTP error mapping. Error messages **must not contain the token**, avoiding credential leaks.

## 21. How do resolver errors differ from token validation errors?

Suppose three requests hit the same endpoint `GET /api/orders/42`:

| Request | Detecting component | Cause |
| --- | --- | --- |
| `Authorization: Bearer A B` | Resolver/parser | Bearer header does not have accepted syntax |
| `Authorization: Bearer T_revoked` | Introspector/provider | Token extracted, but AS returns `active:false` |
| `Authorization: Bearer T_active`, missing `orders.read` | Authorization | Token may be active but lacks required authority |

The first two do not produce a valid authenticated principal, but for different reasons; the third **may have authenticated successfully** before being denied permission.

Per **RFC 6750**, common error types are:

- **`invalid_request`**: request passes credentials with invalid syntax, uses multiple token presentation methods, or is otherwise invalid.
- **`invalid_token`**: token is expired, revoked, malformed in the sense of an invalid token, or otherwise unacceptable.
- **`insufficient_scope`**: token lacks the scope required for the resource.

Do not infer the HTTP code solely from an exception name in one class; **the Spring filter, entry point, access denied handler, custom adapters, and version** together determine the response. Test **body, status, and `WWW-Authenticate`**.

## 22. HTTP status codes: 400, 401, 403 and introspection errors

| Scenario | Decision | Common HTTP/profile |
| --- | --- | --- |
| No credential for protected route | Unauthenticated | **401** and Bearer challenge |
| Two invalid Bearer sources in one request | Malformed request | **400 `invalid_request`** when profile/mapping fits |
| Malformed Bearer header | No valid credential | **400/401** depending on exact error type and Spring mapping |
| Revoked/expired token | Invalid token | **401 `invalid_token`** |
| Token with wrong issuer/audience per RS contract | Failed verification | **401 `invalid_token`** when appropriate |
| Active token but missing scope | Authenticated but lacks permission | **403 `insufficient_scope`** when appropriate |
| Token with right scope but wrong owner/tenant | No business permission | **403** or **404** per contract |
| AS introspection timeout/5xx | Unable to verify | **Deny**; **503** or dedicated infrastructure error when configured |

Example Bearer challenge when a token is invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example when scope is missing:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Do not disclose** tokens, secrets, email, `sub`, raw introspection responses, or internal policy details in error details. `WWW-Authenticate` attributes must conform to RFC/profile and balance the information the Client actually needs.

### When the AS errors, do not assume `active:true`

Timeouts, TLS errors, HTTP 5xx, or wrong RS introspection credentials **do not mean** the user's token was confirmed invalid. But because the RS **cannot verify it**, the request must still **be rejected**. If distinguishing `503` from `401` is needed, **exception translation/error handling** must be configured per the Spring version; do not assume `DefaultBearerTokenResolver` or `BearerTokenAuthenticationFilter` automatically separates all network errors.

## 23. `permitAll()` and malformed Bearer tokens: an interaction to test

Suppose you want `GET /api/status` to be public:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/status").permitAll()
    .requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll())
```

With a **request without `Authorization`**, `/api/status` can proceed because authorization allows it. However, if a Client sends a **malformed `Authorization: Bearer ...`** to this route, the **Bearer authentication filter** may process the token and return an error **before the `permitAll()` rule is applied**.

Do not document "`permitAll()` means all authentication headers are ignored." In applications with public endpoints, explicitly test:

1. No token → public response succeeds.
2. Malformed Bearer token → deterministic behavior, no credential leak.
3. Inactive token → does not accidentally grant permissions due to a public route when unintended.
4. Multiple `SecurityFilterChain`s → whether the request enters the right chain and filter.

If an endpoint must **completely bypass Bearer processing** for protocol reasons, that is a **security chain matching and route design** issue, not a reason for the resolver to silently ignore the header only when the token is invalid.

## 24. DPoP is not just "Bearer in another header"

**DPoP — Demonstrating Proof-of-Possession (RFC 9449)** is a sender-constraining mechanism. A DPoP access token can be presented per the profile:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP otk_dpop_bound_example
DPoP: <signed-proof-jwt>
```

Key requirements of the **Resource Server**:

- Verify that the proof JWT **is signed by the key matching** the token's binding, usually `cnf.jkt`.
- Check **`ath`** binding the proof to the presented access token.
- Check method/URL **`htm`/`htu`** against the target URI properly determined through proxies.
- Check `iat`, `jti`, and **replay detection**; nonce if the profile applies.
- Ensure a DPoP-bound token **is not accepted under the Bearer scheme alone**.

**`DefaultBearerTokenResolver` is not a DPoP checker.** Simply converting `Authorization: DPoP ...` to `Authorization: Bearer ...` in a gateway can **strip proof-of-possession and create a downgrade**, even if the token string looks like an opaque Bearer token.

When an architecture uses DPoP, choose an **appropriate Spring version integration/profile or a vetted pipeline** to properly accept the DPoP scheme and verify the proof and binding. **A resolver that only extracts a token string lacks the full context to prove sender-binding.**

## 25. mTLS-bound tokens: the Bearer header may still exist

An **mTLS certificate-bound access token (RFC 8705)** binds the token to a TLS Client certificate. In this model, the request may still use:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_mtls_bound_example
```

but **in addition to the Bearer token**, the RS or gateway must confirm that the **client certificate was actually authenticated at the TLS connection** and matches the binding metadata, typically `cnf["x5t#S256"]`.

Therefore:

- `BearerTokenResolver` only extracts the raw token.
- Introspection/metadata validation tells the RS which certificate the token is bound to.
- The TLS/mTLS layer provides the **authenticated peer certificate**, not a Client-declared string.
- The sender-binding validator compares the certificate thumbprint per contract.
- If a proxy terminates TLS, there must be a **trusted propagation contract**; do not trust `X-Client-Cert` directly from the Internet.

**Reading the Bearer token properly is not enough** to accept an mTLS-bound token. If `cnf` is required but no trustworthy peer certificate is present, reject; do not fall back to bearer-only.

## 26. BearerTokenResolver does not distinguish opaque tokens from JWTs

The resolver sees:

```text
Authorization: Bearer <credential>
```

It should not pick a trust policy based on whether the string contains dots, can be Base64-decoded, or looks like a JWT. Those differences belong to the **authentication provider/validator**:

| Criterion | Opaque access token | JWT access token |
| --- | --- | --- |
| Resolver receives token | Bearer header per policy | Also Bearer header per policy |
| Verification | Usually `OpaqueTokenIntrospector` queries AS | `JwtDecoder` checks signature and claims |
| Metadata | AS introspection response | Claims from verified JWT |
| Expiration | AS state and `exp` per contract | JWT `exp` and local validators |
| Revocation | AS returns `active:false`, with possible cache lag | Requires state/denylist or extra measures for early revocation |
| Scope/audience | RS checks introspection metadata | RS checks verified claims |
| Data directly readable from token | No if random opaque reference | JWT JWS payload is usually readable; signature does not encrypt |

Switching an RS from opaque introspection to JWT validation requires **changing the trust/validator contract and tests**, not just reconfiguring `BearerTokenResolver`.

Do not turn `BearerTokenResolver` into a "try introspection; if that fails decode JWT; if both fail allow guest" mechanism — that is a **dangerous downgrade/fallback chain** without a clearly designed profile and issuer trust.

## 27. WebFlux does not use Servlet BearerTokenResolver

Spring Security has distinct **Servlet** and **Reactive WebFlux** pipelines:

| Servlet MVC | Reactive WebFlux |
| --- | --- |
| `HttpServletRequest` | `ServerWebExchange` |
| `SecurityFilterChain` and `HttpSecurity` | `SecurityWebFilterChain` and `ServerHttpSecurity` |
| `BearerTokenResolver` | Reactive **`ServerAuthenticationConverter`** for Bearer credentials |
| `DefaultBearerTokenResolver` | Typically **`ServerBearerTokenAuthenticationConverter`** |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |

Illustrative Reactive configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
  return http
      .authorizeExchange(auth -> auth
          .pathMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyExchange().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(Customizer.withDefaults()))
      .build();
}
```

The code above is **illustrative** and does not fully describe CSRF/cookies/trust/proxies/issuers/sender binding. A Reactive application must configure an appropriate **Bearer converter** instead of passing a **Servlet `BearerTokenResolver`** into WebFlux.

**Do not use blocking introspection/network calls in the reactive event loop** in a way that breaks scalability. Regardless of stack, **token source, validation, scopes, and permissions** must still be enforced consistently.

## 28. Introspection caching is not the resolver's responsibility

For opaque access tokens, each request could cause the RS to call introspection. Valid caching reduces latency but introduces **revocation staleness**. The appropriate component to cache **verified metadata** is usually a decorator/layer around the introspector or a separate validation service, **not the HTTP resolver**.

```mermaid
flowchart TD
    H[HTTP request] --> R[BearerTokenResolver extracts T1]
    R --> C{Trusted introspection cache hit?}
    C -- No --> A[AS introspection]
    A --> V{Active and metadata policy valid?}
    V -- No --> D[Deny]
    V -- Yes --> K[Store bounded metadata snapshot]
    K --> X[Authenticated principal]
    C -- Yes --> X
    X --> P[Scope + object authorization]
```

Cache design needs:

1. **Keying** by internal token fingerprint/HMAC, without putting raw Bearer credentials into logs/public cache keys.
2. Separating **issuer, RS/caller identity, tenant/trust context** when they affect metadata visibility/decisions.
3. Positive TTL bounded by **`exp` if present**, the revocation staleness budget, and policy.
4. Caching only the **fields needed for verification**; do not dump email/PII unnecessarily.
5. **Never extending stale cache entries on AS timeout** to grant access.
6. Having a way to **invalidate/suspend an issuer** if an incident or revocation needs to block faster than the TTL.

```text
positive_cache_ttl = min(
  configured_max_ttl,
  token_remaining_lifetime_if_known,
  revocation_staleness_budget,
  trust_policy_limit
)
```

**The resolver returning the same token string does not mean every request using that token has the same authorization.** Object permissions, tenant, token state, and sender proof (if applicable) can change between requests; caching must not skip request-specific checks.

## 29. Revocation: does the resolver know if a token has been revoked?

**No.** The resolver only extracts string T1 from the HTTP header; it can return the same T1 before and after the AS revokes the token.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as BearerTokenResolver
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    C->>R: Bearer T1 trước revoke
    R-->>I: Raw token T1
    I->>A: Introspect T1
    A-->>I: active=true
    A->>A: Token T1 bị revoke
    C->>R: Bearer T1 sau revoke
    R-->>I: Vẫn raw token T1
    I->>A: Introspect lại nếu cache miss/expired
    A-->>I: active=false
    Note over I: Authentication phải bị từ chối
```

Per **RFC 7009**, a Client can ask the AS to revoke a token per applicable policies. However, **revoking does not change the Bearer token string**; it changes the state that the AS/RS must observe. An RS cache may keep `active:true` within the valid TTL window if there is no invalidation.

**Do not create a separate resolver that "checks if a token is revoked" using an HTTP header denylist table** unless the architecture assigns that responsibility; instead, design **token validation/revocation state** at the provider/introspector and a clear propagation path.

## 30. During an introspection outage, the resolver must not have a "fallback secret"

Some anti-patterns stem from fear of AS downtime:

```text
if introspection_timeout:
    accept_raw_token_from_resolver()

if introspection_is_5xx:
    use_last_positive_cache_forever()

if Authorization_header_missing:
    read_token_from_untrusted_cookie_or_query()

if token_is_malformed:
    create_guest_principal_with_admin_scope()
```

**All of these are wrong for a protected API.** These behaviors turn a **network error** or **parser error** into an authorization grant path.

Appropriate approach:

- Use **bounded timeouts, connection pooling, bulkheads, and bounded retries/backoff** on the introspection HTTP client.
- Only use cached validations that remain valid per **TTL/trust policy**.
- If valid token evidence is missing, **fail closed**.
- **Distinguish telemetry** for malformed Bearer requests, inactive tokens, AS outages, and insufficient scope.
- Inform Clients of errors per the **HTTP contract**, without leaking AS secret details.

An HTTP 503 for an AS outage can be helpful, but **it is not mandatory default behavior performed by the resolver**. To distinguish expired states from infrastructure errors, exception mapping must be configured at the authentication layer.

## 31. Logging, tracing and privacy of token extraction

A custom resolver is an error-prone location:

```java
// SAI: không log Bearer token ngay cả ở DEBUG.
// logger.debug("Incoming bearer token: {}", token);
```

Places to audit:

| Location | Risk | Control |
| --- | --- | --- |
| Reverse proxy / gateway | Logging `Authorization` or custom proxy header | Redact both, audit configuration |
| Servlet request logging filter | Printing full headers, query, form body | Field allowlist, do not capture credentials |
| Custom resolver | Logging raw token on parsing failure | Log only reason code/request ID |
| HTTP introspection client | Logging Basic credentials and `token=...` form field | Redact request headers/body |
| APM / tracing | Auto-capturing HTTP payloads or principal attrs | Disable secret capture, restrict vendor |
| Support tickets / `curl` examples | Pasting real tokens | Dummy tokens and request IDs |
| SIEM / metrics | Unbounded global token fingerprints | Per-scope HMAC, IAM/retention, no metric labels |

Suggested **minimal** audit event:

```json
{
  "event_id": "evt-208a",
  "request_id": "req-88bd",
  "rs": "orders-api",
  "credential_source": "authorization_header",
  "authentication_result": "rejected",
  "reason": "malformed_bearer_header",
  "route_template": "/api/orders/{id}"
}
```

Do not include raw tokens or subject/email in the event just to know the error occurred in the resolver. **A random opaque token is not "harmless" data**: if still active and bearer-only, a copy of the raw token can be used as a credential.

## 32. Threat model: security flaws specific to the Bearer token extraction layer

| Threat | Attack condition | Possible consequence | Mitigation |
| --- | --- | --- | --- |
| **Query token leakage** | RS enables `setAllowUriQueryParameter(true)` | Token enters logs/browser history | Header-only, URL redaction, Client migration |
| **Header spoofing** | RS trusts `X-Gateway-Authorization` from the Internet | Forges trusted-proxy credential source | Edge strip/overwrite, block direct RS access |
| **Duplicate header ambiguity** | Proxy and Servlet interpret two headers differently | Mismatch between gateway policy and RS | Normalize/reject at edge, integration tests |
| **Multiple token transports** | Header and body/query both contain credentials | Token confusion, wrong audit, or bypass | Reject ambiguous requests, single source |
| **Token normalization** | Custom resolver lowercases/trims/splits raw token | Wrong credential, identity mix-up, or validation issue | Preserve exact token bytes/string per parser |
| **Resource mismatch** | Token active but RS does not check `aud` | API A's token used at API B | Issuer/audience contract validation |
| **Unbounded token size** | Attacker sends an extremely long header | Parser/log/introspection load | Header limits at edge/server, suitable length policy |
| **Credential logged by instrumentation** | Debug/filter/APM auto-captures headers | Token theft, privacy exposure | Redaction at every hop, tracing allowlist |
| **Sender-binding downgrade** | DPoP/mTLS-bound token processed as Bearer-only | Replay of copied token | Verify `cnf` and proof, no fallback |
| **Auth fail-open** | AS timeout or exception swallowed | Permits unverified credential | Fail closed, typed errors, bounded cache |
| **Chain mismatch** | `/admin` does not match protected chain | Route bypasses filter/authorization | Matcher/ordering tests, protected fallback |
| **Cross-tenant identity mix-up** | RS mixes `sub` across issuers/tenants | Reading another user's data | Namespace identities, object-level authorization |

**STRIDE** can supplement the model above: Spoofing (trusted header), Tampering (proxy rewriting), Information disclosure (query/logs), Denial of Service (oversized headers), Elevation of privilege (fail-open). However, distinguish **realistic attacker capabilities in the system** from flaws that could only happen when enabling an unused configuration.

## 33. Unit testing DefaultBearerTokenResolver

Example testing **the resolver directly without needing a Spring Context/AS** using Spring Mock Servlet request and JUnit:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class BearerResolverUnitTest {

  private final DefaultBearerTokenResolver resolver =
      new DefaultBearerTokenResolver();

  @Test
  void acceptsAuthorizationBearerHeader() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer otk_A1");

    assertEquals("otk_A1", resolver.resolve(request));
  }

  @Test
  void missingBearerHeaderReturnsNull() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");

    assertNull(resolver.resolve(request));
  }

  @Test
  void queryTokenIsNotAcceptedByDefault() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");
    request.setQueryString("access_token=otk_query");
    request.addParameter("access_token", "otk_query");

    assertNull(resolver.resolve(request));
  }

  @Test
  void malformedBearerHeaderIsRejected() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/42");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer A1 B2");

    assertThrows(OAuth2AuthenticationException.class,
        () -> resolver.resolve(request));
  }

  @Test
  void headerAndEnabledFormBodyMustNotBeCombined() {
    DefaultBearerTokenResolver formEnabled = new DefaultBearerTokenResolver();
    formEnabled.setAllowFormEncodedBodyParameter(true);

    MockHttpServletRequest request =
        new MockHttpServletRequest("POST", "/api/orders");
    request.setContentType("application/x-www-form-urlencoded");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer otk_header");
    request.addParameter("access_token", "otk_body");

    assertThrows(OAuth2AuthenticationException.class,
        () -> formEnabled.resolve(request));
  }
}
```

**This test targets typical Spring Security 6.x API behavior.** Parser details may change across versions/Servlet stacks, so rerun when upgrading Spring. It **does not check whether the token has `active:true`**, does not call the AS, and does not check `scope`.

If adding a custom trusted header, write tests proving only the **configured** header is used and a token from the original `Authorization` header **does not become an automatic fallback**.

## 34. Testing with MockMvc: must send real HTTP headers

Spring Security Test has the `opaqueToken()` helper to create a simulated principal/authorities. It is useful for testing **route authorization**, but **may bypass `BearerTokenResolver` itself and network introspection**.

To verify the resolver within the filter chain, tests must send headers like a real request:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class OrdersBearerIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void protectedRouteWithoutBearerMustReject() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized());
  }

  @Test
  void malformedBearerMustNotReachController() throws Exception {
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION, "Bearer A1 B2"))
        .andExpect(result -> {
          int code = result.getResponse().getStatus();
          // Xác định status chính xác theo entry point / filter config.
          if (code < 400 || code >= 500) {
            throw new AssertionError("Expected client-side rejection");
          }
        });
  }
}
```

**This is an integration test skeleton** requiring `@SpringBootTest` or `@WebMvcTest` as appropriate, `@AutoConfigureMockMvc`, a real security chain, and a test app setup; it is not a standalone runnable file. Testing an **active** token also requires a **fake/mock `OpaqueTokenIntrospector`** or AS stub in the test environment, along with a business controller fixture.

Be **careful** with mocks:

- Mocking `OpaqueTokenIntrospector` can test the filter and resolver, but **does not test HTTP Basic/TLS/network introspection**.
- The `opaqueToken()` post-processor can bypass **both the resolver and the introspector**.
- Mocking HTTP AS introspection returning `active:false`/scope/audience/exp helps verify the **integration contract**; evaluate the validator being used.
- Only testing with a real reverse proxy/gateway catches **header normalization/stripping** that may occur at a hop before the Servlet.

## 35. Test matrix: catching bugs at the right layer

| Test case | Input data | Layer that must check |
| --- | --- | --- |
| Syntactically valid Bearer header | `Authorization: Bearer T1` | Resolver returns T1; no permissions yet |
| Missing Bearer header | Request with empty header | Resolver returns null; protected route denies |
| Basic header | `Authorization: Basic ...` | Resolver does not treat as Bearer |
| Malformed header | `Bearer T1 T2` | Resolver/filter rejects |
| Duplicate Authorization | Two headers/combined form | Edge + Servlet integration unambiguous |
| Header and form both contain tokens | Form POST when form enabled | Resolver rejects conflict |
| Query token | `?access_token=T1` | Default resolver does not use query |
| Custom header from Internet | `X-Gateway-Authorization` | Gateway strips and RS blocks direct access |
| Client spoofs trusted proxy header | Forged header | Gateway overwrites and trusted channel |
| Token with differing case characters | T1 and t1 | No automatic lowercasing/normalization |
| Very long token | Exceeds contract length | Edge/resolver rejects in controlled way |
| Unparseable opaque token | Random string | Resolver extracts as-is, introspector handles |
| Revoked token | `active:false` | Provider does not create Authentication |
| Wrong issuer/audience | `active:true` but wrong metadata | Validator per RS contract rejects |
| Missing scope | `active:true`, missing `orders.read` | Authorization 403 when appropriate |
| Wrong owner/tenant | Right scope, another principal's object | Business policy denies |
| AS timeout/HTTP 5xx | No fresh metadata | Fail closed, separate infra error |
| Wrong AS introspection credentials | Endpoint rejects RS caller | Do not treat user token as inactive |
| Positive cache after revoke | Stale snapshot within TTL | Enforce revocation staleness budget |
| DPoP-bound without proof | Raw token only | Sender verifier rejects, no downgrade |
| mTLS-bound wrong cert | Thumbprint does not match `cnf` | Sender verifier rejects |
| Public endpoint with malformed token | `permitAll()` + invalid header | Check filter behavior before route |
| Multiple `SecurityFilterChain`s | Route outside `/api/**` | Proper fallback protection present |
| Logs/APM | Test header and query tokens | No raw credentials written |

**Prioritize testing negative paths**, not just one successful request. An API that "works" while still accepting wrong-source or wrong-audience tokens is not secure.

## 36. Multiple SecurityFilterChains: which chain does the resolver run in?

Suppose a system has:

```text
/api/**           -> opaque Resource Server, BearerTokenResolver
/internal/**      -> internal authentication policy
/actuator/health  -> public/limited health policy
other paths       -> deny by default
```

In Spring Security Servlet, **`FilterChainProxy` chooses the first matching chain**. If the Bearer filter is only on `/api/**`, `/internal/**` requests may **bypass that resolver** — which is right if the internal policy is designed separately, but very dangerous if developers assume every request is introspected.

Chain checklist:

1. Explicit `@Order` when using multiple chains and overlapping matchers.
2. Each chain's `securityMatcher` covers the intended routes.
3. Remaining chains have a deny/protect policy, **never letting sensitive routes fall outside every chain**.
4. Each chain uses the **right token profile**; do not reuse a query-token resolver across all routes just for one legacy endpoint.
5. Test new and public routes with both **valid and invalid Bearer headers** to check interactions.

**Do not write a resolver that conditionally returns `null` for `/admin` and assume that route is thereby protected.** `null` only means the resolver does not hand a credential to the Bearer filter; authorization in the corresponding chain decides whether to grant access.

## 37. Case study: migrating a legacy API from query tokens to Bearer headers

A company has a `legacy-mobile` app that previously called:

```http
GET /api/orders/42?access_token=old_token HTTP/1.1
Host: orders-api.example.test
```

The engineering team wants to migrate the Spring Resource Server to **opaque introspection**, but fears breaking old Clients. Two options:

**Unsafe option:**

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowUriQueryParameter(true);
// Không đặt ngày kết thúc, không kiểm CDN/proxy logs.
```

The application runs, but **continues leaking tokens via URLs** and encourages new Clients to rely on a discouraged method.

**Controlled migration option:**

1. **Measure which Clients/routes still use query**, collecting aggregate metrics only, without logging raw query tokens.
2. **Update Clients** to send `Authorization: Bearer ...` over HTTPS.
3. **Isolate a legacy compatibility path** if everything cannot be migrated immediately, reducing audience/scope/token TTL and limiting what it can access (if the contract allows).
4. **Redact queries** at the edge, gateway, CDN, and analytics; identify tokens at risk of exposure.
5. If form/query must be temporarily enabled, **record a risk exception and removal date**, and check duplicate sources.
6. **Do not open query support for the entire RS** if it can be isolated to a separate service/chain.
7. Add tests ensuring the **new API rejects query tokens**, while verifying migrated Client functionality.
8. After the deadline, **disable the legacy resolver** and consider revoking tokens exposed in logs when there is evidence/risk.

### After migration, introspection and permissions are still required

Switching from URL query to `Authorization` does not verify the token itself. The RS must still ask the AS for `active`, check `iss`/`aud`/`scope`/`exp`, protect cache/revocation, and enforce **object authorization**. A token in the right header intended for `billing-api` still must not access `orders-api`.

## 38. Production review checklist for BearerTokenResolver

| Question | Verification criterion |
| --- | --- |
| Does documentation identify the right token source? | Authorization header is the default for protected APIs |
| Are form/query disabled? | `setAllowFormEncodedBodyParameter(false)` and `setAllowUriQueryParameter(false)` |
| If there is a legacy exception, is there an owner/deadline? | Risk acceptance and removal plan |
| Is the token value preserved intact? | No arbitrary lowercasing/splitting/decoding |
| Are malformed/duplicate credentials clearly handled? | Edge + resolver negative tests |
| Is a custom header genuinely trusted? | Gateway strip/overwrite, network isolation |
| Is direct RS access bypassing the gateway blocked? | Network/ingress policy tests |
| Do Spring Security chains match the right routes? | Matcher/order/fallback tests |
| Is `permitAll()` with a malformed header tested? | Filter behavior test |
| Does the resolver only parse, without granting permissions itself? | Code review and unit tests |
| Do opaque tokens go through a standard introspector? | AS contract integration tests |
| Are RS introspection credentials protected? | Secret manager, TLS, caller policy |
| Is `active:false` rejected? | Negative integration test |
| Are `iss`/`aud`/`exp` checked per contract? | Validation tests |
| Are scopes mapped accurately to `SCOPE_...`? | Route authorization tests |
| Is object/tenant authorization in place? | Cross-user/tenant negative tests |
| Do DPoP/mTLS, if present, avoid falling back to Bearer? | Sender-binding tests |
| Does metadata caching have a finite TTL? | Exp/revocation/cache config evidence |
| Does an AS outage fail closed? | Fault injection |
| Are tokens/logs redacted at every hop? | Gateway/APM/RS trace inspection |
| Does WebFlux use an appropriate converter? | No confusion with Servlet resolver |
| Are parser and headers tested on Spring upgrades? | Version-specific regression suite |

**A PASS on the checklist requires tests or real configuration evidence**, not merely "added the Spring Security dependency."

## 39. Common misconceptions

1. **"`BearerTokenResolver` authenticates the token."** False: it only extracts the credential.
2. **"Having `Bearer` in the header means `active:true`."** False: it must be verified via the AS/appropriate JWT validator.
3. **"An opaque token must be Base64-decoded to get `sub`."** False: an opaque reference is not a user profile.
4. **"`DefaultBearerTokenResolver` reads query `access_token` by default."** False under standard default configuration.
5. **"RFC 6750 describes query, so every RS must enable query."** False: it is not mandatory, and query is discouraged.
6. **"Form body `access_token` can be sent with any HTTP method and content type."** False: there are RFC conditions.
7. **"If header and form have two tokens, pick the active token."** False: multi-transport ambiguity must be rejected.
8. **"The token string is case-insensitive because `Bearer` is the scheme."** False: the token value must be preserved.
9. **"Changing to a custom header is safer than the default."** Not if callers can forge the header or the gateway fails to check it.
10. **"The gateway automatically sanitizes all duplicate headers."** Do not assume; verify the implementation.
11. **"`setBearerTokenHeaderName` verifies the gateway's signature."** No: it only selects the header name.
12. **"Spring `opaqueToken()` automatically guarantees issuer/audience for every API."** No: an AS–RS contract/validation is needed.
13. **"`active:true` is enough to view any order."** No: scope and object rights are still needed.
14. **"Bearer resolver returning `null` means the request is allowed as guest."** No: authorization rules decide.
15. **"`permitAll()` skips the Bearer filter even when the header is malformed."** Not by default; must be tested.
16. **"Introspection timeout means the token is revoked."** No: that may be an AS/network error, though it must still fail closed.
17. **"Caching positive forever prevents AS outages from affecting us."** False: it extends revocation/stale trust risk.
18. **"`BearerTokenResolver` immediately knows when a token was just revoked."** No: state is provided by AS/validation.
19. **"`Authorization: DPoP` just needs to be rewritten to Bearer."** False: that can cause a proof-of-possession downgrade.
20. **"An mTLS-bound token has a Bearer header so we don't need to check the certificate."** False: binding must be verified.
21. **"Servlet resolvers work directly in WebFlux."** No: different request/converter stacks.
22. **"JWT and opaque tokens require two different Bearer parsers to verify."** Not necessarily: the difference is in validation.
23. **"CORS is enough to stop an attacker from calling the API with a Bearer token."** No: CORS does not replace OAuth authorization.
24. **"Logging an opaque token does not expose email, so it's safe."** False: a raw bearer token is a credential.
25. **"Using the `opaqueToken()` post-processor proves the resolver works properly."** No: the helper may bypass the resolver.
26. **"After changing the header, we don't need to test the reverse proxy."** False: the boundary at the proxy is central.

## 40. Self-check questions and exercises

### Theory questions

1. What parameter does `BearerTokenResolver` take and what type does it return? When does it return `null`?
2. Why can the resolver not reliably read `sub`, `scope`, or `aud` from an opaque token string?
3. What are the distinct roles of `BearerTokenAuthenticationFilter`, `AuthenticationManager`, and `OpaqueTokenIntrospector`?
4. Per RFC 6750, what are the ways to present a Bearer token? Which does Spring prefer by default?
5. Why can a token in a URI query leak via history/logs/Referer?
6. Under what circumstances is a system permitted to consider form-encoded bodies, and what constraints are needed?
7. What must happen if a request contains tokens in both the header and form when both sources are allowed?
8. Why must raw access tokens not be arbitrarily lowercased or Base64-decoded?
9. What does `setBearerTokenHeaderName(...)` solve and what does it not solve?
10. What must a trusted gateway do before forwarding credentials in a custom header to the RS?
11. When a request with a malformed header hits a `permitAll()` route, why can an authentication error still occur?
12. Is RFC 7662's `active:true` enough for an `orders.read` route to access another tenant's order?
13. When must HTTP `400 invalid_request`, `401 invalid_token`, and `403 insufficient_scope` be distinguished?
14. Why must an AS timeout not cause the RS to create an `Authentication` with default permissions?
15. Can the resolver check whether a token is revoked or expired? Which component does that?
16. What must an introspection cache separate by issuer/RS/tenant, and what should bound its TTL?
17. Why must the Bearer scheme not be treated as a DPoP proof verifier?
18. An mTLS-bound token still carries a Bearer header; what additional condition is required before granting access?
19. What mechanism does WebFlux use instead of Servlet `BearerTokenResolver`?
20. How does a request unit-testing the resolver differ from MockMvc's `opaqueToken()` post-processor?
21. How do you test duplicate-header ambiguity across gateway, Servlet container, and Spring?
22. Why must `securityMatcher` and the order of multiple `SecurityFilterChain`s be tested?
23. If an API leaks raw bearer tokens through APM, what are the first three risk-mitigation steps?
24. When switching from opaque introspection to JWT validation, which tasks **do not belong** to the resolver?

### Practical exercise

Design a **Spring Boot orders-api** per the contract:

- Use **opaque access tokens** from AS `auth.example.test`, with tokens reaching the RS only via `Authorization: Bearer ...`.
- Do not allow tokens via query/form, and do not use a cookie bearer fallback.
- `GET /api/orders/{id}` requires `SCOPE_orders.read`, issuer/audience, and order ownership.
- The AS can revoke tokens; the RS bounds positive introspection caching by policy.
- The system runs behind a gateway, with logging and tracing enabled, but **must not log credentials**.
- Can upgrade to DPoP/mTLS in the future without accepting sender-bound tokens as bearer-only.

Prepare:

1. A header-only **`BearerTokenResolver`** configured with an appropriate `SecurityFilterChain`.
2. A diagram from **HTTP request to introspection to authorization**.
3. Unit tests for requests **with Bearer**, **without Bearer**, **malformed**, **query token**, and **duplicate credentials**.
4. MockMvc/integration tests **going through the real filter**, not just a fake Authentication.
5. AS contract tests returning `active:true`/`false`, wrong audience, missing scope, expired token, and timeout.
6. Tests for **object-level authorization** and tenant isolation.
7. Gateway tests for **duplicate headers, untrusted custom headers, and redaction**.
8. A **revocation propagation and fail-closed** procedure with an approved TTL.
9. A threat model assessment if enabling form/query or migrating to DPoP/mTLS.

**Pass criteria:** The resolver extracts the credential accurately from a single approved source, conflicting/malformed cases are rejected, **unverified tokens do not create privileged principals**, the Spring RS checks all of **`active`, issuer, audience, scope, expiration, and object permissions**, proxy layers do not leak tokens, and AS outages/revocations **do not create bypasses**.

**Remember:** **`BearerTokenResolver`** in **Spring Security Servlet** is the **gatekeeper for reading Bearer credentials from HTTP requests**, not the component for authenticating access tokens or authorizing requests. **`DefaultBearerTokenResolver`** uses **`Authorization: Bearer <token>` by default**, without enabling query/form transport. Prefer **header-only over TLS**, reject malformed/multi-source requests, protect all headers across gateways/logs/APM, and only use a **custom trusted header** when genuine strip/overwrite + network trust mechanisms exist. After the resolver, **`BearerTokenAuthenticationFilter` → `AuthenticationManager`/`OpaqueTokenAuthenticationProvider` → `OpaqueTokenIntrospector`** verifies **opaque tokens via AS RFC 7662**; the RS must then check **issuer, audience, scope, expiration, revocation, sender-binding when applicable, and object authorization**. **Do not fall back to query/cookies/stale cache when the AS errors, do not turn DPoP/mTLS-bound tokens into bearer-only, and do not confuse resolver unit tests with end-to-end introspection tests.**
