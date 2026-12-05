# Mocking a User vs. Running the Real Login Flow

## Learning Objectives

In Spring Security testing, you commonly see two ways to prepare an identity: pre-attaching a mock user into `SecurityContext`, or sending credentials/tokens so the application executes the authentication flow. Both approaches are useful, but they prove different things.

After this lesson, you will be able to:

- Distinguish `@WithMockUser`, `user()`, `jwt()`, `oauth2Login()`, and `oidcLogin()` from sending real passwords, session cookies, or bearer tokens in requests.
- Explain which steps of the login process a mocked `SecurityContext` skips.
- Write tests for HTTP Basic, form login, and sessions using `MockMvc`.
- Verify bearer tokens through a resource server and understand the limits of mock JWTs.
- Distinguish mock OAuth2/OIDC principals from the real authorization code flow.
- Apply the same principles to Servlet and Reactive using `MockMvc` and `WebTestClient`.
- Pick the right test for the question you need to answer: "does this user have permission?" vs. "does the server properly verify login proof?".

The **SPRING_SECURITY_TESTING** module uses `spring-security-test` to verify authentication, authorization, and HTTP protection in Servlet and Reactive applications. This lesson focuses on a critical boundary: **an identity pre-populated in a test** vs. **an identity verified by the server from credentials/tokens**.

## 1. Two Ways to Establish a Logged-In State

Suppose an application exposes `GET /api/me`. The endpoint returns data only when the caller is authenticated.

A test can pre-set a user:

~~~java
mvc.perform(get("/api/me")
        .with(user("linh").roles("USER")))
    .andExpect(status().isOk());
~~~

Or send username/password:

~~~java
mvc.perform(get("/api/me")
        .with(httpBasic("linh", "test-password")))
    .andExpect(status().isOk());
~~~

Both requests can return `200 OK`, but they take different paths:

- `user("linh").roles("USER")` attaches an already-authenticated `Authentication` to the request context. It helps test downstream authorization rules.
- `httpBasic("linh", "test-password")` creates an `Authorization: Basic ...` header. The request goes through the HTTP Basic authentication filter, `AuthenticationManager`, and provider to validate the credentials against the application's configuration.

In the first approach, the test **does not prove** `linh`'s password is correct. In the second approach, if the test context uses the real authentication configuration and a properly configured user store, it can prove that valid and invalid passwords are handled as expected.

### 1.1. Diagram of the Two Paths

~~~mermaid
flowchart TD
    A["Test with user() / @WithMockUser"] --> B["Create mock Authentication"]
    B --> C["SecurityContext"]
    C --> D["Authorization / Controller / Service"]

    E["Test sending username + password"] --> F["HTTP Authorization or POST /login"]
    F --> G["Authentication Filter"]
    G --> H["AuthenticationManager / Provider"]
    H --> I{"Credentials valid?"}
    I -->|No| J["Authentication failure"]
    I -->|Yes| K["Authentication from provider"]
    K --> L["SecurityContext / Session"]
    L --> D
~~~

The diagram shows that a mock user starts from an already-authenticated state. A real login path must pass through credential verification before the application trusts the identity.

## 2. What Do spring-security-test Mock Utilities Do?

`spring-security-test` provides utilities that keep tests fast and let you control identities. They are especially useful when the goal is testing **authorization** or post-login application logic.

