# Cleaning Up Session Storage, Authorized Clients, and Remember-Me in Spring Security Tests

An authentication test may pass when run alone yet fail when run as part of the full test suite. The culprit is often not the password or authorization rule, but **security state persisted from an earlier run**: an HTTP session retaining a `SecurityContext`, an OAuth2 authorized client holding an access token, or a remember-me cookie/persistent token still allowing identity restoration. When those states are unintentionally reused, a test may see Alice inside Bob's request or report a successful login while actually bypassing the authentication step under test.

In the **Data and Isolation** chapter of the **`SPRING_SECURITY_TESTING`** module, learners verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications: MockMvc, WebTestClient, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC forms, and allow/deny paths. This lesson focuses on **"Cleaning up session storage, authorized clients, and remember-me"**, covering both intentional stateful test execution and post-test cleanup rules.

Learning objectives:

- Identify which data belongs to the **thread**, **HTTP session**, **browser cookie**, **OAuth2 authorized-client repository/service**, and **persistent token repository**.
- Write MockMvc tests proving two distinct sessions do not share principals, and that logout invalidates the authenticated session.
- Create and clean up `OAuth2AuthorizedClient` entries precisely by `registrationId` and `principalName`, instead of wiping all data indiscriminately.
- Distinguish cookie-signed token-based remember-me from **server-stored** persistent remember-me, verifying both cookies and persistent tokens where applicable.
- Build data-independent test suites when using `@SpringBootTest`, `@WithMockUser`, `@Sql`, Spring Session, WebTestClient, or parallel execution.
- Know the boundaries of `@Transactional`, `@DirtiesContext`, and `SecurityContextHolder.clearContext()`: each cleans only a specific scope.

## 1. Which States Can Outlive a Single Request?

There is no universal "reset security" command that clears all state. Before choosing a cleanup strategy, identify **who owns the data** and **where it is stored**.

| Data | Common Storage Location | Who Creates/Reads It? | Properly Scoped Cleanup |
| --- | --- | --- | --- |
| Current `SecurityContextHolder` | Servlet `ThreadLocal` | Filters and code running on the thread | `SecurityContextHolder.clearContext()` on the same thread |
| Login request `SecurityContext` | HTTP session or configured `SecurityContextRepository` | Form login, OAuth2 Login, security filters | Logout/invalidate session or delete via the matching repository |
| Saved request, CSRF state, OAuth2 authorization request | HTTP session or configured repository | Request cache, OAuth2 redirect/callback, CSRF | Complete flow or invalidate/clean via the corresponding repository |
| `OAuth2AuthorizedClient` | `OAuth2AuthorizedClientService`, `OAuth2AuthorizedClientRepository`, session, or database | OAuth2 Client, login, token manager | `removeAuthorizedClient(...)` by registration/principal |
| Remember-me cookie | Client-side cookie | Remember-me services and browser | Cookie deletion response; omit cookie in subsequent test requests |
| Persistent remember-me token | `PersistentTokenRepository`, e.g., `persistent_logins` table | `PersistentTokenBasedRememberMeServices` | `removeUserTokens(username)` or configured logout/revocation mechanism |
| Externalized session | Redis/JDBC via Spring Session | `SessionRepository` | Invalidate/delete session via the actual API in use; inspect repository |

Different state layers have different lifecycles. A remember-me cookie can outlive an expired server session; an authorized client saved in a database can survive after the application's HTTP session is deleted; clearing the context on the test thread does not strip an already-issued cookie from a browser.

```mermaid
flowchart TD
    A["Alice login test"] --> B["Request SecurityContext"]
    B --> C["HttpSession / SecurityContextRepository"]
    A --> D["OAuth2AuthorizedClientRepository / Service"]
    A --> E["Remember-me cookie"]
    E --> F["PersistentTokenRepository (if configured)"]
    C --> G["Subsequent Bob request"]
    D --> G
    E --> G
    F --> G
    G --> H{"Cleaned/isolated the right data layer?"}
    H -->|No| I["Authentication leak, token leak, or wrong test results"]
    H -->|Yes| J["Each test starts from a well-defined state"]
```

Key point: **isolation does not always mean deleting everything**. If a test intends to verify "Alice logged in, and the next request is still Alice", it **must** retain the session/cookie at the right moment. Once the test finishes, however, that state must not leak into another test. Test design must specify where state is held *within the scenario* and where cleanup happens *after the scenario*.

## 2. Thread-Bound SecurityContext vs. Session-Stored SecurityContext

In Servlet applications, `SecurityContextHolder` defaults to `ThreadLocal` for accessing the `Authentication` on the current thread:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

SecurityContextHolder.clearContext();
```

`clearContext()` clears the **current thread**. It **does not automatically delete** a `SecurityContext` stored in an HTTP session, Redis, database, OAuth2 client repository, or remember-me cookie. If a new request still carries a valid session, the security filter can reload `Authentication` from `SecurityContextRepository`.

In Spring Security Servlet, `HttpSessionSecurityContextRepository` is a common `SecurityContextRepository` implementation. It stores the context in the session under the key defined by `HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY`. When sessions are not used (for instance, stateless REST APIs), the security context may not be stored there.

```text
Successful login request
    ↓
