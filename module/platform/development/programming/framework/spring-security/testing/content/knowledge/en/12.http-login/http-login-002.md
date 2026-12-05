# Valid, Invalid, and Missing Credentials

When testing HTTP login, you must distinguish three scenarios: a request sending **valid credentials**, a request sending **invalid credentials**, and a request **sending no credentials**. Both of the latter cases are typically rejected, yet they follow different processing branches. Furthermore, a request that authenticates successfully can still be rejected due to insufficient permissions. Therefore, looking only at an HTTP status code without knowing what credentials the request sent easily leads to wrong conclusions.

This lesson belongs to the **HTTP Login** chapter of the `SPRING_SECURITY_TESTING` module, which focuses on verifying real authentication, authorization, and HTTP protection using `spring-security-test` across Servlet and Reactive applications. Learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied test cases. This lesson focuses on HTTP Basic on Servlet with `MockMvc`, then contrasts it with form login and shows how to distinguish an authentication failure from an authorization/CSRF failure.

## 1. Three Credential States to Test

For an endpoint that requires login, create at least three independent test cases:

| Request State | Example | Typical HTTP Basic Result |
| --- | --- | --- |
| Valid credentials | Username exists, password matches | Authentication succeeds; proceed to authorization check |
| Invalid credentials | Username does not exist or password does not match | `401 Unauthorized` |
| Missing credentials | No `Authorization` header | `401 Unauthorized` when the endpoint requires login |

There is one more case to isolate: valid credentials, but the user lacks the required authority. This is an **authorization failure**, which usually returns `403 Forbidden`, not an authentication failure.

A complete matrix for a private endpoint typically includes:

1. Alice sends the correct password and has sufficient permissions: access granted.
2. Alice sends the wrong password: rejected at the authentication step.
3. Non-existent username: rejected at the authentication step.
4. Request sends no credentials: prompted for authentication.
5. Alice authenticates properly but lacks the required role: rejected at the authorization step.
6. Admin authenticates properly and has the required role: access granted.

## 2. How Does HTTP Basic Process Credentials?

HTTP Basic sends the username and password in a header:

```http
Authorization: Basic <base64(username:password)>
```

Base64 is only a data representation encoding, not security encryption. Production applications must use HTTPS to protect credentials over the network.

In a Servlet application, the basic processing flow consists of:

1. The client sends a request with the `Authorization: Basic ...` header.
2. `BasicAuthenticationFilter` reads and parses the header.
3. The filter creates an authentication request and passes it to `AuthenticationManager`.
4. A matching provider, typically `DaoAuthenticationProvider`, loads the user via `UserDetailsService`.
5. `PasswordEncoder` compares the submitted password against the stored password.
6. If valid, an authenticated `Authentication` is placed into the `SecurityContext`.
7. Authorization rules check authorities/roles before letting the request reach the controller.

If the header is absent, the filter has no credentials to authenticate. When the endpoint requires an authenticated user, authorization handles the anonymous request and `ExceptionTranslationFilter` invokes `AuthenticationEntryPoint` to request authentication. With default HTTP Basic configuration, the response is typically `401` with a `WWW-Authenticate` header.

If the header is present but the password is wrong, `BasicAuthenticationFilter` catches the authentication error and delegates to the entry point. The result is also usually `401`, but the cause is that credentials were submitted and rejected.

```mermaid
sequenceDiagram
    participant C as MockMvc / Client
    participant B as BasicAuthenticationFilter
    participant M as AuthenticationManager
    participant P as AuthenticationProvider
    participant U as UserDetailsService
    participant E as PasswordEncoder
    participant Z as AuthorizationFilter
    C->>B: Request + Authorization: Basic
    B->>M: UsernamePasswordAuthenticationToken
    M->>P: authenticate()
    P->>U: loadUserByUsername()
    U-->>P: UserDetails
    P->>E: matches(raw, encoded)
    alt Correct password
        E-->>P: true
        P-->>M: Authenticated Authentication
        M-->>B: Authentication
        B->>Z: Continue filter chain
        Z-->>C: Allow or 403 by authority
    else Wrong password / invalid user
        E-->>P: false or authentication error
        P-->>B: AuthenticationException
        B-->>C: 401 Unauthorized
    end
```

