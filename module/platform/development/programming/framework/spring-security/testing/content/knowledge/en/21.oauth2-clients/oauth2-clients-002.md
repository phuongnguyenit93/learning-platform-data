# registrationId, principalName, and Client Registration

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The **OAuth2 Clients** chapter focuses on how an OAuth2 client is identified in Spring Security: `registrationId` specifies which client configuration to use, `principalName` specifies which principal the authorized client is associated with, and what information `ClientRegistration` holds so Spring can execute the OAuth2 flow.

After this lesson, you will be able to:

1. Distinguish `registrationId`, `clientId`, and provider id.
2. Read a `ClientRegistration` from Spring Boot configuration and from the Java builder.
3. Explain why `OAuth2AuthorizedClient` requires both a registration and a principal name.
4. Understand the lookup key of `OAuth2AuthorizedClientService` and the role of `OAuth2AuthorizedClientRepository`.
5. Write MockMvc tests with an explicit registration id and principal name.
6. Spot errors involving a wrong registration id, wrong principal name, or confusing a service identity with an end user.

## 1. Three Identifiers That Do Not Mean the Same Thing

An OAuth2 Client configuration typically has three names that are easy to confuse:

| Name | Example | Meaning |
| --- | --- | --- |
| `registrationId` | `reports-client` | Local identifier key for the client configuration in the Spring application |
| `clientId` | `reporting-web-42` | Client identifier issued by the authorization server |
| Provider id | `company-idp` | Provider configuration name used to reference the authorization server's endpoints and metadata |

`registrationId` is not an OAuth2 protocol field sent to the authorization server. It is an internal key used by the application to find `ClientRegistration`. `clientId` is the client identifier sent in the relevant protocol steps, such as an authorization request or token request.

