# Testing Session ID Rotation and Post-Logout Data Cleanup

## 1. Why Test the Entire Login Session Lifecycle?

In a Servlet application using Spring Security, successful login establishes a new privilege boundary: transitioning from an unauthenticated user to a user authorized to access private resources. If the application keeps reusing the same session ID that a third party knew prior to login, an attacker can exploit **session fixation**. When the user logs out, another risk arises: the UI displays "logged out," yet data tied to the old session, `SecurityContext`, or a secondary authentication mechanism remains active.

The lesson **"Testing Session ID Rotation and Post-Logout Data Cleanup"** belongs to the **Servlet Testing** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module. Learners are implementing Spring Security's HTTP and browser defense layers—including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection—in both Servlet and Reactive stacks. This lesson focuses on **Servlet, `HttpSession`, `SecurityFilterChain`, `MockMvc`, and `spring-security-test`**. WebFlux's `WebSession`/`WebTestClient` follow a different testing model, so the code snippets here do not apply directly there.

After this lesson, readers will be able to:

- Prove that the session ID **rotates upon successful authentication**, while not rotating arbitrarily on every request or after a failed login.
- Verify whether session attributes are preserved or discarded under `changeSessionId`, `migrateSession`, or `newSession` strategies.
- Test that logout genuinely **invalidates the session**, clears authentication state, handles CSRF tokens, and blocks access to private resources.
- Distinguish testing with `MockHttpSession` from real HTTP testing using `JSESSIONID`, cookies, and session stores.
- Build a regression matrix covering remember-me, browser caches, client-side storage, distributed sessions, and federated logout.

## 2. Two-Transition Security Model

There are two security transitions to observe independently.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security Servlet
    participant H as HttpSession / Session store
    B->>S: GET /public with pre-login session
    S->>H: Session S0, public attributes
    B->>S: POST /login + CSRF + credentials
    S->>H: Verify login, rotate session ID S0 to S1
    S-->>B: Auth succeeds, session S1
    B->>S: GET /private with S1
    S-->>B: Authorized private data
    B->>S: POST /logout + CSRF with S1
    S->>H: Invalidate S1, clear stored SecurityContext
    S-->>B: Redirect to login page
    B->>S: GET /private with old cookie / no session
    S-->>B: Require login or reject
