# oauth2Client in MockMvc and OAuth2AuthorizedClient

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The **OAuth2 Clients** chapter focuses on Servlet/Spring MVC applications: how to use `oauth2Client(...)` in MockMvc to supply a mock `OAuth2AuthorizedClient` to a request and verify that the controller receives the expected authorized client.

After this lesson, you will be able to:

1. Explain the relationship between `ClientRegistration`, `OAuth2AccessToken`, and `OAuth2AuthorizedClient`.
2. Use `oauth2Client("registration-id")` to set up an authorized client in a MockMvc request.
3. Customize the registration, access token, scopes, and principal name.
4. Test controller parameters annotated with `@RegisteredOAuth2AuthorizedClient`.
5. Distinguish `oauth2Client()` from `oauth2Login()`, `oidcLogin()`, and `@WithMockUser`.
6. Identify the limitations of mock tokens and know when separate authorization server or outbound HTTP tests are needed.

## 1. What is OAuth2AuthorizedClient?

An OAuth2 Client application can obtain an access token to call a protected resource. Spring Security represents this information with `OAuth2AuthorizedClient`. This object associates a client registration with the issued token and the principal name used to store/look up the client.

| Component | Role |
| --- | --- |
| `ClientRegistration` | Configuration of an OAuth2 client: registration id, client id/secret, grant type, token URI, scopes, and client authentication method |
| `OAuth2AccessToken` | Access token, token type, issued/expires timestamps, and scopes |
| `OAuth2RefreshToken` | Refresh token if issued by the authorization server and retained by the application |
| `OAuth2AuthorizedClient` | Combines `ClientRegistration`, principal name, and access token (along with refresh token if present) |
| `OAuth2AuthorizedClientRepository` | Stores/reads authorized clients associated with the request and principal, typically via the HTTP session |
| `OAuth2AuthorizedClientService` | Stores/reads authorized clients by principal and registration at the service layer |

Example flow using client credentials:

~~~mermaid
flowchart LR
    A["Spring MVC Application"] --> B["OAuth2AuthorizedClientManager"]
    B --> C["ClientRegistration<br/>my-app"]
    C --> D["Token Endpoint"]
    D --> E["OAuth2AccessToken"]
    E --> F["OAuth2AuthorizedClient"]
    F --> G["Protected Resource"]
~~~

In a real flow, the manager may request a token from the token endpoint, create or update an authorized client, and then store it via a repository/service. However, when testing a controller or logic that uses an authorized client, running a real authorization server is usually unnecessary. Spring Security Test provides the `oauth2Client(...)` request post-processor to place a mock authorized client onto the request.

## 2. What Does oauth2Client(...) Do in MockMvc?

The static method `SecurityMockMvcRequestPostProcessors.oauth2Client(...)` creates an `OAuth2AuthorizedClient` and associates it with the request through `OAuth2AuthorizedClientRepository`. A controller can retrieve the client with `@RegisteredOAuth2AuthorizedClient` just as in the real application.

Minimal example:

~~~java
mockMvc.perform(get("/api/outbound")
        .with(oauth2Client("my-app")))
    .andExpect(status().isOk());
~~~

The value `"my-app"` is the **registration id**. The request post-processor creates a default registration, access token, and principal name so tests can run without calling an authorization server. Under the test support defaults, the client has client id `test-client`, client secret `test-secret`, principal name `user`, and an access token with scope `read`.

You can customize each part:

- `clientRegistration(ClientRegistration)`: use a specific registration.
- `clientRegistration(Consumer<ClientRegistration.Builder>)`: customize the registration builder.
- `accessToken(OAuth2AccessToken)`: replace the token and scopes.
- `principalName(String)`: set the principal name associated with the authorized client.

The `oauth2Client()` and `oauth2Client(String registrationId)` overloads have existed since Spring Security 5.3. Use the `spring-security-test` version that matches the Spring Security version in your application.

