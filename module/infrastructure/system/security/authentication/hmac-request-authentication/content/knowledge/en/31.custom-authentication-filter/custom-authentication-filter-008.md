# Ensuring Filter Order for a Custom HMAC Authentication Filter

## 1. Context and Objectives

In the **Custom authentication filter** chapter, the **Ensuring filter order** lesson focuses on positioning a custom-written authentication filter in Spring Security so that HTTP requests are verified in the proper sequence, errors are translated into appropriate responses, and authorization rules run only after the server has established the client's identity.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication using HMAC with a **shared secret** and a **canonical request** composed of HTTP method, URI, headers, and/or body per the signing contract. In this flow, the server must verify the signature, enforce timestamp/nonce anti-replay checks, manage key rotation, account for proxy/gateway modifications, and separate **authentication** from **authorization**.

After this lesson, learners will be able to:

- Distinguish three commonly confused ordering layers: Servlet filter order, `SecurityFilterChain` selection order, and security filter order **inside** a chain.
- Choose the right position for `HmacAuthenticationFilter`, explain why `ExceptionTranslationFilter` must wrap filters throwing `AuthenticationException`, and explain why `AuthorizationFilter` must run after authentication.
- Use `addFilterBefore`, `addFilterAfter`, `addFilterAt`, and `@Order` for their intended purposes.
- Prevent a custom filter from being registered twice across the Servlet container and Spring Security.
- Verify the actual order using tests, logs, and scenarios involving bad signatures, replays, missing authorities, multiple chains, and reverse proxies.

**Technical scope:** examples use Spring Security on **Servlet/Spring MVC**, following the common Spring Security 6 DSL with `SecurityFilterChain` beans. In WebFlux/reactive security, filter mechanics and configuration APIs differ; do not copy Servlet examples verbatim.

## 2. Why Does Filter Order Directly Affect Security?