The diagram describes the flow with Basic credentials. For a request without the header, the Basic authentication branch does not create an authentication; when the endpoint requires login, the entry point is called during access handling.

## 3. Sample Application Configuration with HTTP Basic

Let's use a user Alice with the `USER` role and a user Root with the `ADMIN` role. Endpoint `GET /api/profile` requires authentication; `GET /api/admin` allows only ADMIN; `GET /api/public` is public.

Example Spring Security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HttpBasicSecurityConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
                .password(encoder.encode("alice-password"))
                .roles("USER")
                .build();

        UserDetails root = User.withUsername("root")
                .password(encoder.encode("root-password"))
                .roles("ADMIN")
                .build();

        return new InMemoryUserDetailsManager(alice, root);
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public").permitAll()
                .requestMatchers("/api/profile").authenticated()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Here `DelegatingPasswordEncoder` encodes passwords when creating user data. Tests send the raw password via HTTP Basic; the provider uses the encoder to match against the stored value. This is an in-memory example for illustration. Production applications typically load users from a database or another identity store.

Controller:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class HttpBasicController {

    @GetMapping("/api/public")
    String publicResource() {
        return "public";
    }

    @GetMapping("/api/profile")
    String profile(Authentication authentication) {
        return "hello-" + authentication.getName();
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-area";
    }
}
```

The controller is invoked only after the request passes through the filters and access rules. That the controller receives an `Authentication` here does not by itself prove credentials were verified; tests must show that the request went through the HTTP Basic filter with the appropriate header.

## 4. Configuring MockMvc to Run the Filter Chain

Add the `spring-security-test` dependency in the test scope if the project does not have it yet:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Spring Boot, a common configuration is:

```java
@SpringBootTest
@AutoConfigureMockMvc
class HttpBasicAuthenticationTests {

