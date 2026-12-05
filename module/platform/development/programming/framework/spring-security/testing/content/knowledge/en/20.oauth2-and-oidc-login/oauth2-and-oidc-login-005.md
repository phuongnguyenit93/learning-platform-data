# Customizing ClientRegistration for Login Contexts

In a Spring Security application, users may choose to log in using the company's OpenID Connect (OIDC), an external OAuth2 provider, or a partner's identity system. To control which client is used, where the browser is redirected, which callback is received, and which scopes are requested, Spring Security uses **`ClientRegistration`**.

This lesson belongs to the **OAuth2 and OIDC Login** chapter of the **SPRING_SECURITY_TESTING** module. The module's goal is to verify authentication, authorization, and real HTTP protection using `spring-security-test` on **Servlet** and **Reactive** applications. Learners combine `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC principals to verify both allowed and denied requests. Here, the focus is on customizing `ClientRegistration` and proving that the login configuration is actually applied.

## 1. What Does ClientRegistration Describe?

A `ClientRegistration` describes **our application as registered with an Authorization Server/Identity Provider**:

| Property | Meaning During Login | Example |
|---|---|---|
| `registrationId` | Internal key to select the client configuration in Spring Security | `corporate` |
| `clientId` | ID issued to the application by the IdP | `portal-web` |
| `clientSecret` | Confidential client secret, if required by the authentication method | Read from secret store |
| `clientAuthenticationMethod` | How the client authenticates with the token endpoint | `client_secret_basic` |
| `authorizationGrantType` | OAuth2 flow in use | `authorization_code` |
| `redirectUri` | Callback URI, which may contain template variables | `{baseUrl}/login/oauth2/code/{registrationId}` |
| `scopes` | Requested permissions/claims | `openid`, `profile`, `email` |
| `authorizationUri` | Endpoint where the browser is sent to obtain an authorization code | `https://login.example.test/authorize` |
| `tokenUri` | Endpoint to exchange the code for tokens | `https://login.example.test/token` |
| `jwkSetUri` | Endpoint holding public keys to verify OIDC ID tokens | `https://login.example.test/jwks` |
| `issuerUri` | Trusted issuer identity of the IdP | `https://login.example.test` |
| `userInfoUri` | Endpoint providing user information when used | `https://login.example.test/userinfo` |
| `clientName` | Human-readable name in the login UI | `Corporate Login` |

**Do not confuse `registrationId` with `clientId`.** `registrationId` is the key for selecting configuration in the application, whereas `clientId` is issued by the identity provider. Likewise, `issuerUri` identifies the token issuer and does not necessarily match `authorizationUri` or the application's hostname.

### ClientRegistration in the Authorization Code Flow

```mermaid
sequenceDiagram
    actor Browser
    participant App as Spring Security Client
    participant Repo as ClientRegistrationRepository
    participant IdP as Authorization Server / OIDC IdP
    Browser->>App: GET /oauth2/authorization/corporate
    App->>Repo: findByRegistrationId("corporate")
    Repo-->>App: ClientRegistration
    App-->>Browser: 302 authorizationUri?client_id=...&state=...&redirect_uri=...
    Browser->>IdP: Visit authorization endpoint
    IdP-->>Browser: Redirect to callback with code + state
    Browser->>App: GET /login/oauth2/code/corporate?code=...&state=...
    App->>App: Validate state + saved authorization request
    App->>IdP: POST tokenUri: exchange authorization code
    IdP-->>App: Token response, with ID token if OIDC
    App->>App: Validate token/claims, create Authentication
    App-->>Browser: Establish SecurityContext + redirect
```

With the default Servlet OAuth2 Login configuration, the login initiation URL is `/oauth2/authorization/{registrationId}` and the callback is handled at `/login/oauth2/code/{registrationId}`. These two addresses perform **two different functions**. If you change the callback, you must update the URI template in `ClientRegistration`, the callback matcher, and the IdP's callback allowlist together.

