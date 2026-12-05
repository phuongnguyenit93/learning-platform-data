# Isolating Authorized Client Data Across Users or Sessions

When an application uses an OAuth 2.0 Client to call a provider's API on a user's behalf, Spring Security typically retains **authorized client** information so subsequent requests can continue using the access token without making the user grant consent again. If storage and lookup do not enforce proper boundaries, **Alice's** access token could be used in **Bob's** request, or a token from an old session could keep being used after the user switches accounts.

This lesson belongs to the **OAuth2 Clients** chapter in the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection with `spring-security-test`, MockMvc, WebTestClient, SecurityContext, and mock principals and tokens. We focus on **isolating authorized clients across users and sessions**, using unit tests with `OAuth2AuthorizedClientService`, `OAuth2AuthorizedClientRepository`, and HTTP tests with MockMvc. The emphasis is on verifying **that another subject's or session's token cannot be read**, rather than merely proving a token was stored.

## 1. What Is `OAuth2AuthorizedClient` and Why Must It Be Isolated?

An `OAuth2AuthorizedClient` binds three elements:

- **`ClientRegistration`**: OAuth2 client application details, identified by `registrationId` (such as `reports` or `calendar`).
- **Principal/resource owner**: the subject owning that authorization grant, represented by `principalName` such as `alice` or `bob`. With client credentials, this may be a technical principal name chosen by the application.
- **Issued tokens**: `OAuth2AccessToken`, optionally accompanied by `OAuth2RefreshToken`. These are sensitive credentials for the application to call protected resources.

Example with the same `reports` client registration for two different users:

| `registrationId` | `principalName` | Illustrative Access Token | Subject Permitted to Use It |
| --- | --- | --- | --- |
| `reports` | `alice` | `alice-access-demo` | Alice |
| `reports` | `bob` | `bob-access-demo` | Bob |
| `calendar` | `alice` | `alice-calendar-demo` | Alice via another registration |

The token strings in this table are **synthetic fixtures with no real usage value**. In live systems, never return tokens to the browser just to inspect stored data, and never write refresh tokens to logs or error messages.

Avoid confusing these concepts:

| Concept | Meaning | Automatically Isolates User Tokens? |
| --- | --- | --- |
| `ClientRegistrationRepository` | Stores client configuration (client ID, grant type, endpoints, scopes) | **No**; the same configuration can serve many users |
| `OAuth2AuthorizedClient` | Holds registration, principalName, and issued tokens | Carries ownership metadata, not a storage layer |
| `OAuth2AuthorizedClientService` | Saves/loads authorized clients by `registrationId` and `principalName` | **Yes**, when invoked with the right principal |
| `HttpSessionOAuth2AuthorizedClientRepository` | Stores authorized clients in `HttpSession` | Isolates by **session**, does not guarantee each user has a separate session |
| `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` | When principal is authenticated, delegates to `OAuth2AuthorizedClientService`; when anonymous, uses another repository (defaulting to session) | Depends on the active branch |

A crucial point: **"per user" and "per session" are two different policies**. A service keyed by `principalName` lets the same Alice retrieve her authorized client across multiple sessions. A session-backed repository can let two requests in the same session see the same data, even if different principal names are passed. Choose a model aligned with how your application handles login, logout, and account switching.

## 2. Scenarios to Test

Suppose the application fetches reports from an OAuth2 provider:

1. Alice logs in, authorizes the `reports` client, and the application stores Alice's access token.
2. Bob logs in, also authorizes `reports`, and the application stores a **different** token.
3. Alice calls `GET /api/reports`: the system must use Alice's token.
4. Bob calls the same endpoint: the system must use Bob's token.
5. If Bob has never granted authorization, the system must return a "no authorized client" state or initiate an appropriate authorization flow; **it must never use Alice's token**.
6. If the account changes within the same browser session, the application must prevent authorization data from the old identity from leaking into the new identity.

The storage model can be illustrated as follows:

```mermaid
flowchart TD
    A[HTTP request] --> B{Principal authenticated?}
    B -->|Yes| C[AuthenticatedPrincipalOAuth2AuthorizedClientRepository]
    C --> D[OAuth2AuthorizedClientService]
    D --> E[(registrationId + principalName)]
    B -->|Anonymous| F[Fallback repository]
    F --> G[(HttpSession + registrationId)]
    E --> H[Returns only authorized client matching key]
    G --> H
```