    @Autowired
    MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` registers the servlet filters from the application context by default. If building `MockMvc` manually, you must integrate Spring Security:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

Do not use `@AutoConfigureMockMvc(addFilters = false)` for tests that need to verify HTTP Basic. If the filter chain is disabled, tests may exercise only the controller without running `BasicAuthenticationFilter`, `AuthenticationManager`, or authorization rules at all.

## 5. Sending Valid Credentials with httpBasic(...)

`SecurityMockMvcRequestPostProcessors.httpBasic(username, password)` creates an HTTP Basic header for the request. It differs from `user(username)`: `httpBasic(...)` supplies credentials for the filter to process, whereas `user(...)` attaches a pre-authenticated identity to the test request.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void validCredentialsAuthenticateAlice() throws Exception {
    mockMvc.perform(get("/api/profile")
            .with(httpBasic("alice", "alice-password")))
        .andExpect(status().isOk())
        .andExpect(content().string("hello-alice"));
}
```

This request goes through `BasicAuthenticationFilter`. If the filter chain uses the `UserDetailsService` and `PasswordEncoder` in the application configuration, the test verifies the credentials accepted by the application.

To draw accurate conclusions, do not attach `@WithMockUser`, `.with(user(...))`, `.with(authentication(...))`, or `.with(securityContext(...))` to the same test. Those fixtures can prepare an authentication in advance and prevent the test from isolating the Basic authentication path we want to prove.

## 6. Sending a Wrong Password and a Non-Existent Username

When the username exists but the password is wrong, the provider fails to authenticate the credentials. With default HTTP Basic, the request receives `401 Unauthorized`:

```java
@Test
void wrongPasswordIsRejected() throws Exception {
    mockMvc.perform(get("/api/profile")
            .with(httpBasic("alice", "wrong-password")))
        .andExpect(status().isUnauthorized());
}
```

When the username does not exist, `UserDetailsService` cannot load a matching account and the provider also rejects it:

```java
@Test
void unknownUsernameIsRejected() throws Exception {
    mockMvc.perform(get("/api/profile")
            .with(httpBasic("unknown-user", "any-password")))
        .andExpect(status().isUnauthorized());
}
```

Both cases typically return the same `401` status. An application should not disclose whether the username exists or the password is wrong; error messages can be standardized to prevent account enumeration.

Beyond these two cases, the authentication mechanism may reject locked users, disabled users, or expired credentials. If the application enforces such policies, add corresponding tests through the same real filter/provider.

## 7. Sending No Credentials: Anonymous Request

To test a request without credentials, do not attach any request post-processor that creates an identity:

```java
@Test
void missingCredentialsCannotReadPrivateProfile() throws Exception {
    mockMvc.perform(get("/api/profile"))
        .andExpect(status().isUnauthorized());
}
```

Here the request has no `Authorization` header, no `user(...)`, and no test-attached context. Because `/api/profile` requires `authenticated()`, Spring Security treats the request as anonymous and the HTTP Basic entry point requests credentials.

A few points to keep in mind:

- A request sending no credentials differs from a request sending a wrong password. The former has no authentication attempt from a Basic header; the latter has an attempt that fails.
- If a test method is annotated with `@WithMockUser`, the request may already have a default context. Do not use that annotation in tests meant to prove behavior when credentials are missing.
- If `MockMvc` is configured with `defaultRequest(...with(user(...)))`, a request without `.with(...)` can still inherit that fixture. Use a client without a default identity or explicitly verify the test configuration.
- A `permitAll()` endpoint allows requests without credentials. That does not mean protected endpoints accept anonymous access.

You can test the public endpoint:

```java
@Test
void publicEndpointDoesNotRequireCredentials() throws Exception {
    mockMvc.perform(get("/api/public"))
        .andExpect(status().isOk())
        .andExpect(content().string("public"));
}
```

A useful detail: if a `permitAll()` endpoint receives a request with a bad Basic header, `BasicAuthenticationFilter` may still attempt to authenticate that header before authorization evaluates `permitAll()`. When credentials are sent but invalid, the request can receive `401`. Thus, a public endpoint does not mean the application ignores invalid authentication headers deliberately sent by a client.

## 8. Distinguishing 401 from 403

`401 Unauthorized` and `403 Forbidden` represent two different stages:

- `401`: the request has not been authenticated or credentials were rejected; the client must supply valid credentials.
- `403`: the request has been authenticated but lacks the required authority, or was rejected by another protection mechanism.

For example, Alice sends the correct password but only has the USER role, so she cannot access `/api/admin`:

```java
@Test
void validCredentialsButInsufficientRoleReturnsForbidden()
        throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(httpBasic("alice", "alice-password")))
        .andExpect(status().isForbidden());
}

@Test
void adminCredentialsCanAccessAdminEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(httpBasic("root", "root-password")))
        .andExpect(status().isOk())
        .andExpect(content().string("admin-area"));
}
```

Summary matrix:

| Request | Credentials | Authentication | Authorization | HTTP Result |
| --- | --- | --- | --- | --- |
| GET profile | Alice/correct password | Succeeded | `authenticated()` satisfied | `200` |
| GET profile | Alice/wrong password | Failed | Did not reach authorization | `401` |
| GET profile | Non-existent username | Failed | Did not reach authorization | `401` |
| GET profile | No header sent | Anonymous | Failed `authenticated()` | `401` |
| GET admin | Alice/correct password | Succeeded | Missing `ROLE_ADMIN` | `403` |
| GET admin | Root/correct password | Succeeded | Has `ROLE_ADMIN` | `200` |

Do not assume every `403` is caused by a missing role. The CSRF filter, method security, or business logic such as tenant/ownership checks can also reject a request.

## 9. Verifying the WWW-Authenticate Header and Error Content

With the default HTTP Basic entry point, an authentication challenge response usually includes the `WWW-Authenticate` header so the client knows which scheme to use. You can assert this header if it is part of the API contract:

```java
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import org.springframework.http.HttpHeaders;

@Test
void missingCredentialsReturnsBasicChallenge() throws Exception {
    mockMvc.perform(get("/api/profile"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Basic")));
}
```

The error body may be empty or follow an application-defined format. Do not tightly couple tests to internal provider error strings if the API does not guarantee that content. Usually you should assert the status, challenge header, and public error fields that the API actually commits to.

If the application defines a custom `AuthenticationEntryPoint`, the headers and body may differ. In that case, update tests to match the configured entry point rather than default HTTP Basic expectations.

## 10. POST and CSRF: Avoiding Confusion Between Request Protection and Credential Errors

HTTP Basic and CSRF are two separate mechanisms. If the application enables default CSRF protection, state-changing requests such as POST/PUT/PATCH/DELETE may be rejected before you can observe the authorization result you intended to test.

When the goal is to test credentials and permissions on a POST request, add a valid CSRF token:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void validBasicCredentialsAndCsrfCanReachProtectedPost()
        throws Exception {
    mockMvc.perform(post("/api/reports")
            .with(httpBasic("root", "root-password"))
            .with(csrf()))
        .andExpect(status().isCreated());
}
```

The snippet above assumes the application has a POST endpoint configured with the appropriate permission requirements and returning `201 Created`. Keep these cases separate:

| Credentials | CSRF | Goal/Result |
| --- | --- | --- |
| Valid, sufficient permissions | Valid | Verify request can be permitted |
| Valid, sufficient permissions | Missing/invalid | Verify CSRF rejects it |
| Valid, insufficient permissions | Valid | Verify authorization rejects it |
| Invalid or missing | Valid | Verify authentication failure |

Do not conclude that a password is wrong solely from a `403` response on a POST missing CSRF. With HTTP Basic, credential errors typically lead to `401`; with CSRF, requests can be blocked with `403`.

## 11. Contrasting with Form Login

Form login also processes username/password, but how data is sent and the default responses differ from HTTP Basic. Form login typically accepts a POST to `/login` with `username` and `password` parameters. On success, the default success handler usually redirects; on failure, the default failure handler also redirects back to the login page with an error parameter.

Configuring form login is a separate option in the filter chain:

```java
@Bean
SecurityFilterChain formLoginChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/profile").authenticated()
            .anyRequest().denyAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

Testing successful login via form:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

@Test
void formLoginWithCorrectCredentialsCreatesUsableSession()
        throws Exception {
    MvcResult result = mockMvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "alice-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
            (MockHttpSession) result.getRequest().getSession(false);

    assertNotNull(session);

    mockMvc.perform(get("/api/profile").session(session))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));
}
```

This test verifies credentials through the form login filter, then sends the same session again to prove the context is restored. With MockMvc, sessions are not automatically persisted like in a browser; you must retrieve and reattach the `MockHttpSession`.

With wrong or missing credentials in form login, the default response is usually a redirect to the login page (for example `302` with `?error`) instead of `401` like HTTP Basic. If the application uses custom success/failure handlers, verify responses according to the configured contract.

| Mechanism | Request Data | Wrong Credentials Typically Return | Success Typically Returns |
| --- | --- | --- | --- |
| HTTP Basic | `Authorization` header | `401` | Proceeds to endpoint, usually `200` |
| Form login | POST `/login`, username/password fields | Redirect `302` to login error | Redirect `302`, session may store context |

Do not use HTTP Basic tests to conclude form login works, or vice versa. Each mechanism has its own filter and entry point/handler.

## 12. Why Not Use @WithMockUser in Credential Tests?

`@WithMockUser` creates a pre-built authentication for a test method/class. It is suitable for testing authorization or controller logic with an authenticated principal, but it bypasses sending passwords over HTTP.

Similarly:

- `.with(user("alice"))` attaches a mock principal to the request.
- `.with(authentication(auth))` attaches a test-created authentication.
- `.with(jwt())` prepares a mocked JWT authentication.
- `@WithUserDetails` loads a principal from `UserDetailsService`, but does not perform password matching through the login filter.

Those tools are not wrong; they simply answer a different question. Use them for authorization tests, and use `.with(httpBasic(...))` or POST form login to test the username/password authentication path.

A simple rule: **a test proving an authentication mechanism must not pre-supply the authentication result to that very request**.

## 13. Common Mistakes and How to Interpret Results

### Testing Only Valid Credentials

If you only have passing tests, you do not yet know whether the filter chain rejects wrong passwords or requests lacking credentials. Add negative cases for wrong passwords, non-existent usernames, and requests without headers.

### Using Mock Users in HTTP Basic Tests

If you attach `@WithMockUser` or `.with(user(...))` to a test meant to verify HTTP Basic, the test can pass without the Basic filter/provider ever processing a password. Remove those fixtures from authentication test groups.

### Disabling the Filter Chain

`addFilters = false` or calling the controller directly prevents the test from going through the HTTP Basic filter. Ensure MockMvc uses the application context's security filter chain.

### Confusing 401 and 403

`401` usually relates to missing/wrong credentials or an unauthenticated request. `403` usually means authenticated but lacking permissions, or rejected by CSRF/business logic. Identify which filter/layer produced the response before changing the test.

### Forgetting CSRF on Form Login POST

If CSRF is enabled, the login POST also requires a token. Missing the token can lead to `403` before checking username/password. Use `.with(csrf())` to isolate the credentials outcome.

### Looking Only at the Controller Body

A body containing the username proves the controller received a principal in that request. To prove the password was checked, credentials must be sent through the HTTP mechanism with negative tests for invalid credentials.

## 14. Boundary with WebTestClient and Reactive

The HTTP Basic examples above use the Servlet stack and `MockMvc`. For WebFlux, test via `WebTestClient` and Reactive Security configuration. If the goal is to verify real credentials, requests must send credentials through the Reactive mechanism configured by the application; do not use `mutateWith(mockUser(...))` to conclude a password was verified.

The example below only illustrates the form of sending a Basic header from `WebTestClient`; the application must have a WebFlux Security chain enabling HTTP Basic and the corresponding provider:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.springframework.http.HttpHeaders;

String basic = Base64.getEncoder().encodeToString(
        "alice:alice-password".getBytes(StandardCharsets.UTF_8));

webTestClient.get()
    .uri("/api/profile")
    .header(HttpHeaders.AUTHORIZATION, "Basic " + basic)
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("hello-alice");
```

