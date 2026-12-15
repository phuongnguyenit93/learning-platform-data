# OncePerRequestFilter in Spring MVC: Authenticating HTTP Requests with HMAC

## 1. Context and Objectives

In service-to-service integrations, a client sends an HTTP request accompanied by an HMAC signature generated from a shared secret and a canonical request. The server must verify the signature, key identity, timestamp, nonce, and key rotation status before allowing the request into business APIs. If authentication succeeds, Spring Security must receive an `Authentication` containing a trusted principal and authorities to evaluate access permissions.

Spring Web's `OncePerRequestFilter` helps build a servlet filter with a mechanism to avoid duplicate execution during a single request processing cycle under Servlet dispatch rules. It is the right tool to place the HMAC authentication step at the boundary between HTTP and Spring Security, before `DispatcherServlet` routes the request to a controller.

This lesson belongs to the **Spring MVC integration** chapter, covering the topic **`OncePerRequestFilter`**, in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`.

After this lesson, learners will be able to:

- Explain the position of `OncePerRequestFilter` in Spring MVC, the Servlet Filter Chain, and the Spring Security Filter Chain.
- Implement `doFilterInternal()` to read HMAC-signed requests, pass evidence to `AuthenticationManager`, populate `SecurityContext`, and handle authentication errors.
- Understand the exact limits of "once", especially with `REQUEST`, `ASYNC`, and `ERROR` dispatches.
- Design request body wrappers, canonicalization, timestamp/nonce checks, and proxy/gateway integration.
- Distinguish authentication from authorization, verify filter execution paths, and avoid double filter registration.

## 2. What Is `OncePerRequestFilter`?

`OncePerRequestFilter` is an abstract class in package `org.springframework.web.filter`. It extends `GenericFilterBean` and provides a pre-implemented `doFilter(...)` method that manages a request attribute marking whether the filter is currently applied or has already been applied in the current dispatch.

Developers typically only need to override:

```java
public class ExampleFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        // Process logic within the filter's scope.
        filterChain.doFilter(request, response);
    }
}
```

The superclass automatically checks and manages an `ALREADY_FILTERED`-style marker via a request attribute. The marker is typically set before `doFilterInternal()` and cleared in a `finally` block after processing completes; the attribute name is derived from the filter name. As a result, the same filter will not accidentally enter `doFilterInternal()` a second time when the filter chain is invoked nested while the marker remains active.

**"Once" does not mean an HTTP request executes the filter strictly once under every circumstance.** The Servlet container can redispatch a request across different phases, particularly for async or error handling. By default, `OncePerRequestFilter` skips async/error dispatches; when configured to participate in those dispatches, the filter may run again in a separate dispatch. It also does **not** provide a mechanism to detect replayed HMAC requests over the network: that is the responsibility of timestamp/nonce checks in the verifier.

| Component | Processing phase | Role when protecting an HMAC API |
| --- | --- | --- |
| Servlet Filter / `OncePerRequestFilter` | Before or after `DispatcherServlet` per filter chain | Block unauthenticated requests before the controller |
| Spring Security `FilterChainProxy` | Selects and runs the matching `SecurityFilterChain` | Coordinates authentication and authorization filters |
| `AuthenticationManager` / `AuthenticationProvider` | When the filter requests authentication | Verifies HMAC evidence, builds authenticated identity |
| `HandlerInterceptor` | During Spring MVC handler processing | Handler-related logic; does not replace security filters for core authentication |
| Controller / Service | After passing filters and authorization | Executes business logic and checks tenant/ownership |

`OncePerRequestFilter` is a **servlet request-processing mechanism**, whereas computing HMAC, granting authorities, or preventing replay are responsibilities implemented by application components.

## 3. Request Flow in Spring MVC and Spring Security

For an API that only accepts HMAC-signed requests, the desired flow is:

```mermaid
flowchart TD
    A["Client HTTP request + HMAC headers"] --> B["Servlet container"]
    B --> C["DelegatingFilterProxy / FilterChainProxy"]
    C --> D["HmacOncePerRequestFilter"]
    D --> E["Parser: signed headers + canonical request"]
    E --> F["AuthenticationManager / Hmac Provider"]
    F --> G{"Signature, timestamp, nonce, key valid?"}
    G -- "No" --> X["AuthenticationEntryPoint: 401"]
    G -- "Yes" --> H["Server-sourced Principal and GrantedAuthority"]
    H --> I["SecurityContextHolder"]
    I --> J{"AuthorizationFilter: sufficient authority?"}
    J -- "No" --> Y["403 Forbidden"]
    J -- "Yes" --> K["DispatcherServlet"]
    K --> L["Controller / Service"]
    L --> M{"Valid tenant and data scope?"}
    M -- "No" --> N["403 or 404 per policy"]
    M -- "Yes" --> O["Execute business logic"]
