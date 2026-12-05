# Keeping the Security Filter Chain Active When Mocking User Stores or External Services

> **Chapter:** HTTP Login  
> **Module:** SPRING_SECURITY_TESTING  
> **Focus:** Testing login, authorization, and HTTP protection layers with `spring-security-test` on Servlet (`MockMvc`) and Reactive (`WebTestClient`) applications while the user store or external services are mocked in a controlled way.

## 1. The Problem: Mocking Dependencies Without Disabling Security

An application often needs to look up accounts in a database, call an identity verification service, perform risk checks, or reach partner systems. These dependencies can be slow, flaky, or unsuitable to call for real in tests. We can mock them, yet **HTTP requests must still pass through the application's real security filter chain** if the goal is to verify login, authorization, and HTTP protection behavior.

Consider an API `POST /api/transfers`: only users with the `ADMIN` role may call it, the request must carry a CSRF token under the example's session/HTTP Basic configuration, and the controller queries `RiskClient` before accepting. Outcomes to distinguish:

| Request | Expected Result | Is `RiskClient` Called? |
| --- | --- | --- |
| No credentials, valid CSRF | `401 Unauthorized` | No |
| Wrong password, valid CSRF | `401 Unauthorized` | No |
| Valid login with only `USER` role, with CSRF | `403 Forbidden` | No |
| Valid `ADMIN` login, missing CSRF | `403 Forbidden` | No |
| Valid `ADMIN` login, with CSRF, service allows | `204 No Content` | Yes, once |

In real environments, `401` typically indicates unauthenticated or invalid credentials; `403` indicates authenticated without sufficient permissions, or rejected by a mechanism such as CSRF. **Actual status codes depend on the entry point, access-denied handler, and filter ordering configured by the application.** Notably, a POST missing CSRF may be blocked with `403` before HTTP Basic is processed, so the `401` tests below explicitly send valid CSRF.

### 1.1. The Right Boundary for Placing Mocks

```mermaid
flowchart LR
    A["MockMvc / WebTestClient<br/>HTTP request"] --> B["Real SecurityFilterChain /<br/>SecurityWebFilterChain"]
    B --> C["Authentication + authorization<br/>+ CSRF"]
    C -->|Denied| D["401 / 403"]
    C -->|Allowed| E["Real Controller / Handler"]
    B --> F["Real UserDetailsService"]
    F --> G["Mock UserDirectory"]
    E --> H["Mock RiskClient"]
    H --> I["Business response"]
```

Key points:

- **Mock the data store** `UserDirectory`, so `UserDetailsService` and `AuthenticationProvider` still perform lookups, password matching, and real `Authentication` creation via HTTP Basic or form login.
- **Mock the external service** `RiskClient` at the business boundary, so the controller is invoked only after the request clears the security filters.
- **Keep the security configuration used in production**: `SecurityFilterChain`, `SecurityWebFilterChain`, filter order, matchers, `PasswordEncoder`, `AuthenticationManager`, and HTTP protection mechanisms.
- **Do not use mocked identities to prove that login works.** `@WithMockUser`, `user()`, or `mockUser()` are helpful for testing authorization, but they pre-supply an authenticated identity.

## 2. Distinguishing Identity Mocks from Dependency Mocks

Two testing styles are frequently confused:

| Technique | What Is Mocked | Tests Password / Token Through HTTP Auth Mechanism? | Used For |
| --- | --- | --- | --- |
| `@WithMockUser` or `.with(user("alice"))` | `SecurityContext` / principal | No | Testing permissions, method security, endpoint behavior with an existing identity |
| `.with(httpBasic("alice", "secret"))` + mocked user store | Account data source | **Yes**, via `BasicAuthenticationFilter` and real provider if HTTP Basic is configured | Testing valid/invalid credentials, roles, `401/403` |
| `formLogin()` + mocked user store | Account data source | **Yes**, via form login filter if `formLogin` is enabled | Testing `POST /login`, authentication, and login sessions |
| Request with `Authorization: Bearer ...` + mocked `JwtDecoder` | Decoder's decode/verify step | Yes through bearer filter, **does not** verify real cryptography | Testing how HTTP bearer is handled and permissions from claims |
| `jwt()`, `oauth2Login()`, `oidcLogin()` | Test OAuth2/OIDC token or identity | Does not verify the full protocol / real token | Testing authorization, permission mapping, and controllers |
| Mock `RiskClient` or HTTP stub of partner service | Business dependency behind handler | Does not alter incoming HTTP authentication | Verifying that 401/403 prevents side effects and valid requests proceed |