```

| Moment | What must hold true | What is insufficient to declare safe |
|---|---|---|
| Before login | Session S0 may exist yet is unauthenticated | Having a `JSESSIONID` cookie does not mean logged in |
| After successful login | ID S1 differs from S0, valid `SecurityContext`, proper access | Receiving only HTTP 302 from POST `/login` |
| Failed login | Does not become authenticated; no success-path ID rotation | Checking only that an invalid-password message renders |
| After logout | Session S1 is invalidated, auth cleared, private requests blocked | Seeing only a redirect to `/login?logout` |
| After clicking Back | Private data cannot be fetched from the server with the old session | A cached page briefly appearing from browser memory does not prove the session is still valid |

**Session fixation** is attempting to force a victim to authenticate under a session identifier already known or controlled by an attacker. Rotating the ID upon successful authentication severs the link between the pre-login ID and the authenticated session. **Logout** terminates the active session: by default Spring Security invalidates the session rather than "rotating the ID one more time."

Changing the ID **does not automatically wipe all data in the session**. Invalidating the session **does not automatically revoke every token, cache, or browser-side store**. Understand the storage scope of each data type before writing assertions.

## 3. Understanding Session Fixation Strategies Properly

Spring Security Servlet supports these commonly used strategies:

| Strategy | On successful authentication | Effect on pre-login attributes |
|---|---|---|
| `changeSessionId()` | Calls `HttpServletRequest.changeSessionId()` on Servlet 3.1+; keeps existing session object and rotates ID | Existing attributes in that session remain unless explicitly cleared by code |
| `migrateSession()` | Creates a new session and copies attributes from the old session | Old attributes are migrated to the new session |
| `newSession()` | Creates a clean session while preserving essential Spring Security attributes | Old application attributes are generally not copied |
| `none()` | Performs no active session fixation protection | **Should not be used** when authenticating via HTTP sessions |

On Servlet 3.1+, the default strategy is `changeSessionId`. When session fixation protection fires, Spring Security may publish `SessionFixationProtectionEvent`; with `changeSessionId`, the Servlet container also notifies `HttpSessionIdListener`. If the application observes both events, avoid double-counting a single rotation.

Consider a pre-login shopping cart: under `changeSessionId`, cart attributes generally stay because the session object is preserved. That may be desired business behavior. Still, never keep sensitive attributes belonging to a previous user, consumed verification codes, or custom authorization flags across identities; those data need their own lifecycle.

### Spring Security 6+ Characteristics

With Spring Security-provided login mechanisms such as form login, the authentication component typically invokes `SessionAuthenticationStrategy` after authentication succeeds. Starting in Spring Security 6, `SessionManagementFilter` no longer scans every request by default to detect a fresh authentication as in older designs. If you write a **custom authentication filter/controller** that merely sets `SecurityContextHolder` manually without invoking the session strategy and saving `SecurityContext` to `SecurityContextRepository`, ID rotation and authentication persistence tests can fail. Fix the real authentication flow instead of patching the test.

**Measurement rule:** save `String oldId = session.getId()` **before** login, then compare it against `session.getId()` afterward. In `MockMvc`, `MockHttpSession` can remain the exact same Java object instance after `changeSessionId`; comparing two session object references to prove ID rotation produces false conclusions.

## 4. Sample Servlet Configuration for Testing

The examples below target a Spring Boot application with **Spring MVC, Spring Security Servlet, Spring Security Test, and Spring Boot Starter Test**. They assume a real endpoint `GET /private` requiring authentication. The in-memory user and `{noop}` password serve solely as test fixtures, never as production password configuration.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ServletSessionSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .logout(logout -> logout
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .logoutSuccessUrl("/login?logout"));
        // CSRF remains enabled by default, including for POST /logout.
        return http.build();
    }

    @Bean
    UserDetailsService testUsers() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}test-password") // FOR TEST FIXTURE ONLY
                .roles("USER")
                .build());
    }
}
```

Minimal endpoint for testing authenticated session usage:

```java
import java.security.Principal;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrivateController {

    @GetMapping("/private")
    String privateData(Principal principal) {
        return principal.getName();
    }
}
```

This configuration explicitly spells out two policies for learners to observe, even though they align with modern defaults: `changeSessionId()` on login and `invalidateHttpSession(true)`/`clearAuthentication(true)` on logout. `/login` is supplied by form-login, while `/private` must have a controller as above.

**Version boundary:** the code uses the `jakarta.servlet` namespace and Spring Security 6.x+ DSL style. If working with Spring Security 5 and older Servlet APIs, verify the corresponding documentation, imports, and default strategies before applying.

## 5. Testing Login ID Rotation with MockMvc

### 5.1. Preconditions Before Testing

Use `@SpringBootTest` + `@AutoConfigureMockMvc` to load the application's real security filter chain. Or use `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()`; if `MockMvc` does not execute `FilterChainProxy`, tests cannot prove session fixation protection.

Never use `@WithMockUser` or `with(user("alice"))` to test session ID rotation. Those utilities **simulate an already logged-in user** for a request; they do not POST to form login and do not run the authentication flow that triggers session fixation protection.

### 5.2. Successful Login Test and Preserving Safe Data

