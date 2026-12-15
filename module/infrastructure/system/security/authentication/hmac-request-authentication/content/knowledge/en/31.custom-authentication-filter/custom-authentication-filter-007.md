# Rejecting Requests in a Custom Authentication Filter

## 1. Context and Objectives

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the system authenticates HTTP requests using HMAC with a shared secret and a **canonical request** agreed upon by both parties (HTTP method, URI, signed headers, and/or body hash). Beyond signature verification, the system must also control timestamps, nonces, key lifecycles, and request transformations introduced by proxies/gateways.

In the **Custom authentication filter** chapter, the question for this lesson is: **when a request fails authentication requirements, how must the filter reject it so that the request never reaches business logic, returns the proper HTTP status, and leaks no sensitive security information?**

Suppose a partner calls `POST /api/signed/payments` with headers per the contract:

~~~http
POST /api/signed/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a
X-Timestamp: 2026-11-28T03:20:00Z
X-Nonce: 9b90c54a-2c2a-42ab-bdd6-d6bead9e5fb8
X-Signature: <base64-signature-value>

{"amount":125000,"currency":"VND"}
~~~

This example only illustrates the data fields. Canonical request ordering, timestamp format, algorithm, signature encoding, clock skew limits, and which fields are actually signed **must be defined by the HMAC contract**; the server must not arbitrarily infer them from header names.

When the signature is invalid or the nonce has already been used, the payment-creation endpoint must not execute. The filter must terminate processing with a consistent rejection response. Conversely, a validly signed request whose principal lacks permission to create payments will be rejected at the **authorization** step, after authentication has succeeded.

## 2. Who Is Responsible for Rejecting?

A custom authentication filter has three main processing paths:

1. **Skip** if the request does not belong to the endpoint set managed by the filter. Skipping must be based on explicit route configuration; never assume that missing HMAC means the request can be skipped.
2. **Accept authentication** after successfully verifying the key, timestamp, canonical request, signature, and anti-replay condition; place a trusted `Authentication` into `SecurityContext` and forward the filter chain.
3. **Reject** if the request falls under HMAC scope without valid authentication; clear any related authentication context, write an error response, and **`return` immediately** without calling `chain.doFilter(...)`.

~~~mermaid
flowchart TD
    A[HTTP request] --> B{Belongs to HMAC-required API?}
    B -- No --> C[Other configured processing path]
    B -- Yes --> D[Verify credentials and canonical request]
    D -- Missing / wrong / expired / replay --> E[AuthenticationEntryPoint: 401]
    D -- Authentication infrastructure unavailable --> F[Fail closed: 503]
    D -- Valid --> G[Create Authentication and SecurityContext]
    G --> H{Sufficient authority?}
    H -- No --> I[AccessDeniedHandler: 403]
    H -- Yes --> J[Controller / business logic]
    E --> K[No business execution]
    F --> K
    I --> K
~~~

**Fail closed** means that when the signature or nonce uniqueness cannot be verified, the system does not let the request through simply because the authentication mechanism is failing. This does not mean every infrastructure error equals a "wrong password": classify causes to return the appropriate status code.

## 3. Choosing the Right HTTP Status for the Cause

| Situation | Decision Point | Recommended Response | Rationale |
|---|---|---|---|
| Missing `X-Key-Id`, timestamp, nonce, or signature on a signing-required endpoint | HMAC filter | **401 Unauthorized** | Lacks valid authentication |
| Non-existent Key ID, revoked key, signature mismatch, out-of-window timestamp, or reused nonce | HMAC verifier/filter | **401 Unauthorized** | Request could not be authenticated |
| Malformed HMAC header syntax | HMAC filter | **401** per example policy; **400** is also possible if the contract classifies syntax errors separately | Pick a consistent rule and avoid leaking excessive detail |
| Valid signature, authenticated principal lacks `payments:write` | Authorization layer | **403 Forbidden** | Authenticated successfully, but not permitted |
| Unable to reach nonce/key store needed for verification | Verifier/filter | **503 Service Unavailable** (or appropriate server error) | Cannot verify safely; never let through |
| Body size exceeds configured limit | HTTP/container/gateway or size-limit layer | **413 Content Too Large** | Reject oversized payload before expensive processing |
| Rate-limited under an independent policy | Gateway/rate limiter | **429 Too Many Requests** | Reflects throttling, not automatically treated as a bad signature |

