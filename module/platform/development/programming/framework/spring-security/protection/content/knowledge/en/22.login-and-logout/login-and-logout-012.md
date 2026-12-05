# Testing Resubmission of Login or Logout Requests from Stale Pages

A user opens the login page in two tabs, signs in successfully in the first tab, then switches back to the second tab and clicks **Sign in** on the form opened earlier. A similar situation happens when a user has already signed out while an old logout confirmation page remains in browser history, or presses **Back** to return to a stale form. These are the exact cases that need testing in the **Login and Logout** section of `SPRING_SECURITY_HTTP_PROTECTION`.

This lesson's goal is building tests for HTTP requests originating from stale UIs: is the CSRF token still valid, what is the current session, does the endpoint perform unintended state changes, and what must the user do to recover? Testing is demonstrated for Spring Security on Servlet alongside how to adapt the mindset to Reactive, plus verification steps in real browsers.

## 1. Distinguishing Stale Pages, Stale Requests, and Resubmitted Requests

A **stale page** is HTML/DOM generated when the authentication state or CSRF token differed from the current state. Open tabs, pages restored from history, and pages restored by the browser's back/forward cache (bfcache) can all hold stale forms.

**Resubmitting a request** can happen when a user clicks a button on an old form, the browser offers to resubmit a POST on reload, or JavaScript repeats a `fetch`. These three behaviors can differ in cookies, headers, and tokens. Therefore, log the actual HTTP request rather than drawing conclusions solely from seeing an old page on screen.

Example with two tabs sharing cookies/sessions:

```mermaid
sequenceDiagram
    participant A as Tab A (stale page)
    participant B as Tab B
    participant S as Spring Security
    A->>S: GET /login
    S-->>A: Form + CSRF token T1
    B->>S: GET /login
    S-->>B: Form + valid CSRF token
    B->>S: POST /login + credentials + CSRF token
    S-->>B: Auth succeeds, rotates session ID if configured, clears old CSRF token
    A->>S: POST /login + CSRF token T1
    S-->>A: 403 Forbidden (default once T1 is invalidated)
```

In common Spring Security setups, `CsrfAuthenticationStrategy` clears the CSRF token upon successful authentication and `CsrfLogoutHandler` clears it upon logout. A new token is fetched/issued when needed on the next request. Session fixation protection may also rotate the session ID at login. These are **distinct mechanisms**: rotating the session ID does not prove stale requests are blocked, and a CSRF token is not a universal replay-prevention mechanism for every request.

A login form carrying a username, password, and a **fresh valid CSRF token** can still submit a login request again. If business rules forbid switching accounts or re-authenticating while already logged in, enforce dedicated application rules rather than relying on CSRF for that.

## 2. Defining the Behavioral Contract Before Testing

For a web app using default sessions and CSRF, establish these expectations:

1. **First valid login POST**: authenticates cleanly, typically redirecting with `302`/`303`; session handled per config.
2. **POST from a stale login form after login succeeds**: the old CSRF token is rejected, typically with `403`; the request must not re-authenticate or switch accounts.
3. **First valid logout POST**: executes logout, destroys or invalidates the session per config, clears authentication state, and redirects to the right page.
4. **POST from a stale logout form after logout**: the old session's token is rejected; no extra business side effects occur, and any newer session stays untouched.
5. **Fetching a fresh page/CSRF token**: the user can proceed legitimately per policy, e.g., reloading `/login` and signing in.

Exact status codes depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, logout config, and API/frontend contracts. `403` is typical when `CsrfFilter` blocks an unsafe request with an invalid token; apps with custom error handling may return JSON or redirect. Therefore, verify **post-request security state**, not only status codes.

