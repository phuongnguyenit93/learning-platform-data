# Controller Authentication in Spring MVC: Using HMAC-Verified Identity at the Right Security Boundary

> **Chapter:** Spring MVC integration  
> **Lesson:** Controller authentication  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`  
> **Context:** Designing HTTP request authentication via HMAC with a shared secret over canonical method, URI, headers, and/or body. Beyond verifying the signature, the system must prevent replay via timestamp/nonce, support key rotation/revocation, handle proxy/gateway behavior, and separate **authentication** from **authorization**.

This lesson targets **Java 17+, Spring Boot 3.x, Spring MVC (Servlet), and Spring Security 6.x**. Examples use `jakarta.servlet.*` and the Java lambda DSL. This is the **synchronous Servlet** model; `WebFlux` uses `SecurityWebFilterChain`, `ReactiveSecurityContextHolder`, and different body/context access mechanisms. APIs can change across Spring Security versions, so real implementations must align with the project's active BOM and documentation.

## 1. What Controller Authentication Is and Is Not

Given an endpoint:

```java
@PostMapping("/api/hmac/v1/tenants/{tenantId}/payments")
public PaymentResponse createPayment(
        @PathVariable String tenantId,
        @RequestBody PaymentRequest body) {
    // ...
}
```

A newcomer often asks: **"How does the controller know the caller has authenticated via HMAC?"** There are two approaches, but only one is safe enough for a real API:

**Wrong:** The controller manually reads `X-Key-Id`, `X-Signature`, `X-Tenant-Id` and assigns principal/tenant based on client-supplied values.

**Right:** **The filter/`AuthenticationProvider` at the security boundary** verifies the HMAC, timestamp, and nonce, checks credential state, and then emits a trusted `Authentication` into `SecurityContext`. The controller receives the verified principal via `@AuthenticationPrincipal` or `Authentication`; the controller/service then enforces **authorization by action/resource/tenant** and **idempotency for business effects**.

### Typical scenario

Merchant A is issued a credential:

```text
keyId      = merchant-a-k1                # public selector
credential = cred-merchant-a-001          # stable identity
principal  = service-merchant-a
tenant     = merchant-a
secretRef  = kv/payments/merchant-a-k1    # trusted registry mapping
secret     = 32 random bytes              # shared secret, never passed to controller
state      = ACTIVE
authorities= [payments:create]
```

Client sends:

```http
POST /api/hmac/v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Key-Id: merchant-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<HMAC_SHA256_BASE64URL_TAG>

{"amount":100000,"currency":"VND"}
```

`<HMAC_SHA256_BASE64URL_TAG>` is a **placeholder**. The fixed timestamp here is only a fixture and must never be used to sign new requests in production.

The controller may execute only when **the signature is valid for the target request**, the credential is eligible, the timestamp is fresh, the nonce has not been claimed, and the endpoint's authorization rules allow it. If a client holding `K_A` self-signs a request targeting tenant B, **the HMAC may still be valid** but the request must return **403 or 404 per policy**, without executing the payment.

### After this lesson, learners will be able to

1. Explain the position of authentication in the `Filter → DispatcherServlet → HandlerAdapter → Controller → Service` pipeline.
2. Distinguish `@RequestHeader`, `Principal`, `Authentication`, `@AuthenticationPrincipal`, and `@CurrentSecurityContext`.
3. Use `SecurityFilterChain` to protect only the intended endpoints and enforce deny-by-default.
4. Receive an immutable, minimal `VerifiedApiPrincipal` in the controller without exposing shared secrets.
5. Sign the raw request body while still allowing `@RequestBody` to read the exact content.
6. Prevent a valid HMAC from being used to access unauthorized resources/tenants.
7. Design `@PreAuthorize`, service-layer resource ownership checks, and business idempotency protection.
8. Classify 400/401/403/409/413/503 errors and handle exceptions safely.
9. Write `MockMvc` tests verifying context setup, body tampering, replay, key rotation, and endpoint bypass protection.
10. Understand the limitations of `HandlerInterceptor`, `@ControllerAdvice`, async controllers, and gateway forwarding.

## 2. Which Layers Does an HTTP Request Traverse Before Reaching the Controller?

```mermaid
flowchart TD
    C["B2B client signs HMAC"] --> G["TLS gateway/WAF<br/>validate Host, method, headers"]
    G --> S["Servlet container filters"]
    S --> F["DelegatingFilterProxy / FilterChainProxy"]
    F --> M{"Matching SecurityFilterChain?"}
    M -->|HMAC API| H["HmacAuthenticationFilter"]
    M -->|Other route| X["Explicit other policy / denyAll fallback"]
    H --> V["Credential registry + HMAC + timestamp + nonce"]
    V -->|Reject| E["400/401/413/503, stop"]
    V -->|Verified| SC["SecurityContext: VerifiedApiPrincipal"]
    SC --> AZ["AuthorizationFilter / method security"]
    AZ -->|Deny| ED["403, no side effect"]
    AZ -->|Allow| MVC["DispatcherServlet / HandlerMethod"]
    MVC --> CT["Controller @AuthenticationPrincipal"]
    CT --> SV["Service: tenant, resource ownership, idempotency"]
    SV --> DB["Tenant-scoped database / external PSP"]
```

**Critical path:** `DispatcherServlet` does not decode HMAC signatures on its own. Spring MVC only binds arguments and invokes handlers. **The security boundary sits before the controller**, typically in the Servlet `FilterChain` managed by Spring Security.

### 2.1. `DelegatingFilterProxy`, `FilterChainProxy`, and `SecurityFilterChain`

| Component | Role | Do not confuse with |
| --- | --- | --- |
| `DelegatingFilterProxy` | Bridges the Servlet container to the Spring bean `springSecurityFilterChain`. | Controller or HMAC verifier. |
| `FilterChainProxy` | Selects **the first matching `SecurityFilterChain`** in order. | Running all matching chains. |
| `SecurityFilterChain` | Set of filters applied to a request group selected by its matcher. | An MVC controller mapping. |
| `HmacAuthenticationFilter` | Collects proof, calls the verifier, and creates an authenticated `Authentication`. | Business authorization. |
| `AuthorizationFilter` | Evaluates HTTP authorization rules inside the security chain. | Full resource-level/tenant-level authorization. |
| `DispatcherServlet` | Selects handlers/argument resolvers and processes MVC. | Layer deciding whether a key ID is valid. |
| `@PreAuthorize` | Method authorization via authorities/expressions. | Proof that HMAC succeeded when an authentication boundary is missing. |

`securityMatcher(...)` **selects the chain**; `requestMatchers(...)` inside `authorizeHttpRequests` **defines the authorization rules of that chain**. If a route matches no security chain, it risks **being unprotected by Spring Security**. Always include a deny-by-default fallback when the API intentionally exposes only specific routes.

### 2.2. Why not simply call `HmacVerifier` inside the controller?

```java
// ANTI-PATTERN: mixing HMAC, body parsing, and business logic.
@PostMapping("/pay")
public Object pay(
        @RequestHeader("X-Key-Id") String keyId,
        @RequestHeader("X-Signature") String signature,
        @RequestBody PaymentRequest payment) {
    // Verify here, after body parsing, can be too late
    // if conversion/validation/interceptors have side effects.
    return null;
}
```

A controller-level verifier is safe only if **every route/handler**, error path, pre-handler, and processing step is audited meticulously. In practice, it is easy to miss a route, read the wrong raw body, or execute logic before verification. Moving authentication into a filter enforces a single trust boundary, letting the controller focus on HTTP resource semantics.

Additionally, `@RequestBody PaymentRequest` is an object produced after Jackson deserialization: re-serializing it to sign can alter whitespace, field ordering, numeric representation, Unicode escaping, or duplicate-field handling. **The HMAC body hash must be computed over the raw bytes specified by the signing contract**, before JSON parsing alters integrity.

## 3. Authentication, Authorization, Tenant Binding, and Idempotency

Four independent questions:

| Layer | Question | Example when rejected |
| --- | --- | --- |
| **Authentication** | Does the client prove possession of a valid secret for this credential? | Bad HMAC, unknown/revoked key → 401. |
| **Request integrity / anti-replay** | Does the signature protect the target/body? Is the timestamp fresh and the nonce unused? | Tampered body, stale timestamp, repeated nonce → reject. |
| **Authorization** | Is the authenticated principal allowed to perform this action on this specific tenant/resource? | Merchant A signs a request targeting tenant B → 403/404. |
| **Idempotency** | Has this business intent already been committed previously? | POST retry with same key/body → return prior result, do not create a second payment. |

**A valid HMAC is not enough to authorize a payment.** If client A knows `K_A`, it can generate a valid signature for a request targeting tenant B. HMAC only proves the request was signed by the holder of `K_A`; checking permission for tenant B is the responsibility of the authorization policy.

**Nonce and `Idempotency-Key` are different.**

```text
Attempt 1: k1, timestamp T1, nonce N1, Idempotency-Key pay-order-42
Attempt 2: k2, timestamp T2, nonce N2, Idempotency-Key pay-order-42

N1 != N2, T2 fresh, signature recomputed with K2.
Business intent remains one payment; the effect must not be duplicated.
```

The replay store should be namespaced by `(stableCredentialId, nonce)` with a **shared atomic claim**; idempotency should be namespaced by `(authenticatedPrincipal, verifiedTenant, operation, idempotencyKey)` with a body/request fingerprint per policy.

## 4. Where Should the Controller Obtain Authentication From?

After Spring Security succeeds, the following types can appear in a Spring MVC controller.

| Injection type | Source | Should use? | Notes |
| --- | --- | --- | --- |
| `@AuthenticationPrincipal VerifiedApiPrincipal p` | `Authentication.getPrincipal()` from security context. | **Preferred** when a strongly typed principal is needed. | Trust only when an HMAC-only security chain and provider verified it. |
| `Authentication authentication` | Request principal/security context via Spring MVC/Security. | Yes. | Never infer authorities from input headers; verify principal type. |
| `java.security.Principal principal` | Authenticated principal provided by the web security layer. | Yes for generic needs. | Often lacks credential ID/tenant data and type safety. |
| `@CurrentSecurityContext(expression="authentication") Authentication a` | Current `SecurityContext`. | Yes when the full authentication object is needed. | Do not log `Authentication.toString()` if it contains sensitive fields. |
| `@RequestHeader("X-Key-Id") String keyId` | Untrusted raw HTTP header. | **Do not** use as authenticated identity. | Key ID is only a selector; it does not prove secret possession. |
| `@RequestHeader("X-Tenant-Id") String t` | Caller-claimed tenant. | Do not use as verified tenant/authorization. | Must cross-check against signed target and grants. |
| `HttpServletRequest.getUserPrincipal()` | Container/Spring Security request wrapper. | Possible. | Does not guarantee credential binding if the route bypasses security. |
| `SecurityContextHolder.getContext()` | Thread-bound security context. | In infrastructure code when truly needed. | Avoid in business services when an immutable principal can be passed explicitly. |

### 4.1. What does `@AuthenticationPrincipal` mean?

This annotation binds **the principal placed into `Authentication` by the security layer**; it does not read headers or bodies to construct a principal. If the provider sets:

```java
record VerifiedApiPrincipal(
    String credentialId,
    String principalId,
    String tenantId) {}
```

the controller can accept:

```java
@PostMapping("/v1/payments")
public ResponseEntity<?> create(
        @AuthenticationPrincipal VerifiedApiPrincipal caller) {
    // caller comes from verified Authentication.getPrincipal()
    return ResponseEntity.ok().build();
}
```

This does not mean adding the annotation alone protects the endpoint. If `SecurityFilterChain` does not match the route, the principal may be `null` or come from another authentication mechanism. **Always enforce the security chain and authorization rules**; for HMAC-only APIs, disallow unintended fallback to anonymous/Basic/session logins.

### 4.2. `@CurrentSecurityContext`, `Principal`, and test utilities

`@CurrentSecurityContext` is useful when both authentication and authorities are needed, though coupling is lower when a controller takes only an immutable principal.

`@WithMockUser` in Spring Security Test **does not generate an HMAC signature**; it injects a synthetic security context. Integration tests for an HMAC-only API must verify that a request with a mocked user but missing signature **is still rejected by the HMAC filter**. Avoid inadvertently running controller slice tests without security filters and claiming HMAC was tested.

## 5. Signing Contract Used in This Lesson

For consistent code and fixtures, the examples define an illustrative contract named **`MVC-HMAC-V1`**. This is not a universal Spring Security format or RFC 9421.

### 5.1. HTTP fixture

```http
POST /api/hmac/v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Key-Id: merchant-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_NO_PADDING_32_BYTE_TAG>

