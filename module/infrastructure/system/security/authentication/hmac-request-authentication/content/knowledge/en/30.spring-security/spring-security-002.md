# SecurityFilterChain: Safely Integrating HTTP HMAC Authentication into Spring Security

> **Chapter:** Spring Security  
> **Lesson:** SecurityFilterChain  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — build HTTP request authentication using HMAC with a shared secret and a canonical request binding method, URI, headers, and body; prevent replay with timestamp/nonce; manage credential/key rotation, test proxies/gateways, and distinguish authentication from authorization.

This lesson focuses on **Spring Security for the Servlet stack (Spring MVC)**, using `@Bean SecurityFilterChain` and inserting an HMAC authentication filter into the right position. Code examples target **Java 17+, Spring Boot 3.x / Spring Security 6.x** with `jakarta.servlet.*` and the lambda DSL. The mental model of `FilterChainProxy`, matchers, filter ordering, and security context remains helpful in newer versions, yet **check API/migration notes for your exact project version**. This is **not** a reactive WebFlux guide (`SecurityWebFilterChain` is a different type).

## 1. Learning Objectives

After completing this lesson, the learner can:

1. Explain the path `DelegatingFilterProxy → FilterChainProxy → SecurityFilterChain → DispatcherServlet`.
2. Distinguish **chain matching** (`securityMatcher`) from **authorization rules** (`requestMatchers`).
3. Safely configure multiple `SecurityFilterChain`s with `@Order`, especially for HMAC APIs and fallback deny.
4. Insert an HMAC authentication filter **before authorization**, avoiding double registration in the Servlet container.
5. Read headers and raw body at the right moment, enforce size caps, and create a request wrapper so controllers can still read the body.
6. Integrate `AuthenticationManager` / `AuthenticationProvider` and publish an `Authentication` with a trusted principal in `SecurityContextHolder`.
7. Handle `401`, `403`, malformed requests, and replay/secret store failures without bypasses.
8. Understand the effects of `STATELESS`, CSRF, CORS, request caching, sessions, and async dispatches.
9. Combine HMAC with timestamps, nonces, credential lifecycles, key rotation, and tenant/resource-level authorization.
10. Design `MockMvc` integration tests covering duplicate headers, proxy rewrites, and multi-instance replays.

## 2. Why Not Just Write a Servlet Filter and Pass Requests Through?

A pure Java HMAC verifier can accurately compute:

\[
\operatorname{HMAC\!-\!SHA256}(K,\mathrm{bytesToSign})
\]

However, wiring that verifier into Spring MVC at the wrong place creates vulnerabilities:

- The controller runs before HMAC is verified.
- The filter applies only to `/api/payments`, yet `/api/payments/` or an equivalent route takes a different chain.
- A `@Component` filter gets registered by Boot at the container level **and** added to `HttpSecurity`, running twice or out of order.
- A prior request's `SecurityContextHolder` remains on the thread when the next request arrives.
- The filter drains `ServletInputStream` to compute body SHA-256, leaving `@RequestBody` in the controller with an empty body.
- The client sends two `X-Key-Id` headers; proxy and service pick different values.
- The HMAC filter emits a principal with no authorities, yet `authorizeHttpRequests` is misconfigured and skips resource permission checks.
- Valid HMAC with expired timestamp or claimed nonce still executes the route because an exception was swallowed.
- `csrf().disable()` is applied across an entire cookie-session app merely because the HMAC API wants to be stateless.
- A request matching no security chain is **left unprotected by Spring Security**.

**`SecurityFilterChain` is where authentication, authorization, filter ordering, and endpoint configuration are wired together under control.** It does not generate HMACs for you; you must integrate the verifier and credential policy into the chain.

## 3. Spring Security Servlet Architecture

```mermaid
flowchart TD
    A["HTTP client"] --> B["Servlet container filter chain"]
    B --> C["DelegatingFilterProxy: springSecurityFilterChain"]
    C --> D["FilterChainProxy"]
    D --> E{"Which SecurityFilterChain matches first?"}
    E -->|HMAC API| F["HMAC SecurityFilterChain"]
    E -->|Health allowlisted| H["Health SecurityFilterChain"]
    E -->|Other| X["Fallback deny chain"]
    F --> F1["SecurityContextHolderFilter"]
    F1 --> F2["Other exploit/headers filters"]
    F2 --> F3["Custom HmacAuthenticationFilter"]
    F3 --> F4["AnonymousAuthenticationFilter if present"]
    F4 --> F5["ExceptionTranslationFilter / AuthorizationFilter"]
    F5 --> G["DispatcherServlet → Controller → Service"]
```

The diagram is a **logical model**, not a complete or immutable list of every filter across all versions/configs. In a real application, inspect the built filter list and execution order.

### 3.1. `DelegatingFilterProxy`

`DelegatingFilterProxy` is a Servlet `Filter` bridging to a bean in the Spring application context, typically named `springSecurityFilterChain`. This gives security logic Spring-managed dependency injection and lifecycle.

In Spring Boot, auto-configuration normally wires the filter proxy into the container; you do **not** create a separate `FilterChainProxy` or manually register it unless you have specialized needs.

### 3.2. `FilterChainProxy`

`FilterChainProxy` manages a list of `SecurityFilterChain`s. For each incoming request, it selects **the first matching chain** in order:

```text
@Order(1)   /api/hmac/**          → HMAC filter + HMAC authz policy
@Order(2)   /actuator/health/**   → health endpoint policy
@Order(99)  ANY                   → deny all / explicit fallback
```

This is an **illustrative order**; health could be placed ahead of HMAC since they do not overlap.

**A request does not execute all matching chains.** Once the first chain is selected, `FilterChainProxy` stops evaluating filters from later chains. Thus, a catch-all chain at `@Order(1)` can "swallow" every request and keep the HMAC chain from ever running.

`FilterChainProxy` also supports protective/lifecycle mechanisms such as the HTTP firewall and `SecurityContext` cleanup per Spring Security's architecture.

### 3.3. `SecurityFilterChain`

A `SecurityFilterChain` consists of a **matcher** determining which requests apply and a **list of filters**. `HttpSecurity` is the builder that creates it:

```java
@Bean
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/hmac/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated());
    return http.build();
}
```

This code is **not enough** for HMAC, as it lacks a custom authentication mechanism, credential lookup, or anti-replay. It only illustrates how to construct a chain.

### 3.4. `SecurityContextHolder` and `Authentication`

After verification succeeds, the HMAC filter creates a trusted `Authentication`:

```text
Authentication
  principal    = VerifiedHmacPrincipal(principalId, tenantId, credentialId)
  authorities  = ["payments:create"]   # from trusted registry/policy
  authenticated= true
  credentials  = null                  # never place shared secret into context
```

Spring's authorization filter or method security reads this `Authentication` to decide whether the principal can access the endpoint/action.

**Never place shared secrets or raw Vault tokens into `principal`, `credentials`, `details`, sessions, or logs.** Caller-supplied `keyId` is merely a selector; principal and authorities must come from the credential registry verified via HMAC.

## 4. `securityMatcher` and `requestMatchers` Are Very Different

This is a major source of configuration errors.

| API | Role | Example | Consequence if Misunderstood |
| --- | --- | --- | --- |
| `http.securityMatcher(...)` | Determines which requests **the entire SecurityFilterChain** applies to. | `/api/hmac/**` | Requests outside the matcher never run this chain's HMAC filter. |
| `authorizeHttpRequests(...requestMatchers(...))` | Sets **authorization rules** for requests **already inside the chain**. | `POST /api/hmac/v1/payments` requires `payments:create` | Rules do not cause the chain to capture URLs outside `securityMatcher`. |
| `authorizeHttpRequests(...anyRequest())` | Remaining rule **within the current chain**. | `denyAll()` | Does not mean `anyRequest` of the entire application if the chain has a narrow matcher. |
| `@Order` | Chain selection precedence when matchers may overlap. | HMAC before fallback | An earlier catch-all chain can bypass the HMAC chain. |

### Safe and Unsafe Examples

**Wrong:**

```java
@Bean
@Order(1)
SecurityFilterChain everything(HttpSecurity http) throws Exception {
    return http.authorizeHttpRequests(a -> a
            .anyRequest().permitAll()).build();
}
// @Order(2) HMAC chain is NEVER selected!
```

**Structurally right:**

```java
@Bean
@Order(1)
SecurityFilterChain hmac(HttpSecurity http) throws Exception {
    return http.securityMatcher("/api/hmac/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .build();
}

@Bean
@Order(99)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    return http.authorizeHttpRequests(a -> a.anyRequest().denyAll())
        .build();
}
```

The snippet above illustrates only matcher/fallback structure; production also requires HMAC verification and the policies in later sections. If **no chain matches a URL**, that request is left unprotected by Spring Security; hence a catch-all fallback with `denyAll` is a safe default for internal APIs where routes must not open automatically.

### `permitAll`, `denyAll`, `authenticated`

- `permitAll()`: the endpoint requires no `Authentication` for access, yet still passes through the chain's security filters; if you attach an indiscriminate custom HMAC filter, it may still reject before the authorization rule runs.
- `denyAll()`: grants no access per rule; does not necessarily stop an HMAC filter in the same chain from executing.
- `authenticated()`: requires a valid authentication object, **insufficient** to confirm the principal holds `payments:create` or belongs to the right tenant.
- `hasAuthority("payments:create")`: checks a trusted granted authority, yet resource/tenant ownership usually requires deeper checks in the business/service layer.

## 5. The Lesson's HTTP HMAC Security Contract

To focus on `SecurityFilterChain`, we use **a single endpoint fixture**:

```http
POST /api/hmac/v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<43_BASE64URL_CHARS>

{"amount":100000,"currency":"VND"}
```

This is a **custom illustrative contract** named `SPRING-HMAC-V1`, not a universal HMAC header standard and distinct from **RFC 9421 HTTP Message Signatures**. Hostname and timestamp are fixtures only; tags in `<...>` are placeholders, not valid signatures.

### 5.1. Required Fields

| Field | Cardinality | Grammar / Policy | Signed? |
| --- | --- | --- | --- |
| Method | 1 | `POST`, exact case | Yes |
| Authority | 1 | `api.example.test` per ingress trust boundary | Yes |
| Raw path | 1 | `/api/hmac/v1/payments` | Yes |
| Raw query | 1 | `currency=VND&orderId=42` in fixture | Yes |
| `Content-Type` | Exactly 1 | `application/json` | Yes |
| `Idempotency-Key` | Exactly 1 | `[A-Za-z0-9._-]{1,64}` | Yes |
| `X-Key-Id` | Exactly 1 | `[A-Za-z0-9._-]{1,64}` | Yes |
| `X-Timestamp` | Exactly 1 | Unix epoch **seconds**, ASCII decimal, no leading zeros | Yes |
| `X-Nonce` | Exactly 1 | 128-bit CSPRNG, 32 lowercase hex chars | Yes |
| `X-Signature` | Exactly 1 | `v1=` + 43 unpadded Base64URL chars | Output, not self-signed |
| Raw request body | ≤64 KiB | Exact UTF-8 JSON bytes passed to handler | Yes, via SHA-256 digest |