## 2. Distinguishing OAuth2 Login, OIDC Login, and Bearer JWT

`ClientRegistration` belongs to the context where the application acts as an **OAuth2 Client**. In Spring Security:

| Capability | Core Components | Typical Principal |
|---|---|---|
| OAuth2 browser login | `oauth2Login()`, `ClientRegistrationRepository` | `OAuth2User` in `OAuth2AuthenticationToken` |
| OIDC browser login | OAuth2 Login with `openid` scope, ID token, OIDC validators | `OidcUser` in `OAuth2AuthenticationToken` |
| Resource Server API accepting JWT | `oauth2ResourceServer().jwt()`, `JwtDecoder` | `JwtAuthenticationToken` |
| OAuth2 Client calling an API on the user's behalf | `OAuth2AuthorizedClientRepository`/manager | Authorized client with access token |

An application can simultaneously use OIDC Login for a web UI and Bearer JWT for an API. In that case, test the exact filter chain for each path. **`ClientRegistration` does not replace the Resource Server's `JwtDecoder`**, and `@WithMockUser` does not initiate an OAuth2 browser login.

Simply configuring `scope: openid` is also not enough to grant `ROLE_ADMIN`. IdP claims, groups, roles, and scopes must be mapped into authorities per application policy via an appropriate user service or authorities mapper.

## 3. Basic Configuration with application.yml

