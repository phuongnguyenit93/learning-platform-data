# Configuring Form-Based Login and Verifying Successful Authentication

A `/login` page renders properly, the user enters a username/password, and the browser is redirected to `/dashboard`. Have we proven that the user logged in successfully? **Not yet.** The redirect could be a normal controller return, the browser might have dropped the cookie, the session might not be bound to an identity, or the DAST test might be looking at a login page masquerading as a successful response. To verify accurately, you must inspect the **authentication request, the authentication decision, the session, and a resource that is only accessible after authentication**.

This lesson belongs to the **Authentication and Sessions** chapter of the **DEVSECOPS_SAST_DAST** module. Learners will configure *form-based authentication* in Spring Security (Servlet/Spring MVC), distinguish the **login page** from the **login processing endpoint**, verify sessions with positive/negative tests, build a login workflow usable by OWASP ZAP during DAST runs, and leverage Semgrep/CodeQL to review configurations or code snippets that could skew test results.

> **Scope limit:** The examples use a staging/lab application, synthetic accounts, and non-sensitive data. Do not run bulk password guessing, do not use real customer accounts, and do not store credentials/cookies/tokens in plaintext in logs or CI artifacts. The Spring Security syntax below illustrates the Servlet model with modern `SecurityFilterChain`; verify against your project's Spring Boot/Spring Security version before applying.

## 1. Expected Learning Outcomes

After completing the exercises, learners can:

1. Explain the sequence **GET login page → POST credentials → authentication → session → protected request → logout**.
2. Configure the login UI URL, credential processing endpoint, field names, and success/failure paths in Spring Security.
3. Identify the roles of the CSRF token, session cookie, session fixation protection, timeout, and logout.
4. Distinguish HTTP `302`/`200` responses from proof that **the server actually authenticated the right user**.
5. Design **positive** login tests (valid credentials) and **negative** tests (wrong password, missing CSRF, unauthenticated, expired session, unauthorized role).
6. Configure a DAST scanner with the proper form, session, and **logged-in/logged-out indicators** to avoid accidentally scanning in an anonymous state.
7. Combine SAST/DAST, explain false positives, false negatives, scan coverage gaps, and create evidence-based CI/CD quality gates.

## 2. Architecture of Form Login in Spring Security

**Form login** accepts credentials via an HTML form, typically with `POST`; Spring Security processes the request through a filter, verifies identity using the appropriate authentication system, and then maintains the authentication context for subsequent requests.

```mermaid
sequenceDiagram
    participant B as Browser / Test client
    participant S as Spring Security filters
    participant P as Authentication provider
    participant H as Application handler

    B->>S: GET /login
    S->>H: GET login page (public)
    H-->>B: HTML form + CSRF token
    B->>S: POST /login (username, password, CSRF)
    S->>P: Authenticate credentials
    alt Valid credentials
        P-->>S: Authenticated principal
        S-->>B: Redirect /dashboard + configured session state
        B->>S: GET /dashboard (session cookie)
        S->>H: Allow authenticated request
        H-->>B: Page viewable only by logged-in users
    else Invalid credentials
        P-->>S: Authentication failure
        S-->>B: Redirect /login?error (unauthenticated)
    end
```

**Distinguishing key concepts:**

| Concept | Role | Common Misconception |
|---|---|---|
| **Login page URL** | GET URL to present the HTML form, e.g., `/login` | Assuming GET `/login` already authenticated the user |
| **Login processing URL** | POST URL intercepted by the authentication filter to process credentials | Writing a custom POST controller to replace the filter and missing security controls |
| **Username/password parameter** | Field names the filter extracts from the form | Form submits `email` while the filter looks for `username`; login fails |
| **Authentication provider** | Verifies credentials and creates identity/authorities | Receiving HTTP 302 and assuming the provider authenticated |
| **SecurityContext** | Context holding `Authentication` for the current request, with mechanisms to persist across the session when appropriate | Confusing a mock test's `Authentication` with a real token/session |
| **Session cookie** | How the client references the HTTP session on the server, often `JSESSIONID` | Thinking the mere presence of a cookie proves login |
| **Success/failure handler** | Determines the response after authentication succeeds/fails | Treating every redirect as success |
| **Protected resource** | Endpoint requiring authentication/authorization, used to verify the session | Testing only public pages and concluding login succeeded |

In a typical Spring Security configuration, `UsernamePasswordAuthenticationFilter` handles form login at the declared endpoint. The `AuthenticationManager`/provider verifies credentials according to existing beans/configs. Specific paths and filters depend on the version, multiple `SecurityFilterChain` instances, profiles, and other security configurations of the application.

### 2.1. Authentication Is Not Authorization

**Authentication** answers **“who is the caller?”**. **Authorization** answers **“what is that caller allowed to do on which resource?”**.

For example, user `qa-viewer` logs in successfully but must still be denied `GET /admin/reports` if lacking the admin role. If the application returns `403` for the admin endpoint, it may be evidence of **successful authentication with insufficient privileges**, rather than a login failure. Therefore, login verification should use an endpoint that requires **authentication without special privileges**, and then check authorization separately.

## 3. Sample Spring Security Configuration for Form Login

Consider a Spring Boot/Spring MVC application with a custom login page, a protected dashboard page, and a `/app/whoami` endpoint for session verification.

### 3.1. Filter chain configuration

```java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/login", "/css/**", "/js/**", "/images/**",
                    "/health/public"
                ).permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(form -> form
                .loginPage("/login")
                .loginProcessingUrl("/login")
                .usernameParameter("username")
                .passwordParameter("password")
                .defaultSuccessUrl("/dashboard", true)
                .failureUrl("/login?error")
                .permitAll()
            )
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .invalidateHttpSession(true)
                .deleteCookies("JSESSIONID")
            );
        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
```

You must understand the **meaning**, not just copy the code:

- `/login` is both the login page path **and** the POST processing URL chosen in this configuration; **GET `/login`** still needs a handler/view to render the form.
- `usernameParameter`/`passwordParameter` must match the `name` attributes of the HTML inputs; field names do not dictate UI display labels.
- `defaultSuccessUrl("/dashboard", true)` uses a fixed destination after successful authentication in this sample configuration. If `false` is used or no URL is forced, saved-request behavior may redirect to the URL the user attempted to visit before login. When testing, **do not assume every success goes to a fixed path**.
- `failureUrl("/login?error")` is the path for **authentication failure**, which does not mean every CSRF error, missing route, or server error passes through that handler.
- CSRF protection **is not disabled** in the example. For cookie/session-based form login, this is a critical control.
- `PasswordEncoder` must be used with the appropriate password storage/verification mechanism. Declaring the bean does not guarantee real accounts are stored with BCrypt; you must verify where users are created and how the provider is configured.
- `logoutUrl("/logout")` with default CSRF protection typically requires a **POST with a CSRF token**; do not assume GET `/logout` necessarily invalidates the session.
- The sample configuration uses a single `SecurityFilterChain` unrestricted by `securityMatcher`, so it can cover remaining requests; multiple chains using `@Order` must be analyzed independently.

**Do not deploy the sample code to production as a complete configuration.** An application also needs account lifecycle management, appropriate rate limiting/throttling, MFA where required, session storage policy, transport security, monitoring, and protections tailored to the threat model.

### 3.2. Login page GET controller and whoami endpoint

```java
@Controller
class WebPageController {

    @GetMapping("/login")
    String login() {
        return "login";
    }

    @GetMapping("/dashboard")
    String dashboard() {
        return "dashboard";
    }
}

@RestController
class SessionProofController {

    @GetMapping("/app/whoami")
    Map<String, Object> whoami(Principal principal) {
        return Map.of(
            "authenticated", true,
            "username", principal.getName()
        );
    }
}
```

`/app/whoami` is **not** included in the `permitAll` URLs in `webSecurity`, so requests require an authenticated session. Only under the assumption that this chain is properly applied and the endpoint is deployed does returning `authenticated:true` with the username serve as a useful test signal. **Never place an identity verification endpoint in a public whitelist**; if an API accepts a client-supplied username and merely echoes it back, it does not prove login.

In a real application, return minimal information (e.g., the test account name and a few non-sensitive attributes); never return tokens, password hashes, session IDs, or unnecessary authorization details.

### 3.3. Thymeleaf login page

Suppose the application uses Thymeleaf/Spring MVC with template `templates/login.html`:

```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org" lang="en">
<head>
  <meta charset="UTF-8">
  <title>Sign In</title>
</head>
<body>
  <h1>Sign In</h1>

  <p th:if="${param.error}">Login failed.</p>
  <p th:if="${param.logout}">You have been logged out.</p>

  <form th:action="@{/login}" method="post">
    <label for="username">Username</label>
    <input id="username" name="username" autocomplete="username" required>

    <label for="password">Password</label>
    <input id="password" name="password" type="password"
           autocomplete="current-password" required>

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Sign In</button>
  </form>
</body>
</html>
```

Explanation:

1. `th:action="@{/login}"` generates the form submission URL; fields `name="username"` and `name="password"` match the filter configuration.
2. `_csrf.parameterName`/`_csrf.token` use the CSRF token provided by Spring Security in the request attribute when CSRF protection is enabled. Thymeleaf/Spring integration can also auto-inject CSRF fields into forms in certain setups; inspect the actual rendered HTML to avoid missing tokens or redundant duplicate fields.
3. Never print credentials into templates, logs, URLs/query strings, or error messages.
4. `param.error` only indicates the URL has an `error` query parameter; **it is not proof that the server recorded a failure on a previous POST** if a user navigates directly to that URL.
5. Enforce real HTTPS for login and protected routes. An `<input type="password">` only masks characters in the UI; **it does not encrypt credentials in transit**.

A DAST scanner or browser must **fetch GET `/login` first** to obtain the CSRF token and session cookie per the application's mechanism, and only then POST credentials with the correct fields. If you POST directly without a CSRF token in an environment requiring one, the test will fail **before username/password verification even runs**.

### 3.4. Test accounts and password encoder

In a lab, you can configure an in-memory `UserDetailsService` with passwords encoded by `PasswordEncoder`. For real systems, authentication may go through a database, LDAP, an IdP, or another mechanism. A meaningful login test must prove:

- The test account actually exists and is enabled/unlocked.
- The password in the store was created with the matching encoder.
- The right authentication provider is invoked.
- The test role/authority matches the policy.
- The account has only the minimum privileges needed for the test scope.

**Never** hardcode real environment passwords into `SecurityConfiguration`, test source code, workflow YAML, or scanner configs committed to Git. CI should retrieve test credentials from a secret manager, ensure logs are redacted, and rotate them after use per procedure.

## 4. Step-by-Step Verification of Successful Login

A trustworthy login test must involve **multiple sequential steps** rather than just asserting a status code.

### 4.1. Observable state table

| Step | Request | Primary Expectation | Must Not Infer |
|---|---|---|---|
| S1 | `GET /login` | Returns proper form with action and CSRF when required | Already logged in |
| S2 | `POST /login` valid credentials + CSRF | Filter processes authentication and returns configured success | `302` alone proves auth succeeded |
| S3 | Store server-issued cookie/session | Client persists session across redirects/requests | Presence of `JSESSIONID` guarantees valid auth |
| S4 | `GET /app/whoami` with same cookie | Receives expected test user and authenticated status | User has admin or other-tenant privileges |
| S5 | `GET /dashboard` with same cookie | Accesses protected resource | One protected endpoint guarantees all endpoints are safe |
| S6 | `POST /logout` with valid CSRF | Session/authentication terminates per config | Redirect alone means the session was revoked |
| S7 | `GET /app/whoami` after logout with old cookie | No longer accesses as authenticated user | All other tokens of the user have been revoked |

Assumptions such as URLs, HTTP status codes, cookies, and redirect behavior **must come from the running app's configuration**, never blindly copied from one application to another.

### 4.2. Distinguishing HTTP redirect from authentication success

Depending on the app, a successful `POST /login` may return `302 Location: /dashboard`, while a failure may return `302 Location: /login?error`. However:

- Middleware/SSO may always redirect even if authentication has not completed.
- A browser/test client that auto-follows redirects might only record the final `200` status of the failed login page.
- A proxy might redirect HTTP to HTTPS before the request reaches the filter.
- An application might use a custom success handler returning JSON/`204`; not every login redirects.
- A hand-written controller might return `302` without setting `SecurityContext`.

**Rule:** Inspect the login response *and* send a fresh request with the same session to a **protected endpoint** to confirm identity—do not stop at the `Location` header.

### 4.3. Clients must preserve cookies across requests

With session-based form authentication, the server typically binds a session to a session cookie (often `JSESSIONID`). If the client fails to preserve cookies, subsequent requests fall back to login.

