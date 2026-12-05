# Repository or Service Storing Authorized Clients in Spring Security

In an OAuth2 Client application, logging in successfully or obtaining an access token is only part of the problem. The application also needs to know **which client registration the token belongs to**, **which principal it was issued on behalf of**, **whether it remains stored for subsequent requests**, and **when it is removed or updated**. Spring Security uses `OAuth2AuthorizedClient` to represent this information; the `OAuth2AuthorizedClientRepository` and `OAuth2AuthorizedClientService` interfaces provide the mechanisms to access, save, and remove authorized clients.

In the **SPRING_SECURITY_TESTING** module, this topic connects directly to verifying authentication, authorization, and HTTP protection using `spring-security-test`. Learners need to know when to test real storage, when to use `oauth2Client()` or `mockOAuth2Client()` to set up a token scenario, and why testing with `@WithMockUser`, `oauth2Login()`, or mock JWTs alone is not enough to prove a token was stored accurately.

## 1. What Is an Authorized Client?

`ClientRegistration` describes a client application registered with an authorization server, such as `registrationId=reports`, `clientId`, authorization/token endpoints, and grant type. Once the client is issued a token, `OAuth2AuthorizedClient` holds the information tied to that authorization:

| Component | Role |
| --- | --- |
| `ClientRegistration` | Identifies the OAuth2 client and provider configuration to which the token belongs |
| `principalName` | Identity associated with the authorized client, such as `alice` |
| `OAuth2AccessToken` | Token used by the application to call external APIs; has value, token type, validity period, and scopes |
| `OAuth2RefreshToken` (optional) | Token used to request a new access token when supported by the grant/provider |

For example, a reporting application allows user Alice to connect to an accounting API:

~~~text
registrationId = reports
principalName  = alice
accessToken    = access-alice-test
refreshToken   = refresh-alice-test

registrationId = reports
principalName  = bob
accessToken    = access-bob-test
refreshToken   = refresh-bob-test
~~~

The two authorized clients share the same `registrationId` but belong to **two different principals**, so Alice's access token must never be returned by mistake when Bob makes a request. In multi-user systems, this is a boundary that must be explicitly tested.

**An authorized client is distinct from SecurityContext.** `SecurityContext` holds the current `Authentication` of the user or call. `OAuth2AuthorizedClient` holds the authorization details of the *client application* to call another OAuth2 resource. A logged-in principal does not guarantee that every client registration has a stored authorized client.

**An authorized client is also distinct from ClientRegistration.** A `ClientRegistration` entry can exist as soon as the application starts; only after an authorization flow successfully issues a token is there a corresponding `OAuth2AuthorizedClient` to store.

## 2. Distinguishing Repository and Service

On the **Servlet stack**, the two interfaces have different intended contexts:

| Criterion | `OAuth2AuthorizedClientRepository` | `OAuth2AuthorizedClientService` |
| --- | --- | --- |
| Context | Web flows with `HttpServletRequest` and `HttpServletResponse` | Application-level lookup without requiring a request |
| Lookup key | `clientRegistrationId`, `Authentication`, and request | `clientRegistrationId`, `principalName` |
| Methods | `loadAuthorizedClient`, `saveAuthorizedClient`, `removeAuthorizedClient` | Same three load/save/remove operations, without request parameters |
| Where data can be stored | Session or a delegated mechanism | Memory, database, or another implementation |
| Best suited for | Controllers and requests involving an OAuth2 client | Service/application logic, workers, or HTTP-independent operations |

The word "repository" does not mean it always uses a database. For example, `HttpSessionOAuth2AuthorizedClientRepository` stores data in the HTTP session. Conversely, `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` can **delegate to `OAuth2AuthorizedClientService`** when the principal is authenticated, and use session-based storage when the principal is not authenticated. Thus, the same application can use both a repository and a service.

Common implementations:

