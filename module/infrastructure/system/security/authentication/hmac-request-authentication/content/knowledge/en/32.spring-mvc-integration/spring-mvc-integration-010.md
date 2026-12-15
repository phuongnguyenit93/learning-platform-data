# Configuring MVC for an HMAC-Authenticated API in Spring Security

## 1. Objective of MVC Configuration in the HMAC Module

In Spring Boot, an HTTP API built with Spring MVC can accept JSON via `@RequestBody`, map endpoints with `@RequestMapping`, and use `@ControllerAdvice` for business error handling. However, when the API requires HMAC authentication, requests must be verified **before the controller executes**. Developers must therefore configure a clear boundary between **Spring MVC** and **Spring Security**.

Module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` authenticates HTTP requests using HMAC with a shared secret. The client signs a *canonical request* under a contract covering HTTP method, URI, headers, or body; the server verifies the signature, prevents replay with timestamp/nonce, supports key rotation, and accounts for proxy/gateway behavior. After authentication, Spring Security enforces authorization on the verified identity.

This lesson focuses on configuring Spring MVC to uphold that contract, connecting it to the HMAC authentication filter, and ensuring the data seen by the controller matches the data that was verified.

**Practice objectives:**

1. Distinguish the roles of `WebMvcConfigurer`, `DispatcherServlet`, `SecurityFilterChain`, and custom HMAC filters.
2. Configure URL mapping, JSON handling, validation, CORS (if needed), MVC errors, and security policies compatibly.
3. Preserve consistency of method, URI, query, headers, and body during HMAC verification.
4. Block invalid HMAC requests ahead of the controller; distinguish `401 Unauthorized` from `403 Forbidden`.
5. Test flows involving gateways/proxies, key rotation, timestamps/nonces, and request bodies.

## 2. How Requests Traverse Spring Security and Spring MVC

In a Spring Boot 3 and Spring Security 6 application using the Servlet stack, the typical flow is:

```mermaid
flowchart TD
    A["Client signs HMAC"] --> B["Proxy/Gateway, if present"]
    B --> C["Servlet container / filter chain"]
    C --> D["Spring Security FilterChainProxy"]
    D --> E["Custom HMAC filter"]
    E -->|Invalid HMAC| F["AuthenticationEntryPoint: 401"]
    E -->|Valid HMAC| G["SecurityContext holding principal"]
    G --> H["AuthorizationFilter"]
    H -->|Missing authority| I["AccessDeniedHandler: 403"]
    H -->|Authorized| J["DispatcherServlet"]
    J --> K["HandlerMapping selects controller"]
    K --> L["HttpMessageConverter reads @RequestBody"]
    L --> M["Validation + Controller + Service"]
    M --> N["HttpMessageConverter writes response"]
```

This diagram highlights key checkpoints; the actual filter order includes standard components such as `SecurityContext` management, CORS, and exception translation.

**Two configuration layers** work together:

| Layer | Typical components | Responsibilities |
| --- | --- | --- |
| Servlet container | Filter registration, dispatch types | Initializes the request pipeline and servlet filters |
| Spring Security | `SecurityFilterChain`, `OncePerRequestFilter` | Verifies HMAC, sets identity, checks authorities, handles 401/403 |
| Spring MVC | `DispatcherServlet`, `HandlerMapping` | Selects controllers and maps URLs |
| Spring MVC | `HttpMessageConverter`, Jackson | Deserializes bodies and serializes responses |
| Bean Validation | `@Valid` and constraint annotations | Validates business input constraints |
| Spring MVC | `@RestControllerAdvice` | Formats errors originating within the MVC layer |
| Proxy/gateway | Rewrites, forwarding headers, TLS | Shapes requests reaching the app per deployment setup |

**Never use `WebMvcConfigurer` as a substitute for `SecurityFilterChain`.** MVC interceptors run only after the request enters MVC dispatch, whereas HMAC credentials must be verified before business behavior and before controller invocation.

## 3. Preparing Spring Boot and Configuration Principles

Examples in this lesson assume Java 17+, Spring Boot 3, the Spring MVC Servlet stack, Spring Security 6, a JSON API, and small request bodies. Core starters are `spring-boot-starter-web`, `spring-boot-starter-security`, and `spring-boot-starter-validation`. For tests, use `spring-boot-starter-test` alongside `spring-security-test`.

Applications rarely need to define a `DispatcherServlet` bean manually or add `@EnableWebMvc`. Spring Boot auto-configuration already sets up standard converters, handler mappings, and JSON support. Implement `WebMvcConfigurer` on a configuration bean when extra MVC customization is needed.

Example:

```java
@Configuration
public class ApiMvcConfiguration implements WebMvcConfigurer {