```

Example authorization contract for an order service:

| Client after HMAC authentication | Server-assigned tenant | Authority | Permitted request |
| --- | --- | --- | --- |
| `reporting-client` | `tenant-a` | `ORDER_READ` | `GET /integrations/orders/{id}` belonging to tenant A |
| `fulfillment-client` | `tenant-b` | `ORDER_READ`, `ORDER_WRITE` | Read and create orders belonging to tenant B |

Client `reporting-client` can validly sign `POST /integrations/orders` and still receive `403` because it lacks `ORDER_WRITE`. The filter must distinguish **identity/integrity authentication** from **authorization** and must never grant administrative roles simply because a signature is valid.

## 4. Preparing the HMAC Contract Before Writing the Filter

A filter cannot verify signatures reliably if the client and server have not agreed on how to construct the canonical request.

**Illustrative example of an application-specific signing contract**:

```text
POST
/integrations/orders?source=partner
x-key-id:key-2026-11
x-timestamp:2026-11-28T03:15:00Z
x-nonce:2f4b7c90
sha256-body:<lowercase-hex-sha256-of-raw-body>
```

To use the structure above, both parties must explicitly document:

1. Uppercase method per specification; how path and query are represented for signing, and whether percent-encoding or parameter order is normalized.
2. Which headers are signed, how header name casing, whitespace, and repeated values are normalized.
3. Whether the body is signed as raw bytes or a digest of raw bytes, the hash algorithm, and rules for empty bodies.
4. Line endings, UTF-8 encoding, field ordering, and whether key ID, timestamp, and nonce are covered by the signature.
5. Signature format (e.g., Base64), MAC algorithm (e.g., HMAC-SHA-256), and request size limits.
6. How to handle proxy/gateway rewrites of path, query, `Host`, forwarded headers, or body; which side is allowed to normalize signed fields.

Systems should sign critical elements such as the HTTP method, request-target, and body digest to prevent tampering with the operation or payload in transit. Timestamp and nonce must be included in the signed data if they are used for replay protection. Never use `request.toString()` or re-serialized JSON as canonical bytes.

Example HMAC headers are **an application convention**, not headers mandated by Spring Security:

```http
POST /integrations/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: key-2026-11
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: 2f4b7c90
X-Signature: <base64-hmac>

{"orderId":"O-17","amount":125000}
```

`X-Key-Id` only tells the verifier which key was **declared by the client**; it does not prove the client possesses the secret. Key/secret status must be verified against the server registry. Keys undergoing rotation need validity windows, revocation timestamps, and trusted mappings to clients/tenants.

## 5. Designing Responsibility Boundaries

A custom HMAC filter should keep HTTP coordination concise and testable:

| Component | Primary responsibility | What to avoid |
| --- | --- | --- |
| `HmacRequestParser` | Read headers, canonicalize signed data and body, produce untrusted evidence | Deriving permissions from headers |
| `HmacVerifier` | Look up valid key, compute MAC, compare signature, validate time/nonce | Trusting key ID as an authenticated identity |
| `HmacAuthenticationProvider` | Call verifier, look up policy, return authenticated `Authentication` | Granting `ROLE_ADMIN` by default |
| `HmacOncePerRequestFilter` | Read request, call manager, set `SecurityContext`, handle `401` | Embedding business policies in the filter |
| `SecurityFilterChain` | Select protected APIs, order filters properly, enforce authorities | Leaving endpoints `permitAll` by default |
| Service/repository | Enforce tenant, ownership, and data state checks | Relying on caller-supplied tenant query params |

Minimal Java contract for the filter side:

```java
// Only evidence to verify, not yet an authenticated identity.
public record HmacSignedInput(
        String keyId,
        String timestamp,
        String nonce,
        byte[] canonicalRequest,
        byte[] providedSignature) {

    public HmacSignedInput {
        canonicalRequest = canonicalRequest.clone();
        providedSignature = providedSignature.clone();
    }

    @Override
    public byte[] canonicalRequest() {
        return canonicalRequest.clone();
    }

    @Override
    public byte[] providedSignature() {
        return providedSignature.clone();
    }
}