- `HttpSessionOAuth2AuthorizedClientRepository`: stores authorized clients in the HTTP session; keep the same session when testing consecutive requests.
- `AuthenticatedPrincipalOAuth2AuthorizedClientRepository`: uses a service for authenticated principals and session storage for cases without an authenticated principal.
- `InMemoryOAuth2AuthorizedClientService`: stores by principal and client registration in process memory; convenient for demos/tests and loses data when the process exits.
- `JdbcOAuth2AuthorizedClientService`: stores via JDBC; suitable when the application requires persistent storage with proper schema, permissions, and token-protection policies configured.

The choice depends on how the application uses the OAuth2 client. For user requests in a Servlet application, a repository is convenient because request/session information is available. For scheduled tasks or work outside an HTTP request, a service may fit better.

### Method contracts to understand

~~~java
// Repository: requires HTTP context.
OAuth2AuthorizedClient loadAuthorizedClient(
    String clientRegistrationId,
    Authentication principal,
    HttpServletRequest request);

void saveAuthorizedClient(
    OAuth2AuthorizedClient authorizedClient,
    Authentication principal,
    HttpServletRequest request,
    HttpServletResponse response);

void removeAuthorizedClient(
    String clientRegistrationId,
    Authentication principal,
    HttpServletRequest request,
    HttpServletResponse response);

// Service: identifies stored entry by registrationId and principalName.
OAuth2AuthorizedClient loadAuthorizedClient(
    String clientRegistrationId, String principalName);

void saveAuthorizedClient(
    OAuth2AuthorizedClient authorizedClient,
    Authentication principal);

void removeAuthorizedClient(
    String clientRegistrationId, String principalName);
~~~

The signatures above are simplified for explanation; in the actual API, `loadAuthorizedClient` uses generics returning a subtype of `OAuth2AuthorizedClient`. A `null` result from a Servlet service/repository indicates that no authorized client is stored for that identifier pair.

## 3. Where Does Repository/Service Fit in the OAuth2 Client Flow?

~~~mermaid
flowchart TD
    A["HTTP request or application task"] --> B["OAuth2AuthorizedClientManager"]
    B --> C{"Suitable authorized client already exists?"}
    C -->|Yes| D["Read from Repository/Service"]
    C -->|No| E["OAuth2AuthorizedClientProvider handles grant"]
    D --> F{"Does token need re-issuance / refresh?"}
    F -->|Yes| E
    F -->|No| G["Use access token to call API"]
    E --> H{"Authorization succeeded?"}
    H -->|Yes| I["Save new or updated authorized client"]
    H -->|No| J["Report error / handle removal per policy"]
    I --> G
~~~

`OAuth2AuthorizedClientManager` orchestrates retrieving, issuing, or refreshing an authorized client depending on the grant and `OAuth2AuthorizedClientProvider` configuration. The repository/service **is strictly the storage layer**: calling `loadAuthorizedClient` by itself does not perform HTTP requests to a token endpoint or refresh an access token.

Two key managers on Servlet:

1. `DefaultOAuth2AuthorizedClientManager`: commonly used in an `HttpServletRequest` context, combining `ClientRegistrationRepository` and `OAuth2AuthorizedClientRepository`.
2. `AuthorizedClientServiceOAuth2AuthorizedClientManager`: uses `OAuth2AuthorizedClientService`, suited for tasks running outside Servlet requests when configured with an appropriate authorized client provider.

Usage pattern example:

~~~java
OAuth2AuthorizeRequest request =
    OAuth2AuthorizeRequest.withClientRegistrationId("reports")
        .principal(authentication)
        .build();

OAuth2AuthorizedClient authorizedClient =
    authorizedClientManager.authorize(request);

if (authorizedClient == null) {
    // Not found or unable to issue an authorized client
    // under the scenarios supported by the provider/manager.
    throw new IllegalStateException("Client authorization unavailable");
}
~~~

Do not use a `null` result to conclude with certainty that a token was rejected: unsupported grants, providers, or states can also cause `authorize(...)` not to return an authorized client. Specific failures are usually represented by exceptions and handlers; tests should follow the contract of the configured manager.

### Servlet and Reactive equivalents

