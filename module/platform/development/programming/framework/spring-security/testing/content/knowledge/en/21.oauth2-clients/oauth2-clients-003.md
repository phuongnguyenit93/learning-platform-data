# Access Token, Scopes, and Expiration in Mock Data

In **OAuth2 Client** testing, a mock access token is more than just the string `"fake-token"`. Token data also includes the **token type**, **granted permissions (scopes)**, **issued timestamp (`issuedAt`)**, and **expiration timestamp (`expiresAt`)**. These properties determine how the application inspects the token before calling an external API, how Spring Security manages `OAuth2AuthorizedClient`, and how we distinguish permitted use cases from cases that lack permissions or require token renewal.

This lesson belongs to the **OAuth2 Clients** chapter of the **SPRING_SECURITY_TESTING** module. The goal is to test real authentication, authorization, and HTTP protection using `spring-security-test` in both Servlet and Reactive applications, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock OAuth2/OIDC data. The focus here is **controlling the contents of `OAuth2AccessToken` in test fixtures**, verifying that scopes and expiration are used accurately by the application, and understanding which parts still require integration tests with `OAuth2AuthorizedClientManager` or a mock authorization server.

> **Principle:** Having a token in a test does not mean that the token is valid or unexpired in a real system. The `oauth2Client()` tool prepares an `OAuth2AuthorizedClient`; it does not by itself prove that the authorization server issued the token, that token refresh ran, or that the resource server accepted those scopes.

## 1. Where Does OAuth2 Client Store Tokens?

In Spring Security OAuth2 Client, three data types commonly appear together:

- `ClientRegistration`: identifies a client application registered with an authorization server, including `registrationId`, `clientId`, grant type, token endpoint, and **configured/requested** scopes.
- `OAuth2AccessToken`: a specific access token, including `tokenValue`, `tokenType`, `issuedAt`, `expiresAt`, and the scopes **actually attached to the token**.
- `OAuth2AuthorizedClient`: binds a `ClientRegistration` to a principal name, access token, and, if present, a refresh token. This is the object used by repositories/services and authorized-client managers.

```mermaid
flowchart TB
    R["ClientRegistration: reports"] --> A["OAuth2AuthorizedClient"]
    P["Principal name: alice / service-account"] --> A
    A --> T["OAuth2AccessToken"]
    A --> RT["OAuth2RefreshToken (depends on grant)"]
    T --> V["tokenValue"]
    T --> S["scopes"]
    T --> I["issuedAt"]
    T --> E["expiresAt"]
    A --> C["WebClient / HTTP client"]
    C --> RS["Resource Server"]
```

For example, a client configuration requesting `reports.read` and `reports.write` does not guarantee that the issued token contains both scopes: the authorization server might grant only `reports.read`.

| Property | Location | Meaning | What to Assert |
|---|---|---|---|
| `registrationId` | `ClientRegistration` | Client identifier name in Spring | Correct client is selected for the request |
| `getScopes()` on registration | `ClientRegistration` | Configured scopes to request | Correct client-side configuration |
| `getScopes()` on access token | `OAuth2AccessToken` | Scopes represented by the token | Actual permissions used when calling the API |
| `tokenValue` | `OAuth2AccessToken` | Bearer credential string sent to the resource server | Accurate Bearer header; do not expose token in response/logs |
| `issuedAt` | `OAuth2AccessToken` | Time when the token was issued | Meaningful timestamp, not after `expiresAt` |
| `expiresAt` | `OAuth2AccessToken` | Time when the token expires | Unexpired, near-expiry, and expired cases |
| `principalName` | `OAuth2AuthorizedClient` | Identity linked to the authorized client | No mixing tokens across principals/registrations |
| `refreshToken` | `OAuth2AuthorizedClient` | Credential usable to request a new token under supported grants | Presence or absence of refresh token according to flow |

**Two distinct scope concepts:** `ClientRegistration.getScopes()` returns the registered/requested scopes; `OAuth2AuthorizedClient.getAccessToken().getScopes()` returns the scopes present on the currently stored access token. When testing behavior based on granted scopes, use the scopes on the **access token**, not the configured registration scopes as proof.

## 2. A Token Fixture with Complete Metadata

Spring Security represents a bearer token with `OAuth2AccessToken`, and does not require a mock token to be a syntactically valid JWT when the test only reads metadata. Its constructor accepts:

```java
new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "access-test-001",
        issuedAt,
        expiresAt,
        Set.of("reports.read"));
```

Key imports:

```java
import java.time.Instant;
import java.util.Set;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import static org.springframework.security.oauth2.core.OAuth2AccessToken.TokenType.BEARER;
```

Example fixture using fixed timestamps for illustration:

```java
Instant issuedAt =
        Instant.parse("2030-05-10T09:00:00Z");
Instant expiresAt =
        Instant.parse("2030-05-10T10:00:00Z");

OAuth2AccessToken token = new OAuth2AccessToken(
        BEARER,
        "not-a-real-jwt",
        issuedAt,
        expiresAt,
        Set.of("reports.read", "reports.export"));
```