`@WithMockUser` **does not necessarily disable the filter chain**: filters can still run to enforce authorization or CSRF. However, because an identity is pre-set, the test will not catch user lookup bugs, `PasswordEncoder` mismatches, or HTTP Basic/form login configuration errors. Choose the tool according to what actually needs proving.

## 3. Setting Up Servlet Tests with MockMvc

`spring-security-test` is required alongside the Spring Boot test starter. Gradle example:

```groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

To test the entire filter chain against the real application configuration, use:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class TransferSecurityIT {
    @Autowired MockMvc mvc;
}
```

`@SpringBootTest` loads the application context; `@AutoConfigureMockMvc(addFilters = true)` registers the context's filters on `MockMvc`. `addFilters` defaults to `true`, though writing it explicitly helps readers see the intent. Tests do not need to open a real HTTP port; requests travel through `MockMvc`, servlet filters, `DispatcherServlet`, and then the controller.

If building `MockMvc` manually from a web context, integrate Spring Security:

```java
MockMvc mvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` here is `SecurityMockMvcConfigurers.springSecurity()`. Using only `standaloneSetup(controller)` or disabling filters with `addFilters = false` can cause controller tests to pass even though requests would be blocked in the real application.

### 3.1. Application Model to Test

The code below is a minimal Servlet setup illustrating the mock boundary; real applications may have repositories, account tables, and dedicated HTTP clients.

```java
public record LocalAccount(
        String username,
        String passwordHash,
        String role) {}

public interface UserDirectory {
    Optional<LocalAccount> findByUsername(String username);
}

public interface RiskClient {
    boolean allowTransfer(String accountId);
}
```

`UserDetailsService` **is not mocked**. It converts data from `UserDirectory` into `UserDetails`; the real `PasswordEncoder` is used by Spring Security during password verification:

```java
@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/transfers")
                    .hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(UserDirectory directory) {
        return username -> directory.findByUsername(username)
            .map(account -> User.withUsername(account.username())
                .password(account.passwordHash())
                .roles(account.role())
                .build())
            .orElseThrow(() -> new UsernameNotFoundException(username));
    }
}
```

`roles("ADMIN")` creates the authority `ROLE_ADMIN`. Thus `hasRole("ADMIN")` is consistent with the data. When a project uses `hasAuthority("SCOPE_...")` or a custom JWT converter, tests must match that exact rule rather than adding a `ROLE_` prefix blindly.

The controller performs business actions only after passing the filter chain:

```java
@RestController
class TransferController {
    private final RiskClient riskClient;

    TransferController(RiskClient riskClient) {
        this.riskClient = riskClient;
    }

    @PostMapping("/api/transfers")
    ResponseEntity<Void> transfer(@RequestParam String accountId) {
        if (!riskClient.allowTransfer(accountId)) {
            return ResponseEntity.unprocessableEntity().build();
        }
        return ResponseEntity.noContent().build();
    }
}
```

In the real system, `UserDirectory` and `RiskClient` have Spring-managed implementations. In tests, we replace just those two beans with mocks. **Do not mock `SecurityConfig`, `SecurityFilterChain`, or `UserDetailsService`** because they are the components under verification.

### 3.2. HTTP Basic Test: Five Security Branches

