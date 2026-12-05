# @RegisteredOAuth2AuthorizedClient in Controllers

In a Spring Security application with **OAuth2 Client** support, a controller sometimes needs to use the access token the application obtained from the Authorization Server to call another API. The `@RegisteredOAuth2AuthorizedClient` annotation allows Spring MVC to **inject an `OAuth2AuthorizedClient` directly into a controller method parameter**, rather than manually looking up the token in the session, querying a repository, or rewriting the token acquisition flow.

This lesson belongs to the **OAuth2 Clients** chapter of the **SPRING_SECURITY_TESTING** module. We will understand how the annotation works, configure a Servlet application, write tests with **MockMvc and spring-security-test** using `oauth2Client()`, distinguish it from `oauth2Login()`/`oidcLogin()`, and identify cases involving a wrong client registration, missing scopes, or a missing authorized client. At the end, there is a section connecting this to **WebTestClient** in Reactive and to **JWT/OAuth2/OIDC**.

## 1. Identifying Three Concepts Correctly

When an application both lets users log in and calls APIs on their behalf, at least three objects are easily confused:

| Concept | Role | Example |
| --- | --- | --- |
| `Authentication` / `OAuth2AuthenticationToken` | Identity of the **user currently logged into this application** | Alice logged in via OAuth2 Login |
| `ClientRegistration` | OAuth2 client configuration: registration ID, client ID, grant type, authorization/token URI, requested scopes | Registration ID is `catalog` |
| `OAuth2AuthorizedClient` | Binds a `ClientRegistration`, principal name, and issued access token; may contain a refresh token | Access token for the application to call the Catalog API on Alice's behalf |

The annotation takes the form:

```java
@GetMapping("/client/summary")
ClientSummary summary(
        @RegisteredOAuth2AuthorizedClient("catalog")
        OAuth2AuthorizedClient authorizedClient) {
    // ...
}
```

**`"catalog"` is the `registrationId`**, meaning the configuration name in the Spring application, not an access token, a client ID issued by the OAuth2 provider, or a JWT issuer. Spring Security resolves this parameter via `OAuth2AuthorizedClientArgumentResolver`, integrating with `OAuth2AuthorizedClientManager` to look up or re-authorize the client when appropriate.

An authorized client can carry the following information:

```java
String registrationId =
    authorizedClient.getClientRegistration().getRegistrationId();

String principalName = authorizedClient.getPrincipalName();

OAuth2AccessToken accessToken = authorizedClient.getAccessToken();

Set<String> scopes = accessToken.getScopes();
Instant expiresAt = accessToken.getExpiresAt();

OAuth2RefreshToken refreshToken = authorizedClient.getRefreshToken();
// refreshToken may be null, depending on grant type and token response.
```

This data **should not be returned raw to the browser**. In particular, never write `accessToken.getTokenValue()`, refresh tokens, or client secrets to responses, logs, exception messages, or telemetry.

### The annotation does not equate to login

- `oauth2Login()` authenticates a user based on the OAuth2 Authorization Code flow and typically associates an authorized client with the login session.
- `oauth2Client()` enables the application's ability to manage clients/tokens to call external resources; for instance, a client using `client_credentials` may not represent an end user.
- `@RegisteredOAuth2AuthorizedClient("catalog")` is a way to **retrieve an authorized client in a controller**; the annotation does not by itself verify the user has permission for the endpoint, does not grant every scope to the access token, and does not prove a real token was issued in mock tests.
- `@AuthenticationPrincipal` retrieves the principal of the current authentication; `@RegisteredOAuth2AuthorizedClient` retrieves an authorized client with an access token meant for another API. The two annotations serve different purposes.

## 2. Processing Flow on Servlet

Suppose Alice logs into a web application and then visits a page that uses the Catalog API:

```mermaid
flowchart TD
    A["Browser requests GET /client/summary"] --> B["Spring Security authenticates request"]
    B --> C["Spring MVC inspects annotated parameter"]
    C --> D["OAuth2AuthorizedClientArgumentResolver"]
    D --> E["OAuth2AuthorizedClientManager"]
    E --> F{"Is catalog client authorized?"}
    F -- "Yes and still valid" --> G["Retrieve OAuth2AuthorizedClient from storage"]
    F -- "Missing / needs renewal" --> H["Perform grant or refresh if configuration supports it"]
    H --> G
    G --> I["Inject OAuth2AuthorizedClient into controller"]
    I --> J["Controller uses access token for target API"]
```

The flow above is a conceptual diagram. `OAuth2AuthorizedClientManager` coordinates with `OAuth2AuthorizedClientProvider` and `OAuth2AuthorizedClientRepository` or `OAuth2AuthorizedClientService`. Behavior when a token is absent depends on the grant type, current principal, manager configuration, and error handling. Do not assume every missing-client case returns the same `null`, 401, or 302.

With `authorization_code`, if authorization has not completed, the application may need to redirect the browser through the Authorization Server. With `client_credentials`, the manager can obtain a token for the application without an end user involved. With a refresh token and matching provider, an expired token can be renewed.

**Key testing point:** if a test only supplies a mock authorized client, we verify **how the controller receives and uses that object**. We have not yet verified OAuth2 Authorization Code redirects, code-for-token exchange, real token verification, or refresh tokens against an Authorization Server.

## 3. Spring Boot Servlet Project Configuration