SecurityContextHolder(Authentication=alice) on request thread
    ↓
SecurityContextRepository saves to HttpSession (if stateful config)
    ↓
New request carrying same JSESSIONID/session
    ↓
SecurityContextRepository loads Alice into the new request
```

Therefore, calling `clearContext()` in a test cleans up mock data on the JUnit thread, but is not proof that logout terminated the user's session. To verify logout, execute a **logout request** and inspect the HTTP session/cookies and protected endpoint access.

**Spring Security version note:** in modern versions, context persistence may use `SecurityContextHolderFilter` requiring explicit saving in certain flows; filter and repository APIs vary with configuration. Do not write a controller calling `SecurityContextHolder.setContext(...)` and assume the context automatically persists across new requests. Tests should go through the application's real login mechanism.

## 3. Sample Servlet Application for Testing Session Isolation

The example uses Java 17+, Spring Boot 3.x, and Spring Security 6.x with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`. We set up **two test accounts Alice/Bob**, form login, remember-me, and an endpoint returning the username:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SessionIsolationDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(SessionIsolationDemoApplication.class, args);
    }
}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SessionIsolationSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/private").authenticated()
                        .anyRequest().permitAll())
                .formLogin(Customizer.withDefaults())
                .rememberMe(remember -> remember
                        .key("test-only-remember-me-signing-key")
                        .tokenValiditySeconds(600))
                .build();
    }

    @Bean
    UserDetailsService testUsers() {
        return new InMemoryUserDetailsManager(
                User.withUsername("alice")
                        .password("{noop}alice-pass")
                        .roles("USER")
                        .build(),
                User.withUsername("bob")
                        .password("{noop}bob-pass")
                        .roles("USER")
                        .build());
    }
}
```

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionIsolationController {
    @GetMapping("/private")
    String currentUser(Principal principal) {
        return principal.getName();
    }
}
```

`{noop}` and the signing key here are **strictly for this lab exercise**, never for production. In a real application, use a secure password encoder, a strong secret key, and a proper key lifecycle. Tests can use the application's real form login or an equivalent test configuration; no external Identity Provider is required.

### MockMvc Does Not Automatically Reuse Every HTTP Session Between Requests

When calling `mockMvc.perform(get(...))` twice, do not assume a real browser/cookie jar automatically carries over the previous session. To simulate the same user, **capture the `MockHttpSession` from the login request and pass it into the next request**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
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

@SpringBootTest(classes = SessionIsolationDemoApplication.class)
@AutoConfigureMockMvc
class SessionIsolationMvcTest {

    @Autowired
    MockMvc mvc;