At 09:20 UTC on a mock clock, the token has not reached `expiresAt`; at 10:10 UTC, the token is past expiration. **The string `not-a-real-jwt` is still a valid fixture for tests that only read `OAuth2AccessToken` metadata**. However, you cannot send this string to a real resource server and expect a JWT decoder to verify it successfully.

Basic assertions:

```java
assertThat(token.getTokenType()).isEqualTo(BEARER);
assertThat(token.getTokenValue()).isEqualTo("not-a-real-jwt");
assertThat(token.getScopes())
        .containsExactlyInAnyOrder(
                "reports.read", "reports.export");
assertThat(token.getIssuedAt()).isEqualTo(issuedAt);
assertThat(token.getExpiresAt()).isEqualTo(expiresAt);
```

When multiple scenarios are needed, create a factory with clear parameters instead of repeating timestamp strings across many tests.

### 2.1. Small, readable, reusable fixture factory

```java
final class AccessTokenFixtures {

    private AccessTokenFixtures() {}

    static OAuth2AccessToken token(
            String value,
            Instant issuedAt,
            Instant expiresAt,
            String... scopes) {

        return new OAuth2AccessToken(
                OAuth2AccessToken.TokenType.BEARER,
                value,
                issuedAt,
                expiresAt,
                Set.of(scopes));
    }

    static OAuth2AccessToken validAt(
            Instant now, String... scopes) {
        return token(
                "access-valid",
                now.minusSeconds(60),
                now.plusSeconds(1800),
                scopes);
    }

    static OAuth2AccessToken expiredAt(
            Instant now, String... scopes) {
        return token(
                "access-expired",
                now.minusSeconds(3600),
                now.minusSeconds(300),
                scopes);
    }

    static OAuth2AccessToken expiringSoon(
            Instant now, String... scopes) {
        return token(
                "access-near-expiry",
                now.minusSeconds(600),
                now.plusSeconds(15),
                scopes);
    }
}
```

In real code, place this class under `src/test/java` so test fixtures do not leak into production. This is a **data** helper, not the place that decides whether a token is valid or gets refreshed. Renewal rules belong to the client provider/manager and its corresponding clock skew configuration.

## 3. Using `oauth2Client()` to Load an Authorized Client in MockMvc

Spring Security Test provides the request post-processor:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Client;
```

Example:

```java
mockMvc.perform(get("/demo/client-info")
        .with(oauth2Client("reports")));
```

This technique prepares an `OAuth2AuthorizedClient` in the request's mock repository so components such as `@RegisteredOAuth2AuthorizedClient` can retrieve it. This approach is appropriate when the endpoint under test **depends on an authorized client** without needing to execute the full authorization-code redirect, token endpoint, or client-credentials grant.

The default values of `oauth2Client("reports")` serve basic examples: a simplified client registration, a default principal, and an access token with default scope `read`. **When the test subject is scopes or expiration, actively supply your own token**; do not let defaults mask the business branch you need to verify.

### 3.1. Demo controller returning only safe metadata

An application using OAuth2 Client can inject an authorized client into a controller:

```java
@RestController
@RequestMapping("/demo")
class ClientInfoController {

    @GetMapping("/client-info")
    Map<String, Object> clientInfo(
            @RegisteredOAuth2AuthorizedClient("reports")
            OAuth2AuthorizedClient client) {

        OAuth2AccessToken token = client.getAccessToken();

        return Map.of(
                "registrationId",
                    client.getClientRegistration().getRegistrationId(),
                "principalName",
                    client.getPrincipalName(),
                "scopes",
                    token.getScopes().stream().sorted().toList(),
                "canReadReport",
                    token.getScopes().contains("reports.read"),
                "issuedAt",
                    token.getIssuedAt().toString(),
                "expiresAt",
                    token.getExpiresAt().toString());
    }
}
```

Imports:

```java
import java.util.Map;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
```

This endpoint exists to demonstrate reading metadata, and **does not return `tokenValue`**. When building production APIs, also evaluate which metadata should be exposed; observing a scope in a token does not by itself replace authorization checks on the resource server.

### 3.2. MockMvc test for an unexpired token with read scope

The following example assumes a Spring Boot Servlet project with `spring-boot-starter-oauth2-client` enabled, matching OAuth2 Client and Security configurations, and `/demo/client-info` allowing the test principal access:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OAuth2ClientMetadataIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void mockClientCarriesGrantedScopesAndExpiry()
            throws Exception {

        Instant issuedAt =
                Instant.parse("2035-01-15T08:00:00Z");
        Instant expiresAt =
                Instant.parse("2035-01-15T09:00:00Z");

        OAuth2AccessToken accessToken =
                new OAuth2AccessToken(
                        OAuth2AccessToken.TokenType.BEARER,
                        "token-metadata-only",
                        issuedAt,
                        expiresAt,
                        Set.of("reports.read", "reports.export"));

        mockMvc.perform(get("/demo/client-info")
                    .with(user("alice"))
                    .with(oauth2Client("reports")
                            .principalName("alice")
                            .accessToken(accessToken)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.registrationId")
                        .value("reports"))
                .andExpect(jsonPath("$.principalName")
                        .value("alice"))
                .andExpect(jsonPath("$.canReadReport")
                        .value(true))
                .andExpect(jsonPath("$.scopes",
                        containsInAnyOrder(
                                "reports.read", "reports.export")))
                .andExpect(jsonPath("$.issuedAt")
                        .value(issuedAt.toString()))
                .andExpect(jsonPath("$.expiresAt")
                        .value(expiresAt.toString()));
    }
}
```