Assumptions for the example below:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/error").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults())
        .build(); // CSRF enabled by default; only POST /logout executes logout
}
```

This example targets Spring Security Servlet with default form login, cookie sessions, and default `HttpSessionCsrfTokenRepository`. Declare test credentials strictly in test environments; never use real accounts. If your app uses `CookieCsrfTokenRepository`, JSON APIs, or custom login/logout pages, adapt selectors, token extraction, and endpoints while keeping the testing principles intact.

## 3. Matrix of Scenarios to Cover

| Scenario | State when page was rendered | Change before submitting | Assertion required |
| --- | --- | --- | --- |
| Two tabs both holding login form | Unauthenticated, form holds token T1 | Tab B logs in successfully | POST from Tab A with T1 is blocked; no re-auth or account switch |
| Back to login form | Authenticated | Old page re-displayed | Submitting old token fails safely; loading fresh form recovers cleanly |
| Stale login form after logout | Form opened before logout | Login and logout completed | Old token is rejected; fresh form gets a new token and works |
| Two tabs both holding logout form | Authenticated | Tab B logs out | POST logout from Tab A triggers no duplicate side effects |
| Rapid double-click on logout | Authenticated | First POST already logged out | Second POST causes no bad side effects or impact on new sessions |
| Expired session | Page opened while session was alive | Server session expired | Old form rejected or prompts refresh; expired-session token rejected |
| Different session | Page/token belongs to session S1 | Browser holds session S2 | Token S1 cannot mutate state for S2 |
| Missing or tampered token | Any | POST unsafe request | Spring Security rejects per CSRF policy; state unchanged |
| GET `/logout` | Logged in | User opens old link | GET alone does not log out when CSRF is enabled; default form config shows confirmation page |

For each row, record **cookies sent**, **server session/ID**, **CSRF token in form/header**, **HTTP method**, **response**, and **final authentication state**. That evidence separates session bugs, token bugs, and frontend behaviors.

## 4. Automated Testing with MockMvc (Servlet)

`MockMvc` can simulate sequential requests on the same session without a browser. Here you must **preserve the real token captured from the earlier request**. Passing `with(csrf())` on both requests tells Spring Security Test to inject a fresh valid token for the test request, which stops testing stale tokens. `with(csrf().useInvalidToken())` helps test generic CSRF failure handling, yet does not replace testing token lifecycles across login/logout.

Assuming the test app uses default form login, test account `alice` with password `correct-password`, default logout, and `spring-security-test`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class OldLoginLogoutFormTest {

    @Autowired
    MockMvc mvc;

    @Test
    void loginFormOpenedBeforeAuthenticationCannotReuseOldCsrfToken()
            throws Exception {
        // Tab A opens the form and holds onto the rendered token.
        MvcResult oldForm = mvc.perform(get("/login"))
            .andExpect(status().isOk())
            .andReturn();
        MockHttpSession session = sessionFrom(oldForm);
        String oldToken = csrfFrom(oldForm);

        // Tab B logs in on the same browser session.
        mvc.perform(post("/login")
                .session(session)
                .param("username", "alice")
                .param("password", "correct-password")
                .param("_csrf", oldToken))
            .andExpect(status().is3xxRedirection());

        // Tab A submits the stale form after login invalidated the old token.
        mvc.perform(post("/login")
                .session(session)
                .param("username", "alice")
                .param("password", "correct-password")
                .param("_csrf", oldToken))
            .andExpect(status().isForbidden());
    }

    @Test
    void logoutFormFromInvalidatedSessionCannotBeReplayed() throws Exception {
        MvcResult loginForm = mvc.perform(get("/login"))
            .andExpect(status().isOk())
            .andReturn();
        MockHttpSession session = sessionFrom(loginForm);

        mvc.perform(post("/login")
                .session(session)
                .param("username", "alice")
                .param("password", "correct-password")
                .param("_csrf", csrfFrom(loginForm)))
            .andExpect(status().is3xxRedirection());

        // GET /logout renders a confirmation page under default config.
        MvcResult oldLogoutForm = mvc.perform(get("/logout").session(session))
            .andExpect(status().isOk())
            .andReturn();
        String oldLogoutToken = csrfFrom(oldLogoutForm);

        mvc.perform(post("/logout")
                .session(session)
                .param("_csrf", oldLogoutToken))
            .andExpect(status().is3xxRedirection());

        // After logout, the server invalidated the old session. Simulate
        // the browser resending the stale tab's token in a new session.
        mvc.perform(post("/logout")
                .session(new MockHttpSession())
                .param("_csrf", oldLogoutToken))
            .andExpect(status().isForbidden());
    }

    private static MockHttpSession sessionFrom(MvcResult result) {
        MockHttpSession session =
            (MockHttpSession) result.getRequest().getSession(false);
        assertThat(session).isNotNull();
        return session;
    }

    private static String csrfFrom(MvcResult result) {
        CsrfToken token = (CsrfToken) result.getRequest()
            .getAttribute(CsrfToken.class.getName());
        assertThat(token).isNotNull();
        // With XorCsrfTokenRequestAttributeHandler, the returned value may
        // be the masked value for HTML forms. Submit that exact value.
        return token.getToken();
    }
}
```

