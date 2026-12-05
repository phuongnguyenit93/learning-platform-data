# HTTP 401, 403, and Login Redirects Based on Application Configuration

## 1. Goal: Verifying the Exact Reason a Request Was Denied

When testing Spring Security, a denied request can end with several different responses. APIs using HTTP Basic or Bearer tokens typically return **401 Unauthorized** when a request lacks valid authentication credentials. A logged-in user lacking permissions usually receives **403 Forbidden**. A web application using form login can redirect an unauthenticated user to the login page with HTTP **302 Found**.

These responses reflect different stages in the security chain. If a test only asserts "the request did not succeed", it may miss whether the application denied the request for the right or wrong reason. For example, an admin-only endpoint should return 403 for a regular authenticated account; if it returns 401 instead, the authentication mechanism or exception configuration may not behave as expected.

In the **SPRING_SECURITY_TESTING** module, learners use `spring-security-test` to verify real authentication, authorization, and HTTP protection on Servlet and Reactive applications. This lesson in the **Result Assertions** chapter focuses on MockMvc and combining HTTP matchers with security state matchers to verify:

- 401 when the request is unauthenticated or credentials are invalid.
- 403 when the identity is authenticated but fails the access policy, or when the request is blocked by a protection mechanism such as CSRF.
- 302 or another redirect response when a web application sends the user to the login page.
- The difference between default behavior and results controlled by custom `AuthenticationEntryPoint`, `AccessDeniedHandler`, or login configuration.

## 2. Distinguishing 401, 403, and Redirects

### 2.1. HTTP 401: Authentication Required

401 Unauthorized usually occurs when a request accesses a protected resource without providing valid credentials. In Spring Security, `ExceptionTranslationFilter` delegates the need to initiate authentication to an `AuthenticationEntryPoint`.

Examples:

- An HTTP Basic API receives a request with no `Authorization` header.
- An HTTP Basic API receives an invalid username/password.
- A resource server receives a request with no Bearer token.
- A resource server rejects a token because it is expired, has an invalid signature, or fails decoder/validator checks.

With HTTP Basic, the default entry point typically returns 401 and a `WWW-Authenticate: Basic ...` header. With a Bearer-token resource server, the entry point typically returns 401 and a challenge starting with `Bearer`. The exact header content depends on the mechanism and authentication failure; you should not hardcode the entire challenge string if the application customizes it.

### 2.2. HTTP 403: Authenticated but Unauthorized

403 Forbidden usually means the request is not permitted to access the resource. The classic case is a valid `Authentication` whose authorities do not satisfy a rule:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
)
```

If a user with `ROLE_USER` calls `/api/admin/report`, Spring Security denies access. For a request with an authenticated identity, `ExceptionTranslationFilter` passes the `AccessDeniedException` to `AccessDeniedHandler`. The default Servlet handler typically sends status 403.

However, you cannot conclude that every 403 response means "a logged-in user missing a role". A request missing a CSRF token can also be blocked with 403 by `CsrfFilter` before URL authorization runs. Custom filters can also send 403 directly. Therefore, verify both the authentication state and the relevant policy in each test.

### 2.3. Login Redirect: How Web Applications Respond

An application using `formLogin()` typically wants the browser to display a login page instead of returning a JSON error. When an anonymous user visits a page requiring authentication, `LoginUrlAuthenticationEntryPoint` usually redirects to `/login` with 302.

Spring Security can save the original request in a request cache. After a successful login, the application usually redirects the user back to the previously requested URL. If there is no saved request, the default target is usually `/`. The login page, success handler, failure handler, and request cache can all alter this behavior.

| Scenario | Typical Outcome | Related Component |
| --- | --- | --- |
| Anonymous calls a protected HTTP Basic API | 401 | `BasicAuthenticationEntryPoint` |
| Anonymous calls a protected Bearer API | 401 | `BearerTokenAuthenticationEntryPoint` |
| Anonymous visits a protected web page with form login | 302 to login page | `LoginUrlAuthenticationEntryPoint` |
| Wrong HTTP Basic credentials | 401 | Basic authentication mechanism and entry point |
| Authenticated but missing role | 403 | `AccessDeniedHandler` |
| Authenticated but missing JWT scope | 403 | Authorization rule and access denied handler |
| Request missing CSRF token when CSRF is enabled | Usually 403 | `CsrfFilter` and access denied handling |
| Form login succeeds | Usually 302 | `AuthenticationSuccessHandler` |
| Form login fails | Usually 302 to login page with error | `AuthenticationFailureHandler` |

These are typical behaviors under default configurations. The final HTTP status must be determined from the filter chain and handlers the application actually uses.

## 3. Setting Up MockMvc and the Matchers

For a Spring Boot Servlet application, add the test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Integration test configuration:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityHttpResultTest {

    @Autowired
    MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` integrates the application's servlet filters. If you create `MockMvc` manually from `WebApplicationContext`, apply `.apply(springSecurity())` so requests pass through the Spring Security filter chain.