JUnit Jupiter example using the beans from section 4:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SessionIdChangeTests {

    @Autowired
    MockMvc mvc;

    @Test
    void rotatesIdAfterSuccessfulLoginAndPreservesCartDraft()
            throws Exception {
        MockHttpSession session = new MockHttpSession();
        session.setAttribute("cartDraft", "cart-42");
        String idBeforeLogin = session.getId();

        MvcResult login = mvc.perform(post("/login")
                    .session(session)
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "test-password"))
                .andExpect(status().is3xxRedirection())
                .andExpect(authenticated().withUsername("alice"))
                .andReturn();

        String idAfterLogin = session.getId();

        assertThat(idAfterLogin).isNotEqualTo(idBeforeLogin);
        assertThat(session.isInvalid()).isFalse();
        assertThat(login.getRequest().getSession(false)).isSameAs(session);
        assertThat(session.getAttribute("cartDraft")).isEqualTo("cart-42");

        mvc.perform(get("/private").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void failedLoginDoesNotRotateIdOrAuthenticate() throws Exception {
        MockHttpSession session = new MockHttpSession();
        String idBeforeLogin = session.getId();

        mvc.perform(post("/login")
                    .session(session)
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "wrong-password"))
                .andExpect(status().is3xxRedirection());

        assertThat(session.getId()).isEqualTo(idBeforeLogin);
        assertThat(session.isInvalid()).isFalse();
    }
}
```

What this proves:

- **Actual ID rotation:** `idAfterLogin != idBeforeLogin`, rather than checking only the redirect response.
- **No unintended session replacement:** with `changeSessionId`, the same `MockHttpSession` remains valid.
- **Cart preserved:** `cartDraft` survives login because the chosen strategy preserves the session.
- **SecurityContext persisted:** the subsequent request using that session passes through the private endpoint and returns the authenticated username.
- **Wrong password:** no session is elevated and no success-path ID rotation runs.

In the negative test, you can add `.andExpect(unauthenticated())` after the failed password attempt to assert authentication outcome. Avoid comparing IDs against a hardcoded literal or predicting ID formatting: IDs are generated by the container or session store.

If the policy switches to `newSession`, assertions for "same session instance" and "cartDraft preserved" must be **redesigned**: obtain the post-login session from the request, compare both IDs, verify which attributes were retained, and verify the old session cannot grant access. Never change the assertion to "always keep cartDraft" when business requirements intentionally discard pre-login attributes.

### 5.3. Why Not Verify Using Cookies in MockMvc?

`MockHttpSession` provides direct session simulation. Passing `.session(session)` attaches the session object to the request; it **does not execute full cookie-to-session lookup** like a live Servlet container listening on a network socket. Therefore:

- Reading `session.getId()` is appropriate for unit/integration tests inside MockMvc.
- Do not assume `MockMvc` emits `Set-Cookie: JSESSIONID=...` just like live Tomcat/Jetty/Undertow.
- Do not test old-ID replay merely by attaching a crafted cookie in MockMvc and expecting container session lookup.
- Run the real HTTP tests in section 8 to prove pre-login cookies cannot be reused after ID rotation.

## 6. Testing Logout: Invalidation and Lingering Data

Spring Security handles `POST /logout` by default through `LogoutFilter`. When CSRF is enabled, a valid logout request requires a CSRF token. The default handler chain performs vital steps: invalidating `HttpSession`, clearing `SecurityContext` in holder/repository, cleaning up remember-me if enabled, clearing stored CSRF tokens, and publishing logout events. Afterward, browsers are normally redirected to `/login?logout`.

To test thoroughly, separate:

1. **Session invalidated:** the old session no longer holds accessible state as before.
2. **Authentication cleared:** new requests cannot proceed as the prior user.
3. **Application data handled:** drafts, session attributes, external caches, refresh tokens, or client-side storage follow their respective contracts.
4. **UI and post-logout caching:** pre-rendered HTML must never be taken as proof that the server session remains valid.

### 6.1. Successful Logout Test Clearing Session Data

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestBuilders.logout;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SessionLogoutTests {

    @Autowired
    MockMvc mvc;

    @Test
    void logoutInvalidatesSessionAndRemovesSessionData() throws Exception {
        MockHttpSession session = signIn();
        session.setAttribute("privateDraft", "user-private-content");

        MvcResult result = mvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/login?logout"))
                .andReturn();

        // Observe server-side evidence rather than redirect alone.
        assertThat(session.isInvalid()).isTrue();
        assertThat(result.getRequest().getSession(false)).isNull();
        assertThrows(IllegalStateException.class,
                () -> session.getAttribute("privateDraft"));

        // Independent request after logout must hit authentication rules.
        mvc.perform(get("/private"))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void logoutWithoutCsrfIsRejectedAndKeepsSession() throws Exception {
        MockHttpSession session = signIn();

        mvc.perform(post("/logout").session(session))
                .andExpect(status().isForbidden());

        assertThat(session.isInvalid()).isFalse();

        mvc.perform(get("/private").session(session))
                .andExpect(status().isOk());
    }

    private MockHttpSession signIn() throws Exception {
        MockHttpSession session = new MockHttpSession();

        mvc.perform(post("/login")
                    .session(session)
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "test-password"))
                .andExpect(authenticated().withUsername("alice"));

        return session;
    }
}
```