**Key distinction:** `oauth2Client(...)` sets up an **authorized client**; it does not automatically create an authenticated user in `SecurityContext`. If the endpoint also requires authentication, supply an identity using `@WithMockUser`, `with(user(...))`, `oauth2Login()`, or another appropriate mechanism.

## 3. Dependencies and Application Configuration

With Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

`spring-boot-starter-oauth2-client` provides OAuth2 Client support for the application; `spring-security-test` provides `oauth2Client(...)` and MockMvc utilities.

### 3.1. Client registration

Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          my-app:
            provider: test-idp
            client-id: app-client
            client-secret: test-secret
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - message:read
        provider:
          test-idp:
            token-uri: https://idp.example.test/oauth2/token
~~~

The registration id here is `my-app`. The token URI is the configured endpoint for the real application; tests using `oauth2Client(...)` supply a mock authorized client and therefore do not need to call this token endpoint. Do not put real secrets in committed configuration files; use a secret store or environment variables for real runtime environments.

### 3.2. SecurityFilterChain

File `SecurityConfiguration.java`:

~~~java
package example;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/outbound").authenticated()
                .anyRequest().permitAll()
            )
            .httpBasic(Customizer.withDefaults())
            .oauth2Client(Customizer.withDefaults())
            .build();
    }
}
~~~

`oauth2Client(Customizer.withDefaults())` enables OAuth2 Client support in the security configuration. The `authenticated()` rule requires the endpoint caller to be authenticated; the authorized client attached to the request is separate information. These two conditions do not substitute for each other.

If you build MockMvc manually with `webAppContextSetup(...)`, apply Spring Security integration:

~~~java
MockMvc mockMvc = webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

With Spring Boot's `@AutoConfigureMockMvc`, use the injected MockMvc instance and keep the default filter registration.

## 4. Receiving OAuth2AuthorizedClient in a Controller

Spring MVC can resolve an `OAuth2AuthorizedClient` parameter using the `@RegisteredOAuth2AuthorizedClient` annotation. The registration id in the annotation must match the registration provided by the test request.

File `OutboundController.java`:

~~~java
package example;

import java.util.stream.Collectors;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OutboundController {
    @GetMapping("/api/outbound")
    public ResponseEntity<String> outbound(
            @RegisteredOAuth2AuthorizedClient("my-app")
            OAuth2AuthorizedClient authorizedClient) {
        if (!authorizedClient.getAccessToken().getScopes().contains("message:read")) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN).body("missing scope");
        }

        String scopes = authorizedClient.getAccessToken().getScopes().stream()
            .sorted()
            .collect(Collectors.joining(","));

        String result = authorizedClient.getClientRegistration().getRegistrationId()
            + "|" + authorizedClient.getPrincipalName()
            + "|" + authorizedClient.getAccessToken().getTokenType().getValue()
            + "|" + scopes;
        return ResponseEntity.ok(result);
    }
}
~~~

This example returns the metadata needed to inspect the request. In a real application, do not return access tokens or client secrets to the caller; the controller typically passes the authorized client to a service or HTTP client used to call a protected resource.

## 5. Testing with the Default oauth2Client

File `OutboundControllerTest.java`:

~~~java
package example;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OutboundControllerTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "user", roles = "USER")
    void resolvesDefaultAuthorizedClient() throws Exception {
        mockMvc.perform(get("/api/outbound")
                .with(oauth2Client("my-app")))
            .andExpect(status().isOk())
            .andExpect(content().string("my-app|user|Bearer|read"));
    }
}
~~~

In this test:

1. `@WithMockUser(username = "user")` creates an Authentication to satisfy the `authenticated()` rule.
2. `oauth2Client("my-app")` adds an authorized client with registration id `my-app` to the test request/repository.
3. `@RegisteredOAuth2AuthorizedClient("my-app")` resolves the client and passes it into the controller.
4. The controller reads the registration id, principal name, token type, and scopes.

