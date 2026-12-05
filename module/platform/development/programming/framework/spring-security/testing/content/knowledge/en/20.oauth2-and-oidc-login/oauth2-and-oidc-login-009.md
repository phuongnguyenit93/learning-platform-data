# The Role of a Prepared `OAuth2AuthorizedClient` in Tests

When a user logs in via OAuth2 Login or OpenID Connect (OIDC), a Spring Security application typically needs **two related but distinct pieces of data**:

1. **Current identity:** the `Authentication` object in `SecurityContext`, such as an `OAuth2AuthenticationToken` with an `OAuth2User` or `OidcUser` principal. It tells the app who is logged in and which endpoints they may access.
2. **Authorized OAuth2 client:** the `OAuth2AuthorizedClient` object combining client configuration, principal name, **access token**, and optionally refresh token. It lets the application retrieve the issued token to call another API on the user's behalf or under the configured grant.

These two objects often appear together after OAuth2/OIDC Login, but they are not identical. A controller may receive a valid `OidcUser` and still lack an authorized client for the API it needs to call; conversely, an application using `client_credentials` may have an authorized client to call a server-to-server API without an interactive user.

In the **`SPRING_SECURITY_TESTING`** module, the goal is to verify authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive stacks. This lesson focuses on **how to prepare `OAuth2AuthorizedClient` in tests**, using `MockMvc` and `WebTestClient` to verify that controllers read the right client registration, access token, and scopes. We also compare `oauth2Login()`, `oidcLogin()`, `@WithMockUser`, and `SecurityContext` so you know which part each helper simulates.

> Scope: the examples use Spring Security's OAuth2/OIDC **client**, meaning an application that logs users in or calls external APIs. They do not verify JWT signatures for a Resource Server, nor do they perform an authorization code exchange with a real Identity Provider.

## 1. What Does `OAuth2AuthorizedClient` Actually Contain?

In Spring Security, `OAuth2AuthorizedClient` typically has the structure:

```text
OAuth2AuthorizedClient
 ├─ ClientRegistration
 │   ├─ registrationId ("partner-api")
 │   ├─ clientId
 │   ├─ clientSecret (configuration only, never returned to HTTP clients)
 │   ├─ authorizationGrantType
 │   ├─ scopes and endpoint metadata
 │   └─ other configuration values
 ├─ principalName ("alice" or technical principal name)
 ├─ OAuth2AccessToken
 │   ├─ tokenType (Bearer)
 │   ├─ tokenValue (secret, never log or return in responses)
 │   ├─ issuedAt / expiresAt
 │   └─ scopes
 └─ OAuth2RefreshToken (may be null)
```

Three concepts are frequently confused:

| Concept | Which Question Does Its Data Answer? | Example Usage |
| --- | --- | --- |
| `ClientRegistration` | Which provider is the client registered with, what grant does it use, and what are its connection details? | `findByRegistrationId("partner-api")` |
| `OAuth2AuthenticationToken` / `OidcUser` | Who is authenticated on the current request? | `@AuthenticationPrincipal OidcUser user` |
| `OAuth2AuthorizedClient` | Which token does this client registration hold for the corresponding principal? | `authorizedClient.getAccessToken()` |

`ClientRegistration.getScopes()` holds the configured/requested scopes; `OAuth2AccessToken.getScopes()` holds the scopes bound to the **issued access token**. The two sets can differ: a provider may issue fewer permissions than requested. In tests checking **the token's permissions to call a downstream API**, use `authorizedClient.getAccessToken().getScopes()`.

`principalName` identifies the principal with which the authorized client is associated in the store. With the authorization-code flow that is usually the username; with the client-credentials flow it can be a technical identifier. Do not assume every authorized client represents a browser-logged-in user account.

**Access token vs. ID token:** An OIDC `OidcIdToken` describes user authentication details; the `OAuth2AccessToken` inside an authorized client is for accessing authorized resources. Never use an ID token as an API access token unless there is an explicit valid contract for that system.

