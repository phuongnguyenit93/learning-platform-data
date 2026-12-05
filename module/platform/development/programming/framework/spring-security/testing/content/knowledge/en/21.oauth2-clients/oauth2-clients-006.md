# Mocking OAuth2AuthorizedClientManager When Token Issuance Needs Isolation

## 1. Problem and Desired Outcome

Suppose a Spring Boot application receives a request to read a product catalog, then calls a partner API protected by OAuth2. The application uses the `client_credentials` grant to obtain an access token, attaches the token to an `Authorization: Bearer ...` header, and sends the request. In production, token issuance can involve networking, client secrets, token storage, expiration windows, and authorization server configuration.

When testing application logic, not every test needs to call an authorization server. For instance, to prove that an application endpoint sends the expected bearer token to the partner API and handles the response properly, you should **mock `OAuth2AuthorizedClientManager` to isolate token issuance**, then verify outbound HTTP using a mock server or controlled request interceptor.

In the **SPRING_SECURITY_TESTING** module, the broader goal is verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. This lesson focuses on an **OAuth2 Client calling outbound APIs** and how to combine Mockito, MockMvc, or WebTestClient so it is not confused with inbound request authentication.

After this lesson, you will be able to:

1. Describe the roles of `OAuth2AuthorizedClientManager`, `OAuth2AuthorizeRequest`, and `OAuth2AuthorizedClient`.
2. Choose properly between mocking the manager and testing real token issuance/refresh.
3. Create an OAuth2 client fixture with a stable, mock access token without needing an IdP.
4. Use Mockito to verify registration ID, principal, success states, `null`, and exceptions.
5. Verify that the bearer token appears in outbound HTTP requests using `MockRestServiceServer`; separate inbound HTTP testing from outbound OAuth2.
6. Apply the same pattern to `ReactiveOAuth2AuthorizedClientManager` and `WebClient`.

## 2. What Does the OAuth2 Client Manager Do?

`OAuth2AuthorizedClientManager` is the authorization orchestration point for an **OAuth2 Client** application running on Servlet. It coordinates `ClientRegistration`, the principal, `OAuth2AuthorizedClientProvider`, and storage to retrieve an existing authorized client or perform authorization when needed. Depending on the grant and configuration, this process may reuse an existing access token, issue a new token, or refresh a token.

Core input and output:

```java
OAuth2AuthorizeRequest request =
    OAuth2AuthorizeRequest.withClientRegistrationId("catalog")
        .principal("catalog-job")
        .build();

OAuth2AuthorizedClient authorizedClient = manager.authorize(request);
```

| Object | Role | Key Data |
| --- | --- | --- |
| `ClientRegistration` | OAuth2 client configuration | `registrationId`, `clientId`, grant type, token URI, scopes |
| `OAuth2AuthorizeRequest` | Request to issue/find an authorized client | Registration ID or authorized client, principal, attributes |
| `OAuth2AuthorizedClientManager` | Performs/coordinates authorization | `authorize(request)` |
| `OAuth2AuthorizedClient` | Authorization result for a client and principal | Client registration, principal name, access token, optional refresh token |
| `OAuth2AccessToken` | Credential used to call a resource server | Token type, value, issued/expires timestamps, scopes |
| `OAuth2AuthorizedClientRepository` / `OAuth2AuthorizedClientService` | Saves/reads authorized clients per deployment context | Client registration ID and principal |

Two outcome cases to keep in mind:

- `authorize(request)` **returns an `OAuth2AuthorizedClient`** when suitable authorization data is available.
- `authorize(request)` **may return `null`** when authorization cannot be performed under the provider/configuration, or throw `OAuth2AuthorizationException` when an OAuth2 error occurs. The application must handle both paths; never dereference `getAccessToken()` before checking the result.

### 2.1. Dependency flow when live vs. when mocked

```mermaid
flowchart TD
    A["Application: needs to call partner API"] --> B["OAuth2AuthorizeRequest"]
    B --> C["OAuth2AuthorizedClientManager"]
    C --> D{"How is the token obtained?"}
    D --> E["Read stored token"]
    D --> F["Token endpoint / Refresh token"]
    E --> G["OAuth2AuthorizedClient"]
    F --> G
    G --> H["Outbound HTTP: Bearer access token"]
    H --> I["Partner resource server"]
    M["Mockito stub"] -. "In unit tests, replaces C–G" .-> G
```

