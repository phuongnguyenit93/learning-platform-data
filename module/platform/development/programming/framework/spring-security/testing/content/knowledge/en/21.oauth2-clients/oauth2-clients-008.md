# Verifying the Authorization Header on Outgoing Requests

When a Spring Security application acts as an **OAuth2 Client**, it can receive an HTTP request from a user and then call another API with an **access token**. When testing with `spring-security-test`, what needs to be proved is not merely that the controller returns `200 OK`: you must verify whether **the HTTP request sent to the downstream service carries the right `Authorization` header**.

This is a different boundary from testing authentication on **incoming** requests to the application. `@WithMockUser`, `oauth2Login()`, or `oidcLogin()` can create a mock authentication for the caller, but by themselves they **do not prove** that the OAuth2 Client acquires a token, picks the right `ClientRegistration`, and attaches `Authorization: Bearer ...` to the **outgoing** request.

In the **SPRING_SECURITY_TESTING** module, this lesson uses `MockMvc` to trigger Servlet requests, `OAuth2AuthorizedClientManager` and `WebClient` to perform OAuth2 calls, and WireMock to verify the exact header observed by the receiving HTTP server. An extension section introduces testing `client_credentials` token acquisition, token errors, preventing token leaks, and the connection to WebFlux.

## 1. Inbound and Outbound Are Two Independent Security Boundaries

Suppose user `alice` calls a reporting application:

```http
GET /proxy/reports HTTP/1.1
Host: frontend.example.test
Cookie: SESSION=...
```

The application then calls an internal API:

```http
GET /internal/reports HTTP/1.1
Host: reports.example.test
Authorization: Bearer <outbound-access-token>
```

The second `Authorization` header is produced by the **application's HTTP client**. The token usually comes from an `OAuth2AuthorizedClient` supplied by `OAuth2AuthorizedClientManager`. Depending on the grant type, the token may belong to the application client (`client_credentials`) or act on behalf of an authorized user (`authorization_code`). It **is not implicitly the same** as the credential from the incoming HTTP request.

```mermaid
sequenceDiagram
    participant Caller as User / MockMvc
    participant App as Servlet controller
    participant OAuth as OAuth2AuthorizedClientManager
    participant IdP as Authorization Server
    participant Api as Downstream API / WireMock
    Caller->>App: GET /proxy/reports
    App->>OAuth: authorize(registrationId, principal)
    opt No authorized client or new token needed
        OAuth->>IdP: Acquire/refresh access token
        IdP-->>OAuth: Access token
    end
    OAuth-->>App: OAuth2AuthorizedClient
    App->>Api: GET /internal/reports + Authorization: Bearer token
    Api-->>App: Response
    App-->>Caller: HTTP response
    Note over Caller,Api: Test must observe outgoing HTTP request
```

Key concepts to distinguish:

| Component | Role | What to Check |
| --- | --- | --- |
| `SecurityContext` / `@WithMockUser` | Caller's identity in the application | Permission to call the Servlet endpoint |
| `ClientRegistration` | OAuth2 client configuration: grant, client id, token URI, scopes | Application selects the right registration |
| `OAuth2AuthorizedClient` | Client registration and current access token for a principal | Which token is selected for use |
| `OAuth2AuthorizedClientManager` | Acquires, reuses, or renews an authorized client per config | Whether it is called with the expected registration/principal |
| `ServletOAuth2AuthorizedClientExchangeFilterFunction` | Integrates authorized client with `WebClient` in a Servlet app | Bearer header is attached to the outbound request |
| Downstream HTTP / WireMock | Where the application's request actually arrives | Exact URI, method, and `Authorization` header |

**Conclusion on evidence:** asserting `status().isOk()` on `MockMvc` only observes the application's response. If the goal is checking outgoing headers, assert directly on the outbound request, such as `WireMock.verify(...withHeader(...))` or `MockWebServer.takeRequest().getHeader(...)`.

## 2. Sample Configuration for an OAuth2 Client on Servlet

The examples below are based on Spring Boot 3.x, Java 17+, Spring Security OAuth2 Client, Spring MVC, `WebClient`, and JUnit 5. Java snippets omit `package`/`import`. Because `WebClient` has a non-blocking API while we use a simple Servlet controller, the example calls `block()` to illustrate synchronous flow; real projects may choose `RestClient` or an asynchronous design as needed.