## 2. How Are Authorized Clients Stored and Looked Up?

Once an OAuth2 client is successfully authorized, Spring Security can store the result in `OAuth2AuthorizedClientRepository`, `OAuth2AuthorizedClientService`, or a storage mechanism suited to the application. `OAuth2AuthorizedClientManager` coordinates retrieving an already-authorized client, authorizing a new one, or re-authorizing depending on the provider/grant and current state.

For Servlet, the typical data flow is:

```mermaid
flowchart TD
    A["ClientRegistration: partner-api"] --> B["OAuth2AuthorizedClientManager"]
    C["Authentication / principalName"] --> B
    B --> D{"Already has authorized client?"}
    D -->|Yes, still valid| E["OAuth2AuthorizedClientRepository / Service"]
    D -->|Not yet or needs re-auth| F["OAuth2AuthorizedClientProvider"]
    F --> G["Token endpoint / authorization grant"]
    G --> H["OAuth2AuthorizedClient"]
    H --> E
    E --> I["Controller / Service / WebClient"]
    I --> J["Call downstream API with access token"]
```

For controllers, Spring Security supports:

```java
@GetMapping("/client/summary")
Map<String, Object> summary(
        @RegisteredOAuth2AuthorizedClient("partner-api")
        OAuth2AuthorizedClient authorizedClient) {
    OAuth2AccessToken token = authorizedClient.getAccessToken();
    return Map.of(
            "registrationId",
            authorizedClient.getClientRegistration().getRegistrationId(),
            "principalName", authorizedClient.getPrincipalName(),
            "scopes", token.getScopes()
    );
}
```

The `@RegisteredOAuth2AuthorizedClient` annotation is handled by Spring Security OAuth2 Client's argument resolution mechanism. It selects the authorized client based on `registrationId` and request context. When testing such a controller, **an appropriate authorized client must be prepared**; otherwise the code may try to initiate OAuth2 authorization or fail to resolve a client for the method parameter.

**User login is not always required:** the same API can be used for client credentials, where the token is issued to the application itself. In the metadata inspection example below, the endpoint is open for calling in tests and uses the prepared authorized client; endpoints used by logged-in users have separate authentication assertions.

## 3. How Does `spring-security-test` Prepare an Authorized Client?

In **Servlet / MockMvc**, the dedicated helper is:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Client;

mockMvc.perform(get("/client/summary")
        .with(oauth2Client("partner-api")));
```

`oauth2Client("partner-api")` creates a test `OAuth2AuthorizedClient` containing:

- A simple `ClientRegistration` with `registrationId` matching the argument.
- A mock `OAuth2AccessToken`, defaulting to scope `read`.
- A default `principalName` (typically `user`).
- A mechanism placing that client into a **mock `OAuth2AuthorizedClientRepository`** so the request can look it up.

For a controller using `@RegisteredOAuth2AuthorizedClient("partner-api")`, the resolver can fetch the prepared client instead of calling an authorization server. This client registration and access token are for testing only, not verified by a real OAuth2 provider. Spring Security also exposes `.accessToken(...)`, `.principalName(...)`, and `.clientRegistration(...)` customizations to simulate the data under test.

### Why Not Just Use `@WithMockUser`?

`@WithMockUser` creates a mock `Authentication` in `SecurityContext`, suitable for testing `authenticated()`, `hasRole()`, or `hasAuthority()` rules. It **does not provide an `OAuth2AuthorizedClient`** holding an access token for downstream APIs. If a controller requires an `OAuth2AuthorizedClient` parameter, a mock user does not satisfy that dependency.

Conversely, `oauth2Client()` prepares an authorized client but **does not automatically make the request an authenticated user**. If the endpoint requires an authenticated user, the test must also prepare a matching `Authentication`, such as via `oauth2Login()`, `oidcLogin()`, or an appropriate `SecurityContext` setup.

## 4. Servlet Example: Controller Reading an Authorized Client

Let's build a sample Java 17+, Spring Boot 3.x, Spring Security 6.x application. Required dependencies:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-oauth2-client
spring-boot-starter-test          (test)
spring-security-test             (test)
```