Mocking the manager sets the test boundary at the point where the application *receives a token*. When returning a pre-built `OAuth2AuthorizedClient`, the test does not call a token endpoint, does not check the client secret, and does not run the real manager's refresh token algorithm. As a result, downstream HTTP errors can be diagnosed independently from Identity Provider errors.

## 3. When to Mock, and When to Use the Real Manager?

| Testing Goal | Mock Manager? | How to Verify |
| --- | --- | --- |
| Service selects the right `clientRegistrationId` | Yes | `ArgumentCaptor<OAuth2AuthorizeRequest>` |
| Service selects the right principal and tenant | Yes | Check `getPrincipal().getName()` and attributes |
| Service attaches the right bearer token to outbound HTTP | Yes | Mock manager + `MockRestServiceServer` or mock `ExchangeFunction` |
| Service handles missing authorized client | Yes | `authorize(...)` returns `null` |
| Service handles OAuth2 provider failure | Yes | `authorize(...)` throws exception |
| Authorization server returns a valid token | No | HTTP integration with a mock/controlled authorization server |
| Token is cached or refreshed at the right time | No | Real manager/provider, token store, and controlled time |
| Wrong client secret or token URI | No | Configuration test with a mock token endpoint |
| Scopes in response are recorded accurately | Not via mock alone | Test OAuth2 client provider handling a real token response |
| Inbound endpoint requires valid user/JWT | Depends on goal | `MockMvc`, `@WithMockUser`, `jwt()`, or `WebTestClient` |

**Selection principle:** mock dependencies that are outside the behavior under test. If the behavior you need to prove is the **token issuance** mechanism itself, run a real manager/provider against a controlled token endpoint. If the behavior you need to prove is **how the application uses a token**, mocking the manager is clean and deterministic.

## 4. Example Service Using OAuth2AuthorizedClientManager

To keep examples practical, let's build a simple client calling an external catalog API. The code uses Spring Framework 6.1+ (Spring Boot 3.2+) `RestClient`; on older versions, `RestTemplate` or `WebClient` follows the same idea.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.web.client.RestClient;

public final class CatalogGateway {
    private final OAuth2AuthorizedClientManager authorizedClients;
    private final RestClient http;

    public CatalogGateway(
            OAuth2AuthorizedClientManager authorizedClients,
            RestClient http) {
        this.authorizedClients = authorizedClients;
        this.http = http;
    }

    public String loadItems() {
        OAuth2AuthorizeRequest authorizeRequest =
            OAuth2AuthorizeRequest.withClientRegistrationId("catalog")
                .principal("catalog-job")
                .build();

        OAuth2AuthorizedClient authorized =
            authorizedClients.authorize(authorizeRequest);

        if (authorized == null) {
            throw new IllegalStateException(
                "OAuth2 client 'catalog' was not authorized");
        }

        String accessToken = authorized.getAccessToken().getTokenValue();

        return http.get()
            .uri("/items")
            .headers(headers -> headers.setBearerAuth(accessToken))
            .retrieve()
            .body(String.class);
    }
}
```

In this example, `principal("catalog-job")` is a **stable technical principal name** for a service-to-service flow using `client_credentials`. It helps form the storage key for the authorized client. An application performing **delegated authorization** on behalf of a user must pass that user's appropriate principal, rather than mechanically reusing `"catalog-job"` for every request.

We intentionally inject `OAuth2AuthorizedClientManager` and `RestClient` via constructor. That lets tests replace the manager with Mockito while HTTP requests are recorded by a mock server. This checks actual outcomes at the HTTP boundary without contacting an IdP or partner API.

### 4.1. Configuring a real manager for background jobs

When running outside a Servlet request, such as a scheduled job, the bean typically used is `AuthorizedClientServiceOAuth2AuthorizedClientManager` with `OAuth2AuthorizedClientService`:

```java
@Bean
OAuth2AuthorizedClientManager catalogAuthorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService authorizedClientService) {

    var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
        registrations, authorizedClientService);

    manager.setAuthorizedClientProvider(
        OAuth2AuthorizedClientProviderBuilder.builder()
            .clientCredentials()
            .build());

    return manager;
}
```

For Servlet requests with an HTTP context, `DefaultOAuth2AuthorizedClientManager` typically uses `OAuth2AuthorizedClientRepository`. For server-side jobs without an `HttpServletRequest`, the service manager above avoids depending on a current request. This template configures only the `client_credentials` grant; to support other grants, configure the providers matching the OAuth2 flow the application actually uses.

## 5. Building a Properly Typed Mock OAuth2AuthorizedClient

`OAuth2AuthorizedClientManager.authorize(...)` returns an **`OAuth2AuthorizedClient`**, so it cannot be substituted with a raw token string or an `OAuth2AccessTokenResponse`. The fixture should include a `ClientRegistration`, principal name, and an `OAuth2AccessToken` with a valid test lifetime.

```java
import java.time.Instant;
import java.util.Set;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.OAuth2AccessToken;

