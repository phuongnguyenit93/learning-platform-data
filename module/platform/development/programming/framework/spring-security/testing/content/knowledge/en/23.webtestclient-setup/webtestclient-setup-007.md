# mutateWith and Per-Case Identity Configuration

## 1. Why Does Each Test Case Need Its Own Identity?

Suppose a WebFlux application has three HTTP protection rules:

- Any authenticated user can view `GET /api/me`.
- Only users with `ROLE_ADMIN` can view `GET /admin`.
- Only principals with authority `SCOPE_reports:read` can view `GET /api/reports/42`.

A test class must sequentially test an unauthenticated guest, `alice` with admin rights, `bob` lacking permissions, and a mock JWT with the report-reading scope. If a default identity is attached to the entire test class, cases can accidentally inherit each other's permissions or fail to describe real requests accurately.

`WebTestClient.mutateWith(...)` lets you create a **customized WebTestClient from an existing client**, applying a test configurer such as `mockUser(...)`, `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`, `mockAuthentication(...)`, or `csrf()`. You can keep an **unauthenticated base client**, and only derive a client with an identity in each individual case, keeping tests clear and maintainable.

This lesson belongs to the **WebTestClient Setup** chapter of the **SPRING_SECURITY_TESTING** module. The broader goal is verifying authentication, authorization, and HTTP protection on Servlet/Reactive with `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC. The topic here focuses on **Reactive WebFlux**: how to use `mutateWith` in context, how to avoid authentication leakage between cases, and how to understand the limits of tests with mocked identities.

After this lesson, you will be able to:

1. Set up `WebTestClient` bound to a WebFlux application and real security filter chain.
2. Use `mutateWith(mockUser(...))` to test permissions and 401/403/200 statuses per request.
3. Use `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`, and `mockAuthentication(...)` for their intended purposes.
4. Combine `mutateWith(csrf())` with authentication when sending HTTP POST.
5. Distinguish a mock client bound directly to `ApplicationContext` from a client sending HTTP to a real server.
6. Structure tests so each identity and permission set is specified explicitly, independent of execution order.

## 2. Which Part of WebTestClient Does mutateWith Operate On?

In WebFlux tests integrated with Spring Security, the test flow is typically:

```mermaid
flowchart LR
    A["Base WebTestClient"] --> B["mutateWith(mockUser / mockJwt / ...)"]
    B --> C["Customized WebTestClient"]
    C --> D["Simulated HTTP exchange via WebFlux"]
    D --> E["SecurityWebFilterChain"]
    E --> F{"Authenticated, authorized?"}
    F -->|Unauthenticated| G["401 or redirect per entry point"]
    F -->|Insufficient permissions| H["403"]
    F -->|Authorized| I["Controller / handler"]
```

`mutateWith(...)` accepts a `WebTestClientConfigurer` (a configurer for the test client). Helpers like `mockUser` and `mockJwt` live in `SecurityMockServerConfigurers` from `spring-security-test`. For a client connected directly to a WebFlux `ApplicationContext`, they can populate authentication into the **mock server exchange / reactive security context** that Spring Security uses when evaluating authorization.

Crucially, `mutateWith(...)` **returns a new customized WebTestClient**. You do not need to mutate global configuration, log in through an actual endpoint, or keep the same mock identity across unrelated tests.

```java
WebTestClient asAlice = baseClient.mutateWith(
    mockUser("alice").roles("ADMIN")
);

WebTestClient asBob = baseClient.mutateWith(
    mockUser("bob").roles("USER")
);

// The base client is still used for anonymous requests.
baseClient.get().uri("/admin").exchange()
    .expectStatus().isUnauthorized();

// Two clients derived from the same baseline,
// but receiving two different identities.
asAlice.get().uri("/admin").exchange()
    .expectStatus().isOk();

asBob.get().uri("/admin").exchange()
    .expectStatus().isForbidden();