In other Spring Boot versions, packages/APIs and bean registration may vary; the Java snippets below can be placed into separate files in the application's package.

### 4.1. Creating `ClientRegistrationRepository` for Tests

So that the controller has a registration named `partner-api`, declare the technical configuration **in the demo app or test configuration**. The URLs use the dummy domain `example.test`; no HTTP requests are sent in the mock tests.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.registration
        .ClientRegistration;
import org.springframework.security.oauth2.client.registration
        .ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration
        .InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;

@Configuration
class OAuth2ClientRegistrationConfig {

    @Bean
    ClientRegistrationRepository clientRegistrationRepository() {
        ClientRegistration partner = ClientRegistration
                .withRegistrationId("partner-api")
                .clientId("client-for-tests")
                .clientSecret("secret-for-tests")
                .authorizationGrantType(
                        AuthorizationGrantType.CLIENT_CREDENTIALS)
                .tokenUri("https://id.example.test/oauth2/token")
                .scope("invoices.read", "invoices.write")
                .clientName("Partner API")
                .build();

        return new InMemoryClientRegistrationRepository(partner);
    }
}
```

The `client_credentials` grant in this example shows that an authorized client can be used to call another application API without simulating a browser login. We still simulate a client that **already holds an access token**; this test does not call `tokenUri` or check the client secret. For registrations using `authorization_code`, the configuration also needs an authorization URI, redirect URI, and related metadata.

### 4.2. Enabling OAuth2 Client in the Servlet SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OAuth2ClientSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        // Only open the endpoint for observing mock info.
                        .requestMatchers("/client/summary").permitAll()
                        .anyRequest().authenticated())
                .oauth2Client(Customizer.withDefaults())
                .build();
    }
}
```

This configuration focuses on testing OAuth2 Client. To test an application supporting **OAuth2/OIDC login**, the application also needs `oauth2Login(...)` configured with appropriate client registrations; later sections illustrate that difference clearly.

### 4.3. Controller Returning Non-Sensitive Information

```java
import java.util.Map;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation
        .RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OAuth2ClientSummaryController {

    @GetMapping("/client/summary")
    Map<String, Object> summary(
            @RegisteredOAuth2AuthorizedClient("partner-api")
            OAuth2AuthorizedClient client) {
        OAuth2AccessToken token = client.getAccessToken();
        return Map.of(
                "registrationId",
                client.getClientRegistration().getRegistrationId(),
                "clientId", client.getClientRegistration().getClientId(),
                "principalName", client.getPrincipalName(),
                "scopes", token.getScopes(),
                "tokenType", token.getTokenType().getValue()
        );
    }
}
```

The controller **does not return `token.getTokenValue()`**, refresh tokens, or client secrets. In a real product, do not expose public endpoints revealing unnecessary client metadata; the sample endpoint only serves to inspect what was prepared in the test.

### 4.4. Testing `oauth2Client()` with a Custom Access Token