public final class OAuth2Fixtures {
    private OAuth2Fixtures() {}

    public static OAuth2AuthorizedClient catalogClient() {
        ClientRegistration registration =
            ClientRegistration.withRegistrationId("catalog")
                .clientId("catalog-client-test")
                .clientSecret("unused-secret-test")
                .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                    AuthorizationGrantType.CLIENT_CREDENTIALS)
                .tokenUri("https://idp.example.test/oauth/token")
                .scope("catalog.read")
                .build();

        Instant issuedAt = Instant.parse("2030-01-01T00:00:00Z");
        Instant expiresAt = Instant.parse("2030-01-01T01:00:00Z");

        OAuth2AccessToken accessToken = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "test-access-token-for-catalog",
            issuedAt,
            expiresAt,
            Set.of("catalog.read"));

        return new OAuth2AuthorizedClient(
            registration,
            "catalog-job",
            accessToken);
    }
}
```

Timestamps in the illustrative fixture only serve to construct the object. For tests that depend on `expiresAt` relative to wall-clock time, use a controllable `Clock` or `Instant.now().plusSeconds(...)`; do not assume a fixed date in a fixture will always remain unexpired when tests run.

There is no requirement here for the token to have a JWT signature. With `client_credentials`, the access token returned by the token endpoint may be an **opaque token** or a JWT depending on the IdP. The OAuth2 Client just passes the token to the resource server; a unit test using a dummy bearer string is sufficient to verify header attachment.

**Never place real tokens, real client secrets, or real user information into fixtures or logs.** The value `test-access-token-for-catalog` is completely synthetic data.

## 6. Passing Unit Test: Mock Manager, Verify Outbound HTTP

The following test uses:

- **Mockito** to stub `authorize(...)` and capture `OAuth2AuthorizeRequest`.
- **`MockRestServiceServer`** to observe requests from `RestClient` without sending data over the network.
- **AssertJ** to verify business results and authorization parameters.

This example can live in the same test package as `CatalogGateway` and `OAuth2Fixtures` above:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.mockito.ArgumentCaptor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.client.match
    .MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match
    .MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match
    .MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response
    .MockRestResponseCreators.withSuccess;

class CatalogGatewayTest {

    @Test
    void usesAuthorizedTokenInActualOutboundRequest() {
        OAuth2AuthorizedClientManager manager =
            mock(OAuth2AuthorizedClientManager.class);

        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://catalog.example.test");
        MockRestServiceServer remote =
            MockRestServiceServer.bindTo(builder).build();
        CatalogGateway gateway = new CatalogGateway(
            manager, builder.build());

        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
            .thenReturn(OAuth2Fixtures.catalogClient());

        remote.expect(requestTo("https://catalog.example.test/items"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header(
                HttpHeaders.AUTHORIZATION,
                "Bearer test-access-token-for-catalog"))
            .andRespond(withSuccess(
                "[{\"id\":1}]",
                MediaType.APPLICATION_JSON));

        String result = gateway.loadItems();

        assertThat(result).isEqualTo("[{\"id\":1}]");
        remote.verify();

        ArgumentCaptor<OAuth2AuthorizeRequest> captured =
            ArgumentCaptor.forClass(OAuth2AuthorizeRequest.class);
        verify(manager).authorize(captured.capture());

        OAuth2AuthorizeRequest actual = captured.getValue();
        assertThat(actual.getClientRegistrationId())
            .isEqualTo("catalog");
        assertThat(actual.getPrincipal().getName())
            .isEqualTo("catalog-job");
    }
}
```

This test verifies **three contracts**:

1. `CatalogGateway` calls the manager to obtain an authorized client for the `catalog` registration.
2. The service passes the expected principal `catalog-job`, avoiding fetching a token under an unintended identity.
3. The outbound HTTP request to `/items` carries the `Authorization: Bearer test-access-token-for-catalog` header and handles the response as expected.