Here `MockHttpSession.isInvalid()` confirms the session has been invalidated. After invalidation, calling `getAttribute(...)` throws `IllegalStateException` per mock Servlet behavior: concrete proof that attributes bound to the old session can no longer be read through it. A fresh private request (without prior auth state) is redirected to login.

**Limitation to understand:** `mvc.perform(get("/private"))` after logout uses a **new, cookieless** request, so it proves only that anonymous requests are blocked. To prove that **the old `JSESSIONID` cookie loses privilege** after logout, send that cookie to a real server and let the session manager look it up; see section 8.

You can replace the manual request with the `logout()` builder from `SecurityMockMvcRequestBuilders` when a test does not need a specific session reference attached—it builds the logout request with a CSRF token automatically. Here, using `post("/logout").session(session).with(csrf())` retains the exact `MockHttpSession` reference to assert invalidation.

### 6.2. Three Easily Overlooked Negative Cases

**POST logout missing CSRF token.** With CSRF enabled, this is an unsafe request that must return 403 and **must not invalidate the session**. If a test gets a 302 success without a token, check whether `csrf().disable()` or `/logout` CSRF exemption was accidentally configured.

**GET logout.** By default when CSRF is enabled, GET `/logout` renders a confirmation page instead of logging out immediately. Test GET and verify the session stays valid. If custom-designing GET logout, reassess CSRF risks; POST is generally preferred.

**Logged-out requests still carrying `remember-me`.** If the app enables remember-me, send the old remember-me cookie against a real server to confirm logout handlers cleared the cookie or revoked the token. If a custom logout endpoint bypasses Spring Security logout handlers, users may be silently re-authenticated even though `HttpSession` was invalidated.

### 6.3. Testing Which Data Must Be Cleared

| Data type | After standard logout | How to verify |
|---|---|---|
| `SecurityContext` in session | Must no longer authenticate requests | Hit protected routes via real client with old cookie; inspect repository/session |
| `HttpSession` attributes like `privateDraft` | Inaccessible via invalidated session | `MockHttpSession.isInvalid()` and verify attributes throw/disappear |
| Session-bound CSRF token | Reset/cleared by appropriate handler/repository | Old token invalid for new session; test token lifecycle |
| `JSESSIONID` in browser | Old ID maps to no authenticated session; clearing cookie is complementary | Inspect responses, cookie jar, and replay old cookie over real HTTP |
| Remember-me cookie/token | Must be cleaned per remember-me and logout config | Verify expired cookie / persisted token no longer authenticates |
| External cache or custom DB records | **Not auto-deleted** solely by `HttpSession.invalidate()` | Test custom logout handler/repository for specific data IDs |
| Out-of-session access/refresh tokens | Not globally revoked by default | Test revocation endpoint, token store, TTL, and client rules |
| SPA `localStorage`/`sessionStorage`, DOM | Not auto-cleared by server session invalidation | Browser test local-state clearing and API blocking |
| Pages in browser cache/back-forward cache | May briefly remain visible | Verify cache headers, reload, and fresh data fetch; never rely on Back button alone |

