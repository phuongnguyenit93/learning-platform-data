# Exception Translation in Spring Security for HMAC Request Authentication

## 1. What Problem Does Exception Translation Solve?

In an API using HMAC (*Hash-based Message Authentication Code*), the client and server share a secret, or manage distinct keys indexed by `keyId`. The client signs a **canonical request** according to an agreed contract; the server reconstructs the exact signed data and verifies the signature. The contract may include HTTP method, URI, selected headers, body hash, timestamp, and nonce. After authentication succeeds, the application must still verify resource access permissions.

A failing request can fall into several categories:

- **Unauthenticated or authentication failed:** missing signature, invalid signature, timestamp outside the acceptance window, already-used nonce, or inactive/revoked key.
- **Authenticated but insufficient permissions:** client holds a valid signature but is not permitted to read reports, write data, or access another tenant's resources.
- **Input/business errors:** malformed JSON, missing required fields, or non-existent resource.
- **Infrastructure errors:** key store or nonce store outage; authentication cannot be reliably verified.

If every error returned `500`, the client would not know whether to fix its signature or request permissions. If every error returned `403`, the system would conflate authentication and authorization. If it returned details like "key exists, but HMAC diverged at byte 18," the API would leak unnecessary information.

**Exception translation** is the mechanism that converts Spring Security's security exceptions into appropriate HTTP actions, primarily via two contracts:

| Scenario | Exception / Decision Point | Typical Response |
| --- | --- | --- |
| No valid identity or authentication failed | `AuthenticationException` | `401 Unauthorized` via `AuthenticationEntryPoint` |
| Unauthenticated access to a protected endpoint | `AccessDeniedException` with anonymous principal | `401 Unauthorized` via `AuthenticationEntryPoint` |
| Authenticated but insufficient permissions | `AccessDeniedException` | `403 Forbidden` via `AccessDeniedHandler` |
| Malformed request independent of authorization | Validation/parsing error | `400 Bad Request` via appropriate error handler |
| Dependent service down | Operational/infrastructure error | Appropriate `5xx` response; do not disguise as "wrong password" |

Key principle: **authentication answers "who is the client?"; authorization answers "what is this client allowed to do?"**. Exception translation decides how failures from those two steps are presented to the HTTP client; it does not compute HMACs and does not decide permissions.

## 2. Spring Security Components

### 2.1. `AuthenticationException`

`AuthenticationException` is the base class for failures in identifying or verifying identity. In an HMAC module, the authentication layer may represent:

- Missing credentials or invalid signature via `BadCredentialsException`.
- Expired credentials via an appropriate `AuthenticationException` subtype, such as `CredentialsExpiredException` when semantically accurate.
- A specialized `InvalidHmacRequestException extends AuthenticationException` if internal categorization is needed; the external response should remain uniform.

Do not include raw shared secrets, full canonical requests containing sensitive data, expected signatures, or `keyId` existence details in messages returned to the client.

### 2.2. `AccessDeniedException`

`AccessDeniedException` represents an access denial decision. For instance, after HMAC verification succeeds, the principal has authority `payments:read` while the endpoint requires `payments:write`.

This is not a signature calculation error. Rather than having the client re-sign, the system must review permission policy, scopes, client–tenant mappings, or the permissions granted to the authenticated identity.

### 2.3. `ExceptionTranslationFilter`

`ExceptionTranslationFilter` is a Spring Security filter that wraps the **downstream** portion of the filter chain and handles `AuthenticationException` or `AccessDeniedException` thrown during its execution.

- On `AuthenticationException`: initiates authentication failure handling using `AuthenticationEntryPoint`.
- On `AccessDeniedException`: uses Spring Security's anonymous/remember-me detection to decide whether to prompt for re-authentication or invoke `AccessDeniedHandler`.
- May interact with `RequestCache` to save the request before starting authentication; this behavior is useful for web login flows but usually unnecessary for stateless HMAC APIs.

`ExceptionTranslationFilter` is not a catch-all for every exception in the application. It does not turn arbitrary `RuntimeException`s into `401`, nor does it catch exceptions thrown **before its position** in the chain.

### 2.4. `AuthenticationEntryPoint` and `AccessDeniedHandler`

`AuthenticationEntryPoint` determines the response when authentication is required: for HMAC REST APIs, typically `401` with a concise JSON body. According to HTTP authentication semantics, a `401` response should include `WWW-Authenticate` with a challenge matching the scheme published by the API. If using a custom scheme like `HMAC`, client and server must agree explicitly on that scheme; there is no universal HMAC scheme that can be assumed automatically.