If you remove `@WithMockUser`, the endpoint may still be rejected because the caller is not logged in, even though the request post-processor supplied an authorized client. Conversely, having only `@WithMockUser` without an authorized client does not prove the controller receives the required OAuth2 client.

## 6. Customizing ClientRegistration, Principal, and Access Token

When application logic inspects a specific grant type, client id, or scope, provide explicit test data instead of relying on default values.

### 6.1. Creating a registration for client credentials

~~~java
private ClientRegistration serviceClientRegistration() {
    return ClientRegistration.withRegistrationId("my-app")
        .clientId("test-service-client")
        .clientSecret("test-service-secret")
        .clientName("Service client")
        .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
        .scope("message:read")
        .tokenUri("https://idp.example.test/oauth2/token")
        .build();
}
~~~

This snippet requires importing `ClientRegistration` from `org.springframework.security.oauth2.client.registration`, along with `ClientAuthenticationMethod` and `AuthorizationGrantType` from `org.springframework.security.oauth2.core`.

The helper snippet above also requires importing `OAuth2AccessToken` from `org.springframework.security.oauth2.core`, `Instant` from `java.time`, and `Set` from `java.util`.

### 6.2. Supplying the token and principal name

~~~java
OAuth2AccessToken accessToken = new OAuth2AccessToken(
    OAuth2AccessToken.TokenType.BEARER,
    "test-access-token",
    Instant.parse("2030-01-01T00:00:00Z"),
    Instant.parse("2030-01-01T00:05:00Z"),
    Set.of("message:read")
);

mockMvc.perform(get("/api/outbound")
        .with(oauth2Client("my-app")
            .clientRegistration(serviceClientRegistration())
            .principalName("user")
            .accessToken(accessToken)))
    .andExpect(status().isOk())
    .andExpect(content().string("my-app|user|Bearer|message:read"));
~~~

This example requires importing `OAuth2AccessToken`, `Instant`, and `Set`. In a test paired with `@WithMockUser(username = "user")`, the principal name is set to `user` to match the user that the repository uses as the lookup key for the authorized client. With client credentials, the principal name usually represents the application/service account identity in the repository; it does not mean the grant authenticated an end user.

You can also configure the registration directly on the request post-processor:

~~~java
mockMvc.perform(get("/api/outbound")
        .with(oauth2Client("my-app")
            .clientRegistration(builder -> builder
                .clientId("test-service-client")
                .clientSecret("test-service-secret")
                .clientName("Service client")
                .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
                .scope("message:read")
                .tokenUri("https://idp.example.test/oauth2/token"))
            .principalName("user")))
    .andExpect(status().isOk());
~~~

When the registration is already defined in the application, you can retrieve it from `ClientRegistrationRepository` instead of recreating it:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Autowired
ClientRegistrationRepository clientRegistrationRepository;

mockMvc.perform(get("/api/outbound")
        .with(oauth2Client("my-app")
            .clientRegistration(
                clientRegistrationRepository.findByRegistrationId("my-app"))))
    .andExpect(status().isOk());
~~~

Make sure the repository returns a non-null registration and that the registration id matches the annotation on the controller.

## 7. How Does oauth2Client Differ from oauth2Login and oidcLogin?

These request post-processors address different needs:

| Tool | Primary setup | When to use |
| --- | --- | --- |
| `oauth2Client("my-app")` | An `OAuth2AuthorizedClient` in the request's repository/session | The controller needs a client token to call another service |
| `oauth2Login()` | `OAuth2AuthenticationToken`, `OAuth2User`, and the associated authorized client | Testing an application logged in via OAuth2 Login |
| `oidcLogin()` | `OAuth2AuthenticationToken`, `OidcUser`, ID token/user info, and the associated authorized client | Testing OIDC principal/claims |
| `@WithMockUser` | Mock username/password Authentication with authorities | Testing standard URL/method authorization |

A request may require both an authenticated user and an independent client token:

~~~java
mockMvc.perform(get("/api/outbound")
        .with(oauth2Client("my-app")))
    .andExpect(status().isOk());
