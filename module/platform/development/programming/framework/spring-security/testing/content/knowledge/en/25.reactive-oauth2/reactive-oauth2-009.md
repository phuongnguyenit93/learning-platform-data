# Verifying the User or Authorized Client Received by the Handler Method

In a Spring WebFlux application, a controller method can receive an **authenticated user** and an **OAuth2 authorized client** through two different parameters. Both relate to OAuth2, yet they answer two independent questions:

- **Who is calling the application?** → `Authentication` or a principal such as `OAuth2User`/`OidcUser`.
- **Which OAuth2 access token does the application already have to call another service on behalf of the user or for a client registration?** → `OAuth2AuthorizedClient`.

When writing tests for the **Reactive OAuth2** chapter in the `SPRING_SECURITY_TESTING` module, we need to prove that WebFlux passed the right objects into the **HTTP handler method**, and know whether those objects came from a `spring-security-test` fixture or a real OAuth2 flow. Having an endpoint return `200 OK` is not enough if the test does not check the principal name, principal type, registration ID, permissions, or authorized client used.

This lesson uses `WebTestClient`, `SecurityMockServerConfigurers.mockOAuth2Login()`, `mockOidcLogin()`, `mockOAuth2Client()`, `@AuthenticationPrincipal`, and `@RegisteredOAuth2AuthorizedClient` to verify WebFlux controller **argument resolution**. Then we contrast tests using mock principals/clients with tests going through redirects, callbacks, token exchange, or real HTTP.

## 1. Distinguishing Authenticated User and Authorized Client

The two concepts can appear together, yet they do not replace each other.

**Authenticated user** represents the identity placed by Spring Security into the request's security context. On OAuth2 login, `Authentication` is typically an `OAuth2AuthenticationToken` containing an `OAuth2User`. On OpenID Connect login, the principal may be an `OidcUser` carrying ID token, user-info, and authorities.

**Authorized client** is an `OAuth2AuthorizedClient` describing an authorized client registration along with an access token for a principal. It contains:

- `ClientRegistration`: registration ID, client ID, grant type, endpoints, and configured scopes.
- `principalName`: principal name tied to the authorization.
- `accessToken`: token type, token value, issued/expiry timestamps, and scopes (if present).
- `refreshToken`: depending on the flow and whether the server issued one.

Authorized clients are typically stored or retrieved through `ServerOAuth2AuthorizedClientRepository` or related services/managers in the Reactive architecture. They serve the **OAuth2 Client** when the application needs to call another API; having an access token does not make an inbound HTTP request an authenticated user.

| Aspect | User / Authentication | Authorized Client |
| --- | --- | --- |
| Question answered | Who is accessing the application? | Which client registration holds a token to call a resource? |
| Typical types | `OAuth2AuthenticationToken`, `OAuth2User`, `OidcUser` | `OAuth2AuthorizedClient` |
| Retrieved in controller via | `Authentication`, `Principal`, `@AuthenticationPrincipal` | `@RegisteredOAuth2AuthorizedClient` |
| Source in tests | `mockOAuth2Login()`, `mockOidcLogin()` | `mockOAuth2Client()` or test repository/manager |
| Proves real login/HTTP token exchange? | **No**, when mocked | **No**, when mocked |
| Used to verify | Identity, claims, authorities, and authorization | Registration, access token, scopes, passing token to outbound client |
| Common mistake | Confusing the principal with the access token | Assuming having a token means the request is logged in |

Example: Alice logs into a dashboard application via OIDC. In the same request, a controller might receive an `OidcUser` representing Alice and an `OAuth2AuthorizedClient` belonging to the `reports-api` registration to call the reports API. Tests must verify both **the right Alice** and **the right registration/token for reports-api** if the method uses both.

## 2. Where Do Argument Resolvers Operate?

WebFlux has a controller parameter resolution mechanism. Spring Security contributes authentication and OAuth2 Client data so matching parameters are resolved as HTTP requests flow through `SecurityWebFilterChain`.

```mermaid
sequenceDiagram
    participant T as WebTestClient
    participant F as SecurityWebFilterChain
    participant R as WebFlux argument resolvers
    participant C as Handler method
    T->>F: GET /api/combined
    F->>F: Populate Authentication in reactive security context
    F->>R: Forward request / exchange
    R->>R: @AuthenticationPrincipal → OAuth2User or OidcUser
    R->>R: @RegisteredOAuth2AuthorizedClient → OAuth2AuthorizedClient
    R->>C: Invoke method with both objects
    C-->>T: JSON containing selected fields
```

