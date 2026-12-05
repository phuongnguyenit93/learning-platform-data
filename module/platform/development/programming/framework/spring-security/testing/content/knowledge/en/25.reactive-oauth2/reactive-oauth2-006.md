# mockOAuth2Login and OAuth2User

In a Spring WebFlux application using OAuth 2.0 Login, a controller may need to know **who just logged in**, which attributes the provider returned, and whether the principal has enough permissions to call an API. If every test case had to redirect to an authorization server, sign in, and exchange an authorization code for tokens, controller tests would be slow, network-dependent, and hard to steer into insufficient-permission scenarios.

`spring-security-test` provides **`mockOAuth2Login()`** for `WebTestClient`: you inject a simulated `OAuth2AuthenticationToken` along with an `OAuth2User` into the security context of a Reactive request. That lets you test `@AuthenticationPrincipal OAuth2User`, attributes, authorities, and HTTP **200/401/403** outcomes without needing a real provider.

This lesson belongs to the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and HTTP protection on Servlet/Reactive stacks using MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, mock JWT/OAuth2/OIDC helpers, and allowed/denied cases. Here we dive into **Reactive OAuth2 Login**, making sure not to confuse `mockOAuth2Login()` with MockMvc's `oauth2Login()` or with OAuth2 Resource Server's `mockJwt()`.

## 1. Looking Clearly at Three Objects: Authentication, OAuth2User, and ClientRegistration

Spring Security OAuth2 Login creates an `OAuth2AuthenticationToken`. This object holds a principal of type `OAuth2User`, a set of `GrantedAuthority` instances, and the client registration identifier associated with the login.

| Component | Role in Tests | Example Assertions |
| --- | --- | --- |
| `OAuth2AuthenticationToken` | Represents a user authenticated via OAuth2 Login | Correct authentication type, matching `authorizedClientRegistrationId` |
| `OAuth2User` | Provides user name, attributes, and authorities | `getName()`, `getAttribute("id")`, `getAuthorities()` |
| `DefaultOAuth2User` | Implementation you can instantiate directly for tests | Configures `nameAttributeKey`, e.g., `id` |
| `ClientRegistration` | OAuth2 Client metadata for a provider | Registration ID `corporate`, `clientId`, authorization/token endpoints |
| `OAuth2AuthorizedClient` | Represents the grant and issued access/refresh tokens | Distinct from `OAuth2User`; requires separate token/repository tests |
| `SecurityWebFilterChain` | Checks whether the request is allowed to access the endpoint | `authenticated()`, `hasAuthority(...)` |

Suppose an identity provider returns the following attributes:

```json
{
  "id": "account-42",
  "name": "Lan Nguyen",
  "email": "lan@example.test",
  "department": "sales"
}
```

We want `OAuth2User.getName()` to return `account-42`, while `getAttribute("name")` returns `Lan Nguyen`. The two values **do not have to match**: the identifying field is normally determined by `nameAttributeKey` or provider configuration, and not every app uses email as the primary name.

In Reactive, security context is carried via **Reactor Context** (`ReactiveSecurityContextHolder`); do not assume `ThreadLocal`-based `SecurityContextHolder` always holds the same contents across asynchronous steps.

```mermaid
flowchart TD
    A[WebTestClient creates request] --> B[mutateWith mockOAuth2Login]
    B --> C[Simulated OAuth2AuthenticationToken]
    C --> D[OAuth2User principal]
    A --> E[SecurityWebFilterChain]
    C --> E
    E --> F{Authenticated and sufficient authorities?}
    F -->|No| G[401 or 403 depending on cause]
    F -->|Yes| H[WebFlux Controller]
    D --> I[@AuthenticationPrincipal OAuth2User]
    I --> H
    H --> J[HTTP response]
```

**Scope guarantee:** the diagram describes how a test injects simulated authentication into WebFlux to test logic inside the application. It **does not** describe the real Authorization Code flow: browser redirects, `state` verification, code exchange, UserInfo fetching, or verifying provider-signed tokens.