A Spring Boot application with the OAuth2 Client dependency can declare:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          corporate:
            provider: staff-idp
            client-id: ${OIDC_CLIENT_ID}
            client-secret: ${OIDC_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - email
            client-name: "Corporate Login"
        provider:
          staff-idp:
            issuer-uri: https://id.example.test/realms/staff
```

Here, `corporate` is the **registration ID** and `staff-idp` is the **provider alias**. Using `provider: staff-idp` allows multiple client registrations to share one provider's metadata while having different `clientId`s or scopes.

When `issuer-uri` is present, Spring Security can use the issuer's discovery mechanism to retrieve the authorization endpoint, token endpoint, JWKS endpoint, and related metadata. Depending on how `ClientRegistrationRepository` is built and the Spring version, metadata fetching may occur at application startup or when preparing login. Therefore, even an offline test that only asserts configuration can fail if the IdP is unreachable.

**Configuration security:** environment variables or a secret manager hold real secrets; never commit secrets to Git or write them to responses/logs. Public clients can use `ClientAuthenticationMethod.NONE` and PKCE as configured. Do not apply `client_secret_basic` to every client type.

### How Is the Redirect URI Constructed?

With the registration above:

```text
Registration ID : corporate
Public base URL : https://app.example.test
Redirect template:
  {baseUrl}/login/oauth2/code/{registrationId}
Resolved redirect_uri:
  https://app.example.test/login/oauth2/code/corporate
```

The IdP must accept this exact redirect URI under the provider's allowlist rules. A wrong `http`/`https` scheme, port, hostname, prefix, or callback path typically causes `redirect_uri_mismatch`. Do not work around the error by opening up arbitrary wildcard redirect URIs.

## 4. Building ClientRegistration in Java

For tests that must stay independent of network/discovery, or when configuration comes from a trusted source other than YAML, you can build `ClientRegistration` directly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

@Configuration
class CorporateClientConfiguration {

    static ClientRegistration corporateRegistration() {
        return ClientRegistration.withRegistrationId("corporate")
                .clientId("portal-web")
                .clientSecret("test-secret-only")
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE)
                .redirectUri(
                        "{baseUrl}/login/oauth2/code/{registrationId}")
                .scope("openid", "profile", "email")
                .authorizationUri("https://id.example.test/authorize")
                .tokenUri("https://id.example.test/token")
                .jwkSetUri("https://id.example.test/jwks")
                .issuerUri("https://id.example.test")
                .userInfoUri("https://id.example.test/userinfo")
                .userNameAttributeName("sub")
                .clientName("Corporate Login")
                .build();
    }

    @Bean
    ClientRegistrationRepository clientRegistrationRepository() {
        return new InMemoryClientRegistrationRepository(
                corporateRegistration());
    }
}
```

The Java example uses **mock endpoints and a test-only secret**. When defining a `ClientRegistrationRepository` bean manually, Spring Boot may not auto-create a repository from registrations in YAML; do not assume the two configuration sources will be merged.

When `ClientRegistration` is built directly, having both `issuerUri` and `jwkSetUri` does not necessarily trigger discovery; the endpoints are already specified. To test the discovery mechanism itself, stand up a mock metadata server and configure Spring to actually call it.

## 5. Two Registrations for Employees and Partners

If an application has two login providers, you can select by path:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          employees:
            provider: employee-idp
            client-id: ${EMPLOYEES_CLIENT_ID}
            client-secret: ${EMPLOYEES_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: [openid, profile, email]
            client-name: "Employees"
          partners:
            provider: partner-idp
            client-id: ${PARTNERS_CLIENT_ID}
            client-secret: ${PARTNERS_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: [openid, email]
            client-name: "Partners"
        provider:
          employee-idp:
            issuer-uri: https://id.company.example/employee
          partner-idp:
            issuer-uri: https://id.partner.example/external
```

The login page can have two links:

```text
Employee login -> /oauth2/authorization/employees
Partner login  -> /oauth2/authorization/partners
```

Spring Security selects `ClientRegistration` by `registrationId`; OIDC processing after the callback needs to know which registration was chosen in order to apply the right issuer/client ID. In multi-tenant setups, a dynamic repository or registration list must read data from a **trusted configuration source**, never building issuers, JWKS URLs, or client secrets directly from user parameters.

**Note on the default login page:** If you use a custom repository that only implements `findByRegistrationId` without being able to enumerate registrations, Spring Security may not be able to render the automatic login selection list. In that case, provide a login page with controlled links.

## 6. Configuring OAuth2 Login in Servlet

If Spring Boot has already created a `ClientRegistrationRepository`, a basic Spring Security configuration can be:

```java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/login", "/error").permitAll()
            .anyRequest().authenticated());

    http.oauth2Login(Customizer.withDefaults());
    return http.build();
}
```

If you want a non-default login page and callback:

```java
@Bean
SecurityFilterChain customWebLogin(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/login").permitAll()
            .anyRequest().authenticated());

    http.oauth2Login(login -> login
            .loginPage("/login")
            .authorizationEndpoint(endpoint ->
                    endpoint.baseUri("/sso/start"))
            .redirectionEndpoint(endpoint ->
                    endpoint.baseUri("/sso/callback/*")));
    return http.build();
}
```

With this configuration, the custom `/login` page provided by the application must contain links such as `/sso/start/corporate`. `ClientRegistration.redirectUri` must also change to `{baseUrl}/sso/callback/{registrationId}`, and the IdP must allow the corresponding callback.

Do not just change `redirect-uri` in YAML and assume Spring will change the callback-handling endpoint. The URI sent to the IdP and the `redirectionEndpoint` matcher are two configurations that must match.

### Reverse Proxy and Public Callback Address

In a real environment, the browser might call `https://portal.example.com` while the app receives connections from a proxy at `http://localhost:8080`. If `{baseUrl}` resolves to the internal address, the IdP will reject the callback or redirect to the wrong host.

A Spring Boot option commonly used when deploying behind a reverse proxy is:

```yaml
server:
  forward-headers-strategy: framework
```

The application must establish a trust boundary with the proxy: do not accept arbitrary `Forwarded`/`X-Forwarded-*` headers from external clients to construct callbacks. In production, verify the actual `redirect_uri` value sent to the IdP behind the proxy, rather than only looking at the `ClientRegistration` template.

## 7. Distinguishing Static Properties from Per-Login Parameters

Not every login URL customization should modify `ClientRegistration`:

| Need | Appropriate Configuration |
|---|---|
| IdP, client ID, standard callback URI, standard scopes | `ClientRegistration` |
| Page displaying provider choices | Login page or login entry point |
| Adding `prompt=login`, `login_hint` per request | `OAuth2AuthorizationRequestResolver`/request customizer |
| Enabling PKCE for authorization requests | Authorization request customizer/PKCE helper method |
| Mapping claims/groups to roles | OIDC/OAuth2 user service or `GrantedAuthoritiesMapper` |
| Redirecting after login success/failure | Success/failure handler |
| Storing authorized clients/access tokens | `OAuth2AuthorizedClientRepository` or service |

Example configuring PKCE during authorization request creation (Servlet):

```java
@Bean
SecurityFilterChain pkceLogin(
        HttpSecurity http,
        ClientRegistrationRepository registrations) throws Exception {
    var resolver = new DefaultOAuth2AuthorizationRequestResolver(
            registrations, "/oauth2/authorization");
    resolver.setAuthorizationRequestCustomizer(
            OAuth2AuthorizationRequestCustomizers.withPkce());

    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/login").permitAll()
            .anyRequest().authenticated());
    http.oauth2Login(login -> login
            .authorizationEndpoint(endpoint ->
                    endpoint.authorizationRequestResolver(resolver)));
    return http.build();
}
```

This snippet requires the corresponding Spring Security OAuth2 Client imports and a version providing `OAuth2AuthorizationRequestCustomizers.withPkce()`. Spring Security may also add PKCE automatically in certain public client configurations; check your version's behavior instead of guessing.

When customizing the resolver to add OIDC parameters like `prompt` or `login_hint`, preserve Authorization Code Flow protections such as `state`, PKCE, and `nonce`. Do not manually concatenate URLs in a way that loses the authorization request stored in the session. Any `login_hint` received from a request must be validated and encoded before forwarding to the IdP.

## 8. Testing the Repository with Spring Security Test

After creating the Java bean in section 4, you can verify `ClientRegistration` data directly in a Spring Boot test:

```java
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
class RegistrationServletTest {

    @Autowired ClientRegistrationRepository registrations;
    @Autowired MockMvc mvc;

    @Test
    void repositoryContainsCorporateLogin() {
        ClientRegistration registration =
                registrations.findByRegistrationId("corporate");

        assertThat(registration).isNotNull();
        assertThat(registration.getClientId()).isEqualTo("portal-web");
        assertThat(registration.getAuthorizationGrantType())
                .isEqualTo(AuthorizationGrantType.AUTHORIZATION_CODE);
        assertThat(registration.getScopes())
                .contains("openid", "profile", "email");
        assertThat(registration.getRedirectUri())
                .isEqualTo("{baseUrl}/login/oauth2/code/{registrationId}");
        assertThat(registration.getProviderDetails().getAuthorizationUri())
                .isEqualTo("https://id.example.test/authorize");
    }
}
```

Testing the repository catches wrong `clientId`, `scope`, callback URI, or endpoints even before sending an HTTP request. However, it does not yet prove that the filter chain selects the right registration when receiving the login URL.

## 9. MockMvc: Testing the Real Login-Initiation Redirect

Extend the `RegistrationServletTest` class above with a test:

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

@Test
void authorizationEndpointUsesCorporateRegistration() throws Exception {
    mvc.perform(get("/oauth2/authorization/corporate"))
            .andExpect(status().is3xxRedirection())
            .andExpect(result -> {
                String location =
                        result.getResponse().getRedirectedUrl();
                assertThat(location).isNotNull();
                assertThat(location).startsWith(
                        "https://id.example.test/authorize?");
                assertThat(location).contains(
                        "response_type=code",
                        "client_id=portal-web",
                        "state=");

                String decoded = URLDecoder.decode(
                        location, StandardCharsets.UTF_8);
                assertThat(decoded).contains(
                        "redirect_uri=http://localhost/login/oauth2/code/corporate");
            });
}
```

This test case requires a context with a `SecurityFilterChain` enabling `oauth2Login()` and a `ClientRegistrationRepository` containing `corporate`. Default MockMvc usually uses `http://localhost` as the request base URL; if you change `serverName`, port, scheme, or forwarded headers, assert `redirect_uri` against the actual request.