Static imports for the example:

```java
import static org.hamcrest.Matchers.containsInAnyOrder;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Other imports come from JUnit Jupiter, AssertJ, Spring Boot Test, `java.time.Instant`, `java.util.Set`, and `org.springframework.security.oauth2.core.OAuth2AccessToken`.

The fixture with the 2035 timestamp is only for illustrating stable metadata; **do not rely on a hardcoded date to assert a token is unexpired on the day CI runs**. When testing through a real auto-refresh mechanism, use an appropriate test clock or generate timestamps relative to controlled time. Depending on application configuration, `@RegisteredOAuth2AuthorizedClient` may go through the authorized-client manager; to observe pure metadata, ensure the provider does not inadvertently refresh the fixture.

### 3.3. Creating a token with a missing scope

You can swap in the fixture:

```java
OAuth2AccessToken accessToken = AccessTokenFixtures.validAt(
        Instant.now(), "reports.export");
```

Then:

```java
mockMvc.perform(get("/demo/client-info")
            .with(user("alice"))
            .with(oauth2Client("reports")
                    .principalName("alice")
                    .accessToken(accessToken)))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.canReadReport")
                .value(false))
        .andExpect(jsonPath("$.scopes",
                containsInAnyOrder("reports.export")));
```

`200 OK` here is the **valid outcome of the metadata-inspection endpoint**; the `canReadReport=false` field shows the token lacks the read scope. If a business endpoint in the client chooses to reject requests when a scope is missing, write a separate test for the branch returning `403` or a business error. **Do not assume Spring OAuth2 Client will automatically reject every user HTTP request simply because the access token used for an external API call lacks a scope**.

## 4. Distinguishing Three "Permission Sets" Often Mixed Up in Tests

There are three places related to permissions that are not identical:

1. **`ClientRegistration.getScopes()`**: the list of scopes the client application intends to request when obtaining a token.
2. **`OAuth2AccessToken.getScopes()`**: the scopes attached to the token issued to the client.
3. **`Authentication.getAuthorities()`**: the authorities of the principal currently in `SecurityContext`, usually built by login, method security, or a resource server.

Example:

```java
mockMvc.perform(get("/demo/client-info")
        .with(user("alice")
                .authorities(new SimpleGrantedAuthority(
                        "ROLE_USER")))
        .with(oauth2Client("reports")
                .principalName("alice")
                .accessToken(
                        AccessTokenFixtures.validAt(
                                Instant.now(), "reports.read"))));
```

In this request:

- Alice's `Authentication` has `ROLE_USER`.
- `OAuth2AuthorizedClient` has a token with `reports.read`.
- The token scope **does not automatically become** `SCOPE_reports.read` in Alice's `Authentication`.
- `hasAuthority("SCOPE_reports.read")` in the inbound `SecurityFilterChain` does not succeed just because the outbound client token contains `reports.read`.
- The resource server receiving the **outbound Bearer token** is responsible for enforcing scope policies on the called API.

| Check | Correct Data Source |
|---|---|
| Does the user accessing the application's endpoint have role `USER`? | `SecurityContext` / `Authentication` |
| Which scopes does the `reports` client request? | `ClientRegistration.getScopes()` |
| Does the token issued to `reports` contain `reports.read`? | `OAuth2AuthorizedClient.getAccessToken().getScopes()` |
| Does the reports API accept the token and read permission? | Resource server token verification and authorization |
| Does the client need a new token? | `OAuth2AuthorizedClientManager`/provider based on expiration and configuration |

Common mistake example:

```java
// WRONG if you want to check the scope of the outbound access token:
boolean canCallReportApi =
        authentication.getAuthorities().stream()
                .anyMatch(a ->
                        a.getAuthority()
                                .equals("SCOPE_reports.read"));
```

If the application actually wants to check whether the token used to call an external API has read scope, inspect the corresponding token:

```java
boolean canCallReportApi =
        authorizedClient.getAccessToken()
                .getScopes().contains("reports.read");
```

This is a **preliminary client-side check**. Do not treat it as final proof of resource access permission: the resource server must still verify the Bearer token, issuer, audience, expiration, and resource access policy.

## 5. Access Token Lifetime: issuedAt, expiresAt, and Clock Skew

`OAuth2AccessToken` carries two `Instant` timestamps:

- `issuedAt`: when the token was issued.
- `expiresAt`: when the token expires.

Example:

```text
09:00 UTC                09:59:30 UTC       10:00 UTC
|--- active token ------------|-- skew zone --| expired
     issuedAt                   30s before      expiresAt
