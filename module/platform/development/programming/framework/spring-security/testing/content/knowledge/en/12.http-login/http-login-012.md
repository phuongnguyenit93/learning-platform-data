# Never Use Real Deployment Environment Credentials in the Test Suite

In the **HTTP Login** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to verify authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive** applications. A mandatory rule when writing these tests is: **never put accounts, passwords, sessions, access tokens, refresh tokens, login cookies, signing keys, or connection details for a real deployment authentication system into the test suite**.

Tests should recreate the *security state* or *login workflow* using data controlled specifically for tests. That way, results stay stable, can run locally and in CI, and do not depend on real users or external identity services. At the same time, understand the boundary of each mock style: `@WithMockUser` can prove authorization rules work, but does not prove passwords are checked properly; `jwt()` mocks an already-authenticated JWT, but does not prove a JWT signature is valid.

## 1. Why Not Use Deployment Environment Credentials?

"Real credentials" include both production accounts and shared accounts in staging, pre-production, enterprise SSO systems, or OAuth2/OIDC providers serving a deployment environment. Things to keep out of tests include:

| Real Data or Dependency | Risk When Used in Tests | Appropriate Replacement |
| --- | --- | --- |
| Usernames and passwords of users, administrators, or service accounts | Exposed via repositories, CI logs, error reports; accounts locked after repeated failures | Mock users in `InMemoryUserDetailsManager` or an isolated test data store |
| Session cookies, CSRF tokens, or tokens copied from a logged-in browser | Expire unpredictably, depend on real sessions, and can be misused | `@WithMockUser`, `user(...)`, `csrf()`, or a login session created inside the test |
| Live access tokens, refresh tokens, or ID tokens | Carry real access rights; easily printed into CI logs or artifacts | `jwt()`, `mockJwt()`, `oauth2Login()`, `oidcLogin()` with synthetic identities and claims |
| Private keys, client secrets, certificates, or JWKs from a deployment environment | Key leakage risk and dependency on real security infrastructure | Locally generated test keys, ephemeral key sets, or a mock decoder depending on test layer |
| Shared user database, LDAP, or Identity Provider | Tests mutate data/login limits, cause disruptions, or yield network-dependent results | Disposable database, HTTP stub, fake IdP, or dedicated sandbox environment |

A test passing with a production token is not stronger quality evidence. It usually shows only that a current token still has access right now, whereas tomorrow the token may expire or be revoked. The test might also accidentally send data-mutating requests to a service outside its intended scope.

## 2. Choosing the Right Mocking Level for the Test Goal

Spring Security testing approaches do not replace one another. Before writing a test, define **what needs to be proved**:

| Goal | Tool to Use | What Is Verified | What Is Not Verified |
| --- | --- | --- | --- |
| URL access rules and `@PreAuthorize` | MockMvc + `@WithMockUser`/`user(...)` | Security filter chain, permissions, and HTTP response given a mock identity | Password verification, token signature validation |
| Real HTTP form login | MockMvc + test account in `UserDetailsService` + `/login` request | Username/password intake flow, password encoder, session, redirects | Connection to deployment account store or IdP |
| Resource server API authorization by claim/scope | MockMvc `jwt()` or WebTestClient `mockJwt()` | How the app uses the authenticated principal/authorities | Signature, `issuer`, `audience`, token expiration if using mock JWT only |
| Application behavior after OAuth2 Login or OIDC Login | `oauth2Login()`/`oidcLogin()` and synthetic data | Principal, claim, and authority mapping after login | Authorization Code flow, token exchange, OIDC discovery against real provider |
| JWT decoder and validator | Token signed with test key + real decoder/validator + local JWKS stub | Signature, expiration, issuer, audience, key rotation per configuration | Availability of production IdP infrastructure |
| Integration with external IdP | Fake IdP or dedicated test sandbox | Protocol and integration in an isolated environment | Never use production accounts or keys in place of a sandbox |

The design principle is **mock at the smallest boundary that still suffices to prove the behavior under test**. A test checking `hasRole("ADMIN")` does not need to log in to real SSO. Conversely, a test checking expired JWTs must go through a real decoder/validator or test the validator independently; simply setting an `exp` claim on `mockJwt()` is not enough.

## 3. Servlet: Verifying 401, 403, and 200 with Mock Accounts

Suppose there is an endpoint `GET /api/admin/reports` accessible only to users with the `ADMIN` role. The illustrative configuration uses Spring Security 6 / Spring Boot 3 and HTTP Basic to respond **401** to unauthenticated requests:

```java
@Configuration
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/admin/reports")
                    .hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class ReportController {

    @GetMapping("/api/admin/reports")
    String report() {
        return "report-ready";
    }
}
```

The test uses `@WebMvcTest` to load the controller and imports the security configuration under verification. `@WithMockUser` creates a synthetic `Authentication` in the test's `SecurityContext`, without reading passwords or users from a deployment database:

```java
@WebMvcTest(ReportController.class)
@Import(ReportSecurityConfig.class)
class ReportSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousRequestReturns401() throws Exception {
        mvc.perform(get("/api/admin/reports"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "local-reader", roles = "USER")
    void authenticatedUserWithoutAdminRoleReturns403() throws Exception {
        mvc.perform(get("/api/admin/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "local-admin", roles = "ADMIN")
    void adminCanReadReport() throws Exception {
        mvc.perform(get("/api/admin/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("report-ready"));
    }
}
```

Key imports: `@WithMockUser` from `org.springframework.security.test.context.support`, request builder `get` from `MockMvcRequestBuilders`, and `status` and `content` from `MockMvcResultMatchers`. The test requires the `spring-security-test` dependency in `test` scope.

The three cases demonstrate three different HTTP security decisions:

- **401 Unauthorized:** no valid credentials for an HTTP Basic or Bearer API. If `formLogin()` is configured, an anonymous request to a protected page may receive a **302 redirect** to the login page; therefore assert according to the application's actual authentication mechanism.
- **403 Forbidden:** an identity is present but lacks the required permission. `roles = "USER"` corresponds to authority `ROLE_USER`, while `hasRole("ADMIN")` requires `ROLE_ADMIN`.
- **200 OK:** the test identity has the right permission, so the endpoint executes and returns the expected content.

If you only want to attach an identity for **a single request**, use `SecurityMockMvcRequestPostProcessors.user(...)` instead of the annotation:

```java
mvc.perform(get("/api/admin/reports")
        .with(user("fixture-admin").roles("ADMIN")))
    .andExpect(status().isOk());
```

When building `MockMvc` manually with `MockMvcBuilders`, integrate Spring Security via `.apply(springSecurity())` (or an equivalent filter setup); in Spring Boot tests with `@AutoConfigureMockMvc`, ensure filters remain enabled. If the filter chain does not participate in the request, a 200 result can be a **false positive** and the test will not actually verify authorization.

## 4. When Real Username/Password Login Testing Is Needed

`@WithMockUser` **skips the password verification step**. If the goal is to verify an HTTP form login endpoint, have the application authenticate a *completely synthetic* in-memory account. The configuration below is for tests only and assumes the application enables `formLogin()`:

```java
@TestConfiguration(proxyBeanMethods = false)
class LocalTestAccounts {

    @Bean
    PasswordEncoder testPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService testUserDetailsService(PasswordEncoder encoder) {
        UserDetails user = User.withUsername("fixture-user")
            .password(encoder.encode("fixture-password-only"))
            .roles("USER")
            .build();

        return new InMemoryUserDetailsManager(user);
    }
}
```

A login test uses that exact generated pair, with a CSRF token produced by the test helper:

```java
@Test
void fixtureAccountCanLogIn() throws Exception {
    mvc.perform(post("/login")
            .with(csrf())
            .param("username", "fixture-user")
            .param("password", "fixture-password-only"))
        .andExpect(status().is3xxRedirection())
        .andExpect(authenticated().withUsername("fixture-user"));
}
```

To run this illustration, the test must import the account configuration, use a `SecurityFilterChain` with `formLogin(Customizer.withDefaults())`, and keep `PasswordEncoder`/`UserDetailsService` consistent. Never copy usernames/passwords from environment variables or deployment configuration files. Even though the string `fixture-password-only` appears in code, it is **solely data generated for tests** and grants no access to any real system.

For forms with CSRF protection, use `.with(csrf())` to create a valid token, and additionally test that requests with **missing** or **invalid** CSRF are rejected. However, do not assume every POST request requires CSRF: stateless APIs may configure a different CSRF policy. Test according to the endpoint's actual deployment configuration.

## 5. JWT, OAuth2, and OIDC: Mocking the Right Security State

### 5.1. MockMvc with Resource Server JWT

An API allowing only the `SCOPE_reports.read` authority can be tested with a mocked JWT request:

```java
mvc.perform(get("/api/reports")
        .with(jwt()
            .jwt(token -> token
                .subject("fixture-subject")
                .claim("tenant", "tenant-test"))
            .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

`jwt()` here is `SecurityMockMvcRequestPostProcessors.jwt()`. The test attaches the corresponding `Authentication` to the request; no IdP-issued access token or deployment private key is needed. Assigning `authorities(...)` explicitly keeps the test independent of default scope-inference rules.

Write negative cases with a different authority expecting 403, or a request without bearer authentication expecting 401 in a resource server configuration. **Do not call `jwt()` a signature verification test:** even though you can set `iss`, `aud`, and `exp` in synthetic claims, this request does not trigger the full decoding and signature validation pipeline from an `Authorization` header.

### 5.2. OAuth2 Login and OpenID Connect Login

When an application receives an identity from an OAuth2 Client/OIDC, `spring-security-test` provides matching request post-processors:

```java
// Simulate a user who has completed OAuth2 Login.
mvc.perform(get("/profile")
        .with(oauth2Login()
            .attributes(attrs -> attrs.put("sub", "fixture-oauth2-user"))))
    .andExpect(status().isOk());

// Simulate an OIDC principal with a synthetic ID token.
mvc.perform(get("/profile")
        .with(oidcLogin()
            .idToken(idToken -> idToken.subject("fixture-oidc-user"))))
    .andExpect(status().isOk());
```

Both snippets test application behavior *after login*, such as reading principal details or enforcing endpoint access by authority. They do not pass through the provider's login page, authorization code callback, token endpoint, or ID token signature verification. To test those steps, use a local fake/stub provider or isolated sandbox and exercise validators, redirect URIs, `state`, and `nonce` per the flow under verification.

### 5.3. Testing the Decoder/Validator with Test Keys

If the requirement is **real JWT verification**, set up a dedicated test:

1. Generate an asymmetric key pair strictly for testing, preferably fresh per run; publish the public key via an internal JWKS stub.
2. Sign synthetic JWTs with test `sub`, `iss`, `aud`, `iat`, `exp`, and `scope` values; never use tokens copied from production.
3. Send an HTTP request with `Authorization: Bearer <test-token>` through the filter chain and real `JwtDecoder`.
4. Assert that valid tokens are accepted; tokens with bad signatures, expired timestamps, or wrong issuer/audience are rejected per the application's validator configuration.
5. Ensure the issuer/JWKS URL points to the internal stub; do not let tests perform OIDC metadata discovery against deployment domains.

If you mock `JwtDecoder` to return whatever `Jwt` you want, the test proves only **post-decoding** behavior. Do not treat that test as proof that signature algorithms or token acceptance policies were verified.

## 6. Reactive: WebTestClient with `mockJwt()`

In a WebFlux application, use `WebTestClient` bound to an application context containing `SecurityWebFilterChain` and Spring Security test integration. For an endpoint `GET /api/reports` requiring `SCOPE_reports.read`, you can test the same permission matrix as Servlet:

```java
@WebFluxTest(ReactiveReportController.class)
@Import(ReactiveSecurityConfig.class)
class ReactiveReportSecurityTest {

    @Autowired
    WebTestClient client;