Add similar requests with a wrong password and with no header to verify both rejection cases. With Reactive Resource Server JWT, send a Bearer token through the filter chain if you want to verify the decoder; `mockJwt()` is only suitable for testing controller/authorization behavior after authentication has been mocked.

## 15. Exercise: Building a Credentials Matrix

Suppose an API has three endpoints:

- `GET /api/public`: `permitAll()`.
- `GET /api/profile`: `authenticated()`.
- `GET /api/admin`: `hasRole("ADMIN")`.

User Alice has role USER and Root has role ADMIN. Write tests for the following cases:

1. Alice/correct password accesses profile: permitted.
2. Alice/wrong password accesses profile: `401`.
3. Non-existent username accesses profile: `401`.
4. Request without Authorization header accesses profile: `401`.
5. Alice/correct password accesses admin: `403`.
6. Root/correct password accesses admin: permitted.
7. Request without credentials accesses public: permitted.
8. Request to public sending a Basic header with a wrong password: observe the Basic filter's behavior and explain why an invalid authentication header can still be rejected.
9. Add a POST endpoint, separating missing/invalid CSRF cases from invalid credentials and insufficient permission cases.
10. If the application uses form login, write the corresponding test suite and compare the failure handler redirect against the HTTP Basic challenge.

When finished, each test must clearly state **what credentials the request sent**, **which filter handled it**, **whether authentication succeeded or failed**, **whether authorities were sufficient**, and **which component produced the response**. That way, valid, invalid, and missing credential cases accurately verify the application's HTTP login behavior.