Configuration example:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          reports-client:
            provider: company-idp
            client-id: reporting-web-42
            client-secret: ${REPORTS_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - reports.read
        provider:
          company-idp:
            token-uri: https://identity.example.test/oauth2/token
~~~

In this example:

- The registration id is `reports-client` because it is the key under `registration`.
- The provider id is `company-idp` because the registration references this provider.
- The client id is `reporting-web-42` because that is the `client-id` value.
- The token URI comes from the provider configuration, not the registration id.

In Java, look up the registration by its local key:

~~~java
ClientRegistration registration =
    clientRegistrationRepository.findByRegistrationId("reports-client");
~~~

Do not pass `reporting-web-42` to `findByRegistrationId` just because it is the client id. The repository looks up by registration id.

## 2. ClientRegistration Describes the Client Configuration

`ClientRegistration` is the configuration description of an OAuth2 client. It contains the information Spring Security needs to build an authorization request or token request according to the chosen grant type.

Main property groups:

| Property | Purpose |
| --- | --- |
| `registrationId` | Internal key of the registration |
| `clientId`, `clientSecret` | Client credentials/identifier issued by the authorization server |
| `clientAuthenticationMethod` | How the client authenticates at the token endpoint |
| `authorizationGrantType` | Grant type, such as `authorization_code` or `client_credentials` |
| `redirectUri` | Callback URI for the authorization code flow |
| `scopes` | Scopes requested by the application |
| `authorizationUri` | Authorization endpoint |
| `tokenUri` | Token endpoint |
| `userInfoUri` | UserInfo endpoint if used |
| `userNameAttributeName` | Attribute name identifying the user from the UserInfo response |
| `jwkSetUri` / issuer metadata | Key/issuer information used for OIDC or token verification depending on the flow |
| `clientName` | Display name of the client |

A registration is not equivalent to a login session or an access token. The same registration can be used for multiple users or multiple token issuances.

### 2.1. Creating a registration in Java

~~~java
ClientRegistration reportsClient =
    ClientRegistration.withRegistrationId("reports-client")
        .clientId("reporting-web-42")
        .clientSecret("test-secret")
        .clientName("Reports client")
        .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
        .scope("reports.read")
        .tokenUri("https://identity.example.test/oauth2/token")
        .build();
~~~

Key imports:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
~~~

`withRegistrationId("reports-client")` sets the internal key. `clientId("reporting-web-42")` sets the client identifier issued by the authorization server. These two values are independent and do not need to be identical.

### 2.2. Registration for authorization code

For a client using the authorization code flow, the configuration also includes the authorization endpoint, redirect URI, and appropriate scopes:

~~~java
ClientRegistration webLogin =
    ClientRegistration.withRegistrationId("company-login")
        .clientId("web-portal-17")
        .clientSecret("test-secret")
        .clientName("Company login")
        .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
        .scope("openid", "profile", "email")
        .authorizationUri("https://identity.example.test/oauth2/authorize")
        .tokenUri("https://identity.example.test/oauth2/token")
        .userInfoUri("https://identity.example.test/userinfo")
        .userNameAttributeName("sub")
        .jwkSetUri("https://identity.example.test/oauth2/jwks")
        .build();
~~~

For OIDC, the `openid` scope signals OpenID Connect; issuer and JWK Set information are typically obtained from provider metadata or the corresponding configuration. Only configure endpoints that match the actual authorization server. Do not use a client credentials registration in place of an authorization code login configuration.

## 3. OAuth2AuthorizedClient Associates a Registration with a Principal

`OAuth2AuthorizedClient` represents an authorized client. It holds:

- The `ClientRegistration` for which the token was issued.
- The `principalName` used to associate the authorized client with a principal in the application.
- The `OAuth2AccessToken`.
- The `OAuth2RefreshToken`, if present.

Relationship:

~~~mermaid
flowchart TB
    A["ClientRegistration<br/>registrationId = reports-client"] --> C["OAuth2AuthorizedClient"]
    B["Principal<br/>principalName = alice"] --> C
    D["OAuth2AccessToken<br/>scope = reports.read"] --> C
    E["OAuth2RefreshToken<br/>(if present)"] --> C
    C --> F["Repository / Service"]
~~~

The registration describes **how the client application is configured**. The authorized client represents **which token was issued for that registration and which principal it is associated with**.

`principalName` is not `clientId`, nor is it necessarily the `sub` claim in the access token. It is the principal name Spring uses to associate the authorized client within the application. For user login, this value usually matches `Authentication.getName()`. For client credentials, the principal name may represent a service account or application identity chosen by the system.

### 3.1. Same registration, multiple principals

One `reports-client` registration can have separate authorized clients for `alice` and `bob`:

| registrationId | principalName | Meaning |
| --- | --- | --- |
| `reports-client` | `alice` | Token stored associated with user Alice |
| `reports-client` | `bob` | Token stored associated with user Bob |

These two authorized clients can have different access tokens, scopes, or expiration times even though they use the same registration configuration.

### 3.2. Same principal, multiple registrations

One principal `alice` can use multiple OAuth2 clients:

| registrationId | principalName | Example purpose |
| --- | --- | --- |
| `reports-client` | `alice` | Call the reports API |
| `calendar-client` | `alice` | Call the calendar API |
| `company-login` | `alice` | Client used for OIDC login |

Therefore, both registration id and principal name work together to distinguish an authorized client. Knowing only the username or only the client id is not enough to identify a specific authorized client.

## 4. principalName and Storage Keys

`OAuth2AuthorizedClientService` provides an API to load and save authorized clients using two values:

~~~java
OAuth2AuthorizedClient authorizedClient =
    authorizedClientService.loadAuthorizedClient(
        "reports-client",
        "alice"
    );
~~~

For service implementations following Spring's contract, the lookup key pair is:

~~~text
(clientRegistrationId, principalName)
~~~

`clientRegistrationId` selects the registration; `principalName` selects the subject associated with the authorized client. When saving a client:

~~~java
authorizedClientService.saveAuthorizedClient(authorizedClient, authentication);
~~~

the service uses the authorized client's registration id and the identity in the `Authentication` parameter to determine the storage key. Thus, `authentication.getName()` should be consistent with `authorizedClient.getPrincipalName()`. When loading or removing, pass the exact registration id and principal name pair used when saving.

`OAuth2AuthorizedClientRepository` operates at the web request layer: it accepts the request/response and `Authentication` to load or save the authorized client for the current request. The default repository may use the session; another configured repository may delegate storage to `OAuth2AuthorizedClientService`. Therefore, you should not assume every repository uses the same physical mechanism or session structure.

What must remain consistent is:

1. Which principal is the request carrying?
2. Under which principal name was the authorized client stored?
3. Does the registration id requested by the controller match the stored registration?

## 5. Where Is the Registration Id Used?

A registration id can appear in multiple places:

| Location | Example | Meaning |
| --- | --- | --- |
| YAML configuration | `registration.reports-client` | Key of the registration in configuration |
| `ClientRegistrationRepository` | `findByRegistrationId("reports-client")` | Load configuration by key |
| Controller argument | `@RegisteredOAuth2AuthorizedClient("reports-client")` | Request the authorized client for that registration |
| MockMvc test | `oauth2Client("reports-client")` | Create a mock authorized client for the request |
| Authorized client service | `loadAuthorizedClient("reports-client", "alice")` | Load the stored token by registration and principal |
| OAuth2 login URL | `/oauth2/authorization/company-login` | Registration id selects the client to start login |

The registration id must be consistent end-to-end. Changing the registration id in configuration while forgetting to update annotations or tests will cause Spring to look up the wrong registration.

## 6. Testing registrationId and principalName with MockMvc

Let's create an endpoint that returns non-sensitive metadata of the authorized client to verify that both values are resolved accurately. In a real application, never return an access token or client secret in a response.

### 6.1. Controller

~~~java
package example;

import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ClientInfoController {
    @GetMapping("/api/client-info")
    String clientInfo(
            @RegisteredOAuth2AuthorizedClient("reports-client")
            OAuth2AuthorizedClient client) {
        return client.getClientRegistration().getRegistrationId()
            + "|" + client.getClientRegistration().getClientId()
            + "|" + client.getPrincipalName();
    }
}
~~~

For this example to use the same OAuth2 Client mechanism in the application, the security configuration needs to enable OAuth2 Client support and require Authentication:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ClientSecurityConfiguration {
    @Bean
    SecurityFilterChain clientSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .oauth2Client(Customizer.withDefaults())
            .build();
    }
}
~~~