## 2. Dependencies and Proper Environment for WebTestClient

To follow the examples, you need Java 17+, Spring Boot 3.x, Spring WebFlux, Spring Security, JUnit 5, and `spring-security-test`. Sample Gradle configuration:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

The examples focus strictly on Mock WebFlux without contacting a real identity provider; production OAuth2 login still requires `ClientRegistrationRepository` / `ReactiveClientRegistrationRepository` and matching provider settings. Never put real client secrets, access tokens, or real accounts in fixtures.

Notes on choosing a test runner:

- `@WebFluxTest` creates a **slice** for controllers and WebFlux components, well suited to testing binding/HTTP policy; import the `SecurityWebFilterChain` you want to test.
- `@SpringBootTest` with a Reactive application context has broader scope; suited when you need services, filters, and near-production security configuration.
- `WebTestClient.bindToApplicationContext(context)` + `springSecurity()` tests web filters inside the context without starting an external HTTP server.
- `WebTestClient.bindToServer()` sends HTTP over the network; mock configurers **cannot inject security context into a remote server**. When testing a live server, send real credentials/tokens or valid cookies.

## 3. Reactive Controller Reading `@AuthenticationPrincipal OAuth2User`

Create a sample API with four endpoints: public, profile, a report-reading endpoint requiring `SCOPE_reports.read`, and a principal-kind diagnostic endpoint. A registration endpoint lets us verify `registrationId` on `OAuth2AuthenticationToken`.

```java
import java.security.Principal;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api")
class ReactiveProfileController {

    @GetMapping("/public")
    Mono<String> publicInfo() {
        return Mono.just("public");
    }

    @GetMapping("/profile")
    Mono<Map<String, String>> profile(
            @AuthenticationPrincipal OAuth2User user) {
        return Mono.just(Map.of(
            "principalName", user.getName(),
            "id", Objects.toString(user.getAttribute("id"), "(missing)"),
            "displayName",
                Objects.toString(user.getAttribute("name"), "(missing)")
        ));
    }

    @GetMapping("/reports")
    Mono<String> reports(@AuthenticationPrincipal OAuth2User user) {
        return Mono.just("reports-for:" + user.getName());
    }

    @GetMapping("/principal-kind")
    Mono<String> principalKind(
            @AuthenticationPrincipal OAuth2User user) {
        return Mono.just(user == null ? "not-oauth2-user" : "oauth2-user");
    }

    @GetMapping("/registration")
    Mono<String> registration(Principal principal) {
        if (principal instanceof OAuth2AuthenticationToken oauth2) {
            return Mono.just(oauth2.getAuthorizedClientRegistrationId());
        }
        return Mono.just("not-oauth2-login");
    }
}
```

`/profile` and `/reports` **intentionally** invoke methods on `OAuth2User`, ensuring a passing test must carry the right principal type. Meanwhile `/principal-kind` is designed not to dereference `null` so we can show how `@WithMockUser` or `mockUser()` differs from `mockOAuth2Login()`.

In real applications, validate attribute values before using them in business decisions. Do not treat the mere presence of `email` in attributes as proof that the email is verified.

## 4. Sample SecurityWebFilterChain for 200, 401, and 403 Scenarios