    @Override
    public void configureContentNegotiation(
            ContentNegotiationConfigurer configurer) {
        // Do not select response representation via query parameters.
        configurer.favorParameter(false);
    }
}
```

The imports come from `org.springframework.context.annotation` and `org.springframework.web.servlet.config.annotation`. This snippet is merely an illustrative extension point and is optional if defaults already fit the API.

Do not add `@EnableWebMvc` solely to use `WebMvcConfigurer`: in Spring Boot, that annotation disables parts of MVC auto-configuration. Use it only when intentionally taking full manual control of MVC setup.

For modular design, separate configuration responsibilities:

- `ApiMvcConfiguration`: URL mapping, message conversion, CORS, formatting, and non-authentication interceptors.
- `ApiSecurityConfiguration`: HMAC filter chain, route policies, session policy, entry point, and denied handler.
- `HmacRequestVerifier`: canonicalization, keys, signatures, timestamps, nonces, and client identity binding.
- `PaymentController` / service: validation, business logic, resource ownership checks, and idempotency.

These classes can live in separate packages for maintainability, without introducing extra frameworks or unneeded login flows.

## 4. Configuring MVC Mappings and Controllers

Suppose the API needs these endpoints:

| Endpoint | Purpose | Authentication | Permissions |
| --- | --- | --- | --- |
| `GET /api/health` | Health check | Public, if policy permits | No authority required |
| `POST /api/payments` | Create payment request | Mandatory HMAC | `payments:create` |
| `GET /api/payments/{id}` | View payment | Mandatory HMAC | `payments:read` plus ownership/tenant check |

A simple controller:

```java
@RestController
@RequestMapping(
        path = "/api/payments",
        produces = MediaType.APPLICATION_JSON_VALUE)
public class PaymentController {

    private final PaymentService paymentService;

    public PaymentController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<PaymentResponse> create(
            @Valid @RequestBody CreatePaymentRequest input,
            @AuthenticationPrincipal HmacPrincipal principal) {

        PaymentResponse created =
                paymentService.create(input, principal.clientId());
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }

    @GetMapping("/{id}")
    public PaymentResponse get(
            @PathVariable String id,
            @AuthenticationPrincipal HmacPrincipal principal) {

        return paymentService.getForClient(id, principal.clientId());
    }
}

record CreatePaymentRequest(
        @NotBlank String invoiceId,
        @Positive long amount) {
}

