# Continuing the Filter Chain in a Custom Authentication Filter

## 1. The Problem: When May an HMAC Filter Let a Request Proceed?

In Spring Security, an HTTP request typically passes through several filters before reaching a controller. When writing a **custom authentication filter** for HMAC (*Hash-based Message Authentication Code*) verification, the statement `chain.doFilter(request, response)` is the decision point for whether the request is forwarded to downstream processing.

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module focuses on HTTP request authentication using a **shared secret** and a well-defined **canonical request**. The signing contract may include the HTTP method, URI, selected headers, and a hash or bytes of the body; client and server must also agree on timestamp, nonce, and key selection during key rotation. Spring Security needs the verified identity for authorization, yet **a valid signature by itself does not mean every operation is permitted**.

Two opposite behaviors must be distinguished:

- **Continue the chain**: the request satisfied the current filter's requirements or was configured to skip HMAC verification; downstream filters and controllers retain the ability to inspect it next.
- **Stop the chain**: the request failed HMAC authentication, reused a nonce, or violated security requirements. The filter writes a failure response and executes `return`, without calling the controller.

`chain.doFilter(...)` does not mean "accept the request" or "bypass access control." It only hands control to the next component. Decisions about `401`/`403` and authorization rules remain in the appropriate Spring Security stages.

### Learning Outcomes

After this lesson, learners should be able to explain:

1. Why a valid request must invoke `chain.doFilter(...)` **exactly once per filter execution**.
2. Why an invalid HMAC request must be blocked before invoking downstream components.
3. When a custom filter should set `SecurityContext` and when it should simply skip authentication.
4. Why reading the body to compute HMAC can prevent the controller from reading the body.
5. How a custom filter coordinates with `ExceptionTranslationFilter`, `AuthorizationFilter`, anti-replay, and proxies/gateways.

## 2. Filter Chain Model and the Role of `doFilter`

Spring Security uses `FilterChainProxy` to select and run the security filter chain matching a request. Filters are invoked sequentially; at each step, a filter may pre-process the request, pass control to the next component via `chain.doFilter`, and run post-processing when the call returns. A filter can intentionally terminate the request when an error is detected.

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Servlet filter chain"]
    B --> C["Spring Security FilterChainProxy"]
    C --> D["SecurityContextHolderFilter"]
    D --> E["Custom HmacAuthenticationFilter"]
    E --> F{"Signature, freshness,\nnonce, key valid?"}
    F -->|No| G["AuthenticationEntryPoint: 401\nStop, do not call doFilter"]
    F -->|Yes| H["Attach trusted Authentication\nto SecurityContext"]
    H --> I["chain.doFilter(requestForChain, response)"]
    I --> J["ExceptionTranslationFilter"]
    J --> K["AuthorizationFilter"]
    K -->|Insufficient permissions| L["AccessDeniedHandler: 403"]
    K -->|Sufficient permissions| M["Controller / service"]