In HTTP, **401** indicates the request lacks valid authentication credentials; **403** indicates the server refuses to fulfill the request despite understanding it—typically when the principal is authenticated but lacks authority. The name "Unauthorized" for 401 is easily confused with "lacking permission": in Spring Security design, *authentication* errors and *authorization* errors must be handled in two distinct places.

For 401 responses, HTTP requires the server to send a `WWW-Authenticate` header containing the applicable challenge for the resource. If the API uses a custom-defined HMAC scheme, an agreed challenge such as `WWW-Authenticate: HMAC realm="signed-api"` can be returned; this is a **private contract** of the API and does not automatically make `X-Signature` a universal standard scheme. Clients still need specific documentation on how to sign and transmit headers.

### Information Returned to the Client

A stable generic error is usually sufficient, for example:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="signed-api"

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

Do not return the shared secret, actual canonical string, expected signature, key ID existence status, or detailed reasons like "this nonce appeared at ...". Specific causes can be recorded in access-controlled internal logs with safe error codes, linked via a request/correlation ID.

## 4. Coordinating with Spring Security

Spring Security provides two key mechanisms:

- **`AuthenticationEntryPoint`**: generates the response when valid authentication is missing or invalid, usually 401.
- **`AccessDeniedHandler`**: handles cases where an authenticated principal is denied permission, usually 403.

`ExceptionTranslationFilter` catches `AuthenticationException` and `AccessDeniedException` thrown by **filters running downstream of it**. A custom HMAC filter added via `addFilterBefore(..., UsernamePasswordAuthenticationFilter.class)` typically runs **before `ExceptionTranslationFilter`**, so exceptions thrown directly inside the HMAC filter are not automatically caught by it. Therefore, when using `OncePerRequestFilter` this way, handle authentication failures directly in the HMAC filter by calling `AuthenticationEntryPoint`, or intentionally choose another authentication filter/handler architecture.

`@ControllerAdvice` handles exceptions inside the MVC flow and is not a reliable place to catch exceptions thrown from servlet security filters ahead of the controller.

A proper configuration must guarantee:

- The filter applies only to HMAC-required routes, including requests with **completely missing** credentials.
- Only one place is responsible for writing the rejection response for a given request.
- Authentication failures are stopped before business logic; authorization failures are resolved by the authorization layer.
- The same filter is not accidentally registered twice, such as being both auto-registered as a servlet `Filter` by Spring Boot and added to `SecurityFilterChain`.

## 5. Example Implementation of a Request-Rejecting Filter

Example using Java 17+, Spring Security 6, and Jakarta Servlet. `HmacRequestVerifier` is the contract of the HMAC verification component; this lesson focuses on **how to reject**, because building the canonical request, hashing the body, retrieving keys, and atomically storing nonces must be implemented separately according to the system contract.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public interface HmacRequestVerifier {
    // Success: returns an authenticated Authentication, with authorities
    // loaded from server configuration bound to the client/key, never trusting self-declared values.
    // Invalid credentials: throws BadCredentialsException.
    // Key/nonce store unavailable: throws AuthenticationServiceException.
    Authentication authenticate(HttpServletRequest request)
            throws AuthenticationException;
}
~~~

A small response writer keeps the entry point, denied handler, and infrastructure error responses consistent:

~~~java
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class HmacProblemResponses {
    private HmacProblemResponses() {}

    public static void write(HttpServletResponse response, int status)
            throws IOException {
        if (response.isCommitted()) {
            return; // Cannot change HTTP status once headers/body have been sent.
        }

        final String body = switch (status) {
            case 401 -> "{\"type\":\"about:blank\",\"title\":\"Unauthorized\",\"status\":401}";
            case 403 -> "{\"type\":\"about:blank\",\"title\":\"Forbidden\",\"status\":403}";
            case 503 -> "{\"type\":\"about:blank\",\"title\":\"Service Unavailable\",\"status\":503}";
            default -> throw new IllegalArgumentException("Unsupported status");
        };

        response.resetBuffer();
        response.setStatus(status);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType("application/problem+json");
        response.setHeader("Cache-Control", "no-store");
        if (status == 401) {
            // The HMAC scheme must be defined by the API in its HTTP contract.
            response.setHeader("WWW-Authenticate", "HMAC realm=\"signed-api\"");
        }
        response.getWriter().write(body);
    }
}
~~~

The filter below catches exceptions only during the **verification phase**. Placing `chain.doFilter` outside the `catch` block is intentional: if a downstream authorization filter raises an error, Spring Security's exception-handling mechanism still translates it with proper semantics.

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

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
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        final Authentication authentication;
        try {
            authentication = verifier.authenticate(request);
            if (authentication == null || !authentication.isAuthenticated()) {
                throw new BadCredentialsException("Invalid HMAC authentication");
            }
        } catch (AuthenticationServiceException unavailable) {
            // Example: nonce store failing; replay cannot be verified.
            SecurityContextHolder.clearContext();
            HmacProblemResponses.write(
                    response, HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        } catch (AuthenticationException rejected) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, rejected);
            return;
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);
        try {
            chain.doFilter(request, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

Key details to review carefully:

1. **Never call `chain.doFilter` after rejecting.** Both `catch` branches execute `return`; the controller never runs for that request.
2. **Never collapse every exception into 401.** Infrastructure outages are identified separately (`AuthenticationServiceException` by this example's convention), fail closed, and return 503. Programming bugs or other system errors must be handled as server errors with proper observability and alerts.
3. **Never use client data to elevate permissions.** A successful `Authentication` must carry a principal/authorities verified against trusted server-side data.
4. **Never swallow exceptions from downstream filters.** Only failures from the HMAC verifier are translated into authentication failures here.
5. **Manage `SecurityContext` per request.** The example uses stateless sessions, creates an empty context, and clears it after the filter chain finishes to prevent leaking authentication onto subsequent requests reusing the thread.

### Wiring into SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
public class SignedApiSecurityConfig {
    @Bean
    SecurityFilterChain signedApiChain(
            HttpSecurity http,
            HmacRequestVerifier verifier) throws Exception {

        AuthenticationEntryPoint entryPoint =
                (req, res, ex) -> HmacProblemResponses.write(res, 401);
        AccessDeniedHandler deniedHandler =
                (req, res, ex) -> HmacProblemResponses.write(res, 403);

        return http
                .securityMatcher("/api/signed/**")
                .sessionManagement(sm -> sm
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                // Example specifically for machine-to-machine APIs not using cookie sessions.
                .csrf(csrf -> csrf.disable())
                .exceptionHandling(ex -> ex
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler(deniedHandler))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.POST, "/api/signed/payments")
                        .hasAuthority("payments:write")
                        .anyRequest().authenticated())
                .addFilterBefore(
                        new HmacAuthenticationFilter(verifier, entryPoint),
                        UsernamePasswordAuthenticationFilter.class)
                .build();
    }
}
~~~

In this example, `securityMatcher` scopes the entire chain to `/api/signed/**`, so the filter in that chain only processes that endpoint set. If an application has multiple `SecurityFilterChain` beans, explicitly configure their order and the chains handling remaining routes. Do not automatically disable CSRF on endpoints using browser cookies; disabling it here is appropriate only under the assumption of a **stateless, machine-to-machine API not relying on cookies for authentication**.

In production, centralize `AuthenticationEntryPoint`, `AccessDeniedHandler`, correlation ID generation, and error formatting across related authentication paths so clients receive consistent responses.

## 6. Rejecting at Each Step of HMAC Verification

HMAC is more than comparing two signature strings. The verifier should produce strict outcomes in an intentional order:

1. **Validate inputs and resource bounds.** Accept only defined headers, encodings, lengths, and algorithms; bound the body before buffering/hashing; reject ambiguous header or path representations. Normalization of query, path, headers, and body must match the signing contract exactly.
2. **Identify a usable key.** Look up the key by key ID within the defined client/tenant scope; verify active status, rotation, and expiration policy. A client-sent key ID does not by itself prove the client's identity.
3. **Validate timestamp.** Parse strictly in the expected format and check the time window against the server clock, e.g. ±5 minutes **if the contract specifies that value**; invalid, missing, or stale values fail authentication.
4. **Recompute HMAC.** Build the exact canonical request from the server-defined representation, using the secret bound to the key; compare signature bytes with a **constant-time** comparison instead of ordinary string equality. In Java, `MessageDigest.isEqual(expected, provided)` can be used after valid decoding.
5. **Prevent replay.** After a valid signature, perform an **atomic insert-if-absent** for the nonce scoped to client/key with an expiration covering the timestamp window; reject if the nonce already exists. Separating check and write introduces a race condition under concurrent requests.
6. **Build a trusted principal.** Only after all checks succeed, map the key/client to authorities from server configuration. Access permissions are still evaluated separately.

For credential failures, return a generic 401 response rather than publicly distinguishing "unknown key," "bad MAC," "expired key," or "reused nonce"; the server should still distinguish these categories in internal observability metrics.

Situations easily overlooked:

- **Proxy/gateway rewrites path or headers:** if the client signs `/api/v1/payments` while the backend inspects `/payments`, the signature will fail. Establish a trusted source for path/host, normalize consistently at the gateway boundary, and test end-to-end. Never trust arbitrary `X-Forwarded-*` headers from the Internet.
- **Body already read:** if a filter consumes the input stream without re-providing the body to the controller, valid requests still fail business logic. When reading the body is required, use a wrapper that truly supports input-stream replay with size bounds; `ContentCachingRequestWrapper` alone does not guarantee the controller can re-read an already-consumed stream.
- **Key rotation:** accept keys still in their transition window according to configured key ID and validity; revoked keys must be rejected, and never "fall back" to trying arbitrary secrets until one matches.
- **Nonce store disconnected:** never skip anti-replay to let requests continue. Return 503 and alert on the outage; consider `Retry-After` when there is a solid basis for recovery time.
- **Valid signature but insufficient permissions:** return 403 at the authorization layer. A signature proves possession of the secret under the contract; it does not automatically grant permission to call every API.
- **Legitimate retry after network error:** reusing the same nonce may be treated as a replay. Clients need a mechanism to generate a fresh nonce and, specifically for writes, idempotency keys/retry semantics designed independently from the HMAC nonce.

## 7. Testing Rejection Behavior

Critical tests must verify both the **HTTP response** and that **business logic was not invoked**. Asserting status 401 alone is insufficient if the filter inadvertently called the controller first.

| Test Case | Expected Result |
|---|---|
| Missing all HMAC headers on a signing-required route | 401, challenge per contract, controller not called |
| Wrong signature or single-byte change in signed body | 401; zero business effects |
| Timestamp too old or exceeding allowed skew | 401; zero business effects |
| Resending the same nonce after a valid request | First succeeds if authorized; subsequent gets 401 |
| Two concurrent requests using the same validly signed nonce | At most one request passes the atomic nonce check |
| Rotating key and revoked key | Key within allowed window works; revoked key gets 401 |
| Valid HMAC but missing `payments:write` | 403 from `AccessDeniedHandler` |
| Nonce infrastructure unavailable | 503; business logic does not run, replay check not skipped |
| Gateway modifies signed path/header | Behavior follows agreed canonical contract; no "skip signature mode" |
| Body exceeds limit | 413 or agreed limit response, no unbounded buffering |
| Public endpoint outside signing chain | Not blocked by HMAC filter; proceeds through applicable security chain |

Example using MockMvc (assuming Spring Security test setup and mocked `verifier`/`paymentService`):

~~~java
given(verifier.authenticate(any()))
        .willThrow(new BadCredentialsException("Invalid signature"));

mockMvc.perform(post("/api/signed/payments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"amount\":125000}"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string("Cache-Control", "no-store"))
        .andExpect(header().string(
                "WWW-Authenticate", "HMAC realm=\"signed-api\""));

verifyNoInteractions(paymentService);
~~~

For real integration tests, do not only mock the verifier: use the same signature test vectors on client and server, fix the clock in tests, test signature comparison, concurrent nonce storage, key updates, and requests passing through a proxy/gateway setup as close to production as possible.

## 8. Logging, Operations, and Common Implementation Mistakes

**Logging and metrics:** you may log the request ID, route template, masked or safely hashed key/client ID, rejection reason category, received timestamp, elapsed time, and response status. Do not log shared secrets, raw signature headers, canonical requests containing sensitive data, payment bodies, or raw nonces without a legitimate need and proper protection policies. Monitor 401/403 rates, replays, clock skew, nonce-store errors, and verification latency to distinguish attacks from integration bugs.

**Do not send errors twice:** after calling `AuthenticationEntryPoint.commence(...)` or writing a 503 response, `return`. If the response is already committed, do not attempt to set status/headers again. Control servlet error dispatches so you do not inadvertently overwrite an error response or repeat authentication.

**Do not return 403 for a bad signature:** when identity has not been verified, it is an authentication failure. Conversely, do not label every `AccessDeniedException` as a "bad signature" when the principal is valid.

**Do not skip a route just because signature is missing:** which paths are protected is a server-side decision. If certain endpoints do not need HMAC (such as health checks), declare a separate matcher/chain; never use logic like "if the header is absent, let it pass."

**Do not pass raw verifier errors out over HTTP:** exception messages or stack traces may contain key IDs, canonical strings, or internal paths. Use generic client responses and send diagnostic details to access-controlled logging channels.

**Do not treat a signature as authorization:** the filter authenticates the request, then authority/ownership/tenant policies decide whether the request may perform the business operation. In multi-tenant systems, the authenticated principal must be bound to the tenant/resource; never take a tenant from the request and assume it is authorized.

## 9. Implementation Checklist

- [ ] HMAC-required endpoints are clearly defined in `SecurityFilterChain`.
- [ ] Missing/invalid headers, invalid keys, expired timestamps, bad signatures, and replays stop the chain with a consistent 401 response.
- [ ] 401 responses include `WWW-Authenticate` per contract without disclosing secrets or unnecessary internal differences.
- [ ] Key/nonce backend failures do not bypass authentication; they are logged and return an appropriate server error.
- [ ] Valid requests create an `Authentication` from server-side data; missing authorities are handled as 403.
- [ ] Canonical request verification matches client/gateway; body reads are safe and size-bounded.
- [ ] Nonces are checked and stored atomically; key rotation and revocation are tested.
- [ ] Tests prove all rejected branches skip business execution; tests cover retries, concurrency, and proxies.
- [ ] Logs/metrics provide sufficient diagnostics while stripping credentials and sensitive data.

**Key takeaway:** a properly designed custom authentication filter creates a **hard stop boundary** for unauthenticated requests. For HMAC, that boundary encompasses the canonical signature, timestamp, nonce, key lifecycle, and verification outages; beyond the authentication boundary, the system must still enforce authorization independently.
