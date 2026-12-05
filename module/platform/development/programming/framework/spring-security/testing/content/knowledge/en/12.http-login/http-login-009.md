# Remember-Me and the Scope Requiring Real Cookie Testing

## 1. Scenario and Objectives

An application has a username/password login screen with a **Remember me** checkbox. A user logs in, closes the browser or lets the HTTP session expire, and later reopens a page that requires authentication. The application can recognize the user from the previously issued remember-me cookie. This feature introduces a separate authentication flow, so tests that only call `@WithMockUser` or `with(user(...))` will miss the most important part.

After this lesson, learners will be able to:

1. Distinguish a session cookie, a remember-me cookie, and an authentication attached directly to a test request.
2. Use **MockMvc and spring-security-test** to perform a real form login through the filter chain, capture the cookie from the response, and send that exact cookie in a new request.
3. Verify cookie issuance conditions, HTTP attributes, authentication restoration, authorization for remember-me, and rejection of invalid cookies.
4. Determine which cases MockMvc can verify and which cases require a real HTTP client or browser.
5. Design a test suite for both signature-based remember-me and persistent-token remember-me.

The primary scope of the examples is **Spring Security on the Servlet stack** with `SecurityFilterChain`, `formLogin`, `RememberMeAuthenticationFilter`, and `MockMvc`. Security on WebFlux/Reactive has different filters and APIs; do not apply this Servlet configuration verbatim to `SecurityWebFilterChain`.

## 2. How Does Remember-Me Actually Work?

Remember-me is not a way to extend `JSESSIONID`. It is a mechanism allowing the server to re-authenticate a user from a long-lived cookie when a new request arrives without a valid login session.

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Spring Security filters
    participant R as RememberMeServices
    participant P as User/token store
    U->>F: POST /login + username/password + remember-me
    F->>R: Interactive login succeeded
    R-->>U: Set-Cookie: remember-me=...; Max-Age=...
    Note over U: Old login session is gone
    U->>F: GET /me with Cookie: remember-me=...
    F->>R: Check cookie because no Authentication yet
    R->>P: Load UserDetails or verify persistent token
    P-->>R: Valid data
    R-->>F: RememberMeAuthenticationToken
    F-->>U: Page accessible per policy
```

For Servlet, the two common strategies are:

| Strategy | Cookie Data | Server-Side Verification | Testing Implications |
| --- | --- | --- | --- |
| `TokenBasedRememberMeServices` | User info, expiration, and signature using a secret key | Verifies signature, expiration, and current `UserDetails` | Changing password/key can invalidate old cookies; deleting the cookie in the browser alone does not revoke a copied cookie |
| `PersistentTokenBasedRememberMeServices` | `series` and a random token | Matches against `PersistentTokenRepository`; typically rotates token after each use | Must test the token store, token rotation, logout/revocation, and replay of an old token |

Both standard implementations require `UserDetailsService` to reload the user when restoring authentication. If a system uses only JWT/OAuth2 or an authentication provider not backed by `UserDetailsService`, an appropriate service must be configured; turning on `rememberMe()` mechanically is not enough to guarantee this flow works.

**Key security distinction:** Remember-me authentication typically creates a `RememberMeAuthenticationToken`. Under `authenticated()`, this request counts as authenticated; under `fullyAuthenticated()`, it does not carry the same trust level as an interactive login. This difference must be tested against real endpoints.

## 3. Which Cookie Should You Watch?

Do not merely check that the response contains *a* cookie. An application may issue `JSESSIONID`, a CSRF cookie, custom cookies, and a remember-me cookie at the same time.

| Signal | Meaning | How to Verify |
| --- | --- | --- |
| Name, e.g. `remember-me` | Must match the name configured on `RememberMeServices` | Locate the exact cookie in the response; do not confuse it with `JSESSIONID` |
| Non-empty value | Token has been issued | Assert presence; avoid printing real tokens to logs |
| `Max-Age` or `Expires` | Browser-side cookie retention policy | Compare against expected policy; do not treat this as proof the server will reject an expired token |
| `HttpOnly` | Browser JavaScript cannot read the cookie directly | Inspect `Set-Cookie` and verify in a real HTTP environment |
| `Secure` | Browser sends only over secure connections per cookie rules | Test over HTTPS or trusted proxy configuration |
| `SameSite` | Restricts sending cookies in certain cross-site contexts | Check header; verify real behavior in a browser |
| `Path`, `Domain` | Restricts URLs/hosts receiving the cookie | Check expected scope; test wrong path or host requests when needed |

A cookie with `HttpOnly` and `Secure` can still be abused if the token is stolen by other means. `SameSite` does not replace CSRF protection. Cookie attributes are determined by the application, framework version, and Servlet/container layer configuration; **only assert a specific value when the application's policy requires it**.

## 4. Setting Up a Sample Servlet Application

The code examples below use the dependency and import layout of **Spring Boot 3.x / Spring Security 6.x**, with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`. In a Gradle project:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