| Servlet | Reactive (WebFlux) |
| --- | --- |
| `OAuth2AuthorizedClientRepository` | `ServerOAuth2AuthorizedClientRepository` |
| `OAuth2AuthorizedClientService` | `ReactiveOAuth2AuthorizedClientService` |
| `HttpSessionOAuth2AuthorizedClientRepository` | `WebSessionServerOAuth2AuthorizedClientRepository` |
| `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` | `AuthenticatedPrincipalServerOAuth2AuthorizedClientRepository` |
| `InMemoryOAuth2AuthorizedClientService` | `InMemoryReactiveOAuth2AuthorizedClientService` |
| `OAuth2AuthorizedClientManager` | `ReactiveOAuth2AuthorizedClientManager` |

The Reactive API uses `Mono` instead of synchronous returns and `ServerWebExchange` instead of Servlet request/response. Do not bring `HttpServletRequest` into WebFlux or block reactive threads with `block()` inside request handling logic.

## 4. Creating Test Data for Authorized Clients

To test the storage layer, no live IdP is needed. Tests can construct `ClientRegistration`, access tokens, and refresh tokens with mock values. Example shared fixture for Java tests:

~~~java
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
import org.springframework.security.oauth2.core.OAuth2RefreshToken;

final class AuthorizedClientFixtures {
    private AuthorizedClientFixtures() {}

    static ClientRegistration reports() {
        return ClientRegistration.withRegistrationId("reports")
            .clientId("reports-test-client")
            .clientSecret("test-only-secret")
            .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
            .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
            .authorizationUri("https://idp.example.test/oauth2/authorize")
            .tokenUri("https://idp.example.test/oauth2/token")
            .scope("reports.read")
            .clientName("Reports API")
            .build();
    }

    static Authentication principal(String name) {
        return UsernamePasswordAuthenticationToken.authenticated(
            name, "not-a-real-password",
            List.of(new SimpleGrantedAuthority("ROLE_USER")));
    }

    static OAuth2AuthorizedClient authorizedClient(
            ClientRegistration registration, String name) {
        Instant now = Instant.now();

        OAuth2AccessToken accessToken = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "access-token-for-" + name,
            now.minusSeconds(30),
            now.plusSeconds(600),
            Set.of("reports.read"));

        OAuth2RefreshToken refreshToken = new OAuth2RefreshToken(
            "refresh-token-for-" + name, now.minusSeconds(30));

        return new OAuth2AuthorizedClient(
            registration, name, accessToken, refreshToken);
    }
}
~~~

Values such as `idp.example.test`, `access-token-for-alice`, and `refresh-token-for-alice` are for testing only. Directly constructing an `OAuth2AuthorizedClient` **does not perform** a real authorization and does not prove the token is accepted by the provider's API.

## 5. Testing OAuth2AuthorizedClientService on Servlet

The service's contract is to store by `clientRegistrationId` and `principalName`. In particular, verify isolation between Alice and Bob, updating the same key pair, and removal operations.

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.InMemoryOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;

import static org.assertj.core.api.Assertions.assertThat;

class AuthorizedClientServiceTest {
    private ClientRegistration reports;
    private OAuth2AuthorizedClientService service;

    @BeforeEach
    void setup() {
        reports = AuthorizedClientFixtures.reports();
        service = new InMemoryOAuth2AuthorizedClientService(
            new InMemoryClientRegistrationRepository(reports));
    }

    @Test
    void saveAndLoadForSamePrincipalAndRegistration() {
        Authentication alice = AuthorizedClientFixtures.principal("alice");
        OAuth2AuthorizedClient client =
            AuthorizedClientFixtures.authorizedClient(reports, "alice");

        service.saveAuthorizedClient(client, alice);

        OAuth2AuthorizedClient loaded =
            service.loadAuthorizedClient("reports", "alice");
        assertThat(loaded).isNotNull();
        assertThat(loaded.getPrincipalName()).isEqualTo("alice");
        assertThat(loaded.getClientRegistration().getRegistrationId())
            .isEqualTo("reports");
        assertThat(loaded.getAccessToken().getTokenValue())
            .isEqualTo("access-token-for-alice");
        assertThat(loaded.getRefreshToken()).isNotNull();
    }