Avoid writing tests asserting "after logout **all** browser and system data disappears" without defining data scopes and deletion mechanisms. Every data store has its own contract.

## 7. Integrating Sessions with Other Defense Layers

### 7.1. CSRF and Logout

Logout changes user authentication state. Spring Security protects POST logout with CSRF when CSRF is active. `.with(csrf())` supplies a valid token to reach the logout handler; omitting it tests the rejection branch. Tests using `@WithMockUser` on a fake POST that skips `LogoutFilter` miss both CSRF checks and invalidation entirely.

### 7.2. Cookies and Session IDs

`JSESSIONID` is a credential carrying session identity. Verify the cookie is reissued properly after ID rotation on a real Servlet container, carries `Secure` over HTTPS, `HttpOnly`, appropriate `SameSite` for browser journeys, and exact `Path`/`Domain` attributes. Never log full session IDs or cookies. Behind a TLS-terminating reverse proxy, verify trusted forwarded headers so scheme/Secure flags stay accurate.

Not every app names the cookie `JSESSIONID`. Spring Session or container configs can customize cookie names; tests should inspect runtime configuration rather than hardcoding names blindly.

### 7.3. Caching, CSP, and Browser History

When a user clicks Back after logout, the browser may display prior HTML from HTTP cache or back-forward cache. That does not prove the backend still accepts the old session. For pages holding private data, verify `Cache-Control` headers—especially `no-store` where sensitive content must not be cached. Spring Security writes default cache-control headers; verify actual responses since controllers or gateways can override them.

CSP limits malicious scripts from reading page data, **never replacing logout or session invalidation**. HSTS enforces HTTPS to protect cookies against cleartext interception; CORS restricts cross-origin script reads; HTTP firewalls block malformed requests. Test each layer individually because a session ID rotation test does not prove the others work.

### 7.4. Clear-Site-Data and Cookie Deletion

If logout policy requires the browser to wipe cookies or storage, attach `HeaderWriterLogoutHandler` with `ClearSiteDataHeaderWriter`:

```java
import org.springframework.security.web.authentication.logout.HeaderWriterLogoutHandler;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter.Directive;

// Inside SecurityFilterChain configuration:
var clearCookies = new HeaderWriterLogoutHandler(
        new ClearSiteDataHeaderWriter(Directive.COOKIES));

http.logout(logout -> logout
        .addLogoutHandler(clearCookies)
        .invalidateHttpSession(true));
```

`Clear-Site-Data: "cookies"` instructs supporting browsers to clear site cookies. Do not pass `Directive.ALL` just for logout: that can wipe other caches/storage, hurting UX or offline data. Weigh scope and browser support carefully. With `deleteCookies("JSESSIONID")`, effectiveness depends on how the cookie was issued (`Path`, `Domain`) and the Servlet container; verify with a real browser.

MockMvc tests confirm only that **the response emits configured headers/cookies**. They do not prove Chrome/Firefox/Safari actually deleted cookies or `localStorage`; use browser automation or manual verification for that.

### 7.5. Distributed Data and Multiple Sessions

When using `Spring Session` with Redis or another shared session store, invalidation must propagate across the store and cluster nodes. A single `MockHttpSession` test cannot substitute for hitting two instances. If a user signs in simultaneously on another device, logging out session A does not inherently log out session B; "logout all devices" requires dedicated design and testing.

With OIDC/SAML federation, "local logout" does not necessarily terminate the Identity Provider session. Test front-channel/back-channel logout per the deployed protocol rather than equating a redirect to `/login` with full IdP session termination.

## 8. Real HTTP Testing: Ensuring Old IDs Cannot Be Reused

`MockMvc` verifies `MockHttpSession` ID rotation and invalidation, yet end-to-end security testing must traverse a real Servlet container, session manager, and real cookies. Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a stateful cookie-jar HTTP client or Playwright/Selenium driving a browser.