{"amount":100000,"currency":"VND"}
```

Rules:

- Method `POST`, authority `api.example.test` (fixture only); path `/api/hmac/v1/tenants/{tenantId}/payments`.
- Query `orderId=42` (fixture); production requires full URI/query canonicalization.
- `Content-Type: application/json`; reject content compressed or transformed outside the contract.
- `X-Key-Id` globally unique selector, signed with the request.
- `X-Timestamp` Unix epoch seconds (ASCII), `X-Nonce` 128-bit random lowercase hex, **both signed**.
- `Idempotency-Key` carries business intent and is **also signed**.
- Signature is the full 32-byte HmacSHA256 tag, unpadded Base64URL **43 characters** long with prefix `v1=`.
- Raw-body SHA-256 hash uses the exact bytes reaching the controller; body capped at 64 KiB in the demo.
- Single-valued security headers; reject duplicates **even with differing header-name casing** at ingress before any proxy coalesces them.

### 5.2. Canonical request

```text
POST
api.example.test
/api/hmac/v1/tenants/merchant-a/payments
orderId=42
content-type:application/json
idempotency-key:pay-order-42
x-key-id:merchant-a-k1
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_EXACT_RAW_BODY>
```

Lines are joined with UTF-8 LF (`\n`), **with no trailing LF**. Then:

```text
bytesToSign = UTF8("HMAC-SHA256/MVC-HMAC-V1\n" + canonical)
tag         = HMAC-SHA256(secretBytesForKeyId, bytesToSign)
wire        = "v1=" + Base64URLNoPadding(tag)
```

You must sign **method + authority + path + query + headers + body hash** so a client cannot take a payment signature for A and apply it to operation/tenant B by editing the URI. **The same key** signing a request for tenant B still produces a mathematically valid tag; the backend must enforce tenant binding and authorization.

### 5.3. Do not equate the HTTP wire representation with Java objects

| On the wire | In Servlet/MVC | What to know |
| --- | --- | --- |
| Request target raw path/query | `getRequestURI()/getQueryString()` | May have passed through reverse proxy/forwarded handling; do not automatically treat as original external target. |
| Header field occurrences | `getHeaders(name)` | Container/gateway may have already coalesced them; reject ambiguous duplicates at the edge. |
| Raw body bytes | `ServletInputStream` | Readable only once without a proper replay wrapper/buffering. |
| JSON object | `@RequestBody PaymentRequest` | Jackson parsing can lose ordering/whitespace/duplicate keys. |
| Authenticated principal | `@AuthenticationPrincipal` | Trustworthy only after the HMAC filter/provider. |
| Resource identifier | `@PathVariable` / `@RequestParam` | Caller-requested target; **does not prove access rights**. |

### 5.4. Timestamp and replay TTL

Given signed timestamp `T`, current server time `N`, past window `P`, and future window `F`:

\[
N-P \le T \le N+F
\]

The nonce record must be retained until at least `T+P+margin`. If a client arrives early at `N=T-F`, setting a fixed TTL of `P` from claim time can expire **before** the signed timestamp expires. This is a common replay bug when using Redis `SET NX EX 300` without factoring in the timestamp.

## 6. Where to Verify HMAC vs. Where to Enforce Business Authorization

```mermaid
sequenceDiagram
    participant C as Client
    participant F as Spring HMAC Filter
    participant R as Credential Registry
    participant N as Shared Replay Store
    participant SC as SecurityContextHolder
    participant M as MVC Controller
    participant S as Payment Service
    participant D as Business DB
    C->>F: Signed POST /tenants/merchant-a/payments
    F->>R: Lookup global keyId
    R-->>F: Credential ACTIVE + principal/tenant + secretRef
    F->>F: Full HMAC + timestamp verify
    F->>N: Atomic claim credentialId + nonce
    N-->>F: New nonce
    F->>SC: Authenticated VerifiedApiPrincipal
    F->>M: Proceed with replayable raw body
    M->>S: principal + path tenant + orderId + body + idemKey
    S->>S: Authorize principal/tenant/resource
    S->>D: Atomic idempotency + business transaction
    D-->>M: Payment result / prior result
```

**The HMAC filter guarantees:** authenticity/integrity of the signing input, credential lifecycle, and freshness/replay protection. **The controller/service guarantees:** action/tenant/resource permissions and that a single business intent does not execute multiple times against policy.

The controller must **not** receive `secretBytes` to call `Mac.doFinal()` again or claim the nonce a second time. If the gateway already verified and forwards a trusted principal, the Spring service must authenticate that internal delegation rather than trusting an arbitrary Internet-supplied header.

## 7. Dedicated `SecurityFilterChain` for the MVC HMAC API

A clean layout has an **HMAC chain** for `/api/hmac/**` and a **fallback deny** for routes not intentionally exposed. If the application also has browser web forms using sessions/cookies, a separate web chain needs appropriate CSRF/session policies.

### 7.1. `HmacMvcSecurityConfig.java`

This targets **Spring Security 6.x Servlet**; `HmacMvcAuthenticationFilter` below is instantiated **inside the chain**, not as a `@Component` or `@Bean`, to prevent Spring Boot from registering the filter into the Servlet container outside Spring Security.

```java
package com.example.hmacmvc;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.context.NullSecurityContextRepository;

@Configuration
@EnableMethodSecurity
public class HmacMvcSecurityConfig {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    @Order(1)
    SecurityFilterChain hmacApi(
            HttpSecurity http,
            HmacMvcVerifier verifier) throws Exception {

        http
            .securityMatcher("/api/hmac/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .securityContext(c -> c
                .securityContextRepository(
                    new NullSecurityContextRepository()))
            .csrf(csrf -> csrf.disable()) // B2B header-only API.
            .requestCache(c -> c.disable())
            .formLogin(f -> f.disable())
            .httpBasic(b -> b.disable())
            .logout(l -> l.disable())
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.POST,
                    "/api/hmac/v1/tenants/*/payments")
                    .hasAuthority("payments:create")
                .anyRequest().denyAll())
            .exceptionHandling(e -> e
                .authenticationEntryPoint(
                    (req, res, ex) ->
                        SafeApiError.write(
                            res, 401, "unauthenticated"))
                .accessDeniedHandler(
                    (req, res, ex) ->
                        SafeApiError.write(
                            res, 403, "forbidden")))
            .addFilterBefore(
                new HmacMvcAuthenticationFilter(verifier),
                UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain fallback(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(a -> a.anyRequest().denyAll())
            .build();
    }
}
```

**Key points to remember:**

1. `securityMatcher("/api/hmac/**")` selects the chain; `requestMatchers(HttpMethod.POST, ...)` grants permissions within that chain only.
2. `@Order(1)` and `@Order(99)` ensure the HMAC chain is evaluated before the catch-all fallback.
3. The filter runs **before** authorization; the custom filter maps authentication failures itself because it may sit **before `ExceptionTranslationFilter`**.
4. `STATELESS` does not mean zero server-side state. Replay and idempotency stores still require persistent/shared state.
5. `httpBasic`/`formLogin` are disabled so an HMAC-invalid request never silently falls back to another authentication mechanism on the same API.
6. Disable CSRF only on **non-browser machine-to-machine** APIs without cookie/session ambient credentials. `STATELESS` does not automatically eliminate all CSRF risks.
7. `hasAuthority("payments:create")` is a **necessary condition**, not sufficient for tenant/resource authorization. `@EnableMethodSecurity` enables adding `@PreAuthorize`.
8. Never assume a URL matcher written like a route template yet having different routing semantics is safe without testing. Write tests with trailing slashes, encoded slashes, alternate routes, and other HTTP methods.

### 7.2. Why must a custom filter never auto-register twice?

If `HmacMvcAuthenticationFilter` is annotated with `@Component` and also passed to `addFilterBefore(filter, ...)`, Boot may register it in both the **Servlet container chain** and the **Spring Security chain**: the filter runs out of order, reads the body twice, or claims the nonce twice. In this example, the filter is instantiated directly with `new` inside the config, with no separate bean registration.

If the filter must be a Spring bean for dependency injection, disable Servlet container auto-registration via `FilterRegistrationBean.setEnabled(false)` before adding it to `HttpSecurity`, and inspect the actual runtime filter chain.

## 8. Designing a Minimal `VerifiedApiPrincipal`

```java
package com.example.hmacmvc;

import java.util.Set;

public record VerifiedApiPrincipal(
        String credentialId,
        String principalId,
        String tenantId,
        long credentialRevision,
        Set<String> grantedActions) {

    public VerifiedApiPrincipal {
        grantedActions = Set.copyOf(grantedActions);
    }
}
```

Fields come from the trusted credential registry/policy **after HMAC verification**, not from client-declared `X-Key-Id` or body values. Never put shared secrets, Vault tokens, full signatures, raw bodies, or sensitive customer profiles into the principal.

**Time-of-check note on permissions:** `grantedActions` is only a snapshot for this request. For operations whose permissions may be revoked mid-request or that have resource-level policies, the service must still check current grants/ownership per consistency requirements.

An `Authentication` token might hold:

```text
principal =
    VerifiedApiPrincipal(
        credentialId="cred-A1",
        principalId="service-A",
        tenantId="merchant-a",
        credentialRevision=7,
        grantedActions=["payments:create"]
    )

authorities = [SimpleGrantedAuthority("payments:create")]
credentials = null
authenticated = true
```

**Never** call `new UsernamePasswordAuthenticationToken(principal, null, authorities)` from raw headers before verifying the HMAC. In Spring Security 6 there is the static factory `UsernamePasswordAuthenticationToken.authenticated(principal, null, authorities)`, which only security code that has verified proof may invoke.

## 9. Raw-Body Replay: Specific Requirements When Controllers Use `@RequestBody`

A Servlet `HttpServletRequest#getInputStream()` can typically be read only once. If the HMAC filter reads the body to hash it:

```java
byte[] signedBytes = request.getInputStream().readAllBytes();
```

and then merely calls `chain.doFilter(request, response)`, the controller may encounter EOF on `@RequestBody`. Choosing to deserialize JSON first and re-serialize it means the signature no longer represents **the original raw bytes**.

### 9.1. Appropriate pattern

- Bound body size **before reading** via a `Content-Length` check (without trusting it blindly); read at most `MAX+1` bytes to enforce the bound even when `Content-Length` is missing.
- Store a **defensive copy** of the raw bytes.
- Compute SHA-256 over that exact byte copy.
- After HMAC succeeds, call `chain.doFilter(new ReplayableRequest(original, body), response)`.
- Wrapper `getInputStream` and `getReader` replay the exact bytes, and `getContentLength`/`getContentLengthLong` return consistent lengths.
- **Limitations:** A minimal synchronous wrapper does not support multipart/file streaming, Servlet async `ReadListener`, trailers, or content-coding transformations; use a different solution if the application requires them.

### 9.2. Is `ContentCachingRequestWrapper` enough?

Not automatically. It **records bytes read through the wrapper**, but does not guarantee Spring MVC will see the full body once a filter has consumed the input stream. When you need to read first and let downstream re-read, use a replayable wrapper or proven buffering mechanism.

### 9.3. Is `@RequestBody PaymentCommand` safe?

Once the HMAC has been verified over the raw body, Spring MVC/Jackson can bind the object. You must still validate:

- JSON schema, UTF-8 policy, duplicate JSON keys, maximum nesting, numeric bounds, and unexpected fields.
- Never allow a body `tenantId` field to override the authenticated/authorized `tenantId`.
- The body must remain the exact representation protected by HMAC; never allow a gateway to rewrite JSON after filter verification.
- `@Valid` is **data validation**, not authentication and not a substitute for authorization.

---

## 10. Java 17+: HMAC Authentication Filter Before Invoking the Spring MVC Controller

The code below is an **interconnected class example**, assuming the configuration in section 7 and the classes in sections 11–13 share package `com.example.hmacmvc`. The code uses synchronous Servlet I/O with a 64 KiB max body limit. **Do not deploy this pattern as-is for multipart or WebFlux.**

### 10.1. `HmacMvcAuthenticationFilter.java`