**Purpose of the fixed fixture:** Never confuse `getRequestURI()` or Servlet query parsing with a general URI canonicalizer. Real APIs must specify duplicate query keys, path segments, percent-encoding, authority/ports, body content-coding, and proxy rewrites.

### 5.2. Byte-Level Canonical Request

```text
POST
api.example.test
/api/hmac/v1/payments
currency=VND&orderId=42
content-type:application/json
idempotency-key:pay-order-42
x-key-id:merchant-a-k2
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_EXACT_RAW_BODY_BYTES>
```

Lines are separated by LF `\n`, **no trailing LF**. `bytesToSign`:

```text
canonicalRequest = joinLF(11 lines above)
bytesToSign      = UTF8("HMAC-SHA256/SPRING-HMAC-V1\n"
                        + canonicalRequest)
rawTag           = HMAC-SHA256(secretBytesOfKeyId, bytesToSign)
X-Signature      = "v1=" + Base64URLNoPadding(rawTag)
```

A full HMAC-SHA256 tag is **32 bytes**, and unpadded Base64URL is **43 characters**; thus `v1=` + tag is 46 characters. Public RFC 4231 test vectors verify **the HMAC primitive**, whereas assembling the string-to-sign requires your API's own golden vectors.

### 5.3. Why Sign Key ID, Timestamp, Nonce, Idempotency, and Body?

- **Key ID:** Binds the selector to the signature; swapping k2 for k1 cannot reuse the same tag.
- **Timestamp:** Without signing, an attacker could alter the time to bypass freshness.
- **Nonce:** Without signing, an attacker could swap the nonce after replaying an older request.
- **Idempotency-Key:** Without signing, an attacker could alter business retry intent to trigger duplicate side effects.
- **Method/URI/query:** Without signing, a `GET` tag could be replayed onto `POST` or another resource.
- **Body digest:** Without signing, amounts/recipients could be altered after the client signed.
- **Authority:** Helps prevent redirecting requests with matching paths across different hosts/services under the contract.

**HMAC authenticates** possession of the shared key and integrity of the signing input; it is **not authorization**. Even when the tag matches, the backend must still verify principal/action/tenant/resource.

## 6. Where the Filter Runs: Authentication Must Precede Authorization