```

The authorized client management system may consider a token **in need of early refresh** based on `clockSkew`. For example, a provider with a 30-second skew may treat a nearly expired token as needing renewal, even when `now` is still earlier than `expiresAt`. Therefore, a test that only checks `expiresAt.isAfter(Instant.now())` does not simulate Spring Security's token renewal policy.

Do not confuse:

- `accessToken.getExpiresAt()`: **stored metadata**.
- Provider's `Clock` and `clockSkew`: how the provider **interprets** that metadata during authorize/re-authorize.
- `exp` inside a JWT: a claim inside the token (if the token is a JWT). In mock OAuth2 Client tests, the token string need not be a JWT; metadata tests do not parse `exp` from the string.

### 5.1. Lifetime test case table

| Fixture | `issuedAt` | `expiresAt` relative to test clock | Goal |
|---|---|---|---|
| Well within lifetime | `now - 1 minute` | `now + 30 minutes` | Provider keeps existing token if re-authorization is not needed |
| Nearly expired | `now - 1 hour` | `now + 15 seconds` | With 30-second skew, provider proactively refreshes/renews |
| Expired | `now - 1 hour` | `now - 5 minutes` | Provider no longer considers the token valid |
| No token yet | None | None | Provider applies the appropriate grant to acquire an initial token |
| Expired, with refresh token | In the past | In the past | Refresh-token provider can request a new token |
| Expired, no refresh token | In the past | In the past | Refresh-token provider alone cannot refresh; client-credentials provider may issue a new one depending on grant |
| Expired token and token endpoint rejects | In the past | In the past | Handle renewal error; do not silently treat the old token as valid |

**Fixture rules:** Set `issuedAt` before `expiresAt`, use `Instant`/UTC, and choose time margins well away from boundaries when simply testing expired vs. unexpired cases. Use `Clock.fixed` when verifying time-sensitive behavior.

### 5.2. Pure metadata unit test

No ApplicationContext is needed to test the factory:

```java
@Test
void expiredFixtureKeepsExplicitTimeAndScope() {
    Instant now =
            Instant.parse("2030-05-10T10:00:00Z");

    OAuth2AccessToken token =
            AccessTokenFixtures.expiredAt(
                    now, "reports.read");

    assertThat(token.getIssuedAt())
            .isEqualTo(now.minusSeconds(3600));
    assertThat(token.getExpiresAt())
            .isEqualTo(now.minusSeconds(300));
    assertThat(token.getExpiresAt())
            .isBefore(now);
    assertThat(token.getScopes())
            .containsExactly("reports.read");
}
```

This test proves **the fixture has the expected data**, not that Spring refreshes the token automatically. To test renewal behavior, invoke the actual provider/manager.

## 6. `OAuth2AuthorizedClientManager` Decides Token Renewal

In Servlet applications, `OAuth2AuthorizedClientManager` manages authorization and re-authorization through one or more `OAuth2AuthorizedClientProvider` instances. Providers can support `authorization_code`, `refresh_token`, `client_credentials`, or other configured grants.

Example flow:

```mermaid
flowchart TD
    A["Find existing OAuth2AuthorizedClient"] --> B{"Token still valid per provider?"}
    B -->|Yes| C["Use existing token"]
    B -->|No| D{"Which grant and credentials are available?"}
    D -->|Refresh token| E["RefreshToken provider"]
    D -->|Client credentials| F["ClientCredentials provider requests new token"]
    D -->|Not supported| G["Cannot auto-refresh; handle error / request authorization"]
    E --> H["Call token endpoint"]
    F --> H
    H --> I{"Token response succeeded?"}
    I -->|Yes| J["Save updated OAuth2AuthorizedClient"]
    I -->|No| K["Handle error; do not fall back to sending old token"]
```

This diagram is a behavioral model; a specific `OAuth2AuthorizedClientProvider` may return `null` if it cannot or does not need to re-authorize. `OAuth2AuthorizedClientManager` decides how to retrieve/save the authorized client and handle the outcome. Do not assume that merely setting `expiresAt` in `oauth2Client()` causes Spring to always call a token endpoint.

### 6.1. The exact role of `oauth2Client()`

The post-processor:

```java
.with(oauth2Client("reports")
        .accessToken(expiredAccessToken))
```

**only supplies pre-built data**. It is not a full simulation of a token endpoint or refresh provider. To know what the system does when a token expires, the test must load a real `OAuth2AuthorizedClientManager`/provider with a mock token-response client to observe token renewal.

This is especially important when `@RegisteredOAuth2AuthorizedClient` or `WebClient` integrates a manager: some paths may invoke the manager, while others simply forward the provided authorized client directly. Outcomes must be asserted against the system's **actual** execution path.

## 7. Testing Refresh with a Real Provider and Mock Token Endpoint

Here is a small unit/integration example using a **real provider** and a mock `OAuth2AccessTokenResponseClient`. It lets you verify expiration, the new token's scopes, and the number of token-endpoint calls without an external authorization server over the network.

Suppose the client uses the `authorization_code` grant and already has an `OAuth2RefreshToken`. Use an appropriate `ClientRegistration`:

```java
ClientRegistration registration =
        ClientRegistration.withRegistrationId("reports")
                .clientId("reports-client-test")
                .clientSecret("secret-test-only")
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationUri(
                        "https://id.example.invalid/authorize")
                .tokenUri(
                        "https://id.example.invalid/token")
                .redirectUri(
                        "{baseUrl}/login/oauth2/code/{registrationId}")
                .scope("reports.read", "reports.export")
                .build();