In WebFlux, the security context is bound to the **Reactor Context**, rather than assuming a fixed `ThreadLocal` is always readable. A handler can use `ReactiveSecurityContextHolder` when reading authentication inside a reactive stream; for method parameters, annotations let the framework resolve arguments at the HTTP boundary.

Three common parameter signatures:

```java
@GetMapping("/api/current-user")
Mono<String> currentUser(@AuthenticationPrincipal OAuth2User user) {
    return Mono.just(user.getName());
}

@GetMapping("/api/oidc-subject")
Mono<String> oidcSubject(@AuthenticationPrincipal OidcUser user) {
    return Mono.just(user.getSubject());
}

@GetMapping("/api/client-name")
Mono<String> clientName(
        @RegisteredOAuth2AuthorizedClient("reports-api")
        OAuth2AuthorizedClient client) {
    return Mono.just(client.getClientRegistration().getRegistrationId());
}
```

In tests, choose the right data-setup mechanism for each parameter. Using only `mockOAuth2Login()` without an authorized client for the needed registration will not guarantee the third parameter resolves properly.

## 3. Preparing the WebFlux Application and Test Suite

The examples align conceptually with Spring Security 6.x and Spring Boot 3.x; imports or certain annotations may vary slightly in newer versions. Typical dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

To stay focused on WebFlux, avoid letting `spring-boot-starter-web` accidentally make Spring Boot choose a Servlet application over Reactive when both starters are present. If the application configures web application type explicitly, confirm the test context loads the right application type before drawing conclusions about Reactive security.

### 3.1. SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveOAuth2SecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll()
            )
            .oauth2Login(Customizer.withDefaults())
            .oauth2Client(Customizer.withDefaults())
            .build();
    }
}
```

`oauth2Login()` enables the application's OAuth2 login flow. `oauth2Client()` enables OAuth2 Client support for tasks like managing authorized clients; the application also needs `ReactiveClientRegistrationRepository` and matching services/repositories. These configurers do not issue tokens by themselves when tests use mocks.

### 3.2. ClientRegistration for the Example

Below is a test registration declared in a `@Configuration` class. The URIs are illustrative and **are not called** by the mock tests later.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.InMemoryReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

@Configuration
class ReactiveOAuth2ClientConfig {

    @Bean
    ReactiveClientRegistrationRepository registrations() {
        ClientRegistration reportsApi =
            ClientRegistration.withRegistrationId("reports-api")
                .clientId("reports-client")
                .clientSecret("test-only-secret")
                .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                    AuthorizationGrantType.AUTHORIZATION_CODE)
                .redirectUri(
                    "{baseUrl}/login/oauth2/code/{registrationId}")
                .authorizationUri(
                    "https://idp.example.test/authorize")
                .tokenUri("https://idp.example.test/token")
                .userInfoUri(
                    "https://idp.example.test/userinfo")
                .userNameAttributeName("sub")
                .scope("reports.read")
                .clientName("Reports API")
                .build();

        return new InMemoryReactiveClientRegistrationRepository(
            reportsApi);
    }
}
```

Running a real Authorization Code flow requires a working provider and endpoints. The mock tests below use this registration only as metadata for the authorized client fixture. Never include production client secrets in documentation or tests. If Spring Boot already creates a registration bean from `application.yml`, avoid adding a duplicate bean that unintentionally overrides configuration.

## 4. Controller Receiving OAuth2User or OidcUser via @AuthenticationPrincipal

The controller below intentionally exposes only the *non-sensitive* fields needed to verify argument resolution. Never return access tokens, refresh tokens, or full ID tokens from an API just to make test assertions convenient.

```java
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveIdentityController {

    @GetMapping("/api/whoami")
    Mono<Map<String, String>> whoami(
            @AuthenticationPrincipal OAuth2User user) {
        return Mono.just(Map.of(
            "name", user.getName(),
            "sub", String.valueOf(user.getAttribute("sub"))
        ));
    }

    @GetMapping("/api/oidc")
    Mono<Map<String, String>> oidc(
            @AuthenticationPrincipal OidcUser user) {
        return Mono.just(Map.of(
            "subject", user.getSubject(),
            "issuer", String.valueOf(user.getIssuer())
        ));
    }

    @GetMapping("/api/authentication")
    Mono<Map<String, String>> authentication(
            Authentication authentication) {
        return Mono.just(Map.of(
            "principalName", authentication.getName(),
            "authenticated", Boolean.toString(
                authentication.isAuthenticated())
        ));
    }
}
```

