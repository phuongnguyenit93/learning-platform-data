# Limitations of User Annotations for Real Login, Passwords, and Tokens

## 1. What Can User Annotations Actually Test?

In Spring Security testing, annotations such as `@WithMockUser`, `@WithUserDetails`, `@WithAnonymousUser`, and custom annotations built with `@WithSecurityContext` prepare an identity for testing authorization rules. They are very helpful when answering the question: **if a request carries this identity and these authorities, does the endpoint allow access?**

However, pre-populating a `SecurityContext` is not the same as testing the login workflow. Annotations do not submit passwords over HTTP, do not invoke `AuthenticationManager` to verify passwords, and do not validate the signature of a JWT access token. Concluding from annotation-based tests alone that login, passwords, or real tokens work properly overstates what those tests actually prove.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module. The module teaches how to verify authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications. Learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied test cases.

After this lesson, you will be able to:

- Distinguish authentication testing from authorization testing.
- State the exact limitations of `@WithMockUser`, `@WithUserDetails`, and `@WithSecurityContext`.
- Choose how to submit credentials over HTTP to test `AuthenticationManager`, `AuthenticationProvider`, and `PasswordEncoder`.
- Understand why `jwt()`, `mockJwt()`, `oauth2Login()`, and `oidcLogin()` do not prove real tokens or login flows were verified.
- Design dedicated tests for CSRF, HTTP Basic, form login, JWT Resource Server, and OAuth2/OIDC.
- Apply the same boundary separation across `MockMvc` and `WebTestClient`.

## 2. Authentication and Authorization Are Two Different Questions

**Authentication** establishes who sent the request. For example:

- Are the username and password valid?
- Is the account locked or disabled?
- Does the JWT have a valid signature, issuer, audience, and expiration?
- Is the OAuth2/OIDC authorization response handled properly?

**Authorization** decides whether an established identity is allowed to perform an action:

- Is a user with `ROLE_ADMIN` allowed to access `/admin`?
- Is a caller with `SCOPE_reports.read` allowed to read reports?
- Is a user from tenant A allowed to view tenant B's data?

Overview diagram:

```mermaid
flowchart TD
    A["HTTP request / credential"] --> B["Authentication"]
    B --> C{"Valid identity?"}
    C -->|No| D["AuthenticationEntryPoint / auth error"]
    C -->|Yes| E["Authentication + authorities"]
    E --> F["Authorization"]
    F --> G{"Sufficient permission?"}
    G -->|No| H["AccessDeniedHandler / 403"]
    G -->|Yes| I["Controller / endpoint"]
```

User annotations typically place tests between these two steps: they pre-build an `Authentication` and authorities so the test focuses on authorization. In doing so, the test can bypass incoming credential verification.

| Question | Test Type |
| --- | --- |
| Is a wrong password rejected? | Authentication |
| Is the password hash checked with the right `PasswordEncoder`? | Authentication |
| Is an expired token rejected? | Authentication / token validation |
| Is a user with `ROLE_ADMIN` permitted to call an endpoint? | Authorization |
| Is a caller with `SCOPE_reports.read` denied on a write API? | Authorization |
| What response does an anonymous guest get from the entry point? | Authentication entry point and HTTP security integration |

A test can cover both stages, but you must be clear whether the test fixture pre-populates an identity or sends credentials/tokens for the system to authenticate itself.

## 3. Limitations of Each User Annotation

### 3.1. `@WithMockUser`

`@WithMockUser` instructs Spring Security Test to create a `SecurityContext` containing an authenticated `UsernamePasswordAuthenticationToken` and a default principal of type `org.springframework.security.core.userdetails.User`.

```java
@Test
@WithMockUser(username = "mai", roles = "ADMIN")
void adminCanReadAdminEndpoint() throws Exception {
    mockMvc.perform(get("/admin"))
            .andExpect(status().isOk());
}
```

This test proves that a mock identity `mai` with authority `ROLE_ADMIN` passes the active endpoint policy. It **does not** prove:

- That user `mai` exists in the database.
- That the user's password is correct.
- That `PasswordEncoder` was called or matched successfully.
- That form login or the HTTP Basic filter handles credentials properly.
- That disabled/locked accounts are checked properly by the authentication provider.
- That a real token or session cookie was issued.