The example uses `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` for authenticated principals; the session storage path is shown for comparison, not to suggest using OAuth2 Client always stores in both places.

## 3. Building Test Fixtures with Multiple Subjects and Registrations

To avoid contacting a real authorization server, construct `ClientRegistration`, `Authentication`, and `OAuth2AuthorizedClient` directly. This section uses Servlet/Spring Security 6.x APIs, Java 17+, and JUnit 5. Subsequent snippets share the factories in `ClientFixtures`.

```java
import java.time.Instant;
import java.util.List;
import java.util.Set;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.OAuth2AccessToken;

final class ClientFixtures {
    private ClientFixtures() {}

    static ClientRegistration registration(String registrationId) {
        return ClientRegistration.withRegistrationId(registrationId)
            .clientId("client-" + registrationId)
            .clientSecret("fake-secret")
            .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
            .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
            .authorizationUri("https://idp.example.test/oauth2/authorize")
            .tokenUri("https://idp.example.test/oauth2/token")
            .scope("reports.read")
            .build();
    }

    static Authentication principal(String name) {
        return UsernamePasswordAuthenticationToken.authenticated(
            name, "not-used",
            List.of(new SimpleGrantedAuthority("ROLE_USER")));
    }

    static OAuth2AuthorizedClient client(
            ClientRegistration registration, String name, String tokenValue) {
        Instant now = Instant.now();
        OAuth2AccessToken token = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            tokenValue,
            now.minusSeconds(5),
            now.plusSeconds(600),
            Set.of("reports.read")
        );
        return new OAuth2AuthorizedClient(registration, name, token);
    }
}
```

`username` in `UsernamePasswordAuthenticationToken` acts here as a **mock principal name** for testing storage. There is no real username/password login and no real token endpoint. `clientSecret` and access token values are strictly for fixtures.

## 4. Testing Isolation by `principalName` with AuthorizedClientService

