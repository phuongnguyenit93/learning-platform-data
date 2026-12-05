# mockAuthentication with Custom Authentication Type

## 1. When mockUser Does Not Represent the Application's Real Identity

`mockUser()` is very convenient when the application uses a `UserDetails` principal with standard username, roles, and authorities. However, not every Reactive application receives a `UsernamePasswordAuthenticationToken`:

- A Resource Server uses `JwtAuthenticationToken` and needs claims such as `sub`, `tenant_id`, or information from the JWT.
- OAuth2 Login uses `OAuth2AuthenticationToken` with an `OAuth2User` principal.
- OIDC Login uses `OidcUser` together with `OidcUserAuthority`.
- An application integrating with an internal system may use `PreAuthenticatedAuthenticationToken` or a custom `Authentication` class.
- A service may check a specific principal type rather than just reading `Authentication.getName()`.

If tests always use `mockUser("alice")`, the created principal may have the wrong type compared to production. Code casting to `JwtAuthenticationToken` or accessing JWT claims will fail, even though the test is trying to verify a JWT flow.

In the **SPRING_SECURITY_TESTING** module, learners use `spring-security-test` to verify authentication, authorization, and HTTP protection on Servlet/Reactive with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC. This lesson focuses on `SecurityMockServerConfigurers.mockAuthentication(Authentication)` to directly attach the Authentication type expected by the application to a WebFlux request.

After this lesson, you can:

- Use `mockAuthentication(authentication)` with a pre-built `Authentication` object.
- Choose the appropriate token type such as `TestingAuthenticationToken`, `UsernamePasswordAuthenticationToken`, `JwtAuthenticationToken`, or a custom token.
- Verify the principal, credentials, authorities, username, and `isAuthenticated` status.
- Write tests when a controller/service depends on a specific Authentication type.
- Distinguish constructing SecurityContext from real authentication.
- Know when to use `mockUser`, `mockJwt`, `mockOAuth2Login`, `mockOidcLogin`, or `mockAuthentication`.

## 2. What Does mockAuthentication(Authentication) Do?

`mockAuthentication` belongs to `SecurityMockServerConfigurers`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockAuthentication;
```

It accepts an object implementing `org.springframework.security.core.Authentication` and uses it as the identity for the test request. Usage:

```java
Authentication authentication = new TestingAuthenticationToken(
    "alice",
    "test-credentials",
    "ROLE_REVIEWER"
);

client.mutateWith(mockAuthentication(authentication))
    .get()
    .uri("/api/review")
    .exchange()
    .expectStatus().isOk();
```

The Authentication object is placed into the Reactive security context for that request. Components such as `AuthorizationWebFilter`, controllers, and services can read the identity via WebFlux's SecurityContext mechanism.

### Properties Preserved from Authentication

In principle, the application receives the exact Authentication object passed by the test. Important information includes:

| Component | API | Meaning |
| --- | --- | --- |
| Principal | `getPrincipal()` | Identity or principal object |
| Name | `getName()` | Identifier name provided by Authentication |
| Credentials | `getCredentials()` | Authentication credentials; tests should use dummy values |
| Authorities | `getAuthorities()` | Roles/scopes/permissions used for authorization |
| Status | `isAuthenticated()` | Whether Authentication is marked authenticated |
| Details | `getDetails()` | Additional metadata if supported by the token |

`mockAuthentication` does not automatically convert role strings, does not automatically prepend `ROLE_`, and does not derive scopes from claims. Create the Authentication with the exact authorities the application needs to check.

## 3. Using TestingAuthenticationToken for Authorization Tests

`TestingAuthenticationToken` is a convenience token for tests. The constructor with authorities creates an authenticated Authentication:

```java
Authentication reviewer = new TestingAuthenticationToken(
    "alice",
    "not-a-real-password",
    "ROLE_REVIEWER",
    "invoice:read"
);

client.mutateWith(mockAuthentication(reviewer))
    .get()
    .uri("/api/invoices")
    .exchange()
    .expectStatus().isOk();