```

This is an illustrative flow, not a complete list of every Spring Security filter. When the HMAC filter sits before `ExceptionTranslationFilter`, an exception thrown directly inside the HMAC filter is **outside the region wrapped by `ExceptionTranslationFilter`**. Therefore, a custom HMAC filter should actively delegate its authentication failures to `AuthenticationEntryPoint` or use an appropriate failure handler.

The basic statement:

```java
chain.doFilter(request, response);
```

is a **synchronous** call under the standard servlet model: downstream executes, and control returns to the code following that statement. With async servlets or async dispatches, the lifecycle has additional steps and you must not assume the entire response is complete when the call returns.

### Distinguishing Three Commonly Confused Cases

| Case | Call `chain.doFilter`? | Outcome |
| --- | --- | --- |
| Valid HMAC, principal determined | Yes, exactly once | Downstream filters continue to authorization; may yield `2xx` or `403` |
| Invalid HMAC, expired, replayed nonce | No | Return authentication error per contract (usually `401`) |
| Predefined public endpoint, HMAC not applied | Yes, via the filter's skip mechanism | Downstream filters handle per endpoint policy; `permitAll` alone does not remove a custom filter |

Do not "call onward just to be sure" after writing `401`. If `doFilter` runs after a failure response has been set, the controller may still execute, causing side effects or attempting to write to an already committed response.

## 3. Flow Control Rules for an HMAC Filter

Each request can be viewed as one of the following branches:

| Condition | Filter Action | Continue? |
| --- | --- | --- |
| Request is outside the HMAC `SecurityFilterChain` | HMAC chain is not selected | Yes, handled by another chain or application |
| Path explicitly configured not to require HMAC, e.g. health check | `shouldNotFilter` skips HMAC | Yes |
| Signature header missing on an HMAC-required endpoint | Invoke `AuthenticationEntryPoint` and `return` | No |
| No valid key found, bad signature, or timestamp out of window | Reject authentication | No |
| Nonce already used | Reject replay | No |
| Signature valid, but client lacks operation authority | Set `Authentication`, call downstream | Yes, then authorization returns `403` |
| Signature valid and client has sufficient authority | Set `Authentication`, call downstream | Yes |
| Key store/nonce store failed, cannot verify safely | Fail closed, return appropriate service error | No |
| Signed request body unreadable because verifier consumed stream | Wrapper/canonicalization design bug, must be fixed | Cannot be treated as a valid flow |

**Order is mandatory:** verify credentials, enforce freshness, prevent replay per contract, establish principal/authorities, and only then forward the request. Never create a "logged-in" `Authentication` merely because the request carries an `X-Signature` header.

Avoid confusing **skipping authentication** with **authentication failure**. On an HMAC-protected endpoint, missing credentials are an error. Only endpoints genuinely allowing anonymous access should skip the filter using a clearly defined matcher.

## 4. Writing the Filter with `OncePerRequestFilter`

`OncePerRequestFilter` is an appropriate utility base class for many custom servlet filters. It provides a mechanism to prevent running the same filter repeatedly within a single **request dispatch**; the class name is not a guarantee of "strictly once across all async/error dispatches." Review dispatch-type configuration when the application uses async or error processing.

### 4.1. Decoupling the Verifier Contract from the Filter

The verifier owns cryptographic safety, while the filter decides whether to invoke the rest of the chain.

```java
public record VerifiedHmacRequest(
        Authentication authentication,
        HttpServletRequest requestForChain) {
}

@FunctionalInterface
public interface HmacRequestVerifier {
    VerifiedHmacRequest verify(HttpServletRequest request)
            throws AuthenticationException;
}
```

On success, the verifier must return:

- An `Authentication` **verified by the server**, containing principal and authorities mapped from the verified credential, key version, and client/tenant.
- An `HttpServletRequest` still normally readable by subsequent filters/controllers. This can be the original request if the verifier did not consume the body, or a wrapper capable of replaying the body if the verifier read the stream.

When credentials are invalid, the verifier throws `AuthenticationException` or an appropriate subclass. Service errors such as an unavailable nonce store must be handled separately and fail closed, rather than masquerading as a "bad signature" `AuthenticationException` if that classification hides an outage.

### 4.2. Filter Structure

```java
public final class HmacAuthenticationFilter extends OncePerRequestFilter {