~~~

If the endpoint requires authentication, place `@WithMockUser` on the test method or add `.with(user("operator"))` to the request. If you want to test OAuth2 Login, use `oauth2Login()` rather than assuming `oauth2Client()` creates an `OAuth2AuthenticationToken`.

In scenarios where a user logs in with OAuth2 and the controller also receives the authorized client tied to that login, `oauth2Login()` may be the right choice: the test support links `OAuth2User` with an authorized client in the mock repository. For a client credentials grant not tied to a user, `oauth2Client()` expresses the intent more clearly.

## 8. Testing Scopes and Token-Dependent Behavior

A controller or service may check scopes before calling a protected resource. Create tokens with sufficient or missing scopes to test each branch.

~~~java
private OAuth2AccessToken tokenWithScopes(String... scopes) {
    return new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "test-access-token",
        Instant.parse("2030-01-01T00:00:00Z"),
        Instant.parse("2030-01-01T00:05:00Z"),
        Set.of(scopes)
    );
}
~~~

Request with the required scope:

~~~java
mockMvc.perform(get("/api/outbound")
        .with(oauth2Client("my-app")
            .principalName("user")
            .accessToken(tokenWithScopes("message:read"))))
    .andExpect(status().isOk());
~~~

Request missing the required scope:

~~~java
mockMvc.perform(get("/api/outbound")
        .with(oauth2Client("my-app")
            .principalName("user")
            .accessToken(tokenWithScopes("message:write"))))
    .andExpect(status().isForbidden())
    .andExpect(content().string("missing scope"));
~~~

The controller in section 4 explicitly requires the `message:read` scope, so a token with only `message:write` receives 403. If a controller merely reads the token and returns metadata, the request can still receive 200; in that case, the test should assert the scope content rather than status 403.

## 9. OAuth2AuthorizedClientRepository and Storage

`oauth2Client(...)` puts the authorized client into the request's repository mechanism so the controller can resolve it. `@RegisteredOAuth2AuthorizedClient` is handled by `OAuth2AuthorizedClientArgumentResolver` via Spring Security's authorized client management mechanism.

In Servlet applications, authorized clients are typically stored by registration id and principal name. With client credentials, the principal name is still useful as a storage key even though the token represents a service client rather than an end user.

If the application uses a custom repository, ensure that the request post-processor and the argument resolver/manager can both read the authorized client. If a separate test repository configuration is needed, you can use `HttpSessionOAuth2AuthorizedClientRepository` in a test configuration:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.web.HttpSessionOAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;

@TestConfiguration
class OAuth2ClientTestRepositoryConfiguration {
    @Bean
    OAuth2AuthorizedClientRepository authorizedClientRepository() {
        return new HttpSessionOAuth2AuthorizedClientRepository();
    }
}
~~~

This is a test configuration that supports storing authorized clients in the session. Add it only when the application's configuration or Spring Security version in the project requires this repository; do not create a second repository if auto-configuration already provides a suitable bean. If multiple repositories exist, verify which bean the security configuration and argument resolver actually use.

If the `@TestConfiguration` class is top-level, import it into the test with `@Import(OAuth2ClientTestRepositoryConfiguration.class)`; if declared as a nested static class inside the test, Spring Boot Test can detect it according to test configuration rules. Use only one way of providing the repository per test context.

## 10. What oauth2Client Does Not Test

The data created by `oauth2Client(...)` is declarative test fixture data. The token does not need to be issued or verified by an authorization server. Therefore, this test does not prove that:

- The client id/secret is actually accepted by the authorization server.
- The client credentials grant calls the token endpoint successfully.
- The client authentication method (for example `client_secret_basic` or `private_key_jwt`) works with a real server.
- The token signature, issuer, audience, expiration, or scopes are verified by an authorization server.
- A refresh token is used to renew an access token.
- An outbound HTTP request actually sends the bearer token to a protected resource.

