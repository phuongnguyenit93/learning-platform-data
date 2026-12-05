# API Keys or Custom Mechanisms Through the Application's Real Filter

In many systems, an application does not only accept HTTP Basic, JWT, or OAuth2/OIDC login sessions, but also needs a custom mechanism: **partner API keys**, HMAC request signatures, internal authentication tokens, or headers injected by a trusted gateway. Spring Security lets you integrate such mechanisms via custom filters and authentication providers/managers. However, a test using `@WithMockUser` or `.with(authentication(...))` that receives `200 OK` **does not prove your custom filter read the credential or validated it properly**.

This lesson belongs to the **Specialized Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module. The goal is to verify real-world authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. We will implement a clear API key example so we can observe **the application's real filter**, use `MockMvc` to test allowed paths, denied paths, credential failures, and access permissions, and then compare with HTTP integration tests and WebFlux's `WebTestClient`.

The takeaway to achieve: **to confirm API key authentication works, you must send the API key on a real request passing through the filter**, rather than simply placing a test-created `Authentication` or principal into `SecurityContext`.

## 1. Where Does API Key Authentication Sit in Spring Security?

Suppose a partner calls an order-processing API:

```http
GET /api/partner/orders HTTP/1.1
Host: api.example.test
X-API-Key: <secret-api-key>
```

The application must:

1. Read the `X-API-Key` header.
2. Verify the key is active and unrevoked, determine which client/tenant it belongs to, and resolve its granted permissions.
3. Build an authenticated `Authentication` if the key is valid.
4. Store that `Authentication` in the `SecurityContext` **of the current request**.
5. Let `AuthorizationFilter` check authorities, such as `SCOPE_orders.read`.
6. Return the result or an appropriate rejection response; never log the raw API key.

```mermaid
flowchart TD
    A["Request with X-API-Key"] --> B["Spring Security FilterChainProxy"]
    B --> C["ApiKeyAuthenticationFilter"]
    C --> D{"API key present?"}
    D -->|"No"| E["Unauthenticated"]
    D -->|"Yes"| F["ApiKeyVerifier"]
    F --> G{"Key valid?"}
    G -->|"No"| H["AuthenticationEntryPoint: 401"]
    G -->|"Yes"| I["Create Authentication in SecurityContext"]
    E --> J["AuthorizationFilter"]
    I --> J
    J --> K{"Authenticated and has SCOPE_orders.read?"}
    K -->|"Yes"| L["PartnerOrdersController: 200"]
    K -->|"Missing authority"| M["AccessDeniedHandler: 403"]
    K -->|"Anonymous"| N["AuthenticationEntryPoint: 401"]
```

Here `X-API-Key` is simply an illustrative protocol chosen by the application. Some systems use `Authorization: ApiKey <key>` or HMAC signatures. Never assume Spring Security ships a built-in API key filter analogous to OAuth2 Resource Server's `BearerTokenAuthenticationFilter`; custom mechanisms must be **explicitly registered, configured, and tested**.

### Three Testing Boundaries to Distinguish

| How the test is written | What is actually tested | What remains untested |
| --- | --- | --- |
| `@WithMockUser(authorities = "SCOPE_orders.read")` | Authorization based on a mocked user | API key reading filter, key verification |
| `MockMvc` with `X-API-Key`, loading real filter and mocking `ApiKeyVerifier` | Filter ordering, header extraction, calling verifier, setting authentication, `401/403/200` | Key verification against production data store |
| `MockMvc` with real filter and verifier + test repository | Credential verification and authorization inside the app | Real TCP/HTTP server, proxy/gateway |
| `@SpringBootTest(RANDOM_PORT)` + HTTP client sending API key | Filter runs on a real HTTP server | Only verifies external dependencies if they are also wired into the test |

Using `@SpringBootTest` does not automatically mean every piece is real: if `ApiKeyVerifier` is still a Mockito mock, the test does not prove keys are looked up in the database, hashes are verified, or revocation state is honored. Always state clearly which boundary is mocked.

## 2. Minimal Dependencies and Components

The main example uses **Spring Boot 3.x, Java 17+, Spring MVC, Spring Security 6.x, JUnit 5, Mockito, and Spring Security Test**. Java snippets omit `package` and `import` declarations for brevity; import the corresponding Servlet/Spring classes when placing them into a project.

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

We design the key-lookup component behind an interface so tests keep the **real filter and security configuration** while swapping the **key verification source**:

```java
record ApiKeyIdentity(
    String clientId,
    String tenantId,
    List<GrantedAuthority> authorities
) {}

interface ApiKeyVerifier {
    Optional<ApiKeyIdentity> resolve(String rawKey);
}
```

`ApiKeyIdentity` serves as the partner principal. For instance, when a key is valid, an identity might carry `clientId=partner-app`, `tenantId=tenant-a`, and authority `SCOPE_orders.read`.

A production verifier should query key records, verify hashes/secrets, expiration, revocation state, tenant, and permissions per policy. **Never hardcode key strings in production** just because the examples below use credential fixtures.

### 2.1. Separating Authentication from Authorization

A valid key that only holds `SCOPE_inventory.read` must be **authenticated** as the right principal and then **denied with 403** when calling `/api/partner/orders`. Do not treat a missing scope as a "bad key" and return `401`.