| Utility | Typical Usage | What Is Mocked | What Is Not Automatically Tested |
| --- | --- | --- | --- |
| `@WithMockUser` | Placed on test method/class | Authenticated user, username, roles/authorities | Passwords, login form, session fixation, token signature |
| `user()` | `.with(user("linh").roles("USER"))` in MockMvc | Principal and authorities for the request | Whether `UserDetailsService` finds the user, whether password is valid |
| `@WithUserDetails` | Placed on test method | User loaded from `UserDetailsService` in the test context | Login request and password verification |
| `@WithSecurityContext` | Custom annotation | `SecurityContext` via a custom factory | Real credential verification flow |
| `jwt()` | `.with(jwt())` in MockMvc | Mock JWT authentication and claims/authorities | Signature, issuer, audience, expiration of client-sent tokens |
| `opaqueToken()` | MockMvc request post-processor | Authentication from a mock opaque token | Calling a real introspection endpoint |
| `oauth2Login()` | MockMvc request post-processor | Logged-in OAuth2 principal | Redirects, state, code exchange with Identity Provider |
| `oidcLogin()` | MockMvc request post-processor | Mock OIDC principal and ID token | Nonce, callback, ID token signature, and real provider |
| `mockUser()`, `mockJwt()` | `WebTestClient.mutateWith(...)` | Authenticated principal in Reactive tests | Real credentials/tokens going through WebFilters and decoders |

`@WithMockUser` is configured for a test method or class scope by Spring Security's test support and cleaned up afterward. `user()` typically attaches a principal to a single request in MockMvc. Both are helpful for testing different permission cases without running a login screen.

### 2.1. Example with @WithMockUser

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class AdminAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "mai", roles = "ADMIN")
    void adminCanReadAudit() throws Exception {
        mvc.perform(get("/api/admin/audit"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "linh", roles = "USER")
    void regularUserIsDenied() throws Exception {
        mvc.perform(get("/api/admin/audit"))
            .andExpect(status().isForbidden());
    }
}
~~~

These two tests prove role-based access rules, provided the real `SecurityFilterChain` is loaded into the test context. They do not prove that `mai` or `linh` can log in with any password.

`roles = "ADMIN"` creates the `ROLE_ADMIN` authority. If the policy uses `hasAuthority("orders:approve")`, provide the exact authority:

~~~java
@Test
@WithMockUser(authorities = "orders:approve")
void approverCanApprove() throws Exception {
    mvc.perform(post("/api/orders/approve").with(csrf()))
        .andExpect(status().isOk());
}
~~~

### 2.2. Example with Per-Request user()

~~~java
@Test
void compareTwoRolesForSameEndpoint() throws Exception {
    mvc.perform(get("/api/admin/audit")
            .with(user("linh").roles("USER")))
        .andExpect(status().isForbidden());

    mvc.perform(get("/api/admin/audit")
            .with(user("mai").roles("ADMIN")))
        .andExpect(status().isOk());
}
~~~

The same test method can exercise multiple identities without creating multiple real accounts. Each request receives the principal specified by the post-processor. This style fits role/authority matrices and allowed/denied pairs well.

### 2.3. @WithUserDetails Is Still Not Real Login

`@WithUserDetails("linh")` instructs Spring to load the user from the `UserDetailsService` in the test context. It helps test how the application constructs a principal from user data, including authorities and custom properties provided by `UserDetails`.

Even so, this annotation does not send username/password to a login endpoint and does not call `PasswordEncoder.matches(...)` like a normal login flow. The test can prove the user is loaded properly, but not that a user-entered password is verified.

## 3. Testing HTTP Basic with Real Credentials via MockMvc

HTTP Basic is a straightforward example highlighting the difference between a mock principal and real credentials.

### 3.1. Illustrative Application Configuration

The example uses Spring Boot 3.x/Spring Security 6.x, Servlet MVC, an in-memory user store, and encoded passwords. This configuration is for tests/demos; real applications may use a database or identity service.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BasicAuthTestConfig {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("linh")
                .password(encoder.encode("correct-password"))
                .roles("USER")
                .build(),
            User.withUsername("mai")
                .password(encoder.encode("admin-password"))
                .roles("ADMIN")
                .build()
        );
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The controller can return the authenticated user's name:

~~~java
@RestController
class ProfileController {

    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }
}
~~~