```java
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.oauth2.client.registration
        .ClientRegistrationRepository;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.hasItem;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PreparedOAuth2ClientMvcTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ClientRegistrationRepository registrations;

    @Test
    void preparedClient_isResolvedWithItsScopes() throws Exception {
        OAuth2AccessToken accessToken = new OAuth2AccessToken(
                OAuth2AccessToken.TokenType.BEARER,
                "test-access-token-value",
                Instant.now().minusSeconds(20),
                Instant.now().plusSeconds(300),
                Set.of("invoices.read")
        );

        mvc.perform(get("/client/summary")
                .with(oauth2Client("partner-api")
                        .clientRegistration(registrations
                                .findByRegistrationId("partner-api"))
                        .principalName("alice")
                        .accessToken(accessToken)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.registrationId")
                        .value("partner-api"))
                .andExpect(jsonPath("$.clientId")
                        .value("client-for-tests"))
                .andExpect(jsonPath("$.principalName")
                        .value("alice"))
                .andExpect(jsonPath("$.scopes",
                        hasItem("invoices.read")))
                .andExpect(jsonPath("$.tokenType")
                        .value("Bearer"));
    }

    @Test
    void defaultPreparedClient_hasDefaultScopeRead() throws Exception {
        mvc.perform(get("/client/summary")
                .with(oauth2Client("partner-api")
                        .clientRegistration(registrations
                                .findByRegistrationId("partner-api"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.principalName")
                        .value("user"))
                .andExpect(jsonPath("$.scopes",
                        hasItem("read")));
    }
}
```

This test class assumes a Spring Boot application with `@SpringBootApplication` scanning the config/controller classes above. For a real application, reuse the application's own configuration and **do not add another `ClientRegistrationRepository` with duplicate registration IDs** if one is already configured in the project.

Analysis of the two cases:

- `oauth2Client("partner-api")` places the client into a mock repository for the request so the `@RegisteredOAuth2AuthorizedClient` resolver supplies the right client.
- `clientRegistration(...)` ensures specific registration data from the repository is used; if you do not need to check a real registration, the helper can construct a simple test registration automatically.
- `principalName("alice")` checks the identity associated with the authorized client. This is a property of the authorized client, **not a way to log in user alice**.
- `accessToken(...)` supplies an access token with the `invoices.read` scope. The controller reads the token's scopes; no call is made to a token endpoint.
- The second test verifies the helper's default data, where the scope is typically `read`; do not assume scopes from `ClientRegistration` automatically become scopes on the mock access token.

If the test runs in a project with additional method security rules, custom argument resolvers, or a special `OAuth2AuthorizedClientManager`, adjust the configuration so the test request resolves through the corresponding repository/manager.

## 5. `oauth2Login()` / `oidcLogin()` Also Prepare an Authorized Client

`spring-security-test` provides other post-processors for a **logged-in identity**:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;

// Logged-in OAuth2User principal, without real redirect/callback.
mvc.perform(get("/account")
        .with(oauth2Login()
                .attributes(attrs -> attrs.put("user_id", "u-101"))));

// OidcUser principal with custom ID token claims.
mvc.perform(get("/account")
        .with(oidcLogin()
                .idToken(token -> token.claim("email",
                        "alice@example.test"))));
```

These two helpers create an `OAuth2AuthenticationToken` and corresponding principal in the request's security context. They also **associate a test `OAuth2AuthorizedClient`** with the principal and store it in the mock `OAuth2AuthorizedClientRepository`. Thus they are useful when a controller needs both `@AuthenticationPrincipal` and `@RegisteredOAuth2AuthorizedClient` after login.

For the test to be accurate, pay attention to the **registration ID**. An authorized client can be retrieved via `@RegisteredOAuth2AuthorizedClient("login-provider")` only if the corresponding registration is prepared. In a system with multiple client registrations (for example, one login client and another client for a billing API), ensure the exact registration is used.

Example handler using both the principal and the authorized client:

```java
import java.util.Map;
import org.springframework.security.core.annotation
        .AuthenticationPrincipal;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation
        .RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OidcAccountController {
    @GetMapping("/account")
    Map<String, Object> account(
            @AuthenticationPrincipal OidcUser user,
            @RegisteredOAuth2AuthorizedClient("login-provider")
            OAuth2AuthorizedClient client) {
        return Map.of(
                "userSub", user.getIdToken().getSubject(),
                "authorizedRegistration",
                client.getClientRegistration().getRegistrationId(),
                "accessTokenScopes",
                client.getAccessToken().getScopes()
        );
    }
}
```

To write an accurate test for this controller, pass `oidcLogin().clientRegistration(loginRegistration)`, where `loginRegistration.getRegistrationId()` is `login-provider`, and configure the application with matching `oauth2Login(...)` / OAuth2 Client settings. If you want to verify exact scopes, pass a registration/principal with suitable data and inspect the authorized client created by the helper.

```java
ClientRegistration loginRegistration =
        registrationRepository.findByRegistrationId("login-provider");