Primary Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'

    // Pick a WireMock 3 version compatible with your build environment.
    testImplementation 'org.wiremock:wiremock:3.10.0'
}
```

When both `spring-boot-starter-web` and `spring-boot-starter-webflux` are present, Spring Boot typically chooses a Servlet MVC application while `WebClient` serves as the HTTP client.

Registering an OAuth2 client with `client_credentials`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          reports-client:
            provider: reports-provider
            client-id: reports-api
            client-secret: TEST_OR_ENV_SECRET
            authorization-grant-type: client_credentials
            scope: reports.read
        provider:
          reports-provider:
            token-uri: https://auth.example.test/oauth2/token

reports:
  base-url: https://reports.example.test
```

The URLs and credentials here are examples, not live endpoints or secrets. In real deployments, put secrets in environment security configuration instead of hardcoding them. With the `client_credentials` grant, the application obtains tokens on behalf of the OAuth2 client itself; if you want to call APIs on behalf of a user, choose the appropriate authorization flow and authorized client management.

### 2.1. Declaring AuthorizedClientManager

In a Servlet application, `DefaultOAuth2AuthorizedClientManager` can manage OAuth2 authorized clients using `ClientRegistrationRepository` and `OAuth2AuthorizedClientRepository`:

```java
@Configuration
class OAuth2ClientConfig {

    @Bean
    OAuth2AuthorizedClientManager authorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientRepository authorizedClients) {

        var manager = new DefaultOAuth2AuthorizedClientManager(
            registrations,
            authorizedClients
        );

        manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                .authorizationCode()
                .refreshToken()
                .clientCredentials()
                .build()
        );

        return manager;
    }

    @Bean
    WebClient reportsWebClient(
            WebClient.Builder builder,
            OAuth2AuthorizedClientManager manager,
            @Value("${reports.base-url}") String baseUrl) {

        var oauth2 = new ServletOAuth2AuthorizedClientExchangeFilterFunction(
            manager
        );

        return builder
            .baseUrl(baseUrl)
            .apply(oauth2.oauth2Configuration())
            .build();
    }
}
```

`ServletOAuth2AuthorizedClientExchangeFilterFunction` retrieves `OAuth2AuthorizedClient` via the manager and adds the access token to the Bearer header of requests sent by `WebClient`. Here the manager is an explicit bean so tests can replace it with a mock **only in adapter-level tests**; in real token-issuance tests we keep the real manager.

### 2.2. Calling downstream with a specific registration ID

Create the gateway and controller:

```java
@Service
class ReportsGateway {

    private final WebClient reportsWebClient;

    ReportsGateway(@Qualifier("reportsWebClient") WebClient reportsWebClient) {
        this.reportsWebClient = reportsWebClient;
    }

    String fetchCurrentReport() {
        return reportsWebClient.get()
            .uri("/internal/reports")
            .attributes(
                ServletOAuth2AuthorizedClientExchangeFilterFunction
                    .clientRegistrationId("reports-client")
            )
            .retrieve()
            .bodyToMono(String.class)
            .block();
    }
}

@RestController
class ReportsProxyController {

    private final ReportsGateway gateway;

    ReportsProxyController(ReportsGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/proxy/reports")
    String proxy() {
        return gateway.fetchCurrentReport();
    }
}
```

Passing `clientRegistrationId("reports-client")` on each request makes clear exactly which client is used. This is crucial when an application has multiple client registrations: tests can verify the right token is chosen without accidentally falling back to a default client.

For a Servlet application protecting HTTP endpoints, a minimal filter chain:

```java
@Configuration
class HttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/proxy/**").authenticated()
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

In the test, `@WithMockUser(username = "alice")` places an authenticated user into `SecurityContext` so the request reaches the controller. It only simulates **inbound authentication**; the outbound token is still determined by the manager and filter function.

## 3. Main Test: Using MockMvc and WireMock to Verify the Outgoing Header

We want to prove three things simultaneously:

1. The `MockMvc` request to `/proxy/reports` is handled by the application.
2. `OAuth2AuthorizedClientManager` selects the authorized client for registration `reports-client`.
3. WireMock actually receives the outbound request with the **exact** header `Authorization: Bearer test-access-token`.

To separate this goal from calling a token endpoint, the test **mocks the manager**, returning an `OAuth2AuthorizedClient` containing a test access token. `WebClient` and outbound HTTP still execute for real.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportsOutgoingAuthorizationHeaderTest {

    private static final WireMockServer downstream =
        new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );

    static {
        downstream.start();
    }

    @Autowired MockMvc mvc;

    @MockitoBean OAuth2AuthorizedClientManager manager;

    @DynamicPropertySource
    static void downstreamProperties(DynamicPropertyRegistry registry) {
        registry.add("reports.base-url", downstream::baseUrl);
    }

    @BeforeEach
    void resetDownstream() {
        downstream.resetAll();
    }

    @AfterAll
    static void stopDownstream() {
        downstream.stop();
    }

    private static OAuth2AuthorizedClient authorizedClient(String tokenValue) {
        ClientRegistration registration =
            ClientRegistration.withRegistrationId("reports-client")
                .clientId("test-client")
                .clientSecret("test-only-secret")
                .authorizationGrantType(
                    AuthorizationGrantType.CLIENT_CREDENTIALS
                )
                .tokenUri("https://auth.example.test/oauth2/token")
                .build();

        Instant now = Instant.now();

        OAuth2AccessToken token = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            tokenValue,
            now.minusSeconds(10),
            now.plusSeconds(300),
            Set.of("reports.read")
        );

        return new OAuth2AuthorizedClient(registration, "alice", token);
    }

    @Test
    @WithMockUser(username = "alice")
    void sendsBearerHeaderToDownstreamApi() throws Exception {
        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
            .thenReturn(authorizedClient("test-access-token"));

        downstream.stubFor(get(urlEqualTo("/internal/reports"))
            .withHeader(
                HttpHeaders.AUTHORIZATION,
                equalTo("Bearer test-access-token")
            )
            .willReturn(okJson("""
                {"report":"available"}
                """))
        );

        mvc.perform(get("/proxy/reports"))
            .andExpect(status().isOk())
            .andExpect(content().json("""
                {"report":"available"}
                """));

        verify(manager).authorize(argThat(request ->
            request != null
                && "reports-client".equals(request.getClientRegistrationId())
        ));

        downstream.verify(1,
            getRequestedFor(urlEqualTo("/internal/reports"))
                .withHeader(
                    HttpHeaders.AUTHORIZATION,
                    equalTo("Bearer test-access-token")
                )
        );

        downstream.verify(1,
            getRequestedFor(urlEqualTo("/internal/reports"))
        );
    }

    @Test
    void anonymousCallerCannotTriggerOutboundCall() throws Exception {
        mvc.perform(get("/proxy/reports"))
            .andExpect(status().isUnauthorized());

        downstream.verify(0,
            getRequestedFor(urlEqualTo("/internal/reports"))
        );
        verifyNoInteractions(manager);
    }
}
```

Key static imports:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

`@WithMockUser` is imported from `org.springframework.security.test.context.support.WithMockUser`. The remaining annotations and test utilities use the corresponding Java, JUnit, Spring, and WireMock imports. In Spring Framework 6.2+, use `@MockitoBean`; on older Spring Boot versions that do not support this annotation, replace it with Spring Boot's `@MockBean`. With `httpBasic()` in the sample config, unauthenticated requests receive `401` and are blocked before any outbound call happens.

**How to interpret the result:** if the test above passes, we know the application's `WebClient` sent an HTTP request to WireMock with the expected Bearer header. Even though the manager is mocked, the real filter function and HTTP client still govern how the header is built. No token endpoint is called in this test.

### Why verify the request count too?

If you only stub:

```java
downstream.stubFor(get(urlEqualTo("/internal/reports"))
    .willReturn(okJson("{}")));
```

and only assert `200`, the application could accidentally send a request **without an Authorization header** and still receive a valid response. When the stub requires `withHeader(...)`, a call missing the header will not match. Using `downstream.verify(1, getRequestedFor(...).withHeader(...))` also confirms the header value and location; checking the total request count ensures no second unchecked request was sent.

When a test makes multiple HTTP calls, check each endpoint/host and its corresponding token. Headers are verified at the **HTTP destination**, not merely on the `OAuth2AuthorizedClient` object.

## 4. Clearly Separate "Token Acquired" and "Token Attached to Request"

The test in section 3 **mocks `OAuth2AuthorizedClientManager`**, so it does not prove the `client_credentials` flow ran successfully. It proves the layer that attaches the access token to outbound requests.

To verify token acquisition as well, use a **real manager** and two separate HTTP stubs on the same test server (or two WireMock servers):

- `POST /oauth2/token` acts as the test Authorization Server.
- `GET /internal/reports` acts as the test downstream Resource Server.

When the proxy is called, the application must fetch an access token and then send it to the API with a Bearer header.

Test configuration example (placed on a test class without `@MockitoBean OAuth2AuthorizedClientManager`):