    @Test
    void anonymousIsRejected() {
        client.get().uri("/api/reports")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void wrongScopeIsForbidden() {
        client.mutateWith(mockJwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_profile.read")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void correctScopeCanRead() {
        client.mutateWith(mockJwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk();
    }
}
```

`mockJwt()` is `SecurityMockServerConfigurers.mockJwt()` from `spring-security-test`. `ReactiveSecurityConfig` must define real URI rules via `SecurityWebFilterChain`, resource server, or an appropriate bearer mechanism. The test is meaningful only when `WebTestClient` connects to a security-integrated context; when configuring the client manually, use `WebTestClient.bindToApplicationContext(context).apply(springSecurity())` before building the client.

As in Servlet, `mockJwt()` needs no network, real tokens, or IdP. When testing Bearer token validity in Reactive, write a separate test class with a real `ReactiveJwtDecoder` and local JWKS/test keys.

## 7. Preventing the Test Suite from Accidentally Using Deployment Data

Mocking is not enough if the test application still loads production configuration, beans, or external connections. Design a clear **test environment boundary**:

- Use a test profile, e.g., `@ActiveProfiles("test")`, with separate configuration for `DataSource`, user store, OAuth2 Client, JWT issuer/JWKS, and outbound services. Profiles are merely a configuration-selection mechanism; verify the final values actually loaded.
- Initialize user/role, tenant, session, and token fixtures directly in tests or from isolated test data sets. Never pull cookies/tokens from DevTools, Postman, deployment secret managers, cloned databases containing real credentials, or `.env` files used for deployment.
- Block or stub network dependencies when tests are not intended to integrate with them. Use local port stub servers, mock HTTP clients, disposable databases, or CI egress controls.
- For IdP integration tests, use only a dedicated test sandbox with minimal accounts and permissions whose data can be wiped/recreated. Sandboxes still require proper secret management; never commit secrets to source code or test reports.
- Never print `Authorization` headers, cookies, refresh tokens, `client_secret`, private keys, or full `SecurityContext` objects to logs. On failure, log HTTP status, permitted URLs, and sanitized diagnostic information.
- Audit CI configuration: tests must not depend on `PROD_*`/deployment secrets, must not load deployment keys, and must not call authentication domains serving live users.
- Enforce negative test cases. If a test only checks 200, disabled filters or misconfigured access rules can still leave the test green.

Example of **what not to do**:

```java
// Wrong: the test suite depends on a real token, which may expire or carry real permissions.
String token = System.getenv("PRODUCTION_ACCESS_TOKEN");
mockMvc.perform(get("/api/reports")
        .header("Authorization", "Bearer " + token))
    .andExpect(status().isOk());
```

Alternative example for testing *scope-based authorization*:

```java
// Appropriate for testing permissions: token/principal exists only in the test.
mockMvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

If you want to test the application's ability to **reject invalid tokens**, the second example is not enough; test the decoder with tokens signed by test keys as shown in section 5.3.

## 8. Minimum Test Case Matrix

| Scenario | Test Input Data | Expected Outcome |
| --- | --- | --- |
| Anonymous access to auth-required API | No identity or token attached | 401 for HTTP Basic/Bearer, or 302 to login for form login per config |
| Logged-in user missing role | `@WithMockUser(roles = "USER")` on `ADMIN`-only route | 403 |
| User with required role | `@WithMockUser(roles = "ADMIN")` | 2xx and expected business data |
| JWT missing scope | `jwt()`/`mockJwt()` with another authority | 403 |
| JWT with required scope | `jwt()`/`mockJwt()` with matching authority | 2xx |
| Form login with valid fixture | Username/password created in test `UserDetailsService` | Authentication succeeds, redirect/session per config |
| Form login with wrong password | Same user fixture with different password | Login fails, no authenticated session issued |
| State-changing POST with CSRF enabled | With/without token from `csrf()` | With token may proceed; missing/invalid token returns 403 |
| Bad signature, expired, wrong issuer/audience JWT | Locally signed or intentionally mutated test token | Decoder/validator rejects per configured policy |
| Accessing another tenant's resource | Mock principal of tenant A, test data of tenant B | Denied by business rules, no tenant B data leaked |

Do not force every API to use the same HTTP code: a rule returning `403`, `404` to hide resource existence, or a login flow returning `302` can be intentional design. Document the endpoint contract clearly and assert consistently with the application's real security configuration.

## 9. Suggested Practice Exercise

Create two endpoints in a test application: `GET /api/profile` requiring authentication and `GET /api/admin/audit` requiring `ADMIN`. Implement two equivalent test suites on Servlet (`MockMvc`) and Reactive (`WebTestClient`): anonymous, user lacking permission, and admin with permission. Then add an endpoint requiring `SCOPE_audit.read` and test it via `jwt()`/`mockJwt()` with valid and invalid authorities.

Completion criteria:

1. No usernames, passwords, sessions, or tokens taken from a deployment environment are used; all identities and permissions are fixtures.
2. Tests prove the **filter chain actually ran**; anonymous and under-privileged requests are denied, and only properly authorized requests succeed.
3. There is at least one negative case for every critical policy; results do not depend on external networks or real token lifetimes.
4. Learners can explain why mock users/JWTs **do not replace** password or signature tests and can design a decoder test using test keys.
5. Re-running on another machine or in CI reproduces the exact results without provisioning deployment secrets.

## Key Takeaway

In **Spring Security Testing**, `@WithMockUser`, `user(...)`, `jwt()`, `oauth2Login()`, `oidcLogin()`, and `mockJwt()` are tools for verifying HTTP behavior under controllable security states. Use isolated fixtures for real logins and tokens signed by test keys when lower-level authentication verification is required. **Deployment environment accounts and secrets do not belong in automated test inputs**; good tests prove the security policy accurately using safe, deterministic, and reproducible data.