record PaymentResponse(String id, String status) {
}
record HmacPrincipal(String clientId, String tenantId) {
}
```

This illustrates the controller contract; `PaymentService` is implemented by the application. The principal must come from an HMAC-verified verifier and trusted server-side mapping—never directly from `X-Client-Id` or `X-Tenant-Id`. In multi-tenant APIs, `getForClient` and `create` must verify ownership/tenant access in the service or resource access policy, in addition to coarse-grained filter authorities.

Typical imports are `org.springframework.web.bind.annotation.*`, `org.springframework.http.*`, `org.springframework.security.core.annotation.AuthenticationPrincipal`, and `jakarta.validation.constraints.*`.

### 4.1. URL mapping does not define the canonical URI

Spring MVC uses `HandlerMapping` to route URLs to controllers, possibly using template patterns like `/api/payments/{id}`. However, HMAC requires a **canonical URI** defined by the signing contract. Never sign the template name `/api/payments/{id}` instead of the actual request URI `/api/payments/42`.

Similarly, the following values are not guaranteed to be equivalent:

- `request.getRequestURI()` typically contains the raw request URI path supplied by the container, including context path.
- `request.getServletPath()` may hold only the path segment matched by servlet mapping.
- `request.getQueryString()` holds the query string as exposed by the container, which may differ from decoded parameters.
- `@PathVariable` and `@RequestParam` hold values processed by MVC rules and should not automatically be used to reconstruct client-signed bytes.

Choose **one authoritative canonical source** and write test vectors for percent-encoding, `+` signs, `%20`, duplicate query parameters, empty queries, Unicode, slashes, and context paths. Never assume framework normalization always matches the client.

### 4.2. JSON and raw bytes

With `@RequestBody`, Jackson converts JSON bytes into Java objects. When the HMAC contract signs the `SHA-256` of raw body bytes, compute the hash over **the exact received bytes per contract** before Jackson parses them.

These two JSON payloads are semantically equivalent yet have different digests:

```json
{"invoiceId":"INV-101","amount":50000}
```

```json
{ "amount": 50000, "invoiceId": "INV-101" }
```

Never re-serialize a Java object back to JSON to verify a signature unless the signing contract itself specifies a canonical JSON standard implemented identically on both sides.

## 5. Configuring `SecurityFilterChain` for an HMAC API

Spring MVC dispatches to controllers; Spring Security handles authentication and authorization.

Example configuration for `/api/**`:

```java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain hmacApiChain(
            HttpSecurity http,
            HmacRequestVerifier verifier) throws Exception {

        AuthenticationEntryPoint entryPoint = (request, response, ex) -> {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            // HMAC is the scheme defined by this specific API contract.
            response.setHeader(
                    HttpHeaders.WWW_AUTHENTICATE,
                    "HMAC realm=\"service-api\"");
            response.setContentType(
                    MediaType.APPLICATION_PROBLEM_JSON_VALUE);
            response.setCharacterEncoding(StandardCharsets.UTF_8.name());
            response.getWriter().write(
                    "{\"type\":\"about:blank\",\"title\":\"Unauthorized\",\"status\":401}");
        };

        AccessDeniedHandler deniedHandler = (request, response, ex) -> {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            response.setContentType(
                    MediaType.APPLICATION_PROBLEM_JSON_VALUE);
            response.setCharacterEncoding(StandardCharsets.UTF_8.name());
            response.getWriter().write(
                    "{\"type\":\"about:blank\",\"title\":\"Forbidden\",\"status\":403}");
        };

        return http
                .securityMatcher("/api/**")
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .requestCache(cache -> cache
                        .requestCache(new NullRequestCache()))
                .csrf(csrf -> csrf.disable())
                .httpBasic(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler(deniedHandler))
                .authorizeHttpRequests(authz -> authz
                        .requestMatchers("/api/health").permitAll()
                        .requestMatchers(
                                HttpMethod.POST, "/api/payments")
                            .hasAuthority("payments:create")
                        .requestMatchers(
                                HttpMethod.GET, "/api/payments/**")
                            .hasAuthority("payments:read")
                        .anyRequest().authenticated())
                .addFilterBefore(
                        new HmacAuthenticationFilter(verifier, entryPoint),
                        UsernamePasswordAuthenticationFilter.class)
                .build();
    }
}
```

This targets Spring Security 6 and the Jakarta Servlet API; imports are omitted to focus on configuration. `HmacRequestVerifier` and `HmacAuthenticationFilter` are application-built and described next.

Key decisions:

- `securityMatcher("/api/**")` limits the chain's scope. When multiple `SecurityFilterChain` beans exist, the first matching chain by `@Order` is selected; ensure sensitive routes fall under this chain.
- `sessionCreationPolicy(STATELESS)` fits machine-to-machine APIs carrying per-request credentials.
- `NullRequestCache` avoids saving requests in a session for login redirects.
- `csrf.disable()` here applies to a stateless API authenticated via headers; apps using browser cookies/sessions need dedicated CSRF protection.
- `AuthenticationEntryPoint` returns `401` for unauthenticated or invalid-credential requests; `AccessDeniedHandler` returns `403` for authenticated clients missing authorities.
- `WWW-Authenticate: HMAC ...` is meaningful only when client and server agree on a specific HMAC scheme; do not treat it as a universal HTTP standard.
- `@EnableMethodSecurity` is needed only when using method-level annotations like `@PreAuthorize`; `authorizeHttpRequests` rules already protect routes without it.

Do not merely add `hasAuthority` rules in `SecurityFilterChain` and forget ownership/tenant checks at the data layer. A client with `payments:read` still must not read another client's payments unless resource policy permits it.

## 6. Connecting the HMAC Filter to MVC

In the example below, the verifier returns the **signature-verified** identity along with a request readable downstream. If the verifier read the body to compute its digest, it must supply a wrapper that replays that exact body.

Result contract definition:

```java
public record VerifiedHmacRequest(
        Authentication authentication,
        HttpServletRequest requestForMvc) {
}

@FunctionalInterface
public interface HmacRequestVerifier {
    VerifiedHmacRequest verify(HttpServletRequest request)
            throws AuthenticationException, IOException;
}
```

Custom filter example:

```java
public final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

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
        // This public policy must match the authorization config.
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
            if (verified == null
                    || verified.authentication() == null
                    || !verified.authentication().isAuthenticated()
                    || verified.requestForMvc() == null) {
                throw new ServletException(
                        "Verifier contract returned invalid result");
            }
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return; // Do not let MVC run when HMAC is invalid.
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(verified.authentication());
        SecurityContextHolder.setContext(context);

        // Intentionally outside catch(AuthenticationException).
        chain.doFilter(verified.requestForMvc(), response);
    }
}
```

This snippet highlights **responsibility boundaries**. `verify` must validate the canonical request, shared secret, key version, timestamp, nonce, and principal; filter code does not replace those checks. If the verifier returns an invalid contract object, treat it as an internal contract violation rather than silently accepting credentials.

Because the HMAC filter sits before `UsernamePasswordAuthenticationFilter`, it typically runs ahead of `ExceptionTranslationFilter`. Authentication exceptions thrown directly inside the filter are not automatically caught by `ExceptionTranslationFilter`; here, the filter invokes `AuthenticationEntryPoint` explicitly. Once `chain.doFilter` runs, `AuthorizationFilter` and downstream handlers enforce permissions, and downstream authorization errors follow Spring Security's standard exception translation.

### 6.1. Classifying authentication outcomes

| Case | Where detected | Behavior |
| --- | --- | --- |
| Missing credentials on protected endpoint | Verifier | `AuthenticationException` → entry point → `401` |
| Wrong signature, unknown or revoked key | Verifier | Generic `401`, never reveals key status |
| Out-of-window timestamp or reused nonce | Verifier | Rejected before MVC, typically `401` per HMAC contract |
| Valid HMAC, missing `payments:create` | Authorization | `403` |
| Invalid JSON with valid HMAC | MVC converter/validation | Appropriate `400` |
| Body exceeds allowed limit | Filter/gateway body reader | `413 Content Too Large` per contract |
| Key store or nonce store failure | Verifier infrastructure layer | Fail closed, appropriate `5xx` service error |
| Valid HMAC and sufficient permissions | Security → MVC | Controller runs and returns business response |

Never use `catch (Exception)` to turn all errors, including system outages, into `401`; doing so hides operational failures and corrupts client retry policies.

### 6.2. `permitAll` does not automatically disable a custom filter

With:

```java
.requestMatchers("/api/health").permitAll()
```

`AuthorizationFilter` allows anonymous access, yet the custom filter still runs beforehand unless explicitly skipped. Thus `shouldNotFilter` in the example must stay aligned with declared public paths. Never extend skipping to arbitrary unsigned requests; on protected endpoints, missing credentials must be rejected.

## 7. Configuring Request Body Handling for Spring MVC

### 7.1. Why can the body be lost?

HMAC protects the body when the signing contract includes a body hash. The verifier needs to hash raw bytes before the controller runs; however, `HttpServletRequest.getInputStream()` is a stream, and draining it can leave `@RequestBody` hitting EOF.

Common mistake:

```java
// WRONG when the verifier exhausts the stream:
byte[] bytes = request.getInputStream().readAllBytes();
verifySignature(request, bytes);
chain.doFilter(request, response); // MVC has no body left to read.
```

Nor can you merely wrap with `ContentCachingRequestWrapper` and expect downstream to re-read automatically:

```java
ContentCachingRequestWrapper cached =
        new ContentCachingRequestWrapper(request);

byte[] bytes = cached.getInputStream().readAllBytes();
verifySignature(cached, bytes);
chain.doFilter(cached, response); // The stream may still be exhausted.
```

`ContentCachingRequestWrapper` records bytes **read through the wrapper**, making it suitable for post-processing auditing/logging. It does not automatically rewind the stream for a subsequent read. `getContentAsByteArray()` before the body is read may be empty, and a cache limit may leave only part of the body stored.

### 7.2. The right design

A safe pipeline for small JSON APIs:

1. Enforce body limits at the gateway/server and with a bounded reader inside the application.
2. Read raw bytes once from the request; never parse/re-serialize JSON before hashing when signing raw bytes.
3. Compute the body digest, build the canonical request, and verify HMAC with the right key version.
4. Check timestamp and atomic nonce, and establish the principal.
5. Build an `HttpServletRequestWrapper` whose `ServletInputStream` replays **the exact verified bytes**.
6. Call `chain.doFilter(replayableRequest, response)`; Spring MVC receives the exact JSON payload that was signed.

Abstract illustration inside the verifier:

```java
byte[] body = readBodyWithLimit(request, MAX_BODY_BYTES);
String bodyHash = sha256Base64(body);

CanonicalRequest canonical = canonicalizer.from(
        request, bodyHash);

// Includes checking secret/key version, signature, timestamp, and nonce.
Authentication authentication =
        hmacAuthenticator.authenticate(request, canonical);

// ReplayableBodyRequest must implement getInputStream/getReader
// per the Servlet contract and return the verified body.
HttpServletRequest requestForMvc =
        new ReplayableBodyRequest(request, body);

return new VerifiedHmacRequest(authentication, requestForMvc);
```

`CanonicalRequest`, `ReplayableBodyRequest`, the body-reading helper, and `hmacAuthenticator` are application components; this is typed Java pseudocode illustrating the contract, not built-in Spring APIs.

Enforce the byte limit even when `Content-Length` is absent or chunked encoding is used. Never call unbounded `readAllBytes()` on Internet input. In-memory replay wrappers are unsuited to large uploads, streaming, or async nonblocking I/O; those cases require dedicated designs with bounded buffering or stream digests.

### 7.3. JSON format and body length

Spring MVC's `HttpMessageConverter` typically selects a converter based on `Content-Type`. With `consumes = application/json`, requests with an unsupported media type can receive `415 Unsupported Media Type`. Syntactically invalid JSON can yield `400 Bad Request`.

However, **the signature is verified before MVC parses syntax**. A request containing invalid JSON yet a valid HMAC must still pass authentication before being rejected by the converter or validation. If you want to reject media types earlier at a gateway, document those rules and check ordering explicitly in the API contract.

Never modify or normalize the body after computing the signature and pass the altered version to the controller. If middleware must decompress or convert charsets, specify precisely at which point the body is signed and verified.

## 8. Configuring MVC Errors and Security Filter Errors

Both layers can return JSON errors, though not all exceptions traverse the same mechanism.

| Error source | Typical handler | Example |
| --- | --- | --- |
| HMAC authentication inside servlet/security filter | `AuthenticationEntryPoint` / failure handler | `401` |
| Permission denied in downstream security authorization | `AccessDeniedHandler` | `403` |
| Unreadable JSON or validation failure in MVC | `@RestControllerAdvice` | `400` |
| Unsupported HTTP content type | MVC exception resolvers | `415` |
| Body too large before MVC | Filter/gateway/body reader | `413` |
| Nonce/key store infrastructure unavailable | Operational error handler in filter or global handler | `503` when appropriate |

Example MVC validation error response:

```java
@RestControllerAdvice
public class ApiValidationAdvice {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidBody(
            MethodArgumentNotValidException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "Request body did not satisfy validation rules");
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> malformedBody(
            HttpMessageNotReadableException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST, "Malformed request body");
        return ResponseEntity.badRequest().body(problem);
    }
}
```

`ProblemDetail` is Spring Framework 6's representation for HTTP errors. Depending on configuration/framework, you can extend `ResponseEntityExceptionHandler` to customize built-in MVC errors uniformly.

**Never rely on `@RestControllerAdvice` to catch signature errors thrown inside a custom servlet filter.** Filters run before `DispatcherServlet`, and their exceptions may bypass MVC exception resolvers. Filters should use an entry point or an explicitly defined error handler.

Additionally, never let public responses leak shared secrets, expected HMAC signatures, canonical strings with sensitive data, existing key IDs, or exact signature-mismatch causes. Internal logs may record structured error codes, request IDs, and dependency statuses after redacting sensitive values.

## 9. CORS and Browser Requests: Does MVC Need CORS Configuration?

CORS primarily affects browser-based clients. Server-to-server APIs generally do not need CORS. For shared-secret HMAC, **never embed long-lived shared secrets inside browser-delivered JavaScript**, as users and scripts running in the browser can extract them. If a product has a browser frontend, use an authentication mechanism suited to browsers or have a backend sign requests on the frontend's behalf.

If an endpoint genuinely needs CORS, Spring MVC can define a specific policy:

```java
@Configuration
public class CorsMvcConfiguration implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
                .allowedOrigins("https://console.example.test")
                .allowedMethods("GET", "POST", "OPTIONS")
                .allowedHeaders(
                        "Content-Type",
                        "X-Key-Id",
                        "X-Request-Timestamp",
                        "X-Request-Nonce",
                        "X-Signature");
    }
}
```

To integrate Spring Security CORS with this configuration, enable:

```java
http.cors(Customizer.withDefaults());
```

in the appropriate security chain (or configure an explicit `CorsConfigurationSource` if needed). CORS `OPTIONS` preflight requests do not carry the business operation's HMAC credentials and must be handled before signature enforcement to avoid `401` breaking browser preflights. Actual requests still require signature verification and authorization checks.

Never return `Access-Control-Allow-Origin: *` indiscriminately, especially when credentials are involved. CORS is a browser mechanism, **not authentication**, and does not prevent non-browser clients from sending direct HTTP requests.

## 10. Reverse Proxies, Gateways, and Forwarded-Header Configuration

In production, proxies can transform requests before they reach MVC:

- Rewrite `/public/api/payments` to `/api/payments`.
- Terminate TLS at the gateway and forward HTTP to the app.
- Add or modify `Host`, `Forwarded`, and `X-Forwarded-*`.
- Normalize paths, queries, percent-encoding, or duplicate headers.
- Compress/decompress bodies or change transfer/content encodings.

If the client signs a different representation than the server verifies, HMAC mismatches occur even with the right secret.

### 10.1. Canonical path options

Example:

```text
Client sees:           POST /public/api/payments?client=7
Gateway sends to app:  POST /api/payments?client=7
Spring MVC mapping:    POST /api/payments
```

Two primary strategies:

1. **Sign the public request:** the verifier at the edge or app must obtain the intact public URI through a trustworthy mechanism and published canonicalization rules.
2. **Sign at a defined hop:** client/gateway signs a representation actually observed by the verifier without changes between signing and verification.

Never blindly use client-supplied `X-Original-URI` or `X-Forwarded-Proto` headers to substitute the URI during verification. A trusted gateway must strip spoofed incoming headers, set clean values itself, and be paired with network rules accepting traffic only from legitimate proxies.

### 10.2. Forwarding configuration in Spring Boot

Spring Boot provides deployment properties such as:

```yaml
server:
  forward-headers-strategy: framework
```

Depending on the environment, this instructs the framework to process forwarding headers to expose proxy URL/scheme details to the app. **It does not authenticate the header source**, so it must be combined with trusted-proxy settings, edge header filtering, and network policies. If the app verifies signatures using URI/scheme, test the exact values seen by the Servlet API and filters after forwarding wrappers are applied.

Avoid signing rules that accidentally depend on `ForwardedHeaderFilter` placement or trust headers an Internet user can spoof.

### 10.3. Minimum test vectors

| Input | Cases to test |
| --- | --- |
| Path | Prefix rewrites, trailing `/`, percent-encoding, `%2F` |
| Query | Duplicate keys, empty keys/values, `+` vs. `%20`, param order |
| Headers | Upper/lowercase names, whitespace, duplicate headers, gateway-added headers |
| Body | JSON whitespace, Unicode, binary, empty body, compression |
| Scheme/host | TLS offloading, default ports, forwarded headers from trusted proxy |
| Clock/nonce | Clock skew, concurrent duplicate nonces, TTL expiration |
| Keys | Old key during rotation overlap, revoked key, wrong client |

The goal of testing is not to "accept every variant," but to ensure **both sides sign the exact same canonical representation** and consistently reject variants outside the contract.

## 11. Combining Timestamp, Nonce, Key Rotation, and Authorization

MVC configuration alone does not provide HMAC authentication. The verifier must execute all of the following checks:

1. Parse `keyId`, timestamp, nonce, and signature per the header contract; validate syntax and lengths.
2. Select the shared secret for the exact key version and client from a protected store; check active/revoked status.
3. Build the exact canonical request over the agreed method, URI, headers, and body hash.
4. Compute HMAC (e.g., `HmacSHA256`) and compare digests using a method without significant timing leaks; never compare signatures with plain string equality.
5. Check the timestamp lies within the acceptance window, bounding clock skew and replay lifespan.
6. Enforce single-use nonces scoped to the client/key via an **atomic** operation; two parallel requests with the same nonce must never both pass.
7. Return `Authentication` with principal and authorities loaded from server-side policy, then hand off to authorization.

Never turn self-declared `X-Tenant-Id` or `X-Role` headers into access permissions simply because they appear in the request. Even if those fields are signed, the signature only proves the key owner signed those values; **client permissions for a tenant or resource** are still decided by server policy.

### 11.1. Key rotation

The contract must specify `keyId` and key versions, overlap windows during transitions, revocation timing, and cache bounds. During overlap, the verifier may accept multiple key versions *permitted by policy*, yet each signature must still be verified with the exact matching key. Never brute-force through all secrets uncontrollably or leak which key matched in public responses.

### 11.2. Replay and idempotency

Timestamps bound the replay window, and nonces prevent replaying the same request inside that window. Nonce stores must operate atomically across instances; when the store is unavailable, fail closed rather than forwarding requests simply because the HMAC signature matched.

For `POST /api/payments`, replay protection **does not replace** idempotency. A post-timeout retry with the old nonce will be rejected, while a retry with a new nonce risks creating a second payment unless paired with an idempotency key and proper business handling.

## 12. Testing MVC and Security Configuration End-to-End

Prefer integration tests running through the real `SecurityFilterChain` and `DispatcherServlet`, such as `@SpringBootTest` with `@AutoConfigureMockMvc` and controlled verifier/nonce/key fixtures. Unit tests for canonicalization helpers and body wrappers are helpful, but cannot catch every filter-order, mapping, or converter bug.

Example test (signing helpers are implemented in fixtures per the HMAC contract):

```java
@SpringBootTest
@AutoConfigureMockMvc
class SignedPaymentApiTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void acceptsValidSignedJsonBody() throws Exception {
        byte[] body = """
                {"invoiceId":"INV-101","amount":50000}
                """.getBytes(StandardCharsets.UTF_8);

        HttpHeaders signed = signRequest(
                "POST", "/api/payments", body,
                "client-with-payments-create",
                uniqueNonce());

        mockMvc.perform(post("/api/payments")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body)
                        .headers(signed))
                .andExpect(status().isCreated());
    }

    @Test
    void rejectsMissingSignatureBeforeController() throws Exception {
        mockMvc.perform(post("/api/payments")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"invoiceId\":\"X\",\"amount\":1}"))
                .andExpect(status().isUnauthorized());
    }
}
```

`signRequest(...)` and `uniqueNonce()` are helpers provided by your test fixture, not Spring Test. Valid signatures must be computed over the **exact `byte[]` sent**, never over deserialized JSON. For `403` tests, use a valid HMAC signature from a principal lacking `payments:create`; if the signature itself fails earlier, the test only verifies `401`.

### Recommended test matrix

| Scenario | Outcome / what to prove |
| --- | --- |
| Valid HMAC, right authority | `201` (per endpoint), controller receives exact signed bytes |
| Missing signature or invalid key | `401`; service does not execute |
| Valid HMAC, insufficient authority | `403`; service not entered |
| Valid HMAC, wrong ownership/tenant | Rejected per policy, no tenant data leaked |
| One body byte altered after signing | Signature mismatch; controller does not execute |
| Body read by verifier without replay wrapper | Test catches empty `@RequestBody` or `400` bug |
| Body > max limit | `413` or defined limit policy; no authentication granted |
| Syntactically invalid JSON with valid signature | `400` from MVC, not confused with `401` |
| Wrong `Content-Type` with valid signature | `415` when mapping/converter rejects it |
| Out-of-range timestamp, repeated nonce | Rejected before controller |
| Two parallel requests with same nonce | At most one passes replay check |
| Key rotation and revoked keys | Only eligible key/version authenticates |
| Gateway rewrites path/query/headers | Canonical request constructed per contract |
| Public `/api/health` | Not blocked by custom HMAC filter |
| CORS preflight, if browser-facing | `OPTIONS` handled per CORS policy before HMAC requirement |
| Nonce/key store failure | Fail closed; appropriate operational response, controller not invoked |
| Multiple `SecurityFilterChain` beans | Sensitive routes do not fall into an unintended chain |

For side-effect assertions, spy on services or repositories to confirm blocked requests create no transactions, rather than asserting status codes alone. Also assert that public error responses never expose key existence, secrets, or expected signatures.

## 13. Common Mistakes When Configuring MVC for HMAC

1. **Putting HMAC verification in `HandlerInterceptor.postHandle` or `afterCompletion`.** These run too late to stop side effects that already occurred.
2. **Using `@RestControllerAdvice` as the sole handler for servlet filter errors.** Filters can run before `DispatcherServlet`, so authentication errors must be handled directly in the security pipeline.
3. **Reconstructing signed data solely from parsed `@RequestBody` objects.** Re-serializing JSON alters bytes; use raw body bytes per contract.
4. **Treating `ContentCachingRequestWrapper` as a body-replay wrapper.** It caches read bytes and does not automatically rewind the input stream for the controller.
5. **Assuming `permitAll` automatically bypasses an HMAC filter.** Custom filters need explicit skip matchers for public routes.
6. **Conflating authentication with authorization.** A valid HMAC proves credentials, while authorities and tenant checks remain mandatory.
7. **Letting requests proceed when the nonce store fails.** Anti-replay guarantees are lost; fail closed instead.
8. **Skipping tests through a gateway.** URI rewrites, forwarded headers, and body transformations easily cause signature mismatches.
9. **Registering the HMAC filter twice.** Registering in both the servlet container and security chain alters order and risks duplicate execution.
10. **Adding `@EnableWebMvc` without understanding its effect on Spring Boot auto-configuration.** Use it only when full manual MVC control is required.
11. **Opening permissive CORS to "fix" `401`.** CORS is not authentication; handle preflights properly and protect real API calls.
12. **Putting long-lived shared secrets in browser-side JavaScript.** Shared secrets can be extracted; design client trust boundaries appropriately.

## 14. Practice Exercise: Configuring Spring MVC for a Signed Payment API

Design a Spring Boot application serving `POST /api/payments` and `GET /api/payments/{id}`, plus public `GET /api/health`. The HMAC contract covers method, canonical path/query, `Content-Type`, body SHA-256, timestamp, and nonce. Headers `X-Key-Id`, `X-Request-Timestamp`, `X-Request-Nonce`, and `X-Signature` must have explicit encoding and validation rules.

Practice sequence:

1. Create a minimal `WebMvcConfigurer` tailored to actual MVC needs; avoid custom message converters when default Jackson suffices.
2. Build controllers taking `@Valid @RequestBody`, returning JSON responses, and checking ownership/tenant access in the service.
3. Configure a stateless `SecurityFilterChain`, HMAC authentication filter, and authority rules by HTTP method/route.
4. Implement a verifier enforcing a body size limit, canonicalization, key-version signature verification, and atomic timestamp/nonce checks; build a wrapper replaying the exact signed body.
5. Define a `401` entry point, `403` denied handler, and `400` JSON/validation advice without leaking security secrets.
6. Write integration tests for altered bodies, bad signatures, missing signatures, permissions, replay, key rotation, URI rewrites, and dependency outages.
7. Test behind a production-like proxy configuration; verify client and server compute identical canonical bytes and the controller receives the verified payload intact.

**Completion criteria:** Spring MVC handles HTTP mapping, JSON, and validation per contract; Spring Security blocks invalid HMAC requests before the controller; valid HMAC requests receive a trusted principal and still undergo permission checks; the body entering MVC matches the signed bytes; and the system handles nonces, key rotation, and proxies consistently. Thus MVC configuration supports HMAC authentication cleanly without mixing authentication mechanisms into business logic or authorization.