The `reports-client` registration is created from the OAuth2 Client configuration in section 1. When running tests in an application context, ensure this configuration class and the registration repository are loaded.

### 6.2. Test with explicit registration and principal

~~~java
package example;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ClientRegistrationIdentityTest {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    ClientRegistrationRepository clientRegistrationRepository;

    @Test
    @WithMockUser(username = "alice")
    void authorizedClientBelongsToAlice() throws Exception {
        mockMvc.perform(get("/api/client-info")
                .with(oauth2Client("reports-client")
                    .clientRegistration(clientRegistrationRepository
                        .findByRegistrationId("reports-client"))
                    .principalName("alice")))
            .andExpect(status().isOk())
            .andExpect(content().string(
                "reports-client|reporting-web-42|alice"));
    }

    @Test
    @WithMockUser(username = "bob")
    void sameRegistrationCanBelongToBob() throws Exception {
        mockMvc.perform(get("/api/client-info")
                .with(oauth2Client("reports-client")
                    .clientRegistration(clientRegistrationRepository
                        .findByRegistrationId("reports-client"))
                    .principalName("bob")))
            .andExpect(status().isOk())
            .andExpect(content().string(
                "reports-client|reporting-web-42|bob"));
    }
}
~~~

This example assumes the `reports-client` registration exists with client id `reporting-web-42` and the endpoint requires an authenticated user. `@WithMockUser` sets up Authentication; `oauth2Client(...)` supplies the authorized client; `principalName(...)` specifies the principal name associated with the authorized client.

Setting an explicit principal name helps the test express the relationship being verified. For user-scoped authorized clients, it should generally match `Authentication.getName()` to avoid creating test data that contradicts how the application saves and loads clients.

## 7. Client Credentials and Service principalName

The client credentials grant represents an application or service calling an API with the client's own permissions. No end user participates directly in the grant. Even so, `OAuth2AuthorizedClient` still needs a `principalName` so the system can store and distinguish authorized clients.

Example:

~~~java
import java.time.Instant;
import java.util.Set;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.OAuth2AccessToken;

OAuth2AccessToken accessToken = new OAuth2AccessToken(
    OAuth2AccessToken.TokenType.BEARER,
    "test-service-token",
    Instant.parse("2030-01-01T00:00:00Z"),
    Instant.parse("2030-01-01T00:05:00Z"),
    Set.of("reports.read")
);

OAuth2AuthorizedClient serviceClient =
    new OAuth2AuthorizedClient(
        reportsClient,
        "batch-report-worker",
        accessToken
    );
~~~

`batch-report-worker` is a principal name chosen by the application to identify the workload. It is not the client id, nor is it a subject automatically inferred by the authorization server from the token.

If two workers share the same registration:

| registrationId | principalName | Meaning |
| --- | --- | --- |
| `reports-client` | `nightly-report-worker` | Authorized client for the nightly job |
| `reports-client` | `reconciliation-worker` | Authorized client for the reconciliation job |

The system can store token state separately for each workload. In client credentials deployments, choose a principal name that is stable, traceable, and fits the lifecycle of the authorized client. Do not arbitrarily share a single name if multiple service identities need to be managed independently.

## 8. Common Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Registration not found | Used client id or provider id instead of registration id | Check the key under `registration` and use that exact value |
| Controller fails to resolve authorized client | Registration id in annotation differs from request | Align `@RegisteredOAuth2AuthorizedClient` and `oauth2Client(...)` |
| Authorized client not found | Principal name used when saving differs from principal name when loading | Compare `Authentication.getName()` with `principalName` |
| Alice receives another workload's token | Shared the same principal name across multiple client identities | Choose stable, distinct principal names for each subject |
| Registration has a token but owner is unknown | Only logged the registration id | Record the principal name as well under a safe logging policy |
| Client credentials treated as user login | Confused service principal with OAuth2 end-user principal | Separate client authentication from user authentication |
| Changing client id breaks registration lookup test | Confused `clientId` with `registrationId` in repository lookup | Use `findByRegistrationId`, check `getClientId()` separately |
| Multiple registrations call the same provider | Assumed provider id is the registration id | Each client registration has its own id even when sharing a provider |

### Debugging checklist

1. What is the key under `spring.security.oauth2.client.registration`?
2. What value does `ClientRegistration.getRegistrationId()` return?
3. Does `ClientRegistration.getClientId()` match the authorization server credentials?
4. Which endpoints is the provider id referencing?
5. Do the annotation and request post-processor share the same registration id?
6. Does the authorized client's principal name match the identity the application uses to save/load it?
7. Is the flow authorization code or client credentials; does the principal name represent a user or a service?

## 9. Hands-on Exercises

**Exercise 1 — Distinguishing the three ids.** Create a registration with id `billing-portal`, client id `billing-web-9`, and provider id `corp-idp`. Write a test confirming each API returns its respective value.

**Exercise 2 — Two users, one registration.** Use the same `billing-portal` with principal names `alice` and `bob` respectively. Verify that the controller receives the expected principal name in each request.

**Exercise 3 — Wrong registration id.** Change `oauth2Client("billing-portal")` to the client id `billing-web-9` in a test. Observe the resolution error, then fix it with the correct registration id.

**Exercise 4 — Client credentials.** Create an authorized client with principal name `nightly-billing-worker`. Explain why this value represents the workload and is neither a client id nor an end-user subject.

**Exercise 5 — Save and load.** Use `OAuth2AuthorizedClientService` to save a client with registration `billing-portal` and principal `alice`; load it back with the same key pair, then try changing one of the two values and observe the result.

## 10. Key Takeaways

**`registrationId` selects the OAuth2 Client configuration in the application; `clientId` identifies the client at the authorization server; `principalName` indicates which subject the authorized client is associated with.** These three values serve different roles and are not interchangeable.

`ClientRegistration` describes the client configuration. `OAuth2AuthorizedClient` combines the registration, principal name, and tokens. When testing or troubleshooting, use the correct registration id in the repository, annotation, and MockMvc post-processor, and keep the principal name consistent with the user or service identity the application uses to save and load the authorized client.