### 3.2. Sending Credentials and Asserting Outcomes

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BasicAuthenticationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void validPasswordIsAccepted() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("linh", "correct-password")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("linh"));
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("linh", "wrong-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void unknownUsernameIsRejected() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("unknown", "any-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void anonymousRequestIsRejected() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

In these tests, `httpBasic()` prepares the HTTP Basic header. Requests pass through the authentication mechanism configured in the application. These tests can catch:

- Non-existent users still being accepted.
- Wrong passwords still being accepted.
- Misconfigured `PasswordEncoder` or provider.
- The application returning success for anonymous requests.

For these tests to be genuinely valuable, make sure the test context uses the `SecurityFilterChain`, `UserDetailsService`, and `PasswordEncoder` you intend to test. If a test replaces the provider with a mock that always returns success, it only verifies how the app handles the mock provider's output.

**Limitation:** HTTP Basic typically sends credentials per request; the tests above do not prove a login session persists across multiple requests. If the application uses form login/sessions, test that flow separately.

## 4. Testing Form Login and Sessions

Unlike HTTP Basic, form login typically accepts username/password via a POST to the login endpoint. Upon successful authentication, the application can store `SecurityContext` in the HTTP session and the browser sends a session cookie on subsequent requests.

### 4.1. Configuring Form Login

You can add form login to the Servlet configuration:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

With default configuration, Spring Security provides a login page and handles POST requests at `/login`. Applications can customize the login page, username parameter, password parameter, success handler, and failure handler.

### 4.2. Logging In with Username/Password and Reusing the Session

~~~java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class FormLoginSessionTest {

    @Autowired
    MockMvc mvc;

    @Test
    void successfulLoginCreatesAuthenticatedSession() throws Exception {
        MvcResult loginResult = mvc.perform(post("/login")
                .with(csrf())
                .param("username", "linh")
                .param("password", "correct-password"))
            .andExpect(status().is3xxRedirection())
            .andExpect(authenticated().withUsername("linh"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) loginResult.getRequest().getSession(false);

        assertThat(session).isNotNull();

        mvc.perform(get("/api/me").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("linh"));
    }

    @Test
    void invalidPasswordDoesNotAuthenticateUser() throws Exception {
        mvc.perform(post("/login")
                .with(csrf())
                .param("username", "linh")
                .param("password", "wrong-password"))
            .andExpect(status().is3xxRedirection())
            .andExpect(unauthenticated());
    }
}
~~~

Common static imports for the example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
~~~

The first test verifies three consecutive steps:

1. POST `/login` submits credentials and a CSRF token.
2. Spring Security validates credentials and returns an authenticated state.
3. The session is used for a subsequent request to `/api/me`.

This is stronger evidence than `@WithMockUser` when you need to test form login and sessions. Even so, `MockMvc` runs in a simulated Servlet environment; it does not fully test real browser behavior, cookies over the network, reverse proxies, or HTTPS in a deployed environment.

### 4.3. CSRF in Login Tests

With CSRF enabled, POST `/login` is also a state-changing request and normally requires a valid token. `.with(csrf())` supplies a valid token for the test request.

Distinguish between:

- A form login test with valid CSRF checks authentication and session creation.
- A form login test without a token checks that CSRF blocks the request.
- `.with(csrf())` is a token generated for tests; it does not prove that a real browser properly extracts and submits the token from the login page.

If you want to test rendering the login page, extracting the CSRF token, submitting it via the form, and handling cookies like a browser, add end-to-end or browser tests within the application's scope.

### 4.4. Testing Logout and Session Lifecycle

Logging out is part of the real login flow. In a form-login application, verify:

- The logout request uses the right HTTP method and includes a CSRF token if CSRF is enabled.
- The session or security context is cleared according to policy.
- Subsequent requests using the old session are no longer treated as logged in.
- Cookies/sessions are handled properly by the configured logout handler.

Do not use a `@WithMockUser` test to conclude that logout destroys sessions. That annotation only sets up context for a test method; it does not create a browser-like session lifecycle.

## 5. Bearer Tokens: Mock jwt() vs. Actually Verified JWTs

A Resource Server application receives the header:

~~~http
Authorization: Bearer <access-token>
~~~

Spring Security can extract the token, verify it, and produce a `JwtAuthenticationToken`. In testing, two paths must be distinguished.

### 5.1. Using jwt() to Test Authorization

~~~java
@Test
void jwtWithRequiredScopeCanReadReports() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
        .andExpect(status().isOk());
}

@Test
void jwtWithoutRequiredScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
}
~~~