To demonstrate authorization without requiring a real OAuth2 provider, we use a test chain for the API. The chain protects every endpoint except `/api/public` and specifically requires `SCOPE_reports.read` for `/api/reports`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveProfileTestSecurity {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/public").permitAll()
                .pathMatchers("/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers(
                    "/api/profile",
                    "/api/principal-kind",
                    "/api/registration"
                ).authenticated()
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .build();
    }
}
```

Here `httpBasic()` provides the challenge for unauthenticated requests, so `GET /api/profile` without credentials typically returns **401 Unauthorized**. A request with a valid `OAuth2User` missing `SCOPE_reports.read` is denied with **403 Forbidden** at `/api/reports`. Status differentiation depends on the entry point/handler configured by the application; if `oauth2Login()` is enabled in production, unauthenticated browser requests may receive a **302 redirect** instead of 401.

**Why doesn't the chain call `oauth2Login()`?** Because this is a **dedicated test chain** to verify authentication already mocked by `mockOAuth2Login()`. It does not configure real OAuth2 authorization endpoints, client registrations, or login callbacks. For tests covering the full OAuth2 login flow, add `oauth2Login(Customizer.withDefaults())` in the **appropriate production configuration**, client registry, and test provider. Do not conflate these two scopes.

## 5. Creating a Base WebTestClient and Mutating Per Test

Use `WebTestClient` bound to the reactive application context and apply Spring Security test support:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@WebFluxTest(controllers = ReactiveProfileController.class)
@Import(ReactiveProfileTestSecurity.class)
class ReactiveOAuth2LoginTest {

    @Autowired
    ApplicationContext context;

    WebTestClient baseClient;

    @BeforeEach
    void setUp() {
        baseClient = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    // The @Test methods in the following sections belong in this class.
}
```

`apply(springSecurity())` is required when manually building a context-bound client to support `mockOAuth2Login()` and other security test configurers. Keep `baseClient` **without a default logged-in identity**, then derive dedicated clients per scenario:

```java
WebTestClient aliceClient =
    baseClient.mutateWith(mockOAuth2Login());
```

`mutateWith(...)` returns a new `WebTestClient` instance with the configurer applied; there is no need to call `build()` again. However, never call `baseClient.mutateWith(...)` and discard the returned value; requests sent through `baseClient` still run as the unauthenticated base client.

## 6. Explicitly Constructing OAuth2User Instead of Relying on Default Fixtures

If a controller reads claims such as `id`, `name`, or `department`, construct a principal with the **exact attribute set** and specify `nameAttributeKey`. `DefaultOAuth2User` fits well because it needs no provider contact.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;

final class ReactiveOAuth2Fixtures {
    private ReactiveOAuth2Fixtures() {}

    static OAuth2User user(String id, String displayName,
                           boolean canReadReports) {
        List<GrantedAuthority> authorities = new ArrayList<>();
        authorities.add(new SimpleGrantedAuthority("ROLE_USER"));
        if (canReadReports) {
            authorities.add(
                new SimpleGrantedAuthority("SCOPE_reports.read"));
        }

        return new DefaultOAuth2User(
            authorities,
            Map.of(
                "id", id,
                "name", displayName,
                "email", id + "@example.test"
            ),
            "id" // OAuth2User.getName() reads the value of this attribute.
        );
    }
}
```

Suppose Alice has `id = "alice-42"` and display name `"Alice"`:

- `getName()` returns `alice-42`, because `nameAttributeKey` is `id`.
- `getAttribute("name")` returns `Alice`.
- `getAuthorities()` always includes `ROLE_USER`, and includes `SCOPE_reports.read` only when `canReadReports = true`.

Keep the two datasets clearly separated:

1. **Attributes** describe the user: `id`, `name`, `email`. They do not automatically grant `SCOPE_reports.read`.
2. **Authorities** drive `hasRole`/`hasAuthority` rules. If an attribute should map to a permission, configure an appropriate converter policy in the application and write a dedicated test verifying that converter.

Passing a custom-built `OAuth2User` into `mockOAuth2Login()` makes tests explicit and avoids relying on library defaults that may vary across versions.

## 7. Verifying @AuthenticationPrincipal Actually Receives the Right OAuth2User

Add the imports and test method to `ReactiveOAuth2LoginTest`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.user.OAuth2User;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOAuth2Login;

@Test
void oauth2PrincipalHasExpectedNameAndAttributes() {
    OAuth2User alice =
        ReactiveOAuth2Fixtures.user("alice-42", "Alice", false);

    WebTestClient aliceClient =
        baseClient.mutateWith(mockOAuth2Login().oauth2User(alice));

    aliceClient.get().uri("/api/profile")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.principalName").isEqualTo("alice-42")
        .jsonPath("$.id").isEqualTo("alice-42")
        .jsonPath("$.displayName").isEqualTo("Alice");
}
```