```java
package com.example.hmacmvc;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacMvcAuthenticationFilter
        extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 64 * 1024;
    private static final Pattern PATH = Pattern.compile(
        "^/api/hmac/v1/tenants/"
        + "[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?"
        + "/payments$");

    private final HmacMvcVerifier verifier;

    public HmacMvcAuthenticationFilter(HmacMvcVerifier verifier) {
        this.verifier = Objects.requireNonNull(verifier);
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws IOException, ServletException {

        SignedMvcRequest signed;
        try {
            signed = extract(request);
        } catch (PayloadTooLargeException tooLarge) {
            SecurityContextHolder.clearContext();
            SafeApiError.write(response, 413, "payload_too_large");
            return;
        } catch (BadCredentialsException notAuthenticated) {
            SecurityContextHolder.clearContext();
            SafeApiError.write(response, 401, "unauthenticated");
            return;
        } catch (MalformedSignedRequest malformed) {
            SecurityContextHolder.clearContext();
            SafeApiError.write(response, 400, "malformed_request");
            return;
        }

        VerifiedApiPrincipal principal;
        try {
            principal = verifier.verify(signed);
        } catch (AuthenticationServiceException unavailable) {
            SecurityContextHolder.clearContext();
            SafeApiError.write(
                response, 503, "verification_unavailable");
            return;
        } catch (BadCredentialsException rejected) {
            SecurityContextHolder.clearContext();
            SafeApiError.write(response, 401, "unauthenticated");
            return;
        }

        Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                principal,
                null, // Never store HMAC secret in Authentication.
                principal.grantedActions().stream()
                    .map(SimpleGrantedAuthority::new)
                    .toList());

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            // Spring MVC still receives exactly the bytes we signed.
            chain.doFilter(
                new ReplayableBodyRequest(
                    request, signed.rawBody()),
                response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    private static SignedMvcRequest extract(
            HttpServletRequest req) throws IOException {

        // Deliberately narrow demo contract.
        if (!"POST".equals(req.getMethod())
                || !"api.example.test".equals(
                    req.getServerName())
                || !PATH.matcher(req.getRequestURI()).matches()
                || !"orderId=42".equals(
                    req.getQueryString())) {
            throw new MalformedSignedRequest(
                "Unsupported signed target");
        }

        String contentType = requireOne(
            req, "Content-Type", false);
        if (!"application/json".equals(contentType)
                || req.getHeaders("Content-Encoding")
                    .hasMoreElements()) {
            throw new MalformedSignedRequest(
                "Unsupported content representation");
        }

        String keyId = requireOne(
            req, "X-Key-Id", true);
        String signature = requireOne(
            req, "X-Signature", true);
        String timestamp = requireOne(
            req, "X-Timestamp", false);
        String nonce = requireOne(req, "X-Nonce", false);
        String idempotency = requireOne(
            req, "Idempotency-Key", false);

        if (timestamp == null || nonce == null
                || idempotency == null
                || !keyId.matches("[A-Za-z0-9._-]{1,64}")
                || !signature.matches("v1=[A-Za-z0-9_-]{43}")
                || !timestamp.matches("[1-9][0-9]{9,10}")
                || !nonce.matches("[0-9a-f]{32}")
                || !idempotency.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new MalformedSignedRequest(
                "Invalid signed metadata");
        }

        long declaredLength = req.getContentLengthLong();
        if (declaredLength > MAX_BODY_BYTES) {
            throw new PayloadTooLargeException();
        }

        // Body length is bounded even with missing/incorrect length.
        byte[] body = req.getInputStream()
            .readNBytes(MAX_BODY_BYTES + 1);
        if (body.length > MAX_BODY_BYTES) {
            throw new PayloadTooLargeException();
        }

        return new SignedMvcRequest(
            keyId, timestamp, nonce, idempotency,
            req.getRequestURI(), req.getQueryString(),
            contentType, body, signature);
    }

    private static String requireOne(
            HttpServletRequest req,
            String headerName,
            boolean missingMeansUnauthenticated) {

        // Servlet API may already have lost raw field occurrences
        // after proxy/container coalescing. Also reject at ingress.
        List<String> values = Collections.list(
            req.getHeaders(headerName));
        if (values.size() > 1) {
            throw new MalformedSignedRequest(
                "Duplicate signed header");
        }
        if (values.isEmpty()) {
            if (missingMeansUnauthenticated) {
                throw new BadCredentialsException(
                    "Missing HMAC credential");
            }
            return null;
        }

        String value = values.get(0);
        if (value == null || value.isEmpty()
                || value.length() > 1024
                || !value.equals(value.strip())) {
            throw new MalformedSignedRequest(
                "Invalid header value");
        }
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (ch < 0x20 || ch > 0x7e) {
                throw new MalformedSignedRequest(
                    "Control/non-ASCII signed header");
            }
        }
        return value;
    }

    // Simplified wrapper: synchronous request bodies only.
    private static final class ReplayableBodyRequest
            extends HttpServletRequestWrapper {

        private final byte[] bytes;

        ReplayableBodyRequest(
                HttpServletRequest source, byte[] original) {
            super(source);
            this.bytes = original.clone();
        }

        @Override public int getContentLength() {
            return bytes.length;
        }

        @Override public long getContentLengthLong() {
            return bytes.length;
        }

        @Override public ServletInputStream getInputStream() {
            ByteArrayInputStream source =
                new ByteArrayInputStream(bytes);

            return new ServletInputStream() {
                @Override public int read() {
                    return source.read();
                }
                @Override public boolean isFinished() {
                    return source.available() == 0;
                }
                @Override public boolean isReady() {
                    return true;
                }
                @Override public void setReadListener(
                        ReadListener listener) {
                    throw new UnsupportedOperationException(
                        "Nonblocking Servlet IO not supported");
                }
            };
        }

        @Override public BufferedReader getReader() {
            return new BufferedReader(
                new InputStreamReader(
                    getInputStream(), StandardCharsets.UTF_8));
        }
    }
}

record SignedMvcRequest(
        String keyId,
        String timestamp,
        String nonce,
        String idempotencyKey,
        String rawPath,
        String rawQuery,
        String contentType,
        byte[] rawBody,
        String signature) {

    SignedMvcRequest {
        Objects.requireNonNull(rawBody);
        rawBody = rawBody.clone();
    }

    @Override public byte[] rawBody() {
        return rawBody.clone();
    }
}

final class MalformedSignedRequest extends RuntimeException {
    MalformedSignedRequest(String message) {
        super(message);
    }
}

final class PayloadTooLargeException extends RuntimeException {}

final class SafeApiError {
    private SafeApiError() {}

    static void write(
            HttpServletResponse response,
            int status,
            String serverCode) throws IOException {
        // serverCode is a constant chosen by server, never user input.
        response.setStatus(status);
        response.setCharacterEncoding("UTF-8");
        response.setContentType("application/json");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(
            "{\"error\":\"" + serverCode + "\"}");
    }
}
```

### 10.2. Reading the filter's behavior

`parse/extract` rejects invalid method, path, query, or signed-header grammar. `verifier.verify` validates HMAC, credential status, timestamp/nonce, and returns **`VerifiedApiPrincipal`**. The filter stores `Authentication` in a **new `SecurityContext`** only after the verifier succeeds.

If `verifier.verify` fails:

- `BadCredentialsException` → generic 401.
- `AuthenticationServiceException` → 503, fail closed.
- `MalformedSignedRequest` → 400 from adapter.
- Body too large → 413.

Here the filter is placed before `UsernamePasswordAuthenticationFilter`; in that position, **you cannot assume `ExceptionTranslationFilter` will catch exceptions thrown by the HMAC filter**, because exception translation may sit later in the chain. Hence the filter has its own failure mapping. Another option is Spring Security's `AuthenticationFilter` + converter/`failureHandler`, as long as raw-body replay is still solved.

After `chain.doFilter`, `finally` clears the context; never let principal A linger across Servlet thread reuse for request B.

**Important limitations:**

- The code does not support real `ServletInputStream.setReadListener`; replace the wrapper for Servlet async/nonblocking I/O.
- The Servlet API cannot guarantee visibility of raw HTTP header occurrences if a proxy already coalesced them; the edge must reject ambiguity first.
- `getServerName()` and `getRequestURI()` do not prove the original client target behind reverse proxy/`Forwarded` configs.
- `readNBytes` bounds the buffer, but slow clients can tie up threads; gateways need timeouts and rate limits.
- The filter does not support compressed/multipart bodies; if endpoints need them, design canonical representations/streaming and dedicated buffering.
- Never put `@Component` on this filter and also `new` it inside `HttpSecurity`.

## 11. Java 17+: Verifier Returns the Principal, Never the Shared Secret

`HmacMvcVerifier` uses **`CredentialDirectory`** and **`ReplayNonceStore`** as two adapters with explicit contracts:

```text
Client keyId (untrusted)
   ↓
CredentialDirectory.findByKeyId(keyId)
   ↓ trusted credential:
     credentialId / principalId / tenantId /
     state / verifyUntil / secret bytes / authorities
   ↓
HMAC + timestamp + nonce claim
   ↓
VerifiedApiPrincipal (no key material)
```

### 11.1. `HmacMvcVerifier.java`

```java
package com.example.hmacmvc;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.stereotype.Service;

@Service
public final class HmacMvcVerifier {
    private static final HexFormat HEX = HexFormat.of();
    private static final String PREFIX =
        "HMAC-SHA256/MVC-HMAC-V1\n";
    private static final String COVERED =
        "content-type;idempotency-key;x-key-id;"
        + "x-nonce;x-timestamp";
    private static final long PAST = 300;
    private static final long FUTURE = 300;
    private static final long NONCE_MARGIN = 60;

    private final CredentialDirectory credentials;
    private final ReplayNonceStore replay;
    private final Clock clock;

    public HmacMvcVerifier(
            CredentialDirectory credentials,
            ReplayNonceStore replay,
            Clock clock) {
        this.credentials = Objects.requireNonNull(credentials);
        this.replay = Objects.requireNonNull(replay);
        this.clock = Objects.requireNonNull(clock);
    }

    public VerifiedApiPrincipal verify(SignedMvcRequest request) {
        HmacCredential credential;
        try {
            credential = credentials.findByKeyId(request.keyId());
        } catch (RuntimeException unavailable) {
            throw new AuthenticationServiceException(
                "Credential directory unavailable", unavailable);
        }

        if (credential == null
                || !credential.keyId().equals(request.keyId())) {
            throw new BadCredentialsException(
                "Invalid HMAC credential");
        }

        long now = clock.instant().getEpochSecond();
        // Allowlist accepted states; any future state fails closed.
        if ((credential.state() != CredentialState.ACTIVE
                && credential.state() != CredentialState.VERIFY_ONLY)
                || (credential.state() == CredentialState.VERIFY_ONLY
                    && now > credential.verifyUntilEpoch())) {
            throw new BadCredentialsException(
                "Invalid HMAC credential");
        }

        byte[] supplied = decodeSignature(request.signature());
        byte[] secret = credential.secretBytes();
        if (secret.length != 32) {
            Arrays.fill(secret, (byte) 0);
            throw new AuthenticationServiceException(
                "Invalid credential key material");
        }

        byte[] expected;
        try {
            byte[] bodyDigest = MessageDigest
                .getInstance("SHA-256")
                .digest(request.rawBody());
            String canonical = String.join("\n",
                "POST",
                "api.example.test",
                request.rawPath(),
                request.rawQuery(),
                "content-type:" + request.contentType(),
                "idempotency-key:" + request.idempotencyKey(),
                "x-key-id:" + request.keyId(),
                "x-nonce:" + request.nonce(),
                "x-timestamp:" + request.timestamp(),
                COVERED,
                HEX.formatHex(bodyDigest));

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            expected = mac.doFinal(
                (PREFIX + canonical)
                    .getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException cryptoFailure) {
            throw new AuthenticationServiceException(
                "Cryptographic verifier unavailable",
                cryptoFailure);
        } finally {
            // Best effort: JVM/JCA may retain other copies.
            Arrays.fill(secret, (byte) 0);
        }

        if (!MessageDigest.isEqual(expected, supplied)) {
            throw new BadCredentialsException(
                "Invalid HMAC signature");
        }

        long timestamp;
        try {
            timestamp = Long.parseLong(request.timestamp());
        } catch (NumberFormatException badTimestamp) {
            throw new BadCredentialsException(
                "Invalid signed timestamp");
        }

        if (timestamp < now - PAST
                || timestamp > now + FUTURE) {
            throw new BadCredentialsException(
                "Invalid signed timestamp");
        }

        // A nonce is one-use within an immutable credential identity.
        long expiresAt;
        try {
            expiresAt = Math.addExact(
                Math.addExact(timestamp, PAST), NONCE_MARGIN);
        } catch (ArithmeticException badTimestamp) {
            throw new BadCredentialsException(
                "Invalid signed timestamp");
        }

        String nonceKey = credential.credentialId()
            + ":" + request.nonce();

        boolean claimed;
        try {
            claimed = replay.claim(nonceKey, expiresAt, now);
        } catch (RuntimeException unavailable) {
            throw new AuthenticationServiceException(
                "Replay store unavailable", unavailable);
        }
        if (!claimed) {
            throw new BadCredentialsException(
                "Replay rejected");
        }

        return new VerifiedApiPrincipal(
            credential.credentialId(),
            credential.principalId(),
            credential.tenantId(),
            credential.revision(),
            credential.grantedActions());
    }

    private static byte[] decodeSignature(String wire) {
        try {
            if (!wire.matches("v1=[A-Za-z0-9_-]{43}")) {
                throw new IllegalArgumentException("Bad grammar");
            }
            String encoded = wire.substring(3);
            byte[] decoded = Base64
                .getUrlDecoder().decode(encoded);
            if (decoded.length != 32
                    || !encoded.equals(Base64.getUrlEncoder()
                        .withoutPadding()
                        .encodeToString(decoded))) {
                throw new IllegalArgumentException(
                    "Noncanonical Base64URL");
            }
            return decoded;
        } catch (IllegalArgumentException malformed) {
            throw new BadCredentialsException(
                "Invalid HMAC signature");
        }
    }
}

enum CredentialState {
    PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
}

record HmacCredential(
        String keyId,
        String credentialId,
        String principalId,
        String tenantId,
        long revision,
        CredentialState state,
        long verifyUntilEpoch,
        byte[] secretBytes,
        Set<String> grantedActions) {

    HmacCredential {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(credentialId);
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(state);
        Objects.requireNonNull(secretBytes);
        Objects.requireNonNull(grantedActions);
        secretBytes = secretBytes.clone();
        grantedActions = Set.copyOf(grantedActions);
    }

    @Override public byte[] secretBytes() {
        return secretBytes.clone();
    }
}

interface CredentialDirectory {
    HmacCredential findByKeyId(String keyId);
}

interface ReplayNonceStore {
    boolean claim(
        String credentialScopedNonce,
        long expiresAtEpochSeconds,
        long nowEpochSeconds);
}
```