    @Test
    void oneUsersAuthorizedClientIsNotAnotherUsersClient() {
        service.saveAuthorizedClient(
            AuthorizedClientFixtures.authorizedClient(reports, "alice"),
            AuthorizedClientFixtures.principal("alice"));

        assertThat(service.loadAuthorizedClient("reports", "bob")).isNull();

        service.saveAuthorizedClient(
            AuthorizedClientFixtures.authorizedClient(reports, "bob"),
            AuthorizedClientFixtures.principal("bob"));

        assertThat(service.loadAuthorizedClient("reports", "alice")
            .getAccessToken().getTokenValue()).isEqualTo("access-token-for-alice");
        assertThat(service.loadAuthorizedClient("reports", "bob")
            .getAccessToken().getTokenValue()).isEqualTo("access-token-for-bob");
    }

    @Test
    void removingOnePrincipalDoesNotRemoveTheOther() {
        service.saveAuthorizedClient(
            AuthorizedClientFixtures.authorizedClient(reports, "alice"),
            AuthorizedClientFixtures.principal("alice"));
        service.saveAuthorizedClient(
            AuthorizedClientFixtures.authorizedClient(reports, "bob"),
            AuthorizedClientFixtures.principal("bob"));

        service.removeAuthorizedClient("reports", "alice");

        assertThat(service.loadAuthorizedClient("reports", "alice")).isNull();
        assertThat(service.loadAuthorizedClient("reports", "bob")).isNotNull();
    }
}
~~~

Each `@BeforeEach` creates a fresh service so tests remain independent. Asserting **fixed token values strictly within a test environment** is valid; in live applications, avoid writing tokens or refresh tokens to logs or test reports.

### What is not tested here?

These service tests only prove saving, loading, and removing by identifier. They **do not run** OAuth2 authorization code exchange, do not call a token endpoint, do not check whether a refresh token is still valid, and do not verify that an external API accepts the access token. Those capabilities belong to manager/provider tests and HTTP flow tests against a simulated authorization server.

When replacing `InMemoryOAuth2AuthorizedClientService` with `JdbcOAuth2AuthorizedClientService`, add integration tests using a test database/schema to verify real save/load/remove, transactions, and data isolation conditions. Tests with an in-memory service alone do not prove the JDBC configuration is correct.

## 6. Testing OAuth2AuthorizedClientRepository Across Two Servlet Requests

For authenticated principals, `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` can delegate storage and retrieval to the service. The following test uses separate request objects to verify the authorized client can still be retrieved with the same `Authentication`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.InMemoryOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.AuthenticatedPrincipalOAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;

import static org.assertj.core.api.Assertions.assertThat;

class AuthorizedClientRepositoryTest {

    @Test
    void authenticatedPrincipalLoadsClientAcrossRequests() {
        ClientRegistration reports = AuthorizedClientFixtures.reports();
        var service = new InMemoryOAuth2AuthorizedClientService(
            new InMemoryClientRegistrationRepository(reports));
        OAuth2AuthorizedClientRepository repository =
            new AuthenticatedPrincipalOAuth2AuthorizedClientRepository(service);

        Authentication alice = AuthorizedClientFixtures.principal("alice");
        OAuth2AuthorizedClient client =
            AuthorizedClientFixtures.authorizedClient(reports, "alice");

        repository.saveAuthorizedClient(
            client, alice,
            new MockHttpServletRequest(), new MockHttpServletResponse());

        OAuth2AuthorizedClient loaded = repository.loadAuthorizedClient(
            "reports", alice, new MockHttpServletRequest());

        assertThat(loaded).isNotNull();
        assertThat(loaded.getPrincipalName()).isEqualTo("alice");
        assertThat(service.loadAuthorizedClient("reports", "alice"))
            .isNotNull();

        Authentication bob = AuthorizedClientFixtures.principal("bob");
        assertThat(repository.loadAuthorizedClient(
            "reports", bob, new MockHttpServletRequest())).isNull();

        repository.removeAuthorizedClient(
            "reports", alice,
            new MockHttpServletRequest(), new MockHttpServletResponse());

        assertThat(service.loadAuthorizedClient("reports", "alice")).isNull();
    }
}
~~~