You should also add assertions that `scope=openid...` is present and `state` is non-empty using a query parser rather than substring checks alone when writing deeper OIDC tests.

### Non-Existent registrationId Case

```java
@Test
void unknownRegistrationMustNotRedirectToCorporateIdp() throws Exception {
    mvc.perform(get("/oauth2/authorization/unknown"))
            .andExpect(result -> {
                String location =
                        result.getResponse().getRedirectedUrl();
                assertThat(location).doesNotStartWith(
                        "https://id.example.test/authorize?");
            });
}
```

The status for an unknown `registrationId` can depend on the filter, fallback mapping, and application error handling. Only assert a specific status code after defining the API contract; what matters is that **it must never silently fall back to another registration**.

Similarly, if you have `employees` and `partners`, write at least one test per ID and assert the authorization endpoint hostname/path along with the matching `client_id` and `redirect_uri`. Do not test only the first client.

## 10. Which Layer Do @WithMockUser, oauth2Login(), and oidcLogin() Test?

A controller needing OIDC user info can accept an `OAuth2AuthenticationToken` containing an `OidcUser`. With `spring-security-test`:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;

@Test
void loggedInOAuth2UserCanSeeProfile() throws Exception {
    mvc.perform(get("/me").with(oauth2Login()))
            .andExpect(status().isOk());
}

@Test
void loggedInOidcUserCanSeeProfile() throws Exception {
    mvc.perform(get("/me")
            .with(oidcLogin().idToken(token -> token
                    .subject("alice-123")
                    .claim("email", "alice@example.test"))))
            .andExpect(status().isOk());
}
```

These cases assume `/me` exists and permits authenticated users. `oauth2Login()`/`oidcLogin()` create a mock authentication for the request. They do **not** redirect the browser to an IdP, exchange an authorization code, fetch JWKS, or validate a real ID token signature.

When application logic depends on the registration ID, you can attach the registration to the mock OIDC principal:

```java
ClientRegistration corporate =
        registrations.findByRegistrationId("corporate");

mvc.perform(get("/me")
        .with(oidcLogin().clientRegistration(corporate)))
        .andExpect(status().isOk());
```

A controller can read `OAuth2AuthenticationToken.getAuthorizedClientRegistrationId()` to distinguish the login type. In the test above, the registration ID is supplied by the test fixture; it does **not** prove the repository was looked up when the browser initiated login.

`@WithMockUser` creates a basic user principal instead, suitable for testing roles/authorities:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void authenticatedUserCanAccessHome() throws Exception {
    mvc.perform(get("/home")).andExpect(status().isOk());
}
```

`@WithMockUser` can be sufficient if an endpoint only checks `isAuthenticated()` or `ROLE_USER`. It is not an OIDC test if the controller/service needs `OidcUser`, ID token claims, or an OAuth2 authorized client.

| Request Construction | Best For Verifying | Does Not Verify |
|---|---|---|
| `@WithMockUser` | Authentication, roles, authorities | Redirect/callback/IdP |
| `oauth2Login()` | Authorities and controllers reading mock `OAuth2User` | Code exchange, real UserInfo |
| `oidcLogin()` | Authorities and controllers reading mock `OidcUser` | ID token signature, `nonce`, issuer |
| `GET /oauth2/authorization/{id}` | Client existence and real authorization redirect | Token exchange/callback |
| Callback with mock IdP | Token endpoint integration, state/nonce/ID token validation | Production environment |

## 11. When Do You Need a Real Callback Test?