These tests simulate an already-accepted JWT authentication with the specified authorities. They are well suited for testing `hasAuthority`, `hasRole`, method security, or logic using claims.

They **do not** send a bearer token string through `BearerTokenAuthenticationFilter`, call `JwtDecoder` to verify signatures, or check issuer/audience/expiration of an external token.

### 5.2. Sending Bearer Tokens Through the Real Authentication Pipeline

To test real JWT authentication, tests must send the header:

~~~java
mvc.perform(get("/api/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + signedAccessToken))
    .andExpect(status().isOk());
~~~

`signedAccessToken` must be a JWT created with the exact algorithm/key and claims accepted by the test context's decoder. The resource server configuration must use the actual `JwtDecoder` and validators under test.

An integration test suite can prepare tokens such as:

| Token Sent Over HTTP | Typical Expectation | What Is Tested |
| --- | --- | --- |
| Valid signature, valid issuer/audience, not expired | Request is authenticated; then authorization runs | Valid token is accepted. |
| Invalid signature or tampered payload | `401` | Decoder rejects integrity failure. |
| Past `exp` | `401` | Validator rejects expired token. |
| Untrusted `iss` | `401` | Issuer validator works. |
| `aud` not intended for this API | Depends on validator; typically `401` | Audience validation works if configured. |
| Valid token missing required scope | `403` | Authentication succeeds but authorization fails. |

Do not lump every case into one assertion. An expired token returning `401` is an authentication issue; a valid token missing a scope returning `403` is an authorization issue.

To keep tests independent of an external Identity Provider, you can use a dedicated test key pair, sign tokens inside tests, and configure the decoder with the corresponding public key. That still tests signature verification via the decoder, even though it does not test token issuance by the real provider. Never use production keys or real user tokens in test suites.

### 5.3. Opaque Tokens Have the Same Boundary

`opaqueToken()` builds a mock authentication with principal/authorities for tests. It does not call a real introspection endpoint.

If you want to verify that opaque tokens are validated against an authorization server, send a bearer token in the request and let `OpaqueTokenIntrospector` actually process it. You can use a test introspection server or a controlled mock to verify the interaction; however, if the introspector is mocked to return active for every token, you are only testing integration with that mock.

## 6. OAuth2 Login and OIDC: Mock Principals Are Not the Authorization Code Flow

OAuth2 Login and OpenID Connect typically involve an Identity Provider (IdP). The browser is redirected to the provider, the user authenticates, the provider redirects back to the application with an authorization code, and then the application exchanges the code for tokens and completes login.

### 6.1. What oauth2Login() and oidcLogin() Help Test

~~~java
@Test
void oauth2UserCanOpenProfile() throws Exception {
    mvc.perform(get("/api/me")
            .with(oauth2Login()
                .attributes(attrs -> attrs.put("name", "Linh"))))
        .andExpect(status().isOk());
}

@Test
void oidcUserCanOpenProfile() throws Exception {
    mvc.perform(get("/api/me")
            .with(oidcLogin()
                .idToken(token -> token
                    .claim("sub", "linh-123")
                    .claim("email", "linh@example.test"))))
        .andExpect(status().isOk());
}
~~~

These examples assume the endpoint reads the corresponding attributes from the principal and the test context has appropriate configuration. `oauth2Login()` and `oidcLogin()` are useful for testing:

- Controllers/services reading principal attributes properly.
- Authorities being mapped or handled properly once the user is logged in.
- Application responses for different claims, authorities, or user info.

They **do not** perform redirects to the IdP, state/nonce validation, authorization code exchange, ID token signature verification, or calls to a real UserInfo endpoint.

### 6.2. What Is Needed to Test the Real OAuth2/OIDC Flow?

An integration or end-to-end test can use a test IdP, a local authorization server, or a dedicated test provider environment. Verify the steps within the application's scope:

1. The application builds an authorization request with the proper client ID, redirect URI, and scopes.
2. `state` is generated and validated to prevent request forgery.
3. For OIDC, `nonce` is verified against the ID token.
4. The callback receives the authorization code and processes it properly.
5. The application exchanges the code for tokens per client configuration.
6. ID tokens/access tokens are verified for issuer, signature, expiration, and relevant rules.
7. The principal is constructed with the right attributes and authorities.
8. The session or login state is persisted and terminated properly.

Not every test needs a real provider. Using `oidcLogin()` for post-login logic is typically faster, more stable, and easier to control. Run real-flow integration tests for risks that mock principals cannot prove.

### 6.3. OAuth2 Client Differs from OAuth2 Login

`oauth2Client()` can set up a mock authorized client to test components that call external APIs using OAuth2. It does not prove the application obtains access tokens from a real token endpoint, refreshes tokens properly, or handles real provider errors.

Identify the application's role clearly:

- **OAuth2 Login/OIDC Login:** the application logs users in through a provider.
- **OAuth2 Resource Server:** the application receives and verifies bearer tokens on APIs.
- **OAuth2 Client:** the application fetches/attaches tokens when calling other services.

Each role has its own authentication flow and test types. Never use a single `oauth2Login()` test to conclude all three roles work.

## 7. Servlet and Reactive: Sending Real Credentials in Each Model

Mock utilities differ across web stacks, but the principle stays the same: mock principals pre-create an authenticated state; credentials sent over HTTP must be processed by the application's authentication mechanism.

### 7.1. Servlet with MockMvc

| Goal | How to Test |
| --- | --- |
| Mock user to test authorization | `.with(user("linh").roles("USER"))` |
| Mock JWT to test scope | `.with(jwt().authorities(...))` |
| Send real HTTP Basic through filters | `.with(httpBasic("linh", "password"))` |
| Submit form login | POST `/login` with username/password and CSRF token |
| Reuse session after login | Grab `MockHttpSession` from login result and send on subsequent requests |
| Send real JWT | `Authorization: Bearer ...` header and active decoder |
| Mock OAuth2/OIDC principal | `.with(oauth2Login())`, `.with(oidcLogin())` |
| Test OAuth2/OIDC flow | Integration with a test provider or browser/E2E test |

When creating `MockMvc` manually via `MockMvcBuilders.webAppContextSetup(context)`, integrate Spring Security with `.apply(springSecurity())`. With `@SpringBootTest` and `@AutoConfigureMockMvc`, the application context's web config is usually wired automatically.

### 7.2. Reactive with WebTestClient

With WebFlux, `SecurityMockServerConfigurers` provides ways to create mock identities:

~~~java
client.mutateWith(mockUser("linh").roles("USER"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockJwt())
    .get().uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
~~~

These are mock principals for a test client bound to a mock server/application context. To send HTTP Basic through the real authentication mechanism, the client sends the header:

~~~java
client.get()
    .uri("/api/me")
    .headers(headers -> headers.setBasicAuth("linh", "correct-password"))
    .exchange()
    .expectStatus().isOk();
~~~

To send a real bearer token:

~~~java
client.get()
    .uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(signedAccessToken))
    .exchange()
    .expectStatus().isOk();
~~~

The real-credential examples require `SecurityWebFilterChain` and a `ReactiveAuthenticationManager`/resource server configured in the application context. If `WebTestClient` calls a real server over the network, send credentials/tokens in the HTTP request; `mutateWith(mockUser(...))` in the test process cannot log into a remote server.

### 7.3. Reactive Form Login and Session Cookies

With WebFlux, form login can also be tested by POSTing to the login endpoint and then using the session cookie in subsequent requests. The test must send the right content type/form fields and CSRF token per configuration, then extract the cookie from the response to send back.

What to observe:

- Successful login creates authenticated state and a session/cookie per configuration.
- Wrong password does not establish a logged-in state.
- Subsequent requests with a valid cookie are recognized as the logged-in user.
- Logout or session expiration makes subsequent requests anonymous.

`WebTestClient` should not be treated as a full browser that automatically handles every cookie/redirect interaction across all test styles. When verifying cookie behavior across multiple requests, explicitly forward cookies from responses to subsequent requests; when testing JavaScript, browsers, and real IdPs, use browser/E2E tests.

## 8. Choosing a Test Based on the Question to Answer

| Question | Recommended Approach | Insufficient If Using Only |
| --- | --- | --- |
| Can a user with `ROLE_ADMIN` access the admin route? | `@WithMockUser`/`user()` + MockMvc | Password login test |
| Is a caller without `orders:approve` blocked at the service? | `@WithMockUser` + Spring bean with method security | Unit test calling `new Service()` |
| Is a wrong password rejected? | HTTP Basic or form login sending credentials through filters | `@WithMockUser` |
| Is a session created and reused after login? | Form login + session/cookie test | `user()` per request |
| Is a JWT missing a scope denied? | `jwt()`/`mockJwt()` for authorization | Decoder-only test |
| Is a JWT with bad signature or expired timestamp rejected? | Bearer token sent through resource server with active decoder/validator | `jwt()`/`mockJwt()` |
| Does an OIDC principal have the required claims? | `oidcLogin()`/mock OIDC principal | Authorization code flow test |
| Are `state`, `nonce`, callback, and token exchange right? | Integration/E2E with a test IdP | `oidcLogin()` |
| Does Basic auth work in WebFlux? | `WebTestClient` sending Basic header | `mockUser()` |
| Does Reactive method security reject a publisher? | Spring bean + reactive context + `StepVerifier` | Creating a `Mono` without subscribing |

A balanced strategy typically uses mock principals for most authorization combinations, targeted real-credential tests for authentication paths, and focused integration tests for critical session/token/IdP flows. This keeps tests fast while maintaining evidence for real authentication steps.

## 9. Common Mistakes

### 9.1. Using @WithMockUser to Test Passwords

The annotation creates an authenticated principal directly. Tests can still pass even if `PasswordEncoder` is misconfigured or the login filter is missing. Send credentials via HTTP Basic or form login when testing passwords.

### 9.2. Sending a Basic Header Without a Real Provider in the Test Context

The header may enter the filter, yet if `AuthenticationManager`/provider is mocked or replaced, the test only checks the fake setup. Inspect beans and profiles in the test context to see what actually verifies passwords.

### 9.3. Confusing jwt() with Signature Verification

`jwt()` provides a pre-built JWT authentication. A fake token string does not prove the decoder can verify signatures. To test signatures, send a signed token in the header and use a real decoder in test scope.

### 9.4. Testing Form Login Without Retaining the Session

If every request attaches `.with(user(...))`, you never verify that a session was created and reused. Perform the POST login, extract the session/cookie from the response, and reuse it in the next request.

### 9.5. Omitting CSRF in POST Login Tests

A login request can be rejected by the CSRF filter before username/password are ever checked. Supply a valid token when testing credentials; omit the token when specifically testing CSRF.

### 9.6. Using oauth2Login() to Conclude a Real IdP Works

Mock OAuth2/OIDC principals do not run redirects, callbacks, code exchange, or token validation. Use a test provider for those steps.

### 9.7. Using Mock Principals Against a Server on a Real Port

Mock principals live inside the test process and are not sent automatically over the network. Send real credentials or tokens in HTTP requests when testing a real server.

### 9.8. Checking Only Status Codes Without Checking Identity

An endpoint returning `200` does not prove the right user is logged in. Assert the required principal/username/claims, returned payload, and business side effects.

## 10. Practice Matrix

Suppose an application has:

- `GET /api/me`: requires authentication.
- `GET /api/admin/audit`: requires `ROLE_ADMIN`.
- `POST /api/orders`: requires authentication and CSRF.
- `GET /api/reports`: requires `SCOPE_reports.read`.
- Form login at `/login`.

Suggested matrix:

| Test Case | Setup | Expected Outcome | Evidence Type |
| --- | --- | --- | --- |
| Anonymous reads profile | No user, no credentials | `401` or redirect per entry point | Anonymous is blocked |
| Regular user reads audit | `user("linh").roles("USER")` | `403` | URL authorization |
| Admin reads audit | `user("mai").roles("ADMIN")` | `200` | URL authorization allowed |
| Valid password | HTTP Basic/form login with valid credentials | Authentication succeeds | Credentials verified |
| Wrong password | HTTP Basic/form login with wrong password | `401` or failure redirect | Invalid credentials rejected |
| Form login creates session | POST `/login`, grab session, call `/api/me` | Next request recognizes user | Session created and reused |
| Mock JWT with scope | `jwt()` with `SCOPE_reports.read` | `200` | Post-mock-auth authorization |
| Mock JWT missing scope | `jwt()` with another authority | `403` | Authorization denial |
| Expired real JWT | Bearer token via decoder/validator | Typically `401` | Token validation |
| OAuth2/OIDC principal | `oauth2Login()`/`oidcLogin()` | Per app permissions/logic | Post-login logic |
| OAuth2/OIDC flow | Test provider and callback | Completes or rejects properly | Login flow involving IdP |

For each row, explicitly note whether the test goes through the real filter/provider/decoder. That is the most important detail when assessing test coverage.

## 11. Exercises

1. Write two tests for the same admin endpoint: one using `@WithMockUser(roles = "USER")`, one using `@WithMockUser(roles = "ADMIN")`. Explain why neither checks passwords.
2. Configure HTTP Basic with a user in `UserDetailsService`. Write tests for valid password, wrong password, and unknown username using `.with(httpBasic(...))`.
3. Configure form login. Send POST `/login` with credentials and a CSRF token; extract the session from the login result and use it to call an authenticated endpoint.
4. Write a mock JWT test with a valid scope and one missing the scope. Then design a test sending a signed bearer token through the resource server to exercise the decoder.
5. Use `oidcLogin()` to test logic reading the `email` claim. List the steps of the authorization code flow that this test does not verify.
6. Create a small WebFlux application; compare `.mutateWith(mockUser(...))` with a request sending a real Basic header via `WebTestClient`.
7. Name tests to reflect their exact purpose, such as `wrongPasswordIsRejected`, `regularUserCannotReadAudit`, `expiredBearerTokenIsRejected`, and `formLoginSessionCanAccessProfile`.

**Completion criteria:** you can point out which tests pre-populate an identity, which actually send credentials/tokens, which component verifies the proof, and which tests should be added to cover sessions or Identity Provider interactions.

## 12. Key Takeaways

`@WithMockUser`, `user()`, `jwt()`, `oauth2Login()`, and `oidcLogin()` let you quickly test authorization policies and application logic once a principal is present. They reduce reliance on login infrastructure and let you exercise many roles, authorities, and claims in a controlled way.

When you need to verify the authentication process itself, send data through the real processing path: HTTP Basic or form login with username/password, session cookies across subsequent requests, bearer tokens through the resource server, or OAuth2/OIDC flows with a test provider. In Servlet apps, use `MockMvc`; in Reactive apps, use `WebTestClient` with the matching security configuration.

A good test must state clearly whether it proves **permissions of a mocked identity** or **that the server properly verified login proof**. Distinguishing those two outcomes keeps a Spring Security test suite meaningful and avoids green tests that miss authentication bugs.