Logical processing flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant F as FilterChainProxy
    participant H as HMAC filter
    participant A as AuthenticationManager/Provider
    participant R as Credential Registry
    participant N as Shared nonce store
    participant Z as AuthorizationFilter
    participant B as Controller/Business
    C->>F: POST + headers + body
    F->>H: Matched /api/hmac/** chain
    H->>H: Parse strict, cache exact bytes
    H->>A: Unauthenticated HMAC proof
    A->>R: keyId → credential + secret/state/principal
    A->>A: HMAC match and freshness
    A->>N: Atomic nonce claim
    N-->>A: New
    A-->>H: Authenticated principal + authorities
    H->>H: New SecurityContext
    H->>Z: Continue with cached-body request
    Z->>Z: Check payments:create
    Z->>B: Authorized request
    B->>B: Tenant/resource authorization + idempotency
```

**`OncePerRequestFilter` does not authenticate by itself.** It is a convenience base class providing `doFilterInternal` and guarantees regarding invocation per **request dispatch** under Spring Web's mechanism. It does not replace idempotency, anti-replay, or authorization checks.

### 6.1. Choosing Filter Position

Spring Security describes the logical sequence:

1. Load/establish `SecurityContext`.
2. HTTP request protection filters (headers, CSRF/CORS when configured).
3. Authentication.
4. Authorization.

A custom HMAC authentication filter is typically placed **after context-initialization filters, before `AuthorizationFilter`, and before anonymous authentication if you want it to supply the principal**. You can use:

```java
http.addFilterBefore(
    new HmacAuthenticationFilter(authenticationManager),
    UsernamePasswordAuthenticationFilter.class);
```

At this position, the HMAC filter must handle its own authentication failures: it may execute **before `ExceptionTranslationFilter`**, so throwing `AuthenticationException` outward is not guaranteed to be caught by handlers configured in `exceptionHandling`. The example **catches and returns 401/503** directly in the filter, while `ExceptionTranslationFilter` handles failures from downstream authorization steps.

**Never rely on a filter order list copied from an old version.** Verify against actual Spring Security DEBUG/TRACE logs and Spring Security tests.

### 6.2. Avoiding Double Registration of the Custom Filter

**Spring Boot pitfall:**

```java
@Component
public class HmacAuthenticationFilter extends OncePerRequestFilter {
    // ...
}
```

Subsequently calling `http.addFilterBefore(hmacFilter, ...)` can place the filter in both **the Servlet container chain** and **the Spring Security chain**. One invocation may occur outside the intended chain or out of order; anti-replay may claim the nonce twice, and the body may be read incorrectly.

Two solutions exist:

1. **Chosen in this example:** instantiate `new HmacAuthenticationFilter(...)` **inside `SecurityFilterChain`**, without declaring the filter as a `@Component` or `@Bean` for Boot to auto-register.
2. If the filter must be a Spring bean, suppress container registration using `FilterRegistrationBean` with `setEnabled(false)`, then add the filter only to `HttpSecurity`.

```java
@Bean
FilterRegistrationBean<HmacAuthenticationFilter> hmacRegistration(
        HmacAuthenticationFilter filter) {
    var reg =
        new FilterRegistrationBean<HmacAuthenticationFilter>(filter);
    reg.setEnabled(false);
    return reg;
}
```

Use option (2) only when the filter is genuinely a bean and dependencies are wired cleanly; never mix both approaches carelessly.

## 7. Session, CSRF, CORS, and Statefulness

### 7.1. HMAC Request Authentication Is Usually Stateless per HTTP Session

When clients send a signature on **every request**, configure:

```java
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
```

In Spring Security, `STATELESS` prevents Spring Security from creating or using `HttpSession` to hold `SecurityContext`. It does **not** mean the server is completely stateless:

- Replay protection **requires server-side state** (or an equivalent single-use mechanism).
- Idempotency stores **require state** to prevent business duplicates.
- Credential registries, revocation state, and authorization policies **require state**.
- Applications, Servlet containers, or other libraries can still create sessions if permitted; test end-to-end rather than relying on a single enum.

### 7.2. CSRF Must Not Be Disabled Unconditionally

For a **non-browser B2B HMAC API** using headers not automatically attached by browsers, without relying on ambient cookie/session credentials, disabling CSRF **solely within the HMAC chain** can be appropriate.

```java
http
    .securityMatcher("/api/hmac/**")
    .csrf(csrf -> csrf.disable());
```

**However:** `STATELESS` **does not automatically eliminate CSRF**. If browsers automatically attach cookie credentials or HTTP Basic, or an endpoint supports session-backed auth elsewhere, CSRF can still pose a risk. A mixed application with web forms/sessions must configure CSRF separately on its web chain rather than disabling it globally for the HMAC API.

CORS is likewise **not authentication**. A browser blocked by CORS does not stop cURL or server-to-server clients. If an HMAC endpoint is genuinely used by browsers, solve secure storage of shared secrets, origin policies, `OPTIONS` preflight, and an appropriate client model; **never provision long-lived HMAC shared secrets into public browser JavaScript**.

### 7.3. Do Not Leave Form Login/Basic Enabled as Implicit Fallbacks

In an HMAC-only chain, disable other mechanisms if the endpoint does not intentionally support them:

```java
http
    .httpBasic(basic -> basic.disable())
    .formLogin(form -> form.disable())
    .logout(logout -> logout.disable());
```

If `httpBasic` or `formLogin` remains active on the same URL, a client could authenticate via a mechanism outside the HMAC contract and still pass `authenticated()`. **Allow multiple mechanisms only when there is an explicit use case and authorization model.**

### 7.4. Request Cache and Exception Responses

Non-browser HMAC APIs typically have no need to save requests for login redirects:

```java
http.requestCache(cache -> cache.disable());
```

Return JSON errors with `Cache-Control: no-store`, never redirect to a login page, and never leak secrets, expected HMACs, or key ID existence. If using a custom `Authorization` scheme, `WWW-Authenticate` can be emitted per the HTTP authentication framework; with `X-*` headers in the example, define an explicit error contract instead of assuming browser challenge handling.

## 8. Configuring Multiple `SecurityFilterChain`s: Spring Boot 3.x Example

This section provides **Spring Security 6.x Servlet lambda DSL configuration**, runnable once the project includes the required starters and the `HmacVerifier`/`AuthenticationProvider` beans shown in later sections. To prevent copy-paste confusion, the text clearly notes which dependencies/adapters must be implemented.

Common dependencies:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-test
spring-security-test
```

When adding them, rely on the **BOM/dependency management of the selected Spring Boot release**; never mix different Spring Security major versions.

### 8.1. `HmacSecurityConfig.java`

```java
package com.example.hmac;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.context.NullSecurityContextRepository;

@Configuration
@EnableMethodSecurity
public class HmacSecurityConfig {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    AuthenticationManager hmacAuthenticationManager(
            HmacAuthenticationProvider provider) {
        return new ProviderManager(provider);
    }

    @Bean
    @Order(1)
    SecurityFilterChain hmacApi(
            HttpSecurity http,
            AuthenticationManager hmacAuthenticationManager)
            throws Exception {
        // IMPORTANT: constructed here, NOT a @Component/@Bean,
        // so Boot does not register the filter at servlet container level.
        HmacAuthenticationFilter hmacFilter =
                new HmacAuthenticationFilter(
                    hmacAuthenticationManager);

        http
            .securityMatcher("/api/hmac/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .securityContext(context -> context
                .securityContextRepository(
                    new NullSecurityContextRepository()))
            .requestCache(cache -> cache.disable())
            .csrf(csrf -> csrf.disable()) // Non-browser HMAC-only chain.
            .httpBasic(basic -> basic.disable())
            .formLogin(form -> form.disable())
            .logout(logout -> logout.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST, "/api/hmac/v1/payments")
                    .hasAuthority("payments:create")
                .anyRequest().denyAll())
            .exceptionHandling(exceptions -> exceptions
                .authenticationEntryPoint(
                    (req, res, error) ->
                        HmacErrorWriter.write(
                            res, 401, "unauthenticated"))
                .accessDeniedHandler(
                    (req, res, error) ->
                        HmacErrorWriter.write(
                            res, 403, "forbidden")))
            .addFilterBefore(
                hmacFilter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }

    // Optional: a separate narrowly scoped health chain.
    @Bean
    @Order(2)
    SecurityFilterChain health(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher(
                "/actuator/health", "/actuator/health/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .build();
    }

    // Catch-all: no accidental unprotected URL.
    @Bean
    @Order(99)
    SecurityFilterChain rejectEverythingElse(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

**Points to read carefully:**

- `@Order(1)` ahead of `@Order(99)` ensures `/api/hmac/**` selects **the HMAC chain** instead of being swallowed by the catch-all chain.
- `securityMatcher("/api/hmac/**")` scopes not only `authorizeHttpRequests`, but **the entire custom HMAC filter**.
- `POST /api/hmac/v1/payments` also requires authority `payments:create`; all other HMAC URLs are denied.
- Fallback `denyAll` surfaces newly added controller routes that lack policies rather than leaving them silently unprotected.
- The health chain is illustrative only: never expose rich actuator or admin endpoints via `permitAll`; production must apply appropriate network/auth policies.
- `NullSecurityContextRepository` and `STATELESS` avoid persisting HMAC authentication in sessions; replay and idempotency remain separate server state.
- Disable CSRF only on chains free of ambient browser credentials. Other chains maintain their own security policies.
- `AuthenticationEntryPoint` handles unauthenticated failures from downstream components; **the HMAC filter must handle its own authentication errors** because of its filter position.
- `HmacErrorWriter`, `HmacAuthenticationProvider`, and `HmacAuthenticationFilter` are defined in subsequent sections. Registry and replay stores are adapters wired to real databases/shared stores in production.

### 8.2. What If There Is No Fallback Chain?

If `/admin/delete-user` matches neither `/api/hmac/**` nor the health chain, it **can sit outside Spring Security protection** even though the controller exists. For systems requiring deny-by-default, a fallback chain eliminates this misconfiguration.

### 8.3. Which Matcher Is Evaluated First?

`@Order` controls **`SecurityFilterChain`** order; inside the chain, `requestMatchers(HttpMethod.POST, "...")` is checked by Spring's authorization manager. Do not confuse them:

```text
[Chain selection]
GET /api/hmac/v1/payments
  → HMAC chain (because of /api/hmac/**)

[HMAC filter]
  → rejects method/contract or fails authentication

[Authorization]
  → anyRequest().denyAll() for routes outside the POST rule
```

In the sample API, the HMAC filter may reject the method early as malformed; it never creates a bypass path for GET.

---

## 9. HMAC Authentication Filter: Checking Headers and Replaying Raw Body

`OncePerRequestFilter` adapts an HTTP request to authentication. In this lesson, the filter must:

- Reject out-of-contract targets, missing/duplicate headers, invalid signature grammar, and oversized bodies.
- Read **exact raw bytes** from `ServletInputStream` up to 64 KiB, without parsing JSON prior to signing.
- Create an unauthenticated `Authentication`, call `AuthenticationManager`, and set `SecurityContext` only when the provider returns an authenticated principal.
- Supply a request wrapper capable of replaying the body for controller `@RequestBody`.
- Never call `chain.doFilter` if authentication fails; return 400/401/413/503 per the error contract.
- Clear `SecurityContextHolder` in `finally`, never storing credentials in sessions.

**Note:** `ContentCachingRequestWrapper` only caches bytes once read; it **does not automatically guarantee** downstream code can re-read the request stream after a custom filter has consumed the body. When a filter must read the entire body, use a replayable wrapper or a suitable streaming design.

### 9.1. `HmacAuthenticationFilter.java`

The code below is for **synchronous Servlet MVC**, not Servlet async/nonblocking or multipart streaming.

```java
package com.example.hmac;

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
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuthenticationFilter extends OncePerRequestFilter {
    private static final int MAX_BODY = 64 * 1024;
    private final AuthenticationManager manager;

    public HmacAuthenticationFilter(AuthenticationManager manager) {
        this.manager = Objects.requireNonNull(manager);
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest req,
            HttpServletResponse resp,
            FilterChain chain) throws IOException, ServletException {

        HmacProof proof;
        try {
            proof = extract(req);
        } catch (BodyTooLarge e) {
            SecurityContextHolder.clearContext();
            HmacErrorWriter.write(resp, 413, "payload_too_large");
            return;
        } catch (BadCredentialsException e) {
            SecurityContextHolder.clearContext();
            HmacErrorWriter.write(resp, 401, "unauthenticated");
            return;
        } catch (MalformedHmacRequest e) {
            SecurityContextHolder.clearContext();
            HmacErrorWriter.write(resp, 400, "malformed_request");
            return;
        }

        Authentication result;
        try {
            result = manager.authenticate(
                new HmacRequestAuthenticationToken(proof));
            if (result == null || !result.isAuthenticated()) {
                throw new BadCredentialsException(
                    "Provider did not authenticate");
            }
        } catch (AuthenticationServiceException unavailable) {
            SecurityContextHolder.clearContext();
            HmacErrorWriter.write(
                resp, 503, "verification_unavailable");
            return;
        } catch (AuthenticationException rejected) {
            SecurityContextHolder.clearContext();
            HmacErrorWriter.write(resp, 401, "unauthenticated");
            return;
        }

        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(result);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(
                new ReplayableBodyRequest(req, proof.body()), resp);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    private static HmacProof extract(HttpServletRequest r)
            throws IOException {
        // Fixed endpoint: this is NOT a general URI canonicalizer.
        if (!"POST".equals(r.getMethod())
                || !"api.example.test".equals(r.getServerName())
                || !"/api/hmac/v1/payments".equals(
                    r.getRequestURI())
                || !"currency=VND&orderId=42".equals(
                    r.getQueryString())) {
            throw new MalformedHmacRequest("Unsupported target");
        }

        String type = one(r, "Content-Type");
        if (!"application/json".equals(type)
                || r.getHeaders("Content-Encoding")
                    .hasMoreElements()) {
            throw new MalformedHmacRequest(
                "Unsupported representation");
        }

        String keyId = one(r, "X-Key-Id");
        String signature = one(r, "X-Signature");
        if (keyId == null || signature == null) {
            throw new BadCredentialsException(
                "Missing HMAC credentials");
        }
        String timestamp = one(r, "X-Timestamp");
        String nonce = one(r, "X-Nonce");
        String idempotency = one(r, "Idempotency-Key");

        if (timestamp == null || nonce == null
                || idempotency == null
                || !keyId.matches("[A-Za-z0-9._-]{1,64}")
                || !signature.matches("v1=[A-Za-z0-9_-]{43}")
                || !timestamp.matches("[1-9][0-9]{9,10}")
                || !nonce.matches("[0-9a-f]{32}")
                || !idempotency.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new MalformedHmacRequest("Bad signed headers");
        }

        if (r.getContentLengthLong() > MAX_BODY) {
            throw new BodyTooLarge();
        }
        // Bounded even when Content-Length is absent/dishonest.
        byte[] body = r.getInputStream().readNBytes(MAX_BODY + 1);
        if (body.length > MAX_BODY) {
            throw new BodyTooLarge();
        }

        return new HmacProof(
            keyId, timestamp, nonce, idempotency,
            r.getRequestURI(), r.getQueryString(), type,
            body, signature);
    }

    private static String one(HttpServletRequest r, String name) {
        // Servlet container/proxy may have ALREADY coalesced duplicates.
        // Edge must reject ambiguous raw HTTP before coalescing as well.
        List<String> values = Collections.list(r.getHeaders(name));
        if (values.size() > 1) {
            throw new MalformedHmacRequest(
                "Duplicate signed header: " + name);
        }
        if (values.isEmpty()) return null;

        String value = values.get(0);
        if (value == null || value.length() > 1024
                || !value.equals(value.strip())) {
            throw new MalformedHmacRequest("Invalid signed header");
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c < 0x20 || c > 0x7e) {
                throw new MalformedHmacRequest(
                    "Control/non-ASCII header");
            }
        }
        return value;
    }

    // Simplified replay wrapper; synchronous MVC only.
    static final class ReplayableBodyRequest
            extends HttpServletRequestWrapper {
        private final byte[] body;

        ReplayableBodyRequest(
                HttpServletRequest original, byte[] rawBody) {
            super(original);
            this.body = rawBody.clone();
        }

        @Override public int getContentLength() {
            return body.length;
        }

        @Override public long getContentLengthLong() {
            return body.length;
        }

        @Override public ServletInputStream getInputStream() {
            ByteArrayInputStream source =
                new ByteArrayInputStream(body);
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
                        "Async read not supported by this demo");
                }
            };
        }

        @Override public BufferedReader getReader() {
            return new BufferedReader(new InputStreamReader(
                getInputStream(), StandardCharsets.UTF_8));
        }
    }
}

// Untrusted proof: NEVER holds the shared secret.
record HmacProof(
        String keyId, String timestamp, String nonce,
        String idempotencyKey, String path, String query,
        String contentType, byte[] body, String signature) {
    HmacProof {
        body = body.clone();
    }
    @Override public byte[] body() {
        return body.clone();
    }
}

// Submitted to the AuthenticationManager, still unauthenticated.
final class HmacRequestAuthenticationToken
        extends AbstractAuthenticationToken {
    private final HmacProof proof;

    HmacRequestAuthenticationToken(HmacProof proof) {
        super(null);
        this.proof = Objects.requireNonNull(proof);
        super.setAuthenticated(false);
    }

    HmacProof proof() { return proof; }

    @Override public Object getPrincipal() {
        return proof.keyId();
    }

    @Override public Object getCredentials() {
        return null;
    }

    @Override public void setAuthenticated(boolean value) {
        if (value) throw new IllegalArgumentException(
            "Proof token cannot be trusted directly");
        super.setAuthenticated(false);
    }

    @Override public String toString() {
        return "HmacRequestAuthenticationToken[untrusted]";
    }
}

// Fixed server-generated codes only; no user input in JSON.
final class HmacErrorWriter {
    private HmacErrorWriter() {}

    static void write(
            HttpServletResponse response,
            int status, String code) throws IOException {
        response.setStatus(status);
        response.setCharacterEncoding("UTF-8");
        response.setContentType("application/json");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(
            "{\"error\":\"" + code + "\"}");
    }
}

final class MalformedHmacRequest extends RuntimeException {
    MalformedHmacRequest(String message) {
        super(message);
    }
}

final class BodyTooLarge extends RuntimeException {}
```

### 9.2. Do Not Misclassify Controller Errors

The filter catches authentication exceptions **before** calling `chain.doFilter`. Errors thrown downstream by `AuthorizationFilter` or the controller must go through Spring's corresponding handlers, never caught broadly as "invalid HMAC." Because a filter placed ahead of `ExceptionTranslationFilter` may **not have its own thrown exceptions caught by the downstream exception handler**, the code handles 400/401/413/503 failures directly.

### 9.3. Boundaries of the Replay Wrapper

- The class above does not support async `ReadListener`, multipart, streaming uploads, compression/transcoding, or trailer fields.
- If a filter **outside** the security chain consumes the body prior to HMAC, an inner wrapper cannot recover the raw bytes.
- `readNBytes(MAX+1)` bounds memory, yet ingress still requires network timeouts/rate limits; slow clients can still tie up threads.
- `getServerName()` and `getRequestURI()` reflect the post-Servlet-container view, which can differ from the edge request target; establish a clear trust boundary with the gateway.
- Reject duplicate auth/signed headers at **HTTP ingress prior to coalescing** if the Servlet API no longer preserves original occurrences.
- Signatures must be computed over the exact bytes processed by the real controller; never sign a normalized JSON object while letting the controller read a different representation.

## 10. AuthenticationManager and AuthenticationProvider

Never set `authenticated=true` on a principal before actually verifying the HMAC. An `AuthenticationProvider` receives the proof, invokes the verifier, and returns an authenticated `Authentication` with principal/authorities from a trusted source:

```text
HmacRequestAuthenticationToken(isAuthenticated=false)
  → ProviderManager
    → HmacAuthenticationProvider.supports(...)
      → HmacVerifier.verify(...)
        → Credential registry + HMAC + freshness + atomic nonce
  → UsernamePasswordAuthenticationToken.authenticated(
        VerifiedHmacPrincipal, null, trustedAuthorities)
  → SecurityContextHolder (per-request)
  → AuthorizationFilter / method security
```

Using `UsernamePasswordAuthenticationToken.authenticated` as **the Authentication result** for brevity does not turn the protocol into password login; production can define an HMAC-specific token type to preserve provenance.

### 10.1. `HmacAuthenticationProvider.java`

```java
package com.example.hmac;

import java.util.List;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.stereotype.Component;

@Component
public final class HmacAuthenticationProvider
        implements AuthenticationProvider {
    private final HmacVerifier verifier;

    public HmacAuthenticationProvider(HmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    public Authentication authenticate(Authentication input)
            throws AuthenticationException {
        HmacRequestAuthenticationToken request =
            (HmacRequestAuthenticationToken) input;
        HmacVerifier.VerifiedCredential credential =
            verifier.verify(request.proof());

        List<SimpleGrantedAuthority> authorities =
            credential.authorities().stream()
                .map(SimpleGrantedAuthority::new)
                .toList();

        return UsernamePasswordAuthenticationToken.authenticated(
            new VerifiedHmacPrincipal(
                credential.credentialId(),
                credential.principalId(),
                credential.tenantId()),
            null,
            authorities);
    }

    @Override
    public boolean supports(Class<?> authentication) {
        return HmacRequestAuthenticationToken.class
            .isAssignableFrom(authentication);
    }
}

record VerifiedHmacPrincipal(
        String credentialId,
        String principalId,
        String tenantId) {}
```

**Never** place the raw secret into `Authentication.getCredentials()` or a shared `UserDetails` cache; providers and Spring Security may erase or mutate credentials for safety. Signatures should likewise never appear in `toString()` or logs.

Do not add another auth provider as a "if HMAC fails, try Basic fallback" on the same HMAC-only endpoint. Multiple mechanisms constitute a **new protocol** requiring its own security review.

---

## 11. HmacVerifier: Key Lookup, HMAC, Timestamp, and Atomic Nonce

This service holds the **core security logic** invoked by `AuthenticationProvider`. Never build secret lookups by concatenating raw `keyId` into a Vault path, and never try other secrets/versions on HMAC mismatch.

### 11.1. `HmacVerifier.java`

```java
package com.example.hmac;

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
public final class HmacVerifier {
    private static final String PREFIX =
        "HMAC-SHA256/SPRING-HMAC-V1\n";
    private static final String SIGNED_NAMES =
        "content-type;idempotency-key;x-key-id;"
        + "x-nonce;x-timestamp";
    private static final long PAST = 300;
    private static final long FUTURE = 300;
    private static final long NONCE_MARGIN = 60;
    private static final HexFormat HEX = HexFormat.of();

    private final CredentialRegistry credentials;
    private final ReplayNonceStore replay;
    private final Clock clock;

    public HmacVerifier(
            CredentialRegistry credentials,
            ReplayNonceStore replay,
            Clock clock) {
        this.credentials = Objects.requireNonNull(credentials);
        this.replay = Objects.requireNonNull(replay);
        this.clock = Objects.requireNonNull(clock);
    }

    public record VerifiedCredential(
            String credentialId,
            String principalId,
            String tenantId,
            Set<String> authorities) {
        public VerifiedCredential {
            authorities = Set.copyOf(authorities);
        }
    }

    public VerifiedCredential verify(HmacProof proof) {
        CredentialRecord credential;
        try {
            credential = credentials.findByKeyId(proof.keyId());
        } catch (RuntimeException unavailable) {
            throw new AuthenticationServiceException(
                "Credential lookup unavailable", unavailable);
        }

        if (credential == null
                || !proof.keyId().equals(credential.keyId())) {
            throw new BadCredentialsException(
                "Invalid HMAC credential");
        }

        long now = clock.instant().getEpochSecond();
        if (credential.state() == CredentialState.REVOKED
                || credential.state() == CredentialState.PREPARED
                || (credential.state() == CredentialState.VERIFY_ONLY
                    && now > credential.verifyUntilEpoch())) {
            throw new BadCredentialsException(
                "Invalid HMAC credential");
        }

        byte[] supplied;
        try {
            String wire = proof.signature();
            if (!wire.matches("v1=[A-Za-z0-9_-]{43}")) {
                throw new IllegalArgumentException("Tag grammar");
            }
            String encoded = wire.substring(3);
            supplied = Base64.getUrlDecoder().decode(encoded);
            if (supplied.length != 32
                    || !encoded.equals(Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(supplied))) {
                throw new IllegalArgumentException("Noncanonical tag");
            }
        } catch (IllegalArgumentException badTag) {
            throw new BadCredentialsException(
                "Invalid HMAC signature");
        }

        byte[] secret = credential.secretBytes();
        if (secret.length != 32) {
            throw new AuthenticationServiceException(
                "Invalid server credential record");
        }

        byte[] expected;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(proof.body());

            String canonical = String.join("\n",
                "POST", "api.example.test",
                proof.path(), proof.query(),
                "content-type:" + proof.contentType(),
                "idempotency-key:" + proof.idempotencyKey(),
                "x-key-id:" + proof.keyId(),
                "x-nonce:" + proof.nonce(),
                "x-timestamp:" + proof.timestamp(),
                SIGNED_NAMES,
                HEX.formatHex(digest));

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            expected = mac.doFinal((PREFIX + canonical)
                .getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException cryptoFailure) {
            throw new AuthenticationServiceException(
                "HMAC provider unavailable", cryptoFailure);
        } finally {
            Arrays.fill(secret, (byte) 0); // Best effort only.
        }

        if (!MessageDigest.isEqual(expected, supplied)) {
            throw new BadCredentialsException(
                "Invalid HMAC signature");
        }

        long timestamp;
        try {
            timestamp = Long.parseLong(proof.timestamp());
        } catch (NumberFormatException malformed) {
            throw new BadCredentialsException(
                "Invalid timestamp");
        }
        if (timestamp < now - PAST
                || timestamp > now + FUTURE) {
            throw new BadCredentialsException(
                "Invalid timestamp");
        }

        // One nonce across all nodes, scoped to immutable credential ID.
        String nonceKey = credential.credentialId()
                + ":" + proof.nonce();
        long expiresAt;
        try {
            expiresAt = Math.addExact(
                Math.addExact(timestamp, PAST), NONCE_MARGIN);
        } catch (ArithmeticException invalidTimestamp) {
            throw new BadCredentialsException(
                "Invalid timestamp");
        }

        boolean claimed;
        try {
            claimed = replay.claim(nonceKey, expiresAt, now);
        } catch (RuntimeException unavailable) {
            throw new AuthenticationServiceException(
                "Replay store unavailable", unavailable);
        }

        if (!claimed) {
            throw new BadCredentialsException("Replay rejected");
        }

        return new VerifiedCredential(
            credential.credentialId(),
            credential.principalId(),
            credential.tenantId(),
            credential.authorities());
    }
}

// Key ID is globally unique in this example.
enum CredentialState {
    PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
}

record CredentialRecord(
        String keyId,
        String credentialId,
        String principalId,
        String tenantId,
        CredentialState state,
        long verifyUntilEpoch,
        byte[] secretBytes,
        Set<String> authorities) {
    CredentialRecord {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(credentialId);
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(state);
        Objects.requireNonNull(secretBytes);
        Objects.requireNonNull(authorities);
        secretBytes = secretBytes.clone();
        authorities = Set.copyOf(authorities);
    }

    @Override public byte[] secretBytes() {
        return secretBytes.clone();
    }
}

// A real adapter gets metadata from trusted registry and
// secret bytes from a least-privilege secret manager.
interface CredentialRegistry {
    CredentialRecord findByKeyId(String keyId);
}

// Shared atomic claim + TTL; never one local map per pod in production.
interface ReplayNonceStore {
    boolean claim(
        String scopedNonce, long expiresAtEpoch, long nowEpoch);
}
```

### 11.2. Credential Policy Is Independent of HMAC Math

| State | Does Verifier Accept? | Allowed to Create New Signing Attempts? |
| --- | --- | --- |
| `PREPARED` | No for normal traffic. | No. |
| `ACTIVE` | Yes if tag/freshness/replay pass. | Yes. |
| `VERIFY_ONLY` | Yes during overlap until deadline. | Client should not sign new attempts. |
| `REVOKED` | **No**, even if raw HMAC under old secret matches. | No. |

**Key ID is not access permission.** The registry selects a single secret and principal; authority `payments:create` must come from granted policy and still requires tenant/resource ownership checks. Across rotation k1→k2, the idempotency store should scope by **stable principal/tenant/operation**, not key ID.

### 11.3. Timestamp Freshness and Nonce TTL

Using client-signed timestamp `T`, server time `N`, past bound `P`, and future bound `F`:

\[
N-P \le T \le N+F
\]

A nonce must be retained until at least:

\[
\mathrm{expiresAt} = T + P + \mathrm{margin}
\]

For example, with `P=F=300`, a request can arrive early at `N=T-300` and remain acceptable until `N=T+300`. If the nonce were stored only until `now+300` upon early arrival, it would expire while the same timestamp is still accepted. **Never let a miscalculated TTL reopen the replay window.**

### 11.4. Error Classification Inside the Verifier

- `BadCredentialsException`: HMAC mismatch, unknown/revoked key, stale, or replay; never disclose exact reasons to the caller.
- `AuthenticationServiceException`: credential registry, replay store, or cryptographic provider failure; **fail closed**, never treat the request as valid.
- `MalformedHmacRequest` from the HTTP adapter: out-of-contract structure, length, or duplicate headers.
- `AccessDeniedException` from authorization: authenticated key holder lacks resource permission.

A provider must never let a `RuntimeException` from a DB/Vault timeout fall through to `permitAll` or `AUTHENTICATED`.

## 12. Wiring Adapters and Distinguishing Demo from Production

`HmacSecurityConfig` in section 8 declared a `Clock` bean using `Clock.systemUTC()`. In tests, inject a `@Primary` `Clock.fixed(...)` bean for deterministic fixture timestamps; in production, synchronize server clocks and monitor clock skew.

### 12.1. Demo Registry and Replay Store **Only for Local/Test**

An in-memory adapter illustrates the flow, yet **must never be deployed to multi-node production**:

```java
package com.example.hmac;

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
public class DemoHmacAdapters {
    @Bean
    CredentialRegistry credentialRegistry() {
        // PUBLIC TEST KEY ONLY, NEVER ship as a customer credential.
        byte[] testKey = HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
            + "101112131415161718191a1b1c1d1e1f");

        CredentialRecord one = new CredentialRecord(
            "merchant-a-k2",
            "cred-a-2",
            "service-merchant-a",
            "merchant-a",
            CredentialState.ACTIVE,
            Long.MAX_VALUE,
            testKey,
            Set.of("payments:create"));

        Map<String, CredentialRecord> data =
            Map.of(one.keyId(), one);
        return data::get;
    }

    @Bean
    ReplayNonceStore replayNonceStore() {
        ConcurrentHashMap<String, Long> used =
            new ConcurrentHashMap<>();
        return (nonceKey, expiresAt, now) -> {
            AtomicBoolean claimed = new AtomicBoolean(false);
            used.compute(nonceKey, (k, oldExpiry) -> {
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

**`@Profile("demo")` does not make test credentials safe by itself.** Never activate the `demo` profile in production; public key fixtures are trivial to forge if accidentally deployed. Exclude demo adapters entirely from production artifacts/modules.

### 12.2. What Production Adapters Need

**CredentialRegistry**:

- Globally unique key ID → immutable credential identity, principal, tenant, status, `secretRef`.
- Fetch secrets from Vault/KMS/secret manager using workload identity and least privilege.
- Cache with TTL/revocation invalidation; never try multiple old secrets on mismatch.
- When a key is `REVOKED`, reject immediately per consistency/fencing policy even if a cache still holds key bytes.
- Never log shared secrets or Vault API JSON containing keys.

**ReplayNonceStore**:

- A shared atomic store across all verifiers that may receive requests (e.g., Redis SET-if-absent with expiry, or a transactional SQL unique insert).
- Expiry `T+P+margin` with TTL > 0; never use an arbitrary `now+P`.
- If a claim times out with uncertain write outcome, **do not trigger business side effects**; valid retries use a fresh nonce and stable `Idempotency-Key`.
- Namespace by stable credential ID, not raw `keyId` or arbitrary tenant headers.
- Define failover/partition behavior; never silently fall back to local per-pod `ConcurrentHashMap`s.

**Clock**: synchronized server clocks in UTC epoch seconds; monitor skew. `Clock.systemUTC()` does not run NTP on its own.

## 13. Controller and Business Authorization Must Not Be Skipped

Illustrative endpoint:

```java
package com.example.hmac;

import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PaymentController {
    @PostMapping("/api/hmac/v1/payments")
    @PreAuthorize("hasAuthority('payments:create')")
    public ResponseEntity<Map<String, Object>> create(
            @AuthenticationPrincipal VerifiedHmacPrincipal principal,
            @RequestBody byte[] rawBody) {

        // Demo only: real business must also check order/payment
        // ownership and tenant permission before a transaction.
        if (!"merchant-a".equals(principal.tenantId())) {
            return ResponseEntity.status(403).build();
        }
        return ResponseEntity.status(201).body(
            Map.of("principal", principal.principalId(),
                   "bodyBytes", rawBody.length));
    }
}
```

This is **not** a complete payment implementation: it lacks idempotency persistence, amount validation, transactions/outbox, multi-tenant resource checks, and PSP integration. The controller's purpose is to demonstrate:

- `@AuthenticationPrincipal` injects **the authenticated principal**, rather than reading `X-Key-Id` directly.
- `@PreAuthorize` executes after the HMAC filter because `@EnableMethodSecurity` is enabled.
- `@RequestBody byte[]` still receives the signed raw bytes via the replay wrapper.
- Route and authority policies are still enforced; principals from other tenants can still be forbidden.
- In real applications, **resource-level authorization** and idempotency belong inside service/business transactions, never assuming `hasAuthority` alone suffices.

### Filter Accepts Only Identity Proof; Authorization Remains Separate

```mermaid
flowchart TD
    A["Request"] --> B["HMAC Filter: keyID + tag + timestamp + nonce"]
    B --> C{"HMAC verified?"}
    C -->|No| X["401/503, no controller"]
    C -->|Yes| D["Authenticated principal and authorities"]
    D --> E{"SecurityFilterChain hasAuthority payments:create?"}
    E -->|No| Y["403"]
    E -->|Yes| F{"Business resource belongs to allowed tenant?"}
    F -->|No| Z["403/404 masking, no side effect"]
    F -->|Yes| G["Atomic idempotency + payment transaction"]
```

## 14. CORS Preflight, Actuator, and Mixed-Mode Applications

### 14.1. When Browser-Origin Clients Exist

Browsers send an `OPTIONS` CORS preflight that may **carry no HMAC headers**. If the HMAC filter applies to `/api/hmac/**` for all methods, preflight gets rejected with 400 before CORS runs:

```text
OPTIONS /api/hmac/v1/payments
Access-Control-Request-Method: POST
Access-Control-Request-Headers: x-key-id,x-signature,...
Origin: https://console.example.test
```

Never "let all `OPTIONS` pass" indiscriminately. A browser application may require:

1. Dedicated CORS configuration with **exact allowed origins/methods/headers**.
2. Preflight handling **before the HMAC filter** per protocol requirements; CORS never creates an authenticated principal.
3. Real `POST` requests still requiring signatures, nonces, and authorization.
4. **Never embedding long-lived shared HMAC secrets in public browser JavaScript**; prefer a backend-for-frontend or an appropriate browser authentication mechanism.

Spring Security integrates with CORS when configured; test the actual ordering of the CORS filter and custom filter rather than setting a global wildcard CORS policy and calling it secure.

### 14.2. Health Endpoints

A health chain using `permitAll()` should expose only data **safe to be public**, such as readiness/liveness depending on deployment. Information-rich Spring Boot Actuator endpoints (`env`, `heapdump`, `beans`, custom admin routes) must never be opened broadly with a wide matcher.

### 14.3. Web Forms in the Same Application

If an application serves both a browser web UI (cookies/sessions/CSRF) and a B2B HMAC API:

- Two **separate** chains with non-overlapping matchers.
- Web chain keeps appropriate CSRF/session/form-login protection.
- HMAC chain stays stateless with header signatures and anti-replay.
- Deny-by-default fallback.
- Test that every request enters **its exact intended chain**, with no accidental fallback between authentication mechanisms.

### 14.4. Async Dispatches

`OncePerRequestFilter` has behavior tied to async/error dispatches; never assume it re-runs identically across all dispatchers. The demo body wrapper **does not support nonblocking reads** and clears context at the end of `doFilterInternal`. For `Callable`, `DeferredResult`, servlet async, WebFlux, or background jobs, design explicit security context propagation and body handling rather than carelessly copying `SecurityContextHolder` ThreadLocals onto worker pools and leaking identity.

---

## 15. MockMvc: Verifying the Whole Filter Chain, Not Just the HMAC Helper

`MockMvc` tests `FilterChainProxy`, custom filters, authentication providers, security context, authorization, and controllers. A test that only invokes `Mac.doFinal()` or `HmacVerifier.verify()` **does not prove** requests traverse the right chain.

### 15.1. Spring Boot Integration Tests

Example using JUnit 5, `spring-boot-starter-test`, and `spring-security-test`; the project must have `@SpringBootApplication` in the root package, the classes from sections 8–13, and the `demo` profile active **only in test environments**.

```java
package com.example.hmac;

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
@Import(HmacSecurityIntegrationTest.FixedClock.class)
class HmacSecurityIntegrationTest {
    private static final HexFormat HEX = HexFormat.of();
    private static final byte[] KEY = HEX.parseHex(
        "000102030405060708090a0b0c0d0e0f"
        + "101112131415161718191a1b1c1d1e1f");
    private static final String T = "1767225600";
    private static final String IDEM = "pay-order-42";

    @Autowired MockMvc mvc;

    @TestConfiguration
    static class FixedClock {
        @Bean @Primary
        Clock clockForTest() {
            return Clock.fixed(
                Instant.ofEpochSecond(1767225600L), ZoneOffset.UTC);
        }
    }

    private static String signature(String nonce, String json)
            throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(json.getBytes(StandardCharsets.UTF_8));

        String canonical = String.join("\n",
            "POST", "api.example.test",
            "/api/hmac/v1/payments",
            "currency=VND&orderId=42",
            "content-type:application/json",
            "idempotency-key:" + IDEM,
            "x-key-id:merchant-a-k2",
            "x-nonce:" + nonce,
            "x-timestamp:" + T,
            "content-type;idempotency-key;x-key-id;"
                + "x-nonce;x-timestamp",
            HEX.formatHex(digest));

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(KEY, "HmacSHA256"));
        byte[] tag = mac.doFinal(
            ("HMAC-SHA256/SPRING-HMAC-V1\n" + canonical)
                .getBytes(StandardCharsets.UTF_8));
        return "v1=" + Base64.getUrlEncoder()
            .withoutPadding().encodeToString(tag);
    }

    private MockHttpServletRequestBuilder signed(
            String nonce, String json, String signature) {
        return post("/api/hmac/v1/payments"
                    + "?currency=VND&orderId=42")
            .with(r -> {
                r.setServerName("api.example.test");
                return r;
            })
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", IDEM)
            .header("X-Key-Id", "merchant-a-k2")
            .header("X-Timestamp", T)
            .header("X-Nonce", nonce)
            .header("X-Signature", signature)
            .content(json);
    }

    @Test
    void validRequestReachesController() throws Exception {
        String body = "{\"amount\":100000,\"currency\":\"VND\"}";
        String nonce = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        mvc.perform(signed(nonce, body, signature(nonce, body)))
            .andExpect(status().isCreated());
    }

    @Test
    void sameAttemptIsReplay() throws Exception {
        String body = "{\"amount\":200000,\"currency\":\"VND\"}";
        String nonce = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        String tag = signature(nonce, body);
        mvc.perform(signed(nonce, body, tag))
            .andExpect(status().isCreated());
        mvc.perform(signed(nonce, body, tag))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void tamperedBodyRejected() throws Exception {
        String nonce = "cccccccccccccccccccccccccccccccc";
        mvc.perform(signed(nonce, "{\"amount\":900000}",
                signature(nonce, "{\"amount\":100000}")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(authorities = "payments:create")
    void mockUserCannotBypassHmac() throws Exception {
        mvc.perform(post("/api/hmac/v1/payments"
                    + "?currency=VND&orderId=42")
            .with(r -> {
                r.setServerName("api.example.test");
                return r;
            })
            .contentType(MediaType.APPLICATION_JSON)
            .content("{}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void duplicateSecurityHeaderRejected() throws Exception {
        String nonce = "dddddddddddddddddddddddddddddddd";
        mvc.perform(signed(nonce, "{}",
                signature(nonce, "{}"))
                .header("X-Key-Id", "merchant-b-k1"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void unexpectedAuthorityRejected() throws Exception {
        String nonce = "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee";
        mvc.perform(signed(nonce, "{}",
                signature(nonce, "{}"))
            .with(r -> {
                r.setServerName("untrusted.test");
                return r;
            }))
            .andExpect(status().isBadRequest());
    }

    @Test
    void fallbackDeniesUnknownEndpoint() throws Exception {
        mvc.perform(get("/admin/private-data"))
            .andExpect(status().is4xxClientError());
    }
}
```

**This is a conditional integration example**: it runs only when the project provides the corresponding beans/starters/controller and activates the `demo` profile **in tests**. Code alone does not prove a production deployment ran or passed. `Clock.fixed` keeps timestamps consistent across client signer and verifier fixtures; production uses synchronized system time.

### 15.2. Why the Test Below Is Insufficient

```text
signature = verifier.sign(request)
assert(verifier.verify(request, signature) == true)
```

If signer and verifier share the same canonicalization bug, both still pass. You need **independently computed golden vectors**, including test secret bytes, body hex, UTF-8 canonical bytes hex, HMAC tag hex, and Base64URL tag. More importantly, test real traffic through the gateway/HTTP transport to catch transformations that `MockMvc` does not fully replicate.

### 15.3. Uncomputed Golden Fixture Template

```yaml
contract: SPRING-HMAC-V1
keyId: merchant-a-k2
rawMethod: POST
authority: api.example.test
rawPath: /api/hmac/v1/payments
rawQuery: currency=VND&orderId=42
timestamp: "1767225600"
nonce: 87a3d56ea72d40af89f5b68cb3e831d4
idempotencyKey: pay-order-42
contentType: application/json
bodyUtf8: '{"amount":100000,"currency":"VND"}'
publicTestKeyHex: '<FIXTURE_32_BYTE_KEY>'
expectedBodySha256Hex: '<CALCULATE>'
expectedCanonicalUtf8Hex: '<CALCULATE>'
expectedStringToSignHex: '<CALCULATE>'
expectedFullHmacTagHex: '<CALCULATE>'
expectedSignature: '<CALCULATE_BASE64URL_NO_PADDING>'
```

`<...>` entries are **placeholders**, not a complete golden vector. Before shipping an SDK, compute them genuinely and cross-check with an independent implementation.

## 16. Gateway/Proxy: Spring Only Sees the Request After the Servlet Container

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Gateway/WAF
    participant S as Spring FilterChainProxy
    participant H as HMAC Provider
    participant N as Shared Nonce Store
    participant B as Controller + Business
    C->>G: Signed HTTP request
    G->>G: TLS, Host, duplicate header and framing checks
    G->>S: Forward exact signed target/headers/body
    S->>H: Selected HMAC SecurityFilterChain
    H->>H: Validate HMAC + timestamp
    H->>N: Atomic claim credentialId:nonce
    N-->>H: New
    H->>B: Verified principal + authorities
    B->>B: Tenant/resource authorization and idempotency
```

| Transformation Point | Risk | Mitigation |
| --- | --- | --- |
| External → internal `Host`/`:authority` | Signing authority differs in Spring | Verify at edge or forward original target via trusted metadata. |
| URL prefix rewrite, trailing slash | Canonical path mismatch | Lock down pre/post-rewrite rules and test. |
| Percent-encoding / duplicate query keys | Gateway and controller interpret request differently | Reject ambiguity or define exact canonicalization contract. |
| HTTP/2 lower-case header names | Field name casing differs normally | Normalize **names**, preserve signed values untouched. |
| Headers merged before Servlet API | Original occurrences lost for duplicate detection | Reject duplicate security headers at ingress. |
| Content-Type added after client signing | Signed metadata mismatch | Finalize request prior to signer. |
| Proxy decodes/re-serializes JSON body | SHA-256 digest differs | Verify exact forwarded representation; never drop body from signature. |
| Internet caller sends `X-Forwarded-Host`/`X-Original-URI` | Caller dictates signed target/trust context | Gateway strips/overwrites; accept only from trusted proxies. |
| Backend reached directly | Bypasses gateway verification | Network ACL/mTLS + backend verification or protected assertion. |
| Both gateway and service claim nonce | False replay on second step | Pick **one authoritative claim point**. |

**Note:** `getServerName()` in Servlets may come from the `Host` header or forwarded-header adaptation. Matching `api.example.test` in code is strictly **fixture policy**; protecting real hosts/targets requires validating proxy trust boundaries, SNI/`:authority`/Host, and forwarding metadata per architecture.

### Verify at Gateway or in Spring?

**Gateway verifies:** verifies requests at the edge, claims the nonce once, and forwards principal/tenant as an **internal authenticated assertion**, never trusting client-injected raw `X-Verified-Principal`. The backend continues with authorization/idempotency and must not be directly reachable from the Internet.

**Spring verifies:** the gateway preserves signed target/headers/body; the HMAC `SecurityFilterChain` verifies and claims the nonce itself. Never let the gateway claim a nonce and Spring claim it again for the same attempt, nor alter the body after verification before reaching the controller.

### HTTP/1.1 ↔ HTTP/2

HTTP/2 uses `:method`/`:path`/`:authority` pseudo-headers, whereas HTTP/1.1 uses a request-line and `Host` header. There is no need to sign raw wire framing, yet **the signed semantic components** must match the routing and business parsers. Passing `MockMvc` alone does not prove compatibility across both transports.

## 17. SecurityContext, Authorities, and Business Authorization

An authenticated `Authentication` might hold:

```text
principal = VerifiedHmacPrincipal(
  credentialId="cred-a-2",
  principalId="service-merchant-a",
  tenantId="merchant-a"
)
authorities = ["payments:create"]
```

**However:** authority `payments:create` is only a broad permission. If a request targets an order belonging to `merchant-b`, business logic must check resource ownership against the trusted tenant. Never trust caller-supplied `X-Tenant-Id` as tenant context unless bound into the signature/registry and authorized.

### Per-Request Lifecycle of `SecurityContextHolder`

```java
SecurityContext context =
    SecurityContextHolder.createEmptyContext();
context.setAuthentication(authenticated);
SecurityContextHolder.setContext(context);
try {
    chain.doFilter(requestWithCachedBody, response);
} finally {
    SecurityContextHolder.clearContext();
}
```

Never retain Request A's `Authentication` across Request B on a thread pool. `STATELESS` does not remove the responsibility to clear context when using custom filters. If a controller spawns async workers, use safe context propagation and review the separate trust boundary.

### CSRF and CORS

Disabling CSRF on the HMAC chain is reasonable **only** when credentials are HMAC headers not automatically sent by browser cookies/ambient authentication and endpoints target non-browser clients. A session/cookie web app, even if labeled "stateless," can remain vulnerable to CSRF. CORS preflight `OPTIONS` may omit HMAC; if browser-origin requests are required, place a properly scoped CORS filter ahead of HMAC per policy and **never** embed long-lived shared HMAC secrets in public JavaScript.

### Key Rotation and Revocation

- `merchant-a-k1`: `VERIFY_ONLY` during overlap, no longer the preferred signer.
- `merchant-a-k2`: `ACTIVE`, with a new secret and stable principal.
- Once k1 is `REVOKED`, HMACs under k1 must be rejected **even when the raw tag matches**.
- Verifiers caching across regions need revocation propagation/fencing and fail-closed policies; a `SecurityFilterChain` does not solve distributed consistency on its own.

### Replay vs. Idempotency

A valid POST retry must mint a **new timestamp/nonce/signature** while **keeping `Idempotency-Key`** for the same business intent. The idempotency store should be scoped by `principal + tenant + operation + key` with atomic reservation/reconciliation, never keyed solely by HMAC key ID or nonce.

## 18. Error Codes and Observability Table

| Code | Outcome | Example |
| --- | --- | --- |
| `400` | Malformed request | Duplicate signed headers, query violates fixture, invalid timestamp grammar. |
| `401` | Unauthenticated | Missing credentials, revoked key, HMAC mismatch, stale/replay. |
| `403` | Authenticated but forbidden | Missing authority, tenant/resource does not belong to principal. |
| `413` | Payload too large | Raw body exceeds 64KiB. |
| `503` | Verification unavailable | Credential registry/Vault/replay store/crypto provider error. |

**`ExceptionTranslationFilter`** translates authentication/authorization exceptions thrown downstream of it. If a custom authentication filter sits ahead of it, exceptions thrown directly by that filter are not automatically caught by `exceptionHandling`. The sample code catches errors before invoking downstream, while access denials from authorization rules go to `AccessDeniedHandler`.

### Safe Logging

Do log: correlation ID, method/route template, selected chain, outcome category, masked credential ID if needed, authn/nonce latency, epoch/revision, response status, business operation ID.

Never log: raw HMAC secrets, Base64/hex secrets, Vault tokens, expected signature bytes, full sensitive request bodies, complete signature headers, or full authentication tokens in exceptions/debug output.

**Do not turn client errors into an oracle:** avoid disclosing "this key ID exists but is revoked," when a nonce was used, or which part of the signature failed. Internally, emit categorized metrics for debugging.

---

## 19. SecurityFilterChain and HMAC Test Matrix (75 Scenarios)

To ensure **`SecurityFilterChain` actually enforces the contract**, test Spring wiring, Servlet lifecycle, HMAC bytes, replay store, secret manager, and proxy behavior—not just the return value of a crypto helper.

| # | Test Case | Expected Outcome |
| --- | --- | --- |
| 1 | `POST /api/hmac/v1/payments` with valid HMAC/tag, fresh nonce. | HMAC filter passes, sufficient authority, controller receives body. |
| 2 | Same request without `X-Key-Id`. | 401, controller not called. |
| 3 | Missing `X-Signature`. | 401, controller not called. |
| 4 | `@WithMockUser` without HMAC. | No bypass; HMAC filter rejects. |
| 5 | `Authorization: Bearer` without HMAC headers. | No bypass of HMAC-only chain. |
| 6 | `Authorization: Basic` without HMAC. | No bypass; Basic disabled on chain. |
| 7 | Valid UTF-8 body, amount modified after signing. | Signature mismatch, 401. |
| 8 | Trailing LF appended to body after signing. | Different SHA-256, signature mismatch. |
| 9 | JSON field order/whitespace changed after signing. | Raw-body hash differs per contract. |
| 10 | Body BOM/content encoding changed after signing. | Reject/mismatch; never silently normalize. |
| 11 | Body > 64KiB with accurate Content-Length. | 413 prior to business execution. |
| 12 | Body > 64KiB with missing/lying Content-Length. | Bounded read detects, 413. |
| 13 | Duplicate `X-Key-Id` headers with different case. | Reject before coalescing. |
| 14 | Duplicate `X-Signature`. | Reject; never pick first/last. |
| 15 | Duplicate `X-Timestamp`. | Reject; never pick first/last. |
| 16 | Duplicate `X-Nonce`. | Reject; never pick first/last. |
| 17 | Duplicate `Idempotency-Key`. | Reject. |
| 18 | Duplicate `Content-Type`. | Reject per single-value contract. |
| 19 | Header value contains CRLF/tab/control chars. | Reject at edge/Servlet adapter; no header injection. |
| 20 | Standard Base64 signature using `+`/`/`. | Reject Base64URL grammar. |
| 21 | Signature with `=` padding. | Reject unpadded grammar. |
| 22 | Signature length != 43 chars after prefix. | Reject malformed. |
| 23 | Signature noncanonical pad bits decoding to same bytes. | Re-encode mismatch, reject. |
| 24 | Raw HMAC tag differs by one byte. | Constant-time byte comparison rejects. |
| 25 | Signed with K1 secret while claiming keyId K2. | Reject; never try other keys. |
| 26 | Unknown key ID. | Reject authentication; never leak existence. |
| 27 | `PREPARED` credential with valid HMAC. | Reject per lifecycle. |
| 28 | `VERIFY_ONLY` credential before deadline, valid HMAC. | Verify per overlap policy. |
| 29 | `VERIFY_ONLY` past deadline. | Reject even if raw tag matches. |
| 30 | `REVOKED` credential with secret still in cache/Vault. | Reject per status. |
| 31 | Key registry returns wrong-length secret. | Verification unavailable, fail closed. |
| 32 | Key registry timeout/permission denied. | 503; never fall back to old key or allow. |
| 33 | Secret rotation k1→k2 for same principal. | Keys/authorities accurate, idempotency scope does not reset. |
| 34 | Gateway changes HTTP method after signing. | Reject method/HMAC. |
| 35 | Gateway alters path after signing. | Reject/mismatch; do not route elsewhere. |
| 36 | Gateway changes raw query order or encoding. | Reject/mismatch per contract. |
| 37 | Proxy changes Host/`:authority`. | Never silently accept different authority. |
| 38 | Header name `X-Nonce` lowercased to `x-nonce` (single field). | HTTP case-insensitive; semantics preserved. |
| 39 | Proxy changes signed header value casing. | Reject if value violates contract. |
| 40 | Proxy re-serializes JSON body. | Body hash mismatch. |
| 41 | HTTP/1.1 ↔ HTTP/2 through gateway. | Signed semantic components unchanged. |
| 42 | Gateway coalesces duplicate signature headers. | Ingress rejects before losing occurrences. |
| 43 | Redirect to another origin reusing signature. | Never forward old credential; verify authority/policy. |
| 44 | GET request on HMAC endpoint. | Never reaches business POST; rejected/denied. |
| 45 | `/api/hmac/v1/payments/` with trailing slash. | Does not slip into route/canonical fixture. |
| 46 | Route `/api/hmac/internal` without authorization rule. | HMAC chain `denyAll`; forbidden. |
| 47 | Route outside `/api/hmac/**` and health. | Fallback deny chain. |
| 48 | Catch-all chain placed `@Order(1)` ahead of HMAC. | Test fails and detects HMAC filter never ran. |
| 49 | `securityMatcher` protects too narrow a path. | Regression test detects route bypass. |
| 50 | `permitAll` in chain while HMAC filter inspects headers. | Never confuse authorization rules with filter bypass. |
| 51 | Custom filter both `@Component` and in `HttpSecurity`. | Detect double invocation; remove container registration. |
| 52 | Attempt 1 valid HMAC, Attempt 2 replays exact nonce. | 401 / no second business side effect. |
| 53 | Two requests with same nonce hit two JVM nodes. | One authoritative atomic claim, one rejected. |
| 54 | Replay store timeout. | 503 / fail closed. |
| 55 | Nonce TTL computed as `now+P` for early request. | Test catches reopened replay window. |
| 56 | Timestamp in epoch milliseconds instead of seconds. | Reject grammar/freshness. |
| 57 | Timestamp older than past window. | Reject stale. |
| 58 | Timestamp further ahead than future window. | Reject future. |
| 59 | Timestamp/nonce altered without re-signing. | HMAC mismatch. |
| 60 | Valid HMAC, principal lacks `payments:create`. | 403; no controller side effects. |
| 61 | Valid HMAC and authority, resource belongs to Tenant B. | Resource authorization denies. |
| 62 | Client sends `X-Tenant-Id=B` to override Principal A. | Never trust raw header as verified tenant context. |
| 63 | Request ends, thread pool reuses thread for next request. | No leftover `SecurityContext`. |
| 64 | Async dispatch/coroutine uses context outside request. | Test explicit propagation/cleanup; no leaks. |
| 65 | Controller `@RequestBody` reads body after filter read it. | Exact same signed bytes, non-empty. |
| 66 | Another Servlet filter consumes body before HMAC. | Regression test catches; fix filter order/body wrapper. |
| 67 | Browser preflight `OPTIONS` without HMAC. | Proper CORS policy or intentional rejection; never opens POST. |
| 68 | Separate web login/session chain keeps CSRF enabled. | Not disabled by HMAC chain config. |
| 69 | `STATELESS` yet replay/idempotency stores remain active. | Do not mistake for business statelessness. |
| 70 | POST retry with new nonce, same Idempotency-Key/body. | Single payment/business outcome, no duplicate. |
| 71 | Retry with same Idempotency-Key but different body. | 409 conflict / fingerprint policy. |
| 72 | Business idempotency store unavailable. | Do not execute uncontrolled side effects. |
| 73 | Gateway verifies nonce and service claims it again. | Detect double claim; pick one authoritative point. |
| 74 | Control plane revokes key while request is in flight. | Enforce admission fencing policy / consistency SLA. |
| 75 | Spring Security / Servlet container upgrade. | Matchers, filter order, body, and security context tests still pass. |

### Test Assertions More Important Than HTTP Status

- HMAC-invalid, revoked, stale, replay, and missing-authority requests **never create payments/events**.
- A successful request uses principal/tenant/authorities from the credential registry, never raw headers.
- No request sits outside all chains unless explicitly designed.
- `SecurityContextHolder` is clean after success, rejection, and exceptions.
- The body processed by the controller is **the exact bytes** used to compute the signature.
- Atomic replay store operates across **all verifier nodes**, not just inside one JVM.
- Credential/key rotations never invalidate business idempotency history.
- Gateway and Servlet parsers observe the same signed target, with no first/last duplicate ambiguity.

## 20. Troubleshooting When an HMAC API Returns 401 or Is Bypassed

### 20.1. Layer-by-Layer Diagnostic Workflow

```text
01. Does the request match the right SecurityFilterChain?
02. Is the HMAC chain's @Order swallowed by a catch-all chain?
03. Is the filter added via addFilterBefore at the right position?
04. Is the filter double-registered by @Component / FilterRegistrationBean?
05. Is there exactly one X-Key-Id, X-Signature, timestamp/nonce/idem field?
06. Did a gateway rewrite HttpServletRequest Host/path/query?
07. Are the body bytes sent by signer and received by verifier truly identical?
08. Did the HTTP client/serializer alter Content-Type after signing?
09. Does Key ID registry point to the right key/tenant/state and environment?
10. Is the secret raw bytes or undecoded Base64 text?
11. Is the full 32-byte tag exact 43-char unpadded Base64URL?
12. Do canonical lines, UTF-8, LF, and body SHA-256 match fixtures?
13. Are timestamp epoch seconds, server clock skew, and replay TTL right?
14. Was the nonce claimed twice by double filter / gateway+service?
15. Is the credential revoked or past VERIFY_ONLY deadline?
16. Are Registry/Vault/replay store suffering timeouts/permissions/stale caches?
17. Does AuthenticationManager use the right provider and supports(token)?
18. Does SecurityContext contain authenticated principal/authorities on that request?
19. Do AccessDenied/EntryPoint distinguish 401, 403, and 503?
20. Are Controller/@PreAuthorize/tenant owner/idempotency denying post-HMAC?
21. Do route fallbacks / actuator / web chains accidentally permitAll?
22. Are Servlet async / ThreadLocal / request caches causing context reuse?
```

### 20.2. Symptom Table

| Symptom | Suspect | How to Check |
| --- | --- | --- |
| HMAC filter does not run. | `securityMatcher`, `@Order`, or chain fallback. | DEBUG/TRACE `FilterChainProxy` and MockMvc matching. |
| HMAC filter runs twice. | Boot auto-registers filter in container plus `addFilterBefore`. | Inspect filter registrations; remove double registration. |
| Controller receives empty body. | Filter read `ServletInputStream` before MVC, non-replayable wrapper. | Compare raw-body digest and `@RequestBody` length. |
| 401 spikes after gateway change. | Host/path/query/header/body transformations. | Compare golden signing bytes pre/post-gateway. |
| 401 on only one pod. | Divergent credential cache/registry revision or clock skew. | Compare key status/version and server time. |
| 403 despite valid HMAC. | Missing authority or resource ownership. | Inspect Spring Security `Authentication` & business policy. |
| Immediate 503 during Vault outage. | No valid cached policy allowed. | Check fail closed, retry/backoff, and Vault re-auth. |
| 403/401 on `OPTIONS`. | Preflight hits HMAC filter before CORS. | Configure exact CORS origins/methods ahead of HMAC. |
| POST retry creates two payments. | Broken idempotency scope/atomic reservation. | Check principal/tenant/operation/key + business fingerprint. |
| Nonce replays slip through on cluster. | Per-pod map or weak store consistency. | Concurrent tests across multiple instances/failover. |
| Set `STATELESS` yet `JSESSIONID` still appears. | Another filter/controller/library creates sessions. | Inspect runtime session behavior rather than inferring from enum. |
| `@WithMockUser` passes without signature. | Test bypasses HMAC chain or filter is bypassed. | Full `MockMvc` security chain; no false unit mocks. |

**Never fix bugs by disabling nonces, removing body/path from signing, using default secrets, or changing `denyAll` to `permitAll`.** Pinpoint the exact matcher, filter, byte input, and root cause.

## 21. Production Deployment Checklist

### Spring Security Configuration

- [ ] Use `@Bean SecurityFilterChain` and lambda DSL matching your Spring Security version.
- [ ] `@Order` and `securityMatcher` of the HMAC API are not shadowed by a catch-all chain.
- [ ] Deny-by-default fallback exists for unpermitted routes.
- [ ] `requestMatchers` grants accurate authorities rather than `authenticated()` alone when actions need higher privileges.
- [ ] HMAC filter is added to the chain **once**, never auto-registered a second time by Boot at container level.
- [ ] Authentication runs before authorization; exception handling matches filter position.
- [ ] Fresh `SecurityContext` is created after verified HMAC and cleared per request.
- [ ] Never retain shared secrets in `Authentication`/sessions/logs.
- [ ] `STATELESS`, request cache, formLogin/basic/CSRF/CORS are scoped per security chain, never blindly global.
- [ ] Controller/method security/business layer enforces tenant/resource ownership independently.

### HMAC/Security Contract

- [ ] Public contract specifies canonical method/authority/path/query/headers/body bytes, LF, encoding, and version.
- [ ] Key ID maps uniquely to one credential; secret bytes come from trusted registry/secret manager.
- [ ] Sig tag is full 32-byte HMAC-SHA256, 43-char unpadded Base64URL, strict decode/re-encode, and raw byte comparison.
- [ ] Signed timestamp, epoch seconds, clock skew window, and 128-bit CSPRNG nonce have explicit policies.
- [ ] Shared atomic nonce store uses expiry covering `T+P+margin`; no per-pod local maps.
- [ ] Credential rotation, verify-only deadlines, emergency revocation, and cache invalidation have clear SLAs.
- [ ] No replay/credential dependency failure leads to authentication bypass.
- [ ] `Idempotency-Key` is also signed; POST retries keep the key/business intent and generate a fresh nonce/tag.
- [ ] Reject malformed and duplicate signed headers prior to proxy/container coalescing if needed.
- [ ] Never log keys, raw secrets, expected tags, or sensitive bodies.

### Integration and Operations

- [ ] MockMvc tests cover valid, invalid, revoked, stale, replay, bad-authority, no-signature, and duplicate cases.
- [ ] Tests prove `@RequestBody` reads the exact signed raw bytes.
- [ ] Test actual gateway HTTP/1.1 + HTTP/2, Host/URI rewrites, redirects, and body transforms.
- [ ] Test load/clock skew, cross-instance nonce concurrency, and failover.
- [ ] Test Spring Security version upgrades for filter order/matchers/exception mapping.
- [ ] Rate limits on unauthenticated traffic ahead of lookup/replay; separate metrics for authn/authz/replay.
- [ ] Operational runbooks exist for Vault outages, key leak/revocation, and unknown key IDs.
- [ ] Audit selected chain, principal/revision, authorized action, and request ID without leaking secrets.
- [ ] Backend enforces mTLS/network constraints if security is delegated to the gateway.

## 22. Hands-On Exercises

### Exercise A — Sketch the Filter Chain

Given three `SecurityFilterChain`s: HMAC API `@Order(1)`, health `@Order(2)`, fallback `@Order(99)`, trace `POST /api/hmac/v1/payments`, `GET /actuator/health`, and `GET /admin`.

**Pass criteria:** Strictly **one chain** is selected via first-match and every request has an explicit outcome.

### Exercise B — Find the `securityMatcher` Bug

Fix a catch-all `@Order(1) .anyRequest().permitAll()` configuration that prevents an `@Order(2)` HMAC chain from running. Write a negative MockMvc test proving requests without HMAC cannot reach the controller.

**Pass criteria:** HMAC chain runs on the exact prefix and fallback deny leaves no unguarded routes.

### Exercise C — Body Replay

Build an HMAC filter reading raw body bytes followed by a `@RequestBody byte[]` controller. Test bodies with Unicode, whitespace, newlines, and >64KiB.

**Pass criteria:** Controller receives only exact signed raw bytes, oversized payloads get 413, and `ContentCachingRequestWrapper` is not misused.

### Exercise D — AuthenticationProvider and Authorities

Implement a test `CredentialRegistry` with two principals: A has `payments:create`, B has only `payments:read`. Validly sign requests for both.

**Pass criteria:** B's HMAC succeeds yet Spring authorization returns 403 for create; principals never come from raw headers.

### Exercise E — Distributed Nonce Store

Replace `LocalReplayStore` with Redis/SQL supporting atomic insert-if-absent and expiry. Send two copies of a signed request to two pods concurrently.

**Pass criteria:** One claim succeeds, one rejects as replay, independent of node/process.

### Exercise F — Proxy Rewrite

Route the API through a gateway changing `Host`, path prefix, and Content-Type. Capture and compare canonical request hex on client and verifier using non-sensitive fixtures.

**Pass criteria:** Never relax the signing contract; fix the trust boundary or preserve signed components.

### Exercise G — Credential Rotation

Set k1 to `VERIFY_ONLY`, k2 to `ACTIVE`, then `REVOKED` k1. Test k1 requests before/after deadline and retry POST using k2 with the old idempotency key.

**Pass criteria:** k1 is rejected after revocation; k2 succeeds; no business duplicate created.

### Exercise H — Mixed-Application CSRF

Design an app with both cookie-session web forms and a B2B HMAC API. Configure separate chains and test web `POST` without CSRF token, HMAC POST with signature headers, and browser `OPTIONS` preflight.

**Pass criteria:** Web session endpoints do not lose CSRF protection due to HMAC chain configuration; API allows requests only per explicit policy.

## 23. Self-Check Questions

**Q1.** How do `SecurityFilterChain` and `FilterChainProxy` differ?

*Answer:* `SecurityFilterChain` holds a matcher and its list of filters; `FilterChainProxy` selects **the first chain** matching the request and dispatches invocation.

**Q2.** Do `http.securityMatcher` and `authorizeHttpRequests.requestMatchers` mean the same thing?

*Answer:* No. `securityMatcher` decides which chain applies; `requestMatchers` sets authorization rules inside the already-selected chain.

**Q3.** Why is a fallback `denyAll` chain needed?

*Answer:* So URLs matching neither the HMAC nor health chain do not accidentally sit outside Spring Security protection.

**Q4.** Does adding `.anyRequest().authenticated()` create HMAC verification by itself?

*Answer:* No. You need a custom authentication filter/provider/verifier that sets an authenticated principal before authorization.

**Q5.** Why shouldn't an HMAC Filter use `@Component` together with `addFilterBefore`?

*Answer:* Boot may auto-register it with the Servlet container and Spring Security adds it again, causing double invocation or wrong ordering.

**Q6.** Should a custom HMAC authentication filter run before or after `AuthorizationFilter`?

*Answer:* Before; authorization needs the trusted `Authentication` produced by HMAC verification.

**Q7.** Can an `AuthenticationManager` use multiple `AuthenticationProvider`s?

*Answer:* Yes, `ProviderManager` selects compatible providers. However, an HMAC-only endpoint must never fall back to weaker mechanisms outside the contract.

**Q8.** Why create a fresh `SecurityContext`?

*Answer:* To avoid mutating a potentially shared/reused context, keep the principal scoped to the right request, and clear it afterward.

**Q9.** Does `SessionCreationPolicy.STATELESS` eliminate the replay database?

*Answer:* No. It governs HTTP session/security context persistence; nonce replay and idempotency still require server-side state.

**Q10.** Does `STATELESS` mean CSRF can be disabled on all endpoints?

*Answer:* No. Browser requests sending ambient cookie/Basic credentials still carry CSRF risk; disable CSRF only on APIs not relying on browser credentials per the threat model.

**Q11.** Why must the HMAC body be read before the controller while still allowing the controller to read it?

*Answer:* The verifier must hash raw body bytes; if the filter drains the input stream without replay support, `@RequestBody` sees an empty body. A proper wrapper is required.

**Q12.** Does `ContentCachingRequestWrapper` always replay the body after a filter reads it?

*Answer:* Not automatically; it caches bytes as read but does not guarantee downstream input stream reset/replay. Design an appropriate wrapper.

**Q13.** Why is `MessageDigest.isEqual` used?

*Answer:* To compare HMAC tags as raw bytes with crypto-appropriate comparison, avoiding mistakes like comparing signed Base64 strings without strict decoding/canonicalization.

**Q14.** Can a Key ID turn directly into a principal?

*Answer:* No. Caller-provided Key ID only selects a record; after HMAC and credential state checks pass, the registry supplies the trusted principal/tenant.

**Q15.** Why must the nonce be claimed after HMAC and freshness?

*Answer:* Requests with invalid signatures must not consume nonces, nor should stale timestamps proceed. Replay state applies only to attempts verified valid per policy.

**Q16.** Can two pods with local `ConcurrentHashMap`s prevent cluster-wide replay?

*Answer:* No. A shared atomic claim store/consistency across nodes is required.

**Q17.** What does a valid HMAC lacking the `payments:create` authority receive?

*Answer:* Authorization denial (typically 403), rather than needing another signature to bypass permissions.

**Q18.** Why shouldn't a security filter catch all exceptions from `chain.doFilter` and return 401?

*Answer:* It can swallow/misclassify authorization or controller exceptions, turning business errors into authentication failures. Catch authn errors in the filter's own verification step and let downstream exception handling handle the rest.

**Q19.** Does `@WithMockUser` prove HMAC integration works?

*Answer:* No. It sets a pre-populated authentication in the test context; you must test that requests missing HMAC are still rejected by the custom filter on the HMAC-only chain.

**Q20.** When a gateway changes path/Host/body after signing, is it right to fix by dropping those fields from the signature?

*Answer:* No. Fix the gateway/adapter/canonicalization trust boundary while continuing to protect all integrity-sensitive fields.

**Q21.** Do `WWW-Authenticate` and `401` apply identically to all custom `X-Signature` schemes?

*Answer:* Not by default. `WWW-Authenticate` is an HTTP authentication framework challenge; custom X-header APIs must define their response contract if not implementing a standard auth scheme.

**Q22.** If key k1 is `REVOKED` while its secret remains cached, may the verifier accept it?

*Answer:* No. Credential state/revocation policy is always a mandatory condition independent of HMAC math.

**Q23.** When retrying a POST with k2 after initially sending with k1, which values are kept and which change?

*Answer:* Keep `Idempotency-Key`/body business intent, change timestamp/nonce, and recompute the tag with k2's exact secret; authorization still checks current rights.

**Q24.** If the credential/replay store is unavailable, should an authenticated principal be returned from an expired cache?

*Answer:* No. Fail closed; caches may be used only while satisfying hard-expiry/revocation consistency policies.

---

## References

- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, `SecurityFilterChain`, filter ordering, `addFilterBefore`, duplicate container registration.
- [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): multiple `HttpSecurity` chains, `securityMatcher` vs `requestMatchers`, first-match.
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication`, `AuthenticationManager`, providers, and `SecurityContextHolder`.
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): `STATELESS` and how persistence/security context behave.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF evaluation criteria, browser vs. non-browser apps.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request authorization rules.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc and Spring Security integration tests.
- [Spring Security — ProviderManager API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/ProviderManager.html): provider selection, credential erasure.
- [Spring Framework — OncePerRequestFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): invocation and async/error dispatches.
- [Spring Framework — ContentCachingRequestWrapper Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/ContentCachingRequestWrapper.html): caching read bytes, not a replayable stream by default.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, fields, authentication, and authorization.
- [RFC 3986 — URI](https://www.rfc-editor.org/rfc/rfc3986): authority/path/query and percent-encoding.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication code.
- [RFC 4231 — HMAC-SHA2 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): HMAC-SHA256 known-answer fixtures.
- [RFC 4648 — Base64/Base64URL](https://www.rfc-editor.org/rfc/rfc4648): encoding and canonical signature forms.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): HTTP signing standard **distinct from** the custom `SPRING-HMAC-V1` in this lesson.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, authorization, and API protection.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and resource-level authorization.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 via JCA.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 body bytes and comparing HMAC tags.
- [Oracle Java SE 17 — `Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): strict Base64URL encoding/decoding.

**Remember:** `SecurityFilterChain` is **the integration point for HTTP HMAC inside Spring Security**, not the HMAC algorithm itself. Use `FilterChainProxy`/`@Order`/`securityMatcher` to pick the right chain; place the HMAC filter before authorization; never double-register the filter; sign **exact method/authority/path/query/headers/raw body**; set trusted principal/authorities in `SecurityContext` only after HMAC, timestamp, and nonce all pass. `STATELESS` does not eliminate replay/idempotency state, `authenticated()` does not replace resource authorization, and `MockMvc` does not replace gateway end-to-end tests. When keys are revoked or registry/replay stores fail, **fail closed**. Never fix signing issues by opening `permitAll`, dropping the body from HMAC, or disabling anti-replay.