The example below uses `@MockitoBean` (Spring Framework 6.2+; older Spring Boot versions can use `@MockBean`). Common Java imports are omitted; the main helpers come from `SecurityMockMvcRequestPostProcessors`, `MockMvcRequestBuilders`, `MockMvcResultMatchers`, and Mockito.

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class TransferSecurityIT {
    @Autowired MockMvc mvc;
    @Autowired PasswordEncoder passwordEncoder;

    @MockitoBean UserDirectory directory;
    @MockitoBean RiskClient riskClient;

    private void account(String username, String password, String role) {
        when(directory.findByUsername(username)).thenReturn(
            Optional.of(new LocalAccount(
                username, passwordEncoder.encode(password), role)));
    }

    @Test
    void anonymousRequestIsUnauthorized() throws Exception {
        mvc.perform(post("/api/transfers")
                .param("accountId", "A-42")
                .with(csrf()))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(riskClient);
    }

    @Test
    void wrongPasswordIsUnauthorized() throws Exception {
        account("bob", "correct-password", "ADMIN");

        mvc.perform(post("/api/transfers")
                .param("accountId", "A-42")
                .with(httpBasic("bob", "wrong-password"))
                .with(csrf()))
            .andExpect(status().isUnauthorized());

        verify(directory).findByUsername("bob");
        verifyNoInteractions(riskClient);
    }

    @Test
    void authenticatedUserWithoutRoleIsForbidden() throws Exception {
        account("alice", "alice-password", "USER");

        mvc.perform(post("/api/transfers")
                .param("accountId", "A-42")
                .with(httpBasic("alice", "alice-password"))
                .with(csrf()))
            .andExpect(status().isForbidden());

        verifyNoInteractions(riskClient);
    }

    @Test
    void missingCsrfIsForbidden() throws Exception {
        account("bob", "correct-password", "ADMIN");

        mvc.perform(post("/api/transfers")
                .param("accountId", "A-42")
                .with(httpBasic("bob", "correct-password")))
            .andExpect(status().isForbidden());

        verifyNoInteractions(riskClient);
    }

    @Test
    void authorizedRequestReachesBusinessService() throws Exception {
        account("bob", "correct-password", "ADMIN");
        when(riskClient.allowTransfer("A-42")).thenReturn(true);

        mvc.perform(post("/api/transfers")
                .param("accountId", "A-42")
                .with(httpBasic("bob", "correct-password"))
                .with(csrf()))
            .andExpect(status().isNoContent());

        verify(directory).findByUsername("bob");
        verify(riskClient).allowTransfer("A-42");
    }
}
```

How to interpret the assertions:

1. `httpBasic()` creates a syntactically valid HTTP Basic header **without pre-logging in**; `BasicAuthenticationFilter` reads the header and runs the application's real authentication flow.
2. `directory.findByUsername()` is mocked, yet the returned object holds **a password encoded with the real encoder**; entering the wrong password must be rejected.
3. `csrf()` creates a valid token for CSRF testing. It proves the filter checks the token; it **does not** replace separate tests for how the browser retrieves and sends tokens via real cookies/headers or forms.
4. `verifyNoInteractions(riskClient)` proves the request was rejected before calling the external service. This assertion is especially valuable for APIs performing transactions, data writes, or side effects.
5. The success branch asserts both the status code and the dependency invocation, preventing a situation where a matcher blocks all requests yet negative tests still pass.

In a real test suite, also add non-existent accounts, locked/expired accounts, missing `Authorization`, empty passwords, other roles, and business error responses from `RiskClient`. For business errors from a mocked service, make sure the user cleared authentication and authorization before asserting `422` or `5xx`.

### 3.3. When the Application Uses Form Login

Applies only when production enables `http.formLogin(...)`. With `UserDirectory` mocked as above, use a login request rather than `@WithMockUser`:

```java
account("bob", "correct-password", "ADMIN");

mockMvc.perform(formLogin()
        .user("bob")
        .password("correct-password"))
    .andExpect(authenticated().withUsername("bob"));

mockMvc.perform(formLogin()
        .user("bob")
        .password("wrong-password"))
    .andExpect(unauthenticated());