In this request, `mockOAuth2Login()` creates the simulated `OAuth2AuthenticationToken`, while `.oauth2User(alice)` specifies the exact principal `@AuthenticationPrincipal OAuth2User` must receive. Assertions check not only **200**, but also values **read from the principal inside the controller**.

Avoid tests like this:

```java
baseClient.mutateWith(mockOAuth2Login()); // Returned client discarded.

baseClient.get().uri("/api/profile")
    .exchange()
    .expectStatus().isUnauthorized();
```

This snippet still uses the base client, so it does not demonstrate logging in. Perform requests using the **instance returned** by `mutateWith`.

## 8. Two Different Users and Anonymous Requests Stay Isolated

Alice's and Bob's logins must remain isolated within the same test class. Derive each client from the **same `baseClient`** rather than mutating Alice's client into Bob's:

```java
@Test
void aliceBobAndAnonymousRequestsStayIndependent() {
    WebTestClient aliceClient = baseClient.mutateWith(
        mockOAuth2Login().oauth2User(
            ReactiveOAuth2Fixtures.user("alice-42", "Alice", false)));

    WebTestClient bobClient = baseClient.mutateWith(
        mockOAuth2Login().oauth2User(
            ReactiveOAuth2Fixtures.user("bob-17", "Bob", false)));

    aliceClient.get().uri("/api/profile")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.principalName").isEqualTo("alice-42");

    bobClient.get().uri("/api/profile")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.principalName").isEqualTo("bob-17");

    // Call Alice again after Bob to catch identity leakage.
    aliceClient.get().uri("/api/profile")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.principalName").isEqualTo("alice-42");

    baseClient.get().uri("/api/profile")
        .exchange()
        .expectStatus().isUnauthorized();

    baseClient.get().uri("/api/public")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("public");
}
```

Expected outcome: Alice always stays Alice, Bob always stays Bob, and the base client has no logged-in `Authentication`. This test catches **accidental shared-client reuse** or stale principal data leaking across test calls.

The test above does not by itself prove real OAuth2 session isolation: `mockOAuth2Login()` supplies simulated authentication for HTTP tests. For browser session isolation requirements, add dedicated tests for `WebSession`, cookies, and `ServerOAuth2AuthorizedClientRepository`.

## 9. Authorization: Authenticated OAuth2User Does Not Imply Permission

`mockOAuth2Login()` establishes an authenticated state for the request. It **does not mean** the user automatically gains access to every endpoint. With `GET /api/reports` requiring `SCOPE_reports.read`, write both allowed and denied cases:

```java
@Test
void oauth2UserWithoutReportsAuthorityGets403() {
    WebTestClient viewer = baseClient.mutateWith(
        mockOAuth2Login().oauth2User(
            ReactiveOAuth2Fixtures.user("viewer-1", "Viewer", false)));

    viewer.get().uri("/api/reports")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void oauth2UserWithReportsAuthorityGets200() {
    WebTestClient reporter = baseClient.mutateWith(
        mockOAuth2Login().oauth2User(
            ReactiveOAuth2Fixtures.user("reporter-1", "Reporter", true)));

    reporter.get().uri("/api/reports")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("reports-for:reporter-1");
}

@Test
void anonymousRequestToReportsGets401() {
    baseClient.get().uri("/api/reports")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

Result matrix:

| Request | Authentication | `SCOPE_reports.read` | Expected |
| --- | --- | --- | --- |
| Anonymous | None | No | `401` in sample HTTP Basic config |
| OAuth2User `viewer-1` | Present | No | `403` |
| OAuth2User `reporter-1` | Present | Yes | `200`, matching body |

The two denial branches test two different things: **401** for unauthenticated; **403** for authenticated without the required authority. If the API uses OAuth2 Login in production, anonymous requests may redirect to the login page; adjust assertions to match the configured entry point rather than hardcoding statuses blindly.

### Can You Use `.authorities(...)` Instead of Building a New Principal?

Depending on the `spring-security-test` version, the `mockOAuth2Login()` mutator supports supplying authorities directly, for example:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

WebTestClient reporter = baseClient.mutateWith(
    mockOAuth2Login()
        .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")));
```