    private final HmacRequestVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilter(
            HmacRequestVerifier verifier,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        // Must stay consistent with public endpoint access rules.
        return "/api/health".equals(request.getServletPath());
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        final VerifiedHmacRequest verified;
        try {
            verified = verifier.verify(request);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return; // Never forward an authentication-failed request.
        }

        if (verified == null
                || verified.authentication() == null
                || !verified.authentication().isAuthenticated()
                || verified.requestForChain() == null) {
            // This is an internal verifier contract error, not
            // a bad client signature to silently turn into 401.
            SecurityContextHolder.clearContext();
            throw new ServletException(
                    "HMAC verifier did not provide a valid result");
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(verified.authentication());
        SecurityContextHolder.setContext(context);

        // Placed OUTSIDE catch (AuthenticationException).
        // Downstream filters handle authorization and error translation.
        chain.doFilter(verified.requestForChain(), response);
    }
}
```

**Key takeaway from the code:** there is only one call to `chain.doFilter`, inside the authentication-success branch. On the failure path, `return` prevents any downstream step from running. When `shouldNotFilter` returns `true`, `OncePerRequestFilter`'s implementation forwards the request without executing `doFilterInternal`.

Do not place `chain.doFilter(...)` inside the verifier's `catch (AuthenticationException)` block. The following example is a subtle bug:

```java
// DO NOT DO THIS: catch wraps downstream filters/controllers too.
try {
    Authentication auth = verifier.verify(request).authentication();
    SecurityContextHolder.getContext().setAuthentication(auth);
    chain.doFilter(request, response);
} catch (AuthenticationException ex) {
    entryPoint.commence(request, response, ex);
}
```

An `AuthenticationException` from a downstream component could be caught by the custom filter after the response has already been modified, overlapping exception-translation logic. Keep the `catch` **strictly around the authentication work owned by this filter**.

### 4.3. Why Create a New `SecurityContext`?

`SecurityContextHolder` holds `Authentication` for downstream components to read during request processing. Creating an empty context before attaching the identity reduces the risk of accidentally mutating a shared context:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(verified.authentication());
SecurityContextHolder.setContext(context);
```

In a standard chain with `SecurityContextHolderFilter`, the context is cleared at the appropriate time when the request finishes. For stateless APIs, do not save the context to an HTTP session by default. Never use client-submitted values such as `X-Tenant-Id` or `X-Role` as a trusted principal/authority unless bound and verified by server policy.

## 5. Configuring Spring Security to Run the Filter in the Right Place

Spring Security 6, Java 17+ example: endpoint `GET /api/orders/{id}` requires `orders:read`. `/api/health` is public and skipped from HMAC per `shouldNotFilter` above.

```java
@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            HmacRequestVerifier hmacVerifier) throws Exception {

        AuthenticationEntryPoint entryPoint = (request, response, ex) -> {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            // Use HMAC challenge only if the API defines this scheme.
            response.setHeader(
                    HttpHeaders.WWW_AUTHENTICATE,
                    "HMAC realm=\"service-api\"");
            response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
            response.setCharacterEncoding(StandardCharsets.UTF_8.name());
            response.getWriter().write(
                    "{\"type\":\"about:blank\",\"title\":\"Unauthorized\",\"status\":401}");
        };

        AccessDeniedHandler accessDeniedHandler = (request, response, ex) -> {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
            response.setCharacterEncoding(StandardCharsets.UTF_8.name());
            response.getWriter().write(
                    "{\"type\":\"about:blank\",\"title\":\"Forbidden\",\"status\":403}");
        };

        return http
                .securityMatcher("/api/**")
                .sessionManagement(sm -> sm.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .requestCache(cache -> cache.requestCache(
                        new NullRequestCache()))
                .csrf(csrf -> csrf.disable())
                .httpBasic(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler(accessDeniedHandler))
                .authorizeHttpRequests(authz -> authz
                        .requestMatchers("/api/health").permitAll()
                        .requestMatchers(
                                HttpMethod.GET, "/api/orders/**")
                            .hasAuthority("orders:read")
                        .anyRequest().authenticated())
                .addFilterBefore(
                        new HmacAuthenticationFilter(
                                hmacVerifier, entryPoint),
                        UsernamePasswordAuthenticationFilter.class)
                .build();
    }
}
```

Imports are omitted; the example uses `jakarta.servlet.*`, `org.springframework.security.*`, `org.springframework.http.*`, and `java.nio.charset.StandardCharsets`. `HmacRequestVerifier` is an application-implemented component, not a built-in Spring Security bean.

Principles of this configuration:

- `addFilterBefore(..., UsernamePasswordAuthenticationFilter.class)` places the filter in the standard chain ahead of downstream authorization filters. **Do not assume** `ExceptionTranslationFilter` will catch errors thrown directly inside the HMAC filter; the example handles authentication failure in the filter by invoking the entry point explicitly.
- `authorizeHttpRequests` defines per-endpoint policy. `SecurityContext` holds the principal; `AuthorizationFilter` checks whether that identity has the required permission.
- `SessionCreationPolicy.STATELESS` and `NullRequestCache` suit machine-to-machine HMAC APIs that do not need login sessions or redirects.
- Disabling CSRF here applies only to a stateless API chain not relying on browser-sent cookies for authentication. Applications with login UIs/sessions should use separate appropriate security chains.
- `HmacAuthenticationFilter` is instantiated inside the chain configuration. If it were also registered as an automatic servlet `Filter` in the container, it could run out of order or execute twice; control bean/container registration carefully.
- `WWW-Authenticate: HMAC ...` illustrates a **custom API contract** scheme; do not assume every HMAC system uses this scheme.

### A Common Pitfall: `permitAll` Still Returns 401

Suppose the configuration has:

```java
.requestMatchers("/api/health").permitAll()
```

yet the filter still enforces HMAC on `/api/health`. If the signature is absent and the filter returns `401` before `AuthorizationFilter` runs, the `permitAll` rule never gets a chance to take effect. The fix is to **align the HMAC skip policy with the authorization policy**. Do not solve this by letting every request without HMAC pass through.

If the API only protects specific paths, define an explicit `RequestMatcher` and test path variations, context paths, proxy rewrites, methods, and dispatch types.

## 6. Preserving the Request Body When Continuing

This is the most critical issue when HMAC signs the body as well.

In the Servlet API, the body is read via `request.getInputStream()` or `request.getReader()`. If the verifier has already read the stream to compute SHA-256/HMAC, calling:

```java
chain.doFilter(request, response);
```

does not restore the consumed body. The controller may receive an empty body, fail JSON mapping, or process data different from what the server verified. Conversely, if the verifier signs a hash sent by the client in a header without **recomputing the hash from the actual body**, an attacker can alter the body undetected.

### Correct Flow Design When Signing the Body

1. Bound the body size per API policy to avoid unbounded RAM reads.
2. Collect the **raw bytes** of the body strictly per contract, before a JSON parser or middleware alters the representation.
3. Build the canonical request from method, URI, signed headers, body hash, timestamp, nonce, and required metadata.
4. Verify the signature and check freshness/replay/key status.
5. Create a request wrapper capable of supplying the **exact verified body bytes** downstream, or use an existing trusted buffering mechanism.
6. Call `chain.doFilter(replayableRequest, response)` once the identity is established.

Illustrating the design boundary (wrapper name is an example; provide a complete Servlet API implementation and test it):

```java
// Inside HmacRequestVerifier:
byte[] body = readBodyWithSizeLimit(request, MAX_SIGNED_BODY_BYTES);
String bodySha256 = sha256Base64(body);
verifyCanonicalRequestAndReplay(request, bodySha256);
Authentication auth = trustedAuthenticationForVerifiedClient(request);

// The wrapper must return those exact bytes via getInputStream/getReader.
HttpServletRequest replayableRequest =
        new ReplayableBodyRequest(request, body);

return new VerifiedHmacRequest(auth, replayableRequest);
```

**Note:** Spring Web's `ContentCachingRequestWrapper` caches bytes as the body is read, but it **does not automatically make an already-consumed body readable again** by the controller via a subsequent `getInputStream()` call. You cannot simply wrap the request in that class and assume downstream reads will work normally. A body-replay wrapper must properly implement `getInputStream`, `getReader`, encoding, and `ServletInputStream` contracts, especially when async/non-blocking I/O is involved.

If the HMAC contract signs only metadata/headers and **does not** sign the body, the verifier may not need to read the body; however, the protection boundary must be explicit: the body content then receives no integrity guarantee from that signature.

### Do Not Alter the Signed Request Before Forwarding

Beyond the body, proxies/gateways can rewrite paths, change query encoding, merge duplicate headers, alter compression, or vary host/scheme. Verifier and client must agree on *which observation point* of the request is canonicalized. After verification, avoid introducing uncontrolled differences between what was verified and what the controller uses.

Trust `Forwarded`/`X-Forwarded-*` only from designated trusted proxies; never use arbitrary client-supplied values to construct signed data. Test vectors should include encoded paths, Unicode/charsets, duplicate queries, duplicate headers, empty bodies, and binary bodies if supported.

## 7. Ensuring Replay Errors Cannot Slip Through `doFilter`

HMAC proves that a request was created by a party holding a valid shared secret and that **signed** fields were not altered, but HMAC itself does not prevent someone from replaying a valid request.

Clients typically send fields such as:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
X-Key-Id: client-42
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: a1b2c3-unique
X-Signature: <HMAC-base64-signature>
Content-Type: application/json

{"itemId":"sku-7","quantity":1}
```

Before continuing, the verifier must check:

- The timestamp is within the allowed window, with an explicit clock skew policy.
- The nonce is unique within the **appropriate key/credential namespace** and lifetime window, avoiding accidentally blocking another client's nonce.
- Marking the nonce as used is **atomic** so two parallel requests with the same nonce cannot both pass.
- `keyId` selects the right valid shared secret version; key rotation must not bypass anti-replay rules.
- The signature is compared in a timing-leak-resistant way and verified against the agreed canonical representation.

Some systems check/reserve nonces before signature verification to mitigate floods, or record them only after a valid signature. Ordering and reservation mechanics must be designed with DoS, race, traffic, and rollback requirements in mind; **regardless of implementation**, a replayed request must never pass verification to reach `chain.doFilter`.

If the nonce store is unavailable, the system must not arbitrarily let requests through to "improve availability." **Fail closed** and return an appropriate service error code (e.g. `503`) via the filter's operational error handling layer. Do not classify an outage as a `403` permission failure or treat a `null` verifier return as success.

Anti-replay also does not replace business **idempotency**: retrying a write operation after a timeout with the old nonce may be rejected, whereas retrying with a new nonce can create duplicate transactions without an idempotency key.

## 8. Where Does Exception Translation Happen?

The HMAC filter and authorization filter answer two different questions:

- `AuthenticationException`: the request lacks valid HMAC credentials. Since the HMAC filter sits before `ExceptionTranslationFilter`, it invokes `AuthenticationEntryPoint` directly and ends the request.
- `AccessDeniedException`: the request has an identity but lacks permission. If thrown in `AuthorizationFilter` downstream of `ExceptionTranslationFilter`, the exception is passed to `AccessDeniedHandler`, returning `403` per the API contract.

Example:

```text
Bad HMAC
  -> HmacAuthenticationFilter
  -> AuthenticationEntryPoint
  -> 401 (chain.doFilter not called)

Valid HMAC, principal lacks orders:read
  -> HmacAuthenticationFilter
  -> chain.doFilter(...)
  -> AuthorizationFilter
  -> AccessDeniedException
  -> ExceptionTranslationFilter / AccessDeniedHandler
  -> 403

Valid HMAC, has orders:read
  -> HmacAuthenticationFilter
  -> chain.doFilter(...)
  -> AuthorizationFilter permits
  -> Controller returns business result
```

For an anonymous principal, `ExceptionTranslationFilter` may translate an `AccessDeniedException` into an authentication challenge via the entry point rather than `403`; this mechanism uses `AuthenticationTrustResolver`, rather than merely checking `Authentication.isAuthenticated()` on the anonymous token.

If filter code writes a response directly, ensure:

- Each error is handled by **only one** responsible handler.
- No response body is written after `sendError` or after the response is committed.
- The chain is not continued after returning an error.
- Secrets, expected signatures, or canonical requests containing sensitive data are never logged.
- Programming or infrastructure bugs are not caught broadly and turned into `401`.

If a custom filter is placed **after** `ExceptionTranslationFilter` in a special design, exception catching and principal-setup ordering may differ. Always verify the actual filter order rather than applying one rule blindly to every ordering.

## 9. Is `return` After `chain.doFilter` Required?

Consider:

```java
// Correct: before/after downstream logic with a clear purpose.
auditStart(request);
chain.doFilter(request, response);
auditFinish(request, response);
```

Here `auditFinish` runs only after the synchronous call returns, or inside `finally` if it must run even when downstream throws. However, with async, downstream may not have finished processing yet. And once the response is committed, post-processing cannot arbitrarily alter status or headers.

A `return` after `chain.doFilter(...)` is **not syntactically mandatory** if it is the last statement in the method. Use `return` when you want to stop subsequent code in a specific branch:

```java
if (isPublicEndpoint(request)) {
    chain.doFilter(request, response);
    return;
}

// Authenticate only if the request is outside the public branch.
authenticateProtectedRequest(request);
```

In `OncePerRequestFilter`, prefer `shouldNotFilter` for skip branches so you do not write unnecessary multiple `doFilter` call paths.

### Avoid Calling Twice

```java
// WRONG: request may execute downstream twice.
if (signatureValid) {
    chain.doFilter(request, response);
}
chain.doFilter(request, response);
```

Two calls can cause double side effects in the controller, produce two responses, or trigger "response already committed" errors. A successfully authenticated request should be **forwarded only once per filter execution**.

### Avoid Forgetting the Call

```java
// WRONG: authentication succeeded, but never forwarded.
Authentication authentication = verify(request);
SecurityContextHolder.getContext().setAuthentication(authentication);
return;
```

If nothing was written to the response and the chain is not called, the request may end empty or hang application logic depending on context. Passing signature verification does not automatically invoke the controller.

### Avoid Writing a Response and Still Continuing

```java
// WRONG: failed request still reaches the controller.
if (!signatureValid) {
    response.setStatus(401);
    response.getWriter().write("Invalid signature");
}
chain.doFilter(request, response);
```

You must invoke the entry point and `return`, or use an equivalent explicitly designed failure-handling mechanism.

## 10. Filter Order, Dispatchers, and Edge Cases

### 10.1. Which Filter Chain Is Selected?

When multiple `SecurityFilterChain` beans exist, Spring Security selects the **first chain matching the request** in configuration order. A chain for `/api/**` and a chain for browsers must be ordered so the API's HMAC check is not accidentally skipped. A route can fall outside any security chain if matchers are misconfigured; write integration tests for sensitive routes.

### 10.2. Async and Error Dispatches

`OncePerRequestFilter` uses a per-request marker to prevent unintended repetition within the same dispatch. By default, filters typically skip subsequent async dispatches and error dispatches; however, servlet containers, dispatcher types, and overrides can alter actual execution. If the application uses `DeferredResult`, `Callable`, `AsyncContext`, or forwards to `/error`, verify context propagation, policy, and response handling under the specific configuration.

Never manually call `chain.doFilter` a second time to "continue" an async request. Async continuation is managed by the Servlet container and Spring's integration layer.

### 10.3. Downstream Exceptions

When `chain.doFilter(...)` throws `IOException` or `ServletException`, let the exception propagate unless the filter genuinely owns handling it. Use `try/finally` for necessary resource cleanup, but do not turn every controller exception into an HMAC error. `SecurityContextHolderFilter` is responsible for clearing the context in the standard chain after the request.

### 10.4. Request/Response Wrappers

If you wrapped the request to preserve the body, the filter must pass **that exact wrapper** down the chain. If the response is wrapped for logging, encryption, compression, or observation, pass the proper response object and obey commit/buffering rules. Any wrapper replacement between verification and the controller must have a clear reason and be tested.

## 11. Testing Chain Continuation and Stopping

Testing only "signature valid/invalid" is not enough. Tests must prove **whether the controller ran**, whether the identity is right, and that downstream receives the verified request body.

| Scenario | Key Assertion |
| --- | --- |
| Valid HMAC, sufficient authority | `chain.doFilter` called exactly once; endpoint succeeds |
| Valid HMAC, insufficient authority | Filter still calls chain exactly once; `AuthorizationFilter` returns `403` |
| Missing signature on HMAC-required API | `401`; downstream does not run |
| Wrong signature or revoked key | `401`; downstream does not run; key state not disclosed |
| Expired timestamp or used nonce | Request blocked before controller |
| Two concurrent requests with same nonce | Never allow both to succeed |
| Public `/api/health` endpoint | Verifier skipped; downstream runs |
| Signed JSON body request | Controller receives exact verified bytes; stream not lost |
| Proxy rewrites URI or signed header | Canonicalization contract holds; mismatch detected |
| Key store/nonce store unavailable | Fail closed; downstream not called |
| Downstream throws `AccessDeniedException` | Not mistakenly caught by HMAC filter; returns `403` when authenticated |
| Filter registered outside security chain or wrong chain matcher | Integration test detects bypassed/repeated route execution |

### 11.1. Unit Test with a Mock Chain

Mockito can verify the exact invocation count of `doFilter` when the verifier is mocked. Minimal example assuming `request` is not `/api/health` and variables are set up by a test fixture:

```java
VerifiedHmacRequest verified =
        new VerifiedHmacRequest(authenticatedPrincipal, request);

when(verifier.verify(request)).thenReturn(verified);

filter.doFilter(request, response, chain);

verify(chain, times(1)).doFilter(same(request), same(response));
```

On the failure branch, the verifier throws `BadCredentialsException` and we verify the entry point is called with no forwarding:

```java
when(verifier.verify(request))
        .thenThrow(new BadCredentialsException("Invalid HMAC"));

filter.doFilter(request, response, chain);

verify(entryPoint, times(1)).commence(
        same(request), same(response), any(AuthenticationException.class));
verifyNoInteractions(chain);
```

This is an illustrative snippet, not a standalone test class: `filter`, `verifier`, `entryPoint`, `chain`, `request`, `response`, and `authenticatedPrincipal` must be initialized in the fixture. When testing `OncePerRequestFilter` with `MockHttpServletRequest`, set the servlet path and dispatch conditions properly so the target branch is hit.

### 11.2. Integration Test Through the Real Security Filter Chain

With `MockMvc` or real HTTP tests, execute the Spring Security filters rather than calling the controller directly. A `403` test must use a **genuinely valid HMAC** whose principal lacks the required authority; attaching a fake signature string will stop the request at `401` and fail to test authorization.

Example expectations:

```java
mockMvc.perform(get("/api/orders/123"))
        .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/health"))
        .andExpect(status().isOk());

// HMAC headers computed from a valid signing fixture for a principal
// lacking orders:read; do not use a fake signature.
mockMvc.perform(signedGetForReadOnlyWrongScope("/api/orders/123"))
        .andExpect(status().isForbidden());

mockMvc.perform(signedGetWithOrdersRead("/api/orders/123"))
        .andExpect(status().isOk());
```

The helpers `signedGetForReadOnlyWrongScope` and `signedGetWithOrdersRead` are implemented by the test fixture. Do not hardcode a single nonce and reuse it across tests expecting success; nonces must be unique or the replay store must be reset per test isolation.

You can attach a counter to a controller/service test double to prove that `401` or replayed requests **produce zero side effects**. For write APIs, add idempotency and post-timeout retry tests.

## 12. Practice: Completing a Safe HMAC Filter

Suppose an API has three endpoints:

| Endpoint | Authentication Rule | Authorization Rule |
| --- | --- | --- |
| `GET /api/health` | HMAC not required | Public |
| `GET /api/orders/{id}` | HMAC required | `orders:read` plus ownership/tenant check |
| `POST /api/orders` | HMAC required, signs body | `orders:write`, anti-replay, and idempotency |

Complete the requirements:

1. Implement `HmacRequestVerifier` with a clear canonical request, key rotation, timestamp check, and atomic nonce store; prepare test vectors for URI/headers/body.
2. Implement a custom `OncePerRequestFilter` with two branches: on authentication success, attach `Authentication` and continue; on failure, invoke the entry point and stop.
3. Configure `SecurityFilterChain` for `/api/**`, proper skip rules for health, and `AuthorizationFilter` authority checks.
4. When a body is present, provide a request wrapper that replays the exact bytes used for signature verification.
5. Verify with `401`, `403`, `2xx`, replay, nonce-store outage, concurrency, and proxy-traversed requests.

**Completion criteria:** On every execution of the HMAC filter, a protected request passes through `chain.doFilter` only after successful authentication; failure paths do not invoke downstream; public requests are skipped via an explicit matcher; request body and identity are preserved for downstream processing; and authorization stages retain the ability to return `403`. Thus, the custom authentication filter integrates properly with Spring Security without breaking the request flow or accidentally letting unverified requests reach business logic.