Example using `curl` in a test environment to illustrate a cookie jar:

```bash
# Initialize test session and fetch the HTML form (contains CSRF token if enabled).
curl --silent --show-error \
  --cookie-jar /tmp/qa-session.cookies \
  "https://staging.example.test/login" \
  --output /tmp/qa-login.html

# The POST login step must supply the right CSRF token, username/password,
# and reuse the cookie jar. Never print passwords to shell history or logs.
# After login, retain the cookie to call /app/whoami and verify identity.
```

This is an **illustrative workflow**, intentionally omitting ad-hoc HTML token extraction to avoid misrepresenting CSRF mechanisms. In CI, use a client/test framework with genuine form/CSRF support and a secret manager, and store the cookie jar in an isolated location without exporting it to artifacts. Never use `curl -v` or echo variables containing credentials when collecting evidence.

### 4.4. Verifying identity rather than just “not getting 401”

A test can call `GET /app/whoami` with the issued cookie and assert:

```json
{
  "authenticated": true,
  "username": "qa-viewer-alpha"
}
```

When unauthenticated, this endpoint **must not return JSON confirming that user**. Depending on Spring Security and form login settings, an anonymous request may receive `302` to `/login` instead of `401`. If a tool follows redirects and sees `200`, it must inspect the final URL and ensure the **body matches the expected whoami payload**, not just the status code.

Anchor the `logged-in indicator` on content that **only exists in the authenticated state**, such as the exact `username` value from the server principal on a protected endpoint; avoid generic strings like “Welcome” that also appear on public login pages.

## 5. Negative Testing: Failures Must Actually Fail

Testing only successful login easily produces false confidence: a system that skips password checks or a mock test bypassing the filter will still turn green. You need **at least one failure control case**.

### 5.1. Login/session test matrix

| Case | Action | Expectation | Risk if Omitted |
|---|---|---|---|
| AUTH-01 | GET login page | Valid form action/fields; CSRF token when required | DAST cannot submit valid requests |
| AUTH-02 | Login with valid credentials | Correct authenticated principal; protected request allowed | Confusing redirect with login |
| AUTH-03 | Wrong password | No authenticated user session created; protected request denied | Scanner assumes login always succeeds |
| AUTH-04 | Non-existent user | No successful authentication; message does not leak excessive info | Account enumeration or false positives |
| AUTH-05 | POST missing/invalid CSRF token (when CSRF applies) | Rejected per CSRF policy | Test uses wrong mechanism and blames password |
| AUTH-06 | Anonymous call to protected URL | Protected data not returned | Endpoint is actually public |
| AUTH-07 | Viewer accesses admin URL | Denied even though login succeeded | Confusing authentication with authorization |
| AUTH-08 | Logout via valid mechanism | Old cookie/session no longer proves logged-in | Session was never invalidated |
| AUTH-09 | Session timeout expires | Protected resource no longer accessible | Scanner continues with expired session |
| AUTH-10 | Two users use separate cookie jars | Identities do not mix | Test mixes sessions/tenants |
| AUTH-11 | Re-login after logout | New session works properly | Broken state lifecycle |
| AUTH-12 | Open login URL while already logged in | Behaves per policy without improperly dropping privileges | Test makes rigid redirect assumptions |

When evaluating login defenses, also review throttling/brute-force protection and MFA **in an approved test environment**, without spraying passwords or bypassing rate limits. If MFA is active, the scanner should use an approved test identity mechanism/automatable flow rather than disabling production MFA just to scan.

### 5.2. Wrong password vs. wrong CSRF

Both requests may fail, but at different layers:

```text
Wrong password:
  Valid CSRF → UsernamePasswordAuthenticationFilter processes
             → AuthenticationProvider rejects
             → failure handler/response

Missing or invalid CSRF:
  Request rejected at CSRF protection
             → usually never reaches password verification
```

If a report only states “POST login returned 403,” you cannot conclude whether the password was wrong or form login is broken. You must inspect the response, filters, configuration, and (redacted) request body/CSRF state. **Never fix a test configuration issue by disabling CSRF across the entire application.**

## 6. Spring Security Test: Testing the Real Filter and Session

In Spring MVC, `MockMvc` with Spring Security Test lets you test the flow without deploying a public HTTP server. To be meaningful, tests must execute the **Spring Security filter chain** and use appropriate test authentication configuration.

### 6.1. Testing real form login POST