Example observable flow (routes and responses vary by app):

```text
Step 1: GET /public
        Server issues JSESSIONID=S0 (if request initializes a session)

Step 2: POST /login, Cookie: JSESSIONID=S0,
        with valid username/password and CSRF token
        Server authenticates, rotates session ID to S1
        S1 != S0

Step 3: GET /private, Cookie: JSESSIONID=S1
        -> allowed (200 for sample endpoint)

Step 4: GET /private, intentionally replaying JSESSIONID=S0
        -> no longer recognized as an authenticated session

Step 5: POST /logout, Cookie: JSESSIONID=S1,
        with valid CSRF token
        -> logout succeeds, session S1 is invalidated

Step 6: GET /private, intentionally replaying JSESSIONID=S1
        -> no longer recognized as an authenticated session
```

**How to evaluate:** confirm the server distinguishes S0 and S1, verify the new cookie, ensure no session ID leaks in URLs, and confirm replaying old IDs never returns private content. Do not rely on one fixed status code: form-login apps typically return 302 to `/login` for anonymous requests, APIs return 401, and custom rules may return 403. When redirects occur, follow redirect chains to ensure protected resources are never reached inadvertently.

To obtain a stable S0, the pre-login request must **actually create a session** (for example, a cart endpoint or session-backed CSRF token). If the initial request reads static content without creating a session, you cannot test session fixation against a nonexistent ID.

**Common test trap:** an HTTP client that auto-follows redirects and auto-updates its cookie jar can overwrite S0/S1 traces. Capture every step's raw response and `Set-Cookie`, using separate cookie jars when replaying saved S0 and S1. Never expose real session IDs in CI logs; compare hashes or mask values when inspecting output.

## 9. Session and Logout Regression Matrix

| Test | Initial state | Action | Outcome to prove |
|---|---|---|---|
| Session ID rotation | Anonymous S0 exists | Valid login | S1 differs from S0, authenticated |
| No rotation on bad password | Anonymous S0 exists | Invalid login | Unauthenticated; no success-path rotation |
| Safe state preserved | `cartDraft` in S0 | Login with `changeSessionId` | State remains in S1 |
| Policy-cleared state | Non-migrated attribute exists | Login with `newSession`/custom cleanup | Attribute is removed |
| Private route after login | Authenticated S1 | GET `/private` | Access matches principal/role |
| Valid logout | S1, valid CSRF token | POST `/logout` | Session invalid, `SecurityContext` unusable |
| Logout missing CSRF | S1 | POST `/logout` without token | 403, session stays active |
| GET logout | S1 | GET `/logout` | Confirmation only; does not log out under default CSRF config |
| Replay pre-login ID | S0 already rotated to S1 | Private GET with S0 | Unauthenticated |
| Replay post-logout ID | S1 already invalidated | Private GET with S1 | Unauthenticated |
| Remember-me after logout | Remember-me cookie present | Logout then replay old cookie | No silent re-auth if logout handled properly |
| Browser Back | Logged out | Back/reload sensitive page | Protected APIs reject; caching follows policy |
| Distributed session store | S1 persisted across nodes | Logout on node A, call node B | Session cannot be resurrected |
| Switching session strategy | `changeSessionId` → `newSession` | Run regression suite | Attribute keep/drop matches contract |
| Multi-device logout | Two independent sessions | Logout A | B obeys policy (retained or terminated if logout-all) |

Not every cell requires a duplicate test. Match the test level appropriately: `MockMvc` for session strategy/logout handlers, HTTP integration for cookies/session stores, browser E2E for caching and local storage, and IdP contract tests for federated logout.

## 10. Troubleshooting Errors and Fixes