HTTP matchers are provided by `MockMvcResultMatchers`:

| Matcher | Purpose |
| --- | --- |
| `status().isUnauthorized()` | Asserts HTTP 401 |
| `status().isForbidden()` | Asserts HTTP 403 |
| `status().is3xxRedirection()` | Asserts a 3xx redirect status |
| `redirectedUrl("/login")` | Asserts the `Location` header points to the exact URL |
| `redirectedUrlPattern("/login*")` | Asserts the redirect URL matches a pattern |
| `header().string(HttpHeaders.WWW_AUTHENTICATE, ...)` | Checks the authentication challenge |
| `content().contentTypeCompatibleWith(...)` | Checks the returned content type |

When you need to assert security state in the request result, also use `SecurityMockMvcResultMatchers`:

- `unauthenticated()` asserts the request has no authenticated user.
- `authenticated().withUsername(...)` asserts the recognized identity.
- `authenticated().withRoles(...)` or `withAuthorities(...)` asserts permissions.
- `authenticated().withAuthentication(...)` inspects a specific token type or principal.

A complete check typically looks like:

```java
mockMvc.perform(get("/api/admin/report")
            .with(user("mai").roles("USER")))
       .andExpect(status().isForbidden())
       .andExpect(authenticated().withUsername("mai").withRoles("USER"));
```

The status asserts that the request was denied; the security matcher asserts that the request still carries identity `mai` and role `USER`. These two results complement each other.

## 4. API Using HTTP Basic: Testing 401 and 403

### 4.1. Sample Configuration

Suppose the API has a profile endpoint and an admin endpoint:

```java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/admin/**").hasRole("ADMIN")
                    .requestMatchers("/api/**").authenticated()
                    .anyRequest().permitAll()
                )
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("mai")
                .password("{noop}secret")
                .roles("USER")
                .build(),
            User.withUsername("quantri")
                .password("{noop}secret")
                .roles("ADMIN")
                .build()
        );
    }
}
```

Sample controller:

```java
@RestController
@RequestMapping("/api")
class ApiController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/admin/report")
    String report() {
        return "admin-report";
    }
}
```

The classes must be scanned by Spring Boot. `{noop}` is only for demo data; real applications need a proper `PasswordEncoder`.

### 4.2. Missing Credentials: 401

```java
@Test
void missingBasicCredentialsReturns401() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   startsWith("Basic")));
}
```

This test verifies three things: the server requires authentication, the result has no authenticated identity, and the response sends a Basic challenge. Using `startsWith("Basic")` makes the test less coupled to the realm or header details that may vary with configuration.

### 4.3. Wrong Credentials: Authentication Must Also Be Rejected

```java
@Test
void invalidBasicCredentialsReturns401() throws Exception {
    mockMvc.perform(get("/api/me")
                .with(httpBasic("mai", "wrong")))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   startsWith("Basic")));
}
```

This tests the Basic authentication path: the request carries a credentials header, but the username/password is invalid. `unauthenticated()` confirms the system does not leave behind an authenticated identity after authentication fails.

### 4.4. Authenticated but Missing Role: 403

```java
@Test
void basicUserWithoutAdminRoleReturns403() throws Exception {
    mockMvc.perform(get("/api/admin/report")
                .with(httpBasic("mai", "secret")))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));
}
```

The request uses the right password, so Spring Security authenticates `mai`. However, the endpoint requires `ROLE_ADMIN`; the user only has `ROLE_USER`, so the outcome is 403. If the test only asserted status, it would not prove the user was properly authenticated before being denied.

### 4.5. Authorized Account Is Allowed Access

```java
@Test
void adminCanReadReport() throws Exception {
    mockMvc.perform(get("/api/admin/report")
                .with(httpBasic("quantri", "secret")))
           .andExpect(status().isOk())
           .andExpect(authenticated()
                   .withUsername("quantri")
                   .withRoles("ADMIN"))
           .andExpect(content().string("admin-report"));
}
```

The passing case should verify status, identity, role, and content. That proves the endpoint not only permits access but also responds according to the expected contract.

## 5. Form Login: Checking Redirects to the Login Page

### 5.1. Unauthenticated Request Is Redirected to the Login Page