`@WithMockUser`'s `password` attribute is merely data on the mock principal; it is not a password sent to `AuthenticationManager`.

### 3.2. `@WithUserDetails`

`@WithUserDetails` invokes `UserDetailsService.loadUserByUsername(username)` to retrieve a `UserDetails` object from the `ApplicationContext`:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService"
)
void loadedUserCanReadAccount() {
    // Uses principal and authorities returned by the service.
}
```

It can verify:

- That the `UserDetailsService` bean resolves properly.
- That the username is loaded from the service's data source.
- That custom principals and authorities are mapped accurately.
- Authorization rules for the loaded identity.

However, the factory builds the security context directly from `UserDetails`; it does not log in via `AuthenticationManager` or `AuthenticationProvider`. Therefore, the test does not prove passwords are verified, `PasswordEncoder.matches` runs, or locked/disabled states are rejected as in a real login flow.

### 3.3. `@WithAnonymousUser`

`@WithAnonymousUser` creates an `AnonymousAuthenticationToken` to test anonymous identity behavior. It is useful when testing a method inside a class that has a default `@WithMockUser`.

Nevertheless, this annotation still installs a mock authentication object. It does not prove an HTTP request actually lacked a session cookie, Basic credentials, or a Bearer token. To test how the entry point reacts when no credentials are sent, send a request without credentials through the real filter chain.

### 3.4. `@WithSecurityContext` and Composed Annotations

Custom factories typically build an `Authentication` and place it into `SecurityContext`:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
return context;
```

This is a way to control the mocked principal, authorities, or token. It does not run the authentication workflow on its own. Composed annotations built from `@WithMockUser` or `@WithUserDetails` also inherit the exact limitations of the underlying annotation they wrap.

## 4. Test Scope Comparison Table

| Tool | Creates or Loads Identity | Checks Real Credentials/Tokens? | Primary Goal |
| --- | --- | --- | --- |
| `@WithMockUser` | Creates mock `User` principal | No | Authorization |
| `@WithAnonymousUser` | Creates anonymous token | No | Anonymous authorization / entry point in test context |
| `@WithUserDetails` | Calls `UserDetailsService` | Does not check passwords | Principal, authorities, and authorization |
| `@WithSecurityContext` | Factory builds custom authentication | No, unless the factory deliberately invokes another mechanism | Custom context |
| `MockMvc`'s `user(customUserDetails)` | Attaches `UserDetails` to test request | No | Authorization with a specific principal |
| `jwt()` / `mockJwt()` | Creates mock JWT authentication | Does not verify JWT signature | Authorization with a JWT principal |
| `oauth2Login()` / `oidcLogin()` | Creates mock OAuth2/OIDC authentication | Does not run real authorization code flow | Authorization with an OAuth2/OIDC principal |
| HTTP Basic header through filter chain | Sends username/password | Yes, if real provider is configured | Authentication and authorization |
| Form login request through filter chain | Submits username/password to login endpoint | Yes, if real provider is configured | Authentication and authorization |
| Bearer token with real `JwtDecoder` | Sends JWT for Resource Server processing | Yes | Token validation and authorization |

Choose the tool according to the question you need to answer. An authorization test does not need to repeat the entire login flow in every method; however, the module also needs separate authentication tests so bugs in providers or token decoders do not slip through.

## 5. Testing Real Passwords with HTTP Basic and `MockMvc`

To verify passwords, the request must pass through an authentication filter and provider using a `PasswordEncoder`. The example below configures an in-memory user with BCrypt; HTTP Basic requests send username/password in the header.

### 5.1. Authentication Configuration

```java
@Configuration
class BasicAuthTestConfig {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails mai = User.withUsername("mai")
                .password(encoder.encode("correct-password"))
                .roles("USER")
                .build();
        return new InMemoryUserDetailsManager(mai);
    }

    @Bean
    AuthenticationProvider authenticationProvider(
            UserDetailsService userDetailsService,
            PasswordEncoder encoder) {
        DaoAuthenticationProvider provider = new DaoAuthenticationProvider();
        provider.setUserDetailsService(userDetailsService);
        provider.setPasswordEncoder(encoder);
        return provider;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            AuthenticationProvider authenticationProvider) throws Exception {
        http.authenticationProvider(authenticationProvider);
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public").permitAll()
                .anyRequest().authenticated()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

### 5.2. Endpoint and Tests

```java
@RestController
class PrivateController {