Given the configuration in Section 3 with fixed success URL `/dashboard`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class FormLoginIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void validCredentialsCanReachProtectedWhoami() throws Exception {
        MvcResult login = mvc.perform(
                post("/login")
                    .param("username", "qa-viewer-alpha")
                    .param("password", "example-test-secret")
                    .with(csrf())
            )
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/dashboard"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) login.getRequest().getSession(false);

        assertNotNull(session);

        mvc.perform(get("/app/whoami").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("qa-viewer-alpha"))
            .andExpect(jsonPath("$.authenticated").value(true));
    }

    @Test
    void invalidPasswordMustNotAuthenticate() throws Exception {
        MvcResult failed = mvc.perform(
                post("/login")
                    .param("username", "qa-viewer-alpha")
                    .param("password", "incorrect-test-secret")
                    .with(csrf())
            )
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) failed.getRequest().getSession(false);

        if (session != null) {
            mvc.perform(get("/app/whoami").session(session))
                .andExpect(status().is3xxRedirection());
        }
    }
}
```

The snippet above **illustrates test structure**; imports, dependencies, and user fixtures must be configured in your project. In practice:

- The username and password in the example are **synthetic fixture values**; in CI, use dedicated test accounts and test secrets managed by policy.
- `.with(csrf())` supplies a valid token for MockMvc so the test exercises authentication rather than being rejected by CSRF.
- `@AutoConfigureMockMvc` with standard Spring Boot/Spring Security Test ensures the filter chain is applied. If a team constructs `MockMvc` manually, Spring Security must be explicitly integrated.
- The `302`/`/dashboard` expectation depends on `defaultSuccessUrl`. If the app uses saved requests or another success handler, adjust the expectation while **still keeping the protected request step**.
- On stateless configurations or alternative providers, a login request may not create an `HttpSession`. In that case, test against the actual session/token mechanism rather than forcing a session cast.
- For invalid credentials, also verify **no authenticated principal is established**, even if no session exists to send further.

**Note:** Tests require complete imports (JUnit, MockMvc, `csrf()`, `jsonPath()`, `MockHttpSession`, etc.). Do not copy these methods in isolation and assume dependencies, beans, and database fixtures already exist.

### 6.2. `@WithMockUser` tests are not real login tests

`@WithMockUser(username="qa-viewer-alpha")` or `with(user(...))` populates a mock security context for authorization testing. It **does not submit a form, does not verify passwords, does not prove `AuthenticationProvider` works, and does not verify cookies/sessions**.

Use this separation:

| Test Tool | Proper Purpose |
|---|---|
| `@WithMockUser` | Unit/MockMvc authorization tests under a mock identity |
| `post("/login").with(csrf())` with credentials | Testing form authentication through the chain/provider in test context |
| MockMvc reusing `MockHttpSession` | Testing that subsequent requests retain identity via session |
| HTTP client/cookie jar on staging | Testing cookies, transport, proxies, and sessions end-to-end |
| ZAP with user/context | DAST on endpoints crawled in an authenticated state |

A team can have hundreds of passing `@WithMockUser` tests while the real login page is broken due to a missing CSRF field, mismatched field name, or wrong `loginProcessingUrl`. Therefore, always maintain **at least one end-to-end form test**.

### 6.3. Testing logout and session expiration

```java
@Test
void logoutRevokesCurrentSession() throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .param("username", "qa-viewer-alpha")
            .param("password", "example-test-secret")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);
    assertNotNull(session);

    mvc.perform(post("/logout")
            .session(session)
            .with(csrf()))
        .andExpect(status().is3xxRedirection());

    mvc.perform(get("/app/whoami").session(session))
        .andExpect(status().is3xxRedirection());
}
```

**This shows the testing direction, not a guarantee that the exact snippet runs unmodified on every setup.** After logout, the session may be invalidated and reusing the old session object in MockMvc may throw an exception or require sending a fresh request with the old cookie/ID. In real projects, choose assertions suited to your MockMvc/config: verify the session is invalidated, `SecurityContext` is cleared, and use an HTTP client or fresh request to prove the old cookie/session can no longer access protected resources. **Do not treat “logout returned 302” as sufficient.**

For session timeout, use a test clock/container session management or a test environment with a short timeout. Never put long `sleep` calls in a pipeline just to wait out a default production timeout.

## 7. Cookies and Sessions: Attributes to Verify

Session-based form login has two sides: **server-side authentication state** and the **client-side session identifier**. If session protection is weak, successful login can still leave the app exposed to session hijacking.

| Control | Meaning | How to Verify |
|---|---|---|
| **HTTPS** | Protects credentials and sessions in transit | Login/session requests work only over valid HTTPS |
| **Secure cookie flag** | Cookie sent only over secure connections | Inspect `Set-Cookie` in an HTTPS environment |
| **HttpOnly** | Restricts JavaScript from reading the cookie | Check cookie flag; does not replace XSS defense |
| **SameSite** | Restricts certain cross-site cookie contexts | Check policy alignment with SSO/flows; does not replace CSRF |
| **Session fixation protection** | Prevents keeping a pre-auth session identifier that could be fixed | Compare session before/after login in test; check rotation behavior |
| **Session timeout** | Limits lifetime of inactive sessions | Test that expired sessions lose access |
| **Logout invalidation** | Ends server session and cleans related data per policy | Retry old cookie after logout |
| **Session isolation** | Clients/tenants do not accidentally share sessions | Separate cookie jars for user A/B |

Spring Boot offers cookie/session configuration properties depending on the version. Illustrative example:

```properties
server.servlet.session.timeout=30m
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

These properties must be verified against your Spring Boot/Servlet container version and HTTPS termination/proxy architecture; setting `Secure` is only part of the picture—you must verify clients actually traverse HTTPS. `SameSite` policy must also account for cross-domain logins and SSO. Do not blindly switch every app to `SameSite=Strict` if it breaks legitimate flows without equivalent accommodations.

### 7.1. Session fixation protection

**Session fixation** is when an attacker tricks a victim into using a known session identifier prior to login and then hijacks that identifier after the victim authenticates. Spring Security provides session fixation protection in session-based configurations; exact behavior depends on the Servlet container/version and policy.

When testing on staging:

1. Obtain a pre-login session via GET `/login` (if the app creates one).
2. Log in with valid credentials.
3. Verify whether the session identifier is rotated/changed according to the chosen protection mechanism.
4. Verify the post-login session is accepted by the server and the pre-login session cannot be reused in violation of policy.
5. Never print raw session IDs into shared reports; record only comparison results or non-reversible fingerprints per policy.

Not every login response includes a new `Set-Cookie` if a cookie/session already exists under a different configuration; inspect the Spring Security mechanism and runtime evidence before classifying a finding.

### 7.2. “Remember me” differs from standard session login

If remember-me is enabled, the application can automatically re-authenticate after the HTTP session expires using another cookie or token. Thus, a test showing “still accessible after session timeout” **is not necessarily a vulnerability** if remember-me is intentionally enabled. You must inspect the remember-me token policy, cookie security, revocation on logout/password change, and scope requiring re-authentication.

In this lesson's examples, **remember-me is disabled** to isolate standard session login. When applying to real projects, document any automatic re-authentication mechanisms.

## 8. Common Misconfigurations That Break Login or Scanners

### 8.1. Protected login page causing a redirect loop

Conceptually flawed example:

```java
http
    .authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated()
    )
    .formLogin(form -> form
        .loginPage("/login")
    );
```

If `GET /login` is not appropriately permitted, unauthenticated users can be redirected repeatedly to the login page itself. In real configurations, `formLogin().permitAll()` or an explicit rule for `/login` resolves this. Inspect the **redirect chain** rather than only the final status.

### 8.2. Form submits to wrong URL or field names

```html
<!-- Wrong if Spring Security expects POST /login and field username -->
<form action="/authenticate" method="post">
  <input name="email">
  <input name="password" type="password">
</form>
```

If the filter listens on `POST /login` and expects `username`/`password`, this request may route to another controller, return `404`, or be blocked by auth policy. Fix by aligning:

- `loginProcessingUrl(...)` with form `action`.
- `usernameParameter(...)` with input `name`.
- `passwordParameter(...)` with input `name`.
- HTTP method, content type, and CSRF token.

Do not assume a field named “email” is wrong; it is **valid if the filter is configured with `usernameParameter("email")`**.

### 8.3. Login endpoint outside `SecurityFilterChain`