The illustrative example uses Java 17+, Spring Boot 3.x, and Spring Security 6.x, with a `@SpringBootApplication` using MVC and these dependencies:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Declare a registration named `catalog`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          catalog:
            provider: catalog-idp
            client-id: web-catalog-client
            client-secret: ${CATALOG_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: catalog:read,profile
        provider:
          catalog-idp:
            authorization-uri: https://identity.example.test/oauth2/authorize
            token-uri: https://identity.example.test/oauth2/token
            user-info-uri: https://identity.example.test/oauth2/userinfo
            user-name-attribute: sub
```

URLs ending in `.example.test` are for illustration only. For real OAuth2 login, they must be replaced with valid provider endpoints; the client secret must be configured securely. Running a test that uses `oauth2Client()` will **not need to call** these illustrative endpoints.

Declare the security filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ClientSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/client/**").authenticated()
                .anyRequest().denyAll())
            .oauth2Login(Customizer.withDefaults())
            .oauth2Client(Customizer.withDefaults())
            .build();
    }
}
```

In this example, requests to `/client/**` require an accepted `Authentication`. The `oauth2Login` configuration supports interactive login. The `oauth2Client` configuration supports authorized client management. In an application using only `client_credentials`, you can design request authentication and client management separately without necessarily needing OAuth2 Login.

## 4. Controller Receiving an Authorized Client and Returning Only Safe Information

Here is a complete illustrative controller; it returns registration ID, principal, and scopes for easy inspection in tests, and **does not return the token value**:

```java
import java.time.Instant;
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogClientController {

    @GetMapping("/client/summary")
    ClientSummary summary(
            @RegisteredOAuth2AuthorizedClient("catalog")
            OAuth2AuthorizedClient client) {

        OAuth2AccessToken token = client.getAccessToken();

        return new ClientSummary(
            client.getClientRegistration().getRegistrationId(),
            client.getPrincipalName(),
            token.getScopes(),
            token.getExpiresAt());
    }

    @GetMapping("/client/can-read")
    ResponseEntity<String> canRead(
            @RegisteredOAuth2AuthorizedClient("catalog")
            OAuth2AuthorizedClient client) {

        if (!client.getAccessToken().getScopes().contains("catalog:read")) {
            // This is the controller's rule for the outgoing client.
            return ResponseEntity.status(HttpStatus.FORBIDDEN)
                .body("missing catalog:read");
        }
        return ResponseEntity.ok("can-call-catalog");
    }
}

record ClientSummary(
    String registrationId,
    String principalName,
    Set<String> scopes,
    Instant expiresAt) {}
```

The two methods demonstrate two usage patterns:

1. `summary()` shows the annotation resolved the **expected registration ID and principal**. The token is read for metadata without exposing the bearer string externally.
2. `canRead()` checks whether the token **has the scope required by the target API**. The 403 here is a response **explicitly designed by the controller**, distinct from a 403 returned by `SecurityFilterChain` rejecting an authentication that lacks an authority.

For a real REST API, check scopes close to the API call or use an OAuth2 HTTP client mechanism that manages access tokens automatically. The target Resource Server must still perform its own verification and authorization; checking scopes in the controller **does not replace** protection on the target API.

### Registration ID and principal must match

If the application defines:

```yaml
spring.security.oauth2.client.registration:
  catalog: { ... }
  billing: { ... }
```

then `@RegisteredOAuth2AuthorizedClient("catalog")` specifies the `catalog` client. Authorized clients are stored and looked up using the matching registration and principal information. A `billing` client cannot automatically stand in for `catalog`; similarly, a client issued for Alice is not implicitly Bob's access token.

Prefer fixed registration IDs defined by configuration. Do not let users submit arbitrary registration IDs to select sensitive clients without verifying request purpose and permissions.

## 5. MockMvc: Testing the Annotation Directly with oauth2Client()

Spring Security Test provides the `oauth2Client("catalog")` request post-processor. It builds a mock `OAuth2AuthorizedClient` with a `ClientRegistration`, `OAuth2AccessToken`, and principal name, then places it into the mock authorized-client repository for the request. Thus, the controller resolver can find the client without a live Authorization Server.

In the test class below, we use together:

- `user("alice")` to create a valid authentication for the `authenticated()` endpoint;
- `oauth2Client("catalog").principalName("alice")` to attach the authorized client to the **same principal**;
- `accessToken(...)` to control access-token scopes and expiration.

```java
import java.time.Instant;
import java.util.Set;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.hasItem;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CatalogClientControllerTests {

    @Autowired
    MockMvc mvc;

    @Test
    void controllerReceivesCatalogClientForAlice() throws Exception {
        mvc.perform(get("/client/summary")
                .with(user("alice"))
                .with(oauth2Client("catalog")
                    .principalName("alice")
                    .accessToken(token(Set.of("catalog:read", "profile")))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.registrationId").value("catalog"))
            .andExpect(jsonPath("$.principalName").value("alice"))
            .andExpect(jsonPath("$.scopes",
                hasItem("catalog:read")));
    }

    @Test
    void scopeGrantedToAuthorizedClientAllowsCatalogCall()
            throws Exception {
        mvc.perform(get("/client/can-read")
                .with(user("alice"))
                .with(oauth2Client("catalog")
                    .principalName("alice")
                    .accessToken(token(Set.of("catalog:read")))))
            .andExpect(status().isOk())
            .andExpect(content().string("can-call-catalog"));
    }

    @Test
    void missingOutboundScopeIsRejectedByControllerRule()
            throws Exception {
        mvc.perform(get("/client/can-read")
                .with(user("alice"))
                .with(oauth2Client("catalog")
                    .principalName("alice")
                    .accessToken(token(Set.of("profile")))))
            .andExpect(status().isForbidden())
            .andExpect(content().string("missing catalog:read"));
    }

    @Test
    void anonymousRequestCannotEnterProtectedController()
            throws Exception {
        mvc.perform(get("/client/summary"))
            .andExpect(status().is3xxRedirection());
    }

    private static OAuth2AccessToken token(Set<String> scopes) {
        Instant now = Instant.now();

        return new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "test-access-token",
            now.minusSeconds(15),
            now.plusSeconds(600),
            scopes);
    }
}
```

In this security setup with OAuth2 Login and `/client/**.authenticated()`, anonymous requests are typically redirected to the login endpoint. If a system replaces the authentication entry point with HTTP Basic or Bearer, the status for unauthenticated requests may differ, such as 401. In that case, adjust the assertion to match the actual configuration.

What do these tests prove?

| Test | Condition | Expectation | Meaning |
| --- | --- | --- | --- |
| `controllerReceivesCatalogClientForAlice` | `catalog` client, principal Alice, token with read scope | 200, JSON matches registration/principal/scope | Resolver supplies the client to the controller |
| `scopeGrantedToAuthorizedClientAllowsCatalogCall` | Has `catalog:read` | 200 | Scope rule in the controller allows it |
| `missingOutboundScopeIsRejectedByControllerRule` | Only `profile` | 403 | Controller rejects because the issued token lacks the scope |
| `anonymousRequestCannotEnterProtectedController` | No authentication | Redirect to login in the sample config | Filter protects the endpoint before the controller |

**Important distinction:** The 403 in the missing-scope test happens because `canRead()` checked `client.getAccessToken().getScopes()`. It **does not prove** `oauth2Client()` automatically converts those scopes into `GrantedAuthority` entries on the current user. If the requirement is to test Alice's inbound access permissions, test `SecurityContext` and `hasAuthority/hasRole` rules separately.

### Why use the same principal?

The example consistently uses `user("alice")` and `principalName("alice")`. In a real application, the authorized client is looked up using the matching registration and principal; if you accidentally test `user("alice")` while the authorized client has the default principal `user`, you may be testing a different context than intended.

Note clearly that `principalName` is the **name associated with the authorized client**, not the access token value, JWT subject, or OAuth2 client ID.

## 6. Comparing oauth2Client(), oauth2Login(), oidcLogin(), and @WithMockUser

These helpers serve different purposes:

| Helper | Primary Mock Setup | When Appropriate |
| --- | --- | --- |
| `oauth2Client("catalog")` | `OAuth2AuthorizedClient` in the mock repository | Controller takes `@RegisteredOAuth2AuthorizedClient("catalog")`; inspecting token/scopes/registration |
| `oauth2Login()` | Logged-in `OAuth2User` along with a mock authorized client | Controller needs both OAuth2 login and the authorized client from that login |
| `oidcLogin()` | Logged-in `OidcUser` with mock ID token/user info and a mock authorized client | Controller needs OIDC claims, `@AuthenticationPrincipal OidcUser`, and the authorized client |
| `user("alice")` / `@WithMockUser` | Mock Authentication for Alice | Testing roles/authorities and endpoints requiring login; **does not create an OAuth2 authorized client** |
| `jwt()` / `opaqueToken()` | Mock Authentication for inbound Bearer requests | Resource Server authorization checks; does not create an outbound authorized client for a registration |

If you are testing a controller that only takes `@RegisteredOAuth2AuthorizedClient("catalog")`, the clearest expression of intent is `oauth2Client("catalog")`. If you are testing a controller that uses `@AuthenticationPrincipal OidcUser` **and** the authorized client from the login session, `oidcLogin()` is usually more convenient. When using a login helper, configure `ClientRegistration` with a **registration ID matching the annotation**.

Example sketch for an OAuth2 Login test with the `catalog` registration prepared:

```java
ClientRegistration catalogRegistration =
    clientRegistrationRepository.findByRegistrationId("catalog");

mvc.perform(get("/client/summary")
        .with(oauth2Login()
            .clientRegistration(catalogRegistration)))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.registrationId").value("catalog"));
```

In this example, `clientRegistrationRepository` must be a `ClientRegistrationRepository` injected into the test. `oauth2Login()` constructs a mock logged-in user and authorized client, and **does not execute real redirects or authorization code exchanges**.

## 7. Calling an External API from an Authorized Client: Send the Token Only Where Intended

This annotation is useful when a controller needs to call a protected API using the issued token. Below is a short example using `RestClient` on Servlet. Here, `RestClient` is pre-configured and the target endpoint is a trusted configured location:

```java
@RestController
class CatalogProxyController {

    private final RestClient catalogRestClient;

    CatalogProxyController(RestClient.Builder builder) {
        this.catalogRestClient = builder
            .baseUrl("https://catalog-api.example.test")
            .build();
    }

    @GetMapping("/client/items")
    String items(
            @RegisteredOAuth2AuthorizedClient("catalog")
            OAuth2AuthorizedClient client) {

        return catalogRestClient.get()
            .uri("/items")
            .headers(headers -> headers.setBearerAuth(
                client.getAccessToken().getTokenValue()))
            .retrieve()
            .body(String.class);
    }
}
```

The example above illustrates the path of the access token; the token **appears only in the Authorization header of the server-to-server request**, never in the controller response. In real applications, control the target API, timeouts, 401/403 errors, renewal or eviction of rejected tokens, and strictly avoid logging the Authorization header.

In modern Spring Security applications, you can use `RestClient`'s OAuth2 integration via `OAuth2ClientHttpRequestInterceptor` and `OAuth2AuthorizedClientManager`. This centralizes acquiring/updating access tokens instead of each controller handling tokens manually. With `WebClient` on Servlet, `ServletOAuth2AuthorizedClientExchangeFilterFunction` also supports passing a specific `OAuth2AuthorizedClient` to an outbound request.

Testing a proxy controller should **mock the target server/API or HTTP client** to inspect headers and responses, rather than calling the Internet in unit/integration tests. If the HTTP client is configured to auto-refresh tokens, add a dedicated test for refresh or expired-token errors; `oauth2Client()` alone does not prove real token refresh works.

## 8. Missing Client, Wrong Registration ID, and Easy-to-Misunderstand Cases

| Scenario | Issue to Distinguish | Appropriate Test |
| --- | --- | --- |
| `@WithMockUser` without an authorized client | Having authentication does not mean the repository holds an access token | Use `oauth2Client()` or an appropriate mock login |
| Annotation requires `catalog`, test supplies `billing` | Registration mismatch | Verify registration ID and resolver/manager configuration |
| Authenticated principal is Alice, client belongs to Bob | Authorized client belongs to a different principal context | Check principal name; do not reuse another user's client |
| Token has `profile` but lacks `catalog:read` | Client is authorized but lacks scope for the target API | Test scope policy and target API response |
| Access token is expired | Needs reauthorization/refresh per configured provider | Mock manager/token endpoint to test refresh separately |
| Test calls `oauth2Client()` and expects an authorization-code redirect | Helper already pre-populated a mock authorized client | Write separate tests for redirect/token exchange flows |
| Controller returns token string for easy assertions | Leaks bearer credential to unintended clients | Assert only safe metadata or inspect outbound requests on a mock server |
| `client_credentials` client used in a background job | No user request/principal as in MVC | Use `OAuth2AuthorizedClientManager` suited for service context instead of relying on controller annotations |
| Spring MVC does not configure the OAuth2 Client argument resolver | Annotation is not resolved properly | Enable OAuth2 Client support and use proper MVC + Spring Security filter chain |

When an authorized client **does not exist**, multiple behaviors are possible: the manager attempts to re-authorize, starts an authorization code flow, returns an error, or fails to resolve the parameter. The result depends on the grant type and application configuration; do not hardcode assertions like "missing client always gives 401" without observing the HTTP contract.

For `client_credentials`, the token usually represents the application rather than individual users. Token storage may need a stable logical principal at the application level to avoid creating separate authorized clients per user. For request-bound controllers, consider whether that is the right layer to manage tokens for this case.

## 9. Reactive Connection: WebTestClient

In Spring WebFlux, the annotation can also be resolved from `ReactiveOAuth2AuthorizedClientManager`, while the HTTP stack uses `SecurityWebFilterChain`, reactive repositories, and corresponding test helpers. With `WebTestClient`, Spring Security Test supports `mockOAuth2Client("catalog")`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Client;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Login;

// WebTestClient already configured for the WebFlux application:
webTestClient
    .mutateWith(mockOAuth2Login())
    .mutateWith(mockOAuth2Client("catalog"))
    .get()
    .uri("/client/summary")
    .exchange()
    .expectStatus().isOk();
```

This illustrates testing **authorized client resolution** in a Reactive application. Ensure `mockOAuth2Login()` and `mockOAuth2Client("catalog")` attach compatible principals, and configure the route and resolver properly. If you only need to test client resolution on a public route, `mockOAuth2Client("catalog")` alone with suitable security setup may suffice.

When WebFlux calls an external API via `WebClient`, `ServerOAuth2AuthorizedClientExchangeFilterFunction` can accept an authorized client as a request attribute:

```java
// Using WebClient configured with ServerOAuth2AuthorizedClientExchangeFilterFunction:
return webClient.get()
    .uri("https://catalog-api.example.test/items")
    .attributes(
        ServerOAuth2AuthorizedClientExchangeFilterFunction
            .oauth2AuthorizedClient(authorizedClient))
    .retrieve()
    .bodyToMono(String.class);
```

Do not mix `SecurityMockMvcRequestPostProcessors.oauth2Client()` (Servlet) with `SecurityMockServerConfigurers.mockOAuth2Client()` (Reactive); they target two different HTTP and test stacks.

## 10. Hands-on Exercises

1. Write a MockMvc test with `oauth2Client("catalog")` and `user("alice")`, verifying `registrationId`, `principalName`, and scopes appear in the `/client/summary` JSON. Explain why a live Identity Provider is not required.
2. Change only the token scope from `catalog:read` to `profile`. Explain why the request still passes `authenticated()` while `/client/can-read` returns 403 due to controller logic.
3. Try testing `@WithMockUser` without supplying an authorized client. Observe the actual error or path taken by your configuration instead of assuming the outcome. Add `oauth2Client("catalog")` to verify the difference.
4. Change the `registrationId` in the annotation to `billing` while still sending `oauth2Client("catalog")`. Identify which client the manager/repository searches for and why the result changes.
5. Use `oauth2Login().clientRegistration(catalogRegistration)` to simulate OAuth2 Login. Compare the created principal and authorized client with using `user()` plus `oauth2Client()`.
6. Write a controller that calls a mocked `/items` API via `RestClient`. Use a mock HTTP server or mock transport to verify the **outbound** request includes `Authorization: Bearer test-access-token` and the API response does not contain the token.
7. Simulate an expired token. Verify your application's manager behavior with and without a refresh token provider; do not infer from an `oauth2Client()` test that refresh succeeded.
8. Port one scenario to WebFlux and `WebTestClient`, replacing `oauth2Client()` with `mockOAuth2Client()`; explain the differences between the Servlet manager and Reactive manager.

## 11. Key Points to Remember

- **`@RegisteredOAuth2AuthorizedClient("catalog")` resolves an `OAuth2AuthorizedClient` controller parameter.** The string `catalog` is a registration ID, not a client ID or access token.
- **An authorized client is tied to a registration and a principal.** It carries an access token, scopes, expiration, and optionally a refresh token; it is not the same object as `Authentication` or `OidcUser`.
- **`oauth2Client()` is the core testing tool** when you want to test client injection and controller handling logic. `oauth2Login()`/`oidcLogin()` are useful when tests need an OAuth2/OIDC login identity.
- **Scopes of an authorized client do not automatically become user authorities in SecurityContext.** Distinguish outbound scope checks from inbound authorization.
- **Never expose access tokens or client secrets.** Send bearer tokens only to trusted target APIs; use OAuth2 HTTP client integration when token management and refresh are needed.
- **A mock client does not execute real OAuth2 protocols.** Testing redirects, token exchange, refresh, and expired token handling requires corresponding integration tests.

In **SPRING_SECURITY_TESTING**, a good test for this annotation must answer three questions: **which client registration did the controller receive, which principal does that client belong to, and how does the controller use the permissions in the access token?**

### References

- [Spring Security — Authorized Client Features (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html)
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Authorized Client Features (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/authorized-clients.html)
- [Spring Security — Testing OAuth 2.0 with WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