    @GetMapping("/private")
    String privatePage(Authentication authentication) {
        return "hello-" + authentication.getName();
    }
}
```

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(BasicAuthTestConfig.class)
class HttpBasicAuthenticationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void validPasswordAuthenticatesUser() throws Exception {
        mockMvc.perform(get("/private")
                .with(httpBasic("mai", "correct-password")))
                .andExpect(status().isOk())
                .andExpect(authenticated().withUsername("mai"));
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mockMvc.perform(get("/private")
                .with(httpBasic("mai", "wrong-password")))
                .andExpect(status().isUnauthorized())
                .andExpect(unauthenticated());
    }

    @Test
    void missingCredentialsIsRejected() throws Exception {
        mockMvc.perform(get("/private"))
                .andExpect(status().isUnauthorized())
                .andExpect(unauthenticated());
    }
}
```

Key static imports:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.result
        .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.result
        .SecurityMockMvcResultMatchers.unauthenticated;
```

The test uses `httpBasic("mai", "correct-password")` to send credentials through the HTTP Basic filter. When the request is processed, `DaoAuthenticationProvider` loads the user and matches the password with `BCryptPasswordEncoder`. Wrong-password tests must be rejected. This is the authentication testing scope that `@WithMockUser` does not cover.

This example uses an in-memory user for illustration. In a real application, load your production-matching `UserDetailsService`, `PasswordEncoder`, and provider into the test context; never put production passwords or shared secrets into test code.

## 6. Testing Form Login with `MockMvc`

If the application uses form login, Spring Security Test provides the `formLogin()` request builder. This request submits login data to the form login processing endpoint and passes through the application's authentication configuration:

```java
@Test
void validFormCredentialsAuthenticate() throws Exception {
    mockMvc.perform(formLogin()
            .user("mai")
            .password("correct-password"))
            .andExpect(status().is3xxRedirection())
            .andExpect(authenticated().withUsername("mai"));
}

@Test
void invalidFormPasswordDoesNotAuthenticate() throws Exception {
    mockMvc.perform(formLogin()
            .user("mai")
            .password("wrong-password"))
            .andExpect(status().is3xxRedirection())
            .andExpect(unauthenticated());
}
```

Static import:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestBuilders.formLogin;
```

By default, `formLogin()` uses Spring Security form login's standard URL and parameter names. If the application customizes the login processing URL or username/password field names, configure the builder to match. Redirect outcomes depend on the success/failure handler; assert on the redirect URL as well when that behavior matters.

If the application has a custom JSON login endpoint, use `MockMvc` to send the exact HTTP method, content type, and payload the endpoint expects. The key is that the request must traverse the actual authentication flow used by the application.

## 7. Why Doesn't `@WithUserDetails` Check Passwords?

`@WithUserDetails` calls:

```java
UserDetails user = userDetailsService.loadUserByUsername("mai");
```

The factory then creates an authenticated token directly from the returned object. It has no incoming request password to compare against, nor does it call `AuthenticationManager.authenticate(...)`. Consequently, even if `UserDetails` contains a password hash, the test does not prove that hash is valid.

| Aspect | `@WithUserDetails` | HTTP Basic / Form Login via Provider |
| --- | --- | --- |
| Loads username from `UserDetailsService` | Yes | Yes |
| Uses authorities from `UserDetails` | Yes | Yes |
| Checks input password | No | Yes |
| Calls `PasswordEncoder` to match | No | Yes, if provider is configured |
| Checks locked/disabled accounts in auth flow | Not fully | Yes, per provider and config |
| Creates authentication for authorization testing | Yes | Yes, after successful authentication |

If you want to verify password hashes are stored properly, write unit tests for your mapper/service or authentication tests through the provider. You do not need to test real passwords on every controller test; put each test at the right layer to avoid duplication and keep tests maintainable.

## 8. Limitations of JWT Helpers

For Resource Servers, `MockMvc`'s `jwt()` and `WebTestClient`'s `mockJwt()` helpers create a mock JWT authentication. Example:

```java
mockMvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
                .subject("client-42")
                .claim("scope", "reports.read")
        )))
    .andExpect(status().isOk());
```

The helper can create a `Jwt` principal and authorities via the test helper's converter or explicitly specified authorities. It helps verify:

- That the controller receives the proper `Jwt` principal type.
- That `hasAuthority("SCOPE_reports.read")` permits or denies access.
- Claim mappings used by the application at the authorization layer (if the test explicitly integrates the corresponding converter).

However, the `jwt()` request post-processor **does not prove a real Bearer token was decoded and verified**. It does not check signatures on tokens received from headers, issuer, audience, expiration, key rotation, or key-provider errors.

### Distinguishing Mock JWTs from Verified Tokens

| Goal | How to Test |
| --- | --- |
| Authorization rules assuming an already-valid JWT | `jwt()` / `mockJwt()` |
| Claim-to-authority converter | Test converter directly with a `Jwt` fixture |
| Valid/invalid JWT signatures | Test `JwtDecoder` with signed tokens and test keys |
| Issuer, audience, expiry, not-before | Test validators/decoders and Resource Server |
| Bearer header passing through filter chain | Integration test sending `Authorization: Bearer ...` header with a real decoder |

To test the decoder, generate tokens signed with test keys, configure the decoder and validators just like production, and send the token on a request. Mock tokens from `jwt()` do not go through that same verification pipeline.

## 9. Limitations of OAuth2 Login and OIDC Helpers

`oauth2Login()` and `oidcLogin()` build mock authentications/principals to test application code that consumes OAuth2 or OIDC users:

```java
mockMvc.perform(get("/profile")
        .with(oidcLogin()
                .idToken(token -> token
                        .subject("user-123")
                        .claim("email", "mai@example.test")
                )))
    .andExpect(status().isOk());
```

These helpers are useful for testing:

- That controllers read `OAuth2User` or `OidcUser` properly.
- That authority and claim mappings are used properly.
- Authorization rules for OAuth2/OIDC identities.

They **do not** perform an authorization code flow against a real Identity Provider. They do not prove that redirect URIs, state, nonce, code exchange, client secrets, token endpoints, ID token signatures, or issuer validation work.

| Scope | Helper | Additional Test When Real Verification Is Needed |
| --- | --- | --- |
| Controller using OAuth2 principal | `oauth2Login()` | Controller / security policy tests |
| Controller using OIDC principal | `oidcLogin()` | Controller / security policy tests |
| Redirect to Identity Provider | Integration test with mock/test IdP | Verify redirect URI, state, and authorization request |
| Authorization code exchange | Test OAuth2 client with mock token endpoint or test IdP | Verify token requests and error handling |
| ID token verification | Test decoder/validator or test IdP | Signature, issuer, audience, expiry, nonce |

When the system needs guarantees about integration with an identity provider, a separate integration testing layer is needed. Never send production credentials in tests; use a sandbox IdP or mock server with dedicated test data and keys.

## 10. Anonymous Users vs. Requests Without Credentials

`@WithAnonymousUser` creates an anonymous token in the test context. It is useful for testing guest authorization, yet is not identical to an HTTP request carrying no credentials:

```java
@Test
@WithAnonymousUser
void anonymousCannotAccessPrivateEndpoint() throws Exception {
    mockMvc.perform(get("/private"))
            .andExpect(status().isUnauthorized());
}
```

To verify that the authentication entry point handles requests lacking credentials, send a request without attaching any annotation:

```java
@Test
void requestWithoutAuthorizationHeaderIsRejected() throws Exception {
    mockMvc.perform(get("/private"))
            .andExpect(status().isUnauthorized());
}
```

In an HTTP Basic setup, a request without an authorization header to an authenticated endpoint typically receives `401`. With form login, the application may redirect with `302`. An anonymous token set up by the annotation gets loaded into the test context, so do not use the annotation to assert that no header, cookie, or credential was sent.

## 11. CSRF Also Has Its Own Scope

`@WithMockUser` only prepares an identity; it does not generate a CSRF token for state-changing requests. With `MockMvc`, the `csrf()` helper supplies a valid token so the test can focus on authorization:

```java
mockMvc.perform(post("/transfer")
        .with(user("mai").roles("USER"))
        .with(csrf()))
    .andExpect(status().isOk());
```

You can test requests missing or presenting an invalid token:

```java
mockMvc.perform(post("/transfer")
        .with(user("mai").roles("USER")))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/transfer")
        .with(user("mai").roles("USER"))
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());
```

These cases test that the CSRF filter accepts or rejects tokens supplied by the test helper. If you want to test the full way your application issues, stores, and submits CSRF tokens (such as cookie/header flows), simulate the full cycle of fetching a token and submitting it like a real client.

For WebFlux, use `SecurityMockServerConfigurers.csrf()` and configure `WebTestClient` accordingly. Do not mistakenly use `MockMvc` request post-processors.

## 12. WebFlux: Mocking Users vs. Real HTTP Basic

In Reactive applications, `WebTestClient`'s `mockUser()` or `mockJwt()` sets up mock authentication to test authorization:

```java
webTestClient
    .mutateWith(mockUser().roles("ADMIN"))
    .get()
    .uri("/admin")
    .exchange()
    .expectStatus().isOk();
```

This is not password verification. To test real HTTP Basic, send a Basic header on the request so the Reactive authentication manager processes it:

```java
webTestClient.get()
    .uri("/private")
    .headers(headers -> headers.setBasicAuth(
            "mai", "correct-password"
    ))
    .exchange()
    .expectStatus().isOk();
```

This test requires configuring `ReactiveUserDetailsService` (or the corresponding user source), `ReactiveAuthenticationManager`/provider, and a real `PasswordEncoder` in the test context. Requests with wrong passwords must be rejected per the application's entry point.

If the application uses only `ReactiveUserDetailsService`, synchronous `@WithUserDetails` cannot prove reactive lookup. Test the reactive service and Reactive authentication flow separately. Whether using helpers or sending real headers, verify via `WebTestClient` to ensure the context propagates properly through the Reactor Context.

## 13. Tool Selection Matrix by Goal

| Goal | Appropriate Tool | False Conclusion to Avoid |
| --- | --- | --- |
| Permissions of an authenticated user | `@WithMockUser` | Do not conclude the password is valid |
| Authorities/principal from `UserDetailsService` | `@WithUserDetails` | Do not conclude `AuthenticationProvider` ran |
| Anonymous guest in context | `@WithAnonymousUser` | Do not conclude the request sent no credentials |
| Custom principal | `@WithSecurityContext` or request `user` post-processor | Do not conclude production principal creation works |
| Passwords / HTTP Basic | `httpBasic(...)` via `MockMvc` or Basic header via `WebTestClient` | Do not use annotations to replace credentials |
| Form login | `formLogin()` via `MockMvc` or real login request | Do not only test controllers after mocking a user |
| JWT authorization | `jwt()` / `mockJwt()` | Do not conclude signature/issuer/audience were verified |
| JWT validation | Real decoder/validator with test-signed tokens | Do not rely solely on mock tokens |
| OAuth2/OIDC principal | `oauth2Login()` / `oidcLogin()` | Do not conclude the authorization code flow ran |
| CSRF | `csrf()`, invalid/missing tokens, and real token lifecycle | Do not confuse CSRF errors with missing authorities |
| Reactive authorization | `mockUser()`, `mockJwt()` + `WebTestClient` | Do not conclude the reactive authentication manager checked credentials |

## 14. Common Mistakes When Interpreting Test Results

| Misinterpretation | Why It Is Wrong | Accurate Interpretation |
| --- | --- | --- |
| Passing `@WithMockUser` test returning 200 means login works | Authentication was pre-built without checking credentials | The test proves authorization for a mock identity |
| `@WithUserDetails` proves the password is correct | Factory only calls `loadUserByUsername` | The test proves the user loads and its authorities apply |
| JWT helper proves the token is valid | Helper creates a mock `JwtAuthenticationToken` | The test only verifies authorization with a mock JWT |
| `oidcLogin()` proves the IdP integration works | Does not execute authorization code flow | Tests principal/claims; needs a test IdP for the flow |
| `@WithAnonymousUser` is identical to an empty request | Annotation creates an anonymous token | Send a credential-free request to test the entry point |
| POST returning 403 means a missing role | May have been blocked earlier by the CSRF filter | Send valid CSRF when measuring authorization alone |
| `UserDetails` with `enabled=false` still creating a context means the provider is broken | Annotation skips full authentication checks | Test account status handling through `AuthenticationProvider` |
| Helper test passes yet production decoder fails looks contradictory | Both tests took different execution paths | Add decoder and Resource Server integration tests |