```

No real HTTP call is made to the `.invalid` domain; that is only `ClientRegistration` metadata in the test provider. The token-response client will be stubbed.

### 7.1. Testing that an expired token is refreshed

```java
@Test
void expiredTokenWithRefreshTokenGetsReauthorized() {
    Instant now = Instant.now();
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);

    OAuth2AccessToken oldAccess =
            new OAuth2AccessToken(
                    OAuth2AccessToken.TokenType.BEARER,
                    "old-access",
                    now.minusSeconds(3600),
                    now.minusSeconds(300),
                    Set.of("reports.read"));

    OAuth2RefreshToken refreshToken =
            new OAuth2RefreshToken(
                    "refresh-test-only",
                    now.minusSeconds(3600));

    OAuth2AuthorizedClient previous =
            new OAuth2AuthorizedClient(
                    registration,
                    "alice",
                    oldAccess,
                    refreshToken);

    AtomicInteger tokenEndpointCalls =
            new AtomicInteger();

    OAuth2AccessTokenResponseClient<OAuth2RefreshTokenGrantRequest>
            fakeTokenEndpoint = grantRequest -> {

        assertThat(grantRequest.getRefreshToken().getTokenValue())
                .isEqualTo("refresh-test-only");

        tokenEndpointCalls.incrementAndGet();

        return OAuth2AccessTokenResponse
                .withToken("new-access")
                .tokenType(OAuth2AccessToken.TokenType.BEARER)
                .scopes(Set.of(
                        "reports.read", "reports.export"))
                .expiresIn(3600)
                .build();
    };

    OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                    .refreshToken(refresh -> refresh
                            .clock(clock)
                            .clockSkew(Duration.ofSeconds(30))
                            .accessTokenResponseClient(
                                    fakeTokenEndpoint))
                    .build();

    Authentication principal =
            new TestingAuthenticationToken(
                    "alice", "ignored", "ROLE_USER");

    OAuth2AuthorizationContext context =
            OAuth2AuthorizationContext
                    .withAuthorizedClient(previous)
                    .principal(principal)
                    .build();

    OAuth2AuthorizedClient updated =
            provider.authorize(context);

    assertThat(updated).isNotNull();
    assertThat(updated.getAccessToken().getTokenValue())
            .isEqualTo("new-access");
    assertThat(updated.getAccessToken().getScopes())
            .containsExactlyInAnyOrder(
                    "reports.read", "reports.export");
    assertThat(tokenEndpointCalls.get()).isEqualTo(1);
}
```

Key imports:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizationContext;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.core.OAuth2RefreshToken;
import org.springframework.security.oauth2.core.endpoint.OAuth2AccessTokenResponse;
import org.springframework.security.oauth2.client.endpoint.OAuth2AccessTokenResponseClient;
import org.springframework.security.oauth2.client.endpoint.OAuth2RefreshTokenGrantRequest;
```

`registration` in the test needs to be built beforehand from the snippet above or reside in a fixture factory. Spring Security provides `OAuth2AuthorizedClientProviderBuilder`, and most providers support clock/clock skew for controlled time testing; check the API for the library version your project uses.

**What this test proves:**

1. The old access token is clearly expired.
2. The authorized client has a refresh token.
3. The real provider observes expiration relative to the fixed `clock`.
4. The fake token endpoint only returns a new token and does not replace the refresh-decision logic.
5. Assertions prove the token changed, the new scopes are recorded in the result, and the token endpoint was called exactly once.

If you want to verify that **the manager persists** the newly issued token into `OAuth2AuthorizedClientRepository` or `OAuth2AuthorizedClientService`, add a test at the `OAuth2AuthorizedClientManager` level with a real test repository/service or spy and read back the stored data. The provider test above does not by itself prove persistence.

### 7.2. Unexpired token: refresh endpoint is not called

Using the same registration, principal, clock, and fake endpoint, replace `oldAccess` with:

```java
OAuth2AccessToken stillValid =
        new OAuth2AccessToken(
                OAuth2AccessToken.TokenType.BEARER,
                "valid-access",
                now.minusSeconds(60),
                now.plusSeconds(1800),
                Set.of("reports.read"));
```

Build the authorized client and `OAuth2AuthorizationContext` from the new token. When using only the refresh-token provider, an unexpired token means `provider.authorize(context)` produces no re-authorized client and `tokenEndpointCalls` must remain `0`:

```java
assertThat(provider.authorize(context)).isNull();
assertThat(tokenEndpointCalls.get()).isZero();
```

`null` here means the provider **did not perform re-authorization**; it must not be interpreted as the existing access token having disappeared. When using `OAuth2AuthorizedClientManager`, the manager also handles the existing authorized client and persistence according to its contract.

### 7.3. Nearly expired: verifying clock skew

Suppose `clockSkew=30 seconds` and `expiresAt=now + 15 seconds`. When the provider evaluates the token, it can treat the token as needing refresh **before the absolute expiration time**. Fixture:

```java
OAuth2AccessToken almostExpired =
        AccessTokenFixtures.expiringSoon(
                now, "reports.read");
```