In multi-chain applications:

```java
@Bean
@Order(1)
SecurityFilterChain apiOnly(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**")
        .formLogin(form -> form.loginPage("/login"))
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated());
    return http.build();
}
```

The snippet above is a **case requiring review**: the chain only matches `/api/**`, while the default login page/processing URL `/login` falls outside that scope. If no other matching chain provides login handling, `/login` requests will not traverse the expected authentication filter. Map out **every route → first matching chain → actual filters executed**, especially when using `@Order` and filter-provided login URLs.

### 8.4. User logs in but cannot reach the verification endpoint

Common causes:

- `/app/whoami` requires a higher role than the test user holds.
- CSRF only affects unsafe HTTP methods, while the GET endpoint redirects due to missing session.
- Client fails to send cookies due to domain/path/SameSite/Secure or using HTTP instead of HTTPS.
- Proxy rewrites path/context causing matcher mismatch.
- Session expired or another user's cookie jar overwrote it.
- Test uses cookies from a different environment/build.
- JWT/bearer flow is implemented instead of session login on a separate API.

The right verdict may be `AUTH_FLOW_BROKEN` or `INCONCLUSIVE`, not automatically “wrong password.”

### 8.5. Other security flaws even when login works

| Indicator | Why Review Is Needed |
|---|---|
| `csrf(csrf -> csrf.disable())` on web sessions | May expose CSRF surface when browsers auto-send cookies |
| `NoOpPasswordEncoder` or plaintext password storage | Passwords stored unprotected |
| Custom login controller manually comparing passwords and setting sessions without controls | Easily misses hashing, fixation protection, failure handling |
| Redirecting to a URL taken directly from the request | Can lead to open redirect if unvalidated |
| Error messages revealing account existence | Can aid user enumeration |
| Session cookie missing `Secure`/`HttpOnly` per threat model | Increases session ID exposure/read risk |
| Missing role/tenant checks after login | Authorization flaw despite successful authentication |
| Credentials or session IDs logged at DEBUG | Secret leakage through logs/CI |
| Missing lockout/rate limiting where appropriate | Increases brute-force/credential-stuffing risk |

**Do not turn every indicator into a confirmed vulnerability without context.** For instance, `csrf().disable()` on an API accepting only bearer tokens without cookies has a different threat model than cookie-based HTML forms; SAST rules should flag these as **review candidates** for verification.

## 9. Setting Up Form-Based Authentication for OWASP ZAP

ZAP must **log in successfully and know when its session is lost** so DAST requests execute with the intended privileges. A scanner reporting few alerts because it kept getting sent back to the login page is a very common testing error.

### 9.1. Components to configure

1. **Context:** constrain URLs/hosts/paths of the target app; exclude out-of-scope endpoints.
2. **Authentication method:** configure form-based (or script/browser-based if the flow requires JavaScript/MFA/SSO).
3. **Login request URL:** the actual POST endpoint, e.g., `https://staging.example.test/login`.
4. **Request body/fields:** exact `username`, `password`, and any other required fields.
5. **Users:** dedicated test accounts per role/tenant; credentials from a secret store, never putting passwords in reports.
6. **Session management:** cookie/session mechanism matching the application.
7. **Verification URL:** a stable protected endpoint like `/app/whoami` that does not require admin privileges.
8. **Logged-in indicator:** server-emitted signal present **only when authenticated**.
9. **Logged-out indicator:** signal from the login page/response when unauthenticated; avoid generic strings.
10. **CSRF handling:** ensure a fresh token is fetched from the login page and submitted when needed; depending on the ZAP version/add-on, built-in form-based auth may need scripting or a browser flow to handle dynamic CSRF.

ZAP menu names and syntax vary across versions; these steps are **configuration guidance**, not a verbatim ZAP configuration YAML.

### 9.2. Choosing discriminative logged-in/logged-out indicators

Example `GET /app/whoami` response:

```json
{
  "authenticated": true,
  "username": "qa-viewer-alpha"
}
```

In testing, the **logged-in indicator** can rely on the stable string tied to `qa-viewer-alpha` in the **protected response**. The **logged-out indicator** should rely on the distinct login response or unauthenticated verification payload. Test both with real requests using valid and expired cookies.

Poor-quality indicators:

- The word `"Login"` appearing in the navigation header of authenticated pages too.
- Final status `200` after the client follows a redirect back to the login page.
- A generic `"Welcome"` string present in the shared layout.
- Presence of the `JSESSIONID` cookie before the user even submits credentials.
- `/health` endpoint always returning `200` for anonymous callers.

**Rule:** An indicator must cleanly distinguish the two states on the same endpoint and intended identity. If the detector cannot tell them apart, the DAST job must report **AUTH_NOT_VERIFIED**, never PASS.

### 9.3. Checking session before and during the scan

A smoke test for ZAP:

```text
A. Unauthenticated:
   GET /app/whoami → login redirect / unauthorized
   No qa-viewer-alpha in protected body.

B. Login:
   GET /login → fetch form + CSRF.
   POST /login → authentication success per app.
   GET /app/whoami (same cookies) → username qa-viewer-alpha.

C. Authorization check:
   GET /admin/reports (qa-viewer-alpha) → denied.
   GET /dashboard → allowed.

D. Session loss / logout:
   GET /app/whoami (after logout/session timeout) → logged out.
   Scanner must detect this and re-authenticate via configured test mechanism.
```

If C is blocked on the admin page, **do not assume the scanner isn't logged in**, because denying a regular user on an admin page is expected behavior. Verify login via B before evaluating authorization in C.

### 9.4. Anti-CSRF and login in DAST

Some forms use hidden tokens refreshed on every GET login and bound to the session. If a scanner replays a static POST body containing an old token, authentication will fail due to CSRF. Safe ways to handle this:

- Enable anti-CSRF token handling per your ZAP version if it supports the flow.
- For dynamic tokens or JavaScript logins, use an **approved** authentication script or browser-based authentication.
- Test by GETting the form → extracting the corresponding token → POSTing with the same session cookie.
- Monitor status/redirects and the identity verification endpoint.
- Never disable CSRF on the real app just because ZAP form login isn't configured properly yet.

Especially if the app uses SSO, MFA, CAPTCHA, or complex flows, default form auth may not apply; use an appropriate login model or an organization-approved test account/scenario.

### 9.5. One user per permission context