- **Authentication:** is the raw key valid to identify a client?
- **Authorization:** is the authenticated client permitted to read orders for that tenant?
- **Resource scoping:** after passing authorization, the service may access only data belonging to the identity's tenant. Holding the right authority **does not** allow skipping tenant checks.

## 3. Writing a Real `OncePerRequestFilter` to Read `X-API-Key`

`OncePerRequestFilter` is the standard base class for Servlet filters. We use it to extract the credential, invoke `ApiKeyVerifier`, and populate `SecurityContextHolder`.

```java
final class ApiKeyAuthenticationFilter extends OncePerRequestFilter {

    private static final String HEADER = "X-API-Key";

    private final ApiKeyVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;

    ApiKeyAuthenticationFilter(
            ApiKeyVerifier verifier,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI()
            .substring(request.getContextPath().length());

        return !path.startsWith("/api/partner/");
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String rawKey = request.getHeader(HEADER);

        if (rawKey == null || rawKey.isBlank()) {
            // Unauthenticated: let authorization route the request
            // to AuthenticationEntryPoint if the endpoint requires a key.
            chain.doFilter(request, response);
            return;
        }

        Optional<ApiKeyIdentity> resolved = verifier.resolve(rawKey);

        if (resolved.isEmpty()) {
            // This authentication filter runs before ExceptionTranslationFilter:
            // invoke the entry point explicitly instead of throwing and expecting ETF to catch.
            SecurityContextHolder.clearContext();
            entryPoint.commence(
                request,
                response,
                new BadCredentialsException("Invalid API key")
            );
            return;
        }

        ApiKeyIdentity identity = resolved.get();

        Authentication auth =
            UsernamePasswordAuthenticationToken.authenticated(
                identity,
                null,
                identity.authorities()
            );

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(auth);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(request, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

Here the principal is set directly to `ApiKeyIdentity`, letting downstream code and controllers read `clientId` and `tenantId`. Never store the raw key as the principal, never keep secrets in `Authentication.credentials` after authentication, and never echo the raw key in responses.

**Why doesn't the filter throw `BadCredentialsException` directly?** In the configuration below, the filter is placed **before `UsernamePasswordAuthenticationFilter`**, which usually also precedes `ExceptionTranslationFilter`. An exception thrown before ETF falls outside ETF's `try/catch` boundary. Therefore the filter itself must delegate authentication failures to `AuthenticationEntryPoint` or use a framework authentication filter with a built-in failure handler. Throwing an exception and expecting ETF to always return `401` can cause tests to receive an unhandled exception/`500` instead of the expected response.

### 3.1. Missing Header vs. Invalid Header Paths

Both cases usually result in `401` on endpoints requiring authentication, yet they are handled in different places:

- **Missing `X-API-Key`:** the filter creates no authentication and calls `chain.doFilter`. `AnonymousAuthenticationFilter` and `AuthorizationFilter` process the anonymous request; ETF can then trigger the entry point.
- **Invalid `X-API-Key` present:** the filter calls the verifier, receives `Optional.empty()`, invokes the entry point directly, and **stops the chain**.

If the app permits another login mechanism, such as sessions, the missing-API-key policy may let the other mechanism authenticate. In this machine-to-machine API example, the chain accepts only API keys for partner endpoints.

### 3.2. Why Must We Clear `SecurityContext`?

`SecurityContextHolder` in Servlet typically uses thread-local storage; container threads can be reused across requests. Spring Security manages and clears context at the filter level, yet custom code setting authentication manually must also respect request lifecycle boundaries. The `finally` block in the example provides an extra safeguard against leaking authentication after downstream calls.

Never store `ApiKeyIdentity` in a `static` field on a filter or singleton service. All authentication state must belong strictly to the current request, never shared across Alice/Bob or different partners.

## 4. Registering the Filter in `SecurityFilterChain`, Without Double Registration

The configuration uses a real Servlet security chain. We define an entry point returning `401` and an access-denied handler returning `403`. In this example, the `X-Auth-Handled-By` header serves solely to **observe the handling component in tests**, not as a requirement for production APIs.

```java
@Configuration
class PartnerApiSecurityConfig {