Rebuild the authorized client/context with this token and a valid refresh token, then assert that the fake endpoint is called to obtain a new token. Do not assume a single default skew number across all Spring Security versions; always configure skew explicitly in tests when checking boundaries.

### 7.4. What if there is no refresh token?

If the grant is `authorization_code` but the authorized client has no refresh token, `RefreshTokenOAuth2AuthorizedClientProvider` alone cannot perform a refresh. When testing under that condition, do not assume Spring will automatically obtain a new token. The application may need to restart the authorization flow or use another mechanism.

With the `client_credentials` grant, there is typically no refresh token; when the access token expires, `ClientCredentialsOAuth2AuthorizedClientProvider` can **request a new access token** using client credentials, if configured. The **refresh token** mechanism and **client credentials re-issuance** are not the same. Create fixtures and response clients suited to each grant and verify requests hit the expected token endpoint.

## 8. Testing Minimal Scopes and Rejecting for the Right Reason

Suppose the application needs to call a reports API requiring `reports.read`. Four scenarios should be kept distinct:

| Scenario | Mock Token Data | Client Expectation | Resource Server Expectation |
|---|---|---|---|
| Has read scope, unexpired | `reports.read`, future `expiresAt` | Prepare/send token according to policy | If real token is valid and authorized: allow |
| Missing read scope, unexpired | Only `reports.export` | Client-side scope check (if any) blocks the call; or sends and receives downstream error | Rejected due to missing permission |
| Has read scope but expired | `reports.read`, past `expiresAt` | Manager re-issues if provider/grant supports it | Rejects expired token |
| Renewed token has narrowed scopes | Only `reports.export` | Re-read scopes **of the new token**, do not retain conclusions from the old token | Rejects read operation |

**The scopes of a new access token can differ from the old scopes**. Do not write a helper that simply copies `oldAccessToken.getScopes()` into the new token and conclude the system handled renewal properly. In refresh tests, scopes must come from the mock token response to measure the provider's real behavior.

### 8.1. Status codes at two different HTTP boundaries

Two requests must be distinguished:

1. **Inbound:** Browser/user calls a controller of the OAuth2 Client application.
2. **Outbound:** The OAuth2 Client sends a Bearer token to an external resource server.

A `MockMvc` test returning `200` for a metadata controller **does not prove** the resource server will accept the token. Similarly, a client missing an outbound scope does not automatically mean the inbound controller must return `403`: internal policy may choose to return a different business error, display a restricted state, or translate a downstream error into an appropriate response.

When you need to prove the resource server rejects a missing scope, test the resource server with an appropriate token/`Authentication`, or set up a local HTTP stub for the outbound call and assert the response is handled properly. When testing both applications, make clear which boundary a status belongs to.

## 9. Testing Which Bearer Token `WebClient` Sends

An OAuth2 Client commonly calls external services using `WebClient`. On Servlet, Spring Security provides `ServletOAuth2AuthorizedClientExchangeFilterFunction`; on Reactive, `ServerOAuth2AuthorizedClientExchangeFilterFunction`.

Servlet configuration example:

```java
@Bean
WebClient reportsWebClient(
        OAuth2AuthorizedClientManager authorizedClientManager) {

    ServletOAuth2AuthorizedClientExchangeFilterFunction oauth2 =
            new ServletOAuth2AuthorizedClientExchangeFilterFunction(
                    authorizedClientManager);

    return WebClient.builder()
            .apply(oauth2.oauth2Configuration())
            .build();
}
```

When a service has an authorized client and wants to use it for an outbound request:

```java
String response = reportsWebClient.get()
        .uri("https://reports.example.invalid/api/summary")
        .attributes(
                ServletOAuth2AuthorizedClientExchangeFilterFunction
                        .oauth2AuthorizedClient(authorizedClient))
        .retrieve()
        .bodyToMono(String.class)
        .block();
```

The domain in this example is a placeholder, not an endpoint to call in tests. When writing integration tests, replace the downstream URL with a **local HTTP stub**, then verify the received request:

```http
GET /api/summary HTTP/1.1
Authorization: Bearer access-valid
```

In the test, set expectations such as:

- The Bearer header contains the exact **tokenValue** of the selected authorized client.
- When changing `registrationId`/principal, another client's token is not sent by mistake.
- If the token is expired and the flow uses the manager to re-authorize, verify that the **newly issued** token is the one sent per policy.
- Token/refresh failures do not silently reuse an expired token when policy requires a fresh token.
- Do not print full Bearer tokens into test logs or application HTTP responses.

**Boundary warning:** Passing an `OAuth2AuthorizedClient` directly via a request attribute can follow a different path from the manager selecting/re-authorizing automatically when only `clientRegistrationId` is supplied. If the goal is to test automatic renewal, use the application's actual configuration and call path, and assert both the token-response client and downstream HTTP; do not assert only metadata on a test-constructed object.

## 10. `mockOAuth2Client()` on WebFlux and WebTestClient

Reactive applications can use the same `OAuth2AuthorizedClient` data type, while repositories/managers and test attachment follow WebFlux conventions:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Client;
```

Suppose there is a Reactive controller:

```java
@RestController
@RequestMapping("/demo")
class ReactiveClientInfoController {