    private MockHttpSession login(String username, String password)
            throws Exception {
        MvcResult result = mvc.perform(post("/login")
                        .with(csrf())
                        .param("username", username)
                        .param("password", password))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) result.getRequest().getSession(false);
        assertThat(session).isNotNull();
        return session;
    }

    @Test
    void twoUsers_haveIndependentSessions() throws Exception {
        MockHttpSession alice =
                login("alice", "alice-pass");
        MockHttpSession bob =
                login("bob", "bob-pass");

        assertThat(alice).isNotSameAs(bob);

        mvc.perform(get("/private").session(alice))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        mvc.perform(get("/private").session(bob))
                .andExpect(status().isOk())
                .andExpect(content().string("bob"));

        // Do not pass Alice's or Bob's session to the new request.
        mvc.perform(get("/private"))
                .andExpect(status().is3xxRedirection());
    }
}
```

The test above verifies **one session for Alice, one session for Bob**, and that an independent unauthenticated request is redirected to login. This is more valuable than checking "login succeeded" once: it catches test code accidentally sharing a `MockHttpSession`, cookie, or `SecurityContext`.

In exercises using Spring Session (Redis/JDBC), verify that the session is actually managed by the matching implementation rather than only inspecting the `MockHttpSession` object. If the system uses externally stored session IDs/cookies, requests and cleanup steps must go through that layer to prove real persistence.

## 4. Cleaning Up Sessions via Logout and Re-Checking State

After logging in, Spring Security's default `POST /logout` requires a CSRF token when CSRF is enabled. A standard `LogoutHandler` clears the authentication and invalidates the HTTP session, while clearing the security context per the logout mechanism.

Place the following test inside `SessionIsolationMvcTest`:

```java
@Test
void logout_invalidatesSession_andNextAnonymousRequestIsDenied()
        throws Exception {
    MockHttpSession session =
            login("alice", "alice-pass");

    mvc.perform(get("/private").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

    mvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
            .andExpect(status().is3xxRedirection());

    // Default Spring Security logout invalidates the session.
    assertThat(session.isInvalid()).isTrue();

    // Do not attempt to reuse an invalidated MockHttpSession.
    mvc.perform(get("/private"))
            .andExpect(status().is3xxRedirection());
}
```

**Do not re-send an invalidated `MockHttpSession`** and treat any thrown exception as "logout worked". After logout, simulate a browser with no valid session (or a fresh session/cookie) and verify requests to the protected endpoint no longer carry an identity.

Instead of directly calling:

```java
SecurityContextHolder.clearContext();
```

in a test and concluding "Alice logged out", perform the logout request through the filter chain and check the session, response cookies, and endpoint status. `clearContext()` only clears the current thread and does not run the full set of `LogoutHandler`s.

### The Session Repository Is Not Always MockMvc Memory

If the application uses Spring Session:

- `SessionRepository` may store sessions in Redis/JDBC and share them across instances.
- `HttpSession.invalidate()` via a real HTTP flow triggers deletion/invalidation in the repository.
- Tests should create a real session per configuration, perform logout, and then query the repository or send a request with the old session ID to confirm rejection.
- `@DirtiesContext` only closes/reloads the Spring context; it is not an instruction guaranteeing Redis/JDBC deleted the session.

In tests sharing a real store, delete only by **the test's own session ID**, never wiping all sessions belonging to another environment. Ideally, use a separate Redis namespace/database or JDBC schema per suite.

## 5. `@WithMockUser` and `.with(user(...))` Are Not Session-Persistence Operations

Spring Security Test provides shortcuts to create an `Authentication`:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void canReadPrivateController() throws Exception {
    mvc.perform(get("/private"))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
}
```

`@WithMockUser` creates a test context for the running test; the Spring Security Test listener cleans up that context when the test finishes under the normal lifecycle. `SecurityMockMvcRequestPostProcessors.user("alice")` likewise attaches an identity to a request.

However, they **do not prove** that form login created a session, a remember-me cookie was issued, or an authorized client was stored. If the goal is verifying login/logout/session persistence, execute real HTTP paths such as `POST /login` and `POST /logout`. Use `@WithMockUser` when you only need to verify permissions or controller handling **after an identity already exists**.

Contamination sources can still exist outside the `SecurityContext` on the test thread:

- A test calls a singleton service holding a cache of user info.
- A test reuses a `MockHttpSession` in a shared field across multiple methods.
- A test stores an OAuth2 authorized client in a service bean shared across the Spring test context.
- A test writes a persistent remember-me token or server session to a database/Redis.
- A test sets a `SecurityContext` inside an executor without cleaning up the worker thread.

Do not expect `@AfterEach SecurityContextHolder.clearContext()` to fix all of these cases. It is only one part of test hygiene; persisted data requires teardown at the appropriate layer.

## 6. Authorized Clients Are Separate State in OAuth2 Client

After OAuth2/OIDC Login or another OAuth2 grant, Spring Security may save an `OAuth2AuthorizedClient` so the application can use access/refresh tokens when calling downstream APIs. An authorized client is typically keyed by:

- `ClientRegistration.getRegistrationId()`: e.g., `billing` or `login-provider`.
- `principalName`: e.g., `alice` or a technical client name.
- `OAuth2AccessToken` and, depending on the grant, optionally an `OAuth2RefreshToken`.

That object is **not identical** to the HTTP session's `Authentication`. A system may have terminated the browser session while the authorized client still lives in an `OAuth2AuthorizedClientService` backed by a database or application-context in-memory store.

Two key Servlet APIs:

| API | When Used? | Cleanup Method |
| --- | --- | --- |
| `OAuth2AuthorizedClientService` | Saves/looks up by client registration and principal, e.g., in-memory/JDBC | `removeAuthorizedClient(registrationId, principalName)` |
| `OAuth2AuthorizedClientRepository` | Associates authorized client with request/response, via session or service depending on `Authentication` | `removeAuthorizedClient(registrationId, authentication, request, response)` |

A common setup uses `AuthenticatedPrincipalOAuth2AuthorizedClientRepository`: for authenticated users it delegates to `OAuth2AuthorizedClientService`, while for anonymous users it can use a session-backed repository. Thus before cleaning up, determine **which bean/repository the code actually used** and how it stores data for that principal.

### Self-Contained Test for `InMemoryOAuth2AuthorizedClientService`

The example below requires no IdP or network. It uses dummy token values and shows that **removing Alice's client must not remove Bob's client**.

```java
import java.time.Instant;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client
        .InMemoryOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration
        .ClientRegistration;
import org.springframework.security.oauth2.client.registration
        .InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.OAuth2AccessToken;

import static org.assertj.core.api.Assertions.assertThat;

class AuthorizedClientIsolationTest {

    private static Authentication authenticatedUser(String name) {
        return new UsernamePasswordAuthenticationToken(
                name, null,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));
    }

    private static OAuth2AuthorizedClient authorizedClient(
            ClientRegistration registration, String principalName) {
        Instant now = Instant.now();
        OAuth2AccessToken token = new OAuth2AccessToken(
                OAuth2AccessToken.TokenType.BEARER,
                "test-token-" + principalName,
                now.minusSeconds(30),
                now.plusSeconds(300),
                Set.of("invoices.read"));
        return new OAuth2AuthorizedClient(
                registration, principalName, token);
    }

    @Test
    void cleanupRemovesOnlyMatchingRegistrationAndPrincipal() {
        ClientRegistration registration =
                ClientRegistration.withRegistrationId("billing")
                        .clientId("test-billing-client")
                        .clientSecret("fake-secret")
                        .authorizationGrantType(
                                AuthorizationGrantType.CLIENT_CREDENTIALS)
                        .tokenUri("https://issuer.example.test/token")
                        .build();

        var registrations =
                new InMemoryClientRegistrationRepository(registration);
        var service =
                new InMemoryOAuth2AuthorizedClientService(registrations);

        service.saveAuthorizedClient(
                authorizedClient(registration, "alice"),
                authenticatedUser("alice"));
        service.saveAuthorizedClient(
                authorizedClient(registration, "bob"),
                authenticatedUser("bob"));

        assertThat(service.loadAuthorizedClient("billing", "alice"))
                .isNotNull();
        assertThat(service.loadAuthorizedClient("billing", "bob"))
                .isNotNull();

        // Remove only the exact (registrationId, principalName) pair.
        service.removeAuthorizedClient("billing", "alice");

        assertThat(service.loadAuthorizedClient("billing", "alice"))
                .isNull();
        assertThat(service.loadAuthorizedClient("billing", "bob"))
                .isNotNull();
    }
}
```

This test uses a service **newly created inside the test method**, so it cannot affect a singleton service used by other tests. In integration tests with real beans, the service may be a shared Spring singleton or JDBC-backed; in that case remove the registration/principal pairs written by the test in `@AfterEach` or use isolated data fixtures.

**Important:** `ClientRegistration` in the example uses `client_credentials` grant, yet the authorized client is stored under two mock principal names to illustrate the service's storage key. This tests the **persistence semantics** of `OAuth2AuthorizedClientService`, not an authorization grant against a real token endpoint. In production apps, the client-credentials grant normally uses a technical principal consistent with the `OAuth2AuthorizedClientManager` policy.

### Cleanup When the Controller Uses the Request-Scoped Repository

If the app obtains the authorized client via `@RegisteredOAuth2AuthorizedClient` and the HTTP-request-scoped repository, the removal API has this signature:

```java
authorizedClientRepository.removeAuthorizedClient(
        "billing",
        authentication,
        httpServletRequest,
        httpServletResponse);
```

This applies to **application code or tests holding a real request/response**. Cleanup must happen against the exact `Authentication` and active session/repository. Calling `service.removeAuthorizedClient("billing", "alice")` will not delete a record stored only in `HttpSessionOAuth2AuthorizedClientRepository` if the repository does not delegate to the service.

Conversely, if the authorized client is stored in `JdbcOAuth2AuthorizedClientService`, invalidating the HTTP session alone may not delete the authorized client row. Tests must verify deletion by registration/principal pair in an **isolated test database**, rather than inferring database cleanliness from a logout request response.

## 7. Pending Authorization Requests Differ from Token-Holding Authorized Clients

In OAuth2/OIDC Login, another easily overlooked state is the **authorization request awaiting callback**. Spring Security typically stores the `OAuth2AuthorizationRequest` along with `state` in `HttpSessionOAuth2AuthorizationRequestRepository` or a custom repository.

```text
GET /oauth2/authorization/demo
  → saves authorization request with state into session
  → redirects to IdP

GET /login/oauth2/code/demo?code=...&state=...
  → looks up original authorization request by session/state
  → exchanges code with token endpoint
  → on success creates Authentication + OAuth2AuthorizedClient
```

A **pending authorization request** and a **token-holding `OAuth2AuthorizedClient`** are two distinct data types with different lifecycles and removal APIs. For tests:

- Each login scenario should start with its own session/cookie and capture the fresh `state` from the real redirect.
- A callback must never use another user's state and session.
- After a successful or failed callback, verify the request state cannot be unintentionally replayed.
- If a test deliberately aborts the flow mid-way, invalidate the session or call the matching `OAuth2AuthorizationRequestRepository` cleanup API.
- Never hardcode a single shared `state` across the suite; doing so introduces order dependencies.

For `oauth2Login()`, `oidcLogin()`, and `oauth2Client()` in `spring-security-test`, the post-processors create mock authentication/authorized clients **without real redirects or callbacks**. They suit testing post-login permissions or controllers, but must not be used to claim authorization request state is properly cleaned after an OAuth2 code flow.

## 8. Remember-Me: Client-Side Cookies vs. Server-Side Tokens

Remember-me adds user recognition after the normal HTTP session expires. Spring Security Servlet's two common styles have different cleanup characteristics.

### 8.1. Token-Based Remember-Me

`TokenBasedRememberMeServices` stores remember-me authentication details in a cookie protected by a signature/key using a specific algorithm and configuration. It does not require a separate persistent token table.

On logout, the system normally **sends an expired cookie** so the browser deletes the remember-me cookie. However, a copy of an old token-based cookie remains valid until its expiration or until verification inputs (such as password/key) change. Simply "deleting the cookie in the browser" **does not revoke stolen copies**.

Tests should distinguish:

1. Does logging in with remember-me selected issue the cookie?
2. Does a new request without a session but **carrying the remember-me cookie** automatically authenticate?
3. Does logout send a cookie-deletion directive?
4. If business rules require immediate revocation of copied cookies, can token-based remember-me satisfy it, or is server-side token storage or a design change required?

### Testing the Remember-Me Cookie with MockMvc

Using the sample app from section 3, where `rememberMe(...)` uses the token-based mechanism, place the following example inside a `@SpringBootTest`/`@AutoConfigureMockMvc` class with `MockMvc mvc`:

```java
import java.util.Arrays;
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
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

@Test
void rememberMeCookieRestoresUserWithoutOldSession()
        throws Exception {
    MvcResult login = mvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "alice-pass")
                    .param("remember-me", "on"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

    Cookie rememberCookie = Arrays.stream(
                    login.getResponse().getCookies())
            .filter(c -> "remember-me".equals(c.getName()))
            .findFirst()
            .orElseThrow();

    assertThat(rememberCookie.getValue()).isNotBlank();

    // Simulate returning browser without the old JSESSIONID.
    mvc.perform(get("/private").cookie(rememberCookie))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
}
```

In this snippet, `@Test` resides **inside a test class** with `MockMvc mvc` injected; imports are listed separately for easy integration into tests. `MockMvc` does not automatically simulate a full browser cookie jar between `perform(...)` calls: the test must explicitly pass `.cookie(rememberCookie)` on the new request.

To test that logout emits the cookie deletion directive, pass the logged-in session and remember-me cookie:

```java
MvcResult logout = mvc.perform(post("/logout")
                .session(sessionOfLoggedInUser)
                .cookie(rememberCookie)
                .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

Cookie deleted = Arrays.stream(
                logout.getResponse().getCookies())
        .filter(c -> "remember-me".equals(c.getName()))
        .findFirst()
        .orElseThrow();

assertThat(deleted.getMaxAge()).isZero();
```

The second snippet assumes the test captured `sessionOfLoggedInUser` and `rememberCookie` from **a single remember-me login**, not mixing cookies/sessions from two different users. When the app customizes cookie names, paths, secure flags, or logout handlers, update assertions to match the real config. With `TokenBasedRememberMeServices`, **never write a test asserting "after logout, an old copy of the cookie is guaranteed unusable" as a security assumption**.

### 8.2. Persistent Remember-Me

`PersistentTokenBasedRememberMeServices` uses `PersistentTokenRepository` to store a series and token on the server side. A JDBC implementation typically writes to the `persistent_logins` table (the schema must be initialized in the test database).

```text
Browser: remember-me cookie (series, token)
                         │
                         ▼
PersistentTokenBasedRememberMeServices
                         │
                         ▼
PersistentTokenRepository
    createNewToken(...)
    getTokenForSeries(...)
    updateToken(...)
    removeUserTokens(username)
```

Because state lives on the server, the system can **revoke a username's persistent remember-me tokens** via `removeUserTokens(username)`. This differs from merely asking the browser to delete a cookie. When testing, verify both the issued cookie and the corresponding repository state.

To avoid needing a real database in unit tests, you can mock `PersistentTokenRepository` to verify whether a service calls cleanup. However, a Mockito `verify(...)` **does not prove rows were actually deleted**; to test persistence, run the real repository against an isolated test database.

Example of intentional cleanup:

```java
// Inside a test with a real PersistentTokenRepository bean:
tokenRepository.removeUserTokens("alice-test-123");
```

This command deletes **tokens belonging to the specified username** in the matching implementation. If the same username is shared across parallel tests, one test's cleanup can break another. Prefer unique test usernames or isolated databases/schemas.

For persistent remember-me, standard logout can coordinate deleting both the cookie and repository tokens through the configured remember-me services. Test both effects against the app's own handler/repository rather than assuming checking the response cookie proves server-side revocation.

### Remember-Me Is Not Equivalent to a Session or an OAuth2 Refresh Token

| Data | Function | Verification Cleanup |
| --- | --- | --- |
| `JSESSIONID` / server session | Maintains HTTP session state | Session invalidated and new requests are no longer authenticated |
| Remember-me cookie | Restores Authentication when session is absent | Cookie issued/deleted properly; test sessionless request with cookie |
| Persistent remember-me token | Enables server-side inspection/revocation of remember-me | Inspect repository and post-deletion behavior |
| OAuth2 access / refresh token in authorized client | Used to access downstream OAuth2 systems | Remove/revoke client by registration and principal; verify manager/repository |

Deleting a remember-me token does not automatically remove an authorized client; removing an authorized client does not automatically invalidate an HTTP session. Even when a single UI button triggers logout, tests must verify **every data layer required to be cleared** per the product contract.

## 9. Where Should Cleanup Live in the Test Lifecycle?

There is no single "best practice" for every data type. Choose based on what the test verifies and where state is stored:

| Strategy | Appropriate Scope | Limitations |
| --- | --- | --- |
| Test-local `MockHttpSession` variable | MockMvc sessions | Does not clear persistent database/Redis sessions |
| `@AfterEach` deleting client by `(registrationId, principalName)` | In-memory/JDBC `OAuth2AuthorizedClientService` | Does not clear session-scoped repository if data lives elsewhere |
| `@AfterEach` deleting remember-me tokens by unique test username | `PersistentTokenRepository` | Does not delete cookies held outside the browser test |
| `SecurityContextHolder.clearContext()` | Current test thread | Does not invalidate sessions, cookies, or DB tokens |
| `@Transactional` rollback | DB data within the test's transaction | Does not cover cookies, in-memory stores, Redis, or transactions on other threads/processes |
| `@Sql` or test fixture cleanup | Test database tables | Requires scoped SQL/scripts to avoid deleting unrelated data |
| `@DirtiesContext` | Spring application context/cache and singleton bean state | Slow; does not clear external DB, Redis, cookies, or outside data |
| Testcontainers / isolated external store | DB/Redis isolation per suite or test | Resource-heavy; still needs proper lifecycle and namespaces |

### Targeted Cleanup Pattern by Explicit ID

When an integration test saves a `billing` authorized client for a test account, delete only that exact pair:

```java
import org.junit.jupiter.api.AfterEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.oauth2.client
        .OAuth2AuthorizedClientService;
import org.springframework.security.web.authentication.rememberme
        .PersistentTokenRepository;

class SecurityDataCleanupTest {
    private static final String TEST_REGISTRATION = "billing";
    private static final String TEST_USER = "isolation-alice-001";

    @Autowired
    OAuth2AuthorizedClientService clients;

    @Autowired
    PersistentTokenRepository rememberTokens;

    @AfterEach
    void cleanupOwnData() {
        clients.removeAuthorizedClient(TEST_REGISTRATION, TEST_USER);
        rememberTokens.removeUserTokens(TEST_USER);
    }
}
```

This is a **teardown pattern for a test context that has both beans**; not every app configures persistent remember-me or OAuth2 Client. Inject only beans that exist in the test app, and delete only data the test owns. In a parallel suite, `TEST_USER` should be unique per test case or namespaced, not fixed globally across the suite.

**Never run `@BeforeEach repository.deleteAll()` against a datasource that may hold other tests' or real users' data.** Cleanup scoped by `registrationId`/`principalName`, username, session ID, or test-specific tenant is both easier to verify and safer.

### Why Is `@Transactional` Not Always Enough?

If a JDBC repository operates inside the transaction opened by the test thread, the test framework can roll it back after the method completes. However:

- HTTP requests to an embedded server in real integration tests may run in a different transaction from the test method.
- Async/`@Async` tasks execute on separate threads and do not join the test transaction automatically.
- Redis, remember-me cookies, and in-memory authorized clients are outside that database transaction.
- Code paths with `REQUIRES_NEW`, event listeners, or external services can commit independently.

Therefore, when proving **data was genuinely cleaned**, re-query the repository after cleanup using a transaction/context appropriate to that data rather than trusting an annotation on the test class.

## 10. Testing Isolation with Cached Spring Test Contexts and Parallel Execution

`@SpringBootTest` commonly reuses the application context across tests with compatible configurations. This speeds up the suite, but singleton beans holding in-memory state—such as `InMemoryOAuth2AuthorizedClientService` or a custom cache—can retain data between test methods.

Key principles:

1. **Use unique fixture IDs:** `alice-case-01`, `alice-case-02`; avoid sharing one user when concurrent cases write/delete persistent remember-me tokens.
2. **Never put `MockHttpSession`/cookies in static mutable fields** shared across the suite.
3. **Never reuse a shared client repository without reset/cleanup** if an earlier test wrote tokens to a real bean or stateful mock.
4. **If `@DirtiesContext` is needed**, apply it only where the application context truly must be replaced—never as a substitute for database cleanup.
5. **When running in parallel**, avoid tests concurrently reading and deleting the same user/registration/session. Isolate data or run store-sharing groups sequentially.
6. **Start and end every test in a well-defined state**, such as "no session/cookie" and "authorized client billing/Alice does not exist".
7. **Never declare logout successful from HTTP 302 alone**; inspect sessions, cookies, and repositories as required.

### Matrix for Diagnosing Cross-Test Interference

| Symptom | Common Cause | Evidence to Collect |
| --- | --- | --- |
| Bob sees Alice's username | Reused `MockHttpSession` or stale context | Compare session IDs and `Authentication` across both requests |
| Sessionless request is still authenticated | Remember-me cookie was re-sent | Inspect request cookies and `Authentication` type |
| OAuth2 API uses previous test's token | Authorized client wasn't deleted or principal key collided | Call `loadAuthorizedClient(registrationId, principalName)` before/after |
| Authorized client remains after logout | Only session was invalidated; service stores tokens independently | Check actual storage and logout cleanup policy |
| Persistent remember-me auto-logs in after logout | Server-side token wasn't revoked or old cookie was sent | Check `PersistentTokenRepository` and cookies |
| Suite passes sequentially, fails in parallel | Shared fixture/ID, in-memory singleton, cleanup race | Run the two cases with unique users/stores and compare |
| `@DirtiesContext` still sees stale data | Store lives in external DB/Redis outside context | Query external store after context reload |

## 11. WebFlux and Reactive OAuth2 Client: Different Cleanup Scope from Servlet

Reactive applications use `WebTestClient`, `WebSession`, and `ServerSecurityContextRepository` instead of Servlet's `MockHttpSession`/`HttpSessionSecurityContextRepository`. A common WebFlux session security context implementation is `WebSessionServerSecurityContextRepository`.

For Reactive OAuth2 Client, the APIs are:

- `ReactiveOAuth2AuthorizedClientService`, whose `removeAuthorizedClient(registrationId, principalName)` returns `Mono<Void>`.
- `ServerOAuth2AuthorizedClientRepository`, deleting by registration/authentication/`ServerWebExchange`.
- `WebSessionServerOAuth2AuthorizedClientRepository` when storing client state in `WebSession`.
- `AuthenticatedPrincipalServerOAuth2AuthorizedClientRepository` delegating authenticated user data to the reactive service, potentially using a session repository for anonymous users.

A test calling only `spring-security-test`'s `mockOAuth2Login()`/`mockOidcLogin()` simulates authentication/authorized clients for the request. It **does not prove** the session or database stored a real OAuth2 client via redirect and token exchange.

### Example Cleaning Up `ReactiveOAuth2AuthorizedClientService`

With a Reactive service injected from the Spring test context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.oauth2.client
        .ReactiveOAuth2AuthorizedClientService;
import reactor.test.StepVerifier;

class ReactiveAuthorizedClientCleanupTest {
    @Autowired
    ReactiveOAuth2AuthorizedClientService clients;

    @Test
    void removeClientForOnePrincipal() {
        // Assumes setup saved billing + alice-reactive-001.
        StepVerifier.create(
                clients.removeAuthorizedClient(
                        "billing", "alice-reactive-001"))
                .verifyComplete();

        StepVerifier.create(
                clients.loadAuthorizedClient(
                        "billing", "alice-reactive-001"))
                .verifyComplete(); // Expects Mono.empty().
    }
}
```

This example only illustrates the cleanup/verification step; to turn it into a complete test, first create a test authorized client and save it via `saveAuthorizedClient(...)` inside the test or fixture, ideally with a unique principal ID. It also requires a test configuration providing a real `ReactiveOAuth2AuthorizedClientService` bean.

With a `WebSession`-backed `ServerOAuth2AuthorizedClientRepository`, calling service removal may **not touch** data stored in the session. Work through `ServerWebExchange` or the configured `WebSession` lifecycle. When using Redis-backed `WebSession`, cleanup must prove the session was genuinely deleted or invalidated.

**Remember-me:** the `TokenBasedRememberMeServices` and `PersistentTokenBasedRememberMeServices` examples in section 8 belong to **Servlet Spring Security**. WebFlux does not provide the same traditional remember-me mechanism out of the box; if a Reactive app implements its own "remember me" cookie, design and test creation, signing, storage, revocation, and cleanup for that implementation separately.

## 12. What Should a Complete Test Suite Prove?

Split tests by responsibility rather than writing one giant test that performs form login, OAuth2 client, and remember-me all at once:

| Test Layer | Fixture | Key Assertions |
| --- | --- | --- |
| **Session isolation** | Alice/Bob logging in with two sessions | Each `/private` returns the right username; sessionless request is unauthenticated |
| **Logout / session cleanup** | A logged-in session | Logout invalidates session; new request is unauthenticated |
| **Remember-me cookie** | Form login with remember-me checked | Cookie is issued; new sessionless request with cookie restores `Authentication` |
| **Remember-me logout** | Session + remember-me cookie | Response deletes cookie; if persistent token, repository is revoked per policy |
| **Authorized client service** | `billing` client for Alice/Bob | Removing Alice keeps Bob; re-querying returns null for Alice |
| **OAuth2 callback state** | Session holding authorization request | Callback succeeds only with matching state/session; state cannot be reused |
| **Reactive client cleanup** | Reactive authorized client per registration/principal | `Mono<Void>` completes; load after removal is empty |
| **Data-store integration** | Isolated test DB/Redis | Real session/authorized client/persistent token was deleted |

### Self-Check Questions

**1. Why does calling `SecurityContextHolder.clearContext()` still let a new request recognize Alice?** Because the HTTP session or repository storing Alice's context still exists; the filter can reload `Authentication` for any request carrying that session.

**2. `@WithMockUser` auto-cleans after the test; why does an OAuth2 client still remain?** Because the authorized client may live in `OAuth2AuthorizedClientService` or a database, independent of the test thread's security context.

**3. Does logout returning 302 prove the remember-me token was revoked?** No. Inspect the cookie-deletion response and, for persistent remember-me, inspect the token repository and verify re-authentication fails per contract.

**4. Why shouldn't you call `deleteAll()` on persistent remember-me tokens in `@BeforeEach`?** Because it can wipe data belonging to other tests or shared environments. Use dedicated test usernames/tenants/schemas and clean up within scope.

**5. Does clearing `OAuth2AuthorizedClientService` remove a client stored in an HTTP session?** Not necessarily. You must know which `OAuth2AuthorizedClientRepository` is configured and clear the exact store holding that client.

**6. Does `@DirtiesContext` clean Redis-backed sessions?** Not automatically. Reloading the Spring context does not replace clearing external storage.

**7. Why can't a WebFlux test use MockMvc's `MockHttpSession`?** Because WebFlux uses `WebSession` and Reactive security contexts/repositories; the Servlet API is not WebFlux's execution model.

## 13. Safety Checklist Before Completing Tests

- [ ] Every scenario has explicit sessions/cookies; never reuse another user's state.
- [ ] Tests verify both authenticated and unauthenticated requests over real HTTP, not only `@WithMockUser` shortcuts.
- [ ] Logout is verified at the matching session/`SecurityContextRepository` layer, not just by calling `clearContext()`.
- [ ] For OAuth2 Client, tests know whether data resides in `OAuth2AuthorizedClientService` or `OAuth2AuthorizedClientRepository`.
- [ ] Authorized client cleanup uses the exact `registrationId` and `principalName`; never wipe other tests' clients.
- [ ] OAuth2 authorization requests/state never leak across another user's session or callback.
- [ ] For remember-me, tests distinguish token-based cookies from persistent token repositories.
- [ ] If using persistent remember-me, the repository is verified before and after cleanup.
- [ ] Spring Session/DB/Redis in integration tests is isolated or cleaned up by test-created IDs.
- [ ] `@Transactional` and `@DirtiesContext` are used only for the scopes they actually cover.
- [ ] Parallel tests use unique fixture IDs/stores; no static mutable sessions, cookies, or tokens.
- [ ] Passwords, remember-me cookies, bearer access/refresh tokens, and real client secrets are never logged.
- [ ] Tests prove cleanup **does not delete** valid data belonging to another principal.

### Lab Exercises

**Exercise 1 — Session isolation:** Log in Alice and Bob using two `MockHttpSession` instances. Call `/private` with each session in turn and then without a session. Explain the 200 statuses for each session and the redirect when unauthenticated.

**Exercise 2 — Logout:** Log in Alice, perform `POST /logout` with `csrf()`, and verify the session is invalidated. Repeat `GET /private` without carrying the old session or remember-me cookie.

**Exercise 3 — Authorized clients:** Create two `OAuth2AuthorizedClient` entries for `billing` belonging to Alice and Bob. Delete Alice via the service API and assert Bob remains. Add a second registration to prove cleanup targets the key pair.

**Exercise 4 — Remember-me:** Log in with `remember-me=on`, capture the cookie, and send another request without a session. Verify the username is restored. Then perform logout and inspect cookie deletion; explain the revocation limit of token-based remember-me.

**Exercise 5 — Persistent tokens:** Use `PersistentTokenRepository` on a test database with the schema created. Store tokens for two unique usernames, delete one user's tokens, and prove the other user is unaffected.

**Exercise 6 — Reactive cleanup:** Create a `ReactiveOAuth2AuthorizedClientService`, save a client for Alice, call `removeAuthorizedClient(...)`, and use `StepVerifier` to confirm `loadAuthorizedClient(...)` yields `Mono.empty()`. Compare with the case where the client is stored in `WebSession`.

### References

- [Spring Security — SecurityContext Persistence (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — Remember-Me Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/rememberme.html)
- [Spring Security — OAuth2 Client Authorized Clients](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html)
- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive OAuth2 Client](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/index.html)
- [Spring Session — HTTP Session Integration](https://docs.spring.io/spring-session/reference/http-session.html)

**Conclusion:** A trustworthy Spring Security test knows **which state persists across requests** and **where cleanup must occur**. Sessions belong to `SecurityContextRepository`, OAuth2 authorized clients belong to registration/principal keys in a repository/service, and remember-me involves both cookies and persistent tokens where configured. Isolation tests must prove Alice remains recognized when state is *intentionally* preserved, Bob never inherits Alice's state, and cleanup never erases another user's data. Separating these scopes cleanly makes the test suite more stable, safer, and faithful to real authentication behavior.