This is a concise way to test **policy**. However, when you want to verify attribute mapping or the provider's `nameAttributeKey`, construct an explicit `DefaultOAuth2User` and pass it to `.oauth2User(...)`. Never infer from an attribute like `department: "sales"` that the framework granted a corresponding authority.

## 10. Custom Client Registration and OAuth2AuthenticationToken

An application can support login across multiple OAuth2 providers. `ClientRegistration` holds provider metadata, while `OAuth2User` holds identity. `mockOAuth2Login()` can accept a custom registration to verify whether endpoints distinguish registrations.

Fixture factory (using illustrative URLs and secret only):

```java
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;

static ClientRegistration corporateRegistration() {
    return ClientRegistration.withRegistrationId("corporate")
        .clientId("test-corporate-client")
        .clientSecret("test-only-secret")
        .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
        .authorizationUri("https://idp.example.test/oauth2/authorize")
        .tokenUri("https://idp.example.test/oauth2/token")
        .userInfoUri("https://idp.example.test/userinfo")
        .userNameAttributeName("id")
        .scope("profile")
        .clientName("Test Corporate IDP")
        .build();
}
```

Example test:

```java
@Test
void oauth2AuthenticationContainsExpectedRegistrationId() {
    WebTestClient corporateClient = baseClient.mutateWith(
        mockOAuth2Login()
            .clientRegistration(corporateRegistration())
            .oauth2User(
                ReactiveOAuth2Fixtures.user("employee-8", "Minh", false)));

    corporateClient.get().uri("/api/registration")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("corporate");
}
```

This case confirms the controller receives `OAuth2AuthenticationToken` with **registrationId `corporate`** instead of an OAuth2 principal lacking provider details. Even so, it does not prove that the `/login/oauth2/code/corporate` callback was invoked, the provider is valid, an access token was issued, or the UserInfo endpoint returned data.

With real multi-issuer/provider logins, define a clear user identifier key (such as combining registration/issuer with subject) and write tests preventing accounts from different providers from merging accidentally due to matching emails or display names.

## 11. `@AuthenticationPrincipal` with `OAuth2User`, `mockUser`, and `mockOidcLogin`

Three principal types are frequently confused in tests:

| Tool | Typical Authentication / Principal Created | Primary Target |
| --- | --- | --- |
| `mockUser("alice")` | `UsernamePasswordAuthenticationToken` / `UserDetails` principal | Standard mock login, roles |
| `mockOAuth2Login()` | `OAuth2AuthenticationToken` / `OAuth2User` | OAuth2 Login, attributes, controller binding |
| `mockOidcLogin()` | `OAuth2AuthenticationToken` / `OidcUser` | OIDC Login, ID Token, and OIDC claims |
| `mockJwt()` | Resource Server JWT authentication / `Jwt` | API bearer JWTs, scopes/roles |

`OidcUser` extends `OAuth2User`, so an endpoint requiring `@AuthenticationPrincipal OAuth2User` can accept an `OidcUser`. The reverse is false: a plain `DefaultOAuth2User` has no `OidcIdToken`.

Test the difference **without letting the controller throw NullPointerException**:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@Test
void mockUserDoesNotCreateOAuth2User() {
    WebTestClient ordinaryLogin = baseClient.mutateWith(
        mockUser("alice").roles("USER"));

    ordinaryLogin.get().uri("/api/principal-kind")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("not-oauth2-user");
}