```java
@DynamicPropertySource
static void oauth2TestEndpoints(DynamicPropertyRegistry registry) {
    registry.add("reports.base-url", downstream::baseUrl);

    registry.add(
        "spring.security.oauth2.client.provider.reports-provider.token-uri",
        () -> downstream.baseUrl() + "/oauth2/token"
    );

    registry.add(
        "spring.security.oauth2.client.registration.reports-client.client-id",
        () -> "test-client"
    );

    registry.add(
        "spring.security.oauth2.client.registration.reports-client.client-secret",
        () -> "test-secret"
    );

    registry.add(
        "spring.security.oauth2.client.registration.reports-client.authorization-grant-type",
        () -> "client_credentials"
    );

    registry.add(
        "spring.security.oauth2.client.registration.reports-client.provider",
        () -> "reports-provider"
    );
}
```

With the real `DefaultOAuth2AuthorizedClientManager` from section 2, the test can stub the token response as follows:

```java
downstream.stubFor(post(urlEqualTo("/oauth2/token"))
    .withBasicAuth("test-client", "test-secret")
    .withRequestBody(containing("grant_type=client_credentials"))
    .willReturn(okJson("""
        {
          "access_token": "token-from-test-idp",
          "token_type": "Bearer",
          "expires_in": 300,
          "scope": "reports.read"
        }
        """))
);

downstream.stubFor(get(urlEqualTo("/internal/reports"))
    .withHeader(
        "Authorization", equalTo("Bearer token-from-test-idp")
    )
    .willReturn(okJson("""
        {"report":"available"}
        """))
);

mvc.perform(get("/proxy/reports")
        .with(user("alice")))
    .andExpect(status().isOk());

downstream.verify(1, postRequestedFor(urlEqualTo("/oauth2/token")));
downstream.verify(1, getRequestedFor(urlEqualTo("/internal/reports"))
    .withHeader(
        "Authorization", equalTo("Bearer token-from-test-idp")
    )
);
```

Note: this is an **extension in a separate test class**, with its own token URI configuration, not combined directly into the class that mocked the manager in section 3. Testing the real manager requires `ClientRegistrationRepository`, `OAuth2AuthorizedClientRepository`, and a properly configured filter chain; if an authorized client is already present in the repository or cache, isolate state so the observed call is the initial token acquisition.

**Scope of proof:** the token endpoint here is still WireMock. The test exercises both the HTTP token request and the downstream HTTP request, yet the token is a fixture issued by the test server. To verify integration with a real Authorization Server, add an integration test against a staging environment with that environment's real credentials/tokens.

## 5. Additional Test Scenarios to Include

### 5.1. Missing authorization: must not be silently skipped

When the manager fails to obtain an authorized client, the client might omit the Bearer header, throw an exception, or return an error depending on configuration. Design tests around the **expected behavior of the application**.

For instance, an internal API requiring OAuth2 authentication must not silently return reports on a request missing the header. If downstream requires:

```http
Authorization: Bearer test-access-token
```

the test can stub any request **missing that header** to return `401`, and verify that the application's handler processes the error according to policy.

### 5.2. Wrong token for the wrong service

With multiple client registrations, verify the exact mapping:

| Downstream | Client Registration | Expected Header |
| --- | --- | --- |
| Reports API | `reports-client` | `Bearer reports-access-token` |
| Billing API | `billing-client` | `Bearer billing-access-token` |
| Public endpoint not requiring OAuth2 | No authorized client used | No OAuth2 Client `Authorization` header |

A test checking only that the header starts with `Bearer ` fails to catch the application accidentally sending Billing's token to Reports. Whenever possible, compare the **exact token fixture** and target URI.

Do not enable `setDefaultOAuth2AuthorizedClient(true)` indiscriminately on an HTTP client shared across multiple hosts. Using a default authorized client can attach access tokens even to requests that should not receive them. Prefer explicit client configuration per downstream and add negative tests with other endpoints.

### 5.3. Do not leak the inbound Authorization header

An application may receive a caller's Bearer token in an incoming `Authorization` header, yet an outbound OAuth2 client using `client_credentials` should use the application's own token. **Do not implicitly relay the caller's token** to downstream services.

A thorough test can set up:

- Test inbound credential: `inbound-user-token` or a mock `SecurityContext`.
- Manager returns outbound token: `outbound-service-token`.
- WireMock requires `Authorization: Bearer outbound-service-token`.
- WireMock verifies `Bearer inbound-user-token` is never sent to an API not designed to accept user tokens.