For a web application with this configuration:

```java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/account/**").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
}
```

An anonymous request accessing an account page is typically redirected to the default login page:

```java
@Test
void anonymousIsRedirectedToLoginPage() throws Exception {
    mockMvc.perform(get("/account/profile"))
           .andExpect(status().is3xxRedirection())
           .andExpect(redirectedUrl("/login"))
           .andExpect(unauthenticated());
}
```

`redirectedUrl("/login")` checks the redirect target; `unauthenticated()` confirms the initial request had no authenticated user. If the application uses a custom login page, replace the expected value with the configured URL.

### 5.2. Custom Login Page

Example:

```java
.formLogin(form -> form
    .loginPage("/signin")
    .permitAll()
)
```

In that case, the request test should verify the redirect to `/signin`:

```java
mockMvc.perform(get("/account/profile"))
       .andExpect(status().is3xxRedirection())
       .andExpect(redirectedUrl("/signin"))
       .andExpect(unauthenticated());
```

Do not assume the default `/login` URL if the application changed `loginPage`, or configured `AuthenticationEntryPoint` via content negotiation so APIs return 401 while browsers receive a redirect.

### 5.3. Successful and Failed Login

With default `formLogin()` and account `mai/secret`, Spring Security Test's `formLogin()` builds the login request, including a valid CSRF token:

```java
@Test
void successfulFormLoginAuthenticatesUser() throws Exception {
    mockMvc.perform(formLogin().user("mai").password("secret"))
           .andExpect(status().is3xxRedirection())
           .andExpect(authenticated().withUsername("mai"));
}

@Test
void failedFormLoginLeavesUserUnauthenticated() throws Exception {
    mockMvc.perform(formLogin().user("mai").password("wrong"))
           .andExpect(status().is3xxRedirection())
           .andExpect(redirectedUrl("/login?error"))
           .andExpect(unauthenticated());
}
```

With the default success handler, successful login typically redirects to a previously saved request or `/` if none exists. Thus, do not always expect `redirectedUrl("/")` if the test already hit a protected URL in the same session. The default failure handler typically redirects to `/login?error`, though a custom handler may return JSON, a different status, or another URL.

If your goal is only to confirm login succeeded, `status().is3xxRedirection()` combined with `authenticated().withUsername("mai")` is usually more stable than asserting a redirect URL that is not part of the application's contract.

## 6. Bearer Token Resource Server: Distinguishing 401 and 403

Resource server APIs typically use Bearer tokens. Two scenarios must be tested separately:

- Missing or invalid token: no valid identity can be established, usually 401.
- Valid token lacking a required scope/authority: authenticated, but not permitted, usually 403.