Never share one cookie jar across roles/tenants; an admin cookie can cause the scanner to crawl with excessive privileges and miss authorization flaws affecting regular users. Create independent test identities:

| Identity | Role/Tenant | Test Scope |
|---|---|---|
| `qa-viewer-alpha` | VIEWER / Alpha | General pages, Alpha data, denied admin |
| `qa-editor-alpha` | EDITOR / Alpha | Editing permitted Alpha objects |
| `qa-viewer-beta` | VIEWER / Beta | Proving Alpha data cannot be read |
| `qa-admin-test` | Admin per test policy | Routes requiring administrative privileges |
| Anonymous | Unauthenticated | Blocked access to protected endpoints |

Each identity needs **separate credentials and separate session management**; when testing tenants, seed sample data with clear owners/tenants. BOLA/IDOR checks often require **dedicated API/integration tests**, not just the ZAP crawler.

## 10. Analyzing Login Through SAST and DAST Lenses

SAST inspects code and configuration; DAST observes HTTP behavior of a specific deployment.

| Question | Semgrep/CodeQL or Code Review | ZAP/MockMvc/API Test |
|---|---|---|
| At which URL is the form processed? | Locate `loginProcessingUrl`, `formLogin`, routes, security chains | Send request to exact URL/method, observe filters/response |
| Is CSRF disabled? | Find `csrf().disable()` and applicable chains | Test POST with/without token per session |
| Are passwords handled securely? | Audit `PasswordEncoder`/provider/store; check for plaintext/NoOp | Test valid/invalid passwords; cannot verify hashing from HTTP alone |
| Does success handler have open redirect? | Find redirects built from uncontrolled input | Test valid redirects on staging within scope |
| Did login truly succeed? | Infer provider/session flow; runtime state unknown | Call protected `whoami` with the same session |
| Is cookie/session policy enforced? | Inspect server/cookie config, logout handlers | Inspect `Set-Cookie`, HTTPS, timeout/logout |
| Can viewer reach admin? | Check `requestMatchers`/`hasRole` and method security | Test multiple identities/roles and business paths |
| Is the scanner anonymous? | Cannot determine from source alone | Logged-in indicator and authenticated smoke test |
| Were endpoints missed by scan? | Check source roots/rules; ZAP unrelated | Inspect crawled URLs/methods, auth state, skip reasons |

**No SAST findings** does not mean the login system is right; **ZAP baseline 0 alerts** does not prove login/authorization were tested. Track **scan scope**, **authentication coverage**, and **security findings** separately.

### 10.1. Example Semgrep rule to review CSRF disabling

```yaml
rules:
  - id: spring-review-csrf-disabled
    languages: [java]
    severity: WARNING
    message: "Review disabling CSRF on chains with form/session login"
    pattern: $HTTP.csrf($CSRF -> $CSRF.disable())
```

This is an **illustrative rule** whose syntax and results must be tested against your actual Semgrep version and Java codebase. The rule locates configuration patterns for **review**, not proof that every disabled CSRF site is exploitable. You must verify whether the chain applies to browser sessions, HTTP methods, and credential types. False positives must be documented with evidence rather than disabling the entire rule.

Other rules/CodeQL queries can look for:

- `NoOpPasswordEncoder` or credential comparisons bypassing standard authentication mechanisms.
- Overly broad `permitAll` around login/admin routes.
- Success handlers redirecting to client-controlled URLs.
- Credentials/tokens/sessions written to logs.
- Session cookie or logout configurations missing expected controls.
- Custom password-checking functions with flawed logic.

Depending on the tool, syntactic rules may **fail to connect overloads, beans, middleware, or framework configs**. What matters is using results as an **investigation starting point** and verifying at runtime.

### 10.2. Common false positives when assessing form login

**SAST reports “missing authentication” on GET `/login` controller:** This is an intentionally public page; allowing unauthenticated GET login is expected. What needs protection are the credential POST/CSRF, protected routes, rate limits, and sessions.

**SAST reports “CSRF disabled” on a stateless bearer API chain:** This can be a valid configuration per threat model if the chain does not accept cookies/auto-sent credentials; inspect request matchers and authentication mechanisms rather than dismissing solely by the name “API.”

**DAST reports login succeeded due to `302`:** If it redirected to `/login?error` or dropped cookies, this is a flawed success check, not proof of form login.

**DAST reports login failed due to `403`:** If the CSRF token was missing, this is a test setup error; do not conclude the password is wrong.

**DAST reports user denied on admin page:** If the test user is a viewer, that is **correct** behavior, not a login failure. Use an endpoint requiring only authentication to verify login state first.

### 10.3. False negatives and coverage gaps

- `@WithMockUser` makes authorization tests pass while real form login is broken.
- ZAP scans only the public login page due to an expired session, missing flaws on protected endpoints.
- CodeQL/Semgrep skips `SecurityConfiguration` or custom authentication handlers in a submodule.
- Scanner fails to analyze beans/proxies or authentication provider sources.
- Tests use only an admin account and miss broken object-level authorization for viewers/tenants.

When coverage or authentication is missing, record a **coverage gap** first; only after closing the scope gap should you evaluate true false negatives where a scanner ran its rules yet missed a real flaw.

## 11. Concrete Investigation Cases

### Case A — GET login works, POST always loops back to login

**Observation:** `/login` returns `200`; POST with valid credentials displays the form again.

**Possibilities:** Missing or invalid CSRF token, field names mismatch configuration, wrong fixture credentials, disabled account, authentication provider not wired, `loginProcessingUrl` mismatch, or browser not saving cookies.

**Verification:** Confirm route/chain, trace redirect chain without leaking credentials; verify GET form/token, POST with the same session, failure handler, and safe test-side logs. Do not conclude “wrong password” before confirming the request reached the provider.

### Case B — Login returns `302` but protected request is anonymous

**Observation:** POST to `/dashboard` or login POST reports redirect, yet `/app/whoami` redirects back to `/login`.

**Possibilities:** Status 302 was just HTTP→HTTPS, failed login redirect, cookie dropped due to domain/path/SameSite/Secure, wrong backend/session store, or success handler failed to persist authentication.

**Verification:** Compare `Location`, session cookie flags, cookie jar across requests, build/profile, and the whoami endpoint. With multiple backends, inspect session affinity/session store per architecture.

### Case C — MockMvc PASS, ZAP cannot log in

**Observation:** `post("/login").with(csrf())` passes in tests, while ZAP gets 403 on login.