`MockRestServiceServer` inspects the request at the HTTP client layer **without needing a live token endpoint**. This is stronger evidence than only calling `verify(manager).authorize(...)`, because the final request might accidentally omit the header or attach the wrong token even after the manager returned the right data.

If the application uses `WebClient` instead of `RestClient`, you can use a mock `ExchangeFunction` to observe `ClientRequest`. If using `ServletOAuth2AuthorizedClientExchangeFilterFunction`, you can inject the mock manager directly into the filter function; still verify the outbound HTTP request and `OAuth2AuthorizeRequest` properties in the appropriate servlet context.

## 7. Failure Testing: Manager Returns null or Throws

Never write:

```java
String token = manager.authorize(request)
    .getAccessToken().getTokenValue(); // May throw NullPointerException.
```

Instead, the service in section 4 refuses to proceed if `authorize(...)` does not return an authorized client. Below are two cases requiring no network expectations:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.client.OAuth2AuthorizationException;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CatalogGatewayFailureTest {

    @Test
    void noAuthorizedClientMustFailClosed() {
        var manager = mock(OAuth2AuthorizedClientManager.class);
        var gateway = new CatalogGateway(
            manager,
            RestClient.create("https://catalog.example.test"));

        when(manager.authorize(any())).thenReturn(null);

        assertThatThrownBy(gateway::loadItems)
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("not authorized");
        verify(manager).authorize(any());
    }

    @Test
    void tokenEndpointErrorIsNotConvertedToFakeSuccess() {
        var manager = mock(OAuth2AuthorizedClientManager.class);
        var gateway = new CatalogGateway(
            manager,
            RestClient.create("https://catalog.example.test"));

        when(manager.authorize(any()))
            .thenThrow(new OAuth2AuthorizationException(
                new OAuth2Error("invalid_client")));

        assertThatThrownBy(gateway::loadItems)
            .isInstanceOf(OAuth2AuthorizationException.class);
    }
}
```

Because `CatalogGateway` obtains the token **before** making the HTTP call, these two tests create no network requests. When the system maps exceptions to HTTP statuses in a controller, add MockMvc tests to verify the response follows policy: for example, returning 502/503 for an authorization server dependency failure, or a standardized internal error code. Never expose raw `client_secret`, `access_token`, or token endpoint details in public responses.

Note: `null` does not uniquely mean "token expired". With a real manager, it can occur when a provider cannot perform authorization for the given grant/configuration. Tests should describe **how the application behaves on a null result**, rather than inferring a specific cause the test did not set up.

## 8. More Precise Captor: Registration ID, Principal, and Attributes

`OAuth2AuthorizeRequest` carries more than just the registration ID. Some flows pass extra attributes for authorized client providers or custom contexts:

```java
OAuth2AuthorizeRequest request =
    OAuth2AuthorizeRequest.withClientRegistrationId("catalog")
        .principal("catalog-job")
        .attribute("tenant", "tenant-a")
        .build();
```

In a test, you can use `ArgumentCaptor` as in section 6 to assert:

```java
OAuth2AuthorizeRequest actual = captured.getValue();

assertThat(actual.getClientRegistrationId()).isEqualTo("catalog");
assertThat(actual.getPrincipal().getName()).isEqualTo("catalog-job");
assertThat(actual.getAttributes()).containsEntry("tenant", "tenant-a");
```

This only applies when the application **actually builds requests with a tenant**. The `tenant` field is not a standard attribute automatically understood by every manager; to affect client/credential selection, a custom provider or application logic must handle that attribute. A test that merely adds `.attribute("tenant", ...)` does not prove access is tenant-isolated.

In multi-client systems, cover cases such as:

| Context | Expected Registration/Principal | What Must Be Protected |
| --- | --- | --- |
| Calling catalog API | `catalog` + `catalog-job` | Do not pick up another client's token |
| Calling billing API | `billing` + `billing-job` | Each client uses its own scopes and credentials |
| Calling on behalf of Alice | Valid registration + Alice's principal | Do not reuse Bob's authorized client |
| Calling on behalf of tenant A | Registration/principal/attributes per A's contract | Do not read tenant B's token or permissions by mistake |

A subtle bug is using `principal("anonymous")` or the same principal name for requests that truly need per-user tokens. When using `OAuth2AuthorizedClientService` or a repository, the principal name is part of the identity attached to the authorized client; tests must accurately reflect the identity the system chooses.

## 9. Combining with MockMvc When There Is an Inbound HTTP Endpoint

Suppose the application exposes `GET /api/catalog` and the controller calls `CatalogGateway.loadItems()`. An HTTP test can simultaneously verify that the **inbound** endpoint only allows logged-in users and that the **outbound** gateway receives a token from the mock manager.

Two authentication boundaries to distinguish:

```mermaid
flowchart LR
    U["Browser/API caller"] --> A["Spring Security inbound"]
    A --> B["GET /api/catalog"]
    B --> C["CatalogGateway"]
    C --> D["OAuth2AuthorizedClientManager"]
    D --> E["Access token for partner API"]
    E --> F["GET partner API"]