If you change `redirect-uri`, `token-uri`, `client-authentication-method`, `jwk-set-uri`, or issuer, `oidcLogin()` tests are not enough. An integration test with a mock Identity Provider needs to go end-to-end through:

```mermaid
flowchart TD
    A["GET /oauth2/authorization/corporate"] --> B["302 + state + redirect_uri"]
    B --> C["Mock IdP issues authorization code"]
    C --> D["GET /login/oauth2/code/corporate?code=...&state=..."]
    D --> E["Spring exchanges code at token endpoint"]
    E --> F["Receives access token and OIDC ID token signed by test key"]
    F --> G["Validates state, nonce, issuer, audience, signature"]
    G --> H["Creates OAuth2AuthenticationToken / OidcUser"]
    H --> I["Saves SecurityContext and checks permissions"]
```

At minimum, include one **successful callback** case and these failure cases:

1. Mismatched or missing `state`: callback is rejected; no authenticated session is created.
2. IdP rejects `redirect_uri`: catches misconfigured callbacks.
3. Token endpoint rejects client secret or client authentication: must not count as a successful login.
4. ID token has wrong signature, issuer, audience, or nonce: no authenticated session.
5. Authorization request started for client A, but callback uses client B's registration: must not exchange/accept tokens from the wrong IdP.

Do not hardcode a single HTTP status across every error case, because Spring Security versions, exception handlers, and login failure handlers may redirect to an error page. The durable expectation is **no authenticated principal and no access to protected resources**.

In OIDC, the `aud` claim of the **ID token** must match the client ID to which the ID token was issued; do not confuse it with the `aud` of an access token issued for another API.

## 12. ClientRegistration in WebFlux