`InMemoryOAuth2AuthorizedClientService` is well suited for unit tests because no database is needed. In production, the application may use `JdbcOAuth2AuthorizedClientService` or another implementation, yet the key lookup contract remains `loadAuthorizedClient(registrationId, principalName)`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.client.InMemoryOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class AuthorizedClientServiceIsolationTest {
    private final ClientRegistration reports =
        ClientFixtures.registration("reports");
    private final ClientRegistration calendar =
        ClientFixtures.registration("calendar");

    private final OAuth2AuthorizedClientService store =
        new InMemoryOAuth2AuthorizedClientService(
            new InMemoryClientRegistrationRepository(reports, calendar));

    @Test
    void sameRegistrationSeparatesAliceAndBob() {
        store.saveAuthorizedClient(
            ClientFixtures.client(reports, "alice", "alice-access-demo"),
            ClientFixtures.principal("alice"));
        store.saveAuthorizedClient(
            ClientFixtures.client(reports, "bob", "bob-access-demo"),
            ClientFixtures.principal("bob"));

        OAuth2AuthorizedClient alice =
            store.loadAuthorizedClient("reports", "alice");
        OAuth2AuthorizedClient bob =
            store.loadAuthorizedClient("reports", "bob");

        assertNotNull(alice);
        assertNotNull(bob);
        assertEquals("alice-access-demo",
            alice.getAccessToken().getTokenValue());
        assertEquals("bob-access-demo",
            bob.getAccessToken().getTokenValue());
        assertEquals("alice", alice.getPrincipalName());
        assertEquals("bob", bob.getPrincipalName());
        assertNull(store.loadAuthorizedClient("reports", "charlie"));
    }

    @Test
    void sameUserHasDifferentClientsForDifferentRegistrations() {
        store.saveAuthorizedClient(
            ClientFixtures.client(reports, "alice", "alice-reports"),
            ClientFixtures.principal("alice"));
        store.saveAuthorizedClient(
            ClientFixtures.client(calendar, "alice", "alice-calendar"),
            ClientFixtures.principal("alice"));

        assertEquals("alice-reports",
            store.<OAuth2AuthorizedClient>loadAuthorizedClient(
                    "reports", "alice")
                .getAccessToken().getTokenValue());
        assertEquals("alice-calendar",
            store.<OAuth2AuthorizedClient>loadAuthorizedClient(
                    "calendar", "alice")
                .getAccessToken().getTokenValue());
        assertNull(store.loadAuthorizedClient("calendar", "bob"));
    }

    @Test
    void removingAliceDoesNotRemoveBob() {
        store.saveAuthorizedClient(
            ClientFixtures.client(reports, "alice", "alice-access"),
            ClientFixtures.principal("alice"));
        store.saveAuthorizedClient(
            ClientFixtures.client(reports, "bob", "bob-access"),
            ClientFixtures.principal("bob"));

        store.removeAuthorizedClient("reports", "alice");

        assertNull(store.loadAuthorizedClient("reports", "alice"));
        assertEquals("bob-access",
            store.<OAuth2AuthorizedClient>loadAuthorizedClient(
                    "reports", "bob")
                .getAccessToken().getTokenValue());
    }
}
```

These three test cases prove:

1. **Same registration, different principals:** saving Alice's client does not overwrite or leak to Bob.
2. **Same principal, different registrations:** a token used for `calendar` is not returned when looking up `reports`.
3. **Removal by key pair:** removing `(reports, alice)` does not affect `(reports, bob)`.

`getTokenValue()` calls are used **only in test assertions**. Never write a production endpoint returning tokens to verify state. A worthwhile variation is logging Alice in across two separate sessions: with this service, if the same `principalName` and `registrationId` are used, **both sessions can read the same authorized client**. That is a property of *per-user* storage, not a test bug.

## 5. Testing Isolation by HttpSession

`HttpSessionOAuth2AuthorizedClientRepository` stores the client inside the request's session. It is useful when an authorized client should be scoped to a single session, yet you must test both **two separate sessions** and **switching principals within the same session**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.web.HttpSessionOAuth2AuthorizedClientRepository;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class SessionRepositoryIsolationTest {
    private final ClientRegistration reports =
        ClientFixtures.registration("reports");
    private final HttpSessionOAuth2AuthorizedClientRepository repository =
        new HttpSessionOAuth2AuthorizedClientRepository();

    @Test
    void separateSessionsDoNotSeeEachOthersAuthorizedClients() {
        MockHttpServletRequest requestAlice = new MockHttpServletRequest();
        MockHttpServletRequest requestBob = new MockHttpServletRequest();

        repository.saveAuthorizedClient(
            ClientFixtures.client(reports, "alice", "alice-session-token"),
            ClientFixtures.principal("alice"),
            requestAlice, new MockHttpServletResponse());

        assertNotNull(repository.loadAuthorizedClient(
            "reports", ClientFixtures.principal("alice"), requestAlice));
        assertNull(repository.loadAuthorizedClient(
            "reports", ClientFixtures.principal("bob"), requestBob));

        repository.saveAuthorizedClient(
            ClientFixtures.client(reports, "bob", "bob-session-token"),
            ClientFixtures.principal("bob"),
            requestBob, new MockHttpServletResponse());

        assertEquals("alice-session-token",
            repository.<OAuth2AuthorizedClient>loadAuthorizedClient(
                    "reports", ClientFixtures.principal("alice"),
                    requestAlice)
                .getAccessToken().getTokenValue());
        assertEquals("bob-session-token",
            repository.<OAuth2AuthorizedClient>loadAuthorizedClient(
                    "reports", ClientFixtures.principal("bob"), requestBob)
                .getAccessToken().getTokenValue());
    }

    @Test
    void sameSessionRetainsAuthorizedClientAcrossRequests() {
        MockHttpServletRequest first = new MockHttpServletRequest();
        repository.saveAuthorizedClient(
            ClientFixtures.client(reports, "alice", "alice-session-token"),
            ClientFixtures.principal("alice"),
            first, new MockHttpServletResponse());

        MockHttpSession session = (MockHttpSession) first.getSession(false);
        assertNotNull(session);

        MockHttpServletRequest next = new MockHttpServletRequest();
        next.setSession(session);

        OAuth2AuthorizedClient loaded = repository.loadAuthorizedClient(
            "reports", ClientFixtures.principal("alice"), next);
        assertNotNull(loaded);
        assertEquals("alice-session-token",
            loaded.getAccessToken().getTokenValue());
    }
}
```