**Reading the results:** If the first login does not redirect, check the test account, login processing URL, `usernameParameter`/`passwordParameter`, and filter chain config first. If both requests succeed, check whether CSRF was disabled, `CsrfAuthenticationStrategy` changed, or a fresh token was accidentally re-issued on the second submit. For logout, passing `new MockHttpSession()` is deliberate: the old `MockHttpSession` is already invalidated, so you must not pass an invalidated object as if it were still live.

In real test suites, add assertions for **current authenticated user**, **session invalidation**, **logout audit count**, and **side effects** like refresh-token revocation or published events. A lone `403` does not prove every business invariant. If your app uses a different `SecurityContextRepository` or token-based logout, assert against that actual state store.

### Testing Missing and Invalid Tokens Separately

Add two baseline tests to isolate root causes:

```java
// No CSRF token supplied for POST /logout.
mvc.perform(post("/logout").session(session))
    .andExpect(status().isForbidden());

// Wrong token regardless of whether the page is stale.
mvc.perform(post("/logout").session(session)
        .param("_csrf", "tampered-token"))
    .andExpect(status().isForbidden());
```

These are **two standalone checks** within a valid active session; never substitute them for the state-transition tests above. If the app customizes the parameter/header name, submit using the configured name.

## 5. Real Browser Testing: Tabs, Back, BFCache, and Duplicate Submits

`MockMvc` cannot fully replicate browser history, DOM retention, or cross-tab cookie sharing. In Chrome/Firefox/Safari, run these manual/E2E scenarios while watching Network in DevTools:

1. Open two tabs on `/login`, leaving Tab A untouched. Sign in successfully in Tab B; switch to Tab A, fill credentials, and submit. Record POST, `_csrf` value, session cookie, status, and error UI. Confirm Tab A neither switched accounts nor corrupted the active session.
2. While signed in, open the `/logout` confirmation page (or custom logout page) in two tabs. Log out in Tab B, then submit the logout form in Tab A. Check responses, logs, and audits to confirm logout effects ran only once.
3. Press **Back** after login or logout; repeat with reloads and Forward/Back navigation. Test both HTTP-cache restores and bfcache DOM restores. Watch actual network requests, since merely seeing an old form does not prove a POST was sent.
4. Test double-clicking submit, rapid Enter presses, concurrent submissions, and slow networks. Disabling the button in UI after first click improves UX, yet only the server decides how far a second request gets.
5. Let the session expire, then submit a stale form; or log out in another tab and sign back into a new session, confirming an old tab cannot alter the new session with a stale token.

Manual tests should capture Network screenshots or HAR files scrubbed of cookies, tokens, passwords, and sensitive data before sharing. In automated E2E tests, open two `Page` instances inside the **same `BrowserContext`** to simulate cookie-sharing tabs; use separate contexts to test session isolation. Never treat two independent contexts as two tabs of the same user.

### Cache Headers Are Not the Only Mechanism

Spring Security normally adds cache-control headers (`Cache-Control`, `Pragma`, `Expires`) on sensitive responses. Never rely solely on headers assuming Back will never show an old form: history and bfcache behavior varies across browsers and versions. What must hold is that **the server rejects stale tokens/sessions**, while the UI guides users to refresh or re-authenticate upon `403` or session timeout.