### 11.2. Invariants required in `CredentialDirectory`

- Key ID is a **globally unique selector** in this example; never select a key using an unverified tenant header.
- One key ID maps to **exactly one credential**, `secretRef`/bytes, principal, tenant, and status.
- Only `ACTIVE` and `VERIFY_ONLY` within the deadline may verify; `PREPARED`/`REVOKED` must reject.
- **Do not** try K1, K2, and every Vault KV version until a tag matches; doing so introduces downgrade/credential-confusion vulnerabilities.
- Secrets may be short-lived cached, but status/revision must uphold **revocation consistency**; no cache may resurrect a REVOKED credential.
- A new key during rotation uses a **different key ID** and independent CSPRNG key material; never overwrite `k1`'s secret under the same identity.
- Credential identity and metadata are used for auditing, nonce namespacing, and idempotency business scoping, **not** to grant permissions merely because a `keyId` string resembles a tenant name.

### 11.3. The authentication verifier does not perform authorization for the controller

A valid signature for a request targeting `/tenants/merchant-b` with merchant A's key can still **be verified**. `HmacMvcVerifier` returns tenant A's principal; the controller/service inspects `tenantId` from the signed path and evaluates permissions. The final outcome must deny access—never override `principal.tenantId` with path input.

You may choose to move tenant-binding denial into a filter/provider to reduce load, yet authorization at the resource layer is still required if a principal holds multiple tenant grants or if the resource owner differs from the path tenant.

### 11.4. Should the replay store be shared across all tenants?

A reasonable replay namespace is `credentialId:nonce`. Two different credentials can use the same nonce text without constituting a replay of the same attempt; **the same credential+nonce** must be claimable only once across all serving nodes.

In multi-region setups, a local `ConcurrentHashMap` per pod **does not** satisfy anti-replay requirements. You need a shared atomic store/consistency model or sticky routing backed by threat-model evidence. When a claim times out or is ambiguous, **do not proceed with business effects**.

## 12. Spring MVC Controller Receiving the Principal and Checking the Tenant

A controller can receive everything needed for the application service **without knowing the secret, key ID header, or `Mac` API**.

### 12.1. `PaymentController.java`

```java
package com.example.hmacmvc;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@RestController
public class PaymentController {
    private final PaymentApplicationService payments;

    public PaymentController(PaymentApplicationService payments) {
        this.payments = payments;
    }

    @PostMapping("/api/hmac/v1/tenants/{tenantId}/payments")
    @PreAuthorize("hasAuthority('payments:create')")
    public ResponseEntity<PaymentReceipt> createPayment(
            @PathVariable String tenantId,
            @RequestParam String orderId,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @AuthenticationPrincipal VerifiedApiPrincipal caller,
            @RequestBody PaymentCommand body) {

        // Defense-in-depth in case chain/routing gets misconfigured.
        if (caller == null) {
            throw new ResponseStatusException(
                HttpStatus.UNAUTHORIZED, "Authentication required");
        }

        PaymentReceipt result = payments.create(
            caller, tenantId, orderId, idempotencyKey, body);

        return ResponseEntity.status(
            result.replayed() ? HttpStatus.OK
                              : HttpStatus.CREATED)
            .body(result);
    }
}

record PaymentCommand(long amount, String currency) {}

record PaymentReceipt(
    String paymentId,
    String tenantId,
    long amount,
    String currency,
    boolean replayed) {}

interface PaymentApplicationService {
    PaymentReceipt create(
        VerifiedApiPrincipal principal,
        String requestedTenant,
        String orderId,
        String idempotencyKey,
        PaymentCommand command);
}
```

**Why doesn't the controller verify HMAC again?** It already receives `VerifiedApiPrincipal` from the security context. Re-verifying with the same signature would claim the nonce a second time and cause a **false replay**, or create two implementations with diverging canonicalization.

**Why does the controller still pass `tenantId` and `orderId` to the service?** They are the **resource target**, not the caller's identity. The service must cross-check principal grants, path tenant, and order ownership in the database; never grant access merely because the route contains that tenant.

### 12.2. The service must check resource ownership, not just the tenant slug

With principal tenant A and path tenant A, a client can still pass B's `orderId`. If the business DB executes `SELECT order WHERE id=?` and returns the result, B's resource could be exposed.

Correct sequence:

```text
1. Trusted principal from @AuthenticationPrincipal.
2. Requested tenant from signed path variable.
3. Check principal can access requested tenant/action.
4. Fetch resource with (tenantId, resourceId) predicate.
5. Check business policy/amount/state and idempotency fingerprint.
6. Atomically reserve idempotency/business intent.
7. Execute business transaction/outbox/PSP using stable reference.
8. Return prior result on valid retry, without repeat side effect.
```

Example SQL predicate:

```sql
SELECT id, tenant_id, state
FROM orders
WHERE tenant_id = :verifiedTenant
  AND id = :orderId;

UPDATE payments
SET state = 'CAPTURED'
WHERE tenant_id = :verifiedTenant
  AND id = :paymentId
  AND state = 'AUTHORIZED';
```

`:verifiedTenant` here must come from **the authorized tenant context**, not from an unverified `@RequestHeader("X-Tenant-Id")`. With PostgreSQL Row Level Security, use transaction-scoped settings and verify DB role privileges; RLS is defense in depth and does not replace HMAC/authorization.

### 12.3. Should `@PreAuthorize` be used to compare the tenant?

You can combine:

```java
@PreAuthorize("hasAuthority('payments:create')")
```

with a policy bean checking tenant grants:

```java
@PreAuthorize(
    "@tenantAuthorization.canCreatePayment(authentication, #tenantId)")
```

**The second snippet is a contract sketch:** it requires a properly typed `tenantAuthorization` bean, SpEL parameter-name discovery, and accurate grant/action checks; do not copy the expression into a project without an implementation. Even when method security passes, **order resource ownership** must still be verified inside the service's transaction/query.

### 12.4. `@AuthenticationPrincipal` vs. `@RequestAttribute`

A gateway might attach `request.setAttribute("principal", ...)`, but that attribute is trustworthy only if **code at the security boundary** verified and populated it. `@AuthenticationPrincipal` is generally cleaner because it goes through Spring Security's official `SecurityContext` abstraction. If a microservice uses pre-authenticated gateway assertions, validate the assertion/audience/expiry/mTLS before mapping to `Authentication`; raw forwarding headers never deserve to become a principal on their own.

## 13. Sample Business Idempotency: Illustrating a Single JVM Only

To show controller/service separation, we can build an in-memory demo adapter. **Never use this adapter for production payments**; atomic `ConcurrentHashMap.compute` is single-process only and does not handle crashes, PSP ambiguity, or multiple nodes.

### 13.1. `DemoPaymentApplicationService.java`

```java
package com.example.hmacmvc;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
@Profile("demo")
public class DemoPaymentApplicationService
        implements PaymentApplicationService {

    private record Scope(
        String principal, String tenant,
        String operation, String idempotencyKey) {}

    private record Stored(
        PaymentCommand fingerprint, PaymentReceipt receipt) {}

    private final ConcurrentHashMap<Scope, Stored> records =
        new ConcurrentHashMap<>();

    @Override
    public PaymentReceipt create(
            VerifiedApiPrincipal caller,
            String requestedTenant,
            String orderId,
            String idempotencyKey,
            PaymentCommand command) {

        if (!caller.tenantId().equals(requestedTenant)
                || !caller.grantedActions()
                    .contains("payments:create")) {
            throw new AccessDeniedException(
                "Tenant/action permission denied");
        }

        // Fake ownership rule for one public test fixture.
        // Real service uses trusted DB (tenantId, orderId).
        if (!"merchant-a".equals(requestedTenant)
                || !"42".equals(orderId)) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found");
        }
        if (command == null
                || command.amount() <= 0
                || !"VND".equals(command.currency())) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid payment");
        }

        Scope scope = new Scope(
            caller.principalId(),
            requestedTenant,
            "payment:create:" + orderId,
            idempotencyKey);

        AtomicBoolean createdNew = new AtomicBoolean(false);
        Stored stored = records.compute(scope, (k, existing) -> {
            if (existing != null) {
                if (!existing.fingerprint().equals(command)) {
                    throw new ResponseStatusException(
                        HttpStatus.CONFLICT,
                        "Idempotency fingerprint conflict");
                }
                return existing;
            }
            createdNew.set(true);
            PaymentReceipt receipt = new PaymentReceipt(
                "pay-" + UUID.randomUUID(),
                requestedTenant,
                command.amount(),
                command.currency(),
                false);
            return new Stored(command, receipt);
        });

        // Flag is from the atomic compute for THIS attempt.
        // Does not provide cluster-wide idempotency or PSP exactly-once.
        boolean replayed = !createdNew.get();
        return new PaymentReceipt(
            stored.receipt().paymentId(),
            stored.receipt().tenantId(),
            stored.receipt().amount(),
            stored.receipt().currency(),
            replayed);
    }
}
```

**Limitations:** `AtomicBoolean createdNew` is local to one invocation, updated inside the same `ConcurrentHashMap.compute` operation so it distinguishes new creation from retry **within one running JVM**. It does not provide durability, multi-pod coordination, external PSP commit/timeout handling, or a durable idempotency state machine. HTTP `201/200` here illustrates first/retry semantics only in a demo environment.

Production designs typically rely on a **unique key over `(principal, tenant, operation, Idempotency-Key)`**, a content fingerprint, a durable state machine (`IN_PROGRESS`/`COMMITTED`/`FAILED`), and recovery for cases where the PSP committed before the response was persisted. Never trust an in-memory map for exactly-once guarantees.

### 13.2. Idempotency keys must not include the credential key ID

During rotation:

```text
Attempt 1: merchant-a-k1, nonce=N1, Idempotency-Key=pay-order-42
Attempt 2: merchant-a-k2, nonce=N2, Idempotency-Key=pay-order-42
Both authenticated principal: service-merchant-a
Target tenant/order: merchant-a/42
```

If the idempotency key included `k1`/`k2`, they would become two distinct intents and risk duplicate payments. Use **stable authenticated principal + authorized tenant + operation + idempotency key**.

### 13.3. Enforce 401 before idempotency lookup

Never look up the idempotency cache and return a stored response **before** HMAC, timestamp/nonce, and authorization checks. Otherwise, an attacker who knows an `Idempotency-Key` could retrieve prior results without proving identity.