```

In this example:

- `getName()` returns `alice`.
- Authorities include `ROLE_REVIEWER` and `invoice:read`.
- `isAuthenticated()` is `true`.
- Credentials is just a dummy string used in tests, not a verified password.

The two-argument constructor without authorities creates an unauthenticated token:

```java
Authentication pending = new TestingAuthenticationToken(
    "alice",
    "not-authenticated"
);

assertThat(pending.isAuthenticated()).isFalse();
```

This is a useful way to check whether code distinguishes between authenticated and unauthenticated Authentication. However, injecting an unauthenticated token directly does not fully reproduce the challenge/entry point of a request without credentials. If the goal is to test anonymous behavior, send the request without a mutator; if the goal is to test login failure, run the real authentication flow.

### Testing Exact Roles and Permissions

Suppose the security rules are:

```java
.pathMatchers("/api/review").hasRole("REVIEWER")
.pathMatchers("/api/invoices").hasAuthority("invoice:read")
```

Cases:

```java
Authentication reviewer = new TestingAuthenticationToken(
    "alice", "n/a", "ROLE_REVIEWER");

Authentication reader = new TestingAuthenticationToken(
    "bob", "n/a", "invoice:read");

client.mutateWith(mockAuthentication(reviewer))
    .get().uri("/api/review")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockAuthentication(reader))
    .get().uri("/api/review")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockAuthentication(reader))
    .get().uri("/api/invoices")
    .exchange()
    .expectStatus().isOk();
```

`hasRole("REVIEWER")` checks for `ROLE_REVIEWER` using the default prefix. `hasAuthority("invoice:read")` compares the exact permission string.

## 4. When a Controller Requires JwtAuthenticationToken

A Resource Server normally creates a `JwtAuthenticationToken` after the JWT decoder verifies a token. A controller or service may depend on this type to read claims:

```java
@RestController
class OrderIdentityController {
    @GetMapping("/api/order-owner")
    Mono<String> owner() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .cast(JwtAuthenticationToken.class)
            .map(authentication ->
                authentication.getToken().getSubject());
    }
}
```

If you use `mockUser("alice")`, the principal is `UserDetails` and Authentication is `UsernamePasswordAuthenticationToken`. The `cast(JwtAuthenticationToken.class)` call will fail. Use `mockAuthentication` with the right token type:

```java
Instant now = Instant.now();
Jwt jwt = Jwt.withTokenValue("test-token")
    .header("alg", "none")
    .subject("alice")
    .claim("tenant_id", "tenant-a")
    .issuedAt(now)
    .expiresAt(now.plusSeconds(300))
    .build();

JwtAuthenticationToken jwtAuthentication =
    new JwtAuthenticationToken(
        jwt,
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
    );

client.mutateWith(mockAuthentication(jwtAuthentication))
    .get()
    .uri("/api/order-owner")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("alice");
```

The `Jwt` object here is constructed directly in memory; the `alg` header is not used for signature verification. `mockAuthentication` places the `JwtAuthenticationToken` directly into SecurityContext, so this test verifies that downstream code receives the right token type and claims, **not** the actual `JwtDecoder`, issuer, audience, signature, or token expiration.

If you want to test claim and authority mapping configured by the application, use `mockJwt()` when appropriate or send a Bearer token through a real decoder in an integration test. Choose the test approach by goal:

| Goal | Appropriate Approach |
| --- | --- |
| Controller needs exact `JwtAuthenticationToken` type | `mockAuthentication(jwtAuthentication)` |
| Test endpoint with mocked JWT principal, custom authorities | `mockJwt()` |
| Test decoder, signature, issuer, audience, and expiry | Bearer token through real Resource Server/decoder |

## 5. When the Application Uses OAuth2AuthenticationToken

OAuth2 Login creates `OAuth2AuthenticationToken` with a principal implementing `OAuth2User`. If code depends on the Authentication type or the registration ID attribute, you can construct the token directly:

```java
Map<String, Object> attributes = Map.of(
    "sub", "alice-123",
    "name", "Alice Nguyen",
    "email", "alice@example.test"
);