**Possibilities:** ZAP isn't fetching dynamic CSRF tokens, sends wrong content type/field names, login URL was rewritten, wrong test token, WAF/different test account, or ZAP doesn't preserve the session between GET and POST.

**Verification:** Compare request step-by-step against a valid browser flow without exposing credentials; verify CSRF/session with matching cookies and redirect responses; use script/browser-based auth if needed.

### Case D — ZAP “logged in successfully” but sees only the login page

**Observation:** ZAP follows redirects to an HTML page returning 200 and uses `status==200` as its logged-in indicator.

**Measurement error:** Any anonymous request to a protected endpoint can redirect to the 200 HTML login page after following redirects. Switch to an indicator inside `/app/whoami` and run a negative control with an invalid cookie.

### Case E — Form login works, yet user reads another tenant's data

**Observation:** Alpha user logs in validly and reads a Beta tenant order by changing the ID.

**Conclusion:** The flaw likely lies in **object authorization**, not password authentication. Inspect Spring Security/routes, service policies, repository filters, and run multi-tenant tests. Having `authenticated()` alone does not enforce per-resource permissions.

### Case F — Logout redirects, yet old cookie still grants access

**Observation:** POST logout returns `302`, yet an old client can still use the session to view protected pages.

**How to check:** Did the test actually hit the logout filter with valid CSRF; was the session invalidated; does the cookie/client hold a remember-me token or an SSO mechanism that auto-logs back in; is it the same identity or a new session? Do not immediately conclude “logout is broken” if remember-me/SSO is intentional, though session revocation/re-authentication policies must still be sound.

## 12. Integrating Login Verification into CI/CD

A strong pipeline separates **job completion**, **login capability**, **session persistence**, and **meaningful security checks**.

```mermaid
flowchart TD
    A["PR/commit + Spring Security config"] --> B["Semgrep / CodeQL\nreview form, session, CSRF"]
    A --> C["Build + deploy isolated staging"]
    C --> D["Seed QA users, roles/tenants,\ntest secrets"]
    D --> E["Smoke GET /login\nfield names + CSRF"]
    E --> F["POST valid login\nstore cookie/session"]
    F --> G{"GET /app/whoami\nright principal?"}
    G -->|"No"| H["AUTH_NOT_VERIFIED\nblock DAST coverage"]
    G -->|"Yes"| I["Test wrong password, logout,\nadmin denied, tenant denied"]
    I --> J["ZAP authenticated scan\ncontext + indicators"]
    B --> K["Triage findings\nand coverage"]
    J --> K
    K --> L["Quality gate\nreview + regression"]
```

### 12.1. Statuses to distinguish

| Status | Meaning | Counts as Login Verified? |
|---|---|---|
| `SCAN_JOB_SUCCESS` | Tool/step finished per config | No |
| `LOGIN_FORM_REACHABLE` | GET login returned proper form/CSRF | Not yet |
| `AUTHENTICATION_VERIFIED` | Valid credentials and protected request confirmed principal | Yes, within that build/scope |
| `AUTH_NEGATIVE_TESTS_PASS` | Bad credentials/CSRF/anonymous rejected without bypass | Adds evidence |
| `DAST_AUTH_COVERAGE_VERIFIED` | Scanner maintained session and reached designated protected endpoints | Basis for that scan |
| `INCONCLUSIVE` | Missing token, wrong session, timeout, unclear redirect | No |
| `NOT_RUN` | Job skipped or could not reach the application | No |

Specifically, **do not equate `AUTHENTICATION_VERIFIED` with `AUTHORIZATION_VERIFIED`**: successful login does not prove correct permissions across all routes/tenants. Authorization verification requires an additional matrix and dedicated tests.

### 12.2. Recommended tiered execution

| Milestone | Tests to Run | Blocking Condition |
|---|---|---|
| Every PR | Semgrep/CodeQL config/rules + MockMvc positive/negative login | Form flow/CSRF/filter test fails; SAST scope missing |
| Build integration | Spring context, provider, password encoder, session lifecycle | Provider/encoder/config mismatch |
| Preview/staging deploy | End-to-end login with cookie/HTTPS, whoami endpoint | Wrong identity, session not persisted |
| Pre-release DAST | ZAP context/user and logged-in verification; protected routes | Scanner anonymous or fails to maintain session |
| Scheduled | Logout, session timeout, tenant/role isolation, SSO/MFA flows if present | Verified policy risks |

There is no need to automate hundreds of failed login attempts. Cap requests, use a modest number of negative cases, and use test accounts insulated from production lockouts.

### 12.3. Sample login test report

```yaml
service: web-portal
buildId: portal-build-427
environment: staging
authType: spring-security-form-login
login:
  pageUrl: /login
  processingUrl: /login
  formMethod: POST
  usernameField: username
  passwordField: password
  csrfRequired: true
testIdentity:
  alias: qa-viewer-alpha
  role: VIEWER
  tenant: Alpha
verification:
  protectedUrl: /app/whoami
  expectedPrincipal: qa-viewer-alpha
  loginSucceeded: true
  protectedRequestSucceeded: true
negativeTests:
  wrongPasswordRejected: true
  anonymousProtectedRequestRejected: true
  logoutRevokedSession: true
scanner:
  name: ZAP
  authenticatedSessionVerified: true
  protectedEndpointsReached: 18
  skippedEndpoints: 2
result: "PASS_WITH_RECORDED_COVERAGE"
evidence: "secure-ci-artifacts/login-check-redacted.json"
```

**This is illustrative data only**, not output from an executed CI run. In practice, record actual job telemetry with timestamps, endpoint scope, scanner errors, and skip reasons. Never write raw passwords, cookies, session IDs, CSRF tokens, or real account names into shared artifacts.

### 12.4. Stop and recovery conditions

- If the login smoke test fails: **do not continue an authenticated scan as if login succeeded**; record `AUTH_NOT_VERIFIED` and report the cause.
- If the account is locked or MFA lacks an approved test mechanism: halt those cases and mark them not run; never bypass production controls.
- If the session expires mid-scan: verify whether ZAP can safely re-authenticate; if not, mark subsequent endpoints unverified.
- If there are signs of unapproved side effects: stop the active scan, roll back fixtures, and notify the owner.
- If ZAP returns 0 findings while only hitting `/login`: **fail the coverage gate**; do not declare the application secure.

## 13. Practical Exercises

### Exercise 1 — Distinguish GET and POST login

Given:

```java
.formLogin(form -> form
    .loginPage("/signin")
    .loginProcessingUrl("/authenticate")
    .usernameParameter("email")
    .passwordParameter("passcode")
    .permitAll()
)
```

**Question:** What `action`, `method`, and input names does the form need? Does Spring Security automatically generate GET `/signin`?

**Hint:** GET `/signin` requires a matching handler/view when using a custom login page. POST must go to `/authenticate` with fields `email`/`passcode` (plus CSRF if applicable). Do not rely on defaults `/login`/`username`/`password` when custom names are configured.

### Exercise 2 — Does 302 prove success?

A test sends POST `/login` and receives:

```text
HTTP/1.1 302 Found
Location: /login?error
Set-Cookie: JSESSIONID=...; HttpOnly
```

**Question:** Can we conclude login succeeded?

**Hint:** No. `Location` points to an error; the cookie may have been issued for a session holding CSRF state or an anonymous session. You must call a protected endpoint with the cookie and verify the principal.

### Exercise 3 — ZAP cannot reach protected routes

ZAP sends `GET /app/whoami` and receives `200` with HTML `<form action="/login">...` after following redirects.

**Question:** If the logged-in indicator is simply `200`, how is the report skewed? How do you fix it?

**Hint:** The scanner may report a **false logged-in state** while actually anonymous. Choose an indicator from the genuine protected response, run positive/negative tests with valid and invalid cookies, and inspect ZAP's session/CSRF/auth setup.

### Exercise 4 — MockMvc “login” test without sending a password

A team uses:

```java
@Test
@WithMockUser(username = "qa-viewer-alpha")
void dashboardReturns200() throws Exception {
    mvc.perform(get("/dashboard"))
        .andExpect(status().isOk());
}
```

**Question:** What does this test prove and what is missing?

**Hint:** It verifies that a request with a mock principal is allowed to view `/dashboard`. It **does not** test `POST /login`, password encoding, CSRF, session persistence, or error handling. Add a real form login test plus a protected follow-up request.

### Exercise 5 — Login succeeded, wrong authorization

User Alpha logs in successfully and `GET /app/whoami` returns the right username; then `GET /api/orders/order-beta-201` returns Beta tenant data.

**Question:** Is this a login bug or an authorization bug? What tests are needed?

**Hint:** Login is verified, but unauthorized disclosure of Beta's resource is a BOLA/IDOR candidate. You need an owner/tenant matrix, seeded synthetic data, Alpha/Beta tests, and service/repository authorization checks. Do not equate safe login with a secure system.

### Exercise 6 — CSRF and cookies

A test POSTs login without a CSRF token and gets `403`; the same credentials in a browser with a CSRF token succeed.

**Question:** Should CSRF be disabled so ZAP can scan? What is the right fix?

**Hint:** Never disable web-session CSRF just because a tool lacks a token. Configure the authentication flow to GET `/login` for a fresh token, retain cookies, and POST with the token; or use controlled script/browser-based auth.

### Exercise 7 — Designing a quality gate

Define three independent checks: `valid-login`, `invalid-login`, and `protected-resource-after-login`. Add `logout-revocation`, `viewer-denied-admin`, and `ZAP-authenticated-coverage`. For each check, specify expected response, expected principal/side effect, evidence, pass/fail/inconclusive criteria, and data cleanup.

## 14. Checklist Before Marking Login Verified

- [ ] Confirm Spring Boot/Spring Security version, Servlet vs. WebFlux, build/commit, and profile.
- [ ] Identify exact GET login page and POST login processing URL.
- [ ] Form action/method, username/password fields, and content type match the filter.
- [ ] Login page is intentionally public with no redirect loop.
- [ ] Session-matched CSRF token present for session-based forms when required by policy.
- [ ] Passwords verified by appropriate provider and encoder; no plaintext storage/logging.
- [ ] Both successful login **and** wrong-password/unknown-user tests exist.
- [ ] Principal verified via a fresh request to a **protected endpoint** using the same session.
- [ ] HTTP `302`, `200`, or cookie presence not treated as standalone proof of success.
- [ ] Login success distinguished from admin/owner/tenant authorization.
- [ ] Cookies/sessions enforce HTTPS and Secure/HttpOnly/SameSite per threat model.
- [ ] Session fixation protection and logout/timeout verified per configuration.
- [ ] Cookie jars/secrets never mixed across test identities and tenants.
- [ ] `@WithMockUser` tests not treated as replacements for POST form login/provider tests.
- [ ] ZAP has accurate context, authentication method, dedicated users, and session management.
- [ ] Logged-in indicator distinguishes authenticated state from logged-out/login page, tested with positive/negative controls.
- [ ] ZAP handles anti-CSRF or browser/script flows properly without disabling app defenses.
- [ ] Scanner actually reaches required protected endpoints; skipped/coverage metrics reported.
- [ ] Semgrep/CodeQL scan security configs, custom handlers, and required source files.
- [ ] CI/CD distinguishes `SCAN_JOB_SUCCESS` from `AUTHENTICATION_VERIFIED` and `DAST_AUTH_COVERAGE_VERIFIED`.
- [ ] Tests and logs never expose credentials, cookies, session IDs, CSRF tokens, or sensitive data.
- [ ] `INCONCLUSIVE`/`NOT_RUN` cases tracked separately; never auto-promoted to PASS.

**Conclusion:** Configuring form login properly is not enough to prove login succeeded. You must understand **GET/POST routes, authentication filters, providers, CSRF, cookies/sessions, success/failure handlers**, and observe a **fresh request to a protected resource** under the right principal. This verification step is especially crucial in DAST: a scanner like ZAP can exit green while only scanning an anonymous login page. Combining positive/negative form login tests, session lifecycle checks, SAST config review, and DAST authenticated coverage in CI/CD uncovers real flaws, reduces false positives, and prevents assuming security across untested surfaces.

## References

- [Spring Security Reference — Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html) — configuring login page/processing URL and form handling.
- [Spring Security Reference — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html) — authentication filters, providers, and context.
- [Spring Security Reference — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — CSRF tokens and unsafe HTTP methods.
- [Spring Security Reference — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html) — session persistence, session fixation, and timeouts.
- [Spring Security Reference — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) — MockMvc, authentication, and authorization tests.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), and [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — contexts, form-based authentication, users, sessions, authentication verification, and automation.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — authentication/session testing and evidence-based test case design.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — static code/config review and result verification.