    @GetMapping("/reactive-client-info")
    Mono<Map<String, Object>> inspect(
            @RegisteredOAuth2AuthorizedClient("reports")
            OAuth2AuthorizedClient client) {

        OAuth2AccessToken token = client.getAccessToken();

        return Mono.just(Map.of(
                "registrationId",
                    client.getClientRegistration().getRegistrationId(),
                "canReadReport",
                    token.getScopes().contains("reports.read"),
                "scopes",
                    token.getScopes().stream().sorted().toList(),
                "expiresAt",
                    token.getExpiresAt().toString()));
    }
}
```

Test example:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveClientInfoIT {

    @Autowired
    WebTestClient client;

    @Test
    void reactiveMockClientContainsExpectedAccessToken() {
        Instant now = Instant.now();

        OAuth2AccessToken accessToken =
                AccessTokenFixtures.validAt(
                        now, "reports.read");

        client.mutateWith(
                    mockOAuth2Client("reports")
                            .principalName("alice")
                            .accessToken(accessToken))
                .get()
                .uri("/demo/reactive-client-info")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.canReadReport").isEqualTo(true)
                .jsonPath("$.scopes[0]")
                        .isEqualTo("reports.read");
    }
}
```

This example assumes the test binds to a WebFlux application with Spring Security Test integrated and an appropriate OAuth2 Client configuration; you may need to apply `springSecurity()` when building `WebTestClient` manually with `bindToController`. In integration tests hitting a server on a random port, attaching a mock security context from an external network client does not behave like an in-process mock server; in that case, send real credentials over HTTP.

`mockOAuth2Client()` creates an authorized client in a **mock server-side repository**. It does not invoke a token endpoint, verify JWT signatures, or guarantee refresh tokens run automatically. To test renewal in Reactive applications, use a real `ReactiveOAuth2AuthorizedClientManager`/`ReactiveOAuth2AuthorizedClientProvider`, a reactive mock token-response client, and `StepVerifier` with a controlled clock.

### 10.1. Clock and refresh provider in Reactive

The Reactive API provides `ReactiveOAuth2AuthorizedClientProviderBuilder` and dedicated providers supporting `clock` and `clockSkew` on supported versions. When designing tests:

1. Construct an `OAuth2AuthorizedClient` with specific expiration timestamps.
2. Build the `ReactiveOAuth2AuthorizedClientProvider` matching the grant.
3. Supply a reactive mock response client returning a new token.
4. Call `authorize(context)` and observe the `Mono`.
5. Assert the new token/scopes and token-endpoint call count; use `StepVerifier` when verifying completion or errors.

Do not use `Thread.sleep()` to wait for a token to expire. Choose `Instant` timestamps with `Clock.fixed` or use a controllable test clock so tests stay fast and deterministic.

## 11. Ready-to-Use Test Matrix

A meaningful test suite should vary each attribute independently rather than trying to cram everything into a single case:

| Case | Token `scopes` | Lifetime | Refresh Token | What to Observe |
|---|---|---|---|---|
| C1 — has read permission | `reports.read` | Unexpired | Not relevant for this case | Client reads the right scope and sends the right token |
| C2 — missing read permission | `reports.export` | Unexpired | Not relevant | Missing-scope branch / downstream response is handled properly |
| C3 — multiple permissions | `reports.read`, `reports.export` | Unexpired | Not relevant | No scopes lost or added through the repository |
| C4 — no scopes | `[]` | Unexpired | Not relevant | Does not auto-assign `read` from defaults/config |
| C5 — expired | `reports.read` | `expiresAt` in the past | Present | Refresh occurs when provider supports it |
| C6 — nearly expired | `reports.read` | 15 seconds remaining | Present | Behavior matches configured skew |
| C7 — still valid | `reports.read` | 30 minutes remaining | Present | No unnecessary token endpoint call |
| C8 — expired, cannot refresh | `reports.read` | In the past | Absent | Does not silently use an outdated token |
| C9 — renewal changes scopes | `reports.read` → `reports.export` | New token unexpired | Present | Behavior evaluates the **new** scopes |
| C10 — two principals | Same scope | Unexpired | Optional | Does not pick up another principal's authorized client |
| C11 — two registrations | Same scope | Unexpired | Optional | Selects the right token by `registrationId` |
| C12 — token endpoint error | Old scope | Expired | Present | Error is handled without leaking credentials |

Use **positive controls** alongside negative cases: if a missing-scope test returns `403`, also include a valid-scope test that succeeds. If an expired-token renewal failure test exists, also include an unexpired-token test that does not call the token endpoint. These controls distinguish causes instead of relying only on status codes.

## 12. Common Mistakes When Designing OAuth2 Client Fixtures