@Test
void mockOAuth2LoginProvidesOAuth2User() {
    WebTestClient oauth2Login = baseClient.mutateWith(
        mockOAuth2Login().oauth2User(
            ReactiveOAuth2Fixtures.user("alice-42", "Alice", false)));

    oauth2Login.get().uri("/api/principal-kind")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("oauth2-user");
}
```

With `@AuthenticationPrincipal`, when the principal type is not assignable to the parameter type, the default behavior returns `null`. The annotation supports `errorOnInvalidType = true` to raise `ClassCastException` on type mismatch. In real controllers, never rely on an accidental `NullPointerException` to trigger `401`/`403`; enforce access policies in `SecurityWebFilterChain` or method security, and handle principal types deliberately.

### Testing Attributes via `.attributes(...)`

When you do not need to construct a separate `DefaultOAuth2User`, you can edit the test attributes directly:

```java
WebTestClient oauth2Client = baseClient.mutateWith(
    mockOAuth2Login().attributes(attributes -> {
        attributes.put("sub", "provider-user-7");
        attributes.put("name", "Huy");
    }));
```

This is a quick way to check attribute-reading branches. If a controller expects `getName()` from key `id` or a provider uses `preferred_username`, supply a `DefaultOAuth2User` with the right `nameAttributeKey` instead of relying on the library's default fixture.

## 12. Inspecting OAuth2User in a Reactor Flow Without ThreadLocal

In WebFlux, a service needing the current user inside a Reactor pipeline can read the context via `ReactiveSecurityContextHolder`:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.oauth2.core.user.OAuth2User;
import reactor.core.publisher.Mono;

Mono<String> currentOauth2UserName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication())
        .filter(Authentication::isAuthenticated)
        .map(Authentication::getPrincipal)
        .ofType(OAuth2User.class)
        .map(OAuth2User::getName);
}
```

This example emits the name if the principal is an `OAuth2User`; for anonymous or mismatched principals, the pipeline completes empty. In controllers, `@AuthenticationPrincipal` is usually simpler. Inside Reactive services, avoid calling `SecurityContextHolder.getContext()` as a global source of truth because subscriptions can switch threads and the security context lives in Reactor Context.

If business logic needs additional permission checks, inspect authorities on `Authentication` or use Reactive method security. Having a `department` or `email` attribute on the principal does not automatically grant an authority in `GrantedAuthority`.

## 13. Cases Where `mockOAuth2Login()` Is Not Enough

This toolset **simulates post-login state**, not a full OAuth2 provider emulator:

| What You Want to Verify | Is `mockOAuth2Login()` Enough? | What to Add |
| --- | --- | --- |
| Controller receives right `OAuth2User` type and attributes | **Yes** | Custom `DefaultOAuth2User`, assert body |
| `hasAuthority` allows or denies HTTP | **Yes** if filter chain is accurate | 200/403 cases with specific authorities |
| Anonymous request is blocked | **Yes** | Use unauthenticated base client; assert entry point |
| Alice's data does not leak to Bob in tests | **Yes** for per-request mock principals | Two local clients, interleaved calls, assert principal |
| OAuth2 Authorization Code, PKCE, `state` | **No** | Integration test with test authorization server |
| Real access token, refresh token, authorized client storage | **Not enough** | Test `ReactiveOAuth2AuthorizedClientService`/`ServerOAuth2AuthorizedClientRepository` |
| OIDC ID Token, `nonce`, `iss`, `aud` | **No** | `mockOidcLogin()` for controller; real provider/decoder for token checks |
| JWT Resource Server signature and expiration checks | **No** | Test-signed bearer token and real `ReactiveJwtDecoder` |
| OAuth2 session and logout across browsers | **Not enough** | Test cookies, `WebSession`, OAuth2 authorized client, and logout |

A green test with `mockOAuth2Login()` can catch a controller accessing the wrong attribute or a misconfigured authorization rule in `SecurityWebFilterChain`. However, it **does not** confirm that production client registration has the right redirect URI, the provider returned valid info, or real tokens were persisted/refreshed.

In integration tests of the login flow, those differences usually require mocking the authorization server rather than only mocking `SecurityContext`. For bearer APIs, use `mockJwt()` or real JWTs as appropriate; do not substitute `mockOAuth2Login()` because the two `Authentication` types mean different things.