`OAuth2User` represents an OAuth2 Login principal; `OidcUser` adds OpenID Connect details. If a request authenticates via HTTP Basic or another mechanism, the principal may **not** be an `OAuth2User`. Tests must supply the exact principal type expected by the method under test.

`@AuthenticationPrincipal` can also evaluate an expression—for example, a specific name or attribute—if needed by the application:
 
```java
@GetMapping("/api/subject")
Mono<String> subject(
        @AuthenticationPrincipal(expression = "attributes['sub']")
        String sub) {
    return Mono.just(sub);
}
```

Avoid forcing complex expressions onto every endpoint. For handlers reading multiple claims, passing `OAuth2User`/`OidcUser` directly is usually clearer and keeps contract tests straightforward.

## 5. Setting Up WebTestClient to Test Reactive Security

When you want to test WebFlux web filters and handler methods without opening an HTTP port, use `WebTestClient.bindToApplicationContext(...)` together with `springSecurity()` from `spring-security-test`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
class ReactiveOAuth2ArgumentTest {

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
}
```

This binding runs WebFlux dispatch and security web filters in memory. `mockOAuth2Login()`, `mockOidcLogin()`, and `mockOAuth2Client()` are designed for this in-memory server test style, not for sending a "mock principal" over the network to a remote application.

When using `@WebFluxTest` instead of `@SpringBootTest`, make sure the security config, client registrations, argument resolvers, and required handler beans are included in the slice; missing beans can keep the test from running real application logic. The example here uses a full context so the mechanics are easy to observe.

## 6. Verifying OAuth2User Is Passed Correctly to the Handler

In a typical test, you build an `OAuth2User` with the desired attributes and use `mockOAuth2Login()` to attach the principal to the request. No IdP needs to be running.

Place the tests below inside `ReactiveOAuth2ArgumentTest`. Imports:

```java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOAuth2Login;
```

Test:

```java
@Test
void oauth2UserIsResolvedFromReactiveSecurityContext() {
    OAuth2User alice = new DefaultOAuth2User(
        List.of(new SimpleGrantedAuthority("ROLE_USER")),
        Map.of("sub", "alice-123", "email",
               "alice@example.test"),
        "sub"
    );

    client.mutateWith(mockOAuth2Login().oauth2User(alice))
        .get()
        .uri("/api/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.name").isEqualTo("alice-123")
        .jsonPath("$.sub").isEqualTo("alice-123");
}
```

This test proves three things:

1. The security test configurer places `OAuth2AuthenticationToken`/`OAuth2User` into the request's security context.
2. WebFlux resolves the `@AuthenticationPrincipal OAuth2User` parameter in `whoami(...)`.
3. The handler reads the exact principal name/claims configured by the test.

**It does not prove** that the application redirected to a provider, received an authorization code, called the token endpoint, or fetched user-info over the network. Those steps are skipped by the helper. When the goal is strictly verifying that the handler receives the right user and returns the expected response, this is the right test layer.

### 6.1. Why Not Use mockUser() Instead of mockOAuth2Login()?

`mockUser("alice")` creates a username/password-style test identity, suitable for endpoints reading a generic `Authentication` or checking roles. However, a handler accepting `@AuthenticationPrincipal OAuth2User` expects a principal of the OAuth2 type and attributes; a generic mock user does not provide an `OAuth2User`.

If you pick the wrong helper, `@AuthenticationPrincipal` may inject `null`, causing the method to fail accessing attributes or trigger errors that look like WebFlux issues. Choose:

- `mockUser()` for handlers relying on standard principals, when the application actually supports them.
- `mockOAuth2Login()` for `OAuth2User` and OAuth2 Login authorities.
- `mockOidcLogin()` for `OidcUser` and mock ID token/user-info claims.

## 7. Verifying OidcUser and Claims Received by the Handler

In OIDC login, the principal is typically `OidcUser`. The `mockOidcLogin()` helper lets you set claims explicitly on the test ID token:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOidcLogin;

@Test
void oidcUserSubjectAndIssuerReachHandler() {
    client.mutateWith(mockOidcLogin().idToken(token -> token
            .claim("sub", "oidc-alice")
            .claim("iss", "https://idp.example.test")))
        .get()
        .uri("/api/oidc")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.subject").isEqualTo("oidc-alice")
        .jsonPath("$.issuer")
            .isEqualTo("https://idp.example.test");
}
```