---

## 14. Test-Only Adapters and Spring Boot Bootstrap

`HmacMvcVerifier` requires `CredentialDirectory`, `ReplayNonceStore`, and `Clock`. `PaymentController` requires `PaymentApplicationService`. To focus on the Spring MVC flow, the adapter below supplies test keys, a fake registry, and a local replay store only when the `demo` profile is active.

**Never enable the `demo` profile in production.** Public shared keys in source code can be used by anyone to forge requests; they must never be treated as real secrets.

### 14.1. `DemoHmacMvcAdapters.java`

```java
package com.example.hmacmvc;

import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("demo")
public class DemoHmacMvcAdapters {

    @Bean
    CredentialDirectory credentialDirectory() {
        HexFormat hex = HexFormat.of();

        byte[] activeKey = hex.parseHex(
            "000102030405060708090a0b0c0d0e0f"
            + "101112131415161718191a1b1c1d1e1f");
        byte[] readonlyKey = hex.parseHex(
            "f0e0d0c0b0a090807060504030201000"
            + "ffeeddccbbaa99887766554433221100");
        byte[] revokedKey = hex.parseHex(
            "101112131415161718191a1b1c1d1e1f"
            + "202122232425262728292a2b2c2d2e2f");

        HmacCredential active = new HmacCredential(
            "merchant-a-k1",
            "cred-merchant-a-001",
            "service-merchant-a",
            "merchant-a",
            7L,
            CredentialState.ACTIVE,
            Long.MAX_VALUE,
            activeKey,
            Set.of("payments:create"));

        HmacCredential readonly = new HmacCredential(
            "merchant-a-readonly",
            "cred-merchant-a-readonly",
            "service-merchant-a-readonly",
            "merchant-a",
            3L,
            CredentialState.ACTIVE,
            Long.MAX_VALUE,
            readonlyKey,
            Set.of("payments:read"));

        HmacCredential revoked = new HmacCredential(
            "merchant-a-revoked",
            "cred-merchant-a-revoked",
            "service-merchant-a",
            "merchant-a",
            9L,
            CredentialState.REVOKED,
            0L,
            revokedKey,
            Set.of("payments:create"));

        Map<String, HmacCredential> records = Map.of(
            active.keyId(), active,
            readonly.keyId(), readonly,
            revoked.keyId(), revoked);

        return records::get;
    }

    @Bean
    ReplayNonceStore replayNonceStore() {
        ConcurrentHashMap<String, Long> seen =
            new ConcurrentHashMap<>();

        return (scopedNonce, expiresAt, now) -> {
            if (expiresAt <= now) {
                throw new IllegalStateException(
                    "Invalid replay retention");
            }

            AtomicBoolean claimed = new AtomicBoolean(false);
            seen.compute(scopedNonce, (key, oldExpiry) -> {
                if (oldExpiry == null || oldExpiry <= now) {
                    claimed.set(true);
                    return expiresAt;
                }
                return oldExpiry;
            });
            return claimed.get();
        };
    }
}
```

In a real Spring Boot application, create the root application class:

```java
package com.example.hmacmvc;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class HmacMvcApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            HmacMvcApplication.class, args);
    }
}
```

Dependencies per the chosen Boot 3.x BOM:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-test        (test scope)
spring-security-test           (test scope)
```

`spring-boot-starter-validation` is needed only if using Jakarta Bean Validation (`@Valid` and constraint annotations); the demo service validates `amount`/`currency` programmatically. **Never mix Spring Security major versions or substitute `javax.servlet` when the project uses Jakarta Servlet.**

### 14.2. Production adapters: mandatory requirements

| Adapter | Production requirement |
| --- | --- |
| `CredentialDirectory` | Globally unique `keyId`; stable credential ID, principal, tenant, state, and `secretRef`; fetch secrets from Vault/manager via workload identity; consistent revision/deny epoch. |
| `ReplayNonceStore` | Atomic claim across all serving nodes; TTL of `T+P+margin`, fail closed when unavailable; never use a local map in a cluster. |
| `PaymentApplicationService` | Transaction + unique idempotency constraint + stable operation ID + PSP/outbox reconciliation; enforce tenant/resource ownership from DB. |
| `Clock` | UTC server time, NTP/skew monitoring; never treat client clock as authoritative. |
| `SecurityFilterChain` | Match exact routes; catch-all deny; Basic/form login disabled for HMAC-only; no double-registered filter. |
| `Gateway` | Reject duplicate security headers before coalescing; preserve signed target/body; TLS, Host validation, and network isolation. |

### 14.3. Why can't the entire demo be copied into production?

A local `ConcurrentHashMap` has atomicity **within one JVM** only, is not durable, is not shared across pods, and resets on restart. An external PSP payment can commit before a connection timeout prevents the local app from recording success—a map cannot resolve that ambiguous state. A key revoked in the primary registry may still appear `ACTIVE` in another region's cache.

**The demo illustrates controller authentication boundaries; it does not demonstrate distributed exactly-once or instant revocation invariants.**

## 15. `MockMvc` Integration Tests: Proving the Controller Receives a Trusted Principal

Test integration against **real Spring Security filters**, rather than calling the controller as a plain Java method. `@WebMvcTest` can mis-mock security or omit filters; `@SpringBootTest + @AutoConfigureMockMvc` fits testing the full path here.

**Limitations:** `MockMvc` simulates Servlet requests and does not reproduce HTTP/1.1 framing, HTTP/2 pseudo-headers, TLS termination, or reverse proxies. Combine these tests with staging gateway end-to-end tests.

### 15.1. Creating signed requests in tests

```java
package com.example.hmacmvc;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("demo")
@Import(HmacMvcControllerIntegrationTest.FixedTime.class)
class HmacMvcControllerIntegrationTest {
    private static final HexFormat HEX = HexFormat.of();
    private static final String T = "1767225600";
    private static final String JSON =
        "{\"amount\":100000,\"currency\":\"VND\"}";
    private static final byte[] PUBLIC_KEY_A = HEX.parseHex(
        "000102030405060708090a0b0c0d0e0f"
        + "101112131415161718191a1b1c1d1e1f");
    private static final byte[] PUBLIC_KEY_READONLY = HEX.parseHex(
        "f0e0d0c0b0a090807060504030201000"
        + "ffeeddccbbaa99887766554433221100");
    private static final byte[] PUBLIC_KEY_REVOKED = HEX.parseHex(
        "101112131415161718191a1b1c1d1e1f"
        + "202122232425262728292a2b2c2d2e2f");

    @Autowired MockMvc mvc;

    @TestConfiguration
    static class FixedTime {
        @Bean @Primary
        Clock fixedTestClock() {
            return Clock.fixed(
                Instant.ofEpochSecond(1767225600L),
                ZoneOffset.UTC);
        }
    }