// Parser must throw AuthenticationException if evidence is invalid.
public interface HmacRequestParser {
    HmacSignedInput parse(HttpServletRequest request);
}

// Wrapper ensures parser and controller read the exact same received bytes.
public interface ReplayableRequestFactory {
    HttpServletRequest wrap(HttpServletRequest request) throws IOException;
}
```

`ReplayableRequestFactory` is an application abstraction; its implementation must bound body size and provide content replay to downstream layers. The types in the illustrative example use Java `record` and the `jakarta.servlet.*` Servlet API, matching modern Spring Framework/Spring Security versions.

## 6. Example `OncePerRequestFilter` Implementation for HMAC Authentication

The following example intentionally places HMAC verification inside `AuthenticationManager`. `HmacAuthenticationToken` has two factories:

- `unauthenticated(HmacSignedInput)` creates a token with `isAuthenticated() == false` for the manager/provider to verify.
- `authenticated(principal, authorities)` is called only by the provider after validating signature, timestamp, nonce, key, and client policy.

The filter must never mark the input token as authenticated on its own.

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacOncePerRequestFilter extends OncePerRequestFilter {

    private final ReplayableRequestFactory bodyFactory;
    private final HmacRequestParser parser;
    private final AuthenticationManager authenticationManager;
    private final AuthenticationEntryPoint entryPoint;

    public HmacOncePerRequestFilter(
            ReplayableRequestFactory bodyFactory,
            HmacRequestParser parser,
            AuthenticationManager authenticationManager,
            AuthenticationEntryPoint entryPoint) {
        this.bodyFactory = bodyFactory;
        this.parser = parser;
        this.authenticationManager = authenticationManager;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Wrapper bounds body size and ensures the controller can still read the body.
        HttpServletRequest replayableRequest = bodyFactory.wrap(request);

        Authentication authenticated;
        try {
            HmacSignedInput signed = parser.parse(replayableRequest);
            Authentication candidate =
                    HmacAuthenticationToken.unauthenticated(signed);

            authenticated = authenticationManager.authenticate(candidate);
            if (authenticated == null || !authenticated.isAuthenticated()) {
                throw new BadCredentialsException("Invalid HMAC request");
            }
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex); // 401
            return;
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authenticated);
        SecurityContextHolder.setContext(context);
        try {
            chain.doFilter(replayableRequest, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

**Meaning of the key steps:**

1. `bodyFactory.wrap(request)` creates a request shared between the parser and controller, preventing the parser from exhausting `InputStream` and leaving the controller with an empty body. The factory must enforce resource limits; requests exceeding the limit should be handled as `413 Payload Too Large` or an equivalent response.
2. The parser extracts evidence from the request. Client-supplied data at this point is **untrusted**.
3. `authenticationManager.authenticate(...)` delegates to the appropriate provider. The provider verifies the HMAC and returns an authenticated token with server-determined principal and authorities.
4. If `AuthenticationException` is thrown, the filter clears the context, calls `AuthenticationEntryPoint`, and stops the chain. Invalid signatures or reused nonces must not reach the controller.
5. On success, the filter creates a fresh `SecurityContext` and stores the authentication in it. `try/finally` ensures the context is cleared when synchronous processing completes, even if the controller throws an error.

This is a core integration example, **not standalone runnable source**: the application must implement `ReplayableRequestFactory`, `HmacRequestParser`, `HmacAuthenticationToken`, and the provider. If the wrapper detects an invalid body or I/O error before building the token, map that exception to an appropriate HTTP code; do not arbitrarily turn every system error into `401`.

Why call `entryPoint.commence(...)` manually inside the filter? Custom filters are often placed **before** Spring Security's `ExceptionTranslationFilter`, so authentication errors thrown directly inside the filter may not be caught by `ExceptionTranslationFilter`. Handling authentication failures right at the filter ensures consistent `401` responses. Do not wrap `chain.doFilter(...)` in the same `catch (AuthenticationException)` block if doing so would mistakenly intercept errors from downstream filters/layers.

## 7. What Must `AuthenticationProvider` Check for the Filter to Be Safe?

`OncePerRequestFilter` does not itself provide cryptographic security. An `AuthenticationProvider` receiving an unauthenticated token must verify at minimum:

1. **Key lookup:** `keyId` exists, is neither expired nor revoked, and is within an allowed key-rotation version. The registry determines `clientId`, `tenantId`, and secret; never trust header-declared identity independently.
2. **Canonical request:** the server builds the exact bytes specified by the signing contract. Method, request-target, signed headers, timestamp/nonce, and body digest must match between client and server. Critical fields must be covered by the signature.
3. **HMAC:** compute the MAC using the shared secret and right algorithm, decode the signature in the specified format, and compare using an operation resistant to timing discrepancies. Never log secrets, full MACs, or sensitive data.
4. **Timestamp:** check clock skew against the configured window and reject stale requests or far-future timestamps.
5. **Nonce:** atomically record uniqueness scoped by client/key and relevant domain, with a TTL covering the acceptance window. Multi-instance systems require a shared anti-replay store.
6. **Policy:** load authorities from the server configuration for the **authenticated** client/tenant; never take self-declared permissions from HTTP headers or body.

Example converting the verified result into `Authentication`:

```java
// Assumes verifier has validated HMAC, timestamp, nonce, and key.
VerifiedHmacClient verified = verifier.verify(signedInput);