This test confirms `@AuthenticationPrincipal OidcUser` is passed into the method by WebFlux and the method reads the right subject/issuer. If the project uses a customized `OidcUser`, configure the principal to match the application's contract.

**Limitation:** `mockOidcLogin().idToken(...)` constructs an ID token object from test claims. It does not verify the signature, issuer, audience, expiry, or nonce of a real ID token. A test accepting an untrusted issuer here is not a verified vulnerability; it simply reflects that the test **uses a mock principal**. To verify real OIDC login, test callbacks and the configured decoder/validators.

### 7.1. Testing Roles/Authorities Independently from Claims

For the `/api/reports` endpoint with rule `SCOPE_reports.read`, you can construct two requests:

```java
@Test
void oauth2UserWithRequiredAuthorityMayReadReports() {
    client.mutateWith(mockOAuth2Login().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
}

@Test
void oauth2UserWithoutRequiredAuthorityIsForbidden() {
    client.mutateWith(mockOAuth2Login().authorities(
            new SimpleGrantedAuthority("SCOPE_profile")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isForbidden();
}
```

These two cases require `GET /api/reports` to exist in the application. You can add it to the controller:

```java
@GetMapping("/api/reports")
Mono<String> reports() {
    return Mono.just("reports-visible");
}
```

The outcome tests the authorization policy against test-attached authorities. It **does not** prove the provider returned scope `reports.read` or that the application mapped claims/authorities from a real token. With OAuth2 Login, authorities are shaped by a user service or configured mapper; never assume every login automatically generates `SCOPE_...` authorities like a Resource Server.

## 8. Verifying OAuth2AuthorizedClient Received by the Handler

When the application must call an external API, the handler may need an `OAuth2AuthorizedClient` for a specific registration. Spring Security supports `@RegisteredOAuth2AuthorizedClient` on controller methods.

Example:

```java
import java.util.Map;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveAuthorizedClientController {

    @GetMapping("/api/client")
    Mono<Map<String, String>> clientDetails(
            @RegisteredOAuth2AuthorizedClient("reports-api")
            OAuth2AuthorizedClient authorizedClient) {
        return Mono.just(Map.of(
            "registrationId",
                authorizedClient.getClientRegistration()
                    .getRegistrationId(),
            "principalName", authorizedClient.getPrincipalName(),
            "tokenType",
                authorizedClient.getAccessToken()
                    .getTokenType().getValue()
        ));
    }
}
```

It intentionally returns only the registration ID, principal name, and token type. **Never return the token value or refresh token** in responses; if a test needs to verify the token is placed on an outbound request, capture the header at a local HTTP stub or mock service calling the external API.

### 8.1. Using mockOAuth2Client() to Supply an Authorized Client in Tests

`SecurityMockServerConfigurers.mockOAuth2Client()` creates an authorized client fixture for tests. Attach registration metadata and a mock access token:

```java
import java.time.Instant;
import java.util.Set;

import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.core.OAuth2AccessToken;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOAuth2Client;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOAuth2Login;
```

Use the test `registrations()` repository created in section 3.2 or inject `ReactiveClientRegistrationRepository` and look up the registration during setup:

```java
@Autowired
ReactiveClientRegistrationRepository registrations;

@Test
void controllerReceivesAuthorizedClientForExpectedRegistration() {
    OAuth2User alice = new DefaultOAuth2User(
        List.of(new SimpleGrantedAuthority("ROLE_USER")),
        Map.of("sub", "alice"),
        "sub"
    );

    ClientRegistration reports = registrations
        .findByRegistrationId("reports-api")
        .block(); // Block only at the test setup boundary.

    assertThat(reports).isNotNull();

    Instant now = Instant.now();
    OAuth2AccessToken testToken = new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "test-token-not-from-provider",
        now,
        now.plusSeconds(600),
        Set.of("reports.read")
    );

    client.mutateWith(mockOAuth2Login().oauth2User(alice))
        .mutateWith(mockOAuth2Client()
            .clientRegistration(reports)
            .principalName("alice")
            .accessToken(testToken))
        .get()
        .uri("/api/client")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.registrationId")
            .isEqualTo("reports-api")
        .jsonPath("$.principalName").isEqualTo("alice")
        .jsonPath("$.tokenType").isEqualTo("Bearer");
}
```

