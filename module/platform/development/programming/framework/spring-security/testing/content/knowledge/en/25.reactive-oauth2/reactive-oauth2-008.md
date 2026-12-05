# mockOAuth2Client with Authorized Client by registrationId

In a Spring WebFlux application with OAuth2 Client support, a controller may need an **access token issued for a specific client registration** to call an external service. Spring Security provides `@RegisteredOAuth2AuthorizedClient("catalog")` to resolve the `OAuth2AuthorizedClient` tied to the `catalog` registration; during testing, `SecurityMockServerConfigurers.mockOAuth2Client("catalog")` lets you inject a mock authorized client into the **WebTestClient** request context.

This lesson belongs to the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and real HTTP protection using `spring-security-test`. It focuses on **WebFlux, WebTestClient, OAuth2AuthorizedClient, principal, and registrationId**, then contrasts with `mockOAuth2Login()`, `mockOidcLogin()`, `mockJwt()`, and how to test real OAuth2/OIDC HTTP flows. The examples use Spring Boot 3.x, Spring Security 6.x, and Java 17+.

## 1. Understanding Exactly What Is Being Mocked

In OAuth2 Client, three concepts serve distinct purposes:

| Object | What Does It Contain? | Example |
| --- | --- | --- |
| `Authentication` | Identity and authorities of the incoming request to the application | Logged-in user `alice` |
| `ClientRegistration` | OAuth2 client configuration: `registrationId`, `clientId`, grant type, provider endpoints | Registration `catalog` with client ID `web-catalog` |
| `OAuth2AuthorizedClient` | A `ClientRegistration`, `principalName`, issued access token, and optional refresh token | Token for reading the Catalog API stored for `alice` |

**`registrationId` is not `clientId`:** `catalog` is the internal key the application uses to look up config under `spring.security.oauth2.client.registration.catalog`; `web-catalog` is the client ID assigned by the Authorization Server. `principalName` is also distinct from both: it identifies the subject attached to the authorized client.

A WebFlux controller might look like:

```java
@GetMapping("/client/catalog")
Mono<ClientView> catalog(
        @RegisteredOAuth2AuthorizedClient("catalog")
        OAuth2AuthorizedClient authorizedClient) {
    return Mono.just(new ClientView(
        authorizedClient.getClientRegistration().getRegistrationId(),
        authorizedClient.getPrincipalName(),
        authorizedClient.getAccessToken().getScopes()));
}
```

When a request is processed, `OAuth2AuthorizedClientArgumentResolver` uses the `ReactiveOAuth2AuthorizedClientManager` infrastructure to resolve the `OAuth2AuthorizedClient`. A real system may look up a saved client via `ServerOAuth2AuthorizedClientRepository` or obtain/refresh a token if the provider supports it. Tests using `mockOAuth2Client` supply a mock authorized client upfront.

### What Does mockOAuth2Client() Create by Default?

As documented in Spring Security, `mockOAuth2Client("catalog")` provides an authorized client with:

- A simple `ClientRegistration` carrying registration ID `catalog`, a test client ID, and a test client secret.
- Default `principalName` of `user`.
- A test `OAuth2AccessToken`, defaulting to scope `read`.

You can customize `principalName(...)`, `accessToken(...)`, and `clientRegistration(...)` to match the data your controller reads. These tokens **are not issued by an Authorization Server**, need no JWT signing, and do not prove a real token is valid.

## 2. Diagram of a Test Request Flow

```mermaid
flowchart TD
    A["WebTestClient: GET /client/catalog"] --> B["springSecurity() and mock WebFlux server"]
    B --> C["mockUser(alice): mock Authentication"]
    C --> D["mockOAuth2Client(catalog)"]
    D --> E["ServerOAuth2AuthorizedClientRepository in mock request"]
    E --> F["OAuth2AuthorizedClientArgumentResolver"]
    F --> G{"Requested registrationId"}
    G -->|"catalog"| H["OAuth2AuthorizedClient for catalog"]
    H --> I["Controller reads principalName, scopes"]
    G -->|"mismatch / missing"| J["Manager handles per real configuration"]
```

The two mutators in the diagram serve two roles:

1. `mockUser("alice")` simulates an authenticated user, letting the request pass `.authenticated()`.
2. `mockOAuth2Client("catalog").principalName("alice")` places an authorized client matching registration `catalog` and principal name `alice`.

