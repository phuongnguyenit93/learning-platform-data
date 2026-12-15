# Spring Security Flow in HMAC Request Authentication

## 1. Objectives and Context

In the **Spring Security** chapter, the **Spring Security Flow** lesson explains how an HTTP request passes through Spring Security's filter system before reaching a controller, how an application authenticates requests using **HMAC with a shared secret**, and how the authentication result becomes an identity used to enforce authorization.

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the sender and receiver share a secret key; the client generates a signature from a **canonical request** under an agreed contract (HTTP method, URI, selected headers, and/or body), while the server reconstructs the exact signed data to verify the signature. The flow must also check `timestamp`/`nonce` against replay, handle key rotation, and behave consistently across proxies/gateways.

After this lesson, the learner should be able to:

- Describe the path from the Servlet container through `FilterChainProxy`, `SecurityFilterChain`, `SecurityContextHolder`, and `AuthorizationFilter` to the controller.
- Place the HMAC verification point in the right position; distinguish authentication errors (`401`) from permission errors (`403`).
- Understand what data must be included in the signature, how to verify it securely, and where anti-replay sits in the flow.
- Separate authenticating the client's identity from deciding whether the client is permitted to invoke a resource.
- Test the flow with valid requests, tampered requests, replayed requests, multiple keys, and proxy/gateway configurations.

## 2. How Does a Request Pass Through Spring Security?

A Spring MVC application runs inside a Servlet container (such as Tomcat). The container invokes a chain of Servlet filters before forwarding the request to `DispatcherServlet`. Spring Security provides `DelegatingFilterProxy` to delegate to `FilterChainProxy`, which selects **the first `SecurityFilterChain` matching the request** among the configured chains.

Each component has a distinct role:

| Component | Role in the Flow |
| --- | --- |
| `DelegatingFilterProxy` | Bridge from the Servlet container to Spring Security beans. |
| `FilterChainProxy` | Selects the matching `SecurityFilterChain` and executes security filters in order. |
| `SecurityContextHolderFilter` | Sets up the security context for processing the request and clears it when finished. |
| Application-authored **HMAC authentication filter** | Collects signed data, triggers HMAC verification, and places the authentication result into the security context. |
| `AuthenticationManager` / `AuthenticationProvider` (when used) | Spring Security extension mechanism for converting untrusted authentication credentials into a verified `Authentication`. |
| `SecurityContextHolder` | Provides the `SecurityContext` containing the current request's `Authentication`. |
| `ExceptionTranslationFilter` | Translates `AuthenticationException` / `AccessDeniedException` thrown by downstream filters into corresponding security responses. |
| `AuthorizationFilter` | Evaluates access rules: authenticated, authority, role, or resource-level policy. |
| `DispatcherServlet` / controller | Executes business logic after the request passes the security chain checks. |