The snippet uses `assertThat` from AssertJ (static import `org.assertj.core.api.Assertions.assertThat`) along with `List`, `Map`, `OAuth2User`, `DefaultOAuth2User`, and `SimpleGrantedAuthority` introduced earlier. In this fixture, `principalName("alice")` stays consistent with the principal created by `mockOAuth2Login().oauth2User(alice)`. Supplying `mockOAuth2Client()` with the right registration lets the resolver pick the matching authorized client for `"reports-api"`.

What is proved:

- `clientDetails(...)` receives the `OAuth2AuthorizedClient`.
- The client registration ID is `reports-api`, not confused with another registration.
- The principal name and token type match the test fixture.

What is **not** proved:

- That the application sent an authorization redirect.
- That the Authorization Server issued an access token.
- That the token was refreshed, is still valid, or is accepted by the external API.
- That the HTTP token endpoint received a request.
- That `WebClient` actually attached the Bearer token to an outbound HTTP request.

`mockOAuth2Client()` skips real token issuance just as `mockOAuth2Login()` skips the login flow. The two helpers serve two different objects.

### 8.2. Checking Registration and Scopes in the Same Method

If a requirement states that the handler receives the authorized client's scopes, you can return non-sensitive fields for testing:

```java
@GetMapping("/api/client-scopes")
Mono<Map<String, Object>> scopes(
        @RegisteredOAuth2AuthorizedClient("reports-api")
        OAuth2AuthorizedClient client) {
    return Mono.just(Map.of(
        "registrationId",
            client.getClientRegistration().getRegistrationId(),
        "scopes", client.getAccessToken().getScopes()
    ));
}
```

With a fixture having `Set.of("reports.read")`, the test can verify:

```java
client.mutateWith(mockOAuth2Login().oauth2User(alice))
    .mutateWith(mockOAuth2Client()
        .clientRegistration(reports)
        .principalName("alice")
        .accessToken(testToken))
    .get()
    .uri("/api/client-scopes")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.scopes[0]").isEqualTo("reports.read");
```

However, the scope list here was created inside the mock `OAuth2AccessToken`. This only proves **the handler uses data from the authorized client properly**, not that the real provider granted that scope.

## 9. Verifying Both User and Authorized Client in the Same Handler

An endpoint needing both user identity and an authorized client can declare two parameters:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;

@GetMapping("/api/combined")
Mono<Map<String, String>> combined(
        @AuthenticationPrincipal OAuth2User currentUser,
        @RegisteredOAuth2AuthorizedClient("reports-api")
        OAuth2AuthorizedClient authorizedClient) {

    return Mono.just(Map.of(
        "currentUser", currentUser.getName(),
        "authorizedClientPrincipal",
            authorizedClient.getPrincipalName(),
        "registrationId",
            authorizedClient.getClientRegistration().getRegistrationId()
    ));
}
```

This method consumes two data sources. If both must belong to Alice, configure both explicitly:

```java
OAuth2User alice = new DefaultOAuth2User(
    List.of(new SimpleGrantedAuthority("ROLE_USER")),
    Map.of("sub", "alice"),
    "sub"
);

client.mutateWith(mockOAuth2Login().oauth2User(alice))
    .mutateWith(mockOAuth2Client()
        .clientRegistration(reports)
        .principalName("alice")
        .accessToken(testToken))
    .get()
    .uri("/api/combined")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.currentUser").isEqualTo("alice")
    .jsonPath("$.authorizedClientPrincipal").isEqualTo("alice")
    .jsonPath("$.registrationId").isEqualTo("reports-api");