| Symptom | Cause / Risk | How to Fix |
|---|---|---|
| Leaving only default `.with(oauth2Client())` | Default `read` scope masks missing-scope scenarios | Build `OAuth2AccessToken` with scenario-specific scopes |
| Using `ClientRegistration.getScopes()` to conclude a token has permission | Confuses configured scopes with granted scopes | Assert `authorizedClient.getAccessToken().getScopes()` |
| Using `@WithMockUser(authorities = ...)` to simulate outbound token permissions | Confuses inbound principal with outbound authorized client | Attach token via `oauth2Client().accessToken(...)` |
| Using `"fake-token"` while claiming JWT verification passed | Metadata fixture is not a real signed JWT | Separate Resource Server tests with genuinely signed Bearer JWTs |
| Token is expired but test only reads `getExpiresAt()` | Reauthorization logic never ran | Test real provider/manager with a mock response client |
| Token is expired with no refresh token, yet test expects refresh | Fixture does not match the grant | Choose the right grant and add a refresh token if needed |
| Test only checks `expiresAt > now` | Ignores clock skew | Test provider with explicit `Clock`/skew |
| Using a fixed past timestamp and expecting it to be valid | Test depends on the date CI runs | Derive timestamps from a test clock |
| Combining wrong scope, wrong principal, and expiry in one fixture | Unclear which condition caused rejection | Vary one condition per case |
| Copying old scopes into the new token | Masks bugs where token renewal narrows permissions | Take scopes from the mock token response |
| Mocking all of `OAuth2AuthorizedClientManager` when testing refresh | Renewal logic was removed from the test | Keep real provider/manager; mock the token-response client |
| Writing `tokenValue` to controller output/logs | Exposes Bearer credential | Test with markers and header assertions; avoid exposing tokens |
| `WebTestClient` over network using `mockOAuth2Client()` | Mock context is not sent to a real server | Use server-bound tests or send credentials over HTTP |
| Only asserting HTTP status from the client controller | Does not verify the downstream API actually received the Bearer token | Use an HTTP stub and inspect the `Authorization` header |

### 12.1. Be careful with sensitive token data

Even in tests, a Bearer token represents a credential. Use harmless dummy strings; never use tokens issued from a production tenant or copy real tokens from browser/network panels into fixtures. Avoid printing full `Authorization` headers into CI logs. When verifying outbound requests, use fixed test-only tokens and scrub or mask sensitive data before saving test recordings.

### 12.2. Be careful with principal names

`OAuth2AuthorizedClient` is bound to a `registrationId` and `principalName`. The principal may be a **user** in an authorization-code flow or an **application/service** identity in a client-credentials flow. Do not assume `principalName` is always the JWT `sub` or the logged-in username; create fixtures matching the mechanism your `OAuth2AuthorizedClientManager`/repository uses. When testing per-subject isolation, add two distinct principals and assert the client does not mix tokens.

## 13. Comprehensive Practice Exercise

Suppose a report management application uses the OAuth2 Client registration `reports`. User Alice logs into the application, and the application must use an access token to read the reports API from another server.

**Practice requirements:**

1. Create an `OAuth2AccessToken` with `issuedAt=now-1 minute`, `expiresAt=now+30 minutes`, `scopes=["reports.read"]`.
2. Use `MockMvc` with `.with(user("alice"))` and `.with(oauth2Client("reports").principalName("alice").accessToken(token))` to call the metadata-reading endpoint.
3. Assert `registrationId`, principal, scopes, `issuedAt`, and `expiresAt`; the endpoint must not return `tokenValue`.
4. Change the token scope to `reports.export`: verify the application does not turn it into `reports.read` and the read-permission check branch returns a missing-permission result.
5. Change the expiration to `expiresAt=now-5 minutes`: verify the **fixture** first and then use a real provider/manager to test re-authorization. Do not use MockMvc status alone as proof of refresh.
6. Create a refresh token and a mock token-response client: verify the provider calls it once, returns a new token, and reads the new scopes accurately.
7. Create a token well within its lifetime: verify the provider does not call the token endpoint.
8. Repeat loading the authorized client using `mockOAuth2Client()` if the application uses WebFlux; use `WebTestClient` integrated with Spring Security Test.
9. When an outbound `WebClient` is used, use an HTTP stub to verify the Bearer header and downstream error handling; do not draw conclusions from metadata without verifying the outbound request was sent.

Self-check questions: If `ClientRegistration` requests `reports.read` but `OAuth2AccessToken.getScopes()` only contains `reports.export`, which scopes should the application use to decide whether the currently issued token has read access? **The scopes on the access token**. If `expiresAt` has 15 seconds remaining while the provider has `clockSkew=30 seconds`, how can the provider handle it? **Treat the token as needing early renewal**. If `@WithMockUser(roles="ADMIN")` is set but the outbound access token lacks read scope, does the resource server automatically grant read access? **No**; the user's inbound role and the token's outbound scope are two separate authorization layers.

## 14. References

- [Spring Security — Testing OAuth 2.0 with MockMvc, including OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — OAuth2 Client Core Interfaces and Classes](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html)
- [Spring Security — Authorized Client Features (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html)
- [Spring Security — Testing OAuth 2.0 with WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Security — Reactive Authorized Client Features](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/authorized-clients.html)

When constructing `OAuth2AccessToken` instances in tests, set **granted scopes** and **expiration timestamps** intentionally. `oauth2Client()`/`mockOAuth2Client()` loads the right mock data to test requests and controllers; when renewal decisions need to be proven, run a real provider/manager with a controlled clock and token-response client. That way, tests stay fast while providing clear evidence of current token permissions, validity windows, and system behavior upon token expiration.