If you need to test token acquisition, test `OAuth2AuthorizedClientManager` together with `OAuth2AccessTokenResponseClient` using a mock server or an HTTP stub for the token endpoint. If you need to test outbound calls, use a mock HTTP server to verify the request includes the `Authorization: Bearer ...` header. Keep these two flows separate from MVC tests that only verify the controller receives the expected `OAuth2AuthorizedClient`.

## 11. Common Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Controller does not receive the authorized client | Registration id in the annotation and request do not match | Compare `@RegisteredOAuth2AuthorizedClient("my-app")` with `oauth2Client("my-app")` |
| Endpoint returns 401 even though oauth2Client was called | An authorized client does not automatically create an Authentication | Add `@WithMockUser` or an appropriate login mechanism if the endpoint requires authentication |
| Registration not found | Missing `ClientRegistrationRepository` or the registration id is not configured | Check the OAuth2 Client starter and registration configuration |
| Unexpected scopes | Using the default token which has scope `read` | Use `.accessToken(...)` to set scopes explicitly |
| Authorized client is not resolved | The test repository is incompatible with the application repository | Check `OAuth2AuthorizedClientRepository` and the test configuration |
| Test assumes the token is valid | A mock token is not verified by an authorization server | Write separate tests for the token endpoint/decoder and outbound HTTP |
| Client credentials test depends on an unexpected user | The principal name used to store the client does not match the Authentication/repository key | Set `.principalName(...)` to match the authentication fixture |
| Using oauth2Client to test OAuth2 Login | Confusing an authorized client with OAuth2 Authentication | Use `oauth2Login()` or `oidcLogin()` for login principals |

Review checklist:

1. Does the registration id match across the annotation, post-processor, and repository?
2. Does the endpoint require a logged-in user separately from the authorized client?
3. Does the test set the principal name and scopes explicitly?
4. Is the repository used to store and resolve the client compatible?
5. Are the assertions verifying the controller's use of the client rather than inadvertently claiming to test a real token endpoint?
6. If outbound calls are in scope, does the test verify the bearer token header on the HTTP request?

## 12. Hands-on Exercises

**Exercise 1 — Default authorized client.** Use `oauth2Client("my-app")` with an endpoint having a `@RegisteredOAuth2AuthorizedClient("my-app")` parameter. Verify the default registration id, principal name, and scope.

**Exercise 2 — Separating authentication and authorized client.** Remove `@WithMockUser` from an endpoint requiring `authenticated()`, keep `oauth2Client(...)`, and observe the request being rejected. Add the user fixture back and explain the two distinct roles.

**Exercise 3 — Client credentials.** Create a `ClientRegistration` with grant type `client_credentials`, principal name `batch-service`, and scope `message:read`. Verify that the controller receives the expected data without calling a token endpoint.

**Exercise 4 — Scopes.** Create two mock access tokens: one with `message:read` and one with only `message:write`. Write assertions for both the allowed and denied branches.

**Exercise 5 — Distinguishing mock tests from integration tests.** Keep the MockMvc test using `oauth2Client()`, then write a separate test for `OAuth2AuthorizedClientManager` against a mock token endpoint. State clearly which part of the OAuth2 flow each test proves.

## 13. Key Takeaways

**`oauth2Client(...)` supplies a mock `OAuth2AuthorizedClient` to a MockMvc request to test controllers and token-consuming logic.** The registration id must match `@RegisteredOAuth2AuthorizedClient`; the access token, scopes, and principal name can be customized to test business branches.

An authorized client does not mean an authenticated user. Combine with `@WithMockUser` or `oauth2Login()` when the endpoint requires Authentication. Use separate tests for token acquisition, refresh, and outbound HTTP when real OAuth2 communication needs to be verified.

## References

- [Spring Security Reference — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [SecurityMockMvcRequestPostProcessors API — oauth2Client](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html)
- [OAuth2ClientRequestPostProcessor API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.OAuth2ClientRequestPostProcessor.html)