`AccessDeniedHandler` determines the response when a principal has a valid identity but is denied permission: for APIs, typically `403`. Avoid redirecting to an HTML login page in machine-to-machine communication.

## 3. Filter Placement Determines Who Catches Exceptions

Simplified model for an API using a custom HMAC authentication filter:

```mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityContextHolderFilter"]
    B --> C["HmacAuthenticationFilter: verify signature"]
    C -->|Invalid HMAC| D["AuthenticationEntryPoint: 401"]
    C -->|Valid HMAC| E["AnonymousAuthenticationFilter"]
    E --> F["ExceptionTranslationFilter"]
    F --> G["AuthorizationFilter"]
    G -->|Insufficient permissions, authenticated| H["AccessDeniedHandler: 403"]
    G -->|Unauthenticated and denied| I["AuthenticationEntryPoint: 401"]
    G -->|Permitted| J["Controller / method security"]
```

The diagram illustrates the logical processing path; Spring Security includes many other filters and exact positions may vary by configuration.

A common trap:

```java
// Buggy example: exception may originate before ExceptionTranslationFilter.
protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain) throws ServletException, IOException {

    if (!verifyHmac(request)) {
        throw new BadCredentialsException("Invalid HMAC");
    }

    chain.doFilter(request, response);
}
```

If the HMAC filter is placed before `ExceptionTranslationFilter`, an exception thrown here does not occur inside the portion of the chain wrapped by `ExceptionTranslationFilter`. You cannot assume that filter will convert the exception to `401`. Depending on configuration, the request may hit servlet error handling and produce an inconsistent response, even `500`.

Two valid design approaches are:

1. **The authentication filter handles its own authentication failures:** catch `AuthenticationException` when calling the verifier, clear `SecurityContext`, invoke `AuthenticationEntryPoint`, and terminate the request. This is the approach illustrated below.
2. **Place exception-throwing logic inside the scope wrapped by `ExceptionTranslationFilter`:** do this only after verifying the exact position, interactions with `AnonymousAuthenticationFilter`, and filter ordering. Moving a filter after `ExceptionTranslationFilter` solely to "have errors caught" may alter authentication semantics; test carefully.

Standard filters such as `BasicAuthenticationFilter` and `AbstractAuthenticationProcessingFilter` have their own authentication-failure handling. When building a custom HMAC filter, you must explicitly choose an equivalent mechanism.

## 4. Practical Integration Example: HMAC Filter + 401/403 Responses

Suppose the system protects only `/api/**` with HMAC. An `HmacRequestAuthenticator` component performs:

1. Reading `keyId`, timestamp, nonce, and signature according to **a clear header contract**.
2. Retrieving the valid versioned secret without inferring keys from untrusted inputs.
3. Reconstructing the canonical request according to invariant rules for method, URI, headers, body, and encoding.
4. Checking the time window, verifying the signature via constant-time content comparison, and blocking reused nonces with an atomic store/mark operation.
5. Creating an authenticated `Authentication` containing the server-verified principal and authorities.

This interface separates HMAC verification from exception translation responsibility. The example below focuses on Spring Security; signature computation, anti-replay, and key rotation must be implemented per the module's contract.

```java
@FunctionalInterface
interface HmacRequestAuthenticator {
    Authentication authenticate(HttpServletRequest request)
            throws AuthenticationException;
}
```

The filter routes inbound authentication failures to `AuthenticationEntryPoint`, while leaving authorization errors from downstream filters to `ExceptionTranslationFilter`:

```java
final class HmacAuthenticationFilter extends OncePerRequestFilter {
    private final HmacRequestAuthenticator authenticator;
    private final AuthenticationEntryPoint entryPoint;

    HmacAuthenticationFilter(
            HmacRequestAuthenticator authenticator,
            AuthenticationEntryPoint entryPoint) {
        this.authenticator = authenticator;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        final Authentication authentication;
        try {
            authentication = authenticator.authenticate(request);
            if (authentication == null || !authentication.isAuthenticated()) {
                throw new BadCredentialsException("HMAC authentication failed");
            }
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return; // Do not run controller when unauthenticated.
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        // Placed outside catch block so downstream access errors
        // continue to be handled by ExceptionTranslationFilter.
        chain.doFilter(request, response);
    }
}
```

Notes:

- `authenticator.authenticate()` **must verify** HMAC, timestamp, nonce, key state, and principal before returning a trusted `Authentication`. Merely checking `isAuthenticated()` is no substitute for those steps.
- Do not wrap `chain.doFilter(...)` in the `catch (AuthenticationException)` block above. Catching too broadly can cause the custom filter to unintentionally override downstream error-handling filters.
- Use `SecurityContextHolder.createEmptyContext()` to avoid mutating a shared context. `SecurityContextHolderFilter` clears the context at the end of the request lifecycle in standard Spring Security configurations.
- If any endpoint under `/api/**` permits anonymous access, explicitly specify skipping the HMAC filter for that endpoint (e.g., `shouldNotFilter` with a trusted `RequestMatcher`) or use a separate filter chain. This example requires HMAC across all of `/api/**`.

Consistent response configuration. The body uses `application/problem+json` with constant messages so verification details are never leaked:

```java
@Configuration
class HmacSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            HmacRequestAuthenticator authenticator) throws Exception {

        AuthenticationEntryPoint entryPoint = (request, response, ex) -> {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            // HMAC scheme and realm are part of the custom API contract.
            response.setHeader(
                    HttpHeaders.WWW_AUTHENTICATE, "HMAC realm=\"service-api\"");
            response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
            response.setCharacterEncoding(StandardCharsets.UTF_8.name());
            response.getWriter().write("""
                    {"type":"about:blank","title":"Unauthorized","status":401}
                    """);
        };

        AccessDeniedHandler deniedHandler = (request, response, ex) -> {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
            response.setCharacterEncoding(StandardCharsets.UTF_8.name());
            response.getWriter().write("""
                    {"type":"about:blank","title":"Forbidden","status":403}
                    """);
        };

        HmacAuthenticationFilter hmacFilter =
                new HmacAuthenticationFilter(authenticator, entryPoint);

        return http
                .securityMatcher("/api/**")
                .csrf(csrf -> csrf.disable())
                .sessionManagement(session -> session.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .requestCache(cache -> cache.requestCache(new NullRequestCache()))
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler(deniedHandler))
                .authorizeHttpRequests(authz -> authz
                        .requestMatchers(HttpMethod.GET, "/api/reports/**")
                            .hasAuthority("reports:read")
                        .anyRequest().authenticated())
                .addFilterBefore(
                        hmacFilter, UsernamePasswordAuthenticationFilter.class)
                .build();
    }
}
```

Imports are omitted to focus on the processing flow. Primary types live in `jakarta.servlet.*`, `org.springframework.security.*`, `org.springframework.http.*`, and `java.nio.charset.StandardCharsets`. The sample configuration targets Spring Security 6 with the Jakarta namespace; `HmacRequestAuthenticator` must be provided by the application.

Disabling CSRF in the example is appropriate only for stateless APIs using HMAC in headers, not relying on browser cookies for authentication. If the application also has browser session/login flows, use a separate `SecurityFilterChain` with appropriate CSRF protection. `NullRequestCache` avoids saving requests for login redirects in API flows.

The code above instantiates `HmacAuthenticationFilter` directly inside the security chain. If replaced by a `Filter` bean that Spring Boot auto-registers at the servlet container level, ensure the filter is not registered to run twice outside and inside the Spring Security chain.

## 5. Detailed Analysis of 401 and 403 Branches

### Case A: Missing Signature or Signature Mismatch

Example client request:

```http
GET /api/reports/42 HTTP/1.1
Host: api.example.test
X-Key-Id: client-a
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: nonce-7f3a
X-Signature: <invalid-value>
```

The verifier uses `keyId` to look up the right secret and version, reconstructs the canonical request, detects the invalid signature, and throws `BadCredentialsException`. The filter catches the error, clears the context, and calls the entry point.

Example response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="service-api"
Content-Type: application/problem+json;charset=UTF-8

{"type":"about:blank","title":"Unauthorized","status":401}
```

The client can check its key version, method/URI construction, signed header list, body hash, charset, and timestamp against the specification. The response does not reveal whether the key exists or which side computed which signature.

### Case B: Valid HMAC but Missing Permission

The verifier constructs principal `client-a` with authority `reports:summary:read`. The client calls `GET /api/reports/42`, while the configuration requires `reports:read`. `AuthorizationFilter` rejects the call, raising `AccessDeniedException`. Since the request is already authenticated, `ExceptionTranslationFilter` delegates to `AccessDeniedHandler`, returning:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json;charset=UTF-8

{"type":"about:blank","title":"Forbidden","status":403}
```

Re-signing the same request will not fix missing permissions. The application must update its policy or authority mapping while maintaining ownership/tenant checks at the business layer or via method security.

### Case C: Anonymous Rejected by Authorization