**If using Spring Boot 4.x:** add the test dependency `org.springframework.boot:spring-boot-starter-webmvc-test` and change the `AutoConfigureMockMvc` import to `org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc`. Spring Boot 4 split out the MVC test package; Boot 3 import examples will not compile directly on Boot 4. The cookie testing concepts and Spring Security APIs below still correspond directly.

Set intentional access policies: `/me` accepts any valid Authentication; `/step-up` requires an interactively logged-in user. The username, password, and key below are **solely for illustrative test environments**.

```java
@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain security(
            HttpSecurity http, UserDetailsService users) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/step-up").fullyAuthenticated()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .rememberMe(remember -> remember
                .userDetailsService(users)
                .key("example-test-key-not-for-production")
                .rememberMeParameter("remember-me")
                .tokenValiditySeconds(7 * 24 * 60 * 60));
        return http.build();
    }

    @Bean
    UserDetailsService users() {
        UserDetails alice = User.withUsername("alice")
            .password("{noop}secret") // Only for test examples.
            .roles("USER")
            .build();
        return new InMemoryUserDetailsManager(alice);
    }
}

@RestController
class SessionProbeController {
    @GetMapping("/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/step-up")
    String stepUp() {
        return "sensitive action permitted";
    }
}
```

The corresponding imports belong to `org.springframework.security.config.annotation.web.builders.HttpSecurity`, `org.springframework.security.web.SecurityFilterChain`, `org.springframework.security.core.userdetails.*`, `org.springframework.security.provisioning.InMemoryUserDetailsManager`, `org.springframework.context.annotation.*`, `org.springframework.security.config.Customizer`, and `org.springframework.web.bind.annotation.*`.

This sample uses signature-based remember-me. In a real product, the key must be a protected stable secret, passwords must be properly encoded, and cookie settings must match the HTTPS environment. Setting `alwaysRemember(true)` changes expectations when the user leaves Remember me unchecked; this example keeps the default **remember only when requested**.

## 5. Testing with MockMvc: Issue Cookie Then Reuse It

At this layer, use `@SpringBootTest` and `@AutoConfigureMockMvc` (or build `MockMvc` from `WebApplicationContext` and `apply(springSecurity())`) so requests pass through the Spring Security filter chain. Calling the controller directly or attaching `@WithMockUser` skips the form login process that issues the cookie.

