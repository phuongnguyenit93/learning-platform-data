# Remember-Me: Token Issuance, Resubmission, and Invalidation

A Spring Security application lets users choose **"Remember me"** so that when the normal HTTP session expires, the browser can still send a remember-me cookie and be re-authenticated automatically. This feature directly impacts the security boundary: the cookie is **issued after a valid login**, **resubmitted on later requests**, and must be **properly invalidated** on logout, upon detecting reuse of an old token, or upon credential revocation.

This lesson belongs to the **Specialized Mechanisms** chapter of the `SPRING_SECURITY_TESTING` module. The goal is to verify real HTTP protection behavior with `spring-security-test` on Servlet, especially with `MockMvc`, `SecurityContext`, cookies, and server-side token state. We will distinguish token-based from persistent remember-me, test the flow from form login to a request in a **fresh session**, verify token rotation, attempt to **replay an old cookie**, and then test logout and revocation. At the end, we highlight the limits of `@WithMockUser`, `oauth2Login()`, `oidcLogin()`, mocked JWT, and the differences from `WebTestClient`/WebFlux.

> **Testing target:** A remember-me cookie must not be considered valid simply because the client resends the same string. Tests must prove that the mechanism issues the cookie under the right conditions, restores Authentication when the login session is gone, handles stale tokens according to policy, and blocks requests once the token is invalidated.

## 1. What Does Remember-Me Actually Do?

With form login on Servlet, the typical sequence is:

1. The user submits `POST /login` with username, password, CSRF token, and the `remember-me` option.
2. `UsernamePasswordAuthenticationFilter` authenticates successfully. Remember-me services, when properly configured, issue a cookie on the response if trigger conditions are met.
3. The login session may expire, be lost, or not be sent on a later request; the browser still holds the remember-me cookie.
4. `RememberMeAuthenticationFilter` intercepts a request lacking an existing Authentication and invokes `RememberMeServices.autoLogin(...)`. If the cookie is valid, Spring constructs a `RememberMeAuthenticationToken` and may update the stored cookie/token.
5. Authorization then decides whether the endpoint is allowed for this authentication type. `authenticated()` normally accepts remember-me authentication; `fullyAuthenticated()` requires full interactive authentication, not merely remembered.

```mermaid
sequenceDiagram
    autonumber
    actor Browser as Browser
    participant App as Spring Security Servlet
    participant Repo as PersistentTokenRepository
    Browser->>App: POST /login (username, password, remember-me=on, CSRF)
    App->>App: Verify credentials
    App->>Repo: Create series S, token T0
    App-->>Browser: 302 + Set-Cookie remember-me=C0
    Note over Browser: Old session is gone
    Browser->>App: GET /private/whoami (cookie C0, new session)
    App->>Repo: Find series S, compare T0
    App->>Repo: Rotate token to T1
    App-->>Browser: 200 + Set-Cookie C1
    Note over Browser: C0 is stale; browser uses C1
    Browser->>App: GET /private/whoami (cookie C0, new session)
    App->>Repo: Series S exists but token mismatches
    App->>Repo: Revoke user's tokens per persistent mechanism
    App-->>Browser: Unauthenticated; redirect to login
```

The diagram illustrates **persistent remember-me** with token rotation. It does not describe every remember-me implementation identically: key-signed cookies (*token-based*) have different verification and revocation behavior.

### Remember-Me Is Not Equivalent to a Full Login Session

| Request state | Typical Authentication | Meaning |
|---|---|---|
| Just logged in via form | `UsernamePasswordAuthenticationToken` | Directly authenticated with credentials. |
| Valid session from earlier login | Authentication restored from session | Current session is used; no need to auto-login via remember-me cookie. |
| Session has no Authentication, valid remember-me cookie | `RememberMeAuthenticationToken` | Recognized via remember-me cookie. |
| Cookie missing, expired, invalid, or revoked | Anonymous or unauthenticated | Protected endpoints trigger the configured entry point. |

When testing the remember-me flow, **you must use a new session or omit the old session**; if you keep the login session, HTTP 200 can come from the `SecurityContext` in that session without ever exercising the remember-me filter.

## 2. Two Common Types of Remember-Me

Spring Security Servlet provides two common mechanisms:

| Aspect | Token-based remember-me | Persistent-token remember-me |
|---|---|---|
| Typical class | `TokenBasedRememberMeServices` | `PersistentTokenBasedRememberMeServices` |
| Server-side state | No per-cookie record; relies on signature, key, user info, and expiration | Stores `series`/`token` and last-used timestamp in `PersistentTokenRepository` |
| Cookie issuance | Cookie carries signature-protected data | Cookie carries random series/token tied to a server record |
| Subsequent requests | Verifies signature, expiration, and matching user info | Looks up series, verifies token, and typically **rotates** the token |
| Detecting reuse of old token | No per-series "token already replaced" comparison | Can detect token mismatch for a series and treat as suspected token theft |
| Per-device revocation | Hard without custom state/revocation tracking | Can be built per series in a custom repository; default API supports removing tokens by user |
| Global revocation | Rotate key or invalidate user info affecting signature; design-dependent | `removeUserTokens(username)` on repository, or logout/password-change policies calling the service |