If a request reaches `AuthorizationFilter` without a valid principal in `SecurityContext`, `AnonymousAuthenticationFilter` may attach an anonymous authentication. When `AccessDeniedException` occurs, Spring Security uses `AuthenticationTrustResolver` to determine whether this is an anonymous/remember-me token requiring stronger authentication. If authentication is required, the entry point is invoked and typically returns `401` in this API.

Do not rely solely on `authentication.isAuthenticated()` to distinguish "anonymous vs. valid HMAC client," because an anonymous token in Spring Security can report `isAuthenticated() == true`. Rely on standard trust resolution/authorization mechanisms and the principal created by the trusted verifier.

### Case D: Issues Occurring After the Controller

A request body validation error (`400`), a `404`, or a system error (`5xx`) should not automatically be treated as an `AuthenticationException`. `@ControllerAdvice` and `HandlerExceptionResolver` are normally suited for Spring MVC errors; they do not automatically cover exceptions thrown directly in servlet/security filters prior to entering MVC.

If method security (`@PreAuthorize`) throws `AccessDeniedException`, the outcome also depends on whether the exception is handled inside MVC or propagates out to the security chain. Verify end-to-end that all permission-check points return the same `403` or `401` policy.

## 6. Mapping HMAC Errors: Clear to Clients, Discreet to Attackers

Exception translation must reflect a predefined API policy, especially regarding timestamp/nonce, key rotation, and multi-client/multi-tenant behavior.

| Condition Detected | Proper Classification | Public Response | What Should Be Logged in Security Logs |
| --- | --- | --- | --- |
| Missing credentials on HMAC-required endpoint | Unauthenticated | Generic `401` | Error code `missing_credential`, route, request ID |
| Unknown key, revoked key, or signature mismatch | Authentication failed | Generic `401` | Distinct internal code; do not log secret or expected signature |
| Timestamp outside allowed window | Freshness requirement not met | Usually `401` per HMAC contract | Rounded time delta, server clock, request ID |
| Nonce already used within the same identity namespace and validity window | Replay rejected | Usually `401` per HMAC contract | `replay_detected`, desensitized key ID, request ID |
| Malformed timestamp/header syntax | Malformed request or authentication failure, per contract | Consistent `400` or `401` | Parse error category; avoid echoing sensitive data |
| Valid key, but principal lacks permission for the operation | Authorization | `403` | Principal ID, action, resource/tenant at a safe level |
| Nonce store unresponsive, replay cannot be verified | Service error | Appropriate `503`/`5xx`; fail-safe rejection | Dependency status, trace ID, alert |

There is no universal rule requiring every API to use the exact same status code for timestamp/nonce errors. What matters is defining a clear contract, responding consistently, and testing it. Never return `200` or let the request proceed when signature or replay verification cannot be performed.

Distinguish **internal observability** from **public information**: external callers see only a stable message such as "Unauthorized"; logs can capture structured reasons for operations, while stripping shared secrets, full authorization headers, canonical bodies containing personal data, and expected signature values. Restrict logs by retention and read permissions.

## 7. Special Considerations Behind Gateways or Proxies

An HMAC signature is valid only when the signing side and verifying side agree on **exact bytes or canonical representations**. Proxies/gateways may alter paths, query strings, hosts, schemes, headers, or bodies.

Examples:

- The client signs `/v1/payments?id=7`, but the gateway rewrites it to `/internal/payments?id=7`; the server verifies the rewritten URI even though the contract requires the original URI.
- The gateway compresses/decompresses the body, normalizes JSON whitespace, or changes query encoding; the body hash no longer matches.
- A header appears multiple times or is coalesced by the gateway; the two sides canonicalize differently.
- The application directly trusts client-supplied `X-Forwarded-*` headers, allowing manipulation of verification inputs.

These errors can manifest as `401` identical to a forged signature, yet the root cause is a signing-contract mismatch. Test from the client through **the exact production proxy/gateway chain**, using test vectors covering method, path, query, encoding, headers, body, and key versions. If forwarding headers are used, trust only values provided by an authenticated, trusted proxy configuration; never take arbitrary client-supplied headers as ground truth.

Exception translation only formats the response. It cannot recover a canonical request that has been mutated if the system fails to preserve the necessary data.

## 8. Intentional Testing

Use `MockMvc` or integration tests running through the real security filter chain, with a stubbed/mocked verifier per scenario. Minimum cases:

| Scenario | Outcome to Verify |
| --- | --- |
| Missing HMAC headers | `401`, challenge included if required by contract; controller not invoked |
| Invalid signature or revoked key | `401`, response does not leak key status |
| Expired/future timestamp outside tolerance | `401` or contract code; controller not invoked |
| Replayed nonce | First request may succeed, duplicate is rejected; no race under concurrent sends |
| Valid HMAC, sufficient permissions | Appropriate `2xx` and correct principal/authorities |
| Valid HMAC, insufficient permissions | `403`; not converted into `401` |
| Valid HMAC, unauthorized tenant | `403` or defined resource-concealment policy; no cross-tenant read |
| Error thrown in custom filter before ExceptionTranslationFilter | Handled by entry point, does not become `500` |
| Authorization error from `AuthorizationFilter` | Handled by denied handler with generic response |
| Key/nonce dependency failure | Fail closed; appropriate operational response, never treated as valid HMAC |
| Path/headers/body altered by proxy | Signature verified against contract-compliant canonicalization |
| Web login security chain alongside HMAC API | Web CSRF/session/redirects not overwritten by API config |

Example assertion using Spring Security Test and MockMvc (assuming verifier and endpoint fixtures are configured):

```java
mockMvc.perform(get("/api/reports/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, "HMAC realm=\"service-api\""))
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON));

mockMvc.perform(get("/api/reports/42")
                .header("X-Key-Id", "client-a")
                .header("X-Request-Timestamp", validTimestamp)
                .header("X-Request-Nonce", uniqueNonce)
                .header("X-Signature", validSignatureForClientWithoutPermission))
        .andExpect(status().isForbidden());
```

`validSignatureForClientWithoutPermission` must be a signature properly computed from the fixture; putting a dummy value in the header does not prove the `403` branch. Add tests with real signatures or a verifier test double to verify that the principal and authorities are established before authorization runs.

Specifically verify **idempotency and replay**: nonces that block replay of a signed request are not the same as business-level idempotency keys. A timeout retry may be rejected because the nonce was already used, even if the server already processed the first request; clients need separate retry and idempotency handling per the contract.

## 9. Mistakes to Avoid

1. **Assuming `ExceptionTranslationFilter` catches all exceptions from every filter.** It only handles errors within its downstream scope. Custom HMAC filters placed before it must handle failures explicitly.
2. **Always returning `403` for invalid signatures.** When no valid principal exists yet, this is an authentication failure and normally requires `401`.
3. **Returning `401` for an authenticated principal lacking permission.** This prompts the client to re-sign or rotate keys unnecessarily; `403` clearly communicates an authorization decision.
4. **Catching every `Exception` and turning it into `BadCredentialsException`.** That masks code bugs, key-store failures, nonce-store outages, or connectivity errors, misleading monitoring and causing improper retries.
5. **Trusting self-declared tenant/role data from the client.** HMAC proves possession of the shared secret for the verified credential; permissions and tenants must still be bound to server-side identity/policy.
6. **Returning internal HMAC details to the client.** Never leak secrets, expected signatures, key existence lists, full canonical strings, or detailed reasons why a key was rejected.
7. **Ignoring filter order and double filter registration.** Inspect the actual chain and register the filter only where intended.
8. **Using web login/session settings for an HMAC API.** Machine-to-machine clients expect consistent status codes and JSON, not `302` login redirects or session-cached requests.
9. **Testing only directly against the application.** Proxy rewrites, URI/header normalization, and body mutations are common sources of signature failures in real deployments.

## 10. Suggested Hands-On Exercise

Build a `GET /api/reports/{id}` endpoint requiring a valid, unexpired HMAC-SHA256 signature, an unused nonce, and the `reports:read` authority. Standardize the method, URI, signed headers, and body per the documented contract into test vectors; pin the algorithm and key version in the fixtures.

Execute step by step:

1. Send a request missing `X-Signature` and a request with an invalid HMAC: receive `401`, problem JSON body, and verify the controller is not entered.
2. Send a valid HMAC for a client having only `reports:summary:read`: receive `403`.
3. Send a valid HMAC with `reports:read`: receive `200` data with principal/tenant matching server records.
4. Replay the same timestamp/nonce: receive a rejection response per contract, even when sending two requests concurrently.
5. Simulate a proxy altering path/headers or body: pinpoint the exact canonicalization rule causing the signature mismatch.
6. Simulate an unavailable nonce store: the system fails closed safely, produces full logs/metrics, and does not emit a misleading "invalid password" response.

**Completion criteria:** authentication errors route to `AuthenticationEntryPoint`, authorization errors route to `AccessDeniedHandler`, `401`/`403` mapping is consistent, no sensitive data is leaked, and no unverified HMAC request reaches a business handler. When these hold, exception translation fulfills its role in Spring Security, working alongside HMAC authentication and access control without replacing either.