```

The statuses above assume a configuration using an **HTTP Basic entry point** (anonymous gets 401), a `hasRole("ADMIN")` rule for `/admin`, and a controller returning success. If the application uses form/OAuth2 login, anonymous requests may receive **302** to a login page; always assert statuses matching the real configuration.

### 2.1. Do Not Confuse mutateWith with Modifying an HTTP Header

`mockUser()` does not simply add an `Authorization` header. It supplies a mock principal and authorities into Spring Security's testing mechanism. Therefore:

- There is no need to provide `alice`'s password.
- It does not pass through a password encoder, authentication manager, or real login API.
- It does not prove that a cookie/session, bearer token, OIDC callback, or JWT signature is valid.
- It still tests authorization rules on `SecurityWebFilterChain` and controller behavior with a pre-populated principal.

If the goal is to test that the Bearer header is parsed and a JWT is verified, you must send a genuinely signed token via `Authorization: Bearer ...` with a real `ReactiveJwtDecoder` in an integration test. `mutateWith(mockJwt())` addresses a different goal: **fast authorization testing with a mock JWT authentication**.

### 2.2. Comparing Ways to Set Authentication

| Tool | Typical Scope | Constructed Data | Purpose |
|---|---|---|---|
| `mutateWith(mockUser(...))` | Client created for a specific case / request | User + roles/authorities | Permissions of an authenticated user |
| `mutateWith(mockJwt())` | WebFlux test client | Mock JWT authentication | Scope/authority rules, JWT principal |
| `mutateWith(mockOAuth2Login())` | WebFlux test client | Mock OAuth2 login authentication | Post-OAuth2-login logic |
| `mutateWith(mockOidcLogin())` | WebFlux test client | Mock OIDC principal, ID Token/UserInfo | Post-OIDC-login logic |
| `mutateWith(mockAuthentication(...))` | WebFlux test client | Test-constructed `Authentication` | Custom principal, custom authorities |
| `mutateWith(csrf())` | WebFlux test client | Valid mock CSRF token | Testing CSRF-protected POST/PUT/PATCH/DELETE |
| `@WithMockUser` | Test method/class running with Spring Test context | Mock security context created by TestExecutionListener | Cases with a default identity |
| Servlet `MockMvc.with(user(...))` | Servlet request | Spring MVC mock authentication | Equivalent in intent, different API |

Do not invoke `MockMvc` post-processors like `with(user(...))` directly on `WebTestClient`; the two helper families have different types and mechanisms. Do not use `@WithMockUser` in place of `mockJwt()` if the controller actually requires a `Jwt` principal.

## 3. Proper WebTestClient Setup for Mock WebFlux Security

The test suite requires compatible versions of Spring WebFlux, Spring Security, and `spring-security-test`:

```kotlin
// build.gradle.kts - illustrates dependencies in a Spring Boot application
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")
    // Needed when the example includes JWT, OAuth2, and OIDC principals.
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 3.1. WebTestClient Bound to the Application Context

When manually building WebTestClient to run through a mock server exchange, use:

```java
@Autowired
ApplicationContext applicationContext;

WebTestClient baseClient = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` is a static helper from `SecurityMockServerConfigurers`. It configures the test infrastructure so mock authentication helpers work with Spring Security WebFlux. The client must bind to a **real WebFlux application context with `SecurityWebFilterChain`**; if you build a client bound to a standalone controller without loading the security chain, 401/403 assertions may not test the filters you expect.

If using Spring Boot:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
class MyWebFluxTest {

    @Autowired
    WebTestClient webTestClient;
}
```

The client provided by `@AutoConfigureWebTestClient` is normally already bound to the test context. Verify that it is a **Reactive application**, especially if Spring MVC is also on the classpath: some Boot configurations prioritize MVC when both starters are present. You can explicitly set the web application type to reactive in a test profile and verify that the security chain is loaded.

With `@WebFluxTest`, the test loads only the selected WebFlux slice; you must `@Import` the required security beans, controllers, and dependencies so cases actually traverse the security chain. With manual `bindToApplicationContext` creation, always call `apply(springSecurity())` so mock principals work properly.

### 3.2. Commonly Used Imports

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpMethod;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockAuthentication;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
```

If you only use a few helpers, import only the ones needed. Other imports for `DemoSecurity` and `DemoController` can be added by the IDE.

## 4. Runnable Example: Sample API with Four Authorization Rules

For clear tests, consider a WebFlux application using HTTP Basic for unauthenticated requests. Illustrative security policy and controller:

```java
@Configuration
@EnableWebFluxSecurity
class DemoSecurity {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .pathMatchers(HttpMethod.GET, "/api/oidc-email")
                    .authenticated()
                .pathMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .pathMatchers(HttpMethod.GET, "/admin")
                    .hasRole("ADMIN")
                .pathMatchers(HttpMethod.POST, "/api/notes")
                    .hasRole("EDITOR")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

With Java 17+, a minimal controller returning easy-to-assert values:

```java
@RestController
class DemoController {

    @GetMapping("/api/me")
    Mono<String> me(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }

    @GetMapping("/api/reports/42")
    Mono<String> report() {
        return Mono.just("report-42");
    }

    @GetMapping("/admin")
    Mono<String> admin() {
        return Mono.just("admin-dashboard");
    }

    @PostMapping("/api/notes")
    Mono<String> createNote() {
        return Mono.just("created");
    }

    @GetMapping("/api/oidc-email")
    Mono<String> idTokenEmail(
            @AuthenticationPrincipal OidcUser user) {
        if (user == null) {
            return Mono.error(
                new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED));
        }
        return Mono.justOrEmpty(
            user.getIdToken().getClaimAsString("email"));
    }
}
```

Additional imports include `@Configuration`, `@EnableWebFluxSecurity`, `@Bean`, `ServerHttpSecurity`, `SecurityWebFilterChain`, `HttpMethod`, `Customizer`, `@RestController`, `@GetMapping`, `@PostMapping`, `@AuthenticationPrincipal`, `Principal`, `Mono`, `OidcUser`, `ResponseStatusException`, and `HttpStatus`.

The sample application intentionally configures only **HTTP Basic and authorization rules**, without a real Bearer JWT decoder, OAuth2 Client, or OIDC login. That is still sufficient for `mockJwt()` and `mockOidcLogin()` to test **authorization with mock authentication**; they do not require a real resource server or OAuth2 client to be enabled. To test real token protocols, add the corresponding configuration and a separate integration test class.

`hasRole("ADMIN")` actually checks for authority `ROLE_ADMIN`; `hasAuthority("SCOPE_reports:read")` checks for that exact authority string. The two forms are not interchangeable: if you already have the `ROLE_` prefix, do not pass `"ROLE_ADMIN"` directly to `roles(...)` because the helper automatically adds the prefix.

## 5. Per-Case Identity Testing with mockUser

This is the simplest way to clearly express who is allowed to do what.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
class PerCaseIdentityTest {

    @Autowired
    WebTestClient baseClient;

    @Test
    void anonymousCannotReadOwnProfile() {
        baseClient.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void aliceSeesHerOwnName() {
        baseClient
            .mutateWith(mockUser("alice").roles("USER"))
            .get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");
    }

    @Test
    void adminCanReadAdminPage() {
        baseClient
            .mutateWith(mockUser("alice").roles("ADMIN"))
            .get()
            .uri("/admin")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("admin-dashboard");
    }

    @Test
    void ordinaryUserIsForbiddenAtAdminPage() {
        baseClient
            .mutateWith(mockUser("bob").roles("USER"))
            .get()
            .uri("/admin")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

These tests verify precisely:

| Test | Identity | Rule | Result |
|---|---|---|---|
| Anonymous requests `/api/me` | None | `authenticated()` | 401 (HTTP Basic entry point) |
| Alice requests `/api/me` | `ROLE_USER` | `authenticated()` | 200, returns `alice` |
| Alice requests `/admin` | `ROLE_ADMIN` | `hasRole("ADMIN")` | 200 |
| Bob requests `/admin` | `ROLE_USER` | `hasRole("ADMIN")` | 403 |

When testing `isForbidden()`, ensure the identity is **authenticated** yet lacks permission. Without `mockUser(...)`, an anonymous request usually goes through the authentication entry point and yields 401/302; that does not verify "authenticated but insufficient permissions" authorization.

### 5.1. Start from an Unmocked Base Client and Derive Per-Case Clients

A common anti-pattern:

```java
// Misleading when sharing a mutable field across tests.
private WebTestClient client;