Token relay is a deliberate architectural decision. If a use case genuinely needs the caller's token, check audience, scopes, trust boundaries, and a system-supported relay/token-exchange mechanism rather than copying headers from the inbound request.

### 5.4. Expired tokens or renewal

A real `OAuth2AuthorizedClientManager` can reuse an unexpired token or request a new one when needed. If a test merely mocks the manager to return a valid token, the test in section 3 **does not prove refresh tokens or `client_credentials` renewal**.

To test token lifecycle, create a mock token endpoint that returns `token-A` then `token-B` sequentially, use a real manager, isolate the repository/cache, and control expiration timestamps appropriately. Check both the token request and the corresponding downstream Bearer header; avoid arbitrary `Thread.sleep` calls that make tests slow or flaky.

### 5.5. Rejected by downstream

If downstream receives the right header yet returns `401 Unauthorized`, that is not proof that the OAuth2 Client failed to attach the token. The token may have the wrong audience, be expired or revoked, or the Resource Server may not trust the issuer.

A test can stub downstream to return `401` while still using WireMock to verify the header was sent properly. Then verify how the application handles `WebClientResponseException.Unauthorized`, retries, or reports errors per contract. Do not treat every downstream error as a missing-header bug.

### 5.6. Send tokens only to permitted destinations

A Bearer token is sensitive data: any recipient of the token can exercise its granted permissions. Check the actual URI/host being called; avoid forwarding headers to untrusted hosts, and never write real tokens to application logs, test reports, or CI consoles. If an HTTP client follows redirects automatically, check the policy for retaining or stripping `Authorization` when redirecting to a different host.

## 6. Distinguishing spring-security-test Helpers

| Helper | What Does It Mock? | Does It Prove Outbound Authorization Header? |
| --- | --- | --- |
| `@WithMockUser` | User `Authentication` in `SecurityContext` | No |
| MockMvc `user("alice")` | Mock principal for an incoming HTTP request | No |
| `oauth2Login()` | User logged in via OAuth2/OIDC client with `OAuth2AuthenticationToken` | No |
| `oidcLogin()` | Mock `OidcUser` and OIDC login state | No |
| `oauth2Client()` | Mock authorized client attached to the MockMvc request context | No; must inspect outbound HTTP |
| `jwt()` / `opaqueToken()` | Mock Resource Server authentication for testing inbound authorization | No |
| Mock `OAuth2AuthorizedClientManager` | Authorized client/token returned by Mockito | Only when the HTTP client executes and the test observes the outbound header |
| WireMock / MockWebServer / MockRestServiceServer | Observes requests sent by the HTTP client | Yes, within the scope of the executed HTTP client/test |

A straightforward example: the following test only shows that a mock user can reach the controller:

```java
@Test
@WithMockUser(username = "alice")
void controllerReturnsOk() throws Exception {
    mvc.perform(get("/proxy/reports"))
        .andExpect(status().isOk());
}
```

If the controller is mocked or the downstream stub always succeeds, this test can pass even if outbound `Authorization` is completely missing. When the goal is verifying the **outgoing header**, add an assertion at the HTTP receiving boundary:

```java
downstream.verify(1,
    getRequestedFor(urlEqualTo("/internal/reports"))
        .withHeader(
            "Authorization",
            equalTo("Bearer test-access-token")
        )
);
```

## 7. WebClient, RestClient, and WebTestClient: Choosing the Right Boundary

The main example uses `WebClient` in a Servlet app. With Spring Security versions supporting `OAuth2ClientHttpRequestInterceptor` (for example Spring Security 6.4+), `RestClient` can also attach tokens automatically. The approach is similar: provide the manager, specify the registration, and use `MockRestServiceServer` or WireMock to assert the actual header.

Sketch of `RestClient` configuration:

```java
@Bean
RestClient reportsRestClient(
        RestClient.Builder builder,
        OAuth2AuthorizedClientManager manager,
        @Value("${reports.base-url}") String baseUrl) {

    var oauth2Interceptor =
        new OAuth2ClientHttpRequestInterceptor(manager);

    return builder
        .baseUrl(baseUrl)
        .requestInterceptor(oauth2Interceptor)
        .build();
}
```

When calling with `RestClient`, use the request attribute that specifies the client registration according to your version's API (such as `RequestAttributeClientRegistrationIdResolver.clientRegistrationId("reports-client")`). Do not simply call `RestClient.create()` directly and assume an OAuth2 interceptor is registered.