Suppose the system receives `POST /integration/hmac/orders`. The client sends `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, and the order body. The server uses signed metadata to reconstruct the canonical request, look up the matching shared secret, compute the HMAC, check the nonce, and build an `Authentication` representing the verified client.

If the ordering is wrong, the following bugs can happen:

| Wrong Order or Placement | Consequence |
| --- | --- |
| `AuthorizationFilter` runs before the HMAC filter | Request lacks verified principal/authorities; wrongly rejected, or falls under an unintended policy. |
| HMAC filter throws `AuthenticationException` while sitting **before** `ExceptionTranslationFilter` | Exception translation does not wrap this error; may turn into a 500 response or inconsistent error handling. |
| Servlet container auto-registers the HMAC filter outside Spring Security | Filter may run ahead of the Spring Security chain without proper security context and error handling. |
| Another chain matches `/integration/hmac/**` earlier than the HMAC chain | The intended chain's HMAC filter may never be invoked; endpoint becomes protected by the wrong chain. |
| HMAC filter runs ahead of needed body processing and exhausts the input stream | Downstream filters or controller cannot re-read the body; signature/business body mismatch. |
| Another authentication mechanism overwrites the security context after HMAC | The principal seen downstream may differ from the HMAC-verified client. |

Security must be verified along the **actual request path**, not merely by inspecting filter class names or a single annotation.

## 3. Three Ordering Layers to Distinguish

### 3.1. Servlet Container Filter Order

The Servlet container invokes `Filter` instances registered at the web layer. Spring Security typically participates through a `DelegatingFilterProxy` pointing to the `springSecurityFilterChain` bean (in practice usually `FilterChainProxy`).

If you put `@Component` on a class that `implements Filter` or `extends OncePerRequestFilter`, Spring Boot may register it as a **standalone Servlet filter**. It can then execute outside `SecurityFilterChain`, even if you also added it with `http.addFilterBefore(...)`.

> `@Order` on a Servlet filter/`FilterRegistrationBean` controls the registration order of **Servlet filters**, and does not replace filter ordering inside `HttpSecurity`.

### 3.2. `SecurityFilterChain` Selection Order

`FilterChainProxy` iterates through `SecurityFilterChain` beans in priority order and picks the **first matching** chain for the request. `securityMatcher(...)` defines which requests belong to a chain; `@Order(1)`, `@Order(2)` on chain beans define priority among chains.

For example:

- A chain with `@Order(1)` and `securityMatcher("/integration/hmac/**")` is selected for HMAC endpoints.
- A chain with `@Order(2)` and a default matcher handles remaining requests.

If a higher-priority chain has `securityMatcher("/**")`, it matches the HMAC API too and can prevent the downstream HMAC chain from **ever being selected**.

**Note:** `requestMatchers(...)` inside `authorizeHttpRequests(...)` only selects **authorization rules** after a chain has been chosen; it does not add new filters or route the request to another chain.

### 3.3. Order of Filters Inside a `SecurityFilterChain`

Security filters execute in an internal order defined by Spring Security. Key filters relevant to this lesson include:

| Filter | Relevant Role |
| --- | --- |
| `SecurityContextHolderFilter` | Prepares the request's security context and cleans up per processing lifecycle. |
| Enabled authentication filters, e.g. Basic/Bearer | May establish a principal under another scheme; design clearly if a chain supports multiple schemes simultaneously. |
| `AnonymousAuthenticationFilter` | Supplies an anonymous authentication when no real authentication is present. |
| `ExceptionTranslationFilter` | Catches `AuthenticationException` and `AccessDeniedException` from downstream parts of the chain and delegates to entry point/handlers. |
| **`HmacAuthenticationFilter` (custom)** | Verifies HMAC, freshness, nonce, and key; builds an authenticated `Authentication`. |
| `AuthorizationFilter` | Checks principal/authorities against configured access rules. |

A **sensible target design** for an HMAC-only API is:

```text
... SecurityContextHolderFilter
            |
... AnonymousAuthenticationFilter
            |
    ExceptionTranslationFilter
            |
    HmacAuthenticationFilter       <-- Custom filter
            |
       AuthorizationFilter
            |
    DispatcherServlet / Controller
```

This is a simplified diagram, not an exhaustive list of every default filter. Individual chains may also include CORS, CSRF, headers, session, logout, or other business filters. Inspect the actual order from the **running** chain.

## 4. Choosing the HMAC Filter Position and Understanding Error Boundaries

`ExceptionTranslationFilter` works as a wrapper: it calls `filterChain.doFilter(...)` for **downstream** filters and catches matching security exceptions thrown during that execution. Therefore, when an HMAC verifier may throw `BadCredentialsException` or `AuthenticationException`, arrange:

```text
ExceptionTranslationFilter  <  HmacAuthenticationFilter  <  AuthorizationFilter
```

Here `<` means **runs before**, not an API operator.

Success and failure flows:

```mermaid
flowchart TD
    R["POST /integration/hmac/orders"] --> S["FilterChainProxy selects first matching chain"]
    S --> C["SecurityContextHolderFilter and preceding filters"]
    C --> E["ExceptionTranslationFilter wraps downstream execution"]
    E --> H["HmacAuthenticationFilter"]
    H --> V{"HMAC + timestamp + nonce + key valid?"}
    V -->|No| X["AuthenticationException"]
    X --> EP["AuthenticationEntryPoint: 401"]
    V -->|Yes| CTX["Set authenticated Authentication in SecurityContext"]
    CTX --> A["AuthorizationFilter"]
    A --> P{"Sufficient authority for endpoint?"}
    P -->|No| D["AccessDeniedException"]
    D --> AH["AccessDeniedHandler: 403"]
    P -->|Yes| B["Controller processes business logic"]
```

Both error branches in the diagram are routed by `ExceptionTranslationFilter` to their corresponding handlers. On an unauthenticated/anonymous request denied access, Spring Security typically invokes `AuthenticationEntryPoint`; the `401`/`403` table below assumes an already-authenticated HMAC principal when evaluating missing-authority errors.

| Request State | Detection Point | Expected Result |
| --- | --- | --- |
| Missing signature, bad signature, expired timestamp, replayed nonce | HMAC filter/verifier | `401 Unauthorized` |
| Valid signature, client lacks `orders:write` authority | AuthorizationFilter | `403 Forbidden` |
| Valid signature, client has `orders:write` | Controller | Business response, e.g. `201 Created` |
| Body exceeds advertised limit | Body limit layer | `413 Content Too Large` |
| Anti-replay store outage | HMAC verifier / infrastructure layer | Fail closed; may use `503 Service Unavailable` per API error policy |

Note two independent concerns:

1. **HMAC success** only proves the sender holds the shared secret and the request was not altered within signed fields; authentication must still bind the right credential/client and prevent replay.
2. **Authorization** reads the server-trusted principal and authorities; the client must never dictate authorities via an unverified header.

## 5. Configuring `SecurityFilterChain` with Controlled Ordering

The code below illustrates a dedicated chain for an HMAC API. `HmacVerifier` and `HmacAuthenticationFilter` are implemented by the application. There is no built-in HMAC filter enabled by a single Spring Security configuration line.

```java
@Configuration
@EnableWebSecurity
public class HmacSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain hmacChain(
            HttpSecurity http,
            HmacVerifier verifier) throws Exception {

        http
            // Select dedicated chain for HMAC API.
            .securityMatcher("/integration/hmac/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Use only for machine-to-machine APIs not relying on
            // browser cookies/sessions to authenticate actions.
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((request, response, error) ->
                    response.sendError(
                        HttpServletResponse.SC_UNAUTHORIZED))
                .accessDeniedHandler((request, response, error) ->
                    response.sendError(
                        HttpServletResponse.SC_FORBIDDEN)))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST,
                    "/integration/hmac/orders"
                ).hasAuthority("orders:write")
                .anyRequest().authenticated())
            // Anchor after ExceptionTranslationFilter
            // and before AuthorizationFilter.
            .addFilterBefore(
                new HmacAuthenticationFilter(verifier),
                AuthorizationFilter.class
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        // Illustrates fail-closed for requests outside HMAC API.
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

Key points to note:

- `@Order(1)` and `@Order(2)` order only the **two `SecurityFilterChain` beans**.
- `securityMatcher("/integration/hmac/**")` restricts which requests can enter the HMAC chain.
- `addFilterBefore(custom, AuthorizationFilter.class)` sets the order **inside the HMAC chain**. Since standard configurations place `ExceptionTranslationFilter` before `AuthorizationFilter`, this custom filter also sits after `ExceptionTranslationFilter`.
- `exceptionHandling(...)` configures `401` and `403` handling when exceptions are caught by the translator and classified by authentication state.
- `STATELESS` avoids relying on HTTP sessions to maintain identity across requests. CSRF is disabled only in a clearly scoped machine-to-machine API chain; if browser cookie authentication is used, re-evaluate CSRF.
- The `denyAll()` fallback chain is merely illustrative to show chain partitioning. Applications with web UIs, OAuth2, or other endpoints must replace it with appropriate policies while preserving the **first matching chain** rule.

Key imports in the example are `org.springframework.security.web.access.intercept.AuthorizationFilter`, `org.springframework.security.config.annotation.web.builders.HttpSecurity`, `org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer`, `org.springframework.security.config.http.SessionCreationPolicy`, and `jakarta.servlet.http.HttpServletResponse`.

### Why Not Place the HMAC Filter Before `UsernamePasswordAuthenticationFilter` Out of Habit?

Many custom filter examples on the Internet use:

```java
http.addFilterBefore(customFilter, UsernamePasswordAuthenticationFilter.class);
```

This position does not guarantee `ExceptionTranslationFilter` sits ahead of the custom filter. If the custom filter **throws** `AuthenticationException` itself, a downstream `ExceptionTranslationFilter` will not wrap that exception. Hence "before UsernamePasswordAuthenticationFilter" is not automatically the right answer for an HMAC filter that verifies and throws errors on its own.

If the architecture forces the custom filter to run before `ExceptionTranslationFilter`, the filter must **catch** authentication failures at that point, invoke `AuthenticationEntryPoint` consistently, and terminate the request. Never both write a response and rethrow an exception, which causes double handling.

## 6. Implementing Filter Responsibilities in the Right Internal Order

The example below mainly clarifies where `SecurityContext` is set. `ReplayableRequest`, `HmacVerifier`, and bounded body reading are components **written by the application**; running this requires implementing and testing those classes.

```java
public final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

    private final HmacVerifier verifier;

    public HmacAuthenticationFilter(HmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        // Custom wrapper to compute body digest from raw bytes,
        // bound payload size, and allow controller to re-read the body.
        HttpServletRequest wrapped =
            ReplayableRequest.wrapWithLimit(request, 1024 * 1024);

        // Must verify: canonical request, HMAC, timestamp,
        // nonce/replay, key status, client/tenant binding.
        // Only return an "authenticated" token if all checks pass.
        Authentication result = verifier.authenticate(wrapped);

        if (result == null || !result.isAuthenticated()) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials");
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(result);
        SecurityContextHolder.setContext(context);

        chain.doFilter(wrapped, response);
    }
}
```

With the chosen filter placement, `ExceptionTranslationFilter` can handle `AuthenticationException` thrown by `verifier.authenticate(...)`. Spring Security is responsible for clearing `SecurityContextHolder` per request lifecycle; do not retain principals in `static` variables or application-managed `ThreadLocal`s. If the application uses async dispatches, evaluate context propagation across execution threads.

Business ordering **inside** the verifier also matters:

1. **Validate inputs**: required headers present, valid lengths, well-formed key ID and timestamp; reject duplicate/ambiguous headers per contract.
2. **Look up credential**: map key ID to the right client/tenant from a trusted server-side source, checking key state (`ACTIVE`, `VERIFY_ONLY`, `REVOKED`) and validity window.
3. **Validate timestamp**: enforce time window and clock skew in UTC, rejecting timestamps too old or too far in the future.
4. **Construct canonical bytes**: method, raw/normalized URI/query, signed headers, and body or body digest per the **same specification** on client and server. Use UTF-8 bytes/raw body bytes per contract, never silently parsing and re-serializing JSON.
5. **Verify MAC**: compute HMAC-SHA256 with the corresponding secret, decode the signature strictly in the expected format, and compare bytes safely against timing leaks, such as via `MessageDigest.isEqual`.
6. **Atomically mark nonce**: only after a valid signature, record a replay key containing client/tenant + key ID + nonce in a shared store via an atomic insert-if-absent operation with a TTL covering the validity window. Reject if the nonce already exists.
7. **Grant principal and authorities**: derive from server-verified data, avoiding trusting client-supplied permissions. Only at this point return an authenticated `Authentication`.

Do not store nonces solely in a single node's RAM when a load balancer fronts multiple backend instances. With Redis, an equivalent such as `SET replay:<scope>:<key-id>:<nonce> 1 NX PX <ttl>` can be used. When the replay store fails, an API requiring anti-replay protection must reject requests under a **fail-closed** policy.

For large bodies, streaming, or file uploads, buffering the entire body in RAM may be unsuitable. Enforce size limits and use a dedicated hashing, buffering, or temporary-storage strategy rather than compromising safety just to keep the filter early. `ContentCachingRequestWrapper` does not turn an already-consumed body into a re-readable input stream; understand how the wrapper works.

## 7. Understanding `addFilterBefore`, `addFilterAfter`, and `addFilterAt` Precisely

| API | Meaning | When to Use in This Lesson |
| --- | --- | --- |
| `http.addFilterBefore(hmac, AuthorizationFilter.class)` | Places HMAC immediately before the anchor filter's registered slot in the security filter order table. | Preferred illustrative approach when HMAC should run after exception translation and before authorization. |
| `http.addFilterAfter(hmac, ExceptionTranslationFilter.class)` | Places HMAC immediately after `ExceptionTranslationFilter`'s slot. | Also suitable, **if verified** that it still sits before `AuthorizationFilter` in the specific chain. |
| `http.addFilterAt(hmac, SomeKnownFilter.class)` | Places custom filter at the same order slot as a known filter type. | Avoid unless intentionally replacing an equivalent mechanism; multiple filters at the same slot have no guaranteed before/after ordering. |
| `@Order` on a `SecurityFilterChain` bean | Orders **chains** to select the first match. | Gives the HMAC chain higher priority than the fallback chain. |
| `@Order`/`FilterRegistrationBean#setOrder` at Servlet layer | Orders Servlet filters invoked by the container. | Do not use to order a filter inside `HttpSecurity`. |

`addFilterBefore/After` operates against the **registered order slot of the anchor filter class**; do not assume the anchor filter is necessarily enabled in every chain. Verify the **actual** runtime filter list when multiple configurations, starters, or libraries interact.

If Basic, Bearer token, or another custom authentication mechanism is enabled simultaneously in the **same chain**, explicitly define which mechanism handles which endpoints. When using HMAC only, disabling unused mechanisms in the chain reduces the risk of a request accidentally authenticating via another path.

## 8. Preventing Double Registration of the Custom Filter

A common mistake in Spring Boot is declaring:

```java
@Component
public class HmacAuthenticationFilter extends OncePerRequestFilter {
    // ...
}
```

and then adding that same bean to `HttpSecurity`:

```java
http.addFilterBefore(hmacFilter, AuthorizationFilter.class);
```

Boot may auto-register the `Filter` bean in the Servlet container. As a result, the same filter is invoked by the container outside the chain and referenced inside Spring Security. `OncePerRequestFilter` only prevents certain repeated runs within the same request/dispatch; it **cannot fix registration at the wrong layer**. Even when the "already filtered" marker causes `doFilterInternal` to run only once, that single execution may happen outside the security chain.

There are two clear ways to control this:

**Approach A – instantiate the filter directly inside the chain.** Use `new HmacAuthenticationFilter(verifier)` as in Section 5's configuration; this filter will not become a Servlet filter bean via component scanning.

**Approach B – keep the filter as a bean for injection, but disable Servlet container registration.** For example:

```java
@Bean
FilterRegistrationBean<HmacAuthenticationFilter> hmacServletRegistration(
        HmacAuthenticationFilter filter) {
    FilterRegistrationBean<HmacAuthenticationFilter> registration =
        new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
```

When choosing Approach B, add the bean only to the intended `SecurityFilterChain` and test the actual execution path. Do not mix Approach A and B in a way that creates two unintended HMAC filter instances.

## 9. Ensuring Correct Order Across Multiple `SecurityFilterChain`s

The path `/integration/hmac/orders` may simultaneously match `/integration/**`, `/integration/hmac/**`, and `/**`. Spring Security runs only the filters of the **first matching chain**, so ensure:

- The HMAC chain has a sufficiently narrow `securityMatcher` covering the exact endpoints requiring signatures.
- The HMAC chain's `@Order` precedes chains with broader matchers.
- An HMAC endpoint cannot fall into a fallback or `permitAll` chain when the HMAC chain is bypassed.
- Normal requests outside the HMAC area are not mistakenly processed by the HMAC filter unless that is an intentional contract.
- Adding, removing, or modifying another chain is always accompanied by tests for overlapping paths.

Example routing:

| Request | Expected Chain | Authentication Method |
| --- | --- | --- |
| `POST /integration/hmac/orders` | HMAC chain, `@Order(1)` | HMAC with timestamp and nonce |
| `GET /integration/hmac/status` | HMAC chain, `@Order(1)` | HMAC (unless separate route and policy designed) |
| `GET /public/info` | Appropriately configured public/fallback chain | Per endpoint's own policy |
| `POST /integration/other/orders` | Another chain or fallback | Does not accidentally enter the HMAC chain |

Changing `securityMatcher("/integration/hmac/**")` to `securityMatcher("/integration/**")` can broaden the HMAC filter's scope beyond intent; changing `@Order` can render an entire chain ineffective. These are security-behavior changes that require testing after configuration edits.

## 10. Verifying Filter Order Through Testing and Observation

### 10.1. Inspecting Filter Order from the Selected Chain

An integration test can retrieve the filter list from the chain matching a request and compare relative indices. Example using Spring Security Test/Mock Servlet, JUnit, and AssertJ:

```java
@SpringBootTest
class HmacFilterOrderTest {

    @Autowired
    FilterChainProxy springSecurityFilterChain;

    @Test
    void hmacIsInsideExceptionBoundaryAndBeforeAuthorization() {
        MockHttpServletRequest request =
            new MockHttpServletRequest(
                "POST", "/integration/hmac/orders");
        request.setServletPath("/integration/hmac/orders");

        SecurityFilterChain selected =
            springSecurityFilterChain.getFilterChains()
                .stream()
                .filter(chain -> chain.matches(request))
                .findFirst()
                .orElseThrow();

        List<Filter> filters = selected.getFilters();

        assertThat(indexOf(filters, SecurityContextHolderFilter.class))
            .isLessThan(indexOf(filters, HmacAuthenticationFilter.class));
        assertThat(indexOf(filters, ExceptionTranslationFilter.class))
            .isLessThan(indexOf(filters, HmacAuthenticationFilter.class));
        assertThat(indexOf(filters, HmacAuthenticationFilter.class))
            .isLessThan(indexOf(filters, AuthorizationFilter.class));
    }

    private static int indexOf(
            List<Filter> filters,
            Class<? extends Filter> type) {
        for (int i = 0; i < filters.size(); i++) {
            if (type.isInstance(filters.get(i))) {
                return i;
            }
        }
        throw new AssertionError(
            "Missing filter in selected chain: " + type.getName());
    }
}
```

Running this test requires the appropriate Spring Boot Test, Spring Security Test/JUnit/AssertJ dependencies and imports (such as `jakarta.servlet.Filter`, `FilterChainProxy`, `MockHttpServletRequest`). The goal is to verify **relative position**; do not hardcode absolute indices because other filters may appear as configurations or versions change.

Add assertions ensuring the chain for `/integration/hmac/orders` contains exactly **one instance** of the HMAC filter and that an out-of-scope URL does not select the HMAC chain. Testing internal chain order alone still does not prove there is no **external Servlet filter registration**; inspect registration configuration or run end-to-end tests.

### 10.2. Integration Tests Must Prove the Right Responses

| Situation | What to Observe |
| --- | --- |
| Request with valid HMAC, fresh nonce, appropriate authority | Controller invoked; business response succeeds. |
| Missing or wrong signature, revoked key | HTTP `401`; controller not invoked. |
| Timestamp too old or too far in the future | HTTP `401` per contract; controller does not run. |
| Valid request replayed, including concurrently across two nodes | Only the first request may be accepted per policy; duplicates rejected. |
| Valid HMAC, insufficient authorities | HTTP `403`; proves authorization runs after authentication. |
| Same method/path, altered query, signed header, or body | HMAC verification fails. |
| URL matched by multiple chains | Higher-priority HMAC chain is chosen; endpoint cannot route through public chain. |
| Spring Boot scans filter beans | HMAC filter runs in the right position inside the security chain, not via Servlet auto-registration. |
| Proxy rewrites path/prefix/query | Both ends reconstruct a consistent canonical request per signing contract. |
| Request uses a body | Controller still reads the required body bytes, not consumed by the HMAC filter. |
| Key rotation | Old `keyId` accepted only during transition window; revoked keys rejected. |
| Replay store outage | Fail closed; do not pass authentication without replay protection. |

Tests should assert both the HTTP status code **and** that the controller was actually blocked, avoiding bugs where 401/403 is returned after business logic has already run.

### 10.3. Logging Execution Order While Protecting Sensitive Data

In development environments, temporarily enable TRACE on `org.springframework.security.web.FilterChainProxy` to inspect which filters run in what order, and DEBUG for the corresponding security configuration. During troubleshooting, log non-sensitive error codes such as `HMAC_INVALID_SIGNATURE`, `HMAC_REPLAY`, `HMAC_UNKNOWN_KEY`, `HMAC_MISSING_AUTHORITY`.

Never log raw shared secrets, full signatures, sensitive raw bodies, or full identifying credentials. Correlate events with a request ID to trace the flow across gateway, backend, and replay store without exposing credentials.

## 11. Advanced Scenarios to Watch For

### 11.1. Proxy/Gateway Modifies the Request Before the Filter Runs

The filter may be in the right order yet still reject valid requests if the client signs `/public/integration/hmac/orders` while the gateway rewrites it to `/integration/hmac/orders` before the application sees it. The signing contract must define **which URI is signed**, how queries, percent-encoding, preserved headers, and body modifications are handled. Use `Forwarded` / `X-Forwarded-*` only from trusted proxies, and never trust client-supplied headers to reconstruct arbitrary URIs.

When the gateway verifies HMAC itself, redesign the trust boundary: the backend trusts the gateway's outcome over an authenticated connection and rejects the same assertion headers from external clients. This differs from backend-side HMAC verification and requires its own threat model.

### 11.2. Body Buffering and Canonical Requests

If the signature covers the body, the wrapper must read the **raw bytes** within bounds, compute the digest on the exact signed bytes, and then provide the stream again to the controller. Parsing JSON and re-serializing it can change whitespace, field ordering, or encoding and break the signature. Ensure filtering/gzip/body transformations occur at the agreed layer.

### 11.3. Key Rotation and Multi-Client

Key lookup by `X-Key-Id` must be bound to the server-side client/tenant, key status, and validity window. During rotation, an old key may remain `VERIFY_ONLY` for a period while no longer allowed for signing new requests; exact rules belong in the credential contract. Never let an unsigned `clientId` header determine the authorities assigned by the server in `Authentication`.

### 11.4. Async and Error Dispatches

`OncePerRequestFilter` provides mechanisms to mark a request as handled within a dispatch along with hooks like `shouldNotFilterAsyncDispatch` and `shouldNotFilterErrorDispatch`. If `ASYNC`/`ERROR` dispatches occur, verify whether the filter re-runs. Never accidentally mark a nonce a second time when the same logical request is re-dispatched; also manage security context propagation cleanly across async executions.

### 11.5. Exceptions Outside `ExceptionTranslationFilter`'s Scope

`ExceptionTranslationFilter` handles **security exceptions** downstream of it; it does not automatically map every failure to 401/403. Oversized body errors, malformed HTTP formats, Redis failures, timeouts, or `IOException` must be mapped explicitly per the API contract. Do not lump infrastructure errors into "signature invalid," as that masks operational root causes and breaks response semantics.

## 12. Pre-Deployment Configuration Review Checklist

- [ ] HMAC-required endpoints are accurately identified; the chain's `securityMatcher` is sufficiently precise.
- [ ] `@Order` across chains is verified and overlapping URLs are tested.
- [ ] `ExceptionTranslationFilter` runs before the HMAC filter when the filter throws `AuthenticationException`.
- [ ] The HMAC filter runs before `AuthorizationFilter` and grants `Authentication` only after verifier success.
- [ ] The filter is not additionally registered in the Servlet container by Spring Boot.
- [ ] Raw body replay works and client/server canonicalization matches.
- [ ] Nonces are stored atomically in a shared store with an appropriate TTL.
- [ ] Tests cover 401/403, key rotation, proxy rewrites, request replay, and error/async dispatches.
- [ ] Logs/metrics capture chain behavior and errors while redacting sensitive data.

## 13. Reinforcement Questions

1. How does `@Order(1)` on a `SecurityFilterChain` differ from `http.addFilterBefore(...)`?
2. Why might an HMAC filter added before `UsernamePasswordAuthenticationFilter` fail to have its errors handled by `ExceptionTranslationFilter`?
3. When the same `OncePerRequestFilter` class is both a Servlet filter bean and added to `HttpSecurity`, what can happen even if the filter appears to execute only once?
4. Why is checking the filter's index inside the right `SecurityFilterChain` still insufficient to detect all double-registration bugs?
5. Why must a valid HMAC signature lacking the `orders:write` authority be handled as an authorization error?
6. A gateway modifies the signed URI before the backend receives the request. How would you verify the signing contract and filter order?

**Remember:** To ensure proper filter order for HMAC authentication, simultaneously control **selecting the right SecurityFilterChain**, **placing the custom filter accurately between exception translation and authorization**, and **running the filter only in the intended registration layer**. Authentication results must satisfy HMAC, time, nonce, and key validity before Spring Security allows access-control decisions.