The example below assumes the beans from section 4 exist in the context:

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.security.authentication.RememberMeAuthenticationToken;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class RememberMeCookieTest {

    @Autowired
    MockMvc mvc;

    private MvcResult login(boolean remember) throws Exception {
        MockHttpServletRequestBuilder request = post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "secret");

        if (remember) {
            request.param("remember-me", "true");
        }
        return mvc.perform(request)
            .andExpect(status().is3xxRedirection())
            .andReturn();
    }

    @Test
    void checkedRememberMeIssuesCookie() throws Exception {
        MvcResult loginResult = login(true);
        Cookie cookie = loginResult.getResponse().getCookie("remember-me");

        assertThat(cookie).isNotNull();
        assertThat(cookie.getValue()).isNotBlank();
        assertThat(cookie.getMaxAge()).isPositive();
        assertThat(cookie.isHttpOnly()).isTrue();
    }

    @Test
    void uncheckedRememberMeDoesNotIssueCookie() throws Exception {
        MvcResult loginResult = login(false);
        assertThat(loginResult.getResponse().getCookie("remember-me"))
            .isNull();
    }

    @Test
    void actualCookieRestoresIdentityWithoutOldSession() throws Exception {
        Cookie remember = login(true).getResponse().getCookie("remember-me");
        assertThat(remember).isNotNull();

        // Do not carry the login MockHttpSession over to the new request.
        mvc.perform(get("/me").cookie(remember))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"))
            .andExpect(authenticated().withAuthentication(authentication ->
                assertThat(authentication)
                    .isInstanceOf(RememberMeAuthenticationToken.class)));
    }

    @Test
    void rememberMeDoesNotPassFullyAuthenticatedRule() throws Exception {
        Cookie remember = login(true).getResponse().getCookie("remember-me");
        assertThat(remember).isNotNull();

        mvc.perform(get("/step-up").cookie(remember))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void interactiveLoginSessionPassesFullyAuthenticatedRule()
            throws Exception {
        MvcResult loginResult = login(true);
        MockHttpSession session =
            (MockHttpSession) loginResult.getRequest().getSession(false);
        assertThat(session).isNotNull();

        mvc.perform(get("/step-up").session(session))
            .andExpect(status().isOk());
    }

    @Test
    void invalidCookieCannotRestoreIdentity() throws Exception {
        Cookie forged = new Cookie("remember-me", "not-a-valid-token");

        mvc.perform(get("/me").cookie(forged))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void logoutClearsRememberMeCookieInBrowserResponse()
            throws Exception {
        MvcResult loginResult = login(true);
        Cookie remember = loginResult.getResponse().getCookie("remember-me");
        MockHttpSession session =
            (MockHttpSession) loginResult.getRequest().getSession(false);
        assertThat(remember).isNotNull();
        assertThat(session).isNotNull();

        mvc.perform(post("/logout")
                .session(session)
                .cookie(remember)
                .with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andExpect(cookie().maxAge("remember-me", 0));
    }
}
```

**Why must the cookie be taken from the response?** If you manually create `new Cookie("remember-me", "abc")` to test the success case, you do not prove the application signed/issued a usable token. Use manually constructed cookies only to test the **rejection** case. Similarly, `@WithMockUser`, `with(user("alice"))`, or setting `SecurityContext` manually only proves an authorization decision in a mocked request; they do not exercise the Remember-me flow.

In `actualCookieRestoresIdentityWithoutOldSession`, the most important detail is **not passing the session** from the login into the GET. Passing the old session could allow the request to succeed via session authentication even if remember-me were completely broken. Asserting `RememberMeAuthenticationToken` catches that kind of testing mistake.

The tests above assume `formLogin` redirects unauthenticated users to the login page (typically HTTP 302). When an application uses a REST API entry point, denied requests may return 401 or 403 depending on configuration. Assert the **HTTP status matching the application's security policy**, without forcing every application to redirect.

## 6. Asserting Cookies at the Right HTTP Layer

`MockHttpServletResponse.getCookie(...)` is convenient for confirming the Servlet issued a cookie via `addCookie`. To inspect the attributes the browser actually receives, inspect the `Set-Cookie` headers directly:

```java
MvcResult result = mvc.perform(
        post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "secret")
            .param("remember-me", "true"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

var setCookieHeaders = result.getResponse().getHeaders("Set-Cookie");
assertThat(setCookieHeaders)
    .anySatisfy(header ->
        assertThat(header).contains("remember-me="));
```

If the system requires `SameSite=Lax` or `SameSite=Strict`, assert on **the header containing the exact remember-me cookie**, and check that the application/container actually emits that attribute. `getCookie(...)` may not fully represent extended attributes such as `SameSite`. Do not concatenate all headers and search for keywords blindly: the desired attribute might belong to a different cookie.

Mistakes to avoid:

- `Set-Cookie` is a **response header** from the server; `Cookie` is a **request header** sent back by the browser. The two headers have different formats and purposes.
- `MockMvc` does not operate a cookie jar or browser rules automatically. On the GET request, you must pass `.cookie(remember)` or set the request cookie explicitly.
- If the application reissues the remember-me cookie after a request (especially during persistent token rotation), the next request must carry **the latest value**.
- Distinguish remember-me authentication from `HttpSession` authentication: do not reuse the session when testing restoration capability.
- Do not write raw remember-me token values, `Set-Cookie` headers, or passwords into CI logs; those values can be credentials.

### Testing `Secure` and Cookie Scope

If policy requires the remember-me cookie to be sent only over HTTPS, simulate an HTTPS connection in MockMvc or run tests against a real HTTPS server:

```java
MvcResult result = mvc.perform(
        post("/login")
            .secure(true)
            .with(csrf())
            .param("username", "alice")
            .param("password", "secret")
            .param("remember-me", "true"))
    .andReturn();

Cookie remember = result.getResponse().getCookie("remember-me");
assertThat(remember).isNotNull();
assertThat(remember.getSecure()).isTrue();
```

This example depends on remember-me configuration reacting to the request's HTTPS state. If the application explicitly sets the `Secure` flag or runs behind a reverse proxy, compare against that exact configuration. A passing MockMvc test **does not yet prove** a browser will refuse to send the cookie over plain HTTP, or that `Path`/`Domain`/`SameSite` work properly in cross-site scenarios. Those behaviors require testing with a real client or browser.

## 7. Recommended Test Case Matrix

| Case | Stimulus | Outcome to Prove |
| --- | --- | --- |
| Login + remember-me checked | Valid form login with `remember-me=true` | Response issues a valid remember-me cookie |
| Login unchecked | Valid form login omitting remember-me parameter | No remember-me cookie issued in opt-in configuration |
| Failed login | Wrong password with remember-me | No valid remember-me credential issued |
| Valid cookie, no session | GET protected endpoint with received cookie only | Creates `RememberMeAuthenticationToken` and grants access per policy |
| Neither cookie nor session | GET protected endpoint | Redirects to login or returns 401 per entry point |
| Malformed/tampered cookie | Alter part of cookie value | Not authenticated; does not return 500 or leak token details |
| Expired cookie | Token expired per server check | Refuses authentication restoration, responds safely |
| Cookie of locked/deleted account | Change `UserDetails` state after issuance | Does not keep authenticating an invalid account |
| Endpoint requiring `authenticated()` | GET with remember-me only | Permitted if roles/authorities also satisfy rule |
| Endpoint requiring `fullyAuthenticated()` | GET with remember-me only | Prompted to re-login or denied per policy |
| Logout | Valid logout POST with CSRF | Returns client cookie deletion; if using persistent tokens, verify server-side revocation |
| Persistent token rotation | Use token once then send another request | First use issues new token; client sends latest token |
| Persistent token replay | Reuse old value after rotation | Rejected via token mismatch detection and handling policy |
| Cookie flags | Login over HTTPS environment | `Secure`, `HttpOnly`, `SameSite`, `Path`, `Max-Age` match contract |
| Session does not mask bugs | Restoration GET carries no login session | Ensures test truly goes through remember-me |

Each row need not be an isolated test; assertions sharing a scenario can be combined. However, include **one test reusing a genuinely issued cookie and one test asserting the Authentication type**, as those are the core evidence for the remember-me flow.

## 8. Persistent Tokens Require Closer Attention

With `PersistentTokenBasedRememberMeServices`, a common repository is `JdbcTokenRepositoryImpl` and the default table has these columns:

```sql
CREATE TABLE persistent_logins (
    username  VARCHAR(64) NOT NULL,
    series    VARCHAR(64) PRIMARY KEY,
    token     VARCHAR(64) NOT NULL,
    last_used TIMESTAMP NOT NULL
);
```

To switch from signature-based tokens to persistent tokens, the application must configure an appropriate `PersistentTokenRepository` (e.g., with a test datasource) and wire it into remember-me services. Because this component is stateful, testing HTTP responses alone is insufficient. With a test database, verify the full lifecycle:

1. Form login with remember-me creates the corresponding token record.
2. Accessing with the cookie and no session restores the user and updates the token according to the rotation policy.
3. The cookie from **the new response** must be passed in the subsequent request; the old cookie may be treated as a replay.
4. Logout performed in a context with the appropriate `Authentication` must revoke the user's token via the integrated mechanism.
5. A deleted or locked account, or a token no longer in the store, cannot continue accessing resources.

A valuable test is saving `oldCookie`, issuing a GET with `oldCookie` to receive `rotatedCookie`, checking the repository, and then using `rotatedCookie` for the next GET. Do not reuse the same old cookie across multiple requests and conclude "remember-me fails randomly": with persistent tokens, rotation behavior is intentional.

Do not share a token repository across tests running in parallel if they can operate on the same user or `series`. Use isolated data, proper transactions/cleanup, or separate test databases. Only assert SQL details matching a specific contract; avoid forcing every persistent token implementation to match one internal algorithm.

**Revocation limitation to understand clearly:** With signature-based remember-me implementations, normal logout may only issue an expired cookie so the browser deletes it. A previously copied old token can continue to be verified until it expires or the signing/verification factors change. Therefore, do not write tests expecting "logout immediately invalidates every copy of an old signed cookie" unless the application explicitly implements a server-side revocation mechanism.

## 9. When Do You Need a Real HTTP Client or Browser?

MockMvc runs through Spring MVC handling and security filters, but requests/responses are Servlet mocks with no real network server. It verifies authentication logic, authorization, and application-generated cookies very well; it does not fully simulate a browser cookie jar, TLS, proxies, or cross-site policies.

| Testing Layer | Suggested Tool | Can Prove | Cannot Prove |
| --- | --- | --- | --- |
| Security unit test | `@WithMockUser`, `with(user(...))` | Authorization rules by principal/role | Login, cookie issuance, remember-me restoration |
| Servlet integration | `MockMvc` + `spring-security-test` | Form login through filters; capturing and resending cookies; distinguishing remember-me/full authentication | Cookie jar, browser behavior, and real network connections |
| HTTP integration | `@SpringBootTest(webEnvironment = RANDOM_PORT)` + HTTP client with cookie store | Real server emitting `Set-Cookie`, client sending `Cookie`, real HTTP status and redirects | Certain browser policies such as `SameSite` |
| Browser E2E | Playwright/Selenium over HTTPS | Browser storing/deleting cookies, `Secure`, `SameSite`, path/domain, reload, and new session | Does not replace server-side repository/token tests |

A standard HTTP/browser scenario:

1. Start the server in an isolated test environment; fetch the login form to get a CSRF token if required by the application.
2. Submit a valid login POST with the Remember me checkbox, verifying the response includes `Set-Cookie` for remember-me.
3. Let the client store remember-me; **separately delete or drop the session cookie** to simulate the old session being gone while keeping the remember-me cookie.
4. Send a new GET request to an authentication-required endpoint; verify status and returned identity.
5. Hit a sensitive endpoint requiring full authentication; verify it is rejected or prompts re-login.
6. Log out and verify the browser deletes the cookie, while checking the server-side revocation policy.

For example, with `java.net.http.HttpClient` and `CookieManager`, learners can set up a client like this (fetching and sending the CSRF token depends on the actual form):

```java
CookieManager jar = new CookieManager();
jar.setCookiePolicy(CookiePolicy.ACCEPT_ALL);

HttpClient client = HttpClient.newBuilder()
    .cookieHandler(jar)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

// 1. GET login page, obtain CSRF token per application mechanism.
// 2. POST username/password/remember-me with CSRF token.
// 3. Check CookieStore contains remember-me.
// 4. Delete session cookie in CookieStore, keep remember-me.
// 5. GET /me using the same client to verify restored authentication.
```

When testing over HTTPS, the client must validate TLS properly. Never disable CSRF, hostname verification, or certificate validation just to make a test "green". For browser E2E, inspect cookies via browser APIs and observe network requests to confirm the browser actually sends the cookie to the expected domain/path.

## 10. Common Pitfalls and How to Diagnose Them

**Tests pass even though remember-me was turned off.** Typical causes are the second request reusing `MockHttpSession`, `@WithMockUser` being active, or hitting a public endpoint. Fix: send the GET with only the remember-me cookie, ensure the endpoint requires auth, and assert `RememberMeAuthenticationToken`.

**Tests always redirect even though the cookie was just issued.** Check the exact cookie name, whether requests pass through the Spring Security filter chain, whether `UserDetailsService` finds the user, whether the remember-me key is consistent across both requests, and whether the cookie was replaced after rotation. If multiple `SecurityFilterChain` beans exist, verify the request actually matches the chain with remember-me.

**Form login gets 403 before issuing a cookie.** Check the CSRF token on the login POST request; `with(csrf())` from `spring-security-test` is used for MockMvc. Do not disable CSRF across the entire application just to avoid configuring tests.

**Wrong `Secure` assertion when behind a proxy.** Servlet's `request.isSecure()` may not reflect client-side HTTPS if forwarded headers/proxy settings are misconfigured. Test infrastructure settings or explicitly configure secure cookies according to deployment policy.

**`SameSite` is missing in Java `Cookie`.** That is a `Set-Cookie` attribute, not always represented in the Servlet cookie model. Inspect the response header and run a browser E2E test if cross-site policy matters.

**Old cookie suddenly stops working with persistent tokens.** A new token may have been issued after the prior restoration; use the latest cookie and inspect the repository. Do not run concurrent requests with the same cookie if the product does not support that scenario.

**Logout "succeeds" yet a copied cookie still authenticates.** Distinguish client-side cookie deletion from server-side credential revocation. Only require immediate revocation when the strategy/token store actually supports it.

**Expiration tests relying on a long `Thread.sleep`.** This is slow and flaky. Prefer a controllable clock, intentionally short TTL configuration in tests, expired token fixtures, or testing the verification service directly as designed. Never infer that a token is expired server-side solely from `Max-Age` on the response.

## 11. Practice Exercises and Passing Criteria

**Exercise 1 — Opt-in cookie:** Create two login tests with and without `remember-me=true`. Only checking the box may issue a remember-me cookie in an opt-in configuration. Logging in with a wrong password must not issue a valid cookie.

**Exercise 2 — Post-session restoration:** Use the remember-me cookie from the login response to GET `/me` in a sessionless request. Verify the username and `RememberMeAuthenticationToken` type. Then remove the cookie from the request and confirm access is no longer granted.

**Exercise 3 — Distinguishing trust levels:** Use the same cookie to access an `authenticated()` endpoint and a `fullyAuthenticated()` endpoint. Explain why the outcomes differ even though an identity is present.

**Exercise 4 — Forged token and logout:** Tamper with the cookie value and confirm the server safely rejects it; call logout with a CSRF token and verify the deletion cookie in the response. If the application uses persistent tokens, check repository state after logout.

**Exercise 5 — Real HTTP/browser:** Run the app on a test server using an HTTP client with a cookie jar or browser automation; confirm the cookie survives after the session is gone and that `Secure`/`SameSite`/`Path` are enforced per environment configuration.

A passing solution must prove **the cookie's path from `Set-Cookie` to `Cookie` in a new request**, the Authentication type after restoration, and actual authorization results. Tests using only mocked principals remain useful for authorization, but do not satisfy this lesson's remember-me objective.

## 12. References

- [Spring Security — Remember-Me Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/rememberme.html): two token models, `UserDetailsService`, and repositories.
- [Spring Security — Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): integrating the filter chain with MockMvc.
- [Spring Security — Testing Form Based Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/form-login.html): `formLogin` helper and form authentication flow.
- [Spring Security — SecurityMockMvcResultMatchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html): asserting authentication state.
- [Spring Framework — MockMvc vs End-to-End Tests](https://docs.spring.io/spring-framework/reference/testing/mockmvc/vs-end-to-end-integration-tests.html): limits of Servlet mocks versus a real HTTP server.