| Symptom | Common cause | Resolution path |
|---|---|---|
| Login 302 yet ID unchanged | Request created no session; auth filter skipped; fixation disabled or custom auth bypassed strategy | Create S0 before login, check `SessionAuthenticationStrategy`, stop faking auth with `@WithMockUser` |
| Login test returns 403 | Missing CSRF token; wrong filter chain | Add `.with(csrf())`, check `FilterChainProxy` and matchers |
| Login test returns 401 or bad password | User/password fixture mismatch, wrong encoder | Verify `UserDetailsService`, `PasswordEncoder`, and POST params |
| Cannot access `/private` after login | `SecurityContext` not saved; test used wrong session; wrong role | Reuse post-login session, inspect `SecurityContextRepository` |
| ID rotated yet cart vanished | `newSession` enabled or custom cleanup wiped attribute | Review session fixation policy and attribute lifecycle |
| Logout 302 yet session still valid | `LogoutFilter` skipped; custom controller only redirected; `invalidateHttpSession(false)` | Use proper logout DSL/handlers; assert `session.isInvalid()` |
| Logout succeeds without CSRF | CSRF disabled/ignored on logout or GET logout used | Restore POST CSRF protection and check matchers |
| User auto-logs back in after logout | Remember-me, IdP SSO, or refresh token still active | Inspect logout handlers and IdP/token policies |
| `JSESSIONID` cookie still visible | Server invalidation doesn't auto-wipe browser cookie; Path/Domain mismatch | Test in browser, configure cookie deletion or `Clear-Site-Data` |
| Information still seen on Back | Browser cache/bfcache/SPA retains DOM while API blocks | Test fresh API calls, verify `Cache-Control`, clear UI/local state |
| Session B on another node survives | Logout affected only local store or failed replication | Inspect Spring Session, cache, and load balancer |
| Replaying old cookie in MockMvc still "passes" | MockMvc does not fully emulate container cookie-to-session lookup | Switch to real Servlet container HTTP integration tests |

## 11. Practice Lab

An e-commerce app has a pre-login cart, a `/private` area with personal data, and a "Log out" button. Requirements:

1. Create `MockHttpSession` S0 with attribute `cartDraft`; log in via POST `/login` with CSRF. Assert S1 differs from S0, the cart persists, and GET `/private` with S1 returns the expected user.
2. Test login with an invalid password; verify no privilege escalation and no success-path ID rotation.
3. Log out via POST `/logout` with CSRF. Assert the session is invalidated and attributes of the old session can no longer be accessed.
4. Send POST logout without CSRF and GET logout; verify neither terminates the session under default config.
5. Run real HTTP tests using separate cookie jars for S0 and S1; replay old IDs after login and after logout to confirm `/private` remains inaccessible.
6. Add a sensitive item outside `HttpSession` (such as a DB/cache token). Only when a business policy and logout handler clean up that item, write a test proving revocation.
7. Verify `Cache-Control` on private pages and, if using an SPA, verify Back button behavior, local storage cleanup, and fresh data loading after logout.

**Completion criteria:** tests catch regressions when `sessionFixation` is disabled, when `invalidateHttpSession(true)` changes to `false`, when CSRF is stripped from logout, and when an old-session request can still access private resources.

## 12. References

- [Spring Security Reference — Session Management and Session Fixation Protection](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html).
- [Spring Security Reference — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html).
- [Spring Security Reference — MockMvc Security Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html).
- [Spring Security Reference — MockMvc Authentication Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html).
- [Spring Security Javadoc — MockMvc FormLogin/Logout Request Builders](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestBuilders.html).
- [Spring Framework Javadoc — MockHttpSession](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/mock/web/MockHttpSession.html).

## Conclusion

Meaningful security session testing verifies that **the session ID rotates when transitioning from anonymous to authenticated**, and that **old sessions, session-bound data, and authentication state are invalidated after logout**. `MockMvc` gives deterministic evidence over `MockHttpSession`, CSRF, and the Spring Security filter chain; real HTTP integration and browser tests complete the proof for `JSESSIONID`, old cookies, caching, and client-side state. Keeping these scopes distinct catches session fixation, broken logout, and data leakage bugs across configuration changes and Spring Security upgrades.