When apps use POST-Redirect-GET (PRG) after success, reloading the target page avoids resubmitting the successful POST. PRG improves single-tab reload UX without stopping another tab from submitting a stale form.

## 6. For SPAs, APIs, and Spring Security Reactive

In SPAs, requests typically carry CSRF tokens in headers (`X-CSRF-TOKEN` or `X-XSRF-TOKEN` depending on repository) rather than hidden fields. A client tab can retain a token in memory even after the session/cookie changed. After login/logout, the frontend needs a way to fetch a fresh valid token, sync auth state across tabs if needed, and handle expired-token responses cleanly.

In Spring Security WebFlux, use `WebTestClient` to preserve session cookies across sequential requests and capture the token **actually issued by the server**. You can use `SecurityMockServerConfigurers.csrf()` for functional endpoint tests with valid tokens; however, like `MockMvc`, that **does not prove stale-page tokens are rejected**. Testing stale tokens requires:

1. GET the page or CSRF-token endpoint and store the pre-login/logout token along with its session cookie.
2. Send a valid login/logout request, tracking how the cookie/session changes or terminates.
3. Resend **that exact old token** in the header/field along with whichever cookie the browser sends at that moment.
4. Assert `403` (or your defined error contract), then verify authentication state and side effects.

If the app uses JWTs or purely stateless APIs, redefine expectations around the actual authentication mechanism. CSRF specifically protects browser-auto-attached credentials such as session cookies; replay defense on token-based APIs may rely on nonces, expirations, idempotency keys, or business state checks. Never mechanically copy session-based form-login CSRF rotation assumptions onto every API.

## 7. Troubleshooting Unexpected Results

| Symptom | Possible causes | How to verify |
| --- | --- | --- |
| Stale request still returns `302`/logs in | CSRF disabled, matcher skips `/login`, test supplied fresh token instead of old token, or tokens do not rotate | Inspect `SecurityFilterChain`, request method/path, actual token values, and post-login session |
| `GET` logout still mutates state | Logout matcher permits GET or CSRF is disabled | Check `logoutRequestMatcher`, `logoutUrl`, and CSRF config; require POST for mutations |
| First valid POST returns `403` | Token omitted, wrong field/header name, cookie session mismatch, or masking/handler mismatch | Compare GET response token vs submitted value; check cookies and CSRF filter exceptions |
| SPA repeatedly gets `403` after login | Client kept old token after auth cleared it | Fetch fresh token per app flow before new requests; never loop failed calls infinitely |
| Old form stays visible after logout | Old tab, history, or bfcache holds DOM | Inspect network and confirm server rejects actions; add UI messaging/refresh per policy |
| Double-click creates two audit events | Side-effect handler lacks idempotency or concurrency guards | Check transactions, event handlers, session revocation, and actual event counts |
| Tests pass flakily | Parallel runs sharing state, mock sessions diverging from browsers, or timing-sensitive tests | Isolate sessions/test data; enforce deterministic ordering with barriers/responses |

For deep investigation, inspect `org.springframework.security.web.csrf` logs, the active filter chain, and exceptions like `InvalidCsrfTokenException` or `MissingCsrfTokenException` (at environment-appropriate log levels). Never write raw CSRF tokens, session cookies, or passwords to production logs. A `403` alone does not prove CSRF caused it; an `AccessDeniedHandler` can also return `403` for authorization failures.

## 8. Completion Criteria for the Test Suite

A trustworthy test suite answers four questions: **are stale-page requests rejected per policy; what is the post-request authentication/session state; did any side effects occur a second time; and can the user recover cleanly by fetching a new page/token?**

At minimum, include one login test from a stale tab, one logout test against an already-invalidated session, tests for missing/tampered CSRF tokens, and one real-browser E2E pass covering two tabs + Back. Record the exact Spring Security configuration and token repository type alongside test results, since stale-token behavior is meaningful only for the exact tested configuration.