A well-written test makes the **identity's path** explicit: whether the identity was created by an annotation, loaded by a service, attached by a request post-processor, or authenticated from credentials/tokens through filters and providers. That determines which part of the system the test actually protects.

## 15. Suggested Multi-Layered Test Suite Organization

A balanced Spring Security test suite typically splits into these groups:

1. **Authorization tests:** use `@WithMockUser`, `@WithUserDetails`, and `@WithAnonymousUser` to cover role, authority, tenant matrices, and allowed/denied endpoints.
2. **Authentication tests:** send HTTP Basic or form login via `MockMvc`/HTTP requests to test passwords, account status, providers, and entry points.
3. **Token tests:** test the JWT decoder, claim converter, issuer/audience/expiry, and Bearer filter using tokens signed with test keys.
4. **OAuth2/OIDC integration tests:** use a sandbox IdP or mock server to verify redirects, state, nonce, code exchange, and ID token validation.
5. **CSRF tests:** test missing, invalid, and valid tokens; when needed, verify how clients obtain and submit tokens.
6. **Reactive tests:** verify both authorization via configurers and reactive authentication manager/service flows using real HTTP requests.

You do not need to repeat every check on every endpoint. Test the authentication mechanism at its proper layer, then use annotations to cover the broader authorization matrix. This keeps tests fast while protecting critical boundaries.

## 16. Practice Exercise

A reporting application has:

- HTTP Basic for internal APIs.
- `GET /reports` requiring `SCOPE_reports.read`.
- `POST /reports/publish` requiring `SCOPE_reports.write` and CSRF.
- A Resource Server accepting JWTs with a `scope` claim.

Write the following tests:

1. Use `@WithMockUser(authorities = "SCOPE_reports.read")` to verify GET is permitted; explain why this test does not check tokens.
2. Use `@WithMockUser(authorities = "SCOPE_reports.read")` to call POST with valid CSRF; confirm it is denied for lacking the write scope.
3. Use `httpBasic("mai", "correct-password")` via `MockMvc` on an authenticated endpoint; add a wrong-password test case.
4. Write `formLogin()` cases if the application uses form login and verify success/failure handlers.
5. Use `jwt()` to test scope-based authorities; then write a dedicated test for the claim converter.
6. Generate a token signed with a test key and send a Bearer header through the Resource Server with a real decoder; verify invalid signatures or expired tokens are rejected.
7. Use `oidcLogin()` to test a controller reading claims; document clearly that this test does not execute the authorization code flow.
8. Send a request without an `Authorization` header and contrast HTTP Basic's response with form login's response.
9. On WebFlux, use `mockUser()` for authorization and send a real Basic header for authentication; compare both execution paths.

**Self-check question:** If `@WithMockUser(username = "mai", password = "wrong")` still returns `200`, did `PasswordEncoder` accept the wrong password? **No.** The password on the annotation is never sent to a provider for verification. To test a wrong password, submit invalid credentials through HTTP Basic or form login configured in the application.

## 17. Takeaway

User annotations primarily **pre-build an identity and `SecurityContext` to test authorization**. `@WithMockUser` does not check passwords; `@WithUserDetails` loads `UserDetails` without calling `AuthenticationManager`; `@WithAnonymousUser` creates an anonymous token; `@WithSecurityContext` uses a custom factory to build a context. JWT/OAuth2/OIDC helpers likewise mock authentications/principals and do not replace verifying signatures, issuers, audiences, nonces, or authorization code flows.

When you need to test real login, passwords, or tokens, send credentials/tokens through the filter chain and exercise the real provider, password encoder, decoder, or test IdP. When you need to test permissions for an already-established identity, annotations are the right tool. Keeping these two scopes distinct ensures test results stay meaningful and prevents a false sense of security.