OAuth2User principal = new DefaultOAuth2User(
    List.of(new SimpleGrantedAuthority("ROLE_USER")),
    attributes,
    "sub"
);

OAuth2AuthenticationToken oauthAuthentication =
    new OAuth2AuthenticationToken(
        principal,
        principal.getAuthorities(),
        "corporate-login"
    );

client.mutateWith(mockAuthentication(oauthAuthentication))
    .get()
    .uri("/api/oauth-profile")
    .exchange()
    .expectStatus().isOk();
```

`OAuth2AuthenticationToken` retains registration ID `corporate-login` and principal `DefaultOAuth2User`. The test can verify:

```java
OAuth2AuthenticationToken authentication =
    (OAuth2AuthenticationToken) context.getAuthentication();

String registrationId = authentication.getAuthorizedClientRegistrationId();
String subject = authentication.getPrincipal().getAttribute("sub");
```

A directly constructed token does not prove the authorization code flow, redirect URI, state, PKCE, token endpoint, or user info loading. When testing those steps, a separate OAuth2 Login flow test is needed.

## 6. When the Application Uses OidcUser and OidcAuthenticationToken

OIDC Login typically provides an `OidcUser` with `OidcIdToken` and optionally `OidcUserInfo`. If the application accesses the ID token or specific OIDC claims, create the corresponding Authentication.

Example constructing the principal:

```java
Instant now = Instant.now();

OidcIdToken idToken = new OidcIdToken(
    "test-id-token",
    now,
    now.plusSeconds(300),
    Map.of(
        "iss", "https://issuer.example.test",
        "sub", "alice-123",
        "aud", List.of("web-client"),
        "iat", now,
        "exp", now.plusSeconds(300),
        "name", "Alice Nguyen"
    )
);

OidcUser oidcUser = new DefaultOidcUser(
    List.of(new SimpleGrantedAuthority("ROLE_USER")),
    idToken
);

OAuth2AuthenticationToken oidcAuthentication =
    new OAuth2AuthenticationToken(
        oidcUser,
        oidcUser.getAuthorities(),
        "corporate-oidc"
    );
```

`OidcUser` extends `OAuth2User`; the post-login Authentication is still `OAuth2AuthenticationToken`. The difference lies in the principal containing OIDC details such as `getIdToken()`.

Injecting the token:

```java
client.mutateWith(mockAuthentication(oidcAuthentication))
    .get()
    .uri("/api/oidc-profile")
    .exchange()
    .expectStatus().isOk();
```

This is a test-constructed OIDC principal. It does not verify ID token signatures, nonce, issuer, or the discovery/JWKS process. If the goal is to test OIDC login, use `mockOidcLogin()` for appropriate authorization tests and a separate integration test for the real flow.

## 7. Custom Authentication and Custom Principal

Some systems have custom tokens, for example a principal holding an employee code, tenant, or client application. In that case, `mockAuthentication` helps test the exact data type contract.

Principal example:

```java
record EmployeePrincipal(
    String username,
    String employeeCode,
    String tenantId
) implements Principal {
    @Override
    public String getName() {
        return username;
    }
}
```

Creating the token:

```java
final class EmployeeAuthentication
        extends AbstractAuthenticationToken {

    private final EmployeePrincipal principal;

    EmployeeAuthentication(
            EmployeePrincipal principal,
            Collection<? extends GrantedAuthority> authorities) {
        super(authorities);
        this.principal = principal;
        super.setAuthenticated(true);
    }

    @Override
    public Object getCredentials() {
        return "";
    }

    @Override
    public Object getPrincipal() {
        return this.principal;
    }

    @Override
    public String getName() {
        return this.principal.getName();
    }
}
```

Creating and using the Authentication:

```java
EmployeePrincipal principal =
    new EmployeePrincipal("alice", "EMP-1042", "tenant-a");