Conceptual flow for an HMAC-only API:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Servlet
    participant F as FilterChainProxy
    participant E as ExceptionTranslationFilter
    participant H as HMAC Filter
    participant V as HMAC Verifier
    participant A as AuthorizationFilter
    participant M as Controller

    C->>G: HTTP request + signature + timestamp + nonce
    G->>F: Request arrives at application
    Note over F: Select SecurityFilterChain for /api/**
    F->>E: Pass through preceding filters
    E->>H: Continue filter chain
    H->>V: Canonicalize, verify signature, check replay
    alt Invalid signature or freshness
        V-->>H: AuthenticationException
        H-->>E: AuthenticationException
        E-->>C: 401 Unauthorized
    else Authentication succeeds
        V-->>H: Authenticated principal + authorities
        Note over H: Store Authentication in SecurityContextHolder
        H->>A: Continue filter chain
        alt Insufficient permissions
            A-->>E: AccessDeniedException
            E-->>C: 403 Forbidden
        else Permitted
            A->>M: Execute business logic
            M-->>C: 2xx / business response
        end
    end
```

The diagram omits other filters such as `CorsFilter`, `HeaderWriterFilter`, or `AnonymousAuthenticationFilter`. Exact ordering depends on the configuration and Spring Security version. Key point: if you want `ExceptionTranslationFilter` to catch errors thrown by the HMAC filter, the HMAC filter must sit **after `ExceptionTranslationFilter` and before `AuthorizationFilter`**.

## 3. Designing the Signing Contract Before Writing the Filter

HMAC is meaningful only when the client and server compute the MAC over **the exact same byte sequence**. Both sides must agree on the signing contract version, charset (typically UTF-8), algorithm (e.g., HmacSHA256), line-joining format, URI/query representation, required headers, value normalization, and how the body is included in signing.

Illustrative example of a custom contract `HMAC-V1`:

```text
HMAC-V1
POST
/api/orders?item=123
x-client-id:client-42
x-key-id:key-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8c74d1d2-4a42-48e9-991e-a311ec24fd71
body-sha256:<64 hex characters of SHA-256 over raw body bytes>
```

The client sends `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature` (encoded in Base64/hex per contract). `X-Signature` does not appear inside the canonical request itself to avoid circular dependency. The client computes:

```text
canonicalBytes = UTF8(canonicalRequest)
mac = HMAC_SHA256(sharedSecretForKeyId, canonicalBytes)
signature = Base64(mac)
```

This is an **example contract**, not a standard format provided out of the box by Spring Security. A real system must explicitly decide:

1. Whether the signed URI is raw path + raw query in the order sent by the client, or whether the query is sorted and percent-encoded via a deterministic algorithm. Never mix the two arbitrarily.
2. Header names may be normalized to lowercase; rules for collapsing whitespace, duplicate header names, and multi-value headers must match on both sides.
3. The body hash is computed over **the bytes transmitted per the signing contract**, before any JSON parsing or charset conversion that could alter bytes. Semantically identical JSON with different whitespace still produces a different hash.
4. Client ID, key ID, tenant ID (if present), timestamp, and nonce must be cryptographically bound to the signature. Do not rely on unsigned identity headers to grant access.
5. Canonicalization version and algorithm must be explicitly defined; never automatically fall back to a weaker version when verification fails.

HMAC guarantees integrity and proves the sender possesses the shared secret within the signing contract scope. HMAC **does not encrypt content**, so HTTPS and secret key protection remain essential.

## 4. HMAC Authentication Flow from the Server Perspective

A trustworthy verifier should execute checks in a controlled sequence:

1. **Validate request structure.** Require all mandatory fields, enforce header/body size limits, validate timestamp, nonce, and signature formats, and reject ambiguous or duplicate fields that could cause differing interpretations.
2. **Resolve the key with proper binding.** Look up `keyId` in the credential store under a valid client/tenant, obtaining its status and validity interval. Never trust a client ID or tenant ID solely because the client declared it.
3. **Check the time window.** Convert the timestamp to a unified timeline (UTC), enforce bounded clock skew tolerance, and reject timestamps too far in the future.
4. **Reconstruct canonical bytes.** Use the exact method, URI, headers, and raw body per the published contract; compute the body digest over the raw bytes.
5. **Verify the signature.** Compute the HMAC using the selected key, decode the signature in the required format, and compare bytes in a timing-safe manner (e.g., `MessageDigest.isEqual`); never compare secret-derived strings with `String.equals`.
6. **Prevent replay atomically.** After the signature is valid, record `(tenant/client, keyId, nonce)` in a shared store with an appropriate TTL. Only the first request that inserts the key passes. Separate "check then write" operations suffer from race conditions.
7. **Construct an authenticated `Authentication`.** The principal is the client/service identified from the server-side credential; authorities/permissions come from trusted server policy. Store `Authentication` in a fresh `SecurityContext`.
8. **Proceed to authorization.** Invoke `FilterChain.doFilter` so `AuthorizationFilter` and downstream components handle the request.

For example, storing replay keys in a shared store like Redis can use an atomic operation equivalent to `SET replay:<client>:<keyId>:<nonce> 1 NX PX <ttlMillis>`. The TTL must cover the timestamp acceptance window plus clock skew allowance; all nodes handling requests must share the same state. If the replay store is unavailable, enforce a **fail closed** policy for endpoints requiring anti-replay rather than skipping the check.

A fresh nonce and an in-window timestamp are **not sufficient** to prove a request is valid: the server must still verify the HMAC. Only mark a nonce as used after the signature succeeds, to reduce the ability of attackers to exhaust storage with forged requests.

## 5. Integrating HMAC into `SecurityFilterChain`

The snippet below illustrates modern Spring Security configuration (Java DSL). `HmacAuthenticationFilter`, `HmacVerifier`, and `BufferedBodyRequest` are **application classes you must implement**; this shows component coordination, not complete runnable code.

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain hmacApi(HttpSecurity http, HmacVerifier verifier)
            throws Exception {

        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Appropriate only when this chain uses HMAC rather than browser
            // cookies to authenticate state-changing operations.
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((req, res, ex) ->
                    res.sendError(HttpServletResponse.SC_UNAUTHORIZED))
                .accessDeniedHandler((req, res, ex) ->
                    res.sendError(HttpServletResponse.SC_FORBIDDEN)))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("orders:write")
                .anyRequest().authenticated())
            // Runs after ExceptionTranslationFilter, before AuthorizationFilter.
            .addFilterBefore(
                new HmacAuthenticationFilter(verifier),
                AuthorizationFilter.class
            );

        return http.build();
    }
}
```

`securityMatcher("/api/**")` **selects the chain**. By contrast, `requestMatchers(...)` inside `authorizeHttpRequests` **selects authorization rules** within the chosen chain. If the application has multiple `SecurityFilterChain`s, inspect `@Order` and `securityMatcher` scopes so requests do not land in an unintended chain. For instance, a chain for a web UI with cookies/CSRF should be configured separately.

Example filter logic:

```java
final class HmacAuthenticationFilter extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024;
    private final HmacVerifier verifier;

    HmacAuthenticationFilter(HmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        // Application-authored class: reads bounded body bytes while
        // still allowing the controller to read that same body again.
        HttpServletRequest replayable =
            BufferedBodyRequest.wrap(request, MAX_BODY_BYTES);

        // Must verify signature, freshness, nonce, and key state.
        // Throw an appropriate AuthenticationException on failure.
        // Return an authenticated Authentication only when all checks PASS.
        Authentication verified = verifier.authenticate(replayable);

        if (verified == null || !verified.isAuthenticated()) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(verified);
        SecurityContextHolder.setContext(context);

        filterChain.doFilter(replayable, response);
    }
}
```

Principles when completing this example:

- `verifier.authenticate` is not a built-in Spring API; the application must implement key retrieval, canonicalization, HMAC verification, timestamp/nonce checks, and principal/authorities mapping. In architectures supporting multiple authentication mechanisms, you can split this into `AuthenticationManager` + `AuthenticationProvider` and have the filter call `authenticate(...)`; the provider creates an authenticated token only after all checks pass.
- `BufferedBodyRequest` must bound input bytes and provide `getInputStream()`/`getReader()` to downstream handlers. `ContentCachingRequestWrapper` alone **does not automatically make a body already read by a filter readable again**. For large or streaming payloads, design controlled read/hash buffering with rejection above limits (`413`).
- The code constructs `new HmacAuthenticationFilter(...)` inside the chain to avoid accidentally registering the same filter twice. If registered as a separate Servlet `Filter` bean, control auto-registration (e.g., disable via `FilterRegistrationBean`) so the filter runs only at the intended position.
- Never place raw shared secrets, sensitive body payloads, or signatures inside the `Authentication` stored in context. Authorities must originate from server-verified data.
- Use `SessionCreationPolicy.STATELESS` so the application does not rely on `HttpSession` to store the security context for this API. Spring Security clears `SecurityContextHolder` at the end of the request; never store principals in static fields across requests.

### Filter Position and Exception Handling

Spring Security translates `AuthenticationException`/`AccessDeniedException` into HTTP errors via `ExceptionTranslationFilter` only when the exception is thrown from **the portion of the chain wrapped by that filter**. If you insert an HMAC filter ahead of `ExceptionTranslationFilter` (for example, before `UsernamePasswordAuthenticationFilter` in many standard setups), exceptions thrown directly by the HMAC filter may **not be caught by `ExceptionTranslationFilter`**.

There are two consistent approaches:

- Place the HMAC filter after `ExceptionTranslationFilter` and before `AuthorizationFilter` as shown in the example, and throw `AuthenticationException` for the entry point to handle.
- If technical requirements force it to run earlier, catch errors inside the filter and invoke `AuthenticationEntryPoint` consistently; avoid both writing a response and rethrowing an error that triggers duplicate handling.

Even after HMAC succeeds, `AuthorizationFilter` still enforces permissions—such as `orders:write` for an order-creation endpoint. Authentication may succeed while the request is still denied for lacking permissions.

## 6. Distinguishing Authentication, Authorization, and Error Responses

| Scenario | Detection Layer | Typical Response |
| --- | --- | --- |
| Missing `X-Signature` or unrecognized valid credential | HMAC verifier / authentication filter | `401 Unauthorized` |
| Invalid signature, out-of-window timestamp, already-used nonce | HMAC verifier | `401 Unauthorized` |
| Valid HMAC, principal lacks `orders:write` | `AuthorizationFilter` or equivalent policy | `403 Forbidden` |
| Successfully authenticated request with invalid business JSON | Controller / validation | `400 Bad Request` |
| Body exceeds configured limit | Request/body reading layer | `413 Content Too Large` |
| Replay store outage preventing anti-replay guarantees | Authentication / infrastructure layer | Fail-closed rejection; may map to `503 Service Unavailable` |

Do not disclose whether a client ID exists, whether a key is expired, or the expected signature in the response. Return stable error codes and messages, while internal logs may record non-sensitive reason codes like `HMAC_SIGNATURE_INVALID`, `HMAC_TIMESTAMP_EXPIRED`, `HMAC_NONCE_REPLAY`, or `HMAC_KEY_DISABLED`.

## 7. Multi-Client, Multi-Tenant, Key Rotation, and Gateways

**Multi-client / multi-tenant.** Do not treat key IDs as unscoped global identifiers. Map credentials to server-side owners; verify the client is using a key actually issued to that client/tenant. If the tenant appears in the URI/header, that field must be signed per contract and match the tenant bound to the credential. Anti-replay must use an appropriate namespace to avoid collisions and prevent cross-scope nonce reuse.

**Key rotation.** Credentials should track `keyId`, version/algorithm, status (`ACTIVE`, `VERIFY_ONLY`, `REVOKED`), validity start, and expiration time. Clients sign with the current key; servers may verify with an older key during an allowed transition window. Once the transition window closes, reject the old key. Never "try every secret of every tenant sequentially" until a signature matches; key lookup must be strictly scoped, and usage of older keys should be logged/audited.

**Proxy/gateway.** Clients sign what they see, whereas Spring may receive method/path/query/headers after proxy rewriting. Both sides must agree on which layer is the source of truth for the canonical request: either the gateway verifies directly prior to rewriting, or it forwards normalized data over a trusted channel, or the proxy preserves signed components. Trust `Forwarded`/`X-Forwarded-*` only from authenticated proxies within the trust boundary; reject arbitrary client-supplied headers. Test prefix rewrites, percent-encoding, query ordering, duplicate headers, lowercase headers, and body transformations.

**CSRF/CORS.** In stateless machine-to-machine APIs authenticated via HMAC headers, CSRF can be disabled within that chain's scope. If the same endpoint accepts browser cookies/sessions, evaluate CSRF under that mechanism. CORS does not replace HMAC authentication: CORS is a browser policy, whereas other services can still make direct HTTP calls.

**Async/error dispatch.** `OncePerRequestFilter` has specific behavior for ASYNC/ERROR dispatches. When using async processing or error dispatches, verify whether the filter re-runs and avoid consuming a nonce a second time for the same logical request; also ensure `SecurityContext` is propagated and cleaned up properly for the chosen async model.

## 8. Practical Example: Client Creating an Order

Suppose service `client-42` holds `orders:write` and needs to send `POST /api/orders?item=123` with a JSON body. The client hashes the body, canonicalizes the request, attaches a fresh timestamp/nonce, selects its current `keyId`, and sends the HMAC signature. The server selects the `/api/**` chain, reconstructs canonical bytes, verifies the key and MAC, checks the timestamp, atomically records the nonce, and creates principal `client-42` with authority `orders:write`. `AuthorizationFilter` lets the request reach the controller to create the order.

If an intermediary changes `item=123` to `item=999` or alters a single byte of the signed body, the signature is no longer valid and the server returns `401`. If the exact same valid request is resent within the time window, the nonce already exists in the replay store and the request is also rejected. If the client signs validly but holds only `orders:read`, authentication succeeds while authorization returns `403`.

This illustrates three independent outcomes: **valid signature**, **fresh/unused request**, and **authorized client**. Only when all three conditions hold may the controller execute the protected operation.

## 9. Testing and Observing the Flow

| Test Group | Expectations |
| --- | --- |
| Happy path | Valid signature, timestamp, and nonce; returns business result when authorized. |
| Integrity | Modifying method, path/query, signed headers, or a single body byte fails authentication. |
| Canonicalization | Header casing differences, percent-encoded queries, whitespace, and duplicate headers follow contract rules. |
| Replay | Sending two requests with the same nonce, even near-simultaneously across two nodes; at most one is accepted. |
| Clock | Stale timestamps, far-future timestamps, and exact boundary timestamps are handled consistently. |
| Key lifecycle | Active keys succeed, transitioning keys work only within the grace window, revoked keys always fail. |
| Tenant/client isolation | Tenant A's key cannot be used to impersonate Tenant B. |
| Authorization | Valid signature lacking permissions returns `403`; invalid signature returns `401`. |
| Body and proxy | Controller can still read the body; gateway rewrites/header forwarding do not silently diverge signed bytes. |
| Filter chain and dispatch | Request traverses the right chain once without double filter registration; ASYNC/ERROR dispatches do not trigger unintended replay checks. |
| Failure modes | When the replay store fails, requests must not pass through if anti-replay is mandatory. |

For operational observability, record authentication success/failure metrics grouped by **reason category** and lookup/replay store latency. Use request correlation IDs, and mask signatures, shared secrets, detailed nonces, and sensitive bodies; avoid putting high-cardinality client IDs/nonces into metric labels. You may enable Spring Security debug logging in test environments to inspect chain selection and filter ordering, but disable verbose logging in environments containing live data.

## 10. Common Design Mistakes

1. **Verifying only the signature while skipping replay protection.** Valid requests can be replayed repeatedly while the signature remains within its window.
2. **Signing parsed JSON objects.** Client and server may serialize differently; agree on signing raw bytes or a formal canonical JSON standard.
3. **Reading the body once in a filter and letting the controller read next.** The controller receives an empty body without a request wrapper that genuinely supports re-reading.
4. **Equating `authenticated` with full authorization.** HMAC proves the client knows the secret, not that it may access every endpoint.
5. **Placing the HMAC filter at an arbitrary position.** Signature verification errors may bypass `ExceptionTranslationFilter` and produce unexpected responses.
6. **Using an in-memory nonce map on a single instance.** Replays can bypass via other nodes or after restarts; use a shared store with atomic operations.
7. **Directly trusting host/path supplied by unverified proxy headers.** Callers can manipulate canonical inputs or cause signature mismatches.
8. **Automatically trying every key or accepting client-chosen algorithms.** Breaks tenant boundaries and complicates rotation/revocation control.

## 11. Self-Check Questions

- Why do `securityMatcher` and `requestMatchers` have different responsibilities?
- When an HMAC filter throws `BadCredentialsException`, where must the filter be placed for `ExceptionTranslationFilter` to handle the error?
- Why can semantically identical JSON produce different HMACs?
- Why is validating a timestamp without storing nonces still insufficient against replay?
- When a key is valid but lacks an authority, should Spring Security return `401` or `403`?
- If a gateway rewrites `/public/api/orders` to `/api/orders`, how must the signing contract handle it?

**Core takeaway:** Spring Security provides the filter pipeline, security context, exception translation, and authorization; the application must supply the HMAC verifier and a consistent canonical request contract. A request should be executed only when cryptographic verification, freshness/anti-replay, and access control policies are all satisfied.