This is a **repository contract test** that does not pass through `SecurityFilterChain` or MVC endpoints. The fact that two separate `MockHttpServletRequest` instances can read the client demonstrates how `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` delegates to the service for authenticated principals. With `HttpSessionOAuth2AuthorizedClientRepository`, reuse the **same `MockHttpSession`** across subsequent requests; creating a new session prevents retrieving stored data.

If the application uses a custom repository, test the mapping of `principalName`, session keys, namespaces, or tenants. Do not assume all implementations share identical storage behavior.

## 7. MockMvc: Creating an Authorized Client in an HTTP Test

Suppose a controller requires an authorized client for the `reports` registration:

~~~java
@RestController
class ReportsController {

    @GetMapping("/api/reports/connected")
    Map<String, String> connected(
            @RegisteredOAuth2AuthorizedClient("reports")
            OAuth2AuthorizedClient authorizedClient) {
        return Map.of(
            "registrationId",
            authorizedClient.getClientRegistration().getRegistrationId());
    }
}
~~~

In an MVC integration test with the Spring Security filter chain enabled, you can use `SecurityMockMvcRequestPostProcessors.oauth2Client("reports")` to supply a sample authorized client:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ReportsControllerTest {
    @Autowired
    MockMvc mvc;

    @Test
    void controllerCanReceiveAnAuthorizedClientFixture() throws Exception {
        mvc.perform(get("/api/reports/connected")
                .with(user("alice"))
                .with(oauth2Client("reports")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.registrationId").value("reports"));
    }
}
~~~

When a test uses `oauth2Client()`, Spring Security Test prepares a mock authorized client for the request. This test is suitable for checking that the controller receives the right registration, downstream logic, and HTTP permissions when a principal is present. **It does not verify that a real OAuth2 Client executed an authorization code grant, persisted the authorized client into a long-lived service, or successfully refreshed a token.** To test persistence across requests, use the application's real repository/service and read back the stored state in a dedicated test.

`oauth2Login()` is also an important test utility, but its main purpose is to place an `OAuth2AuthenticationToken` and OAuth2 login principal into the test context. An OAuth2-authenticated user **does not implicitly prove** that an authorized client for every registration already exists in storage. Therefore, avoid concluding "the token was saved" solely from:

~~~java
mockMvc.perform(get("/some-secured-page").with(oauth2Login()))
    .andExpect(status().isOk());
~~~

Similarly, `@WithMockUser` only creates a mock `Authentication`, and `jwt()` tests a Resource Server on the **inbound Bearer token receiving side**. Neither replaces testing OAuth2 Client storage on the **token acquisition side for calling external APIs**.

### If you want to test full OAuth2 login and saving the authorized client

An end-to-end or integration test should simulate an authorization server and execute the sequence:

1. Access `/oauth2/authorization/reports` to initiate the authorization request, preserving the session and `state` value.
2. Simulate the authorization server redirecting back to the callback with valid `code` and `state`.
3. Configure a mock token endpoint to return access/refresh tokens; if login requires UserInfo or OIDC, simulate that endpoint and ID token according to configuration as well.
4. Observe the callback request succeeds and verify the stored authorized client via the application's repository/service for the right registration and principal.
5. Send a subsequent request with the same session/principal to confirm the authorized client is still loadable; upon logout or unlinking, verify the corresponding deletion policy.

This is a broader test than `oauth2Client()`. Keep the IdP in tests as a mock HTTP server or dedicated integration environment, and never place production client secrets or tokens in source code.

## 8. ReactiveOAuth2AuthorizedClientService: Saving and Reading with Mono

On WebFlux, the service provides the same save/load/remove semantics, with methods returning `Mono`. You can verify them with `StepVerifier`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.InMemoryReactiveOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.InMemoryReactiveClientRegistrationRepository;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

class ReactiveAuthorizedClientServiceTest {

    @Test
    void saveLoadAndRemoveReactively() {
        ClientRegistration reports = AuthorizedClientFixtures.reports();
        ReactiveOAuth2AuthorizedClientService service =
            new InMemoryReactiveOAuth2AuthorizedClientService(
                new InMemoryReactiveClientRegistrationRepository(reports));

        Authentication alice = AuthorizedClientFixtures.principal("alice");
        OAuth2AuthorizedClient client =
            AuthorizedClientFixtures.authorizedClient(reports, "alice");

        StepVerifier.create(service.saveAuthorizedClient(client, alice))
            .verifyComplete();

        StepVerifier.create(service.loadAuthorizedClient("reports", "alice"))
            .assertNext(loaded -> {
                assertThat(loaded.getPrincipalName()).isEqualTo("alice");
                assertThat(loaded.getAccessToken().getTokenValue())
                    .isEqualTo("access-token-for-alice");
            })
            .verifyComplete();

        StepVerifier.create(service.loadAuthorizedClient("reports", "bob"))
            .verifyComplete(); // Mono.empty: Bob has no authorized client.

        StepVerifier.create(service.removeAuthorizedClient("reports", "alice"))
            .verifyComplete();

        StepVerifier.create(service.loadAuthorizedClient("reports", "alice"))
            .verifyComplete();
    }
}
~~~

The Reactive snippet requires the Spring Security OAuth2 Client libraries and `reactor-test` in test dependencies. `Mono.empty()` on load corresponds to no stored authorized client; `StepVerifier.verifyComplete()` confirms the publisher completes without emitting an item.

### When the repository is bound to WebSession

`ServerOAuth2AuthorizedClientRepository` additionally takes `ServerWebExchange` so it can access the HTTP context. For instance, `WebSessionServerOAuth2AuthorizedClientRepository` stores authorized clients in WebSession; when testing multiple requests with `WebTestClient`, preserve the same client's cookie/session if testing persistence across WebSession.

`AuthenticatedPrincipalServerOAuth2AuthorizedClientRepository` can use `ReactiveOAuth2AuthorizedClientService` for authenticated principals, similar to Servlet. Test the actual implementation your application chooses. A test that only calls the reactive service does not prove cookies, sessions, and `SecurityWebFilterChain` cooperate properly.

Spring Security Test on WebFlux also provides `mockOAuth2Client("reports")` when `WebTestClient` is configured with Spring Security:

~~~java
client.mutateWith(mockOAuth2Client("reports"))
    .get()
    .uri("/api/reports/connected")
    .exchange()
    .expectStatus().isOk();
~~~

Use this helper to test endpoint logic with a mock authorized client already present. It does not go through authorization/token endpoints and does not replace verifying that WebSession or a reactive service persists data across requests. When you need to verify real WebFlux requests with sessions, use the actual test client and repository along with the Spring Security configuration instead of relying solely on mocks.

## 9. Expired Tokens, Refresh, and Removing Authorized Clients

The storage layer only reflects recorded state; it is not responsible for refreshing an access token before `loadAuthorizedClient` returns. Typically an `OAuth2AuthorizedClientManager` together with `OAuth2AuthorizedClientProvider` decides whether a token refresh or a new grant is needed based on configuration and token state.

Scenarios to separate clearly:

| Scenario | Component to Test | What to Observe |
| --- | --- | --- |
| Saving access token the first time | Repository/service | `load` returns the expected registration and principal |
| Fetching another user's token | Repository/service | Never returns the wrong authorized client |
| Expired access token, with refresh token | Manager/provider + mock token endpoint | Refreshes when configured and saves the new token |
| Refresh token rejected | Manager failure handler and storage | Error handled, and client optionally removed per policy |
| Logout | Session/security/logout handler + repository | Authorized client removed according to actual policy |
| Revoking OAuth2 connection | Application logic + repository/service | Client removed for the right principal and registration |
| Application restart | Persistent storage (if any) | Client persists or disappears according to storage design |

**Do not assume logout always deletes every authorized client.** Clearing the session, clearing `SecurityContext`, deleting an authorized client in a database, and revoking a token at an authorization server are separate operations. If business requirements demand removing granted authorizations as well, implement and test that explicitly.

**Do not assume refresh always works.** An authorization grant might not provide a refresh token; provider/manager configuration and token endpoint responses determine the refresh process. A service test checking only that an expired access token *is stored* does not prove the manager will refresh it properly.

In real applications, access and refresh tokens must be protected under data security policies: restrict access to storage, avoid logging tokens, consider encryption for persistent storage, configure TTL/deletion policies, and prevent one principal's access token from leaking to another principal.

## 10. Common Testing Mistakes

**Confusing client registration with authorized client.** Finding `ClientRegistration("reports")` only proves the application has an OAuth2 client configuration, not that a token has been issued to Alice.

**Checking only SecurityContext.** `@WithMockUser("alice")` is enough for many HTTP authorization tests, but it does not automatically add an `OAuth2AuthorizedClient` to a repository or service. Inspect the actual stored entry.

**Assuming every repository stores in a database.** `HttpSessionOAuth2AuthorizedClientRepository` stores in the session; `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` may delegate to a service. Each mechanism must be tested in the appropriate context.

**Not testing tenant/principal isolation.** Asserting only "load is not null" easily misses bugs that return another user's token. Always include negative cases with another principal and another registration when multiple clients exist.

**Using `oauth2Client()` to claim real token persistence.** This helper creates an authorized client for the test request; it does not prove authorization code flows, token exchange, or persistence independent of the test.

**Assuming the repository refreshes tokens automatically.** Refresh is the responsibility of a configured manager/provider. Separate storage tests from token renewal tests so you know where failures occur.

**Concluding all tokens are revoked when deleting a local record.** Removing a local client entry does not necessarily invalidate the access token at the authorization server or target resource server.

**Letting multi-request tests create a new session.** If the application stores by session, reuse the same `MockHttpSession` or WebSession cookie. A new session means a different storage context.

**Mixing Servlet tests with Reactive APIs.** `OAuth2AuthorizedClientRepository` and `ServerOAuth2AuthorizedClientRepository` take different request types; do not try to use `HttpServletRequest` in WebFlux.

**Logging tokens for debugging.** Asserting mock tokens in fixtures is fine, but never put real access tokens, refresh tokens, or client secrets into reports or persistent logs.

## 11. Hands-on Exercises

1. Create `ClientRegistration("reports")` and an authorized client for Alice. Save it to `InMemoryOAuth2AuthorizedClientService`, load it back, and verify the registration, principal, access token, and refresh token.
2. Save another client for Bob with the same registration. Prove `loadAuthorizedClient("reports", "bob")` never returns Alice's token; remove Alice and verify Bob remains.
3. Create `AuthenticatedPrincipalOAuth2AuthorizedClientRepository` backed by the same service. Save using a first `MockHttpServletRequest`, load using a second request with principal Alice; then try principal Bob.
4. Replace it with `HttpSessionOAuth2AuthorizedClientRepository`. Compare results when two requests share the same `MockHttpSession` versus using different sessions.
5. Write an endpoint taking `@RegisteredOAuth2AuthorizedClient("reports")` and test it via `MockMvc` with `oauth2Client("reports")`. Explain why success does not prove the token was issued by an authorization server.
6. Use `InMemoryReactiveOAuth2AuthorizedClientService` and `StepVerifier` to save/load/remove an authorized client. Verify the missing-record case completes with `Mono.empty()`.
7. Simulate an expired access token, then configure `OAuth2AuthorizedClientManager` and a mock token endpoint to test refresh; assert the new token is saved back to storage according to application policy.
8. Write a logout/unlink account integration test and inspect the repository/service afterward. Distinguish deleting a local stored entry from revoking a token at the authorization server.

By the end, learners should be able to answer three distinct questions: **which client registration is in use**, **for which principal and where the authorized client is stored**, and **when the manager acquires or refreshes a token**. Separating these parts enables writing accurate tests from the storage layer up to HTTP on both Servlet and Reactive stacks.