Authentication employeeAuthentication = new EmployeeAuthentication(
    principal,
    List.of(new SimpleGrantedAuthority("ROLE_REVIEWER"))
);

client.mutateWith(mockAuthentication(employeeAuthentication))
    .get()
    .uri("/api/employee")
    .exchange()
    .expectStatus().isOk();
```

In a real application, only a trusted authentication provider should create an authenticated token. The constructor above serves as an illustration for a test fixture; do not expose an API that allows clients to self-create Authentication. If the custom token needs additional data, make it immutable and clearly define how the provider verifies identity.

### Checking the Principal Type in the Controller

```java
@GetMapping("/api/employee")
Mono<String> employeeCode() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getPrincipal)
        .cast(EmployeePrincipal.class)
        .map(EmployeePrincipal::employeeCode);
}
```

Testing with `mockAuthentication(employeeAuthentication)` verifies that the code receives the expected custom principal. If `mockUser` were used, the principal would be UserDetails and the cast above would not match.

## 8. Inspecting Authentication and SecurityContext in Reactive

WebFlux stores SecurityContext in the Reactor Context rather than relying on ThreadLocal. It can be accessed in the pipeline:

```java
Mono<Authentication> currentAuthentication() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication);
}
```

Do not read `SecurityContextHolder.getContext()` in a reactive service expecting to get the current request's principal. When a publisher switches threads, ThreadLocal may no longer be accurate or present.

A diagnostic endpoint in tests can return the attributes:

```java
@GetMapping("/api/auth-info")
Mono<Map<String, Object>> authInfo() {
    return currentAuthentication().map(authentication -> Map.of(
        "name", authentication.getName(),
        "type", authentication.getClass().getSimpleName(),
        "authenticated", authentication.isAuthenticated(),
        "authorities", authentication.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .toList(),
        "principalType",
        authentication.getPrincipal().getClass().getSimpleName()
    ));
}
```

Do not expose such a diagnostic endpoint publicly in production if it leaks internal details. In tests, it is useful to verify that the exact Authentication and principal types were injected.

## 9. Configuring WebTestClient and the Security Chain

Test slice example:

```java
@WebFluxTest(IdentityController.class)
@Import(ReactiveIdentitySecurityConfig.class)
class MockAuthenticationTest {
    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        this.client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
```

Static imports:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockAuthentication;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
```

When using `@WebFluxTest` or `@SpringBootTest`, verify that the test context contains the appropriate `SecurityWebFilterChain`. When manually building `WebTestClient`, `springSecurity()` integrates Spring Security testing support.

An example configuration:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveIdentitySecurityConfig {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/me").authenticated()
                .pathMatchers("/api/admin").hasRole("ADMIN")
                .pathMatchers("/api/orders").hasAuthority("SCOPE_orders.read")
                .pathMatchers("/api/employee").hasRole("REVIEWER")
                .anyExchange().denyAll())
            .build();
    }
}
```

The GET endpoints in the example do not mutate data. If testing POST/PATCH/DELETE in an application with CSRF enabled, send a valid CSRF token to isolate authorization; do not disable CSRF just to make a test pass.

## 10. Comparing Reactive Authentication Mutators

Choose the mutator based on the Authentication type the application expects:

| Mutator | Authentication/principal | When to Use |
| --- | --- | --- |
| `mockUser()` | `UsernamePasswordAuthenticationToken`, `UserDetails` principal | Standard username, roles, authorities |
| `mockAuthentication(auth)` | The exact `Authentication` object passed in | Custom token or specific token type |
| `mockJwt()` | Mocked `JwtAuthenticationToken` | Resource Server APIs needing claims/scopes |
| `mockOAuth2Login()` | `OAuth2AuthenticationToken` with `OAuth2User` | OAuth2 Login |
| `mockOidcLogin()` | `OAuth2AuthenticationToken` with `OidcUser` | OIDC Login |

`mockAuthentication` is flexible because it accepts an Authentication directly, but you have to construct the principal and authorities accurately yourself. Specialized mutators are often more convenient when you need to build claims/attributes using their test APIs.

### Choosing a Test Approach by Question

- Does the code cast to `JwtAuthenticationToken`? Use `mockAuthentication(jwtToken)` or `mockJwt()`.
- Does the code need `OidcUser.getIdToken()`? Use `mockOidcLogin()` or an `OAuth2AuthenticationToken` with `OidcUser`.
- Does the code only need username/roles? Use `mockUser()`.
- Does the application have a custom Authentication? Use `mockAuthentication(customToken)`.
- Need to verify password, account status, or provider? Run the real authentication manager.

## 11. Testing Negative Cases and Common Mistakes

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| Controller cast fails from `UsernamePasswordAuthenticationToken` to `JwtAuthenticationToken` | Test uses `mockUser` while production uses JWT | Use `mockAuthentication(jwtAuthentication)` or `mockJwt` |
| `hasRole("ADMIN")` returns `403` | Authorities do not include `ROLE_ADMIN` | Use exact authority or token builder adding the role |
| `hasAuthority("SCOPE_orders.read")` returns `403` | Test only assigned a role | Assign the exact scope authority |
| `getPrincipal()` lacks domain attributes | Used default principal | Use an appropriate custom Authentication/UserDetails |
| Service does not see SecurityContext | Reading ThreadLocal in reactive pipeline or client lacks security integration | Use `ReactiveSecurityContextHolder` and `springSecurity()` |
| Test passes but real JWT still fails | Test injects token directly, bypassing decoder | Add integration test with Bearer token and real decoder |
| Disabled account is still allowed in test | Token was constructed as authenticated | Check account status via real authentication provider |
| One request affects the next request | Reusing mutable Authentication or shared state | Construct a fresh token for each test/request |

### Do Not Share Mutable Authentication Across Parallel Tests

Some Authentication implementations may mutate state or hold mutable details. Create a new Authentication in each test or factory method. Do not store a shared token in a static field and modify authorities/principal across parallel requests.

### Do Not Put Real Credentials in Tests

`getCredentials()` is usually unnecessary for authorization tests. Use dummy values or leave empty according to the token; do not copy production passwords, access tokens, or secrets into fixtures. If a test verifies credentials, use dummy secrets dedicated to the test environment.

## 12. Practice: Testing an API with Multiple Authentication Types

A Reactive application has four endpoints:

| Endpoint | Requirement |
| --- | --- |
| `GET /api/me` | Authenticated |
| `GET /api/admin` | `ROLE_ADMIN` |
| `GET /api/orders` | `SCOPE_orders.read` and JWT principal |
| `GET /api/employee` | Custom `EmployeeAuthentication` with `ROLE_REVIEWER` |
| Remaining requests | Denied |

Perform the following:

1. Use `TestingAuthenticationToken` to create a reviewer with exact role and permission.
2. Use `UsernamePasswordAuthenticationToken.authenticated(...)` or a suitable token to test a `UserDetails`/domain principal.
3. Construct `JwtAuthenticationToken` with subject and tenant claim; verify the service reads the claim properly.
4. Construct `OAuth2AuthenticationToken` and `OidcUser` for endpoints depending on OAuth2/OIDC principals.
5. Create a custom `Authentication` and verify the principal type in the controller/service.
6. For each endpoint, write a valid-permission case and a missing-permission case; verify roles and scopes do not substitute for one another.
7. Add separate integration tests for the JWT decoder or OAuth2/OIDC login if verifying the real authentication flow is required.

**Completion criteria:** WebTestClient injects the correct Authentication type; principal and authorities preserve accurate data; authorization operates according to roles/scopes; Reactive SecurityContext is read inside the Reactor pipeline; mocked tests are not mistaken for proof of real credentials/token authentication.

## 13. References

- [Spring Security Reference — Testing Authentication for WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
- [Spring Security API — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html)
- [Spring Security API — Authentication](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/Authentication.html)