Never hardcode or decode a cookie and assume its string is a valid Authentication. In common persistent implementations, the cookie encodes two values—`series` and `token`—for transport, **not** a JWT-style algorithmically verified signature. Each value remains a bearer secret that can be copied; therefore the cookie must be protected in transit and on the user's device.

**Choose the mechanism based on requirements:** If revocation and replay detection are needed, persistent-token fits this integration lesson. If using token-based, test expiration, password/key changes, and invalid signature branches; do not expect "a valid request issues a fresh random token every time" if the mechanism does not work that way.

## 3. Spring Security Classes Involved

`RememberMeServices` coordinates login success, automatic authentication, and logout:

- `loginSuccess(request, response, authentication)`: invoked after a successful interactive authentication; if remember-me was requested or always-remember is enabled, may issue a cookie.
- `autoLogin(request, response)`: called by `RememberMeAuthenticationFilter` when `SecurityContext` has no Authentication, attempting to restore one from the cookie.
- `loginFail(request, response)`: typically clears the browser cookie when the cookie cannot be used.
- `logout(request, response, authentication)`: clears the cookie and, for persistent services, updates stored token records per implementation.

`PersistentTokenRepository` persists `PersistentRememberMeToken` records; `JdbcTokenRepositoryImpl` is the standard JDBC implementation. Do not confuse this table with the HTTP session table `SPRING_SESSION` or OAuth2 authorized-client tables: they have different lifecycles and purposes.

```mermaid
flowchart TD
    A["POST /login"] --> B["Authentication succeeded?"]
    B -- No --> C["Failure; issue no remember-me cookie"]
    B -- Yes --> D{"remember-me requested?"}
    D -- No --> E["Normal session, no remember-me cookie"]
    D -- Yes --> F["RememberMeServices.loginSuccess"]
    F --> G["Save token + Set-Cookie (persistent)"]
    H["Later request, no Authentication"] --> I["RememberMeAuthenticationFilter"]
    I --> J["RememberMeServices.autoLogin"]
    J --> K{"Cookie + server token still valid?"}
    K -- Yes --> L["RememberMeAuthenticationToken"]
    K -- No --> M["Fail/clear cookie; request remains anonymous"]
    L --> N{"Authorization rule"}
    N -- authenticated --> O["Allowed if sufficient authorities"]
    N -- fullyAuthenticated --> P["Interactive re-login required"]
```

Clearly distinguish **"remembered"** from **"authorized to access an endpoint"**. A user recognized by the remember-me filter may still lack `ROLE_ADMIN`, or fail to satisfy `fullyAuthenticated()` on a sensitive operation.

## 4. Designing the API and Policies for Testing

Suppose the application has two endpoints:

- `GET /private/whoami`: requires `authenticated()`, returns the username and Authentication class name to reveal whether remember-me actually ran.
- `GET /private/recent`: requires `fullyAuthenticated()`, rejects remember-me cookies alone, and demands a full authentication session.

### Controller to Observe the Authentication Type

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class RememberMeDemoController {

    @GetMapping("/private/whoami")
    String whoAmI(Authentication authentication) {
        return authentication.getName() + "|"
                + authentication.getClass().getSimpleName();
    }

    @GetMapping("/private/recent")
    String recent() {
        return "sensitive";
    }
}
```

### Schema for Persistent Tokens

Sample schema for `JdbcTokenRepositoryImpl`:

```sql
CREATE TABLE persistent_logins (
    username  VARCHAR(64)  NOT NULL,
    series    VARCHAR(64)  PRIMARY KEY,
    token     VARCHAR(64)  NOT NULL,
    last_used TIMESTAMP    NOT NULL
);
```

In production, manage schemas with Flyway/Liquibase and restrict DB permissions. Never enable auto-DDL table creation at startup on shared databases; in tests, create the table via migrations or once against an isolated database.

### Configuring UserDetailsService and Token Repository

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.authentication.rememberme
        .JdbcTokenRepositoryImpl;
import org.springframework.security.web.authentication.rememberme
        .PersistentTokenRepository;

@Configuration
class RememberMeDataConfig {

    @Bean
    UserDetailsService users() {
        // {noop} is only for a simple fixture; production needs a secure password encoder.
        return new InMemoryUserDetailsManager(
                User.withUsername("alice")
                        .password("{noop}correct-password")
                        .roles("USER")
                        .build());
    }

    @Bean
    PersistentTokenRepository persistentTokenRepository(
            DataSource dataSource) {
        var repository = new JdbcTokenRepositoryImpl();
        repository.setDataSource(dataSource);
        return repository;
    }
}
```