```

- `@WithMockUser`, `with(user(...))`, `with(jwt())`, or `oauth2Login()` provides the **SecurityContext of the incoming request to the application**, appropriate for testing inbound authentication/authorization.
- A Mockito mock of `OAuth2AuthorizedClientManager` provides the **authorized client used for the outgoing request from the application to the partner API**.
- These two pieces of information are independent. Do not use `@WithMockUser` expecting an outbound access token to appear automatically. Likewise, do not use a mocked manager to prove `SecurityFilterChain` blocked an anonymous request.

With Spring Boot 3.4+ / Spring Framework 6.2+, you can use `@MockitoBean` when running tests in an ApplicationContext:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CatalogControllerHttpTest {
    @Autowired MockMvc mvc;

    // Replace the manager bean in the ApplicationContext with a Mockito mock.
    @MockitoBean OAuth2AuthorizedClientManager authorizedClientManager;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void authorizedCallerCanEnterController() throws Exception {
        when(authorizedClientManager.authorize(any()))
            .thenReturn(OAuth2Fixtures.catalogClient());

        // The application needs GET /api/catalog -> CatalogGateway.loadItems().
        // You must also stub partner HTTP with an appropriate test HTTP transport.
        // mvc.perform(get("/api/catalog"))
        //     .andExpect(status().isOk());
    }
}
```

The snippet above is a **skeleton illustrating bean replacement**, not a complete test: to execute the request, you still need the controller, security policy, and an outbound HTTP stub. Mocking the manager only isolates token issuance; it does not prevent `RestClient` from sending a request to a real API. On older Spring Boot versions, `@MockBean` was used for the same purpose; pick the annotation matching your project's Spring Boot/Spring Framework version.

For thorough coverage, make these assertions in an integration test:

1. Anonymous caller is blocked by the configured security policy (either 401 or redirect depending on the entry point).
2. Caller with sufficient authority reaches the controller, and the manager is called with the expected registration/principal.
3. Mock HTTP server receives the bearer token and returns the fixture body.
4. Authenticated request lacking required authority receives 403; neither the manager nor outbound HTTP is called.
5. When the manager returns null or throws, the endpoint returns a controlled error response without sending a request to the partner.

This test requires no contact with an authorization server, yet verifies the full path from inbound HTTP through the business service to outbound HTTP.

## 10. Similar Pattern for WebClient on Reactive/WebFlux

Reactive applications use **`ReactiveOAuth2AuthorizedClientManager`** instead of the Servlet interface. Its `authorize(...)` method returns `Mono<OAuth2AuthorizedClient>`:

```java
import reactor.core.publisher.Mono;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.web.reactive.function.client.WebClient;

public final class ReactiveCatalogGateway {
    private final ReactiveOAuth2AuthorizedClientManager authorizedClients;
    private final WebClient webClient;

    public ReactiveCatalogGateway(
            ReactiveOAuth2AuthorizedClientManager authorizedClients,
            WebClient webClient) {
        this.authorizedClients = authorizedClients;
        this.webClient = webClient;
    }

    public Mono<String> loadItems() {
        OAuth2AuthorizeRequest request =
            OAuth2AuthorizeRequest.withClientRegistrationId("catalog")
                .principal("catalog-job")
                .build();

        return authorizedClients.authorize(request)
            .switchIfEmpty(Mono.error(
                new IllegalStateException(
                    "OAuth2 client 'catalog' was not authorized")))
            .flatMap(client -> webClient.get()
                .uri("/items")
                .headers(headers -> headers.setBearerAuth(
                    client.getAccessToken().getTokenValue()))
                .retrieve()
                .bodyToMono(String.class));
    }
}
```