```

This test style catches bugs related to **data-source identity**:

- The handler accidentally using an authorized client from another registration.
- The authorized client in the fixture belonging to a different principal than the current user.
- The controller mistakenly reading the client's name instead of the user's name.
- `@RegisteredOAuth2AuthorizedClient` being omitted, having the wrong registration ID, or lacking resolver support due to missing OAuth2 Client configuration.

A generic 200 response will not catch these mismatches. Assertions on user name, `principalName`, and `registrationId` verify exactly which objects WebFlux passed.

**Note on organizing the examples:** If putting this code into a single demo project, place `combined(...)` and `client-scopes(...)` inside the `ReactiveAuthorizedClientController` class from section 8 and ensure matching imports are present. Those are additional controller methods, not top-level Java methods.

## 10. Authorized Client Does Not Imply the User Is Logged In

In Spring Security, an `OAuth2AuthorizedClient` can exist in a repository for a principal or a flow like `client_credentials`, while the current request is not necessarily an OAuth2 Login session. Conversely, a logged-in user does not guarantee the application holds an authorized client **for every registration**.

At least four valid states must be distinguished:

| Request State | User Authentication | Authorized Client `reports-api` | Consequence |
| --- | --- | --- | --- |
| Login succeeded, client already holds token | Present | Present | Handler can receive both |
| Login succeeded, reports API not yet authorized | Present | Not necessarily present | Resolver/manager may trigger authorization or error |
| Authorized client stored for a registration, request unauthenticated | Missing or anonymous | May exist | Does not grant entry to `authenticated()` endpoints |
| Principal mocked via helper | Present per test fixture | Present only if fixture/repository supplies it | Does not prove real flow ran |

**Especially with `@RegisteredOAuth2AuthorizedClient`**, depending on `ReactiveOAuth2AuthorizedClientManager` and configuration, the resolver may load a saved client, look up the registration, request re-authorization, or initiate an appropriate flow. Therefore, when a client is **missing**, do not assume a single fixed HTTP status like 401 or 404. Define the application's contract: redirect to request authorization, return a controlled error, or execute only when a token is ready.

In unit tests of the handler, you can mock the repository/manager to drive the missing-authorized-client branch. In WebFlux integration tests, keep the app's real filter chain and config to verify the real branch.

## 11. Reactor Context and Using Identity Inside Services

In Reactive applications, controllers typically return `Mono`/`Flux` and services continue processing inside a Reactor chain. Accessing identity via `ThreadLocal`-based `SecurityContextHolder.getContext()` from an arbitrary thread may fail to reflect the real identity across schedulers or async boundaries. When reading authentication inside a reactive pipeline, use `ReactiveSecurityContextHolder`.

Service example:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class CurrentUserService {

    Mono<String> currentName() {
        return ReactiveSecurityContextHolder
            .getContext()
            .map(context -> context.getAuthentication())
            .filter(Authentication::isAuthenticated)
            .map(Authentication::getName);
    }
}
```

If the controller already receives `@AuthenticationPrincipal OAuth2User`, you can also pass the principal as a parameter to the service to make dependencies explicit and easier to test. Know whether data comes from an **argument resolver** or is read **inside the pipeline** when designing assertions.

A test for a handler method must verify the rendered value or that the service is called with the right principal. If the service reads Reactor Context directly, the test must execute the pipeline under the security context supplied by the WebFlux test configurer.

## 12. When You Need to Verify the Token Reaches WebClient

Confirming `@RegisteredOAuth2AuthorizedClient` supplies the right object to the handler is only the first step. If the business requirement states "the handler uses the authorized client's access token to call the reports API," add tests for the **outbound request**.

An appropriate test design:

1. The handler receives `OAuth2AuthorizedClient` for the `reports-api` registration.
2. The handler or service uses `WebClient`/an appropriate OAuth2 client exchange filter to call the external API.
3. A local HTTP stub receives the request to `/reports`.
4. The test verifies the HTTP request from the application includes `Authorization: Bearer <test-token>` or the credentials matching configuration.
5. The API stub returns data; the test checks that the handler transforms the response properly.

Example code **illustrating the service layer**, when the access token is passed explicitly:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

class ReportsGateway {

    private final WebClient webClient;