// Policy store returns only active client/tenant records.
ClientPolicy policy = policyStore.requireActive(
        verified.clientId(), verified.tenantId());

List<GrantedAuthority> authorities = policy.permissions().stream()
        .map(name -> (GrantedAuthority) new SimpleGrantedAuthority(name))
        .toList();

Authentication result = HmacAuthenticationToken.authenticated(
        new HmacPrincipal(verified.clientId(), verified.tenantId()),
        authorities);
```

`VerifiedHmacClient`, `ClientPolicy`, `HmacPrincipal`, and `policyStore` are application domain implementations. The snippet illustrates the provider's responsibility and does not replace a real `HmacVerifier`.

**Distinguishing security decisions:** a valid HMAC answers "was this request properly signed by the holder of a valid key and not replayed?"; `GrantedAuthority` and tenant checks answer "is that client authorized to perform this operation on this resource?"

## 8. Registering the Filter in the Right Place in `SecurityFilterChain`

For Spring Security 6.x, recommended configuration for an integration API:

```java
@Bean
SecurityFilterChain hmacSecurityChain(
        HttpSecurity http,
        HmacOncePerRequestFilter hmacFilter) throws Exception {
    return http
            .securityMatcher("/integrations/**")
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.GET, "/integrations/orders/**")
                        .hasAuthority("ORDER_READ")
                    .requestMatchers(HttpMethod.POST, "/integrations/orders")
                        .hasAuthority("ORDER_WRITE")
                    .anyRequest().denyAll())
            .addFilterBefore(
                    hmacFilter, UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

`securityMatcher("/integrations/**")` scopes the chain to endpoints requiring HMAC; another chain is needed for any remaining endpoints if the application serves additional APIs or web pages. `addFilterBefore(...)` places the custom filter inside the Spring Security chain before authorization checks. `STATELESS` suits machine-to-machine APIs that do not use session cookies to maintain authentication.

Only disable CSRF on the chain once you have verified that the authentication flow is machine-to-machine and does not rely on cookies automatically attached by a browser. Cookie/session-based web applications require their own CSRF policy.

**Avoid running the filter twice due to duplicate registration:**

In Spring Boot, a servlet `Filter` declared as a bean can be automatically registered with the servlet container. If that same bean is also added via `http.addFilterBefore(...)`, the filter may appear in two different chains, causing unpredictable behavior. One way to disable automatic servlet registration:

```java
@Bean
FilterRegistrationBean<HmacOncePerRequestFilter> hmacRegistration(
        HmacOncePerRequestFilter filter) {
    FilterRegistrationBean<HmacOncePerRequestFilter> registration =
            new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
```

This applies if `HmacOncePerRequestFilter` is managed as a Spring Boot bean. `FilterRegistrationBean` is in `org.springframework.boot.web.servlet`. If the filter is instantiated only during security chain configuration and has no standalone servlet registration, this registration bean is unnecessary.

**Do not rely on the `already filtered` marker to mask double registration.** Two registrations may exist at different chain levels or use different filter names/instances. Always verify the actual filter order and registration locations.

## 9. `shouldNotFilter()` and Excluded Scope

`OncePerRequestFilter` allows overriding `shouldNotFilter(HttpServletRequest)` to skip certain requests. For example, if the filter operates at a broad servlet scope:

```java
@Override
protected boolean shouldNotFilter(HttpServletRequest request) {
    return !request.getRequestURI().startsWith(
            request.getContextPath() + "/integrations/");
}
```

This is only an example of application-level path matching. In applications with multiple security chains, prefer `securityMatcher(...)` and consistent access rules to reduce the risk of missing paths, methods, or prefixes. Behind a proxy, verify the exact path observed by the backend.

**Never skip authentication merely because `X-Signature` is absent.** For endpoints requiring HMAC, a missing or invalid header must be treated as an authentication failure and halt the request. If `shouldNotFilter()` is used for health checks or public endpoints, those endpoints must have an explicit server-side public policy.

## 10. Async, `ERROR` Dispatch, and the Meaning of "Once"

The Servlet API defines multiple `DispatcherType` values. `OncePerRequestFilter` provides two important methods:

```java
@Override
protected boolean shouldNotFilterAsyncDispatch() {
    return true; // Default: skip ASYNC dispatch
}

@Override
protected boolean shouldNotFilterErrorDispatch() {
    return true; // Default: skip ERROR dispatch
}
```

| Dispatch type | What happens | Notes for HMAC filter |
| --- | --- | --- |
| `REQUEST` | Initial entry into the servlet chain | Authenticate HMAC before controller and authorization |
| `ASYNC` | Servlet redispatches after asynchronous processing | Skipped by default; do not assume the verifier will re-run |
| `ERROR` | Container dispatches to error handling | Skipped by default; avoids overwriting original error codes or creating loops |
| `FORWARD` / `INCLUDE` | Internal dispatches within the servlet container | Depends on filter/chain mappings and marker; test if the app uses them |

If you override either method to return `false` to participate in `ASYNC` or `ERROR`, the filter may be invoked on the new dispatch. That decision must align with the servlet dispatcher mappings of the filter/chain; overriding the method alone does not guarantee the container invokes the filter on that dispatch. For nested error dispatches, the class provides the `doFilterNestedErrorDispatch(...)` hook for cases where the container re-enters `ERROR` while the marker still exists.

For **standard stateless HMAC APIs**, you should normally verify on the initial `REQUEST` dispatch and not recompute the signature on every async/error dispatch. If async code needs the identity, use Spring Security's appropriate `SecurityContext` propagation mechanisms or pass the verified principal explicitly to that task. Never store `SecurityContextHolder` from one thread and assume it automatically appears on another.

Crucially: `OncePerRequestFilter` **does not block replay across two separate HTTP requests**. Two requests sent with the same signature/nonce are two distinct requests at the servlet level. Nonce/timestamp validation in the verifier must reject the second request.

## 11. Reading the Body Without Breaking the Spring MVC Flow

This is a very common integration bug when signing request bodies:

```java
byte[] body = request.getInputStream().readAllBytes();
// Passing the raw request down to the controller means
// @RequestBody may have no bytes left to read.
filterChain.doFilter(request, response);
```

`HttpServletRequest.getInputStream()` is normally a single-consumption stream. If the filter reads it completely to compute the body hash, a controller using `@RequestBody` may receive an empty body or a mapping error.

Solution:

1. Enforce a body size limit before reading, and reject requests exceeding the limit per API policy.
2. Use a request wrapper that stores the body bytes in bounded memory or an appropriate streaming solution. The wrapper must serve `ServletInputStream`/`getReader()` from the copied bytes whenever downstream layers read.
3. Have both the parser and controller use **that exact wrapper** via `filterChain.doFilter(wrappedRequest, response)`.
4. Hash directly over the received bytes per the signing contract; do not parse JSON and re-serialize it, as key order, whitespace, or encoding can alter the signed data.
5. For large uploads, consider a hash/stream-based signing protocol with clear rules instead of buffering the entire body in RAM.

Spring Web's `ContentCachingRequestWrapper` caches bytes **that have been read**, but by itself does not ensure the controller can re-read the body after the filter has consumed the stream. When multiple reads are required, implement a wrapper with an explicit replay stream and test it with `@RequestBody`.

If a proxy/gateway can decompress, normalize JSON, or add/change paths/headers before the backend, you must specify **which byte representation** is signed and verified. In particular, never trust `X-Forwarded-*` headers sent directly from the Internet; trust only forwarding metadata sanitized by a trusted gateway and defined in the contract.

## 12. Error Responses and `SecurityContext` Security

| Situation | Typical response | Decision source |
| --- | --- | --- |
| Missing signing header or invalid signature format | `401 Unauthorized` | Parser/filter/entry point |
| No valid key found, wrong signature, expired timestamp | `401 Unauthorized` | HMAC verifier/provider |
| Nonce already used within replay window | `401 Unauthorized` | Nonce store/verifier |
| Authentication succeeded but missing `ORDER_WRITE` | `403 Forbidden` | Spring Security authorization |
| Client has read permission but queries another tenant's order | `403` or `404` per policy | Service/repository |
| Body exceeds size limit | `413 Payload Too Large` | Request body wrapper or container |
| System error, secret store/replay store unavailable | Appropriate server error, reject processing | Infrastructure; fail closed |

Avoid logging raw `X-Signature`, shared secrets, full canonical requests when containing sensitive data, or raw `Authorization` headers. Logs should include request ID, client identity **after verification**, endpoint, missing policy name, and standardized error codes.

Regarding `SecurityContextHolder`, using `SecurityContextHolder.createEmptyContext()` avoids mutating a shared or improperly reused context. `try/finally` adds another layer of protection in synchronous examples. Spring Security also has filters managing per-request context lifecycles; when writing a custom filter, verify chain ordering so you do not overwrite a context set by another mechanism or accidentally retain context across thread-pool reuse.

## 13. Practice Exercise: HMAC Filter for an Orders API

Build two endpoints:

- `GET /integrations/orders/{id}` requiring `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_WRITE`.

Configure policies:

- `partner-reporting` belongs to `tenant-a`, has only `ORDER_READ`.
- `partner-fulfillment` belongs to `tenant-b`, has `ORDER_READ` and `ORDER_WRITE`.

Practice steps:

1. Define header formats, canonical request structure, and signing rules for method/path/query/headers/body.
2. Write `HmacRequestParser` to construct evidence from the request, including the body digest and signed timestamp/nonce.
3. Implement `HmacVerifier` using shared secrets from the registry, MAC comparison, key rotation checks, timestamp validation, nonce checks, and atomic replay protection.
4. Implement a provider converting the unauthenticated token into an `Authentication` with trusted principal, tenant, and authorities.
5. Implement `HmacOncePerRequestFilter` extending `OncePerRequestFilter`, using a request body wrapper, calling `AuthenticationManager`, and returning `401` on authentication failure.
6. Register the filter exactly once in `SecurityFilterChain`, authorize by method/path, and enforce tenant isolation in the service layer.
7. Write integration tests using `MockMvc` or a real servlet/security chain test.

Suggested test matrix:

| Test case | Expected result |
| --- | --- |
| `partner-reporting` properly signs GET for `tenant-a` order | Allowed if resource exists |
| `partner-reporting` properly signs POST | `403`; controller writes no data |
| `partner-fulfillment` properly signs POST for `tenant-b` | Passes authorization; service processes |
| Request missing signature | `401`; never reaches controller |
| Invalid signature or tampered signed header | `401` |
| Timestamp outside window, or reused nonce | `401`; no side effect on second attempt |
| Two concurrent requests using the same nonce | At most one request accepted per replay policy |
| Old key within valid rotation overlap window | Accepted if both key and policy permit |
| Revoked key | `401` once the change takes effect |
| `tenant-a` client requests an order belonging to `tenant-b` | Returns no data; appropriate `403`/`404` |
| Signed JSON POST body with controller using `@RequestBody` | Controller reads exact bytes/object verified by verifier |
| Gateway rewrites signed path/headers | Signature rejected or normalized per proven contract |
| Trigger async or error dispatch | No unintended duplicate authentication; status preserved |
| Filter bean registered in both container and security chain | Detected and duplicate registration removed |

Example creating an HMAC-signed request in an integration test (signing function is a test helper):

```java
String nonce = "n-" + UUID.randomUUID();
String timestamp = Instant.now().toString();
String body = "{\"orderId\":\"O-17\"}";
String signature = testSigner.sign(
        "POST", "/integrations/orders",
        timestamp, nonce, body);

mockMvc.perform(post("/integrations/orders")
        .header("X-Key-Id", "key-for-fulfillment")
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .contentType(MediaType.APPLICATION_JSON)
        .content(body))
    .andExpect(status().isCreated());
```

In tests, `testSigner.sign(...)` must generate the exact canonical bytes expected by the verifier's contract; secrets should belong only to test fixtures—never commit real secrets. The test above assumes a policy/handler that creates the order and returns `201 Created`. Add assertions that the filter runs only once on a normal request, the context is cleared afterward, the body arrives intact at the controller, and two duplicate nonces cannot both succeed.

## 14. Common Mistakes and How to Spot Them

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| Filter executes twice for one HTTP request | Registered in both servlet container and `SecurityFilterChain` | Check bean/filter registration and chain order |
| Controller sees an empty body | Filter consumed the stream before the controller | Use a replayable request wrapper and pass it down the chain |
| Valid signature always returns `401` behind gateway | Path, query, header, or body bytes differ during canonicalization | Compare canonical components per contract; do not log secrets |
| Unsigned request reaches controller | Filter skipped, matcher wrong, or endpoint is `permitAll` | Check security matcher and `shouldNotFilter()` conditions |
| Token has high authorities despite only having keyId | Filter/provider grants authorities from self-declared input | Fetch authorities from server policy after verifier succeeds |
| Old request can still be replayed | Using `OncePerRequestFilter` alone without blocking nonces | Add timestamp + atomic nonce store |
| Async request loses identity | Runs on a new thread without context propagation | Configure `SecurityContext` propagation suited to async processing |
| Error dispatch loses original status | Filter re-authenticates while rendering the error page | Check error dispatcher settings and prevent unintended re-authentication |

## 15. Self-Check Questions

**1. Does `OncePerRequestFilter` prevent replay on its own?** No. The "already filtered" marker affects only filter execution within a single servlet request/dispatch. A replay is a new HTTP request and must be blocked by timestamp/nonce checks.

**2. Why must the HMAC filter be placed in the Spring Security chain?** So authentication runs before authorization and populates `Authentication` in `SecurityContext`, enabling security rules and services to use the verified identity/authorities.

**3. Why not call `setAuthenticated(true)` immediately after reading `X-Key-Id`?** Key ID is client-supplied data; only after validating the HMAC and replay check can the identity be considered authenticated.

**4. Does `ContentCachingRequestWrapper` completely solve a filter consuming the body?** No. It caches bytes already read, but does not by itself provide body replay for subsequent stream reads; you need an appropriate wrapper and integration tests.

**5. By default, does the filter re-run on async/error dispatches?** By default, `OncePerRequestFilter` skips both dispatch types. Check both dispatcher mappings and overrides if changing that behavior.

**6. If the HMAC signature is valid but the client lacks `ORDER_WRITE`, which status is returned?** Usually `403 Forbidden` due to authorization, whereas a bad signature or replayed nonce is a `401 Unauthorized` authentication failure.

**7. Can a client with `ORDER_READ` read every tenant?** No. Services/repositories must still restrict resources by tenant/ownership derived from the verified principal.

## 16. Takeaways

`OncePerRequestFilter` provides a clean servlet hook for authenticating HMAC requests in Spring MVC applications: read HTTP evidence, construct an authentication request, invoke `AuthenticationManager`, obtain a trusted `Authentication`, and attach it to `SecurityContext` before authorization. "Once" prevents duplicate filter execution within a dispatch by design; **true replay protection** still relies on timestamps/nonces backed by shared storage with atomic operations. A complete solution also requires a strict canonical request contract, key rotation management, an appropriate body wrapper, proxy/gateway handling, clear tenant boundaries, and registering the filter exactly once.