To simulate **two independent HTTP requests in the same session**, create a new request and assign the same `MockHttpSession`. Reusing the exact same request object might miss failures in restoring session data on subsequent requests.

### Important pitfall: same session, switched account

`HttpSessionOAuth2AuthorizedClientRepository` keys storage primarily by session and `registrationId`. It **does not automatically enforce a rule that "the client's `principalName` must match the current principal"** when reading. Thus, with a session already holding Alice's authorized client, if a subsequent request uses the same session with principal Bob, loading by the same `registrationId` risks returning the stale client.

In a test environment, you can demonstrate this behavior:

```java
// After saving Alice's authorized client on request 'first':
MockHttpSession shared = (MockHttpSession) first.getSession(false);
MockHttpServletRequest switchedUserRequest = new MockHttpServletRequest();
switchedUserRequest.setSession(shared);

OAuth2AuthorizedClient found = repository.loadAuthorizedClient(
    "reports", ClientFixtures.principal("bob"), switchedUserRequest);

// This is what to catch, NOT a safe policy:
assertEquals("alice", found.getPrincipalName());
```

This snippet illustrates a property of the session-backed repository; it is **not a safe application expectation**. Keep sessions bound to a single identity, rotate/invalidate sessions when appropriate, clear old OAuth2 data upon account switching, and/or use a repository that enforces ownership checks. Do not rely on `HttpSession` alone as proof that the current user owns the access token.

## 6. Branching by Authenticated Subject: AuthenticatedPrincipal Repository

When an application needs to **isolate authorized clients by principal**, one built-in option is `AuthenticatedPrincipalOAuth2AuthorizedClientRepository`. For authenticated requests, it delegates to `OAuth2AuthorizedClientService` to look up by `(registrationId, principalName)`. For anonymous requests, it uses a fallback repository, defaulting to `HttpSessionOAuth2AuthorizedClientRepository`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.oauth2.client.InMemoryOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.AuthenticatedPrincipalOAuth2AuthorizedClientRepository;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class AuthenticatedPrincipalRepositoryTest {
    private final ClientRegistration reports =
        ClientFixtures.registration("reports");
    private final OAuth2AuthorizedClientService store =
        new InMemoryOAuth2AuthorizedClientService(
            new InMemoryClientRegistrationRepository(reports));
    private final AuthenticatedPrincipalOAuth2AuthorizedClientRepository repository =
        new AuthenticatedPrincipalOAuth2AuthorizedClientRepository(store);

    @Test
    void bobCannotLoadAlicesAuthorizedClientEvenWithSameSession() {
        MockHttpServletRequest sameSession = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        repository.saveAuthorizedClient(
            ClientFixtures.client(reports, "alice", "alice-access-demo"),
            ClientFixtures.principal("alice"), sameSession, response);

        assertNotNull(repository.loadAuthorizedClient(
            "reports", ClientFixtures.principal("alice"), sameSession));
        assertNull(repository.loadAuthorizedClient(
            "reports", ClientFixtures.principal("bob"), sameSession));

        repository.saveAuthorizedClient(
            ClientFixtures.client(reports, "bob", "bob-access-demo"),
            ClientFixtures.principal("bob"), sameSession, response);

        OAuth2AuthorizedClient bob = repository.loadAuthorizedClient(
            "reports", ClientFixtures.principal("bob"), sameSession);
        assertEquals("bob-access-demo", bob.getAccessToken().getTokenValue());
    }
}
```

The point to confirm is that **Bob initially receives `null`**, even though the request passes the same session. This directly tests the per-principal isolation policy. Only after Bob receives his own grant does an authorized client exist for Bob.

Do not assume anonymous and authenticated users always share the same store: the anonymous branch of this repository goes through the session mechanism. When transitioning from anonymous to authenticated, or upon logging out and back in as someone else, check the application's cleanup logic and session management behavior.

## 7. Verifying Through MockMvc: Two Principals Going Through HTTP

Repository unit tests do not yet confirm that the controller actually retrieves the authorized client according to the current `Authentication`. To test the HTTP path, build an endpoint returning only non-sensitive information about the authorized client and use `MockMvc` to send requests with different principals.

Demo controller:

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ClientStatusController {
    private final OAuth2AuthorizedClientRepository authorizedClients;

    ClientStatusController(OAuth2AuthorizedClientRepository authorizedClients) {
        this.authorizedClients = authorizedClients;
    }

    @GetMapping("/api/client-status")
    ResponseEntity<Map<String, String>> status(
            Authentication authentication, HttpServletRequest request) {

        OAuth2AuthorizedClient client = authorizedClients.loadAuthorizedClient(
            "reports", authentication, request);
        if (client == null) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok(Map.of(
            "registration", client.getClientRegistration().getRegistrationId(),
            "owner", client.getPrincipalName()
        ));
    }
}
```