Suppose the resource server configuration has this rule:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/reports").hasAuthority("SCOPE_report:read")
    .anyRequest().authenticated()
)
.oauth2ResourceServer(resourceServer -> resourceServer
    .jwt(Customizer.withDefaults())
)
```

### 6.1. Missing Bearer Token: 401

```java
@Test
void missingBearerTokenReturns401() throws Exception {
    mockMvc.perform(get("/api/reports"))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   startsWith("Bearer")));
}
```

### 6.2. Valid JWT Missing Scope: 403

`jwt()` creates a mock JWT identity for testing. This example assumes the resource server and `/api/reports` endpoint are configured:

```java
@Test
void jwtWithoutRequiredScopeReturns403() throws Exception {
    mockMvc.perform(get("/api/reports")
                .with(jwt()
                    .jwt(token -> token.subject("account-42"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_report:write"))))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication)
                       .isInstanceOf(JwtAuthenticationToken.class);
               assertThat(authentication.getAuthorities())
                       .extracting(GrantedAuthority::getAuthority)
                       .contains("SCOPE_report:write")
                       .doesNotContain("SCOPE_report:read");
           }));
}
```

This is a classic example of 403 after authentication: the matcher confirms the token type and actual scope, while the status confirms the policy rejected the request.

### 6.3. Distinguishing a Missing Token from an Invalid Token

Expired tokens, bad signatures, untrusted issuers/audiences, or malformed tokens typically fail authentication and return 401 per the Bearer entry point. A valid token lacking a scope usually returns 403. With the default `BearerTokenAccessDeniedHandler`, the challenge header may contain `error="insufficient_scope"`; exact details depend on the handler and version/configuration.

`jwt()` does not run decoder signature checks or validators. To test invalid signatures or expired tokens, send a Bearer token through the filter chain with a real `JwtDecoder` and validator or a test decoder configured to simulate those outcomes accurately.

## 7. CSRF: Another Cause of 403

CSRF illustrates why 403 does not always mean a missing role. By default, Spring Security enables CSRF protection for state-changing requests. A `POST` request missing a CSRF token can be blocked by `CsrfFilter` before the controller executes.

Suppose `POST /api/items` requires an authenticated user:

```java
@PostMapping("/api/items")
ResponseEntity<Void> createItem() {
    return ResponseEntity.status(HttpStatus.CREATED).build();
}
```

Test a logged-in request missing a CSRF token:

```java
@Test
void authenticatedPostWithoutCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/api/items")
                .with(user("mai").roles("USER")))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withUsername("mai"));
}
```

Then add a valid token:

```java
@Test
void authenticatedPostWithCsrfCanReachController() throws Exception {
    mockMvc.perform(post("/api/items")
                .with(user("mai").roles("USER"))
                .with(csrf()))
           .andExpect(status().isCreated())
           .andExpect(authenticated().withUsername("mai"));
}
```

The first test proves an identity was present, yet the request was blocked by CSRF protection. The second test proves that when a valid CSRF token is provided, the request reaches the controller and receives 201 Created.

For stateless APIs using Bearer tokens in headers, CSRF policy is often configured differently from cookie/session applications. Do not blindly disable CSRF just because an endpoint returns JSON; base the decision on whether credentials are automatically sent by the browser and the application's threat model.

## 8. Handler Configuration Changes the Outcome

### 8.1. Roles of `AuthenticationEntryPoint` and `AccessDeniedHandler`

The two components have distinct responsibilities:

- `AuthenticationEntryPoint`: initiates authentication when a request lacks a valid identity. Examples: returning 401, adding `WWW-Authenticate`, or redirecting to a login page.
- `AccessDeniedHandler`: handles requests that are authenticated but unauthorized, or `AccessDeniedException` cases routed to the handler. The default Servlet handler typically returns 403.

`ExceptionTranslationFilter` connects exceptions in the filter chain to the appropriate handlers. Other filters such as `CsrfFilter` can also invoke access denied handling when a request violates CSRF rules.

### 8.2. Configuring Handlers for an API

Example of an API that returns status codes instead of HTML pages:

```java
http.exceptionHandling(exceptions -> exceptions
    .authenticationEntryPoint(
        new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED))
    .accessDeniedHandler((request, response, exception) ->
        response.sendError(HttpServletResponse.SC_FORBIDDEN))
);
```

When handlers are customized, status codes and response bodies may differ from defaults. Write tests according to the API contract produced by the handlers: status, content type, JSON error code, correlation id, or challenge header if applicable.

### 8.3. A Single Application Serving Both HTML and APIs

If one application serves both browsers and REST APIs, it may need a login redirect for HTML while returning 401 for APIs. This can be implemented with multiple `SecurityFilterChain` beans, distinct `AuthenticationEntryPoint` instances, or request matchers/content negotiation.

Conceptual example:

- Request with `Accept: text/html` to `/account/**`: redirects to `/signin`.
- Request with `Accept: application/json` to `/api/**`: returns 401 with a JSON error.
- Authenticated user lacking authority: returns 403 per the chosen API/web policy.

When testing, send the exact headers and URLs a real client would send. Do not assert a redirect when the request goes through an API entry point; likewise, do not expect JSON 401 if an HTML request redirects to the login page.

## 9. Writing Stable Assertions for Status and Redirects

### 9.1. Checking Redirects

Use `status().is3xxRedirection()` when any redirect satisfies the contract. If a specific target is required, add `redirectedUrl(...)`:

```java
mockMvc.perform(get("/account/profile")
            .accept(MediaType.TEXT_HTML))
       .andExpect(status().is3xxRedirection())
       .andExpect(redirectedUrl("/signin"));
```

If the application adds query strings or allows multiple valid targets, you can use `redirectedUrlPattern(...)` or inspect the `Location` header with an appropriate matcher. Avoid asserting absolute URLs containing host/port unless they are part of the contract.

### 9.2. Checking `WWW-Authenticate`

The challenge header is an important part of the authentication protocol:

```java
mockMvc.perform(get("/api/me"))
       .andExpect(status().isUnauthorized())
       .andExpect(header().exists(HttpHeaders.WWW_AUTHENTICATE));
```

If the API commits to HTTP Basic or Bearer, you can assert that the scheme starts with `Basic` or `Bearer`. Only assert the entire challenge string when the realm, error code, and parameters are fixed in the application configuration.

### 9.3. Checking Content Type and Body

APIs often define custom error response contracts:

```java
mockMvc.perform(get("/api/me")
            .accept(MediaType.APPLICATION_JSON))
       .andExpect(status().isUnauthorized())
       .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
       .andExpect(jsonPath("$.code").value("AUTHENTICATION_REQUIRED"));
```

This snippet assumes the application's custom `AuthenticationEntryPoint` produces JSON with a `code` field. The default Basic entry point does not necessarily return that JSON body. Only add body assertions when the application defines a matching response contract.

## 10. Matrix for Choosing Expected Outcomes

| Mechanism / Scenario | Typical Status | Security Matcher | Useful Additional Assertions |
| --- | --- | --- | --- |
| HTTP Basic, no credentials | 401 | `unauthenticated()` | `WWW-Authenticate: Basic` header |
| HTTP Basic, wrong credentials | 401 | `unauthenticated()` | Basic challenge |
| HTTP Basic, valid credentials and sufficient authority | 200 | `authenticated().withUsername(...)` | Roles/authorities and response body |
| HTTP Basic, valid credentials but missing role | 403 | `authenticated()` | Username and current role |
| Form login, anonymous visits protected page | 302 | `unauthenticated()` | Login redirect URL |
| Form login succeeds | Usually 302 | `authenticated()` | Username and post-login target URL if needed |
| Missing/invalid Bearer token | 401 | `unauthenticated()` | Bearer challenge |
| Valid JWT missing scope | 403 | `authenticated()` | `JwtAuthenticationToken` and current scopes |
| POST missing CSRF token | Usually 403 | May be `authenticated()` if request has an identity | Retry with `.with(csrf())` |
| `permitAll()` endpoint | May be 200 | May be `unauthenticated()` | Endpoint-specific body/status |

The statuses in this table represent common configurations. `AuthenticationEntryPoint`, `AccessDeniedHandler`, login handlers, request cache, and custom filters can alter the result. What matters is that tests accurately reflect the chosen policy.

## 11. Common Testing Pitfalls

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Anonymous receives a redirect when the test expected 401 | Endpoint belongs to a web/form-login chain | Check `formLogin`, entry point, and request matchers |
| API unexpectedly returns 302 | Request hit a login entry point or web filter chain | Check filter chain order, `Accept` header, and entry point |
| Regular user gets 403 but `unauthenticated()` matcher fails | Request is authenticated, just missing authority | Use `authenticated()` and assert role/scope |
| Request missing CSRF returns 403 even with a user | `CsrfFilter` blocked the request before the controller | Add `.with(csrf())` for business-flow tests; keep a missing-token test to verify protection |
| Challenge header fails exact string match | Realm, error parameters, or handlers differ | Assert only the scheme/fields defined by the contract |
| Form login test redirects to the wrong URL | Request cache, login page, or custom success/failure handlers | Verify the configured handler and actual session requests |
| Mock JWT returns 403 while real token returns 401 | Mock bypasses decoder/validator | Write a Bearer token test exercising the real resource server |
| Status is right but response body is wrong | Entry point/handler produces a payload outside the contract | Assert content type and error code explicitly |

A good test does more than check a status number. It clarifies **what authentication state the request is in, at which stage it was blocked, and what response the client receives**.

## 12. Hands-On Exercise

Using the HTTP Basic and form login examples above, complete the following:

1. Write an anonymous test calling `/api/me` under HTTP Basic, asserting `401`, `unauthenticated()`, and a `WWW-Authenticate` header starting with `Basic`.
2. Write a test where user `mai` with role `USER` calls `/api/admin/report`, asserting `403` and `authenticated().withUsername("mai").withRoles("USER")`.
3. Create a form-login `SecurityFilterChain` with login page `/signin`. Write a test accessing `/account/profile` anonymously and assert the redirect to `/signin`.
4. Write tests for both successful and failed form login. Assert the authentication state and redirect URL matching your configured success/failure handlers.
5. For a resource server, distinguish a request missing a Bearer token (`401`) from a mocked JWT having `SCOPE_report:write` but missing `SCOPE_report:read` (`403`).
6. For `POST /api/items`, test a logged-in identity missing a CSRF token, then add `.with(csrf())` and confirm the request reaches the controller.

**Completion criteria:** The learner can explain the roles of `AuthenticationEntryPoint` and `AccessDeniedHandler`, choose accurately among `401`, `403`, and redirects based on configuration, and write assertions combining status, authentication, headers/location, and response body where needed.

## Official References

- [Spring Security — Exception Translation](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Authentication Entry Point](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html)
- [Spring Security — HTTP Basic](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/basic.html)
- [Spring Security — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — MockMvc Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