    ReportsGateway(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<String> fetch(OAuth2AuthorizedClient authorizedClient) {
        return webClient.get()
            .uri("/reports")
            .headers(headers -> headers.setBearerAuth(
                authorizedClient.getAccessToken().getTokenValue()
            ))
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

In production, you can configure `ServerOAuth2AuthorizedClientExchangeFilterFunction` or OAuth2 Client integration so `WebClient` obtains and refreshes tokens according to policy. Tests must match the mechanism the real application uses. Never mock the entire gateway and claim you verified the HTTP Authorization header; to test network headers, keep the `WebClient` path and inspect requests at the stub.

**Never put the token value in the response body or test logs** just to assert it. The outbound header recorded at a local HTTP stub is the proper place to check that the token was sent.

## 13. Distinguishing Helpers in spring-security-test

This is the easiest area to mix up when reading test code.

| WebFlux Helper | What Data Does It Create? | Directly Tests? | Does Not Test |
| --- | --- | --- | --- |
| `mockUser("alice")` | Authenticated username/password principal | Roles, authorization, generic `Principal` handlers | OAuth2 Login |
| `mockOAuth2Login()` | OAuth2 Login authentication and `OAuth2User` | Handlers receiving `OAuth2User`, post-login permissions | Redirects, state, authorization code, token/user-info endpoints |
| `mockOidcLogin()` | OIDC Login authentication and `OidcUser` | Handlers reading claims, post-OIDC-login permissions | Real ID token signature and validation |
| `mockOAuth2Client()` | `OAuth2AuthorizedClient` fixture | Resolver receiving matching registration/token | Token issuance, refresh, outbound HTTP, and IdP |
| `mockJwt()` | Resource Server JWT authentication | Authorization by JWT claims/authorities | Real JWT decoder/JWT signature |
| `mockOpaqueToken()` | Opaque Bearer authentication | Authorization by principal/scopes | Real introspection endpoint |

These helpers are designed to avoid network dependencies in tests of downstream logic. If the goal is "does the real HTTP request send the Bearer header or cookie?", use `WebTestClient.bindToServer()` with a running server, instead of trying to push a mock test context across a socket to another server.

## 14. Meaningful Negative Cases

### 14.1. No Authentication

On an endpoint protected by `authenticated()`, a request with no mock principal attached must be rejected or routed to the login entry point:

```java
client.get()
    .uri("/api/whoami")
    .exchange()
    .expectStatus().is3xxRedirection();
```

**The 3xx status here depends on OAuth2 Login configuration** and content negotiation. An application using an API entry point may return 401 instead of redirecting. Tests must assert the behavior designed for the application, rather than treating one status code as an absolute default for every configuration.

If a request with no authentication still returns 200 from the handler, inspect the URL matchers in `SecurityWebFilterChain`, the active test configurer, and whether the endpoint was unintentionally covered by `permitAll()`.

### 14.2. Wrong Principal Type

A handler expecting `@AuthenticationPrincipal OidcUser` needs an OIDC principal. A test using `mockOAuth2Login()` can lack ID token info, causing a `null` argument or handling errors. That signals the test setup does not match the login mechanism expected by the handler, unless the application intentionally supports both OAuth2 and OIDC.

You can type the parameter as `OAuth2User` if both principals are valid, since `OidcUser` implements `OAuth2User`. If the method strictly reads `getIdToken()`, use `OidcUser` and test OIDC.

### 14.3. Wrong Registration ID

If the annotation requests `@RegisteredOAuth2AuthorizedClient("reports-api")` while the fixture attaches only `billing-api`, the resolver will not inject the billing client into the reports method. Depending on manager/repository configuration, it may look up the reports registration, ask to authorize, or error. Verify the exact registration ID supplied; never treat all clients as interchangeable anonymous fixtures.

### 14.4. Authorized Client Belongs to Another Principal

If `mockOAuth2Login()` creates Alice while the authorized client belongs to Bob, a test accepting both without checking their relationship misses a business bug. For logic needing a token **on behalf of** the logged-in user, assert `authorizedClient.getPrincipalName()` matches `authentication.getName()`. If the system uses `client_credentials` or a service account, the naming contract may differ; test per that contract.

### 14.5. Access Token Permissions Differ from Authenticated User Permissions

`OAuth2User.getAuthorities()` and `OAuth2AuthorizedClient.getAccessToken().getScopes()` are two independent data sources. An app may let a user load a page while the access token lacks the scope to call an external API. When building fixtures, create a case where the user has access yet the client token lacks the required scope, then observe how the gateway handles a downstream 403 error. Never assume token scopes turn into user roles.

### 14.6. Tests Passing Because Security Filters Were Disabled

A `WebTestClient.bindToController(controller)` test without a WebFlux security chain can invoke the method directly without testing HTTP protection. When the goal covers both argument resolvers and access control, use `bindToApplicationContext(context).apply(springSecurity())` or a live server with a security chain; write an unauthenticated negative case to confirm the endpoint is actually protected.

## 15. Out-of-Memory Testing: Real OAuth2 Reactive Flow

The helpers above do not call an authorization server. When requirements demand proof that **the user or authorized client originated from a real OAuth2 flow**, build an integration test with a local IdP or HTTP stub.

An OAuth2 Login test scenario includes:

1. Start the WebFlux app on a test port with a local stub for authorization/token/user-info endpoints.
2. Send a login-initiation request to `/oauth2/authorization/{registrationId}` and observe `302 Location` containing `state`.
3. Simulate the authorization callback using that exact `state` and session/cookies from step 2.
4. Let OAuth2 Client execute the HTTP POST exchanging the code for tokens at the local token endpoint.
5. If needed, have the user-info endpoint return subject and authorities per fixture.
6. Send a request to `/api/whoami` after the callback with the issued cookie/session; verify the handler receives the expected user.
7. Send a request to an endpoint using `@RegisteredOAuth2AuthorizedClient`; verify the repository/manager returns the right registration/token.
8. Test failed token exchange, wrong state, or missing authorized client and confirm the app never treats those cases as logged in.

For OIDC, the token endpoint also returns an ID token; if the goal is checking signatures/claims, use a real decoder/validators with a test JWK/signed token rather than using `mockOidcLogin()` as proof.

These HTTP paths do not occur when calling `mockOAuth2Login()` or `mockOAuth2Client()`. A 200 result in a mock test only proves the method handles mock data properly. A 200 result after a real callback extends evidence to login/session/repository behavior, depending on which components were kept real.

## 16. Test Matrix for Reactive Handlers

| Case | Input Data | Receiving Mechanism | Key Assertion |
| --- | --- | --- | --- |
| OAuth2 user Alice | `mockOAuth2Login().oauth2User(alice)` | `@AuthenticationPrincipal OAuth2User` | Correct name/subject |
| OIDC user | `mockOidcLogin().idToken(...)` | `@AuthenticationPrincipal OidcUser` | `sub`, `iss` match fixture |
| User allowed to view reports | Mock login + `SCOPE_reports.read` authority | Security filter + handler | 200 |
| User missing permission | Mock login with another scope | Security filter | 403, handler not invoked |
| Reports authorized client | `mockOAuth2Client()` with reports registration | `@RegisteredOAuth2AuthorizedClient("reports-api")` | Registration ID, principalName, token type |
| Both user and client | Combine mock login + mock client | Two parameters in same method | Name and client principal match contract |
| Missing authentication | Request with no fixture | Protected endpoint | 401 or redirect per entry point |
| Missing/wrong registration | Fixture has only another registration | Authorized client resolver | Recovery/error/redirect branch per manager |
| Token relayed outbound | Mock client + real WebClient + local stub | Handler/service/gateway | Stub records Bearer header |
| User from real OAuth2 | Login callback + token/user-info HTTP stub | Post-session handler | Principal originates from callback |
| Client from real token exchange | Callback/client manager + HTTP stub | `@Registered...` | Authorized client stored/retrieved for right registration |

### Self-Check Hands-On Exercise

Suppose the application has an `/api/combined` endpoint that must display the logged-in user's name and the registration of the token used to call the reports API. Complete three test groups:

1. **User resolution:** use `mockOAuth2Login().oauth2User(alice)` and verify the endpoint receives `OAuth2User` with the right subject. Repeat with `mockOidcLogin()` if the handler needs an ID token/OIDC claims.
2. **Authorized client resolution:** use `mockOAuth2Client()` for `reports-api`, attach a fixture access token, and verify the handler receives the exact registration ID, `principalName`, and token type; do not expose the token value.
3. **Combined behavior:** combine both helpers and assert user name and client principal per contract. Test mismatched registration IDs, different user/client principals, and missing authorities to verify the test catches issues.

If the requirement states "this data comes from a real OAuth2 login/token endpoint," extend the test with an HTTP stub and callback/session instead of concluding from mock helpers alone.

**Completion Criteria:** The learner can distinguish the **request's principal**, the **registration's `OAuth2AuthorizedClient`**, and the **OAuth2 access token used for downstream APIs**; write `WebTestClient` tests ensuring WebFlux controllers receive the exact objects via `@AuthenticationPrincipal` and `@RegisteredOAuth2AuthorizedClient`; and clearly state that mock helpers do not prove redirects, token exchanges, ID token validation, or outbound HTTP occurred.