This endpoint is strictly for the exercise and **does not return access/refresh tokens**. Each call takes the current `Authentication` and passes it to the repository. If the application hardcoded a fixed `principalName` or accidentally reused the previous call's authorized client, the Alice/Bob test must catch it.

Configure a `@TestConfiguration` for the slice test:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.InMemoryOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.AuthenticatedPrincipalOAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;
import org.springframework.security.web.SecurityFilterChain;

@TestConfiguration(proxyBeanMethods = false)
class ClientStatusTestConfig {
    @Bean
    ClientRegistrationRepository clientRegistrationRepository() {
        return new InMemoryClientRegistrationRepository(
            ClientFixtures.registration("reports"));
    }

    @Bean
    OAuth2AuthorizedClientService authorizedClientService(
            ClientRegistrationRepository registrations) {
        return new InMemoryOAuth2AuthorizedClientService(registrations);
    }

    @Bean
    OAuth2AuthorizedClientRepository authorizedClientRepository(
            OAuth2AuthorizedClientService store) {
        return new AuthenticatedPrincipalOAuth2AuthorizedClientRepository(store);
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/client-status").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The HTTP test uses `spring-security-test`'s `user(...)` to mock an authenticated principal and ensure the filter chain runs. `user(...)` only creates the test identity; the real repository determines whether an authorized client exists:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(ClientStatusController.class)
@Import(ClientStatusTestConfig.class)
class ClientStatusMockMvcTest {

    @Autowired MockMvc mvc;
    @Autowired OAuth2AuthorizedClientRepository repository;
    @Autowired ClientRegistrationRepository registrations;

    @Test
    void sameHttpSessionStillSeparatesAliceFromBob() throws Exception {
        MockHttpSession session = new MockHttpSession();
        MockHttpServletRequest setup = new MockHttpServletRequest();
        setup.setSession(session);

        repository.saveAuthorizedClient(
            ClientFixtures.client(
                registrations.findByRegistrationId("reports"),
                "alice", "alice-access-demo"),
            ClientFixtures.principal("alice"),
            setup, new MockHttpServletResponse());

        mvc.perform(get("/api/client-status")
                .session(session).with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("alice"));

        mvc.perform(get("/api/client-status")
                .session(session).with(user("bob")))
            .andExpect(status().isNotFound());
    }

    @Test
    void anonymousUserCannotReachStatusEndpoint() throws Exception {
        mvc.perform(get("/api/client-status"))
            .andExpect(status().isUnauthorized());
    }
}
```

With the sample `httpBasic()` config, anonymous requests receive `401`. Bob, who is authenticated yet has no authorized client, receives `404` **per the demo controller's chosen contract**; a real application might instead redirect to start an OAuth2 authorization flow, return `403`, or produce another business response. Distinguish **"no token for Bob"** from **"Bob is not authenticated"**.

To test separate sessions through MockMvc, create two distinct `MockHttpSession` objects and never reuse one between Alice and Bob. To catch bugs that reuse the previous request's identity, intentionally send Alice and then Bob in the same session as in the test above. Asserting only Alice's `200` would miss data-leakage bugs.

## 8. `oauth2Client()`, `oauth2Login()`, and Post-Processor Limits

`spring-security-test` offers two convenient tools serving two distinct problems:

- `oauth2Login()` creates a mock `OAuth2AuthenticationToken` and `OAuth2User`; suited for testing controllers after OAuth2 login.
- `oauth2Client("reports")` creates a mock `OAuth2AuthorizedClient` attached to the request's mock repository; suited for endpoints using `@RegisteredOAuth2AuthorizedClient`.

Simple example per the Spring Security docs:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Client;

mvc.perform(get("/api/report-preview").with(oauth2Client("reports")))
    .andExpect(status().isOk());
```

This snippet **does not prove isolation of authorized clients across two requests, two users, or two sessions**. The post-processor can provide the right test token for a single request even if the production repository has a storage-key bug or uses the wrong principal. To prove persistent, isolated storage, combine tests with `saveAuthorizedClient` / `loadAuthorizedClient` on the real repository as shown earlier, or integration tests using real sessions and storage.

`@WithMockUser` does not create an `OAuth2AuthorizedClient` either; it only creates an `Authentication`. For tests where a controller depends on `@RegisteredOAuth2AuthorizedClient`, supply an authorized client or run the full token-managed flow. Do not use a mock access token to conclude that authorization code exchange or token refresh was genuinely handled.

## 9. Boundary Test Matrix

| Scenario | Storage Key / Boundary | Expectation |
| --- | --- | --- |
| Alice and Bob, both `reports`, per-principal service | Different `principalName` | Each gets only their own token |
| Alice has `reports` and `calendar` | Different `registrationId` | Tokens of the two providers are never mixed |
| Bob has not authorized `reports` | `(reports, bob)` does not exist | Returns `null` or authorization path, never Alice's token |
| Two different HTTP sessions, session repository | Different sessions | Neither sees the other session's data |
| Same session, switch Alice → Bob, session repository | Same session | Risk of seeing Alice's client; must have preventive mechanisms |
| Same session, switch Alice → Bob, per-principal repository | Different principals | Bob cannot read Alice's token |
| Alice across two sessions, per-principal service | Same `principalName` | Can share the authorized client by design |
| Delete Alice's authorized client | `(reports, alice)` | Bob keeps his client intact |
| Anonymous request to login-required API | No valid authentication | Returns `401`/redirect per entry point |

Beyond `load`, also test **`save`**, **`remove`**, token replacement/refresh, and post-logout operations. A test checking only a single `load` can miss bugs that save under the wrong user, overwrite entries, or fail to evict tokens.

## 10. Mistakes That Easily Leak Authorized Clients

### Using a cache key containing only registrationId

Example with broken data scoping:

```java
Map<String, OAuth2AuthorizedClient> cache = new HashMap<>();
cache.put(client.getClientRegistration().getRegistrationId(), client);
```

If this cache is shared across all accounts, Alice's token will be overwritten or misread by Bob. When storing per principal, the key must include **both the registration ID and the owning subject**; when storing per session, the key must live inside the right session with an account-switching policy.

### Using a shared technical principal for user-scoped grants

In an authorization code flow granted *per user*, always saving under `principalName="system"` lets everyone see the same stored entry. Conversely, for **client credentials** not tied to an end user, a shared technical principal can be intentional because the token represents the application. Distinguish **application tokens** from **tokens issued on a user's behalf** before choosing a storage key.

### Misunderstanding logout

Logout can clear `SecurityContext` and invalidate the session, yet that does not automatically delete every access/refresh token stored in `OAuth2AuthorizedClientService` or revoke them at the issuer. If the product requirement is "on logout, never reuse the user's tokens", design cleanup with `removeAuthorizedClient` appropriately and consider provider token revocation. Then write tests verifying `loadAuthorizedClient` no longer returns the removed data.

### Forgetting boundaries between tenants

In multi-tenant applications where the same `principalName` can exist in two tenants, `(registrationId, principalName)` may not suffice to isolate business data. Use a normalized, system-wide unique identifier, such as a combination of tenant + issuer + subject per your application's authentication design. Never assume system-wide uniqueness from an email or display name alone.

### Passing the wrong token in WebClient

When using an OAuth2-enabled `WebClient`, verify requests pull the authorized client of the **current principal**. Especially avoid default configurations attaching one user's authorized client to every outgoing request if code can run under multiple accounts. When testing outbound HTTP, use a mock downstream server or mock exchange to confirm tokens chosen for Alice and Bob differ, and **never log real tokens**.

## 11. Equivalent Implementation on Reactive WebFlux

In WebFlux, the matching types are `ReactiveOAuth2AuthorizedClientService`, `ServerOAuth2AuthorizedClientRepository`, `AuthenticatedPrincipalServerOAuth2AuthorizedClientRepository`, and `WebSessionServerOAuth2AuthorizedClientRepository`. The principles mirror Servlet: the service looks up by principal, while the session repository stores authorized clients per web session.

Reactive service test example:

```java
import org.springframework.security.oauth2.client.InMemoryReactiveOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryReactiveClientRegistrationRepository;
import reactor.test.StepVerifier;

ReactiveClientRegistrationRepository registrations =
    new InMemoryReactiveClientRegistrationRepository(
        ClientFixtures.registration("reports"));

InMemoryReactiveOAuth2AuthorizedClientService store =
    new InMemoryReactiveOAuth2AuthorizedClientService(registrations);

store.saveAuthorizedClient(
        ClientFixtures.client(ClientFixtures.registration("reports"),
            "alice", "alice-reactive-token"),
        ClientFixtures.principal("alice"))
    .block();

StepVerifier.create(
        store.loadAuthorizedClient("reports", "bob"))
    .verifyComplete(); // Does not emit Alice's authorized client.

StepVerifier.create(
        store.<OAuth2AuthorizedClient>loadAuthorizedClient(
            "reports", "alice"))
    .expectNextMatches(client ->
        "alice-reactive-token".equals(
            client.getAccessToken().getTokenValue()))
    .verifyComplete();
```

This snippet uses `StepVerifier`, so `reactor-test` is required in test dependencies. With `WebTestClient`, construct two separate `WebSession` instances and test loading clients over HTTP for each principal. The `mockOAuth2Login()` helper mocks identity, yet likewise does not prove the repository isolates tokens across multiple requests.

## 12. Self-Verification Practice Exercise

Build an API `GET /api/drive/files` using client `drive`, then:

1. Save `drive` authorized clients for Alice and Bob with two different fixture access tokens; verify each user can only read their own token.
2. Add a `calendar` client for Alice; verify querying `drive` never returns `calendar` by mistake.
3. Use two separate `MockHttpSession` instances and `HttpSessionOAuth2AuthorizedClientRepository`; confirm data in session A does not appear in session B.
4. Intentionally reuse a session while switching principal from Alice to Bob; observe the result and explain why owner checks or session rotation/invalidation are needed upon account switching.
5. Repeat the scenario with `AuthenticatedPrincipalOAuth2AuthorizedClientRepository`, confirming Bob does not see Alice's client.
6. After logout or permission revocation, call `removeAuthorizedClient` for the right subject; reloading must return `null` for Alice without affecting Bob.
7. Add a MockMvc case through the HTTP endpoint: Alice retrieves her own authorized client status; Bob receives a no-client status; anonymous requests are blocked.

**Success criteria:** clearly distinguish `ClientRegistration`, `OAuth2AuthorizedClient`, `OAuth2AuthorizedClientService`, and `OAuth2AuthorizedClientRepository`; know when data is keyed by `principalName` versus `HttpSession`; prove via tests that tokens are never cross-used across users, registrations, or sessions; and determine the right behavior when a token does not exist, when switching accounts, and when revoking permissions.

### References

- [Spring Security — OAuth2 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): `ClientRegistration`, `OAuth2AuthorizedClient`, and stores.
- [Spring Security — Testing OAuth2 Clients with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `oauth2Client()`, `oauth2Login()`, and mock authorized clients.
- [OAuth2AuthorizedClientService Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/OAuth2AuthorizedClientService.html): save, load, and remove operations by `registrationId` and `principalName`.
- [AuthenticatedPrincipalOAuth2AuthorizedClientRepository Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/web/AuthenticatedPrincipalOAuth2AuthorizedClientRepository.html): how repositories are chosen for authenticated and anonymous principals.
- [HttpSessionOAuth2AuthorizedClientRepository Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/web/HttpSessionOAuth2AuthorizedClientRepository.html): mechanism for storing authorized clients in the session.