In Reactive, "no authorized client" is usually represented by **`Mono.empty()`**, not `null`. Therefore, the handling branch must use `switchIfEmpty(...)` instead of checking `if (authorized == null)` after calling the manager.

A unit test can verify both the manager and HTTP request without opening a socket:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ReactiveCatalogGatewayTest {

    @Test
    void managerStubProvidesBearerTokenToWebClient() {
        var manager =
            mock(ReactiveOAuth2AuthorizedClientManager.class);
        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
            .thenReturn(Mono.just(OAuth2Fixtures.catalogClient()));

        ExchangeFunction remote = request -> {
            assertThat(request.url().toString())
                .isEqualTo("https://catalog.example.test/items");
            assertThat(request.headers()
                .getFirst(HttpHeaders.AUTHORIZATION))
                .isEqualTo("Bearer test-access-token-for-catalog");

            return Mono.just(ClientResponse.create(HttpStatus.OK)
                .header(HttpHeaders.CONTENT_TYPE,
                    MediaType.APPLICATION_JSON_VALUE)
                .body("[{\"id\":1}]")
                .build());
        };

        WebClient client = WebClient.builder()
            .baseUrl("https://catalog.example.test")
            .exchangeFunction(remote)
            .build();

        var gateway = new ReactiveCatalogGateway(manager, client);

        StepVerifier.create(gateway.loadItems())
            .expectNext("[{\"id\":1}]")
            .verifyComplete();

        verify(manager).authorize(any(OAuth2AuthorizeRequest.class));
    }

    @Test
    void emptyAuthorizedClientFailsBeforeHttpCall() {
        var manager =
            mock(ReactiveOAuth2AuthorizedClientManager.class);
        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
            .thenReturn(Mono.empty());

        ExchangeFunction forbiddenRemote =
            request -> Mono.error(new AssertionError(
                "HTTP must not be called without an access token"));

        var gateway = new ReactiveCatalogGateway(
            manager,
            WebClient.builder()
                .exchangeFunction(forbiddenRemote)
                .build());

        StepVerifier.create(gateway.loadItems())
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

`StepVerifier` belongs to `reactor-test`. If the project does not have it yet, declare `testImplementation 'io.projectreactor:reactor-test'` with the version managed by Spring Boot's BOM. The `OAuth2Fixtures.catalogClient()` fixture in section 5 can be reused because `OAuth2AuthorizedClient` is the same data type in both APIs.

When testing **inbound** requests in WebFlux, use `WebTestClient` and mutators like `mockOAuth2Login()` or `mockJwt()` from `spring-security-test`. They establish the caller's security state; **outbound** token acquisition still belongs to `ReactiveOAuth2AuthorizedClientManager`.

For Reactive background jobs, consider `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager`; when operating inside a server exchange, `DefaultReactiveOAuth2AuthorizedClientManager` uses the corresponding repository and exchange.

## 11. When Using an OAuth2 WebClient Filter Function

Many applications do not call the manager directly in services, instead configuring a `WebClient` filter to obtain tokens and attach headers automatically:

```java
ServletOAuth2AuthorizedClientExchangeFilterFunction oauth2 =
    new ServletOAuth2AuthorizedClientExchangeFilterFunction(
        authorizedClientManager);

WebClient webClient = WebClient.builder()
    .apply(oauth2.oauth2Configuration())
    .build();
```

On Servlet, the corresponding filter is typically `ServletOAuth2AuthorizedClientExchangeFilterFunction`. On Reactive, the corresponding class is `ServerOAuth2AuthorizedClientExchangeFilterFunction` and uses `ReactiveOAuth2AuthorizedClientManager`.

A request using a specific registration ID can supply the attribute via the filter's helper:

```java
webClient.get()
    .uri("https://catalog.example.test/items")
    .attributes(
        ServletOAuth2AuthorizedClientExchangeFilterFunction
            .clientRegistrationId("catalog"))
    .retrieve()
    .bodyToMono(String.class);
```

In that setup, testing with a mocked manager is still useful, except `authorize(...)` is called **inside the filter**. Verify that the post-filter request carries the bearer token, check the registration ID the filter receives, verify the appropriate principal context, and verify behavior when authorization fails. If a Servlet request context is absent, provide the principal or request attributes as required by the filter; do not assume the filter can always read a SecurityContext inside a scheduled job.

Avoid overusing `setDefaultOAuth2AuthorizedClient(true)` or setting a default client for **all** HTTP requests. Automatically attaching tokens to the wrong target can leak tokens to unintended hosts or APIs. Supply an explicit registration ID for outbound requests with clear OAuth2 requirements.

## 12. Limitations That Must Be Stated in Test Reports

**A test with a mocked manager proves how the application handles authorization outcomes.** It does not prove that an authorization server issued a token per OAuth2 standards.

| What Can Be Claimed After a Mock Test | What Cannot Yet Be Claimed |
| --- | --- |
| Service calls the manager with the right ID/principal | Client secret and token URI match the real IdP |
| Manager stub returns an authorized client with a specific token | `client_credentials` grant is accepted by the IdP |
| Outbound request carries the expected bearer header | Token is actually valid at the resource server |
| Service handles `null` / OAuth2 exceptions | Retry, refresh, and caching mechanics of the real manager |
| Inbound endpoint enforces policy when combined with MockMvc | Full authorization code/OIDC login flow works |
| Reactive pipeline handles `Mono.empty()` | Production token store and scheduler work properly |

### 12.1. What needs to be tested when verifying token issuance or refresh?

When the goal is testing **actual token issuance**, write an integration test with:

1. A `ClientRegistration` pointing to a mock token endpoint backed by an HTTP stub server.
2. A real `OAuth2AuthorizedClientProvider`, such as `clientCredentials()` or `refreshToken()` matching the flow.
3. A real manager and an isolated test authorized client service/repository.
4. Mock responses for success, `invalid_client`, `invalid_grant`, timeouts, or 5xx if the system handles those cases.
5. A controlled clock/TTL when proving token expiration or refresh.
6. Assertions on token-endpoint call count, persisted token details, and behavior of subsequent requests.

A mocked manager does not execute `OAuth2AuthorizedClientProvider`, so there is no basis to conclude tokens are refreshed on time. If the application uses refresh tokens, test "valid token", "nearly expired token", and "rejected refresh token" sequentially at the integration layer with a real provider and simulated server.

### 12.2. Do not use mock helpers for the wrong purpose

- `@WithMockUser`: sets up principal/authorities for **inbound HTTP**, does not automatically provide an `OAuth2AuthorizedClient` for outbound requests.
- `jwt()` / `mockJwt()`: simulates a bearer JWT already verified by an **inbound resource server**, does not simulate a client requesting an access token.
- `oauth2Login()` / `mockOAuth2Login()`: simulates an OAuth2-logged-in user; useful for inbound authorization, but does not prove a token endpoint was called.
- `OAuth2AccessTokenResponse`: response payload from a token endpoint; a mocked manager here must return **`OAuth2AuthorizedClient`**.
- `OAuth2AuthorizedClientRepository` / `OAuth2AuthorizedClientService`: stores authorized clients; if the behavior under test depends on token caching, mocking the manager directly can hide bugs there.

## 13. Common Mistakes and How to Fix Them

**Mistake 1 — Mock manager returns a token string.** The method returns `OAuth2AuthorizedClient`; build a complete `ClientRegistration` and `OAuth2AccessToken` like the fixture in section 5.

**Mistake 2 — `when(manager.authorize(request)).thenReturn(client)` does not match the call.** Production code may construct a fresh `OAuth2AuthorizeRequest` each time, so Mockito does not match by reference equality. Use `any(OAuth2AuthorizeRequest.class)` with `ArgumentCaptor` to assert contents afterward, or `argThat` with narrow criteria.

**Mistake 3 — Skipping the `null` branch.** Code may throw `NullPointerException` or accidentally send an unauthenticated request. Enforce fail-closed behavior before making downstream calls.

**Mistake 4 — Manager is mocked, but the HTTP client still hits a real API.** Mockito replaces token issuance, not network transport. Add `MockRestServiceServer`, a mock `ExchangeFunction`, or an HTTP stub server.

**Mistake 5 — Verifying only the manager call without checking the bearer header.** The application could fetch the right token and attach the wrong header, use another client's token, or omit the token. Assert on the actual outbound request sent.

**Mistake 6 — Using a user's token to execute a `client_credentials` flow.** Client credentials represent the application and do not implicitly carry user permissions. When delegated permissions are needed, use the appropriate user grant and principal.

**Mistake 7 — Sharing the same principal across all tenants.** This can cause improper sharing of authorized clients/tokens. Choose principal names and token storage strategies aligned with product security boundaries.

**Mistake 8 — Testing timeouts with long `Thread.sleep` calls.** Leads to slow, flaky tests. If only checking application error handling, stub the manager to throw an exception; if real network timeouts must be tested, use an HTTP stub server with controlled timeouts.

**Mistake 9 — Checking for `null` in Reactive when the manager returns `Mono.empty()`.** Use `switchIfEmpty` or an appropriate operator; verify no downstream HTTP call occurs.

**Mistake 10 — Printing bearer tokens in assertion failures or CI logs.** Fixtures should contain only synthetic tokens; production tokens/secrets must never enter logs, telemetry, or test snapshots.

**Mistake 11 — Concluding a mock proves token refresh works.** Mocking bypasses the provider and token repository; add separate integration tests if refresh is a requirement.

## 14. Minimal Test Matrix and Exercises

### 14.1. Behavior-based matrix

| Case | Manager Stub | Input/HTTP | What to Verify |
| --- | --- | --- | --- |
| Success | Returns `OAuth2AuthorizedClient` with access token | GET partner API | `Bearer` header, expected status/body |
| Client selection | Returns client fixture | `catalog` + technical principal | Captor matches registration/principal |
| Cannot issue token | Returns `null` | Partner HTTP not called | Service fails closed, no null token used |
| IdP error | Throws `OAuth2AuthorizationException` | Partner HTTP not called | Exception handled per policy |
| Partner API returns 401/403 | Returns client fixture | HTTP stub returns 401/403 | Do not treat mock token as guaranteeing API access |
| Inbound anonymous user | Stubbed manager, blocked by SecurityFilterChain | Protected controller GET | Service/manager not called |
| Inbound user lacking authority | Stubbed manager, blocked by policy | GET endpoint requiring role | Returns 403, outbound not called |
| Reactive missing client | `Mono.empty()` | Reactive pipeline | Controlled error, no HTTP sent |
| Reactive with client | `Mono.just(client)` | Mock WebClient ExchangeFunction | Bearer header and body match |
| Real refresh | **Do not mock manager** | Mock token endpoint + token store | Issuance/refresh count and new token match |

### 14.2. Exercises

**Exercise 1 — Isolating token issuance.** Implement `CatalogGateway` using `OAuth2AuthorizedClientManager` as in section 4. Use Mockito to return an `OAuth2AuthorizedClient` with a dummy token. Verify with `ArgumentCaptor` that the service requests the expected `clientRegistrationId` and principal.

**Exercise 2 — Verifying the outbound request.** Combine `MockRestServiceServer` with `RestClient`. Return JSON from the mock partner API; assert method, URL, bearer header, and response.

**Exercise 3 — Fail closed.** Add two cases where the manager returns `null` and throws `OAuth2AuthorizationException`. Prove the service does not proceed to send outbound HTTP.

**Exercise 4 — Separating inbound/outbound security.** Create a controller calling the gateway; protect the endpoint with `SecurityFilterChain`. Use MockMvc to test anonymous, authenticated, and insufficient-authority requests. The mocked manager is invoked only after inbound authorization succeeds.

**Exercise 5 — Reactive.** Port the gateway to `ReactiveOAuth2AuthorizedClientManager` and `WebClient`. Use `Mono.just(client)` for success and `Mono.empty()` for failure; verify the bearer token via a mock `ExchangeFunction`.

**Exercise 6 — Grant-accurate integration.** Use a mock token endpoint, real manager/provider, and a test authorized client store. Test token issuance, caching, and refresh for your project's actual grant; compare the results against the mocked unit tests.

A complete solution must include **assertions on the request sent to the manager**, **assertions on the outbound HTTP header**, **safe error-path testing**, and clearly explain why unit tests with a mocked manager **do not validate token endpoint behavior or refresh tokens**.

## 15. References

- [Spring Security — Core Interfaces and Classes for OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): `ClientRegistration`, `OAuth2AuthorizedClient`, manager, and authorized client services.
- [Spring Security — Authorized Client Features](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html): managing and using authorized clients on Servlet.
- [Spring Security — OAuth2 Client (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/index.html): reactive manager and WebClient.
- [Spring Framework — Testing Clients](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): principles for using `MockRestServiceServer` and testing HTTP clients.
- [Spring Security — Testing MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): testing inbound SecurityFilterChain with MockMvc.