```

`formLogin()` is a request builder from `SecurityMockMvcRequestBuilders`; `authenticated()` and `unauthenticated()` are result matchers from `SecurityMockMvcResultMatchers`. Also test success/failure redirects, session fixation, logout, and CSRF per the application's configuration. When testing a protected request **after login**, pass the appropriate session/SecurityContext to the subsequent request; each `perform` creates a new request and does not maintain a session automatically.

## 4. Test Slices and MockMvc Configuration: Common Traps

`@WebMvcTest(TransferController.class)` tests the MVC layer quickly, yet loads only a slice of the application context. It may omit `SecurityFilterChain` configuration depending on package/import layout; a default filter chain returning `401/403` **is not guaranteed** to match the policy running in production.

If you must use a slice, import the security configuration under verification and mock the corresponding dependent beans:

```java
@WebMvcTest(TransferController.class)
@Import(SecurityConfig.class)
class TransferMvcSliceTest {
    @Autowired MockMvc mvc;
    @MockitoBean UserDirectory directory;
    @MockitoBean RiskClient riskClient;
}
```

Because `SecurityConfig` also supplies `UserDetailsService` and `PasswordEncoder`, this sample slice retains the necessary security links. Still, you must check for additional beans in the real application config, such as custom filters, `AuthenticationProvider`s, JWT converters, custom handlers, or method security. Use `@SpringBootTest` when the goal is full-fidelity security configuration.

Do not fix a `403` test failure by adding `@AutoConfigureMockMvc(addFilters = false)`, adding `permitAll()` in test configuration, or replacing `SecurityFilterChain` with a mock. Those changes alter what is being measured. Identify whether the error lies in credentials, CSRF, roles, matchers, or dependent beans.

## 5. Equivalent in Reactive Applications with WebTestClient

In WebFlux, requests pass through `SecurityWebFilterChain`, not Servlet's `FilterChainProxy`. The principle remains the same: mock `ReactiveUserDetailsService` or its backing repository, mock external services, and send requests through the real security `WebFilter`s.

Example Reactive application configuration for HTTP Basic and CSRF:

```java
@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.POST, "/api/transfers")
                .hasRole("ADMIN")
            .anyExchange().authenticated())
        .httpBasic(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
```

When binding `WebTestClient` directly to the Spring application context, apply the security test configurer to wire the filter chain accurately:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveTransferSecurityIT {
    @Autowired ApplicationContext applicationContext;
    @Autowired PasswordEncoder passwordEncoder;
    @MockitoBean ReactiveUserDetailsService reactiveUsers;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(applicationContext)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();

        when(reactiveUsers.findByUsername("bob")).thenReturn(
            Mono.just(User.withUsername("bob")
                .password(passwordEncoder.encode("correct-password"))
                .roles("ADMIN")
                .build()));
    }

    @Test
    void csrfAndHttpBasicStillProtectReactiveEndpoint() {
        client.post()
            .uri("/api/transfers")
            .headers(h -> h.setBasicAuth("bob", "correct-password"))
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(SecurityMockServerConfigurers.csrf())
            .post()
            .uri("/api/transfers")
            .headers(h -> h.setBasicAuth("bob", "correct-password"))
            .exchange()
            .expectStatus().isNoContent();
    }
}
```

The example assumes the Reactive application already has a `POST /api/transfers` handler returning `204` on success, with the handler's business dependencies configured/mocked to permit the request. `reactiveUsers` is mocked here to illustrate replacing `ReactiveUserDetailsService` directly; if you are testing the account-loading logic itself, keep that service real and mock the reactive repository beneath it. As with Servlet, add unauthenticated, wrong-password, and insufficient-role cases, and verify the business service is not called on denied branches.

`WebTestClient.mutateWith(mockUser("bob"))` is appropriate when testing authorization with an existing principal. It does not prove HTTP Basic processed credentials. If a test uses `bindToServer()` against a real HTTP port, send standard headers/cookies/tokens; test configurers that mock `SecurityContext` only apply in test-client mode bound to the server application context.

## 6. JWT, OAuth2, and OIDC: Choosing the Mock Point by Goal

Although the main example uses HTTP Basic, the layering principle also applies when an application is an OAuth2 Resource Server or OIDC client.

### 6.1. Testing the HTTP Bearer Filter When Mocking JwtDecoder

To test the path of an `Authorization: Bearer ...` header through the resource server filter, production config must enable `oauth2ResourceServer(oauth2 -> oauth2.jwt(...))`. In tests, mock `JwtDecoder` and send a real header:

```java
@MockitoBean JwtDecoder jwtDecoder;

@Test
void bearerHeaderIsProcessedBySecurityChain() throws Exception {
    Jwt token = Jwt.withTokenValue("test-token")
        .header("alg", "RS256")
        .subject("alice")
        .claim("scope", "profile:read")
        .build();
    when(jwtDecoder.decode("test-token")).thenReturn(token);

    mockMvc.perform(get("/api/profile")
            .header(HttpHeaders.AUTHORIZATION, "Bearer test-token"))
        .andExpect(status().isOk());

    verify(jwtDecoder).decode("test-token");
}
```

This test assumes `GET /api/profile` exists and requires a permission matching `SCOPE_profile:read` (according to the converter used by the application). `BearerTokenAuthenticationFilter` still extracts the token from the request, calls the decoder, builds the authentication, and enforces authorization. **Because the decoder is mocked, this test does not verify signature, issuer, audience, or JWT expiration using a real validator.** To verify those aspects, keep the real decoder and use test keys/JWKs plus a stub JWKS endpoint if needed.

For tests focusing solely on permissions or controllers, you can use `jwt()` from `SecurityMockMvcRequestPostProcessors`:

```java
mockMvc.perform(get("/api/profile")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_profile:read"))))
    .andExpect(status().isOk());
```

This call pre-populates `JwtAuthenticationToken` for the test; it does not prove the bearer header was parsed or `JwtDecoder` was invoked. Separate tests must cover missing tokens, malformed tokens, invalid claims, and insufficient permissions; do not equate authorization tests with JWT verification tests.

### 6.2. OAuth2 Login and OIDC

`oauth2Login()` and `oidcLogin()` from `spring-security-test` create a logged-in identity (e.g., an OIDC user with claims and authorities). They are suitable for testing routes protected by `OAuth2AuthenticationToken`, role/claim mapping, or using the principal in controllers. They **do not execute the full authorization-code redirect, callback, code-for-token exchange, ID Token validation, or UserInfo endpoint call**.

If the requirement is to verify the end-to-end OIDC login flow, keep the corresponding filters/clients and stub the identity provider at the appropriate HTTP/OAuth2 boundary (authorization, token, JWK, UserInfo), while asserting `state`, `nonce`, redirect URI, and session per application design. Mocking a downstream business client behind login cannot substitute for those tests.

## 7. Mocking External Services So Tests Catch Security Bugs

For dependent clients such as `RiskClient`, choose one of two levels:

| Simulation Style | What Remains Real | When Appropriate |
| --- | --- | --- |
| `@MockitoBean RiskClient` | Security filters, controller, service calling client | Testing 401/403, business call ordering, call counts, behavior when partner returns statuses |
| HTTP stub, e.g. WireMock or MockWebServer | Security filters **and** HTTP client logic (serialization, headers, timeout mapping) | Testing the contract between the app and external service without calling real infrastructure |

At both levels, test **denied paths** and **allowed paths**. Asserting `verifyNoInteractions(riskClient)` on `401/403` branches and `verify(riskClient).allowTransfer(...)` on the `204` branch forms a paired proof. Do not assert only status codes: a controller might accidentally call the service before denying access, creating side effects or leaking data even when the final status code looks right.

If an application has a custom filter that calls an identity/risk service before the controller, mock the client that filter depends on and **keep that custom filter in the chain**. In that case, do not mechanically assert "zero client calls on every denied request"; identify the exact step where the filter needs to call the client to make its decision.

## 8. Diagnostic Checklist When Security Tests Misbehave

| Symptom | Cause to Check |
| --- | --- |
| Test returns 200 despite no credentials | `addFilters=false`, `standaloneSetup`, filter chain not registered, overly broad `permitAll` matcher |
| Test returns 401 despite `@WithMockUser` | Are the right Spring test listener and security test integration active? Is context set at the right moment? Does the endpoint use a different security mechanism? |
| Test returns 403 even with valid credentials | Missing CSRF, wrong role/authority, unexpected request matcher, or custom authorization |
| Test returns 401 with valid credentials | Mocked user store does not return account, password not encoded properly, `PasswordEncoder` differs from production, account disabled/locked |
| JWT test passes yet forged/bad-signature tokens get through | Using `jwt()` or mocking `JwtDecoder`, so real signature verification is untested |
| Negative tests pass yet production leaks access | Slice lacks production security config, asserting status only without checking positive path/side effects |
| Reactive test bypasses security | `WebTestClient` not bound to application context with `springSecurity()` or testing handler directly |

When investigating, set `org.springframework.security` logging to DEBUG in the test environment to observe the filter chain and authorization decisions; never log real tokens, passwords, or personal data. Verify the exact route, HTTP method, CSRF repository, authority prefix, and per-`SecurityFilterChain` security settings.

## 9. Practice Exercise and Passing Criteria

Keep the transfer endpoint from the example; replace `UserDirectory` and `RiskClient` with mocks. Write independent test cases for non-existent account, wrong password, right password lacking permission, right permission missing CSRF, both valid, and external service denial. Then add a read endpoint requiring only `USER` and verify the corresponding role matcher. If switching to Reactive, implement the same matrix with `WebTestClient` and ensure `SecurityWebFilterChain` is loaded from the application context.

A test suite meets the criteria when:

1. HTTP requests genuinely pass through the application's filter chain, including appropriate authentication and authorization.
2. Only dependencies needing control are mocked; passwords/roles/tokens enter the system at the point matching the test's objective.
3. `401` and `403` cases confirm business actions are blocked, while the success case confirms the action is called properly.
4. CSRF, roles, sessions, bearer/JWT, and OAuth2/OIDC are tested at the appropriate level; results do not claim more than what the mocks can prove.
5. Tests do not alter production security configuration just to produce expected status codes.

**Rule to remember:** To verify HTTP security, mock **dependent data and services** while keeping **the request path through the security mechanism** intact. To verify a mocked part (such as JWT signature validation or OIDC code exchange), add a deeper test where that part runs for real.