@BeforeEach
void setup() {
    client = injectedClient.mutateWith(
        mockUser("admin").roles("ADMIN")
    );
}
```

The snippet above sets admin by default for every test in the class. If a test forgets to override it, it runs with admin privileges and can return a **false 200** on an endpoint ordinary users are not allowed to reach.

A clearer approach:

```java
@Autowired
WebTestClient baseClient;

@Test
void compareTwoRoles() {
    WebTestClient asAdmin = baseClient.mutateWith(
        mockUser("alice").roles("ADMIN")
    );
    WebTestClient asUser = baseClient.mutateWith(
        mockUser("bob").roles("USER")
    );

    asAdmin.get().uri("/admin")
        .exchange().expectStatus().isOk();

    asUser.get().uri("/admin")
        .exchange().expectStatus().isForbidden();
}
```

Key point: `baseClient` carries no mock authentication; `asAdmin` and `asUser` are derived from the same baseline. Never reuse `asAdmin` for requests meant to run as `bob`. If comparing two identities in **the same test**, each `mutateWith(...)` call should start from a known baseline.

### 5.2. roles and authorities Are Different

`mockUser("alice").roles("ADMIN")` creates authority `ROLE_ADMIN`. If using `authorities(...)`, pass the exact authority name:

```java
baseClient.mutateWith(
    mockUser("alice").authorities(
        new SimpleGrantedAuthority("ROLE_ADMIN")
    )
);
```

Both ways satisfy `hasRole("ADMIN")` in the configuration above. For the `hasAuthority("SCOPE_reports:read")` rule, pass the scope authority:

```java
baseClient.mutateWith(
    mockUser("alice").authorities(
        new SimpleGrantedAuthority("SCOPE_reports:read")
    )
);
```

Using `roles("reports:read")` creates `ROLE_reports:read`, which is **not** equivalent to `SCOPE_reports:read`. Tests should reflect the application's actual converter rather than picking a permission string just to make tests pass.

## 6. Testing JWT Authentication with mockJwt

With a Resource Server, `SecurityMockServerConfigurers.mockJwt()` creates an authentication carrying a mock `Jwt`. You can specify subject, claims, and authorities to test scope-based policies:

```java
@Test
void jwtWithReadScopeCanOpenReport() {
    baseClient
        .mutateWith(mockJwt()
            .jwt(jwt -> jwt
                .subject("alice")
                .claim("scope", "reports:read"))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports:read")))
        .get()
        .uri("/api/reports/42")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("report-42");
}

@Test
void jwtWithoutReadScopeIsForbidden() {
    baseClient
        .mutateWith(mockJwt()
            .jwt(jwt -> jwt.subject("bob"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_profile")))
        .get()
        .uri("/api/reports/42")
        .exchange()
        .expectStatus().isForbidden();
}
```

Here `.authorities(...)` is specified **explicitly** so we know exactly what enters the authorization rule. When a real application has a custom `JwtGrantedAuthoritiesConverter`, a mock test manually passing authorities **does not prove that the `scope` claim is mapped properly by the converter**. To test the mapping, test the converter separately or send a real bearer token through `ReactiveJwtDecoder` + the authentication converter in an integration test.

The two outcomes in the example:

- Has `SCOPE_reports:read` → authorization allows → controller `200`.
- Has `Jwt` authentication without that authority → `403`.

They do not check the JWT signature, issuer, audience, `exp`, `nbf`, Bearer header parsing, or JWKS retrieval. A token with a plausible payload can still be invalid in production; keep real token authentication tests separate when evaluating token security.

### 6.1. When Is a Real Bearer Token Needed?

If the requirement is "a JWT missing a required claim must return 401" or "an expired token is rejected", `mockJwt()` is unsuitable because it bypasses the decoder. In that case, you must:

1. Configure a WebFlux resource server with a real `ReactiveJwtDecoder`.
2. Generate tokens signed with a test key covering valid and invalid cases.
3. Send the `Authorization: Bearer <token>` header using `WebTestClient.headers(h -> h.setBearerAuth(token))`.
4. Verify 401 for invalid tokens, 403 for valid tokens with insufficient permissions, and 200 for valid tokens with sufficient permissions.

For the current model that only configures HTTP Basic, `mockJwt()` tests are **authorization tests** over mock authentication; you should not conclude the API is configured to accept real JWTs.

## 7. Mock OAuth2 Login and OIDC Login with the Right Principal Type

An application may use OAuth2 Login or OIDC Login to establish a user session. In controller tests, we often just need to supply an authenticated principal.

### 7.1. Mock OAuth2 Login

```java
@Test
void oauth2LoginCanAccessAuthenticatedEndpoint() {
    baseClient
        .mutateWith(mockOAuth2Login()
            .attributes(attrs -> {
                attrs.put("name", "Alice Demo");
                attrs.put("department", "engineering");
            }))
        .get()
        .uri("/api/me")
        .exchange()
        .expectStatus().isOk();
}
```

`mockOAuth2Login()` creates an OAuth2 authentication without running the authorization-code redirect, exchanging the code at the Token Endpoint, or calling a real UserInfo endpoint. This is the choice for logic depending on `OAuth2User`. If the controller expects an `OidcUser` principal and ID Token data, use `mockOidcLogin()`.

### 7.2. Mock OIDC Login, Testing ID Token Claims Specifically

```java
@Test
void oidcPrincipalSuppliesIdTokenClaims() {
    baseClient
        .mutateWith(mockOidcLogin()
            .idToken(idToken -> idToken
                .claim("sub", "subject-123")
                .claim("email", "alice@example.test"))
            .userInfoToken(userInfo -> userInfo
                .claim("sub", "subject-123")
                .claim("email", "user-info@example.test")))
        .get()
        .uri("/api/oidc-email")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("alice@example.test");
}
```

The snippet above intentionally sets **different** emails between `OidcIdToken` and `OidcUserInfo`. The endpoint explicitly reads `OidcUser.getIdToken()`, so the result must be `alice@example.test`. If you accidentally used `OidcUser.getClaims().get("email")`, the actual source could be affected by claim merging.

`mockOidcLogin()` can be appropriate for testing permissions or post-login claim handling, but **does not verify the ID Token signature, nonce, issuer, callback, state, or UserInfo over the network**. Those are the responsibility of OAuth2/OIDC Client integration tests with a mock provider that controls the necessary endpoints.

### 7.3. Avoid Using the Wrong Principal Type

| Usage Site | Appropriate Mock | Note |
|---|---|---|
| Endpoint reads `Authentication.getName()` or authorities | `mockUser`, `mockAuthentication`, or matching mock OAuth2/JWT | Test only needs an authenticated principal |
| Endpoint requires `@AuthenticationPrincipal Jwt` | `mockJwt()` | `mockUser()` normally does not provide a `Jwt` |
| Endpoint requires `@AuthenticationPrincipal OidcUser` | `mockOidcLogin()` | `mockOAuth2Login()` is not OIDC by default |
| Endpoint requires OAuth2 attributes | `mockOAuth2Login()` | Tests attributes from the constructed OAuth2User |
| Endpoint requires real bearer verification | Send Authorization header + decoder | Mock post-processors do not prove token validity |

A test attaching the wrong principal can return 500 or empty data even when the authorization rule passes. A valuable test must choose the authentication type matching **the exact data source the controller reads**.

## 8. Using mockAuthentication When a Custom Authentication Object Is Needed

When the application uses a principal from an internal system or custom authorities, `mockAuthentication(...)` places a test-constructed `Authentication` into the Reactive SecurityContext:

```java
@Test
void customAuthenticationCanUseAdminEndpoint() {
    Authentication authentication =
        new UsernamePasswordAuthenticationToken(
            "service-user",
            "unused",
            List.of(
                new SimpleGrantedAuthority("ROLE_ADMIN")
            )
        );

    baseClient
        .mutateWith(mockAuthentication(authentication))
        .get()
        .uri("/admin")
        .exchange()
        .expectStatus().isOk();
}
```

With the three-argument constructor above, Spring Security creates a `UsernamePasswordAuthenticationToken` with an authority list and authenticated status. Imports: `org.springframework.security.authentication.UsernamePasswordAuthenticationToken`, `org.springframework.security.core.Authentication`, `SimpleGrantedAuthority`, and `java.util.List`.

When using `mockAuthentication`, construct the object matching the application's contract: `isAuthenticated()`, principal, authorities, details, and expected data. This is still a **mock identity**, so the test does not prove AuthenticationManager/AuthenticationProvider processed real login credentials.

If you need custom authorities or `SecurityContext` in Servlet, use the corresponding `MockMvc` helpers such as `securityContext(...)`. In Reactive, `mockAuthentication(...)` works with `SecurityMockServerConfigurers` for the mock server exchange.

## 9. Combining csrf() and Identity for HTTP POST

CSRF protection is a separate concern from access permissions. A request with valid authentication can still receive **403 Forbidden** when missing a CSRF token, even if `hasRole("EDITOR")` is satisfied.

With `DemoSecurity` having default CSRF enabled and `POST /api/notes` requiring `ROLE_EDITOR`:

```java
@Test
void editorWithoutCsrfIsForbidden() {
    baseClient
        .mutateWith(mockUser("alice").roles("EDITOR"))
        .post()
        .uri("/api/notes")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void editorWithCsrfCanCreateNote() {
    baseClient
        .mutateWith(mockUser("alice").roles("EDITOR"))
        .mutateWith(csrf())
        .post()
        .uri("/api/notes")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("created");
}

@Test
void unauthorizedRoleWithCsrfIsStillForbidden() {
    baseClient
        .mutateWith(mockUser("bob").roles("USER"))
        .mutateWith(csrf())
        .post()
        .uri("/api/notes")
        .exchange()
        .expectStatus().isForbidden();
}
```

The three cases separate the causes:

| Authentication | CSRF | Authorization | Result |
|---|---|---|---|
| `ROLE_EDITOR` | Missing | Sufficient permission but CSRF fails | 403 |
| `ROLE_EDITOR` | Valid per test helper | Sufficient permission | 200 with demo controller |
| `ROLE_USER` | Valid | Insufficient permission | 403 |

The two 403s have different causes. To tell which case tests CSRF, explicitly set an identity with sufficient permissions first. `mutateWith(csrf())` is a **mock CSRF token for tests** and does not perform end-to-end token issuance from an HTML form/cookie over real HTTP; to test CSRF token generation and validation end-to-end, test the corresponding HTTP flow.

For a completely stateless bearer-token API that does not use session/cookie authentication, CSRF may be disabled according to an evaluated design. If the application uses browser login cookies, do not disable CSRF just to make POST tests pass.

## 10. Isolating Identities: One Test, Multiple Personas, Multiple Requests

Isolation is not merely giving each test a username, but ensuring **no request inherits the wrong permissions** from reusing a mocked client.

### 10.1. Start from an unmocked baseline

You can define shared helpers:

```java
@Autowired
WebTestClient baseClient;

private WebTestClient asAdmin() {
    return baseClient.mutateWith(
        mockUser("admin").roles("ADMIN"));
}

private WebTestClient asUser(String username) {
    return baseClient.mutateWith(
        mockUser(username).roles("USER"));
}
```

Then:

```java
@Test
void checksAdminAndUserIndependently() {
    asAdmin().get().uri("/admin")
        .exchange().expectStatus().isOk();

    asUser("bob").get().uri("/admin")
        .exchange().expectStatus().isForbidden();

    baseClient.get().uri("/admin")
        .exchange().expectStatus().isUnauthorized();
}
```

Avoid reassigning `baseClient = baseClient.mutateWith(...)` in `@BeforeEach`, especially when multiple callers invoke helpers. Each helper above **always starts from the same unmocked baseline**.

### 10.2. A mutated client can be reused for multiple requests

`mutateWith(mockUser("alice"))` configures the identity for **every exchange created from the returned WebTestClient**, not just a single `get()` call. This is helpful when requests in one case all belong to Alice, but error-prone if the second request should belong to Bob.

```java
WebTestClient alice = baseClient.mutateWith(
    mockUser("alice").roles("ADMIN")
);

// Both requests simulate Alice.
alice.get().uri("/admin").exchange()
    .expectStatus().isOk();

alice.get().uri("/api/me").exchange()
    .expectBody(String.class).isEqualTo("alice");

// If the next step simulates Bob, derive from baseClient.
WebTestClient bob = baseClient.mutateWith(
    mockUser("bob").roles("USER")
);
bob.get().uri("/admin").exchange()
    .expectStatus().isForbidden();
```

Clients created via mutation improve readability, but do not automatically clear real cookies/sessions you may have attached to another client. If a test combines mock authentication with real cookies, review both client configuration and HTTP state.

### 10.3. With @WithMockUser, the scope is usually broader

`@WithMockUser` can set a default identity for an entire test method or class when Spring Test and reactive security context are properly configured:

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void adminUsingAnnotation() {
    baseClient.get().uri("/admin").exchange()
        .expectStatus().isOk();
}
```

This style is concise when the entire case has only one identity. When a case needs to switch between anonymous, admin, and ordinary user, per-client `mutateWith(...)` expresses intent more clearly. Do not mix class-level `@WithMockUser` with a test expecting anonymous behavior unless you control the default security context, or the anonymous case may not truly be anonymous.

## 11. Running with RANDOM_PORT: Why Do Mock Configurers Not Cross the Network?

`WebTestClient` can operate in at least two modes:

1. **Mock server exchange:** `bindToApplicationContext(...)` or Spring Boot's auto-configured WebTestClient for WebFlux tests does not start an external HTTP server. `spring-security-test` configurers can inject authentication into the in-process test exchange.
2. **Live HTTP server:** `bindToServer()` or `@SpringBootTest(webEnvironment = RANDOM_PORT)` sends requests over TCP/HTTP to a running server. A mock `Authentication` created in the test JVM **does not travel over HTTP**.

Do not write tests like this under a false assumption:

```java
// Does not establish identity on a remote/live HTTP server:
WebTestClient remoteClient = WebTestClient.bindToServer()
    .baseUrl("http://localhost:8080")
    .build();

// Do not assume mockUser() will be recognized by a real server
// as request credentials over TCP.
```

Against a live server, send **real protocol credentials**, such as an HTTP Basic test account, session cookie after login, or a bearer token signed per the test server's configuration:

```java
// Sample live-server integration test when the server uses HTTP Basic:
remoteClient.get()
    .uri("/api/me")
    .headers(headers -> headers.setBasicAuth(
        "alice", "test-password"))
    .exchange()
    .expectStatus().isOk();
```

Status 200 here succeeds only if the server has user `alice` with the matching test password and a rule permitting access. With a Resource Server, pass `headers.setBearerAuth(signedToken)` and verify the server's decoder/trust configuration.

Therefore, **the deciding factor is how the client is bound**. Do not simply see the class name `WebTestClient` or `mutateWith(...)` and conclude that mock authentication reached the server. Combining both test modes gives both fast authorization tests and real-authentication integration tests.

## 12. HTTP Outcomes: When Is It 401, 403, 302, or 200?

| State | Web Configuration | Typical Result | Interpretation |
|---|---|---|---|
| Anonymous | HTTP Basic entry point | **401** | Authentication required |
| Anonymous | Form/OAuth2 login entry point | **302** | Redirect to login flow |
| Authenticated, insufficient role/scope | Authorization rule | **403** | Insufficient permissions |
| Authenticated, sufficient permissions | Controller succeeds | **200** | Permitted and handler succeeds |
| Authenticated POST, missing CSRF | CSRF filter enabled | **403** | Failed CSRF check |
| Mock JWT, sufficient authority | Test exchange has JWT authentication | **200** if handler succeeds | Does not prove a real token was verified |

Do not hardcode `401` for every anonymous endpoint. With form/OAuth2 login, a 302 redirect may be the correct response. Do not assume 403 always means missing scope; CSRF or method security can also cause 403.

### 12.1. Unexpected 200 response: what to check first?

If an ordinary user test against `/admin` returns 200:

- Check security matchers: is `/admin` truly protected by `hasRole("ADMIN")`?
- Check actual authorities in the mock authentication: was `ROLE_ADMIN` attached by default in `@BeforeEach`, a class-level `@WithMockUser`, or a reused mutated client?
- Check whether `WebTestClient` runs through `SecurityWebFilterChain`; if bound only to a controller, requests may bypass authorization.
- Check whether annotation/method security is enabled (if the rule lives on a service).
- Check whether the test code called `exchange()` and asserted the status on the intended endpoint.

If a JWT test with the right scope still returns 403, check the `hasAuthority(...)` rule and the exact authority string. Having a `scope` claim in the JWT object does not guarantee the authentication carries the right authority, especially when you manually configure authorities on the helper.

## 13. Common Mistakes When Using mutateWith

| Symptom | Cause | Resolution |
|---|---|---|
| `mockUser()` has no effect | Client does not attach Spring Security mock exchange | Use `bindToApplicationContext(...).apply(springSecurity())` or proper Boot test config |
| Ordinary user test still passes with admin rights | Base client was mutated to admin or class-level `@WithMockUser` | Use an unmocked baseline; create new per-persona clients |
| `mockJwt()` passes but real bearer JWT gets 401 | Mock bypasses decoder | Add tests with Bearer header and `ReactiveJwtDecoder` |
| OIDC endpoint reads `OidcUser` but `mockUser` lacks data | Wrong principal type | Use `mockOidcLogin()` |
| GET returns 302 instead of 401 | Form/OAuth2 entry point is active | Assert actual behavior or separate API chain |
| POST returns 403 despite `ROLE_EDITOR` | CSRF is enabled without a token | Add `mutateWith(csrf())`, test CSRF independently |
| POST returns 403 despite CSRF | Missing role/authority | Check `hasRole`/`hasAuthority` |
| `RANDOM_PORT` test ignores `mockUser` | Client sends HTTP to a real server | Supply credentials over HTTP |
| `@WithMockUser` reflects wrong persona in multi-request test | Annotation sets shared identity | Use per-client/persona `mutateWith`, avoid shared annotation |
| Test does not actually check authorization | Controller bound without filter chain | Verify `SecurityWebFilterChain` is actually loaded |
| Scope claim differs from authority | Converter untested or mock sets authorities manually | Test converter separately plus one real bearer JWT flow |

## 14. Practice Exercises with Expected Answers

Using `DemoSecurity` and `DemoController` from section 4, write a test suite that makes no assumptions about execution order. Each case should specify its identity directly from `baseClient`:

| Case | Tool | Request | Expected |
|---|---|---|---|
| 1 | Base client | GET `/api/me` | 401 |
| 2 | `mutateWith(mockUser("alice"))` | GET `/api/me` | 200, body `alice` |
| 3 | `mutateWith(mockUser("alice").roles("ADMIN"))` | GET `/admin` | 200 |
| 4 | `mutateWith(mockUser("bob").roles("USER"))` | GET `/admin` | 403 |
| 5 | `mutateWith(mockJwt().authorities(SCOPE_reports:read))` | GET `/api/reports/42` | 200 |
| 6 | `mutateWith(mockJwt().authorities(SCOPE_profile))` | GET `/api/reports/42` | 403 |
| 7 | `mutateWith(mockUser(...).roles("EDITOR"))`, no CSRF | POST `/api/notes` | 403 |
| 8 | Add `mutateWith(csrf())` | POST `/api/notes` | 200 |
| 9 | `mutateWith(mockOidcLogin())`, ID Token email differs from UserInfo | GET `/api/oidc-email` | 200, email from ID Token |
| 10 | `mutateWith(mockAuthentication(...))`, `ROLE_ADMIN` | GET `/admin` | 200 |

Extension exercise: execute two consecutive requests using two clients derived from the same baseline, one admin and one ordinary user. Verify the second request still gets 403 even though the preceding request was allowed. Then write a separate Resource Server test using a genuinely signed bearer JWT to compare with `mockJwt()` behavior.

**Completion criteria:** Tests must show that **identity, principal type, authorities, and CSRF token are chosen individually per case**; the real security filter chain executes in a mock WebFlux application context; and results are verified via appropriate HTTP 401/403/200 statuses. You also need to explain why `mutateWith(...)` is very useful for testing authorization yet **does not itself verify login, JWT signatures, or OAuth2/OIDC protocols**, and why mock helpers do not transmit authentication to a server running via `RANDOM_PORT`.