    @Bean
    SecurityFilterChain partnerSecurity(
            HttpSecurity http,
            ApiKeyVerifier verifier) throws Exception {

        AuthenticationEntryPoint entryPoint =
            (request, response, error) ->
                writeError(
                    response,
                    HttpServletResponse.SC_UNAUTHORIZED,
                    "unauthorized",
                    "api-key-entry-point"
                );

        AccessDeniedHandler deniedHandler =
            (request, response, error) ->
                writeError(
                    response,
                    HttpServletResponse.SC_FORBIDDEN,
                    "forbidden",
                    "access-denied-handler"
                );

        return http
            // Example is a machine-to-machine API using a header key, no cookies.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .requestCache(cache -> cache
                .requestCache(new NullRequestCache())
            )
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET,
                    "/api/partner/orders"
                ).hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll()
            )
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(entryPoint)
                .accessDeniedHandler(deniedHandler)
            )
            .addFilterBefore(
                new ApiKeyAuthenticationFilter(verifier, entryPoint),
                UsernamePasswordAuthenticationFilter.class
            )
            .build();
    }

    private static void writeError(
            HttpServletResponse response,
            int status,
            String error,
            String source) throws IOException {

        response.setStatus(status);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setHeader("X-Auth-Handled-By", source);
        response.getWriter().write(
            "{\"error\":\"" + error + "\"}"
        );
    }
}
```

Here `.anyRequest().denyAll()` ensures routes outside the example's scope cannot accidentally become public due to a missing rule. In applications with multiple `SecurityFilterChain` beans, define `securityMatcher`, `@Order`, and a fallback chain for remaining routes. Never build a chain matching only `/api/partner/**` while leaving other endpoints unprotected by any chain.

**CSRF configuration:** disabling CSRF here applies strictly to a stateless machine-to-machine API where credentials travel in custom headers rather than browser cookies. If the app still uses cookies/sessions or browser authentication, keep/tune CSRF according to your threat model. Never disable CSRF just to make a `POST` test green.

### 4.1. Preventing Spring Boot from Auto-Registering the Filter in the Servlet Container

The example instantiates `new ApiKeyAuthenticationFilter(...)` directly inside the `HttpSecurity` configuration. It is **not** declared as a global `@Component`/`@Bean` `Filter`, avoiding Spring Boot auto-registering a second copy on the Servlet container.

If the filter must be a Spring bean due to multiple dependencies, configure a `FilterRegistrationBean` to **disable container registration** while it sits inside the Spring Security chain, or use a factory bean solely for instantiation. Double registration can cause:

- The filter processing requests outside the intended security order.
- `ApiKeyVerifier` being called twice, wasting I/O.
- Exceptions occurring when the filter runs outside `ExceptionTranslationFilter`.
- `MockMvc` tests with one filter set behaving inconsistently compared to real HTTP tests.

### 4.2. `AuthenticationException` and `AccessDeniedException` Are Not the Same

`ApiKeyAuthenticationFilter` sits before ETF, so it **calls the entry point itself** when a key is invalid. For a valid key, `AuthorizationFilter` runs after ETF and can raise `AccessDeniedException` if `SCOPE_orders.read` is missing. ETF then invokes `AccessDeniedHandler`.

| Condition | Deciding component | Sample outcome |
| --- | --- | --- |
| Missing header, anonymous request | AuthorizationFilter → ETF → entry point | `401` |
| Header present with invalid key | Custom authentication filter → entry point | `401` |
| Valid header with wrong scope | AuthorizationFilter → ETF → denied handler | `403` |
| Valid header and sufficient scope | Controller | `200` |
| Verifier/database infrastructure outage | Dedicated service error-handling logic | Do not blindly default to `401` |

A key-store or database connection timeout does not mean "wrong key." Do not catch every exception and return `401`, because that hides infrastructure outages. Design fail-closed behavior (never grant access), while ensuring HTTP mapping, retries, circuit breakers, and observability distinguish service failures from bad credentials.

## 5. Controller and Service to Observe the Filter-Authenticated Principal

Create a service accepting the verified **tenant ID**, never an arbitrary tenant from a client header.

```java
interface PartnerOrderService {
    List<String> ordersForTenant(String tenantId);
}

@RestController
class PartnerOrdersController {

    private final PartnerOrderService orders;

    PartnerOrdersController(PartnerOrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/api/partner/orders")
    Map<String, Object> currentOrders(
            @AuthenticationPrincipal ApiKeyIdentity identity) {

        return Map.of(
            "clientId", identity.clientId(),
            "tenantId", identity.tenantId(),
            "orders", orders.ordersForTenant(identity.tenantId())
        );
    }
}
```

Tests can verify that `clientId` and `tenantId` come from the verifier rather than an untrusted `X-Client-Id` header or query parameter. At the same time, Mockito `verifyNoInteractions(orders)` proves requests with invalid keys or insufficient permissions are blocked **before reaching the service**.

In production, `PartnerOrderService` must genuinely enforce tenant constraints at the data layer; the sample controller forwards the right identity, yet does not replace tenant isolation tests against a real database.

## 6. MockMvc Running the Real Filter: The Core Test Suite

Use `@SpringBootTest` + `@AutoConfigureMockMvc` to load the application context, `PartnerApiSecurityConfig`, and Spring Security filters. We **mock `ApiKeyVerifier`** and `PartnerOrderService` so the tests focus on the filter without needing a database.

```java
@SpringBootTest
@AutoConfigureMockMvc
class PartnerApiKeyFilterMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ApiKeyVerifier verifier;

    @MockitoBean
    PartnerOrderService orders;

    private static ApiKeyIdentity principal(
            String client,
            String tenant,
            String authority) {

        return new ApiKeyIdentity(
            client,
            tenant,
            List.of(new SimpleGrantedAuthority(authority))
        );
    }

    @Test
    void validApiKeyWithRequiredScopeGets200() throws Exception {
        when(verifier.resolve("key-reader"))
            .thenReturn(Optional.of(
                principal(
                    "partner-app",
                    "tenant-a",
                    "SCOPE_orders.read"
                )
            ));

        when(orders.ordersForTenant("tenant-a"))
            .thenReturn(List.of("order-001"));

        mvc.perform(get("/api/partner/orders")
                .header("X-API-Key", "key-reader"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.clientId")
                .value("partner-app"))
            .andExpect(jsonPath("$.tenantId")
                .value("tenant-a"))
            .andExpect(jsonPath("$.orders[0]")
                .value("order-001"));

        verify(verifier).resolve("key-reader");
        verify(orders).ordersForTenant("tenant-a");
    }

    @Test
    void missingApiKeyGets401() throws Exception {
        mvc.perform(get("/api/partner/orders"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "X-Auth-Handled-By",
                "api-key-entry-point"
            ))
            .andExpect(jsonPath("$.error").value("unauthorized"));

        verifyNoInteractions(verifier, orders);
    }

    @Test
    void invalidApiKeyGets401AndStopsChain() throws Exception {
        when(verifier.resolve("invalid-key"))
            .thenReturn(Optional.empty());

        mvc.perform(get("/api/partner/orders")
                .header("X-API-Key", "invalid-key"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "X-Auth-Handled-By",
                "api-key-entry-point"
            ));

        verify(verifier).resolve("invalid-key");
        verifyNoInteractions(orders);
    }

    @Test
    void validKeyWithoutPermissionGets403() throws Exception {
        when(verifier.resolve("key-limited"))
            .thenReturn(Optional.of(
                principal(
                    "limited-client",
                    "tenant-b",
                    "SCOPE_inventory.read"
                )
            ));

        mvc.perform(get("/api/partner/orders")
                .header("X-API-Key", "key-limited"))
            .andExpect(status().isForbidden())
            .andExpect(header().string(
                "X-Auth-Handled-By",
                "access-denied-handler"
            ))
            .andExpect(jsonPath("$.error").value("forbidden"));

        verify(verifier).resolve("key-limited");
        verifyNoInteractions(orders);
    }
}
```

`@MockitoBean` is available in Spring Framework 6.2+ (e.g., Spring Boot 3.4+). On older versions, use `@MockBean` accordingly. Static imports for Mockito and MockMvc request builders/matchers are omitted for readability.

**This test genuinely executes the custom filter** because the request sends the `X-API-Key` header without `@WithMockUser` or `MockMvcRequestPostProcessors.authentication(...)`. Asserting `verify(verifier).resolve(...)` proves the filter extracted the exact raw key, while status/body/header assertions verify the HTTP handling path.

### 6.1. Dedicated Test Ensuring Authentication Does Not Leak to the Next Request

Occasionally, code populates `SecurityContextHolder` and forgets to clear state; a single isolated test may miss this. Add a sequential test:

```java
@Test
void acceptedRequestDoesNotAuthenticateTheFollowingRequest()
        throws Exception {

    when(verifier.resolve("key-reader"))
        .thenReturn(Optional.of(
            principal(
                "partner-app",
                "tenant-a",
                "SCOPE_orders.read"
            )
        ));

    when(orders.ordersForTenant("tenant-a"))
        .thenReturn(List.of());

    mvc.perform(get("/api/partner/orders")
            .header("X-API-Key", "key-reader"))
        .andExpect(status().isOk());

    mvc.perform(get("/api/partner/orders"))
        .andExpect(status().isUnauthorized());

    verify(verifier).resolve("key-reader");
    verifyNoMoreInteractions(verifier);
}
```

Since the second request carries no key, it must remain anonymous. This is a **practical regression test** when an app constructs `SecurityContext` manually. It does not replace concurrency or session-persistence testing, but it catches bugs where auth is stored in a static field or improperly scoped ThreadLocal.

### 6.2. Adding Cases for Revoked or Expired Keys

In filter tests, the verifier decides whether a key is valid. You can simulate a revoked key:

```java
@Test
void revokedKeyIsRejected() throws Exception {
    when(verifier.resolve("revoked-key"))
        .thenReturn(Optional.empty());

    mvc.perform(get("/api/partner/orders")
            .header("X-API-Key", "revoked-key"))
        .andExpect(status().isUnauthorized());

    verify(verifier).resolve("revoked-key");
    verifyNoInteractions(orders);
}
```

However, this test **does not prove the real verifier reads `revoked` or `expires_at` fields** from the key store. To verify revocation/expiration policy, write unit/integration tests against the real `ApiKeyVerifier` implementation with a test clock and repository, or run HTTP tests backed by the real verifier.

## 7. Why Does `@WithMockUser` Fail to Prove API Key Authentication Works?

The example below shows `@WithMockUser` pre-creating an authentication and authority inside the **test method** without traversing the HTTP filter:

```java
@Test
@WithMockUser(authorities = "SCOPE_orders.read")
void fakeAuthenticationDoesNotValidateAnApiKey() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();

    assertThat(auth.isAuthenticated()).isTrue();
    assertThat(auth.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .contains("SCOPE_orders.read");

    verifyNoInteractions(verifier);
}
```

`@WithMockUser` places a mocked `Authentication` with that authority into the security context. If you use this helper to send a request without an API key, `ApiKeyAuthenticationFilter` sees no header and passes the request through; `AuthorizationFilter` **may accept the mocked user** whenever the rule only checks authorities. That is **not a bug in `spring-security-test`**: the helper does exactly what it is meant to do—test authorization after authentication.

In the sample controller accepting `ApiKeyIdentity` via `@AuthenticationPrincipal`, `@WithMockUser` also produces a **different principal type**, so the endpoint may fail when dereferencing the identity. Therefore, never claim `@WithMockUser` causes the sample endpoint to return `200`: the snippet above only inspects the test's mocked context without issuing an HTTP request.

Another example that easily leads to false conclusions:

```java
when(orders.ordersForTenant("tenant-a"))
    .thenReturn(List.of());

mvc.perform(get("/api/partner/orders")
        .with(authentication(
            UsernamePasswordAuthenticationToken.authenticated(
                principal("partner-app", "tenant-a", "SCOPE_orders.read"),
                null,
                List.of(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )
            )
        )))
    .andExpect(status().isOk());

verifyNoInteractions(verifier);
```

Here `authentication(...)` pre-populates an `Authentication` with the right principal type, so the controller succeeds when the mock service returns data even though the filter never called the verifier. To test the filter, **do not use helpers that inject `Authentication`**; instead, send the raw credential on the request and verify interaction with the verifier.

### 7.1. Comparing JWT/OAuth2/OIDC Helpers

| Helper | What is mocked | What does it fail to prove? |
| --- | --- | --- |
| `@WithMockUser` / `user()` | User and authorities in security context | API key parser/lookup |
| `authentication(...)` | Pre-built `Authentication` object | Custom filter validating credentials |
| `jwt()` on MockMvc | Mocked `JwtAuthenticationToken` | JWT signature, API key filter |
| `opaqueToken()` | Mocked `BearerTokenAuthentication` | Opaque introspection, API key filter |
| `oauth2Login()` / `oidcLogin()` | Mocked login principal and context | OAuth2 redirect/token exchange, API key |
| `mockJwt()` / `mockUser()` on WebTestClient | Mocked reactive authentication | Custom reactive authentication filter |
| HTTP request with `X-API-Key` and real filter | Custom filter and header protocol | Correctness of real verifier if still mocked |

The same applies to HMAC signatures, mTLS gateway principals, or SSO headers: if a test pre-populates the principal in context, it does not prove the parser, signature verifier, trust boundary, or authentication manager executed.

## 8. Testing the Real Verifier and API Key Security Policies

`ApiKeyVerifier` must never compare raw key strings against literals in production source code. A practical design separates the **key identifier** (to look up the record) from the **secret** (to verify). API keys should have high randomness, be unpredictable, and be displayed to the owner only upon issuance.

Policies to test:

1. **Format/length:** missing header, blank, overly long, invalid characters, or duplicate values.
2. **Key lookup:** verify only records belonging to registered tenants/clients; never trust a tenant sent in a secondary caller header.
3. **Secret verification:** hash/HMAC or password hashing suitable for key entropy; compare secrets in a safe, constant-time manner to prevent timing leaks where feasible.
4. **Status:** key is active, unexpired, unrevoked, and scoped to the right environment.
5. **Permissions:** authorities/scopes come from a trusted record, never from a client-supplied `X-Scopes` header.
6. **Revocation/rotation:** old keys are rejected after revocation; new keys are accepted; account for cache/TTL if the verifier caches keys.
7. **Audit:** log client/tenant and stable error codes; never log raw keys, sensitive hashes, or verbatim Authorization headers.
8. **Rate limiting:** limit invalid key attempts, mitigate brute-force scanning, and capture IP/client telemetry as appropriate.

A real `ApiKeyVerifier` test suite can use a test repository and `Clock.fixed(...)` for expiration:

```java
@Test
void expiredStoredKeyIsNotAccepted() {
    Instant now = Instant.parse("2026-11-25T08:00:00Z");

    // Fixture: stored key has expiresAt = now.minusSeconds(60).
    // Test the real implementation using Clock.fixed(now, UTC).
    Optional<ApiKeyIdentity> result =
        realVerifier.resolve("expired-fixture");

    assertThat(result).isEmpty();
}
```

This is a **business-logic test skeleton**: `realVerifier` is your project's implementation, not a built-in Spring Security bean. Such a unit test must construct the real repository, clock, and test key records according to your project's architecture; never claim Mockito's `Optional.empty()` tested expiration.

### 8.1. Checking Duplicate Headers

In the sample filter, `request.getHeader("X-API-Key")` reads only one value. For production, define the policy when a client sends **multiple `X-API-Key` headers** or a proxy joins them:

```http
X-API-Key: first-key
X-API-Key: second-key
```

Explicitly reject ambiguous requests—for instance, verify `request.getHeaders("X-API-Key")` contains exactly one value, enforce length bounds, or parse the header strictly per contract. In `MockMvc`, add duplicate-header tests and confirm the filter **does not silently accept the first value**. The filter in this lesson illustrates the pipeline and should be hardened before production use.

### 8.2. Distinguishing Invalid Keys from Authentication Store Failures

If the verifier queries DB/Redis or an IAM service and hits a timeout, the app must **fail closed** (never treat it as a valid key), while also distinguishing it from an invalid key in metrics, alerts, and response policies. Some systems return `503` on dependency outages; others follow custom contracts. Never collapse every exception into `BadCredentialsException`, as doing so can hide operational incidents.

## 9. Real HTTP Testing with `RANDOM_PORT`

`MockMvc` runs the real filter at the Servlet layer inside the test process; it does not open a TCP port. To prove requests reaching the embedded HTTP server also invoke the filter, add a `@SpringBootTest(webEnvironment = RANDOM_PORT)` test and send the API key using `TestRestTemplate` or a real HTTP client.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PartnerApiKeyHttpIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate rest;

    @Test
    void missingKeyIsUnauthorizedOverHttp() {
        ResponseEntity<String> response =
            rest.getForEntity(
                "/api/partner/orders",
                String.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void providedKeyReachesTheHttpServer() {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-API-Key", "test-reader-key");

        ResponseEntity<String> response = rest.exchange(
            "/api/partner/orders",
            HttpMethod.GET,
            new HttpEntity<Void>(headers),
            String.class
        );

        // Expects 200 when the test profile configures a real verifier
        // or a test fixture accepts "test-reader-key" with sufficient permissions.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);
    }
}
```

This test assumes the **test profile** provides an `ApiKeyVerifier` recognizing `test-reader-key` alongside a `PartnerOrderService` fixture. Never use production keys. That configuration must be active before the server starts; `@WithMockUser` on the test thread does not replace sending the `X-API-Key` header over HTTP.

To verify revoked keys in a real HTTP environment, you need the real verifier and a controllable test key store. An HTTP `200` backed by a Mockito-stubbed verifier still does not prove database lookups, expiration, or revocation.

### 9.1. Do Not Confuse Real Requests with `TestRestTemplate` Mock Authentication

`@WithMockUser`, `SecurityMockMvcRequestPostProcessors.user(...)`, and `jwt()` do not attach an API key to `TestRestTemplate` HTTP requests. A security context on the test thread does not cross TCP into the servlet thread. When testing against a random port, send **real HTTP credentials matching the protocol your filter expects**.

If you use `MockMvcBuilders.standaloneSetup(...)` without applying the Spring Security filter chain, requests can reach the controller without ever running the API key filter. When building `MockMvc` manually from `WebApplicationContext`:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

`@AutoConfigureMockMvc(addFilters = false)` is unsuitable for this test because it skips the exact filter under test.

## 10. Reactive WebFlux: Use `AuthenticationWebFilter` Instead of a Servlet Filter

In Reactive applications, Servlet primitives like `OncePerRequestFilter`, `HttpSecurity`, and ThreadLocal `SecurityContextHolder` **are not the primary mechanism**. Spring Security WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and Reactor Context.

A fitting way to integrate API keys is **`AuthenticationWebFilter`** with a `ServerAuthenticationConverter` to read the header and a `ReactiveAuthenticationManager` to verify it. This mechanism provides a dedicated failure handler path for authentication errors.

```java
interface ReactiveApiKeyVerifier {
    Mono<ApiKeyIdentity> resolve(String rawKey);
}

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactivePartnerSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveApiKeyChain(
            ServerHttpSecurity http,
            ReactiveApiKeyVerifier verifier) {

        ReactiveAuthenticationManager manager = incoming ->
            verifier.resolve((String) incoming.getCredentials())
                .map(identity -> (Authentication)
                    UsernamePasswordAuthenticationToken.authenticated(
                        identity,
                        null,
                        identity.authorities()
                    )
                )
                .switchIfEmpty(Mono.error(
                    new BadCredentialsException("Invalid API key")
                ));

        AuthenticationWebFilter keyFilter =
            new AuthenticationWebFilter(manager);

        keyFilter.setServerAuthenticationConverter(exchange -> {
            String key = exchange.getRequest()
                .getHeaders()
                .getFirst("X-API-Key");

            if (key == null || key.isBlank()) {
                return Mono.empty();
            }

            return Mono.just(
                UsernamePasswordAuthenticationToken
                    .unauthenticated("api-key", key)
            );
        });

        HttpStatusServerEntryPoint entryPoint =
            new HttpStatusServerEntryPoint(HttpStatus.UNAUTHORIZED);

        keyFilter.setAuthenticationFailureHandler(
            new ServerAuthenticationEntryPointFailureHandler(entryPoint)
        );

        return http
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(
                    HttpMethod.GET,
                    "/api/partner/orders"
                ).hasAuthority("SCOPE_orders.read")
                .anyExchange().denyAll()
            )
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(entryPoint)
            )
            .addFilterAt(
                keyFilter,
                SecurityWebFiltersOrder.AUTHENTICATION
            )
            .build();
    }
}
```

In the WebFlux variant, a valid key stores `Authentication` in the request's **Reactor Context**; never call thread-bound `SecurityContextHolder.setContext(...)` to propagate identity. `AuthenticationWebFilter` drives authentication and its failure handler. The example returns plain status codes; production applications can add JSON error bodies, auditing, and key-format checks.

### 10.1. `WebTestClient` Must Send the Header to Trigger the Authentication Converter

A minimal WebFlux controller for this variant reads the principal placed into Reactor Context by the filter:

```java
@RestController
class ReactivePartnerController {

    @GetMapping("/api/partner/orders")
    Mono<Map<String, String>> orders(
            @AuthenticationPrincipal ApiKeyIdentity identity) {

        return Mono.just(Map.of(
            "clientId", identity.clientId(),
            "tenantId", identity.tenantId()
        ));
    }
}
```

Reactive test keeping the real chain and mocking only the verifier:

```java
@WebFluxTest(controllers = ReactivePartnerController.class)
@Import(ReactivePartnerSecurityConfig.class)
class ReactiveApiKeyFilterTest {

    @Autowired
    WebTestClient client;

    @MockitoBean
    ReactiveApiKeyVerifier verifier;

    @Test
    void headerIsReadByRealAuthenticationWebFilter() {
        ApiKeyIdentity identity = new ApiKeyIdentity(
            "partner-app",
            "tenant-a",
            List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
        );

        when(verifier.resolve("reactive-reader-key"))
            .thenReturn(Mono.just(identity));

        client.get()
            .uri("/api/partner/orders")
            .header("X-API-Key", "reactive-reader-key")
            .exchange()
            .expectStatus().isOk();

        verify(verifier).resolve("reactive-reader-key");
    }

    @Test
    void noApiKeyIsRejected() {
        client.get()
            .uri("/api/partner/orders")
            .exchange()
            .expectStatus().isUnauthorized();

        verifyNoInteractions(verifier);
    }
}
```

`ReactivePartnerController` here is the app's test WebFlux controller, for instance using `@AuthenticationPrincipal ApiKeyIdentity` to return orders. **Never** use `mockUser()` or `mockJwt()` in tests verifying the API key filter; those mutators inject mocked authentication and can bypass `AuthenticationWebFilter`.

If constructing an in-process `WebTestClient` manually from the context, call `.apply(springSecurity())`; if using `bindToServer()` against a real random port, send the header over HTTP as above without using in-process client mutators.

### 10.2. Servlet and Reactive Cannot Share the Same Filter Class

| Servlet | Reactive |
| --- | --- |
| `OncePerRequestFilter` | `AuthenticationWebFilter` or custom `WebFilter` |
| `HttpServletRequest.getHeader(...)` | `ServerWebExchange.getRequest().getHeaders()` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `SecurityContextHolder` (request thread) | `ReactiveSecurityContextHolder` / Reactor Context |
| `AuthenticationEntryPoint` | `ServerAuthenticationEntryPoint` |
| `AccessDeniedHandler` | `ServerAccessDeniedHandler` |
| `MockMvc` | `WebTestClient` |

Never register a `OncePerRequestFilter` expecting it to authenticate requests on a reactive Netty server. And never use `@WithMockUser` to claim the `X-API-Key` converter executed.

## 11. Negative Cases That Belong in a Specialized Test Suite

A high-quality API key test suite must include more than `200`. At minimum, cover:

| Case | Input | Expected outcome and verification point |
| --- | --- | --- |
| Missing header | No `X-API-Key` | `401`, verifier not called |
| Empty/blank header | `X-API-Key:   ` | `401` per policy, service not accessed |
| Invalid header | `X-API-Key: invalid` | `401`, verifier was called |
| Revoked key | Key revoked in fixture | `401`, real verifier checks revocation state |
| Expired key | `expiresAt` before test clock | `401`, Clock/expiry policy has a negative test |
| Valid key, wrong scope | Identity holds `SCOPE_inventory.read` | `403`, service does not run |
| Valid key, right scope | Identity holds `SCOPE_orders.read` | `200`, matching tenant/client |
| Overly long header | Input exceeds design limit | Safely rejected, key never logged |
| Multiple key headers | Two different values | Ambiguous input rejected per contract |
| Wrong tenant | Tenant B key requests tenant A data | Cannot read A's data; test at service/database layer |
| Verifier outage | DB/Redis/IAM timeout | Fail closed; never treated as authenticated |
| Next request lacks key | After a previously accepted request | Still `401`, no SecurityContext leak |
| API outside partner scope | Another path | Not accidentally allowed due to missing fallback security chain |

**Distinguishing 401 and 403:** `401 Unauthorized` in an API indicates missing or invalid credentials; `403 Forbidden` indicates an authenticated caller lacking permissions. These are typical results with the sample entry point and handler. If your app defines a different response mapping, align tests with the approved policy.

### 11.1. What Else Should Be Verified Beyond HTTP Status?

- `verify(verifier).resolve("key-reader")`: the filter genuinely extracted and passed the raw credential to the verifier.
- `verifyNoInteractions(orders)`: invalid-key and unauthorized requests never invoke business services.
- Assert `tenantId` and `clientId` returned from the principal: user-controlled headers cannot alter the authenticated tenant.
- Assert exact `X-Auth-Handled-By` in demo tests: distinguishes entry point from access-denied handler.
- Assert revoked/expired keys are genuinely rejected when running the real verifier implementation, not merely a Mockito stub.
- Confirm no API keys appear in JSON responses, error messages, HTTP access logs, or test reports.

Note: asserting that the raw key appears in a Mockito call **does not authorize logging or printing production keys**. Use harmless fixtures only in tests.

## 12. Other Variants Requiring the Same Mindset

API keys are not the only custom authentication mechanism:

- **HMAC request signatures:** test timestamps, canonical requests, body digests, and signatures using test keys/secrets. `@WithMockUser` does not prove the HMAC verifier ran. Add cases for tampered bodies, expired timestamps, replayed nonces, and invalid signatures.
- **Trusted reverse-proxy identity headers:** prove headers are trusted only when arriving from a trusted proxy or over mTLS/authenticated transport. Never allow Internet clients to send `X-Authenticated-User` to impersonate a user.
- **mTLS client certificates:** `@WithMockUser` does not prove TLS handshakes or certificate validation. Use SSL server/client test fixtures with valid and invalid certificates.
- **Pre-authentication:** filters may read a principal pre-verified by a gateway; tests must confirm the trust boundary and admission conditions, not merely principal presence.
- **Custom bearer formats:** authentication filters/parsers must be tested with malformed, missing, expired, rotated-key, and foreign-issuer tokens; never let `jwt()` replace tests for a custom parser.

Pick the right testing layer: fast policy tests with mocked principals, mechanism tests with real filters/converters, and transport/protocol tests with real servers/clients when needed.

## 13. Design Mistakes That Make Tests "Green" While Leaving the System Unsafe

### 13.1. Calling the Controller Directly

`MockMvcBuilders.standaloneSetup(controller)` does not automatically register production Spring Security filters. Without the filter chain applied, a `200` only proves the controller executed. For custom API keys, use `@SpringBootTest + @AutoConfigureMockMvc` or build from the web application context with `springSecurity()`.

### 13.2. Mocking the Filter Under Test

If a test replaces `ApiKeyAuthenticationFilter` with a mock and pre-populates `SecurityContext`, the filter is no longer tested. Mock **backend dependencies** such as the verifier or repository, never the code that extracts credentials and builds authentication.

### 13.3. Putting `@WithMockUser` on the Whole Test Class

A class-level `@WithMockUser` annotation can accidentally keep "missing key" tests authenticated. Restrict that helper to standalone authorization tests, never tests proving the header mechanism.

### 13.4. Registering a Filter Before/After ETF Without Understanding Exception Handling

If an authentication filter runs before `ExceptionTranslationFilter`, exceptions thrown directly from it fall outside ETF's scope. Invoke a failure handler/entry point inside the filter, or use framework `AuthenticationFilter`/`AuthenticationWebFilter` designed for authentication. Do not blindly move the filter after ETF just to avoid `500` errors.

### 13.5. Returning 401 for Every Exception, Including Database Failures

An invalid key, a revoked key, and an unreachable key store are three distinct states. All three must deny access, yet observability and HTTP error policy should accurately reflect what happened. Returning `401` on every outage can mislead operations into thinking users sent bad keys.

### 13.6. Trusting Caller-Supplied Tenant or Authorities

Never accept `X-Tenant-Id` or `X-Scopes` declared by the caller and use them directly as the principal. Derive tenant and permissions exclusively from the verifier's trusted record; if a request specifies a tenant in the URL, verify it matches or belongs within the identity's permitted scope.

### 13.7. Skipping Real HTTP Server Tests When a Proxy/Gateway Exists

`MockMvc` cannot verify whether a proxy strips or rewrites headers, forwards over TLS, enforces header size limits, or rewrites paths. When your system uses an API gateway, reverse proxy, or service mesh, add integration tests covering those components rather than claiming "end-to-end" coverage from an in-process test alone.

## 14. Practice Exercise

1. Create `ApiKeyIdentity`, `ApiKeyVerifier`, `ApiKeyAuthenticationFilter`, and `PartnerApiSecurityConfig` as shown in sections 2–4.
2. Write `PartnerOrdersController` returning `clientId`, `tenantId`, and data from the service; never read tenant directly from a caller header.
3. Using `@SpringBootTest + @AutoConfigureMockMvc` and mocking the verifier/service, send `X-API-Key: key-reader`. Assert `200`, the expected principal, that the verifier was called once, and that the service queried the matching tenant.
4. Send requests with a missing key and with `invalid-key`. Assert `401`, that the entry point ran, and that the service was never called.
5. Send a valid key lacking `SCOPE_orders.read`. Assert `403`, that the denied handler ran, and that the service was never called.
6. Execute two consecutive requests: the first with a valid key, the second with no key. The second request must still return `401`.
7. Build a real verifier test implementation backed by a key store/expiry/revocation, adding cases for revoked keys, expired keys, duplicate headers, and cross-tenant requests. Use `Clock.fixed` if the verifier evaluates expiration logic.
8. Start the server with `@SpringBootTest(RANDOM_PORT)` and send the key via `TestRestTemplate`; ensure tests do not rely on `@WithMockUser`.
9. If your project uses WebFlux, replace the Servlet filter with `AuthenticationWebFilter`/`ReactiveAuthenticationManager`, use `WebTestClient` to send `X-API-Key`, and verify `ReactiveApiKeyVerifier`. Never use `mockJwt()` or `mockUser()` in tests checking real authentication.

**Completion criteria:** tests must prove that **the application's custom filter genuinely runs**, extracts the credential accurately, invokes the verifier, builds a principal with the right tenant/scopes, and distinguishes `200/401/403`. Pre-injecting `Authentication` cannot substitute for that evidence, even though it remains useful for post-authentication authorization tests.

## References

- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, `SecurityFilterChain`, filter ordering, and Servlet integration.
- [Spring Security — Adding Custom Filters](https://docs.spring.io/spring-security/reference/servlet/architecture.html#servlet-adding-filters): `addFilterBefore`, `addFilterAfter`, and filter registration considerations.
- [Spring Security — ExceptionTranslationFilter](https://docs.spring.io/spring-security/reference/servlet/architecture.html#servlet-exceptiontranslationfilter): `AuthenticationEntryPoint` and `AccessDeniedHandler`.
- [Spring Security — MockMvc Security Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): applying filters with `MockMvc` and security helpers.
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `ServerHttpSecurity`, `SecurityWebFilterChain`, `WebFilter`.
- [Spring Security — Reactive Authentication](https://docs.spring.io/spring-security/reference/reactive/authentication/index.html): `AuthenticationWebFilter` and Reactive authentication mechanisms.
- [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): configuring `WebTestClient` and `springSecurity()`.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): credential transmission, HTTPS, authorization, and API protection.