In Reactive applications, the repository uses the **`ReactiveClientRegistrationRepository`** interface; a common implementation is `InMemoryReactiveClientRegistrationRepository`:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveLoginConfiguration {

    @Bean
    ReactiveClientRegistrationRepository reactiveRegistrations() {
        return new InMemoryReactiveClientRegistrationRepository(
                CorporateClientConfiguration.corporateRegistration());
    }

    @Bean
    SecurityWebFilterChain reactiveWebSecurity(
            ServerHttpSecurity http) {
        return http.authorizeExchange(exchange -> exchange
                .pathMatchers("/", "/login").permitAll()
                .anyExchange().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .build();
    }
}
```

This configuration is for a **dedicated WebFlux application**; do not apply both `HttpSecurity` (Servlet) and `ServerHttpSecurity` (Reactive) to the same application context type. When using Spring Boot Reactive, matching client properties can be bound into the reactive repository.

Verify the authorization redirect with `WebTestClient` against the real security chain:

```java
@Test
void reactiveOAuth2AuthorizationUsesCorporateClient() {
    webTestClient.get()
            .uri("/oauth2/authorization/corporate")
            .exchange()
            .expectStatus().is3xxRedirection()
            .expectHeader().valueMatches(
                "Location",
                "^https://id\\.example\\.test/authorize\\?.+");
}
```

Test a controller with a mock OIDC principal:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

@Test
void reactiveOidcUserCanAccessAccount() {
    webTestClient.mutateWith(mockOidcLogin()
                    .idToken(token -> token
                            .subject("alice-123")
                            .claim("email", "alice@example.test")))
            .get().uri("/account")
            .exchange()
            .expectStatus().isOk();
}
```

The example assumes an `/account` endpoint exists. If you construct `WebTestClient` manually from the application context, apply the appropriate Spring Security configurer; a client that does not run security filters can return 200 even when login configuration is missing.

`mockOidcLogin()` shares the same conceptual limits as `oidcLogin()`: it tests the principal and authorization, not the authorization redirect/callback or token signature.

## 13. Classifying Configuration Errors for Accurate Diagnosis

| Symptom | Hypothesis to Check | Test / Observation |
|---|---|---|
| "Employees" link redirects to partner IdP | Link uses wrong `registrationId` or repository mapping | Assert host/path in `Location` per ID |
| `redirect_uri_mismatch` from IdP | Wrong `redirectUri` template, public base URL, path, port, or allowlist | Decode `redirect_uri` in `Location` and compare with IdP |
| Callback reaches app but is not handled | `redirectionEndpoint.baseUri` differs from path in `ClientRegistration` | Test callback request at the actual path |
| Context fails to start when offline | Metadata discovery via `issuer-uri` | Check requests to metadata endpoint and use a mock IdP |
| Authorization redirect succeeds, callback fails | Token endpoint, client authentication, state/nonce, or ID token validation | Integration test through a real callback |
| `oidcLogin()` test passes, production login fails | Test only injects a mock `Authentication` | Test redirect and callback with a mock IdP |
| `403` after login | Claims/authorities mapping or HTTP/method security | Assert authorities, scopes, and route matchers |
| OIDC user missing `email` | Scope, consent, IdP policy, or UserInfo response | Assert realistic claim fixtures; do not assume email is always present |
| `state` lost when browser returns | Session cookie, SameSite/domain, proxy, or authorization request repository | Test across redirect/callback within the same session |

Do not jump to conclusions from a bare HTTP `302` or `403`. For example, a `302` to the IdP proves the login initiation path works; a `302` to an error page after a callback can indicate an authentication failure. Inspect `Location` and the `SecurityContext` state.

## 14. Security and Operability Notes

- **Trust only approved IdPs.** `registrationId` may be chosen from a URL, but the repository must map it to managed issuers/endpoints. Avoid constructing arbitrary issuer/JWK URLs from unverified user input.
- **Do not store secrets in Git/logs.** Tests use fake secrets; production reads secrets from a secret management system with a rotation process.
- **Keep `state`/`nonce`/PKCE enabled as required.** These mechanisms bind responses to the original authorization request. Do not disable them just to make a callback test "green".
- **Watch sessions, cookies, and reverse proxies.** OAuth2 browser login usually needs to preserve the authorization request across two browser redirects; verify cookie domain, SameSite, TLS, and forwarded headers.
- **Do not treat scopes as internal roles.** If policy requires `ROLE_FINANCE`, separately test the mapping from OIDC claims or groups to that authority as well as missing-authority cases.
- **Do not log real authorization codes, ID tokens, or access tokens.** When debugging, use correlation IDs, `registrationId`, and filtered endpoints/statuses for tracing.

## 15. Implementation Checklist and Practice Exercise

Before finalizing login changes, verify the registration ID in links, `clientId` and client authentication method, provider endpoints, scopes, public callback URI, state/nonce storage, token validation, authorities, and the behavior of both successful and failed logins.

**Practice exercise:** An application has two registrations: `employees` using the company issuer, and `partners` using a partner issuer. Each IdP has its own client ID and callback `{baseUrl}/login/oauth2/code/{registrationId}`.

1. Write YAML or Java creating both `ClientRegistration`s with all necessary endpoints/scopes. Use test-only secrets.
2. Use MockMvc to assert that `GET /oauth2/authorization/employees` and `/oauth2/authorization/partners` redirect to two different hostnames with the right `client_id` and `redirect_uri`.
3. Write a test for a non-existent `registrationId`, proving the application does not redirect to any IdP.
4. Use `oidcLogin()` with different claims to test access to `GET /dashboard`; add a denied case.
5. Simulate an HTTPS reverse proxy and verify the redirect URI uses the valid public origin.
6. If the application uses WebFlux, port the redirect test to `WebTestClient` and the principal test to `mockOidcLogin()`.
7. Describe/test the callback with a mock IdP, including mismatched `state` and wrong-issuer ID token cases.

**Completion criteria:** Have separate evidence for all three layers: **selecting the right ClientRegistration**, **initiating/completing OAuth2/OIDC Login securely**, and **enforcing authorization once Authentication exists**. Never conclude "OIDC Login works" solely from `@WithMockUser` or `oidcLogin()` returning 200.