    private static String sign(
            String pathTenant,
            String keyId,
            String nonce,
            String idemKey,
            String timestamp,
            String body,
            byte[] key) throws Exception {

        String canonical = String.join("\n",
            "POST", "api.example.test",
            "/api/hmac/v1/tenants/"
                + pathTenant + "/payments",
            "orderId=42",
            "content-type:application/json",
            "idempotency-key:" + idemKey,
            "x-key-id:" + keyId,
            "x-nonce:" + nonce,
            "x-timestamp:" + timestamp,
            "content-type;idempotency-key;x-key-id;"
                + "x-nonce;x-timestamp",
            HEX.formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(body.getBytes(StandardCharsets.UTF_8))));

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] tag = mac.doFinal(
            ("HMAC-SHA256/MVC-HMAC-V1\n" + canonical)
                .getBytes(StandardCharsets.UTF_8));
        return "v1=" + Base64.getUrlEncoder()
            .withoutPadding().encodeToString(tag);
    }

    private MockHttpServletRequestBuilder signed(
            String tenant,
            String keyId,
            String nonce,
            String idemKey,
            String timestamp,
            String body,
            String signature) {
        return post("/api/hmac/v1/tenants/"
                + tenant + "/payments?orderId=42")
            .with(req -> {
                req.setServerName("api.example.test");
                return req;
            })
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", idemKey)
            .header("X-Key-Id", keyId)
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Signature", signature)
            .content(body);
    }

    @Test
    void validSignedRequestReturnsCreatedAndVerifiedPrincipal()
            throws Exception {
        String nonce = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        String tag = sign(
            "merchant-a", "merchant-a-k1",
            nonce, "idem-first", T, JSON, PUBLIC_KEY_A);

        mvc.perform(signed(
                "merchant-a", "merchant-a-k1",
                nonce, "idem-first", T, JSON, tag))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.tenantId").value("merchant-a"))
            .andExpect(jsonPath("$.replayed").value(false));
    }

    @Test
    void replayOfSameSignedAttemptRejected()
            throws Exception {
        String nonce = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        String idem = "idem-replay";
        String tag = sign(
            "merchant-a", "merchant-a-k1",
            nonce, idem, T, JSON, PUBLIC_KEY_A);

        MockHttpServletRequestBuilder first = signed(
            "merchant-a", "merchant-a-k1",
            nonce, idem, T, JSON, tag);
        mvc.perform(first)
            .andExpect(status().isCreated());

        mvc.perform(signed(
                "merchant-a", "merchant-a-k1",
                nonce, idem, T, JSON, tag))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void validBusinessRetryUsesNewNonceAndPriorOutcome()
            throws Exception {
        String idem = "idem-retry";
        String n1 = "cccccccccccccccccccccccccccccccc";
        String n2 = "dddddddddddddddddddddddddddddddd";

        mvc.perform(signed(
            "merchant-a", "merchant-a-k1", n1,
            idem, T, JSON,
            sign("merchant-a", "merchant-a-k1",
                n1, idem, T, JSON, PUBLIC_KEY_A)))
            .andExpect(status().isCreated());

        mvc.perform(signed(
            "merchant-a", "merchant-a-k1", n2,
            idem, T, JSON,
            sign("merchant-a", "merchant-a-k1",
                n2, idem, T, JSON, PUBLIC_KEY_A)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.replayed").value(true));
    }

    @Test
    void bodyTamperingAfterSigningRejected()
            throws Exception {
        String n = "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee";
        String idem = "idem-tamper";
        String sig = sign(
            "merchant-a", "merchant-a-k1",
            n, idem, T, JSON, PUBLIC_KEY_A);

        mvc.perform(signed(
            "merchant-a", "merchant-a-k1",
            n, idem, T, "{\"amount\":900000}", sig))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void signedCrossTenantTargetDoesNotGrantAccess()
            throws Exception {
        // Client A knows K_A and signs target tenant B correctly:
        // HMAC is valid, but tenant authorization must deny.
        String n = "ffffffffffffffffffffffffffffffff";
        String idem = "idem-cross-tenant";
        String sig = sign(
            "merchant-b", "merchant-a-k1",
            n, idem, T, JSON, PUBLIC_KEY_A);

        mvc.perform(signed(
            "merchant-b", "merchant-a-k1",
            n, idem, T, JSON, sig))
            .andExpect(status().isForbidden());
    }

    @Test
    void correctlySignedReadOnlyCredentialCannotCreate()
            throws Exception {
        String n = "11111111111111111111111111111111";
        String idem = "idem-readonly";
        String sig = sign(
            "merchant-a", "merchant-a-readonly",
            n, idem, T, JSON, PUBLIC_KEY_READONLY);

        mvc.perform(signed(
            "merchant-a", "merchant-a-readonly",
            n, idem, T, JSON, sig))
            .andExpect(status().isForbidden());
    }

    @Test
    void revokedCredentialRejectedEvenWithCorrectTag()
            throws Exception {
        String n = "22222222222222222222222222222222";
        String idem = "idem-revoked";
        String sig = sign(
            "merchant-a", "merchant-a-revoked",
            n, idem, T, JSON, PUBLIC_KEY_REVOKED);

        mvc.perform(signed(
            "merchant-a", "merchant-a-revoked",
            n, idem, T, JSON, sig))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(authorities = "payments:create")
    void mockSpringUserCannotBypassMissingHmac()
            throws Exception {
        mvc.perform(
            post("/api/hmac/v1/tenants/merchant-a/payments"
                    + "?orderId=42")
                .with(req -> {
                    req.setServerName("api.example.test");
                    return req;
                })
                .contentType(MediaType.APPLICATION_JSON)
                .content(JSON))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void duplicateSignedHeaderRejected()
            throws Exception {
        String n = "33333333333333333333333333333333";
        String idem = "idem-duplicate";
        String sig = sign(
            "merchant-a", "merchant-a-k1",
            n, idem, T, JSON, PUBLIC_KEY_A);

        mvc.perform(signed(
            "merchant-a", "merchant-a-k1",
            n, idem, T, JSON, sig)
                .header("X-Nonce", "different-duplicate-value"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void fallbackDeniesUnrelatedRoute()
            throws Exception {
        mvc.perform(get("/admin/unlisted"))
            .andExpect(status().is4xxClientError());
    }
}
```

### 15.2. What these tests prove — and what they do not prove

**Proven if executed and passing in a valid Spring test context:**

- The HMAC filter runs before the controller; `@AuthenticationPrincipal` receives the right identity.
- Signature/body tampering is blocked; revoked keys cannot authenticate.
- Client A **validly signing** for tenant B is still denied by the service.
- Requests using a read-only credential lack `payments:create`.
- Replayed duplicate nonces are rejected, while business retries using a new nonce can receive the prior outcome.
- `@WithMockUser` cannot bypass an HMAC-only filter when signed fields are missing.
- The fallback chain does not accidentally expose new URLs.

**Not yet proven:**

- These tests **have not been executed** during the writing of STEP 4.
- Cross-process Redis/SQL atomic nonce claims, idempotency durability, or external PSP exactly-once execution.
- Reverse-proxy rewriting, HTTP/2, TLS/SNI, or duplicated raw header lines before the servlet layer.
- Per-tenant data isolation in a real DB and dynamic authorization scopes.
- Async MVC, Servlet `ReadListener` nonblocking I/O, streaming uploads, or large payloads.

**Independent golden test vectors** are needed: if the test signer and verifier share the same canonicalizer bug, both can pass together. Store raw request fixtures, SHA-256 body hex, canonical UTF-8 bytes hex, bytes-to-sign hex, and HMAC tags produced by an independent implementation.

## 16. Spring MVC-Specific Pitfalls

### 16.1. `HandlerInterceptor` does not replace an HMAC filter

`HandlerInterceptor.preHandle` runs in the MVC handler-mapping pipeline, **after Servlet filters**, and can be helpful for telemetry/correlation/handler-specific validation. However:

- It does not protect requests that do not traverse MVC controllers (certain filters, servlets, static resources, error paths).
- If only some controllers are intercepted, route mappings or async dispatches may be missed.
- It is not the standard place to populate an authenticated `SecurityContext` that interacts with all Spring Security filters.
- It does not automatically solve raw-body consumption or nonce claiming.
- When all `/api/hmac/**` routes must enforce HMAC, use **`SecurityFilterChain` + an authentication filter** ahead of MVC, not just an MVC interceptor.

### 16.2. `HandlerMethodArgumentResolver` only maps verified context

You can write a custom `@CurrentHmacCaller` annotation and a `HandlerMethodArgumentResolver` to extract `VerifiedApiPrincipal` from `Authentication` for cleaner controller signatures. **The resolver must never treat client-sent headers as the principal** or re-validate HMAC a second time.

`@AuthenticationPrincipal` covers most needs; write a custom resolver only when invariants across many controllers justify it and the implementation has been verified.

### 16.3. `@ControllerAdvice` does not catch pre-MVC filter errors

`@RestControllerAdvice` handles errors in MVC handler argument binding, conversion/validation, and controllers/services. An HMAC filter running **before `DispatcherServlet`** can reject requests without entering a controller, so `@ControllerAdvice` is not the primary mechanism for a custom authentication filter's 401/503 responses.

Classification examples:

| Error | Origin | Error-producing component |
| --- | --- | --- |
| Duplicate `X-Key-Id` | Servlet HMAC filter | Filter / failure handler, 400. |
| HMAC mismatch | HMAC verifier called by filter | Filter / authentication failure handler, 401. |
| Credential registry unavailable | Verifier | Filter, 503 fail closed. |
| HTTP authority/target mismatch | Filter | Filter, 400 or policy-specific reject. |
| Anonymous/insufficient authority | `AuthorizationFilter` or method security | `AuthenticationEntryPoint`/`AccessDeniedHandler`, 401/403. |
| Invalid JSON after valid HMAC | MVC `HttpMessageConverter` | MVC exception handling, 400. |
| Tenant/resource owner mismatch | Service/authorization | 403/404 per disclosure policy. |
| Idempotency fingerprint conflict | Business idempotency logic | 409. |
| External PSP timeout after commit | Business/reconciliation layer | Controlled pending/indeterminate outcome; no blind retry. |

A `@RestControllerAdvice` must **never** "fix all errors" into 200 to mask endpoint failures. Never turn `AccessDeniedException` into a validation error or leak tenant/credential identities in responses.

### 16.4. Request mapping and path matching

Spring MVC may use path pattern parsing/URI normalization that differs from raw URI signing at the gateway. If the HMAC filter verifies one representation while the MVC handler routes to **another route with different business semantics**, you face signature-confusion risks.

Examples to test:

```text
/api/hmac/v1/tenants/merchant-a/payments
/api/hmac/v1/tenants/merchant-a/payments/
/api/hmac/v1/tenants/merchant-a/%70ayments
/api/hmac/v1/tenants/merchant-a%2Fmerchant-b/payments
/api/hmac/v1/tenants/merchant-a/../merchant-b/payments
```

In the demo, the filter accepts only a **strict ASCII path grammar**; in production, establish a canonicalization contract handling percent-encoding, path parameters, and gateway rewrites consistently, rather than implicitly accepting those variants.

### 16.5. JSON validation is not authentication

`@RequestBody` Jackson deserialization and `@Valid` validate structure/ranges, not whether the payload arrived unaltered from the sender. HMAC must verify the exact raw body bytes beforehand. Conversely, a valid HMAC over JSON with a negative amount or duplicate keys **does not make the business payload valid**.

If the JSON parser permits duplicate field keys, two layers may pick different values. Consider strict duplicate detection and schema policies for sensitive APIs.

---

## 17. Proxy, Gateway, and Signed Target: Two Views of the Same HTTP Request

In SaaS environments, Spring MVC almost always sits behind a load balancer or API gateway.

```mermaid
sequenceDiagram
    participant C as B2B Client
    participant G as API Gateway / WAF
    participant F as Spring HMAC Filter
    participant M as MVC Controller
    participant S as Payment Service
    C->>C: Freeze method / authority / URI / headers / body
    C->>C: Sign HMAC with scoped credential
    C->>G: HTTP request + X-Signature
    G->>G: TLS, Host, duplicate-field/framing checks
    G->>F: Forward verified original-target semantics
    F->>F: Lookup one credential and rebuild canonical bytes
    F->>F: HMAC + timestamp + atomic nonce
    F->>M: VerifiedApiPrincipal + replayable body
    M->>S: principal + requested tenant/resource
    S->>S: Authorization + idempotency
```

### 17.1. What can a gateway alter?

| Transformation | Impact on HMAC/Controller | Design approach |
| --- | --- | --- |
| Public `Host` → internal service host | `getServerName()`/authority differs from client signing input. | Pin the original authority trust boundary, verify at the edge, or use proxy-attested metadata. |
| `/public/tenants/A` → `/api/hmac/v1/tenants/A` | Path in signature differs from path seen by controller. | Verify before rewriting or pass the original target over a trusted channel; never drop path from signature. |
| Query order, percent-encoding, duplicate keys | Signature mismatch or verifier/business disagreement. | Specify canonical query rules or reject ambiguous forms. |
| HTTP/1.1 → HTTP/2 pseudo-headers | Wire framing differs while method/authority/path semantics must align. | Test identical golden bytes across both transports. |
| Lowercased HTTP field names | HTTP header names are case-insensitive. | Normalize **names**, never alter values outside the contract. |
| Duplicate headers coalesced | Servlet no longer sees two occurrences. | Reject duplicate security fields at the edge **before** coalescing. |
| `Content-Type` added after signing | Signed header values diverge. | Finalize the request before signing. |
| Gateway decompresses or re-serializes JSON | Raw-body SHA-256 changes. | Verify the exact signed representation; do not drop body integrity. |
| Client sends `X-Verified-Principal` directly | Backend may mistake it for trusted identity. | Strip/overwrite at gateway; use mTLS or signed assertion on internal channels. |
| Forwarded host/proto trusted from Internet | Caller controls signed-target interpretation. | Trust forwarding headers set only by trusted proxies. |

**Beware of Servlet API assumptions:** `request.getRequestURI()` is not necessarily the original URI the client signed if the gateway rewrote it. `request.getServerName()` can be affected by `Host`, forwarding configuration, or the servlet container. This lesson uses the strict fixture `api.example.test` for clarity; production requires **defining and empirically testing the trust boundary**.

### 17.2. Who claims the nonce: gateway or Spring service?

Pick **one authoritative replay decision point**.

- If the **gateway verifies HMAC** and claims the nonce, the Spring service must not claim the same attempt again as a new request. The service must validate the internal assertion for principal/tenant/coverage/audience and proceed with authorization.
- If the **Spring service verifies HMAC**, the gateway must not claim the nonce as if another verifier had authenticated the request. The gateway ensures the exact signed components reach Spring.
- If two verification steps exist for a specific threat model, the delegation protocol must define idempotent forwarding and avoid double-claiming—never simply "stack another filter".

### 17.3. Never trust identity headers from external networks

```http
X-Verified-Principal: service-merchant-a
X-Verified-Tenant: merchant-a
```

These two headers **prove nothing on their own**. When the gateway is the verifier, they may be used only if the gateway strips incoming headers of the same name, sets them after verification, and the backend authenticates the gateway's identity/transport; better yet, use signed internal assertions bound to audience, expiry, and method/target or request ID depending on risk.

## 18. Async MVC and Context Propagation

Some controllers return:

```java
@GetMapping("/example")
public Callable<String> slow() {
    return () -> "done";
}
```

or `DeferredResult`, `CompletableFuture`, or async event handlers. `SecurityContextHolder` typically holds context per thread during Servlet processing; on a worker thread, the context may be missing or—worse—retained from an earlier task if propagated improperly.

**Rules:**

1. The HMAC filter must verify and issue the principal at the request boundary before business admission.
2. If async execution needs identity, pass the immutable `VerifiedApiPrincipal` explicitly as an argument/context with clear provenance, or use controlled Spring Security context propagation facilities.
3. **Never** use a static `currentTenant` or share a mutable authentication across requests.
4. Always clear context when tasks finish; never hold credential secrets or raw HMAC signatures in a `ThreadLocal`.
5. Method-level/async authorization must be enforced at the specific operation—do not assume `@PreAuthorize` on a controller covers future background jobs.
6. `OncePerRequestFilter` has distinct async/error dispatch rules; do not assume the synchronous wrapper here works unchanged in asynchronous servlet I/O.
7. For background queue jobs, use a durable job identity/authorized resource scope and revalidate rights per policy rather than blindly copying the initial request's `Authentication`.

**WebFlux differs completely in context handling:** reactive `SecurityWebFilterChain` and Reactor context do not directly use `SecurityContextHolder` `ThreadLocal` as the servlet sample does.

## 19. HTTP Responses, Errors, and Auditing: Authentication ≠ Authorization

| Outcome | Decision point | Suggested HTTP | Security behavior |
| --- | --- | --- | --- |
| Invalid target/header/signature grammar | HMAC filter | 400 | Never enters controller; never claims nonce. |
| Missing key ID/signature | HMAC filter | 401 | Never enters controller. |
| Unknown/revoked/prepared credential | HMAC verifier | 401 generic | Never reveals whether key exists. |
| HMAC mismatch | Verifier | 401 generic | Never tries other keys/versions. |
| Stale timestamp or replayed nonce | Verifier | 401/4xx per contract | Zero side effects. |
| Body exceeds limit | Filter | 413 | Blocked early, no JSON parsing. |
| Credential/Vault/replay store unavailable | Verifier | 503 | **Fail closed**, never bypass. |
| Authenticated but missing `payments:create` | Spring authorization | 403 | Never calls business logic. |
| Authenticated but wrong tenant/resource | Application service | 403 or 404 masking | Never leaks out-of-scope resources. |
| Invalid JSON after HMAC | MVC converter | 400 | Never executes transaction. |
| Same idempotency key with different fingerprint | Business service | 409 | Never creates a new payment. |
| Valid retry with same business intent | Business idempotency | 200 or prior result | Never runs side effects twice. |
| Ambiguous PSP commit/response | Business orchestration | 202/pending or dedicated contract | Reconcile, never blind-retry. |

Standard HTTP authentication schemes may use `WWW-Authenticate` with 401. This example uses custom `X-*` headers and therefore requires an **explicit error contract**; never claim every response challenge conforms to standard HTTP Authentication framework semantics.

### Proper logging/tracing

Log per policy: correlation/request ID, route template, HTTP method, masked verified credential/principal/tenant IDs, credential revision, authn/nonce/authz decision category, latency, and operation/idempotency ID.

Never log:

- Shared HMAC secrets (Base64/hex/raw).
- Vault tokens/AppRole SecretIDs.
- Full request signatures or expected computed HMACs.
- Arbitrary JSON payment bodies/PII.
- `Authentication.toString()` if the implementation contains sensitive data.
- Raw `X-Key-Id` or claimed tenant as if already verified before HMAC passes.

Never let error bodies say "merchant-a-k1 exists but was revoked" or "this nonce was used by tenant B at ...". Detailed classification belongs **internally** with appropriate access control and retention.

## 20. Controller Authentication Test Matrix: 75 Scenarios

Run across layers: verifier unit tests; MVC `MockMvc` with real `SecurityFilterChain`; database/nonce-store integration; gateway HTTP/1.1↔HTTP/2; multi-instance/region failure injection.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | POST matching path, valid HMAC, fresh nonce, sufficient authority. | Controller invoked with correct `VerifiedApiPrincipal`. |
| 2 | Missing `X-Key-Id`. | 401, controller not called. |
| 3 | Missing `X-Signature`. | 401, controller not called. |
| 4 | Key ID missing from registry. | Generic 401, no other secret tried. |
| 5 | Valid Key ID, wrong HMAC. | 401, nonce not claimed. |
| 6 | Client signs with `K_B` while declaring `keyId` A. | HMAC rejected, no fallback to key B. |
| 7 | Signature missing `v1=` prefix. | Rejected as malformed. |
| 8 | Base64URL signature has `=` padding outside contract. | Grammar rejected. |
| 9 | Signature length differs from 43 characters. | Rejected. |
| 10 | HMAC tag has right length but raw bytes mismatch. | Constant-time compare fails. |
| 11 | Body amount modified after signing. | HMAC mismatch; no payment. |
| 12 | Whitespace/newline added to JSON after signing. | Raw-body hash changes, rejected. |
| 13 | JSON fields reordered after signing. | Rejected under raw-byte signing contract. |
| 14 | UTF-8/BOM altered after signing. | Rejected or handled per explicit representation contract. |
| 15 | Body is exactly 64 KiB. | Read under bounded-body policy, other checks still run. |
| 16 | Body exceeds 64 KiB with `Content-Length`. | 413, not parsed. |
| 17 | Body exceeds 64 KiB without `Content-Length`. | Bounded read detects overflow, 413. |
| 18 | Unsupported `Content-Encoding`. | 400, ambiguous representation not verified. |
| 19 | Duplicate `X-Key-Id` (two occurrences). | Rejected before merging. |
| 20 | Duplicate `X-Signature`. | Rejected before merging. |
| 21 | Duplicate `X-Timestamp` or `X-Nonce`. | Rejected before merging. |
| 22 | Duplicate `Idempotency-Key`. | Rejected. |
| 23 | Duplicate `Content-Type`. | Rejected. |
| 24 | Header value contains CRLF/tab/control chars. | Rejected at ingress/adapter. |
| 25 | Lowercase `x-key-id` field name, single occurrence. | Case-insensitive HTTP semantics; verified properly. |
| 26 | Timestamp in epoch milliseconds instead of seconds. | Grammar/freshness rejected. |
| 27 | Stale timestamp, mathematically valid tag. | Freshness rejected. |
| 28 | Far-future timestamp, mathematically valid tag. | Freshness rejected. |
| 29 | Nonce has wrong length or non-lowercase-hex chars. | Grammar rejected. |
| 30 | Duplicate nonce on the same credential. | Atomic replay claim rejects. |
| 31 | Same nonce text across two independent credential IDs. | No false replay across namespaces. |
| 32 | Two pods concurrently claim the same credential+nonce. | Only one accepted in shared atomic store. |
| 33 | Replay store partitioned/outage. | 503/fail closed, no business execution. |
| 34 | Replay TTL calculated without future acceptance window. | Test catches nonce expiring prematurely. |
| 35 | Both HMAC filter and controller claim the same nonce. | False replay detected; duplicate claimant removed. |
| 36 | `PREPARED` credential with valid HMAC. | Does not authenticate production requests. |
| 37 | `ACTIVE` credential, valid key material. | Authenticates if all other conditions pass. |
| 38 | `VERIFY_ONLY` within overlap before deadline. | Verifies per policy; clients must not sign new requests with it. |
| 39 | `VERIFY_ONLY` past deadline. | 401, old key disallowed. |
| 40 | `REVOKED` while cached secret remains. | 401, secret possession alone not trusted. |
| 41 | Registry returns wrong-sized/corrupt `secretBytes`. | 503, not classified as client error. |
| 42 | Vault/credential directory timeout. | 503, HMAC never bypassed. |
| 43 | Stale cache between two verifiers after revocation. | Tests catch lag; enforce revocation fencing/SLA. |
| 44 | Client rotates `k1`→`k2`. | Principal/tenant stay stable; authn tracks new `keyId`. |
| 45 | Valid HMAC but missing `payments:create`. | 403 before service. |
| 46 | `K_A` self-signs valid HMAC for tenant B. | 403/404 per policy; no access to B. |
| 47 | Principal A matches tenant A, but order belongs to tenant B. | Service DB ownership check denies. |
| 48 | Controller receives null `@AuthenticationPrincipal` due to misconfig. | Defense-in-depth fails closed; never substitutes headers. |
| 49 | Test uses `@WithMockUser` without sending HMAC signature. | HMAC-only filter still rejects. |
| 50 | `securityMatcher` omits a newly added route. | Regression test catches gap; fallback denies. |
| 51 | Catch-all chain `@Order` has wrong precedence. | Test fails instead of silently permitting all. |
| 52 | Filter is both `@Component` and `addFilterBefore`. | Double execution/nonce claim detected. |
| 53 | Controller receives empty body after filter reads stream. | Test fails; requires replay wrapper. |
| 54 | `@RequestBody` receives raw body differing from hashed bytes. | Regression rejected; fix proxy/wrapper. |
| 55 | Controller does not re-invoke HMAC verifier. | Single authoritative verification/nonce claim. |
| 56 | Controller reads `@RequestHeader("X-Tenant-Id")` as principal tenant. | Security test catches bypass; use trusted principal. |
| 57 | MVC parser receives duplicate JSON keys causing semantic ambiguity. | Ambiguous schema rejected or deterministic policy enforced. |
| 58 | DB query by `orderId` lacks tenant predicate. | Security test fails; add trusted tenant scoping. |
| 59 | RLS session setting retains tenant A while handling tenant B. | No leak; transaction-scoped context reset. |
| 60 | Retry POST with same idem key/body and fresh nonce. | Prior business outcome returned; no duplicate payment. |
| 61 | Retry POST with same idem key but different amount. | 409 fingerprint conflict. |
| 62 | Idempotency namespaced by `keyId` only. | Test catches duplicate payment on `k1`→`k2` rotation. |
| 63 | Idempotency store unavailable before side effect. | Fail closed or controlled recovery; no double commit. |
| 64 | Idempotency cache read before authentication. | Security test fails; no prior result leaked. |
| 65 | Gateway rewrites method/path after signing. | Rejected or verified at exact signed target boundary. |
| 66 | Gateway alters `Host`/`:authority`. | Never silently accepts wrong audience/authority. |
| 67 | Gateway reorders/percent-encodes query differently from contract. | HMAC mismatch or ambiguity rejected. |
| 68 | Gateway re-serializes signed JSON body. | HMAC mismatch; never disable body hash. |
| 69 | HTTP/2 lowercase header names, single field. | Consistent semantics with HTTP/1.1. |
| 70 | Gateway coalesces duplicate signed fields before Servlet. | Edge test catches and rejects before merge. |
| 71 | Backend trusts `X-Verified-Principal` directly from Internet. | Security test fails; require internal attestation/mTLS. |
| 72 | Async controller loses context or leaks to next request. | Proper context propagation and scoped cleanup. |
| 73 | MVC `@ControllerAdvice` attempts to catch HMAC filter errors. | Tests prove errors are handled by filter/failure handler. |
| 74 | Browser OPTIONS preflight lacks HMAC. | Explicit CORS/route policy; real POST still requires HMAC. |
| 75 | Upgrade Spring Security/Servlet container/gateway. | Full chain, raw body, principal, tenant, and replay regression tests pass. |

### Most important assertions

- HMAC-invalid, stale, replayed, revoked, and insufficient-authority requests produce **zero business side effects**.
- `@AuthenticationPrincipal` never receives raw `X-Key-Id` or `X-Tenant-Id` as a trusted identity.
- The body processed by the controller is the exact representation hashed and signed.
- Tenant resource ownership is enforced **at the business data boundary**.
- The HMAC filter is invoked once per synchronous request; the nonce is claimed once at the authoritative replay store.
- No route falls outside security policies into a controller due to bad matcher/order rules.
- Token keys and shared secrets never enter controllers, sessions, or logs.
- Replays of the same signed attempt are rejected; legitimate retries with a new nonce + stable `Idempotency-Key` return the prior outcome.
- When a source of truth is unavailable, **fail closed**.

## 21. Troubleshooting Wrong Principals or 401/403 Responses in Controllers

### 21.1. 20-step diagnostic checklist

```text
01. Did the request match the HMAC SecurityFilterChain?
02. Did @Order allow a fallback/catch-all chain to swallow the route?
03. Was the custom filter container-registered a second time?
04. Did the filter run before AuthorizationFilter/DispatcherServlet?
05. Is there exactly one set of X-Key-Id/Signature/Timestamp/Nonce/Idem?
06. Did the gateway coalesce duplicate headers before Servlet?
07. Do getServerName/getRequestURI/getQueryString match what the client signed?
08. Were the JSON body bytes preserved across proxy and filters?
09. Was Content-Type/Encoding added or normalized after signing?
10. Are HMAC tags decoded/re-encoded as unpadded Base64URL accurately?
11. Does Key ID look up the exact single credential/secretRef/environment?
12. Is credential state ACTIVE/VERIFY_ONLY or already REVOKED?
13. Does the server Clock have skew, and is nonce TTL long enough for timestamp?
14. Is the replay store claiming against a single authoritative store?
15. Does SecurityContext hold an authenticated principal of the expected type?
16. Is @AuthenticationPrincipal null because the filter never set the context?
17. Is the user authenticated yet missing the payments:create authority?
18. Did the service verify resource ownership for the controller's path tenant?
19. Is @RequestBody empty because the filter consumed the stream?
20. Does business idem/PSP state handle post-timeout retries properly?
```

### 21.2. Symptom table

| Symptom | Primary suspects | What to inspect |
| --- | --- | --- |
| `@AuthenticationPrincipal` is always null. | HMAC chain did not match, filter did not set context, running anonymous/route bypass. | Inspect selected `SecurityFilterChain` and authentication object in tests. |
| Controller receives empty `@RequestBody`. | Filter consumed stream before MVC; wrapper does not replay. | Compare raw-body digest/length in fixture and controller. |
| 401 spike after gateway upgrade. | URI/authority/headers/body rewritten. | Compare canonical bytes across client–gateway–Spring using fixtures. |
| 401 on one instance only. | Key cache/revocation revision mismatch, clock skew. | Compare credential status, epoch, and server time. |
| 403 despite valid HMAC. | Missing authority, tenant/grant, or resource ownership. | Inspect trusted principal, service policy, DB predicates. |
| 500 instead of 503 on Vault failure. | Infrastructure exception bubbled unmapped instead of failing closed. | Check verifier exception contract and filter failure handler. |
| 201 on second retry yet only one payment created. | Incorrect `replayed` flag/idempotency outcome state. | Check atomic reservation result; do not infer from cache presence. |
| Two payments for the same `Idempotency-Key`. | Non-atomic store or `keyId`-scoped key; crash/PSP ambiguity. | Enforce composite uniqueness + durable reconciliation. |
| Request rejected as replay on first arrival at backend. | Both gateway and backend claim nonce; filter registered twice. | Trace claimants and filter invocation count. |
| Unexpected GET/OPTIONS behavior. | Chain matcher/filter rejects before CORS or method authz. | Test preflight chain and allowlists. |
| Principal A appears on request B. | `SecurityContext`/`ThreadLocal` leak, broken async propagation. | Run multi-request concurrency + cleanup tests. |
| Correct authenticated principal yet tenant B data exposed. | Service omitted tenant predicate/owner check. | Run resource authorization & DB integration tests. |

**Never "fix" issues by dropping signed path/body fields, allowing all keys, clearing nonce records, enabling `permitAll`, or trusting `X-Tenant-Id` as the principal.**

## 22. Implementation and Operations Checklist

### Controller and `SecurityContext`

- [ ] Controllers receive authenticated principals only via `@AuthenticationPrincipal`/`Authentication`/context created by the security layer.
- [ ] Use a minimal immutable principal without shared secrets/raw HMAC.
- [ ] `@PreAuthorize`/HTTP authorize rules verify actions and restrict routes.
- [ ] Tenant/resource ownership is also checked in services/databases.
- [ ] Never construct `SecurityContext` from raw client headers.
- [ ] Filter/`SecurityContext` cleanup after request, error, and async lifecycles.
- [ ] Route-bypass/`@WithMockUser` injection tests verify HMAC cannot be bypassed.

### HMAC and HTTP representation

- [ ] Signing contract specifies method/authority/path/query/header/body representations.
- [ ] Globally unique `keyId` (or trusted composite selection) and registry state/revision.
- [ ] Strict `v1=` signature prefix, full 32-byte tag, unpadded Base64URL + canonical decoding.
- [ ] Signed timestamp/nonce + shared atomic replay claim and `T+P+margin` TTL.
- [ ] Bounded body read, reviewed synchronous replay wrapper or streaming design.
- [ ] Forbid unsigned tenant/resource overrides after authentication.
- [ ] Reject duplicate security headers at the edge before framework coalescing.
- [ ] Clear SLAs for secret rotation/revocation propagation and hard cache expiry.
- [ ] Fail closed when registry/replay/crypto cannot reach a trustworthy decision.

### Business, gateway, and reliability

- [ ] POST idempotency namespaced by principal+tenant+operation+key plus fingerprint.
- [ ] Payment/resource queries enforce tenant predicates/owner checks.
- [ ] External PSP/outbox crash/timeout states are reconciled, never blind-retried.
- [ ] Gateway/HTTP2 preserve signed semantics or verify at the right boundary.
- [ ] Internal identity assertions use mTLS/audience/expiry; never trust raw Internet headers.
- [ ] CSRF/CORS aligned with the actual HTTP authentication model.
- [ ] `MockMvc` + staging gateway + multi-instance nonce/DB tests.
- [ ] Metrics distinguish authn, stale/replay, authz, idempotency, and infrastructure.
- [ ] Audit logs mask operation/credential context without exposing keys/signatures/sensitive bodies.

## 23. Practice Exercises

### Exercise A — Controller receives the right principal

Configure an HMAC-only Spring MVC POST endpoint using `@AuthenticationPrincipal VerifiedApiPrincipal`. Send a properly signed request and a request containing `X-Key-Id` with no signature.

**Passing criteria:** The valid request receives the principal from the registry; the key-ID-only request gets 401 and the controller does not run.

### Exercise B — HMAC over raw body before Jackson

Send two JSON payloads with identical object semantics but different whitespace/field ordering. Sign only one representation, then swap the body before sending.

**Passing criteria:** Signature mismatch on altered bytes; `@RequestBody` still receives the exact signed bytes on valid requests.

### Exercise C — Cross-tenant authorization

Give merchant A's service key `K_A` and `payments:create` on tenant A. Have it validly sign a request targeting tenant B's route.

**Passing criteria:** HMAC passes, yet controller/service denies with 403/404; no orders of B are read or written.

### Exercise D — `@WithMockUser` regression

Write a `@SpringBootTest + MockMvc` test with `@WithMockUser(authorities="payments:create")` but no HMAC headers.

**Passing criteria:** The HMAC-only endpoint still returns unauthorized, preventing a mock test principal from bypassing custom authentication.

### Exercise E — Two-JVM replay store

Replace the local map with Redis/SQL atomic insert-if-absent. Send two copies of the same signed attempt to two pods.

**Passing criteria:** Only one claim succeeds and one is rejected as replay; store outage prevents business execution.

### Exercise F — Idempotency across key rotation

The first payment commits under `k1`, but the HTTP response is lost. The client retries the same body/`Idempotency-Key` using `k2` and a fresh nonce/timestamp.

**Passing criteria:** The `k2` request authenticates under the new credential; business logic returns the existing payment without creating new side effects.

### Exercise G — Reverse proxy rewrite

The gateway rewrites the external Host/path prefix before reaching Spring. Build golden fixtures on client and verifier, testing HTTP/1.1 and HTTP/2.

**Passing criteria:** Protected method/path/body remain covered; choose a trustworthy verification boundary or forwarding metadata.

### Exercise H — Async context

Change a controller to return `Callable` and launch a background job. Verify principal/tenant propagation and cleanup when the task finishes.

**Passing criteria:** No cross-request principal leakage; no shared mutable `SecurityContext` across tasks.

## 24. Self-Check Questions

**Question 1.** Why is `@AuthenticationPrincipal` better than `@RequestHeader("X-Key-Id")` for identifying the caller?

*Answer:* The principal comes from `Authentication` verified by the HMAC filter/provider; the `keyId` header is an untrusted selector that does not prove possession of the secret.

**Question 2.** Does adding `@AuthenticationPrincipal` alone protect an endpoint?

*Answer:* No. You must have a matching `SecurityFilterChain` and authentication/authorization enforcement; if the chain does not match, the principal may be null or come from another mechanism.

**Question 3.** Should the HMAC filter run before or after the controller?

*Answer:* Before `DispatcherServlet`/the controller inside the Servlet security chain, so no business logic runs before authentication.

**Question 4.** Can `HandlerInterceptor.preHandle` replace all Servlet security filters?

*Answer:* No. It runs inside the MVC pipeline, can miss non-MVC paths, and does not natively integrate with the Spring `SecurityContext` and raw-body/authn lifecycle.

**Question 5.** Can a client holding `K_A` produce a valid HMAC for target tenant B?

*Answer:* Yes, because attacker/client A knows `K_A`. You must enforce separate tenant authorization and resource ownership checks to deny B.

**Question 6.** May a Key ID generate a principal/tenant directly by parsing a prefix?

*Answer:* No. Key ID is caller-supplied; a trusted registry must provide the credential/principal/tenant binding upon verification.

**Question 7.** Why should HMAC sign both path and body?

*Answer:* To bind operation/tenant/resource and payload integrity; tampering with the signed target or body causes a signature mismatch.

**Question 8.** Should `PaymentCommand` be hashed after Jackson deserialization and re-serialization?

*Answer:* No. Raw-body HMAC requires the exact bytes per the signing contract; JSON parsing/serialization can change the byte representation.

**Question 9.** Why does the controller need a replay wrapper after the HMAC filter?

*Answer:* The filter already read `ServletInputStream` to hash it; without replaying the bytes, `@RequestBody` may hit EOF or an empty body.

**Question 10.** Does `ContentCachingRequestWrapper` automatically solve all body-rereading cases?

*Answer:* No. It caches bytes already read; it does not automatically replay the input stream once consumed. A proper wrapper or streaming strategy is needed.

**Question 11.** After the HMAC filter, who checks `payments:create`?

*Answer:* Spring `AuthorizationFilter`/method security can check the authority; the service must still verify resource ownership and tenant grants.

**Question 12.** Is `@PreAuthorize("hasAuthority('payments:create')")` enough to allow creating a payment for tenant B?

*Answer:* No. A general authority does not prove permission for a specific tenant/order. Service/ABAC/RLS checks remain necessary.

**Question 13.** Will `@ControllerAdvice` automatically catch `BadCredentialsException` thrown by a filter before `DispatcherServlet`?

*Answer:* Not guaranteed; filters ahead of MVC need a failure handler/entry point matching the filter position, while `ControllerAdvice` handles MVC errors.

**Question 14.** Are `SecurityFilterChain` and MVC controller mappings the same thing?

*Answer:* No. Chain matching selects security filters before MVC; controller mapping selects the handler afterward. Both matchers must be tested for alignment.

**Question 15.** Why shouldn't a filter be annotated `@Component` and also passed to `addFilterBefore`?

*Answer:* Spring Boot may register the filter twice—in the servlet container and in Spring Security—causing out-of-order or duplicate body reads and nonce claims.

**Question 16.** Does `SessionCreationPolicy.STATELESS` mean the server needs no nonce store?

*Answer:* No. It primarily governs HTTP session/`SecurityContext` persistence; replay/idempotency relies on independent server-side state.

**Question 17.** Why should nonce claiming happen after HMAC and timestamp checks?

*Answer:* To prevent requests with bad signatures or stale timestamps from consuming valid credentials' nonces and to reduce replay state poisoning.

**Question 18.** Should the replay nonce key take `X-Tenant-Id` or the `keyId` string directly from headers?

*Answer:* Scope it by the stable authenticated credential identity from the registry. Raw headers are untrusted inputs, not a trust boundary.

**Question 19.** Why must `Idempotency-Key` be signed?

*Answer:* It determines business intent; if left unsigned, an attacker or proxy could swap the retry key while preserving the old HMAC tag, risking duplicate side effects.

**Question 20.** What does a valid POST retry after a timeout keep vs. change?

*Answer:* Keep the business request/`Idempotency-Key`, generate a fresh timestamp/nonce and a new HMAC tag; the service returns the prior outcome scoped to stable principal/tenant/operation.

**Question 21.** When the registry/Vault/replay store is unavailable, may the filter set a temporary principal to preserve availability?

*Answer:* No. It must fail closed per policy; status 503 is appropriate for verification unavailable.

**Question 22.** If a credential is `REVOKED` while the server still holds shared secret `K`, is the HMAC mathematically valid?

*Answer:* It may be, yet authentication must reject because of the `REVOKED` lifecycle status, even if `K` remains in cache/Vault.

**Question 23.** Does `MockMvc` cover all HTTP/2 and proxy-rewrite issues?

*Answer:* No. End-to-end staging gateway tests and independent golden byte vectors are still required.

**Question 24.** Does `SecurityContextHolder` automatically propagate cleanly to all async/background threads?

*Answer:* No. Lifecycle-aware context propagation or passing a verified immutable principal per task is required, along with proper cleanup and authorization.

---

## References

- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, `SecurityFilterChain`, and filter ordering.
- [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): multiple chains, `securityMatcher`, and `requestMatchers`.
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication`, `SecurityContextHolder`, `AuthenticationManager`.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): URL/action authorization.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Security — MVC Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html): request matchers and MVC integration.
- [Spring Security — `@AuthenticationPrincipal`](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html#mvc-authentication-principal): injecting verified principal in controllers.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc and authentication testing.
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): `STATELESS`, session/context persistence.
- [Spring Framework — MVC Controller Method Arguments](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/arguments.html): `Principal`, `@RequestBody`, `@RequestHeader`, and argument resolution.
- [Spring Framework — HandlerInterceptor](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/handlermapping.html#interception): interceptor scope in MVC.
- [Spring Framework — OncePerRequestFilter API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): filter dispatch behavior.
- [Spring Framework — ContentCachingRequestWrapper API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/ContentCachingRequestWrapper.html): caches read bytes, does not guarantee stream reset.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication.
- [RFC 4231 — HMAC-SHA256 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): verifying the HMAC primitive.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, headers, authentication/authorization, and HTTP statuses.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, field rules, and request mapping.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): authority/path/query and encoding.
- [RFC 4648 — Base64/Base64URL](https://www.rfc-editor.org/rfc/rfc4648): canonical signature encoding.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): HTTP signing standard, **distinct from** the custom `MVC-HMAC-V1` demo.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and per-resource authorization.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication and API security principles.
- [Oracle Java SE 17 — `Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 in JCA.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): body SHA-256 and constant-time-oriented tag comparison.

**Takeaway:** Controller authentication in Spring MVC **is not reading `X-Key-Id` and trusting it as the caller**. Verify HMAC over **exact method, authority, path, query, signed headers, and raw body** at the filter/security boundary; validate credential state, timestamp, and atomic nonce; and only then issue an `Authentication` containing an immutable `VerifiedApiPrincipal` to `@AuthenticationPrincipal` in the controller. Controllers and services continue checking action/tenant/resource ownership, handling durable `Idempotency-Key` semantics, and preventing double payments. When configuring Spring MVC, align security matchers with controller routes, preserve raw bodies for `@RequestBody`, avoid double-registering filters, never trust Internet-forwarded identity headers, and **fail closed** when trustworthy authentication proof is missing.