For WebFlux, use `ServerOAuth2AuthorizedClientExchangeFilterFunction` with `ReactiveOAuth2AuthorizedClientManager` or matching reactive components; that is a different stack from the Servlet manager. `WebTestClient` tests incoming requests to WebFlux, yet you still need WireMock/MockWebServer to observe outgoing HTTP requests from the reactive HTTP client.

**Note:** `WebTestClient` can target a live server or bind to an application context. That does not automatically make it an outbound request observer; verify on the downstream side or at the HTTP client connector.

## 8. Hands-on Exercises and Verification Matrix

Create a `GET /proxy/reports` request for user `alice`. The application's requirement is to use OAuth2 client `reports-client` to call `GET /internal/reports`.

1. **Initialize** a Spring Boot Servlet app with `SecurityFilterChain`, `OAuth2AuthorizedClientManager`, `WebClient`, and the controller/gateway from section 2.
2. **Mock the authorized client** to return token `test-access-token`. Stub WireMock to accept `GET /internal/reports` only when the header is exactly `Authorization: Bearer test-access-token`. Send the request via MockMvc and assert `200`.
3. **Inspect the evidence**: verify the manager was called with registration `reports-client` and WireMock received exactly one request with the expected header. Try changing the token in the stub to an incorrect value to see the test fail.
4. **Test inbound authorization**: send an unauthenticated request, verify the application blocks it according to the configured entry point, and confirm downstream is never called.
5. **Keep the real manager**: mock a `client_credentials` HTTP token endpoint with WireMock, then verify both the HTTP token request and the Bearer header sent downstream.
6. **Negative tests**: test a wrong client registration, wrong token, downstream returning `401`, and another endpoint that does not need a token. Place assertions at the right boundary for each case.

Criteria matrix:

| Test Case | Inbound HTTP | Manager | Outbound HTTP | Primary Assertion |
| --- | --- | --- | --- | --- |
| Unauthenticated user | Rejected | Should not be called | Must not be called | `401`/redirect per config, downstream = 0 |
| Valid user, manager returns token | Allowed | Returns mock authorized client | Bearer token sent to WireMock | Exact `Authorization` and URI |
| Manager selects wrong registration | Allowed | Receives wrong ID | Risk of using wrong token | Verify `getClientRegistrationId()` |
| Token endpoint returns new token | Allowed | Real manager | New Bearer token | Verify token HTTP response → outbound header |
| Downstream returns `401` | Allowed | Has token | Header still sent | Header accurate and error handled |
| Endpoint not needing token | Allowed | No authorized client needed | No OAuth2 Bearer | Assert absence of header |
| WebFlux equivalent | WebTestClient | Reactive manager | Reactive WebClient | Verify on downstream server |

## 9. Quality Checklist and Test Limits

Before concluding "the Authorization header is sent properly", check:

- The test runs through the **real OAuth2-configured HTTP client**, rather than mocking the entire gateway and asserting only status.
- Assertions cover the **outbound request**: `Authorization` header formatted as `Bearer <token>`, exact value, exact URI, and exact call count.
- Clear basis for **token source**: whether the manager is mocked to test header attachment, or real to test token issuance/renewal.
- Clear distinction among the incoming request user, the application's client registration, and the principal attached to the authorized client.
- Includes failure tests for missing token, wrong scope/registration, or downstream requiring security different from configuration.
- Tests never log production access tokens or client secrets; only harmless fixture tokens are used.

**Definition of done:** when `MockMvc` receives `200` and WireMock confirms the exact `Authorization: Bearer test-access-token` on `GET /internal/reports`, you have concrete evidence that the OAuth2 Client **attaches the right header to outgoing requests** in the test environment. To also claim that the OAuth2 Client **acquired a real token from an Authorization Server**, add the corresponding real-manager and token-endpoint tests.

## References

- [Spring Security — OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): `ClientRegistrationRepository`, `OAuth2AuthorizedClient`, and `OAuth2AuthorizedClientManager`.
- [Spring Security — OAuth 2.0 Client Authorized Clients](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html): `OAuth2AuthorizedClientManager`, grant types, and HTTP client usage.
- [Spring Security — WebClient integration for Servlet](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html): `ServletOAuth2AuthorizedClientExchangeFilterFunction` and client registrations.
- [Spring Security — Testing OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `oauth2Login()` and `oauth2Client()` in `MockMvc`.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): verifying outbound HTTP requests for `RestClient` and `RestTemplate`.