## 14. Common Errors and Diagnostics

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `mockOAuth2Login()` has no effect | Called `mutateWith` and discarded returned client | Assign `WebTestClient loginClient = baseClient.mutateWith(...)` and use the new instance |
| Request still returns `401` | Test did not apply security configurer or sent via base client | Use `bindToApplicationContext(...).apply(springSecurity())`, check which client sends |
| Request receives `403` instead of `200` | `OAuth2User` lacks the authority required by policy | Compare `hasAuthority("SCOPE_reports.read")` and `getAuthorities()` |
| Controller throws `NullPointerException` | `@AuthenticationPrincipal OAuth2User` received another principal type | Use `mockOAuth2Login()`, or handle wrong type intentionally |
| `getName()` differs from email or display name | `nameAttributeKey` differs from expected attribute name | Build `DefaultOAuth2User` with the right key name; assert each value separately |
| Wrong `registrationId` | Test uses default registration | Call `.clientRegistration(...)` and assert `OAuth2AuthenticationToken` |
| Tests pass individually but fail as a suite | Shared client with identity, leaked mock state/cookies | Use clean base client in `@BeforeEach`, create local clients per scenario |
| `@WithMockUser` has permissions yet cannot read OAuth2 attributes | `@WithMockUser` does not create `OAuth2User` | Use `mockOAuth2Login()` with the right principal |
| Test claims "OAuth2 token verified" without hitting provider | Mock configurer injected Authentication | Separate controller tests from Authorization Code/token verification tests |

### Distinguishing Mock Clients from Real HTTP Clients

`WebTestClient.bindToServer()` communicates over HTTP/TCP with a running server. It cannot pass a Java `OAuth2User` object directly into a remote server's `ReactiveSecurityContextHolder`. For this testing style, `.mutateWith(mockOAuth2Login())` fits when the client is bound to a mock WebFlux context; when hitting a live server, test over the protocol using login cookies, HTTP redirects, or bearer credentials.

## 15. Hands-On Exercise with Allowed and Denied Cases

Add `GET /api/team` returning `team` from `OAuth2User` attributes and requiring the `SCOPE_team.read` authority. Complete these steps:

1. Create Alice's `DefaultOAuth2User` with `id=alice-42`, `name=Alice`, `team=backend`, `ROLE_USER`, and `SCOPE_team.read`. Use `mockOAuth2Login().oauth2User(alice)` to assert `200` and response `backend`.
2. Create Bob with `team=frontend` and only `ROLE_USER`; assert `403` when calling `GET /api/team`.
3. Use the unauthenticated base client; assert the request to `/api/team` is denied (e.g., `401` with the HTTP Basic entry point).
4. Interleave calls from Alice → Bob → Alice and verify team values/responses are never overwritten or mixed up.
5. Use `mockUser("alice")` to call `/api/principal-kind` and confirm it does not receive an `OAuth2User`; explain the difference from `mockOAuth2Login()`.
6. Configure a `ClientRegistration` with `registrationId=corporate` and assert `/api/registration` returns `corporate`.
7. Write an extra test attempting `.with(mockOAuth2Login())` which is **invalid in Reactive**: fix it to `WebTestClient.mutateWith(mockOAuth2Login())`; contrast Servlet MockMvc and WebFlux APIs.

**Completion Criteria:** properly use `SecurityMockServerConfigurers.mockOAuth2Login()` on `WebTestClient`; construct an `OAuth2User` with explicit attributes and authorities; verify `@AuthenticationPrincipal`, `OAuth2AuthenticationToken`, 200/401/403; keep the base client clean; and understand the boundary between **post-login principal testing** and **real OAuth2/OIDC flow testing**.

### References

- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockOAuth2Login()`, `mockOidcLogin()`, `mockJwt()`, and user customization options.
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): integrating `springSecurity()`, `mutateWith(...)`, and security test configurers.
- [Spring Security — OAuth 2.0 Login for Reactive](https://docs.spring.io/spring-security/reference/reactive/oauth2/login/index.html): OAuth2 Login model and real login configuration.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): binding the client to context or server and verifying HTTP responses.