Here `JdbcTokenRepositoryImpl` does not create the table automatically; the schema must exist before first use. The `{noop}correct-password` value is purely a lesson fixture, not how real user passwords should be stored.

### PersistentTokenBasedRememberMeServices and Filter Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.RememberMeServices;
import org.springframework.security.web.authentication.rememberme
        .PersistentTokenBasedRememberMeServices;
import org.springframework.security.web.authentication.rememberme
        .PersistentTokenRepository;

@Configuration
class RememberMeSecurityConfig {

    @Bean
    RememberMeServices rememberMeServices(
            UserDetailsService users,
            PersistentTokenRepository tokens) {
        var services = new PersistentTokenBasedRememberMeServices(
                "fixture-only-key", users, tokens);
        services.setTokenValiditySeconds(14 * 24 * 60 * 60);
        services.setAlwaysRemember(false);
        return services;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            RememberMeServices rememberMeServices) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/private/recent")
                            .fullyAuthenticated()
                        .requestMatchers("/private/**")
                            .authenticated()
                        .anyRequest().permitAll())
                .formLogin(Customizer.withDefaults())
                .rememberMe(remember -> remember
                        .rememberMeServices(rememberMeServices))
                .logout(Customizer.withDefaults())
                .build();
    }
}
```

`fixture-only-key` is strictly an **example-only** value. In production, load the secret key from secure configuration and manage key rotation lifecycles. `setAlwaysRemember(false)` lets tests prove the user must select remember-me (default parameter `remember-me`) before a cookie is issued; if `alwaysRemember=true` is configured, that requirement changes.

Note the matcher order in `authorizeHttpRequests`: the specific `/private/recent` URL comes before the broader `/private/**`. Reversing them lets `authenticated()` match first, defeating the full-authentication requirement.

### Why Do Tests Need Real formLogin?

`@WithMockUser` and `.with(user("alice"))` pre-populate Authentication to test authorization; they **do not** simulate submitting valid credentials to `UsernamePasswordAuthenticationFilter`, do not trigger `RememberMeServices.loginSuccess(...)`, and do not prove a cookie will be issued.

Similarly, `.with(oauth2Login())` and `.with(oidcLogin())` only supply mocked principals without guaranteeing that an interactive OAuth2/OIDC login flow issued a remember-me cookie. For other login mechanisms, remember-me must be intentionally integrated and tested through the real success handlers/filters.

## 5. Preparing a Test Environment with a Real Token Store

To verify token rotation and revocation, you need a real `PersistentTokenRepository` storing records. The test example below uses an **isolated H2 database inside the test suite** with the real JDBC implementation because the observed operations are INSERT, SELECT, UPDATE, and DELETE on `persistent_logins`. When production runs PostgreSQL, add a Testcontainers integration test with real schemas/migrations if SQL dialect, concurrency, indexes, or transactions affect token behavior.

Minimal dependencies for the demo: `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-jdbc`, `spring-boot-starter-test`, `spring-security-test`, and `com.h2database:h2` in test scope.

Ensure a Spring Boot application scans the controller, repository, and security configuration beans from the previous sections, for example:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RememberMeDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(RememberMeDemoApplication.class, args);
    }
}
```

The test below does not mock `PersistentTokenRepository` and does not bypass `UsernamePasswordAuthenticationFilter`. It uses `MockMvc` with the **real Spring Security filter chain**, creates the schema only inside the in-memory test database, and clears tokens between test cases so they cannot interfere with one another.

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:rememberme-test;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.datasource.username=sa",
        "spring.datasource.password=",
        "spring.sql.init.mode=never"
})
@AutoConfigureMockMvc
class PersistentRememberMeTest {
    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @BeforeAll
    static void createSchema(@Autowired JdbcTemplate jdbc) {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS persistent_logins (
                username VARCHAR(64) NOT NULL,
                series VARCHAR(64) PRIMARY KEY,
                token VARCHAR(64) NOT NULL,
                last_used TIMESTAMP NOT NULL
            )
            """);
    }

    @BeforeEach
    void clearTokens() {
        jdbc.update("DELETE FROM persistent_logins");
    }

    private int storedTokensFor(String username) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM persistent_logins WHERE username = ?",
                Integer.class,
                username);
        return count == null ? 0 : count;
    }

    private MvcResult performLogin(boolean remember)
            throws Exception {
        var request = post("/login")
                .with(csrf())
                .param("username", "alice")
                .param("password", "correct-password");

        if (remember) {
            request.param("remember-me", "on");
        }

        return mvc.perform(request)
                .andExpect(status().is3xxRedirection())
                .andReturn();
    }

    private Cookie issueRememberCookie() throws Exception {
        MvcResult login = performLogin(true);
        Cookie cookie = login.getResponse()
                .getCookie("remember-me");
        assertThat(cookie).isNotNull();
        assertThat(cookie.getValue()).isNotBlank();
        assertThat(storedTokensFor("alice")).isEqualTo(1);
        return cookie;
    }

    // @Test methods in sections 6-9 are placed in this same class.
}
```

In this test configuration, every test shares the same H2 database while `@BeforeEach` cleans the token table, so these tests must run **sequentially against this database**. For parallel execution, use separate databases/schemas or dedicated data isolation; a full-table DELETE is unsafe when multiple tests share a schema concurrently.

Do not annotate the entire test class with `@WithMockUser`, because a mocked Authentication prevents requests from reflecting the real login/remember-me flow. Likewise, never attach `.with(user(...))` to requests testing remember-me: doing so keeps `RememberMeAuthenticationFilter` from decoding the cookie.

## 6. Testing Issuance: Cookie Appears Only After Qualifying Login

### 6.1. Login with Remember-Me Selected

```java
@Test
void successfulLoginWithRememberMe_issuesCookieAndStoresToken()
        throws Exception {
    MvcResult login = performLogin(true);

    Cookie cookie = login.getResponse().getCookie("remember-me");
    assertThat(cookie).isNotNull();
    assertThat(cookie.getValue()).isNotBlank();
    assertThat(cookie.getMaxAge()).isPositive();
    assertThat(storedTokensFor("alice")).isEqualTo(1);
}
```

Success here relies on **two independent pieces of evidence**: the HTTP response carries the cookie and the database holds a persistent token row. Seeing only the cookie does not prove the token table was written; seeing only the DB row does not prove the browser received the cookie.

### 6.2. Omitting Remember-Me Issues Nothing

```java
@Test
void loginWithoutRememberMe_doesNotIssuePersistentCookie()
        throws Exception {
    MvcResult login = performLogin(false);

    assertThat(login.getResponse().getCookie("remember-me"))
            .isNull();
    assertThat(storedTokensFor("alice")).isZero();
}
```

This case relies on `setAlwaysRemember(false)` and the default `remember-me` parameter name in the sample config. If the product requires "always remember" or uses a different checkbox parameter name, update the test to match the requirement rather than asserting against actual design.

### 6.3. Wrong Password Must Never Issue a Token

```java
@Test
void failedLogin_mustNotIssueRememberMeCookie()
        throws Exception {
    MvcResult response = mvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "wrong-password")
                    .param("remember-me", "on"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

    assertThat(response.getResponse().getCookie("remember-me"))
            .isNull();
    assertThat(storedTokensFor("alice")).isZero();
}
```

With default form login, failure usually redirects to `/login?error`. If the application uses a custom login failure handler, the HTTP status may differ, yet **no remember-me token must be issued when authentication fails**.

## 7. Testing Cookie Resubmission in a Fresh Session

This is the most critical test to distinguish **"login session is still active"** from **"remember-me genuinely re-authenticated"**.

```java
@Test
void validCookieInFreshSession_restoresRememberMeAuthentication()
        throws Exception {
    Cookie initial = issueRememberCookie();

    MvcResult response = mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(initial))
            .andExpect(status().isOk())
            .andExpect(content().string(
                    "alice|RememberMeAuthenticationToken"))
            .andReturn();

    Cookie rotated = response.getResponse().getCookie("remember-me");
    assertThat(rotated).isNotNull();
    assertThat(rotated.getValue()).isNotBlank();
    assertThat(rotated.getValue()).isNotEqualTo(initial.getValue());
    assertThat(storedTokensFor("alice")).isEqualTo(1);
}
```

`new MockHttpSession()` represents a **fresh session without the SecurityContext from form login**. The `initial` cookie is the sole identity proof in this request. Returning `RememberMeAuthenticationToken` confirms the system used remember-me rather than retaining `UsernamePasswordAuthenticationToken` from an old session.

`rotated` differs from `initial` because persistent implementations typically update the token after a successful auto-login while keeping the same series. Tests should not assume the **series** changes: the purpose of token rotation is to replace the series' verification token so the old cookie becomes invalid.

### Control Case: Fresh Session Without Cookie

```java
@Test
void freshSessionWithoutCookie_stillRequiresLogin()
        throws Exception {
    issueRememberCookie();

    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession()))
            .andExpect(status().is3xxRedirection());
}
```

In this example using `formLogin()`, anonymous requests to `/private/whoami` redirect to login (usually 302). For APIs using HTTP Basic or a Bearer entry point, the corresponding request may return 401. Check your active entry point policy instead of writing a blanket "no cookie = 403."

### Remember-Me Cookie Cannot Bypass `fullyAuthenticated`

```java
@Test
void rememberedUser_cannotAccessFullAuthenticationOnlyRoute()
        throws Exception {
    Cookie remembered = issueRememberCookie();

    mvc.perform(get("/private/recent")
                    .session(new MockHttpSession())
                    .cookie(remembered))
            .andExpect(status().is3xxRedirection());
}
```

In the lesson's form login setup, `fullyAuthenticated()` rejects `RememberMeAuthenticationToken`; Spring Security usually invokes the entry point to require fresh full login. If the application has a custom entry point, the outcome might be 401 instead of a redirect. **Never assume 403 across all configurations**: `ExceptionTranslationFilter` treats a remembered user as needing stronger authentication.

## 8. Token Rotation and Replaying an Old Cookie

With persistent remember-me, **an old cookie reused after a valid request already rotated the token** is a suspicious signal. Spring Security's `PersistentTokenBasedRememberMeServices` compares the cookie's token with the token stored for that series. If the series exists but the token mismatches, standard implementations treat it as potential cookie theft, delete all tokens for that username, and signal an authentication failure.

Simulation:

```java
@Test
void replayOldCookie_revokesPersistentTokens() throws Exception {
    Cookie cookie0 = issueRememberCookie();

    // Valid request, causing token T0 to rotate to T1.
    MvcResult accepted = mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(cookie0))
            .andExpect(status().isOk())
            .andReturn();

    Cookie cookie1 = accepted.getResponse()
            .getCookie("remember-me");
    assertThat(cookie1).isNotNull();
    assertThat(cookie1.getValue())
            .isNotEqualTo(cookie0.getValue());
    assertThat(storedTokensFor("alice")).isEqualTo(1);

    // Replay C0 with another session: valid series,
    // but token was replaced -> rejected.
    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(cookie0))
            .andExpect(status().is3xxRedirection());

    assertThat(storedTokensFor("alice")).isZero();

    // New cookie C1 is also invalidated because the user's tokens were revoked.
    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(cookie1))
            .andExpect(status().is3xxRedirection());
}
```

This case verifies **cookie protocol behavior + real persistent data**:

1. Valid login issues `C0` and creates one token row.
2. A request with `C0` in a new session authenticates, and a new cookie `C1` is issued.
3. Reusing `C0` in another session is rejected; the user's persistent tokens are wiped by mismatch detection.
4. Even `C1` is unusable after revocation.

**Note:** Replay detection depends on the persistent-token strategy. Do not expect "rotate token on every request, mismatch deletes all" from signature-based `TokenBasedRememberMeServices`. Moreover, a request with a **non-existent series** is not necessarily handled identically to an existing series with a wrong token; test both scenarios separately if required by security policy.

Failed replay is typically caught by `RememberMeAuthenticationFilter` as an authentication error, clearing the browser cookie and continuing as an unauthenticated request. With form login, the outcome is usually a redirect. In other setups, it may be 401. The most important assertions are not just the HTTP status, but **no valid `RememberMeAuthenticationToken`** and that server-side token records were revoked as expected.

## 9. Token Invalidation: Logout and Proactive Revocation

### 9.1. Logout from an Authenticated Login Session

With persistent remember-me, logout needs **both actions**:

- Send a response clearing the remember-me cookie in the browser.
- Delete the corresponding server-side token record. If only the browser cookie is cleared while a copy remains on another device, that copy can continue working unless the server revokes it.

Tests must genuinely call `POST /logout` with a CSRF token (under default CSRF configuration), keeping the **authenticated login session** so the logout handler receives the user's Authentication:

```java
@Test
void logoutFromAuthenticatedSession_revokesRememberMe()
        throws Exception {
    MvcResult login = performLogin(true);
    Cookie issued = login.getResponse().getCookie("remember-me");
    MockHttpSession loggedInSession = (MockHttpSession)
            login.getRequest().getSession(false);

    assertThat(issued).isNotNull();
    assertThat(loggedInSession).isNotNull();
    assertThat(storedTokensFor("alice")).isEqualTo(1);

    // Session is alive and form-authenticated.
    mvc.perform(get("/private/whoami")
                    .session(loggedInSession))
            .andExpect(status().isOk())
            .andExpect(content().string(
                    "alice|UsernamePasswordAuthenticationToken"));

    MvcResult logout = mvc.perform(post("/logout")
                    .with(csrf())
                    .session(loggedInSession)
                    .cookie(issued))
            .andExpect(status().is3xxRedirection())
            .andReturn();

    Cookie cleared = logout.getResponse().getCookie("remember-me");
    assertThat(cleared).isNotNull();
    assertThat(cleared.getMaxAge()).isZero();
    assertThat(storedTokensFor("alice")).isZero();

    // Anyone holding a copy of the old cookie can no longer log back in.
    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(issued))
            .andExpect(status().is3xxRedirection());
}
```

This example clearly proves **logout → clear cookie → delete persistent token → old cookie rejected**. It assumes `RememberMeServices` is wired into `HttpSecurity` logout as configured in section 4; if you swap out `LogoutHandler` or `RememberMeServices`, this test catches missing cleanup.

**Critical filter-ordering trap:** `LogoutFilter` in Servlet usually handles `/logout` **before** `RememberMeAuthenticationFilter`. Consequently, a logout request **carrying only a remember-me cookie without an active session/Authentication** must not be assumed to call `removeUserTokens(username)`. Persistent logout implementations may need the Authentication to know which username to delete. If your product requires "logging out with a cookie after the session expired must revoke server tokens," design a secure revocation endpoint/handler that identifies the user/series after validating the token and **write a dedicated test** for that path instead of relying on unproven default behavior.

That is also why the logout test above **retains the full authenticated session**. Never mix it with an auto-login test in a fresh session and assume both share identical lifecycles.

### 9.2. Revocation on Password Change, Account Lock, or Admin Action

If the application supports password changes, "log out of all devices," or account locking, it can explicitly invoke:

```java
@Autowired
org.springframework.security.web.authentication.rememberme
        .PersistentTokenRepository tokenRepository;

@Test
void serverSideRevocation_rejectsAlreadyIssuedCookie()
        throws Exception {
    Cookie issued = issueRememberCookie();

    tokenRepository.removeUserTokens("alice");
    assertThat(storedTokensFor("alice")).isZero();

    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(issued))
            .andExpect(status().is3xxRedirection());
}
```

This `@Autowired` field belongs to the **same test class** declared in section 5. It simulates the application calling the repository on a revocation event; another test must prove that **the actual password-change/account-lock flow calls this operation**. Calling `removeUserTokens` directly in a test alone does not prove the production use case is wired up.

Note: deleting persistent tokens blocks **future remember-me auto-logins**. It **does not automatically terminate active HTTP sessions**. If security policy requires immediately revoking all sessions, add an independent session management strategy, per-request account status checks, or session revocation mechanisms.

### 9.3. After Revocation, a New Login Can Still Issue a New Token

```java
@Test
void revokedToken_doesNotBlockLaterValidLogin()
        throws Exception {
    Cookie first = issueRememberCookie();
    tokenRepository.removeUserTokens("alice");

    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(first))
            .andExpect(status().is3xxRedirection());

    Cookie second = issueRememberCookie();
    assertThat(second.getValue())
            .isNotEqualTo(first.getValue());
    assertThat(storedTokensFor("alice")).isEqualTo(1);

    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(second))
            .andExpect(status().isOk());
}
```

This case serves as a **positive control** for revocation: the old token is blocked, yet a new valid login still receives a token as long as the account is not locked. For an account disabled by business policy, the expectation differs: no new remember-me token may be issued.

## 10. Cookie Expiration, Missing Series, and Tampered Cookies

Persistent remember-me must test more than replay. These failure cases must also **fail closed**:

| Scenario | What to observe |
|---|---|
| Missing or empty cookie | No RememberMeAuthenticationToken created; request requires login for protected endpoints. |
| Malformed cookie | Never turned into an Authentication; cookie may be cleared in the response. |
| Series missing from repository | No auto-login; protected logic is not invoked. |
| Series exists, token mismatches | Handled per persistent implementation's cookie-theft/replay policy; assert DB state after failure. |
| Expired token record | No auto-login; a cleanup job may be needed since rejection does not automatically delete the DB row. |
| Locked/deleted user or missing in `UserDetailsService` | Prevent disabled users from auto-logging in per policy; test real beans, not only mocked happy paths. |
| Cookie copied to another device | Remains a bearer credential; no default mechanism binds it strictly to one device. |

Tampered cookie example:

```java
@Test
void malformedCookie_cannotRestoreAuthentication()
        throws Exception {
    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(new Cookie("remember-me", "not-a-token")))
            .andExpect(status().is3xxRedirection());
}
```

Example testing **server-side expiration** without `Thread.sleep`:

```java
import java.sql.Timestamp;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

@Test
void expiredPersistentToken_isRejected() throws Exception {
    Cookie issued = issueRememberCookie();

    jdbc.update("""
            UPDATE persistent_logins
               SET last_used = ?
             WHERE username = ?
            """,
            Timestamp.from(Instant.now()
                    .minus(30, ChronoUnit.DAYS)),
            "alice");

    mvc.perform(get("/private/whoami")
                    .session(new MockHttpSession())
                    .cookie(issued))
            .andExpect(status().is3xxRedirection());
}
```

Here token validity is configured to **14 days**, while `last_used` was pushed back 30 days. The test intentionally submits the cookie even though real browsers normally drop expired cookies; the goal is to prove **the server rejects expired cookies** if a client still sends one. Do not assert "the DB must delete the row automatically" unless your implementation performs that cleanup.

## 11. Test Matrix: Separating Issuance, Resubmission, and Invalidation

| Case | Preparation step | Observed HTTP request | Key assertion |
|---|---|---|---|
| A. Issuance | Valid form login + `remember-me=on` | `POST /login` | 302, new cookie, token in DB. |
| B. Remember-me unselected | Valid form login without checkbox | `POST /login` | No remember-me cookie or persistent row. |
| C. Failed login | Wrong password + checkbox | `POST /login` | No cookie issued, no DB row. |
| D. Valid resubmission | Cookie C0 from A; **fresh session** | `GET /private/whoami` | 200, remembered principal, token/cookie rotated. |
| E. Missing cookie | Fresh session | `GET /private/whoami` | Redirect to login/401 per entry point, denied. |
| F. Route requiring full authentication | Cookie C0; fresh session | `GET /private/recent` | Remember-me authentication is insufficient. |
| G. Replay old cookie | C0 already replaced by C1 | GET reusing C0 in another session | Rejected and repository handles suspected replay. |
| H. New cookie after replay | C1 after records were revoked | GET using C1 | Rejected, does not rebuild a valid session. |
| I. Logout from authenticated session | Authenticated session + cookie | `POST /logout` + CSRF | Clears cookie, revokes DB token, C0 unusable. |
| J. Proactive revocation | `removeUserTokens("alice")` | GET carrying old cookie | Rejected, even if browser kept the cookie. |
| K. Tampered/expired cookie | Invalid value or expired row | GET carrying that cookie | Rejected; no resource exposed. |
| L. Re-login after revocation | Old revoked, credentials still valid | New login, GET with new cookie | New token works per policy. |

**When asserting 302:** Form login may redirect on both success and failure. Therefore distinguish outcomes using **cookies, body content, Authentication type, repository rows, and subsequent requests**, not merely `status().is3xxRedirection()`. When custom failure handlers or REST entry points are used, adjust HTTP expectations to match the real configuration.

## 12. Traps That Cause False-Green Tests

1. **Keeping the session from `POST /login` for the cookie test.** HTTP 200 can come from the session without proving remember-me auto-login.
2. **Using `@WithMockUser`/`.with(user(...))` on the request testing the cookie.** Mocked Authentication can prevent the remember-me filter from running.
3. **Inspecting only `Set-Cookie`.** The persistent token might not have been persisted or could have been written incorrectly; verify the repository.
4. **Checking only that the DB token was created.** The browser might not receive the cookie; subsequent requests cannot re-authenticate.
5. **Testing only successful resubmission and ignoring rotation.** Fails to catch old tokens still accepted after a new token was issued.
6. **Assuming stateless signed cookies support replay detection like persistent tokens.** The two mechanisms differ; set matching expectations.
7. **Equating clearing the browser cookie on logout with invalidating server tokens.** Stolen cookies remain valid if the repository never revokes them.
8. **Assuming logout with only a cookie and no session automatically knows the username to delete tokens.** Check filter order and the Authentication passed to the logout handler.
9. **Assuming `removeUserTokens` closes all active HTTP sessions.** It only deletes persistent remember-me records unless additional session revocation exists.
10. **Forgetting CSRF on `POST /login` or `POST /logout`.** Spring Security may reject the request before reaching the mechanism under test.
11. **Sharing a token DB across parallel tests.** One test deletes another test's tokens, creating flaky results.
12. **Reading a cookie from the response without sending it in the next request.** `MockMvc` has no automatic browser cookie jar; tests must simulate browser resubmission.
13. **Testing only `authenticated()` without `fullyAuthenticated()`.** May miss step-up authentication gates on sensitive operations.
14. **Using real production cookies or logging raw tokens.** Remember-me cookies are credentials, not harmless metadata.

## 13. Securing and Operating Remember-Me

Remember-me cookies are longer-lived credentials than normal sessions. Production requires clear policies:

- **HTTPS + Secure:** transmit only over secure connections; inspect cookie settings for your Spring Security version. Never assume HTTP localhost tests prove production cookies carry `Secure`.
- **HttpOnly:** limits JavaScript access to cookies during XSS; does not replace XSS controls.
- **SameSite and CSRF:** remember-me can auto-authenticate requests whenever the browser attaches the cookie. Maintain CSRF protection for state-changing actions; `SameSite` is defense-in-depth, not a replacement for CSRF tokens.
- **Bounded lifetime:** define token validity, expiration policies, and cleanup of stale persistent rows.
- **Intentional revocation:** after password resets, account compromise, account locks, or "log out all devices," delete persistent tokens and, if needed, revoke active sessions.
- **Observability and alerts:** track remember-me failures, series mismatches, and anomalous activity; never log raw cookies/tokens or private keys.
- **Step-up authentication conditions:** password changes, payments, or highly sensitive views can enforce `fullyAuthenticated()` or re-authentication/MFA.

Persistent remember-me rotation helps, yet it is no silver bullet: if an attacker copies the latest cookie and uses it before the legitimate user, they trigger a conflict series. Replay detection does not prove which party is legitimate; the safe response is typically revoking related tokens and forcing re-login.

### When Do You Need a Repository Beyond JdbcTokenRepositoryImpl?

If you need **per-device logout** by series, safe device metadata tracking, concurrent token caps, hashed token storage, or complex revocation policies, design a custom `PersistentTokenRepository` and test it accordingly. With the default repository, `removeUserTokens(username)` deletes tokens per user rather than targeting a specific device.

Tests against a real DB should also consider race conditions: two near-simultaneous requests carrying the same cookie can trigger a token mismatch after rotation. An application needing to tolerate that scenario must design an explicit concurrency policy rather than silently accepting stale cookies indefinitely just to avoid forcing a login.

## 14. WebFlux, OAuth2/OIDC, and JWT: Do Not Copy Mechanisms Across Layers

`PersistentTokenBasedRememberMeServices`, `RememberMeAuthenticationFilter`, and `MockMvc` in these examples are **Servlet components**. `WebTestClient` and `SecurityMockServerConfigurers.mockUser()` belong to WebFlux; you cannot drop a Servlet `RequestPostProcessor` or `RememberMeAuthenticationFilter` into a `SecurityWebFilterChain`.

If a Reactive application has a "remember me" requirement, identify the actual mechanism in use: WebSession, OAuth2 client authorized sessions, refresh token rotation, custom cookies, or a custom design. Then write WebFlux tests via `WebTestClient`/HTTP client and **verify the actual store/token**, never assuming it mirrors Servlet's `persistent_logins` table.

Similarly:

- `oauth2Login()`/`oidcLogin()` mock a logged-in user and **do not** prove the IdP issued a remember-me cookie.
- `jwt()` or `mockJwt()` mock OAuth2 Resource Server authentication and **do not** replace persistent cookies or verify real Bearer tokens.
- `@WithMockUser` is convenient for allowing/denying permissions post-authentication, yet does not trigger cookie issuance after interactive login.
- OAuth2/OIDC refresh tokens have different lifecycles and revocation policies from remember-me cookies. Never equate the two merely because both spare users from re-entering passwords on every request.

## 15. Completion Checklist

- [ ] Identify whether the app uses token-based or persistent remember-me; write expectations matching that mechanism.
- [ ] Issuance tests go through **real successful form login**, with CSRF and the configured checkbox; never substitute `@WithMockUser`.
- [ ] Include cases without remember-me selected and with failed login: neither may issue a cookie/token.
- [ ] After issuance, auto-login requests use a **fresh session** and send the exact cookie received by the browser.
- [ ] Assert both the HTTP outcome and that the Authentication type is `RememberMeAuthenticationToken`.
- [ ] For persistent tokens, test cookie/token rotation and that replaying an old cookie is rejected.
- [ ] Verify DB consequences of a mismatch, not merely redirects or 401 responses.
- [ ] Logout from an authenticated session clears both the cookie and server-side token; old cookies cannot regain access.
- [ ] Password-reset/account-lock/logout-all flows have targeted token-revocation tests and, where required, session-revocation tests.
- [ ] Sensitive endpoints require `fullyAuthenticated()` rather than remember-me alone.
- [ ] Include tests for malformed, revoked, or expired cookies; never use `Thread.sleep` to simulate expiration.
- [ ] Token stores/fixtures are isolated between tests; parallel execution scenarios are controlled.
- [ ] Production cookies enforce Secure/HttpOnly/SameSite policies, CSRF, expiry, and safe logging.
- [ ] Never apply Servlet remember-me tests directly to WebFlux or equate them with OAuth2 refresh tokens.

**Conclusion:** Trustworthy remember-me testing must prove the full lifecycle: **issuance after real login → cookie resubmission when the old session is gone → `RememberMeAuthenticationToken` creation → rotation/replay detection → cookie and persistent token invalidation**. HTTP 200, cookie presence, or `@WithMockUser` alone are insufficient to prove this mechanism operates securely.