**Using `mockOAuth2Client()` alone is not always enough to pass an endpoint requiring authentication**: the authorized client is data for calling an external API, whereas the request's SecurityContext is a separate mechanism. In test cases with `.authenticated()`, supply an appropriate mock identity using `mockUser()`, `mockOAuth2Login()`, or a fitting test authentication helper.

## 3. Preparing a Minimal WebFlux Application

With Gradle and Spring Boot 3.x:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

In an application with `@SpringBootApplication`, declare two OAuth2 client registrations to distinguish `catalog` and `billing`. The example below uses dummy endpoints and is **for training/testing configuration only**, not for connecting to a real provider:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          catalog:
            provider: training-idp
            client-id: web-catalog
            client-secret: test-only-catalog-secret
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: catalog:read
          billing:
            provider: training-idp
            client-id: web-billing
            client-secret: test-only-billing-secret
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: billing:read
        provider:
          training-idp:
            authorization-uri: https://idp.example.test/authorize
            token-uri: https://idp.example.test/token
            user-info-uri: https://idp.example.test/userinfo
            user-name-attribute: sub
```

In real applications, store client secrets in a secret manager or environment variables, and use real provider URLs with HTTPS. The `mockOAuth2Client` tests below perform no token exchange, so they never call these dummy URLs.

`SecurityWebFilterChain` protects the `/client/**` endpoints:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveClientSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/client/**").authenticated()
                .anyExchange().denyAll())
            .oauth2Login(Customizer.withDefaults())
            .oauth2Client(Customizer.withDefaults())
            .build();
    }
}
```

`oauth2Client()` enables authorized-client management infrastructure; `oauth2Login()` enables interactive login via OAuth2. The two mechanisms are related, yet **logging in successfully and holding an authorized client for another registration are two distinct states to verify separately**.

## 4. Controller: Checking Registration, Principal, and Scopes

To avoid leaking bearer tokens, the controller returns only safe metadata. `/client/catalog/check` illustrates a policy: the outgoing client needs `catalog:read` to be permitted to use the Catalog API. This rule is enforced by the controller; the annotation itself **does not decide** whether the access token is permitted to call the target API.

```java
import java.util.Set;

import reactor.core.publisher.Mono;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReactiveClientController {

    @GetMapping("/client/catalog")
    Mono<ClientView> catalog(
            @RegisteredOAuth2AuthorizedClient("catalog")
            OAuth2AuthorizedClient client) {

        return Mono.just(view(client));
    }

    @GetMapping("/client/billing")
    Mono<ClientView> billing(
            @RegisteredOAuth2AuthorizedClient("billing")
            OAuth2AuthorizedClient client) {

        return Mono.just(view(client));
    }

    @GetMapping("/client/catalog/check")
    Mono<ResponseEntity<String>> canReadCatalog(
            @RegisteredOAuth2AuthorizedClient("catalog")
            OAuth2AuthorizedClient client) {

        if (!client.getAccessToken().getScopes().contains("catalog:read")) {
            return Mono.just(ResponseEntity.status(HttpStatus.FORBIDDEN)
                .body("missing catalog:read"));
        }

        return Mono.just(ResponseEntity.ok("catalog-access-ready"));
    }

    private static ClientView view(OAuth2AuthorizedClient client) {
        return new ClientView(
            client.getClientRegistration().getRegistrationId(),
            client.getPrincipalName(),
            client.getAccessToken().getScopes());
    }
}

record ClientView(
    String registrationId,
    String principalName,
    Set<String> scopes) {}
```

Do not create an endpoint returning `client.getAccessToken().getTokenValue()` just to simplify test assertions: an access token is a credential. In real systems, the target Resource Server must still verify the token and its scopes/claims itself; the local check in `canReadCatalog()` is merely an additional guard.

## 5. WebTestClient and mockOAuth2Client by registrationId

For tests to accurately exercise `SecurityWebFilterChain` behavior, build `WebTestClient` from the **WebFlux ApplicationContext** and apply `springSecurity()`. We use `mockUser("alice")` for inbound authentication and `mockOAuth2Client` for the outbound authorized client.

```java
import java.time.Instant;
import java.util.Set;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.hamcrest.Matchers.hasItem;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Client;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveOAuth2ClientTests {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void catalogRegistrationIsResolvedForAlice() {
        client.mutateWith(mockUser("alice"))
            .mutateWith(mockOAuth2Client("catalog")
                .principalName("alice")
                .accessToken(accessToken(Set.of("catalog:read", "profile"))))
            .get().uri("/client/catalog")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.registrationId").isEqualTo("catalog")
            .jsonPath("$.principalName").isEqualTo("alice")
            .jsonPath("$.scopes").value(hasItem("catalog:read"));
    }

    @Test
    void billingRegistrationCanBeResolvedIndependently() {
        client.mutateWith(mockUser("alice"))
            .mutateWith(mockOAuth2Client("billing")
                .principalName("alice")
                .accessToken(accessToken(Set.of("billing:read"))))
            .get().uri("/client/billing")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.registrationId").isEqualTo("billing")
            .jsonPath("$.principalName").isEqualTo("alice")
            .jsonPath("$.scopes").value(hasItem("billing:read"));
    }

    @Test
    void catalogScopeAllowsControllerRule() {
        client.mutateWith(mockUser("alice"))
            .mutateWith(mockOAuth2Client("catalog")
                .principalName("alice")
                .accessToken(accessToken(Set.of("catalog:read"))))
            .get().uri("/client/catalog/check")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("catalog-access-ready");
    }

    @Test
    void missingCatalogScopeIsRejectedByControllerRule() {
        client.mutateWith(mockUser("alice"))
            .mutateWith(mockOAuth2Client("catalog")
                .principalName("alice")
                .accessToken(accessToken(Set.of("profile"))))
            .get().uri("/client/catalog/check")
            .exchange()
            .expectStatus().isForbidden()
            .expectBody(String.class).isEqualTo("missing catalog:read");
    }

    private static OAuth2AccessToken accessToken(Set<String> scopes) {
        Instant now = Instant.now();

        return new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "local-opaque-test-token",
            now.minusSeconds(10),
            now.plusSeconds(600),
            scopes);
    }
}
```

These assertions measure behavior across layers:

- `catalogRegistrationIsResolvedForAlice`: the `"catalog"` annotation receives an authorized client with the right ID, `principalName = "alice"`, and test-supplied scopes.
- `billingRegistrationCanBeResolvedIndependently`: the same setup resolves a different registration via the `"billing"` annotation.
- `catalogScopeAllowsControllerRule`: the token contains the scope required by the controller.
- `missingCatalogScopeIsRejectedByControllerRule`: a token lacking the scope is denied with 403 by the controller, **not** because `mockOAuth2Client` failed token verification.

When `catalog:read` is absent, the inbound request still holds an `Authentication` from `mockUser`; a `WebFilterChain` with `.authenticated()` does not infer that the outbound access token must hold that scope. In the example, 403 is produced by **`canReadCatalog()` logic**.

### Do Not Conflate registrationId with Scopes

`mockOAuth2Client("catalog")` by default does not mean the token was granted `catalog:read`. To test scopes, explicitly provide `accessToken(...)`. Likewise, configuring `ClientRegistration` to request `catalog:read` **does not guarantee** the token inside the authorized client was actually issued that scope: the `OAuth2AccessToken` holds the real scopes used by application logic.

## 6. Using the Application's Real ClientRegistration in Tests

Sometimes you need to verify `clientId`, `authorizationGrantType`, or registration metadata defined in the application. Instead of using the default mock `ClientRegistration`, fetch the configured registration via `ReactiveClientRegistrationRepository`.

Example added to the test class with `client` from section 5:

```java
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.ClientRegistration;

@Autowired
ReactiveClientRegistrationRepository registrations;

@Test
void canUseApplicationClientRegistration() {
    ClientRegistration catalog = registrations
        .findByRegistrationId("catalog")
        .block();

    assertThat(catalog).isNotNull();

    client.mutateWith(mockUser("alice"))
        .mutateWith(mockOAuth2Client()
            .clientRegistration(catalog)
            .principalName("alice")
            .accessToken(accessToken(Set.of("catalog:read"))))
        .get().uri("/client/catalog")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.registrationId").isEqualTo("catalog");
}
```

Additional static import:

```java
import static org.assertj.core.api.Assertions.assertThat;
```

Here, `.clientRegistration(catalog)` preserves the registration ID and configuration details the test wants to verify. This **reads registration metadata from the application**, not from an Authorization Server; `block()` is used inside **test setup** to read pre-configured metadata and must never be copied into a production reactive request pipeline.

You can also customize fields selectively via:

```java
mockOAuth2Client("catalog")
    .clientRegistration(builder -> builder.clientId("custom-client-id"))
```

Use `clientRegistration(ClientRegistration)` when passing a complete object, and `clientRegistration(Consumer<ClientRegistration.Builder>)` when adjusting just a few fields. Both differ from passing an access token: client registration describes **the registered application**, whereas the access token describes **permissions granted during a specific authorization**.

## 7. Mismatched registrationId or Principal Scenarios

Review the table below before writing assertions for negative cases:

| Scenario | What to Verify | How Results Should Be Interpreted |
| --- | --- | --- |
| Controller requests `catalog`, test supplies `catalog` | Selecting the right authorized client | Controller receives the client if principal and repository match |
| Controller requests `catalog`, test supplies only `billing` | Not accidentally reusing another registration's token | Manager may re-initiate authorization or return an error/redirect depending on grant type; **do not hardcode a single status** |
| Inbound user is `alice`, client belongs to `bob` | Isolating authorized clients by principal | Must not accept the wrong client; missing-client behavior depends on configuration |
| `catalog` is configured but not yet authorized | Distinguishing available registration from an issued token | Manager/provider may start authorization-code flow or another grant |
| `catalog` access token lacks `catalog:read` | Outbound scope policy | If controller requires the scope, deny or handle per contract |
| Client token expired | Expiry and refresh handling | Test separately with manager/provider/token endpoint; do not infer from `mockOAuth2Client()` |

A mismatched `registrationId` can trigger a **redirect to the Authorization Server**, because `ReactiveOAuth2AuthorizedClientManager` can start a new flow when an authorized client does not yet exist. If the test environment has no mock Authorization Server, avoid letting requests accidentally reach external network endpoints. Restrict tests to valid mappings as in section 5, or supply an appropriate manager/authorization provider and HTTP fixture when intentionally testing missing-client flows.

You can test registration selection rules in unit tests for the component calling `WebClient`, or use two endpoints `/client/catalog` and `/client/billing` to demonstrate explicit mapping. A test returning `500` due to incomplete test setup is not safe evidence that the application intentionally rejected a wrong client.

### Principal Name Stored in the Authorized Client

`principalName` is the name associated with the authorization grant. When pairing `mockUser("alice")` with `mockOAuth2Client("catalog")`, set `.principalName("alice")` so test data reflects the same user. When using `client_credentials`, this principal is sometimes an application-level logical identity rather than a browser-logged-in user. Principal selection and client caching rules must stay consistent in the design.

## 8. How mockOAuth2Client Differs from mockOAuth2Login, mockOidcLogin, and mockJwt

| WebFlux Helper | Primary Simulation | When Appropriate |
| --- | --- | --- |
| `mockOAuth2Client("catalog")` | Authorized client by registration ID in mock repository | Controllers with `@RegisteredOAuth2AuthorizedClient("catalog")`; testing token metadata, scopes, client selection |
| `mockOAuth2Login()` | Logged-in `OAuth2User`/Authentication and related info | Controllers using `@AuthenticationPrincipal OAuth2User`, testing post-login permissions and behavior |
| `mockOidcLogin()` | Mock `OidcUser` with ID token and claims | Controllers using `OidcUser` or OIDC claims after login |
| `mockUser("alice")` / `@WithMockUser` | Mock Authentication | Testing roles/authorities and endpoints requiring login; does not auto-supply authorized clients for registrations |
| `mockJwt()` | Mock Authentication for Resource Server JWT | Testing authorities/claims on inbound Bearer requests; does not create outbound `OAuth2AuthorizedClient` |
| `mockOpaqueToken()` | Principal/authorities after simulated introspection | Testing Resource Server with opaque tokens assumed valid |

`mockOAuth2Login()` can be used when a test also needs a logged-in OAuth2 principal. However, when a controller needs an **authorized client for a different registration** than the login registration, `mockOAuth2Client("catalog")` makes clear that a separate authorized client must exist in the repository.

Do not use `mockJwt()` to simulate an outbound OAuth2 access token by registrationId. An inbound Resource Server `JwtAuthenticationToken` and an outbound `OAuth2AuthorizedClient` used to call another Resource Server are two different types of data.

## 9. WebClient Calling a Target API with the Resolved Authorized Client

In Reactive apps, Spring Security integrates OAuth2 Client with `WebClient` via `ServerOAuth2AuthorizedClientExchangeFilterFunction`. You can attach the authorized client resolved by a controller to an outbound request so the filter function adds the Bearer token for the target API.

Example HTTP client configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class CatalogWebClientConfig {

    @Bean
    WebClient catalogWebClient(
            ReactiveOAuth2AuthorizedClientManager manager) {
        var oauth2 = new ServerOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

        return WebClient.builder()
            .filter(oauth2)
            .build();
    }
}
```

A controller using the resolved authorized client:

```java
import static org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction.oauth2AuthorizedClient;

@GetMapping("/client/catalog/items")
Mono<String> items(
        @RegisteredOAuth2AuthorizedClient("catalog")
        OAuth2AuthorizedClient client) {

    return catalogWebClient.get()
        .uri("https://catalog-api.example.test/items")
        .attributes(oauth2AuthorizedClient(client))
        .retrieve()
        .bodyToMono(String.class);
}
```

`items()` is an additional method illustrating a controller injected with `WebClient catalogWebClient` and required Spring imports. `catalog-api.example.test` is only a sample API; never make live network calls in unit/integration tests. Use a mock HTTP server or a mock `ExchangeFunction` to verify the **outbound request** carries the `Authorization: Bearer ...` header and does not leak tokens into responses or logs.

Do not enable automatic use of the currently logged-in user's access token for **every** `WebClient` request by default. Specify `oauth2AuthorizedClient(client)` or `clientRegistrationId(...)` intentionally to avoid sending tokens to the wrong service. The mock test in section 5 only tests the controller reading the authorized client; confirming that `WebClient` actually sends the header requires a separate outbound HTTP test.

## 10. Mock Server Tests Differ from Live HTTP Servers

The examples use `bindToApplicationContext(context).apply(springSecurity())`. In this binding mode, mutators can manipulate the mock WebFlux request and mock authorized client repository.

By contrast, `WebTestClient.bindToServer()` sends HTTP to a server listening on a port; `mockOAuth2Client()` **does not transmit a Java OAuth2AuthorizedClient object over HTTP**. To verify a server running in Docker, staging, or `@SpringBootTest(RANDOM_PORT)` over HTTP, complete a real OAuth2 Authorization Code flow, send valid session cookies, or let the server obtain an access token via `client_credentials` from a test Authorization Server.

```text
In-process mock server:
  WebTestClient + mockOAuth2Client("catalog")
           -> mock ServerOAuth2AuthorizedClientRepository
           -> controller receives mock authorizedClient

Server over HTTP:
  WebTestClient + real cookies/headers
           -> server's SecurityWebFilterChain
           -> server's OAuth2 manager + client/token store
           -> controller receives authorizedClient when flow is valid
```

For a Resource Server accepting JWT or opaque tokens, use `mockJwt()` or `mockOpaqueToken()` for fast authorization tests, but include integration tests sending real valid bearer tokens if the goal is verifying signatures/issuer or introspection. For OAuth2/OIDC Login, mock helpers do not replace tests for `state`, callbacks, token endpoints, ID tokens, and `nonce`.

### Comparison with Servlet MockMvc

On Servlet, `SecurityMockMvcRequestPostProcessors.oauth2Client("catalog")` serves a similar purpose: providing a mock authorized client for `@RegisteredOAuth2AuthorizedClient`. However, Servlet controllers use the `OAuth2AuthorizedClientManager` infrastructure and Servlet repositories; Reactive controllers use `ReactiveOAuth2AuthorizedClientManager` and `ServerOAuth2AuthorizedClientRepository`. Do not mix Servlet test helpers with WebFlux or treat `MockMvc` as a drop-in replacement for `WebTestClient`.

## 11. Common Issues

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Controller does not receive `catalog` client | Test attached `billing` or mismatched annotation registrationId | Compare `registrationId` in both annotation and mutator |
| Endpoint redirects despite attached client | Authorized client is not inbound Authentication | Add valid `mockUser` or `mockOAuth2Login` per policy |
| Scope differs from expected value | Forgot `.accessToken(...)`; default scope is `read` | Inspect `OAuth2AccessToken.getScopes()` in test |
| Principal is not `alice` | Mock client still defaults to `user` | Call `.principalName("alice")` |
| Test attaches client and calls staging URL but gets 401 | Mutator does not generate HTTP credentials for a live server | Test real HTTP flow/token/cookie |
| 403 even though token has `catalog:read` | Is 403 from inbound `SecurityWebFilterChain` or controller logic? | Check `authenticated/hasAuthority` rules and controller |
| Test accidentally calls Authorization Server over network | Missing authorized client triggers token acquisition | Use mock client with matching registration; mock provider in integration tests |
| Tests pass yet real OAuth2 Login fails | Helper skips redirect, callback, and token exchange | Write real HTTP flow tests with a local IdP |
| Test returns mock token in response to assert | Bearer credential exposed | Assert safe metadata and verify outbound HTTP on a mock server |

In particular, scopes on an **outbound authorized client's** `OAuth2AccessToken` do not automatically become `GrantedAuthority` instances on the inbound `Authentication`. If an endpoint requires `ROLE_ADMIN` or `SCOPE_orders:read` at the `SecurityWebFilterChain` layer, supply the corresponding authority to the mock inbound principal. If the controller requires the outgoing scope `catalog:read`, place it on the authorized client's `accessToken(...)` and test at that layer.

## 12. Hands-On Exercises

1. Run `catalogRegistrationIsResolvedForAlice`. Change `mockOAuth2Client("catalog")` to `mockOAuth2Client("billing")` while keeping the `"catalog"` annotation. Observe the manager's behavior and explain why the two registrations cannot be treated as interchangeable.
2. Keep the `catalog` registration, change `.principalName("alice")` to `"bob"`. Verify the `principalName` received by the controller, then design an additional test ensuring the authorized client repository never mixes tokens across principals.
3. Remove `.accessToken(...)` and observe the mock authorized client's default scope. Compare it with the scope declared in `ClientRegistration`.
4. Keep inbound `mockUser("alice")` while creating an authorized client with only `profile`. Explain why `/client/catalog/check` returns 403.
5. Remove `mockUser("alice")` on an endpoint requiring `.authenticated()` and observe the response produced by `SecurityWebFilterChain`. Distinguish login from supplying an authorized client.
6. Call `clientRegistrationRepository.findByRegistrationId("catalog").block()` during test setup, then supply that object via `.clientRegistration(catalog)`. Compare the `clientId` and metadata received against configuration.
7. Write a test with a mock HTTP server verifying that `WebClient` sends the exact access token from `@RegisteredOAuth2AuthorizedClient("catalog")` to the Catalog API; do not return the token in the response.
8. Create an OAuth2 Authorization Code or `client_credentials` integration test with a test Authorization Server verifying real token issuance/refresh. Contrast its scope with `mockOAuth2Client()`.

## 13. Key Takeaways

- **`mockOAuth2Client("catalog")` supplies a mock `OAuth2AuthorizedClient` by registrationId.** It helps test Reactive controllers using `@RegisteredOAuth2AuthorizedClient("catalog")` without calling an Authorization Server.
- **Registration ID, client ID, principal name, and scopes are four distinct concepts.** When checking results, confirm where each value comes from.
- **`mockOAuth2Client()` does not authenticate the inbound principal.** If the endpoint requires login, configure `mockUser()`, `mockOAuth2Login()`, or another suitable helper on the request.
- **`accessToken(...)` controls the scopes of the authorized client under test.** Do not infer granted scopes solely from `ClientRegistration` or the registration name.
- **Mocking the authorized client does not test the real OAuth2 flow.** Redirects, code exchange, token signatures, OIDC claims, refresh, and outbound HTTP require separate integration tests.
- **Keep bearer tokens on the server.** Send tokens intentionally only to the target API, and avoid exposing credentials in responses or logs.

When designing tests in **SPRING_SECURITY_TESTING**, check simultaneously: **which registration the controller requires, which principal owns the authorized client, and whether the access token has the scopes the logic uses**. These three questions accurately verify `@RegisteredOAuth2AuthorizedClient` behavior in WebFlux without mistaking mock data for a real OAuth2 login or token exchange.

### References

- [Spring Security — Testing OAuth 2.0 in WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Security — Reactive Authorized Client Features](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/authorized-clients.html)
- [Spring Security — Reactive OAuth2 Client Core Interfaces](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/core.html)