mvc.perform(get("/account")
        .with(oidcLogin()
                .clientRegistration(loginRegistration)
                .idToken(token -> token.claim("sub", "alice"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.userSub").value("alice"))
    .andExpect(jsonPath("$.authorizedRegistration")
            .value("login-provider"));
```

The snippet above is a **test pattern for an OIDC Login configuration**, independent of the `client_credentials` example in section 4: to run it, you need a `login-provider` registration of type `authorization_code` and an application with `oauth2Login()` enabled. Do not substitute the `client_credentials` `partner-api` registration from the previous section for `login-provider`; the two grants serve different scenarios.

### How Does a Login's Authorized Client Differ from the Principal?

In OIDC Login:

| Object | Source and Responsibility | Appropriate Assertions |
| --- | --- | --- |
| `OidcUser` | Logged-in identity, claims from ID token and optionally UserInfo | `user.getIdToken().getSubject()` |
| `OAuth2AuthenticationToken` | Current `Authentication`, principal name, authorities | `authenticated()`, principal/roles |
| `OAuth2AuthorizedClient` | Client's registration, access token, refresh token (if any) | `@RegisteredOAuth2AuthorizedClient`, token scopes, registration ID |

A `.with(oidcLogin())` request does not prove an authorization code was exchanged for a real token, that state/nonce were verified, or that the ID token signature was validated. It only simulates **the outcome after login**. To test real OAuth2/OIDC login callback protection, write integration tests with a mock Authorization Server or a test identity environment.

## 6. Combining Login Authentication with a Client for Another API

An application might use the `login-provider` client for login, and `partner-api` to read invoices. Those are two authorized clients with **different registrations**, even though they may relate to the same user.

In MockMvc, you can prepare each part:

```java
// 1. Create the login identity: usually via oauth2Login()/oidcLogin().
var loggedIn = oidcLogin()
        .idToken(token -> token.claim("sub", "alice"))
        .clientRegistration(loginRegistration);

// 2. Create a separate authorized client used to call the partner API.
var partnerClient = oauth2Client("partner-api")
        .clientRegistration(partnerRegistration)
        .principalName("alice")
        .accessToken(partnerAccessToken);

// Both post-processors are applied to the same request when testing
// an endpoint that needs both Authentication and OAuth2AuthorizedClient.
mvc.perform(get("/account/billing")
        .with(loggedIn)
        .with(partnerClient))
    .andExpect(status().isOk());
```

This is a data-composition pattern for a **custom application endpoint `/account/billing`**. Ensure the registration ID required by the controller matches `partner-api`, the principal name is consistent with the security context, and the repository/manager configuration can look up both clients. If a project has multiple post-processors writing to a mock repository, verify the resolution result directly with assertions rather than assuming every combination behaves identically.

**Common pitfall:** calling only `.with(oidcLogin())` and assuming every `@RegisteredOAuth2AuthorizedClient("partner-api")` automatically gets a token. OIDC Login only creates the authorized client associated with the registration selected for that login; a client for another service must be prepared/authorized separately.

**Distinguishing scopes from authorities:** a `partner-api` token having the `invoices.read` scope for calling a downstream API does not automatically grant `ROLE_ADMIN` or `SCOPE_invoices.read` to the browser user's `Authentication`. Tests for application endpoint authorization must rely on the user's authorities; tests for downstream calling capability must rely on the authorized client's access token and scopes.

## 7. Using an Authorized Client When Calling WebClient

In a Servlet application with OAuth2 Client, an OAuth2-configured `WebClient` can receive an authorized client as a request attribute to use its access token when making outbound HTTP calls.

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

import static org.springframework.security.oauth2.client.web
        .reactive.function.client.ServletOAuth2AuthorizedClientExchangeFilterFunction
        .oauth2AuthorizedClient;

class PartnerInvoiceGateway {
    private final WebClient webClient;

    PartnerInvoiceGateway(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<String> readInvoice(
            OAuth2AuthorizedClient authorizedClient) {
        return webClient.get()
                .uri("/invoices/current")
                .attributes(oauth2AuthorizedClient(authorizedClient))
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

This snippet assumes `webClient` has `ServletOAuth2AuthorizedClientExchangeFilterFunction` configured in its filter chain and an appropriate base URL. If you only build `WebClient.builder().build()` without the OAuth2 filter, setting the attribute **will not automatically add a Bearer header**.

Testing a controller with `oauth2Client()` only proves **the authorized client was resolved and passed into your code**. To confirm the outbound HTTP request carries the expected `Authorization: Bearer ...` header, add a gateway/`WebClient` test using `ExchangeFunction` or an HTTP mock server and inspect the outgoing request. Never call real APIs in standard unit/integration tests.

When a system uses `RestClient` with corresponding OAuth2 configuration, the same principle applies: prepare the right authorized client, verify the mechanism that attaches the token to the request, and test downstream errors separately per the Spring API/version in use.

## 8. WebTestClient: `mockOAuth2Client()` on Reactive

With Spring WebFlux, server-side OAuth2 Client uses `ServerOAuth2AuthorizedClientRepository` and reactive mechanisms. Spring Security Test provides:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Client;

webTestClient
        .mutateWith(mockOAuth2Client("partner-api"))
        .get()
        .uri("/client/summary")
        .exchange()
        .expectStatus().isOk();
```

`mockOAuth2Client("partner-api")` inserts a mock `OAuth2AuthorizedClient` into the Reactive-side test repository so reactive controllers can use `@RegisteredOAuth2AuthorizedClient`. Default data also includes a client registration, access token, and `principalName`; you can customize them with `.accessToken(...)`, `.principalName(...)`, and `.clientRegistration(...)`.

Example with custom scopes:

```java
OAuth2AccessToken token = new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "reactive-access-test",
        Instant.now().minusSeconds(10),
        Instant.now().plusSeconds(300),
        Set.of("invoices.read")
);

webTestClient
        .mutateWith(mockOAuth2Client("partner-api")
                .principalName("alice")
                .accessToken(token))
        .get()
        .uri("/client/summary")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.registrationId").isEqualTo("partner-api")
        .jsonPath("$.principalName").isEqualTo("alice");
```

The `WebTestClient` snippet assumes **Reactive** controllers, security chain, and resolution mechanisms are configured, and that `WebTestClient` has `SecurityMockServerConfigurers.springSecurity()` applied when bound to the application context. Do not mix Servlet `OAuth2AuthorizedClientRepository` with Reactive `ServerOAuth2AuthorizedClientRepository` in the same test.

If a Reactive test needs a mock authenticated login identity, use `mockOAuth2Login()` or `mockOidcLogin()`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

webTestClient
        .mutateWith(mockOidcLogin()
                .idToken(idToken -> idToken.claim("sub", "alice")))
        .get()
        .uri("/account")
        .exchange()
        .expectStatus().isOk();
```

Like MockMvc, the OIDC helper creates a mock identity and the authorized client tied to the login; if the API also requires a second registration, prepare that second client separately. In Reactive tests, also verify that `@RegisteredOAuth2AuthorizedClient` picks the right registration/principal placed in the test repository.

| Servlet / MockMvc | Reactive / WebTestClient | Purpose |
| --- | --- | --- |
| `oauth2Client("id")` | `mockOAuth2Client("id")` | Prepare `OAuth2AuthorizedClient` |
| `oauth2Login()` | `mockOAuth2Login()` | Mock logged-in `OAuth2User` |
| `oidcLogin()` | `mockOidcLogin()` | Mock logged-in `OidcUser` |
| `OAuth2AuthorizedClientRepository` | `ServerOAuth2AuthorizedClientRepository` | Store/look up authorized clients per request |
| `@RegisteredOAuth2AuthorizedClient` | `@RegisteredOAuth2AuthorizedClient` | Inject authorized client into controller method |

## 9. Test Scenarios You Should Include

When an application uses an authorized client solely to call downstream APIs, prioritize clearly observable cases:

| Test Case | Prepared Data | What to Assert |
| --- | --- | --- |
| Exact client registration | `oauth2Client("partner-api")` | Controller receives the right `registrationId` |
| Exact client ID from configuration | `.clientRegistration(realOrTestRegistration)` | `getClientRegistration().getClientId()` matches |
| Token with required scope | `.accessToken(tokenWithInvoicesRead)` | `getAccessToken().getScopes()` contains `invoices.read` |
| Accurate principal name | `.principalName("alice")` | `getPrincipalName()` equals `alice` |
| Login and client sharing one registration | `oidcLogin().clientRegistration(loginRegistration)` | Both `OidcUser` and authorized client resolve |
| Login and client for another service | OIDC login + `oauth2Client("partner-api")` | Downstream client registration and user auth both right |
| Sending bearer token downstream | OAuth2 Gateway/WebClient + HTTP mock server | Outbound request actually carries expected Bearer header |
| Missing/expired token cases | Omit client or use dedicated test provider/manager | Re-authorize/refresh/error follows contract without calling real IdP |

Cases with **missing authorized client** or **expired token** need special care: `OAuth2AuthorizedClientManager` may attempt to re-authorize, obtain a token via grant, or refresh the token. If a test uses real configuration pointing to a token endpoint, "expecting null/401" is not always the actual contract. For such tests, mock the appropriate authorized client manager/provider or the token endpoint HTTP server to clearly observe the application's defined handling branch.

### Counter-Example Test: Right Authentication, Wrong Client

Suppose a controller accepts:

```java
@RegisteredOAuth2AuthorizedClient("partner-api")
OAuth2AuthorizedClient partnerClient
```

If a test only sets up:

```java
mvc.perform(get("/account/billing")
        .with(oidcLogin().clientRegistration(loginRegistration)));
```

then the request simulates **OIDC Login**, without guaranteeing the repository holds an authorized client for `partner-api`. If the application auto-authorizes another client, it may try to call a token endpoint. The fix is to prepare `partner-api` separately or mock the manager per the test's objective.

Conversely, using:

```java
mvc.perform(get("/account/billing")
        .with(oauth2Client("partner-api")));
```

only guarantees the authorized client exists. If `/account/billing` requires an authenticated user via login, the request still needs an appropriate `Authentication`. **Both conditions must be verified independently** when code uses both data sources together.

## 10. Common Pitfalls and How to Handle Them

**Confusing `OAuth2AuthorizedClient` with `OAuth2AuthenticationToken`.** The authorized client carries tokens for accessing resources and registration configuration; the authentication carries the request's identity and authorities. Check where the controller reads each piece of data before choosing a test helper.

**Using `@WithMockUser` to test an access token.** A mock user does not come with an authorized client. Use `oauth2Client()` to prepare a token, or `oidcLogin()/oauth2Login()` if you need the client associated with login.

**Using `oauth2Client()` to claim OIDC login was tested.** The helper does not perform OIDC nonce, state, redirect, token exchange, or ID token validation. To simulate an OIDC principal after login, use `oidcLogin()`; to test the real process, use appropriate integration tests.

**Confusing registration ID with client ID.** `registrationId` is the identifier name in Spring configuration (e.g., `partner-api`); `clientId` is the application ID issued by the provider (e.g., `client-for-tests`). `@RegisteredOAuth2AuthorizedClient("partner-api")` selects by **registration ID**, not by `clientId`.

**Setting scopes only on `ClientRegistration`.** When code reads `getAccessToken().getScopes()`, customize `.accessToken(...)`. Requested scopes and actually granted scopes can differ.

**Mismatched `principalName`.** Authorized clients can be looked up by registration and principal. If login uses `alice` while the client binds `bob`, the test may not reflect a real user's data flow. Choose a `principalName` consistent with the test's purpose.

**Not controlling repository storage.** Post-processors write test data into a mock repository scoped to the request/test. When verifying persistence across multiple requests, sessions, users, refresh tokens, or real storage, write separate integration tests for the repository/manager.

**Using a mock token to claim refresh tokens work.** Preparing an access token via `oauth2Client().accessToken(...)` does not run the OAuth2 refresh flow. To test refresh, test `OAuth2AuthorizedClientManager`/provider with a mock token endpoint or explicitly mock the re-authorization behavior.

**Leaking access tokens.** Test examples may use `test-access-token-value`, yet applications must never put `getTokenValue()`, refresh tokens, or client secrets into responses, logs, or normal assertion failures. Verify scopes, principal, and bearer headers in gateway tests instead of logging real secrets.

**Confusing a client access token with an incoming API bearer token.** On a Resource Server, `Authorization: Bearer ...` is the credential of an **incoming request** and is typically handled by `JwtDecoder`/`OpaqueTokenIntrospector`. In an OAuth2 Client, `OAuth2AuthorizedClient` represents an access token the application **can send outbound**. An application can be both a client and a resource server, yet the two pipelines must be tested separately.

## 11. Exercises and Self-Assessment Checklist

1. **Default test:** use `oauth2Client("partner-api")` to call a controller with `@RegisteredOAuth2AuthorizedClient("partner-api")`. Assert the registration ID, default `principalName`, and scope `read`.
2. **Granted-scope test:** create an `OAuth2AccessToken` with only `invoices.read`, even though the registration requests both `invoices.read` and `invoices.write`. Assert the controller reads the access token's actual scopes.
3. **OIDC login test:** use `oidcLogin().clientRegistration(loginRegistration)` and assert that `OidcUser.getIdToken().getSubject()` has a separate responsibility from `OAuth2AuthorizedClient.getAccessToken().getScopes()`.
4. **Two-registrations test:** combine a `login-provider` login identity with the `partner-api` authorized client to confirm the endpoint does not accidentally use the login app's token.
5. **Outbound test:** use a `WebClient` wired with the OAuth2 filter and a downstream HTTP mock to verify the `Bearer` header actually uses the prepared access token.
6. **Reactive test:** port the scope test to `mockOAuth2Client("partner-api")` with `WebTestClient`, checking that the controller receives the right registration and principal.

When evaluating a test, ask three questions: **Who is logged in?** (`Authentication`), **Which client registration holds a token?** (`OAuth2AuthorizedClient`), and **Was the token actually sent/verified where required?** (integration test with downstream or provider). Having separate assertions for each question keeps tests from conflating identity, tokens, and authorization mechanisms.

### References

- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html), section *Testing OAuth 2.0 Clients*.
- [Spring Security — OAuth2 Client Authorized Client Features](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html).
- [Spring Security — OAuth2 Client Core Interfaces and Classes](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html).
- [Spring Security — Testing OAuth 2.0 with WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html).

A prepared `OAuth2AuthorizedClient` in tests is a **controlled input** for code that consumes OAuth2 tokens. `oauth2Client()` and `mockOAuth2Client()` isolate application logic from the network and Authorization Server; `oauth2Login()` and `oidcLogin()` supply the post-login identity along with an associated authorized client. Choosing the right helper for each responsibility lets tests clearly distinguish **logged in**, **holding an access token for a client**, and **actually completing the full OAuth2/OIDC flow**.
