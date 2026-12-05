# Limitations of Helpers That Do Not Run Redirects, Code Exchange, or Real ID Token Verification

In Spring Security tests, calling `oauth2Login()` or `oidcLogin()` from `spring-security-test` makes a `MockMvc` request execute as an **already-logged-in** user. This is a useful feature: we can test controllers, method security, and access control based on authorities/claims without standing up an Identity Provider (IdP).

However, a request returning `200 OK` when using a helper **does not prove** that the application has:

- Redirected the browser to the IdP's authorization endpoint.
- Created and stored an OAuth 2.0 authorization request, `state`, or `nonce`.
- Received a callback containing `code` and exchanged the authorization code for tokens at the token endpoint.
- Validated the signature, issuer, audience, lifetime, or nonce of a **real OIDC ID token**.
- Called the user-info endpoint, created a session via the callback flow, or used valid client credentials.

This lesson belongs to the **OAuth2 and OIDC Login** chapter of the `SPRING_SECURITY_TESTING` module. The goal is to clearly understand the boundaries of mock helpers and choose the corresponding test approach on Servlet applications using `MockMvc`; the end compares this with Reactive's `WebTestClient`.

After this lesson, you will be able to write authorization tests using `oauth2Login()/oidcLogin()` and explain why a different kind of integration test is required to prove redirects, code exchange, or ID token validation actually occur.

## 1. Distinguishing OAuth2 Login, OIDC Login, and Resource Server

Three mechanisms frequently appear in the same ecosystem yet serve different purposes.

| Mechanism | Role of the Application | Typical Data Received | Purpose |
| --- | --- | --- | --- |
| Application `oauth2Login()` | OAuth 2.0 Client, browser login | Authorization code, access token, user info from user-info endpoint or custom mechanism | Log in users via OAuth2 |
| Application `oidcLogin()` | OpenID Connect Relying Party | Authorization code, access token, **ID token**, and optionally user-info | Authenticate user identity per OIDC |
| `oauth2ResourceServer().jwt()` | Resource Server protecting APIs | `Authorization: Bearer <JWT>` | Validate Bearer access tokens to APIs |
| `oauth2ResourceServer().opaqueToken()` | Resource Server protecting APIs | `Authorization: Bearer <opaque>` | Introspect opaque access tokens |

Here, `SecurityMockMvcRequestPostProcessors.oauth2Login()` and `oidcLogin()` are strictly **test request post-processors**, named similarly to the application configuration `http.oauth2Login()` without having the same effect. Production configuration registers filters and the login mechanism; the test helper directly injects an authentication for a single request.

An **ID token** carries identity authentication details from the OpenID Provider to the Client/Relying Party. It differs from an **access token**, which is typically used to call resource servers. Returning a mock `OidcUser` in a test does not mean an API or application has decoded an access token or verified an ID token from an IdP.

### 1.1. What Stages Make Up a Real Browser Login Flow?

In an OAuth2/OIDC Authorization Code Flow, the path typically looks like:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring Security Application
    participant I as Identity Provider
    B->>A: GET /oauth2/authorization/demo
    A->>A: Generate authorization request, state (and nonce for OIDC)
    A-->>B: 302 Location: IdP /authorize?...
    B->>I: GET /authorize?...client_id,redirect_uri,state,...
    I-->>B: Login/consent and redirect
    B->>A: GET /login/oauth2/code/demo?code=...&state=...
    A->>A: Look up saved authorization request and match state
    A->>I: POST /token with authorization code
    I-->>A: Access token, and ID token if OIDC
    opt OIDC
        A->>A: Validate ID token per configuration
    end
    opt With user-info
        A->>I: Call user-info endpoint
        I-->>A: User attributes
    end
    A->>A: Create OAuth2AuthenticationToken and security context
    A-->>B: Post-login redirect; session updated
```

Key Spring Security components in the pipeline include:

- `OAuth2AuthorizationRequestRedirectFilter`: handles the login initiation URL and produces the authorization redirect.
- `AuthorizationRequestRepository<OAuth2AuthorizationRequest>` (typically HTTP-session-backed): saves the request to verify callback/state.
- `OAuth2LoginAuthenticationFilter`: handles the authorization code callback.
- `OAuth2AccessTokenResponseClient`: exchanges the code for tokens from the token endpoint via the configured client path.
- `OAuth2UserService` or `OidcUserService`: loads/normalizes principal details depending on the provider and configuration.
- OIDC ID token decoding and verification, typically using `JwtDecoderFactory<ClientRegistration>` and OIDC validators.

This pipeline also depends on `ClientRegistration` configuration, HTTP session, `state`, `nonce`, PKCE (if applicable), token endpoint/JWK Set, and success/failure handlers. A test that only attaches a mock principal **does not execute** those stages.

## 2. What Do the oauth2Login() and oidcLogin() Helpers Create?

`spring-security-test` provides two request post-processors dedicated to Servlet applications:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oidcLogin;

mockMvc.perform(get("/api/me").with(oauth2Login()));
mockMvc.perform(get("/api/me").with(oidcLogin()));
```

The idea of the helper is to prepare an `OAuth2AuthenticationToken` with a corresponding principal, authorities, and client details needed for the test scenario. With `oauth2Login()`, the principal is `OAuth2User`; with `oidcLogin()`, the principal is `OidcUser` holding a mock `OidcIdToken`. This information is injected into the test request's security context, rather than being the result of the application executing an authorization code flow.

| What You Want to Test | `oauth2Login()` | `oidcLogin()` |
| --- | --- | --- |
| Controller reading `Authentication.getName()` | Yes | Yes |
| `hasAuthority(...)` rule allowing/denying | Yes | Yes |
| Reading `OAuth2User` attributes | Yes | Yes, via `OidcUser` |
| Reading claims of a mock `OidcIdToken` | Not the focus | Yes |
| Redirecting to IdP and validating `state` parameter | **No** | **No** |
| HTTP POST to token endpoint to exchange code | **No** | **No** |
| Verifying ID token signature using real JWK | N/A | **No** |
| Validating `iss`, `aud`, `exp`, `nonce` as in real login | No | **No** |
| Proving a real IdP accepts credentials | **No** | **No** |

Helpers also do not operate a browser or follow HTTP redirects. Even a `MockMvc` test exercising a real callback is not a real browser: `MockMvc` simulates HTTP requests/responses through the Servlet pipeline inside the JVM. Distinguishing these two layers helps choose the right tool.

## 3. Sample Application: OAuth2/OIDC Authentication Protecting Endpoints

The example uses Spring Boot Servlet, JUnit Jupiter, MockMvc, and Spring Security 6.x. Typical dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Use the Spring Security version managed by the Spring Boot BOM. The code below illustrates the required configuration; in a real project, you can move `ClientRegistrationRepository` to a test configuration.

### 3.1. SecurityFilterChain and ClientRegistration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BrowserLoginSecurityConfig {

    @Bean
    SecurityFilterChain browserSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .oauth2Login(Customizer.withDefaults());

        return http.build();
    }
}
```

A sample `ClientRegistrationRepository` for OIDC (placed in a separate configuration) can be created with:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.oidc.IdTokenClaimNames;

@Bean
ClientRegistrationRepository clientRegistrationRepository() {
    ClientRegistration demoOidc = ClientRegistration
        .withRegistrationId("demo")
        .clientId("demo-client")
        .clientSecret("demo-secret-for-test-only")
        .clientAuthenticationMethod(
            ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
        .scope("openid", "profile")
        .authorizationUri("https://idp.example.test/authorize")
        .tokenUri("https://idp.example.test/token")
        .jwkSetUri("https://idp.example.test/jwks")
        .issuerUri("https://idp.example.test")
        .userInfoUri("https://idp.example.test/userinfo")
        .userNameAttributeName(IdTokenClaimNames.SUB)
        .clientName("Demo OIDC")
        .build();

    return new InMemoryClientRegistrationRepository(demoOidc);
}
```

This configuration is **illustrative, not a live IdP**. The `example.test` URLs will not serve a code exchange. To test a real callback, replace the URLs with a local HTTP mock server or a ready test IdP environment. Never put production client secrets into tests.

Note: the `@Bean` code above must sit inside an appropriate `@Configuration` class. If the application already has a `ClientRegistrationRepository` from `application.yml`, do not accidentally create a duplicate bean for the same purpose.

### 3.2. Controller Observing Principal and Authorities

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LoginDemoController {

    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("name", authentication.getName());
    }

    @GetMapping("/api/oidc")
    Map<String, String> oidc(@AuthenticationPrincipal OidcUser user) {
        return Map.of("sub", user.getSubject());
    }

    @GetMapping("/api/reports")
    String reports() {
        return "reports-visible";
    }
}
```

Here, `/api/me` only requires login; `/api/reports` requires `SCOPE_reports.read`. The `/api/oidc` endpoint lets us inspect an `OidcUser` passed into the controller. This is the layer that consumes an already-established authentication, suitable for helpers.

## 4. Using oauth2Login() to Test Post-Login Behavior

Suppose the application receives an `OAuth2User` named Alice from the provider and wants to verify that the API returns the right identity. We build a mock principal and pass it to the request:

```java
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OAuth2HelperTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void oauth2UserCanAccessProtectedEndpoint() throws Exception {
        OAuth2User alice = new DefaultOAuth2User(
            List.of(new SimpleGrantedAuthority("ROLE_USER")),
            Map.of("sub", "alice", "email", "alice@example.test"),
            "sub"
        );

        mockMvc.perform(get("/api/me")
                .with(oauth2Login().oauth2User(alice)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"));
    }
}
```

**What this test establishes:** the controller handles an `OAuth2AuthenticationToken` containing an `OAuth2User`, the identity reaches the protected endpoint, and it is mapped into the response properly.

**What this test does not prove:** that `/oauth2/authorization/demo` returned a redirect, that `state` was stored, or that callback `/login/oauth2/code/demo` exchanged a code for tokens. Constructing `DefaultOAuth2User` in the test also does not prove that the provider actually returned those attributes.

### 4.1. Testing Authorization with Mock Authorities

The following example belongs to the same class; add static imports for `content()` and `SecurityMockMvcRequestPostProcessors.oauth2Login` if extracted separately:

```java
@Test
void requestedScopeCanBeSimulated() throws Exception {
    mockMvc.perform(get("/api/reports")
            .with(oauth2Login().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            )))
        .andExpect(status().isOk());
}

@Test
void missingScopeIsForbiddenEvenWhenLoggedIn() throws Exception {
    mockMvc.perform(get("/api/reports")
            .with(oauth2Login().authorities(
                new SimpleGrantedAuthority("SCOPE_profile")
            )))
        .andExpect(status().isForbidden());
}
```

Both tests only check the `hasAuthority("SCOPE_reports.read")` condition. In a real OAuth2 login flow, authorities may come from `OAuth2UserService`, `GrantedAuthoritiesMapper`, or a custom mapper. The helper lets you **assign authorities directly**, so it does not check whether converting scopes/claims from the provider is accurate.

Do not assume every OAuth2 Login automatically produces `SCOPE_...` authorities like a resource server. Authority rules depend on the login result and configured mapping; tests must build the exact authority format the application actually uses.

## 5. Using oidcLogin(): Mock Claims Do Not Prove a Valid ID Token

OIDC adds the **ID token** concept with claims such as `iss` (issuer), `sub` (subject), `aud` (audience), `exp` (expiration), `iat` (issued at), and sometimes `nonce`. In real login, the application must validate the ID token per OpenID Connect policies and provider configuration.

The `oidcLogin()` helper lets you **define claims manually** on `OidcIdToken` right in the test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OidcHelperTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void oidcHelperCreatesPrincipalWithChosenSubject()
            throws Exception {
        mockMvc.perform(get("/api/oidc")
                .with(oidcLogin()
                    .idToken(token -> token.claim("sub", "alice-oidc"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sub").value("alice-oidc"));
    }
}
```

`OidcIdToken` inside the helper is a **Java object containing pre-built claims**. It is not a compact JWS ID token just downloaded from a token endpoint and signature-checked against the provider's public key. No JWKS lookup or `JwtDecoderFactory` invocation occurs in this request.

### 5.1. Demonstrating Why Claims Are Not Verified

Even if the helper is given an `iss` or `aud` claim that does not match the real `ClientRegistration`, the test can still reach the controller because the helper **does not run the OIDC ID token verifier**:

```java
@Test
void helperDoesNotVerifyIssuerOrAudience() throws Exception {
    mockMvc.perform(get("/api/oidc")
            .with(oidcLogin().idToken(token -> token
                .claim("sub", "alice-oidc")
                .claim("iss", "https://unrelated-provider.example.test")
                .claim("aud", List.of("other-client")))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.sub").value("alice-oidc"));
}
```

If placed in a standalone snippet, import `java.util.List`. The example above **illustrates the helper's security boundary**, not a recommendation to accept mismatched issuers/audiences in a real application.

An important distinction:

- `oidcLogin().idToken(...)`: the test supplies claims manually; Spring Security uses that principal to test downstream behavior.
- Real OIDC callback: the application receives the token response, decodes/verifies the ID token from the provider, checks required OIDC constraints, and only then creates `OidcUser`.

Calling `oidcLogin()` does not prove that an RS256/ES256 signature is valid, `exp` is unexpired, `aud` contains the current client ID, `iss` matches the issuer, or `nonce` matches the authorization request. Those properties must be tested along the real login execution path or in a dedicated test directly targeting the real decoder/validator.

### 5.2. When Should You Use the Helper for OIDC?

These cases are a great fit:

| Test Question | Can You Use `oidcLogin()`? | Suggested Assertion |
| --- | --- | --- |
| Does the controller read `sub`/email from `OidcUser` properly? | Yes | JSON values / returned fields |
| Does the service receive the right principal? | Yes | Business outcome |
| Does access control work for pre-mapped authorities? | Yes | 200/403 |
| Does a custom claim rule work when the principal has the claim? | Yes | 200/403 or business logic |
| Did the IdP issue an ID token signed with a valid key? | No | Real decoder accepts/rejects token |
| Does the callback verify issuer, audience, nonce, expiry? | No | Login integration test with real token response |
| Does the redirect contain state and does callback use the right session? | No | HTTP redirect/callback test |

When the goal is authorization or controller logic, the helper keeps tests readable and focused. When the goal is proving **a secure login mechanism**, you must exercise the steps the helper skips.

## 6. Testing Real Redirects of OAuth2AuthorizationRequestRedirectFilter

An HTTP request to the login initiation URL is the first step of an integration test:

```http
GET /oauth2/authorization/demo HTTP/1.1
```

With a `ClientRegistration` whose registrationId is `demo`, `OAuth2AuthorizationRequestRedirectFilter` builds the authorization request and returns a redirect to the provider. We can test the **redirect** via `MockMvc` without calling a real provider yet.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OAuth2AuthorizationRedirectTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void loginStartRedirectsToConfiguredProvider() throws Exception {
        mockMvc.perform(get("/oauth2/authorization/demo"))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                HttpHeaders.LOCATION,
                containsString(
                    "https://idp.example.test/authorize"
                )
            ))
            .andExpect(header().string(
                HttpHeaders.LOCATION,
                containsString("state=")
            ))
            .andExpect(header().string(
                HttpHeaders.LOCATION,
                containsString("client_id=demo-client")
            ));
    }
}
```

This request goes through the application's **real redirect filter**. It proves the authorization request creation step and returns `302 Location` for the configured provider/client, but does **not** yet prove code exchange or ID token validation. `MockMvc` does not automatically follow the `Location` URL to open the IdP page.

Additional checks to perform in real implementations:

- `response_type=code` and `redirect_uri` matching the client registration, accounting for URL encoding.
- `scope=openid` when initiating OIDC login.
- `state` is present, appropriately random, and saved in the authorization request repository.
- `nonce` for OIDC if the library/flow generates one; `code_challenge` when PKCE is enabled/required.
- The application does not leak the client secret in the browser redirect.

Parameters may be URL-encoded and appear in varying order; instead of comparing a long literal URL, parse query parameters and assert meaningful values. Only hardcode values that are genuinely part of the test configuration contract.

### 6.1. Why Do State and Session Matter?

When a browser starts login, Spring Security creates an authorization request, typically stored in the HTTP session, then redirects to the IdP. The callback back to the application must carry a `state` matching the generated value.

A callback test without a session or with the wrong `state` **is not equivalent** to a successful Authorization Code Flow. Callback protections should be tested directly rather than bypassed just to get HTTP 200.

You can capture the session from the login-initiation request:

```java
MvcResult start = mockMvc.perform(
        get("/oauth2/authorization/demo"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) start.getRequest().getSession(false);

String location = start.getResponse().getRedirectedUrl();
// Extract the state parameter from location using a URI/query parser
// and reuse the same session when simulating the callback.
```

This snippet is preparation, not a complete callback test. Import `MvcResult` from `org.springframework.test.web.servlet` and `MockHttpSession` from `org.springframework.mock.web`. If the repository/session strategy is customized, store and carry the authorization request according to that configuration.

## 7. Testing Authorization Code Exchange at the Callback

The next step of the real flow is:

```http
GET /login/oauth2/code/demo?code=test-authorization-code&state=<matching-state> HTTP/1.1
Cookie: JSESSIONID=<session-from-login-start>
```

`OAuth2LoginAuthenticationFilter` validates the callback and the saved authorization request, then the client exchanges the authorization code with the token endpoint. In OIDC login, the token endpoint response can contain an `id_token`, and the application must process/validate that ID token.

**To prove code exchange actually occurs, using `oidcLogin()` or `oauth2Login()` alone is not enough.** An integration test needs the real callback path wired to an HTTP stub for the token endpoint.

A typical test scenario:

1. Start a local HTTP stub server on a dynamic port for `/authorize`, `/token`, `/jwks`, and `/userinfo` (if used).
2. Configure `ClientRegistration` pointing to the local stub; keep `client-id`, `redirect-uri`, and OIDC metadata consistent.
3. Send `GET /oauth2/authorization/demo` via `MockMvc`, capturing the HTTP session and the `state` parameter from the redirect.
4. Simulate the callback `GET /login/oauth2/code/demo?code=...&state=...` using **the same session**.
5. Have the stub token endpoint return an OAuth2 token response; for OIDC, return an `id_token` signed with a test key and expose the public JWK via `/jwks`.
6. Assert the stub received the HTTP POST code exchange: method, path, body containing `grant_type=authorization_code`, `code`, `redirect_uri`, and client authentication/PKCE per configuration.
7. Assert callback success or failure, session authentication, and protected endpoints on subsequent requests.

When tests run against a local HTTP server, you can assert:

| Step | Evidence to Observe |
| --- | --- |
| Authorization request | Real redirect containing `state`, `client_id`, `redirect_uri` |
| State binding | Callback with matching session and `state` is accepted; wrong state is rejected |
| Token exchange | Local stub receives POST `/token` with the exact authorization code |
| OIDC ID token | Token is accepted or rejected by the real decoder/validator |
| Post-login session | Subsequent request carrying the session successfully accesses protected resources |
| Failure handling | Wrong code, token endpoint error, or bad ID token prevents login authentication |

If you only mock `OAuth2AccessTokenResponseClient` to return a canned token, the test can prove the callback filter reaches the client abstraction, yet does not prove the HTTP POST or credentials. Using a real token endpoint stub and a real decoder extends test coverage to HTTP communication and signature/claims verification as configured.

### 7.1. Failure Scenarios to Include

**Mismatched state:** The callback carries a `state` different from the authorization request. The flow must reject it instead of exchanging the code for a login session. Assertions should verify no valid authentication exists and the failure handler receives the error. With default login config, this typically redirects to an error URL like `/login?error`; with custom handlers, status/URL vary.

**Invalid or reused authorization code:** The token endpoint returns an OAuth2 error (typically `invalid_grant`). The application must not create an authenticated session. The stub should record the token request when the exchange step was reached.

**Wrong client credentials/redirect URI:** The token endpoint may reject the token request; tests should verify the request contains the expected client settings, not just check the UI redirect.

**Valid code, invalid ID token:** The token endpoint returns a token response with an ID token that has a bad signature, wrong issuer/audience, or is expired. With a real decoder/configured validator, OIDC login must fail before creating a valid principal.

**Mismatched nonce:** If the OIDC flow generates and requires a nonce, the ID token must carry the nonce matching the authorization request. Real callback tests need to extract the right nonce from the initial session, and can add a negative test with a wrong nonce. `oidcLogin()` provides no evidence of this verification.

Do not "fix" tests by disabling `state`, `nonce`, ID token validation, or changing handlers to `permitAll`. Doing so alters the very mechanism under verification.

## 8. What Components Are Needed to Test Real ID Token Verification?

An OIDC ID token is typically a three-part JWT (header, payload, signature), signed with an algorithm trusted by the client. To test real verification, you need:

- A test key pair or JWK matching the configured algorithm; the private key signs sample ID tokens, and the public key is published at the local JWKS endpoint.
- An ID token with a valid signature, test IdP `iss`, `aud` containing the exact `client_id`, `sub`, and valid timestamps; `nonce` if required by the flow.
- A **real** decoder/validator used during the OIDC callback, configured with the right issuer, JWK Set URI, and OIDC rules.
- A real callback using the saved authorization request/state and a token endpoint returning that `id_token`.

Then test independent variations:

| ID Token Variant | Purpose | Expectation |
| --- | --- | --- |
| Signed validly with test private key, valid claims | Happy path | OIDC login succeeds |
| Payload modified while keeping old signature | Prove signature check | Login rejected |
| `iss` differs from trusted provider | Check issuer validation | Login rejected |
| `aud` does not contain client ID | Check audience validation | Login rejected |
| `exp` already passed | Check expiration validation | Login rejected |
| Wrong `nonce` when nonce is required | Check authorization-request binding | Login rejected |
| JWKS lacks matching key | Check key resolution failure | Login fails; distinguish token error from infrastructure error |

**Do not use `oidcLogin().idToken(...)` to conclude these variants are rejected by the decoder.** The helper constructs a Java `OidcIdToken` object from claims and attaches it to the principal; it never parses or verifies a compact JWS.

A separate unit test for the decoder can test signatures and claims without browser redirects. However, that test does **not** prove the callback/filter invoked the decoder. A callback integration test is where those two pieces of evidence meet.

### 8.1. Avoid Confusing a Mock Decoder with a Real Decoder

There are three distinct simulation levels:

1. **Using `oidcLogin()`:** never invokes a decoder; only creates a user and claims for authorization testing.
2. **Using a real callback with a mocked decoder/JWT decoder factory:** can test that the callback invokes decode/validate and handles exceptions; still does not check signatures.
3. **Using a real callback with a real decoder and signed test JWKs/tokens:** tests actual verification of signatures and claims per current configuration.

If a mock returns a pre-accepted ID token, an ID token with an invalid signature can still "log in successfully" in the test depending on the mock. That is an expected consequence of replacing the decoder; never present such a result as proof of real token verification.

## 9. Session: Is the Helper Equivalent to One Successful Real Login?

In browser login, Spring Security typically persists authentication after a successful callback, and the browser holds a session cookie for subsequent requests. With `oauth2Login()/oidcLogin()`, authentication is established for **the single request created by the test**. It does not generate redirects, callbacks, or token exchanges.

Example:

```java
mockMvc.perform(get("/api/me").with(oidcLogin()))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/me"))
    .andExpect(status().is3xxRedirection());
```

When the test calls `perform()` a second time without carrying a session/authentication, that request is not automatically treated as logged in. In default login configurations, accessing a protected resource without authentication redirects to the login page; however, exact status depends on entry point, content negotiation, and application filter chains.

For real callback tests, you typically retain the session used to save the authorization request, then take the session/cookie from the successful response and reuse it on the next request. That test proves session behavior tied to login—something a `200` assertion with a helper never proves on its own.

During practice, distinguish:
- **Request-local authentication:** `.with(oidcLogin())` supplies a principal for a single request.
- **Post-authorization-code-flow session:** a successful callback creates/updates the security context and session per application configuration.
- **Browser end-to-end:** a browser sends real cookies over HTTP/TLS and follows redirects to the IdP.

## 10. Signs of "Green" Tests Targeting the Wrong Goal

### 10.1. Testing Only Status 200

```java
mockMvc.perform(get("/api/me").with(oidcLogin()))
    .andExpect(status().isOk());
```

This test is appropriate when the goal is protecting a URL for an authenticated user. Yet it does not prove login succeeds with a valid authorization code. To test the login flow, observe redirects/callbacks/token exchange and session state.

### 10.2. Passing a "Fake" ID Token to the Helper and Treating Signature as Verified

```java
mockMvc.perform(get("/api/oidc")
        .with(oidcLogin().idToken(t -> t
            .claim("sub", "alice")
            .claim("iss", "https://untrusted.example.test"))))
    .andExpect(status().isOk());
```

The helper does not require a signed JWT string. It does not check whether this issuer is in the trusted provider list. The test only proves the endpoint works with a principal containing claims supplied by the test itself.

### 10.3. Not Running Spring Security Filters

In standard Boot tests, `@SpringBootTest` and `@AutoConfigureMockMvc` register the appropriate filters. If building `MockMvc` manually, integrate Spring Security:

```java
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;

MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Using `MockMvcBuilders.standaloneSetup(controller)` alone or `@AutoConfigureMockMvc(addFilters = false)` can bypass the redirect filter, login filter, and authorization. A login-start URL test that skips the real filter chain cannot prove real redirects.

### 10.4. Expecting MockMvc to Call the IdP Automatically After HTTP 302

`MockMvc` returns the response of the executed request; it does not open the IdP page or call the `Location` URL. If you only test the initial `GET /oauth2/authorization/demo` and assert `302`, that is a **redirect test**, not a code exchange test.

### 10.5. Sending a Callback Without Preserving State and Session

The `/login/oauth2/code/demo` callback cannot be treated as independent of login initiation. `state` and the saved authorization request link the two steps. Simply passing `code=foo` and `state=foo` without a matching session causes errors or redirects that do not prove whether the token endpoint handled a code.

### 10.6. Mocking the Entire IdP and Claiming Signing Algorithms Were Tested

Mocking `OAuth2UserService`, `OAuth2AccessTokenResponseClient`, or the decoder can speed up testing a slice of the pipeline. Yet each mock removes that component's responsibility. To verify real signature/issuer/audience checks, use a real decoder with signed tokens and appropriate test trust material.

### 10.7. Confusing OAuth2 Login with Bearer JWT Authentication

`oidcLogin()` is a helper for **OIDC client login**; `jwt()` in `spring-security-test` is a helper for **Resource Server JWT**. They create different authentications/principals and invoke different filter sets. Pick the helper matching your application's role and the request path under test.

## 11. Quick Comparison with WebFlux and WebTestClient

In Reactive applications, Spring Security Test provides corresponding configurers such as `SecurityMockServerConfigurers.mockOAuth2Login()` and `mockOidcLogin()`. They let `WebTestClient` create mock authentications for requests, analogous to `oauth2Login()/oidcLogin()` on Servlet.

Conceptual example:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOidcLogin;

webTestClient.mutateWith(mockOidcLogin())
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

This is still a downstream authorization test. The Reactive configurer does not contact an authorization server, exchange codes, or verify a real ID token signature merely because the request succeeds. When testing a browser login flow in WebFlux, requests must flow through the reactive security web filters, retain required state/cookies, and hit an appropriate HTTP provider stub.

Do not copy Servlet `MockMvc` APIs verbatim into `WebTestClient`: helper names and security context setup differ. What stays the same is the **boundary** between mocking an authenticated user and executing the OAuth2/OIDC protocol.

## 12. Choosing the Test Layer Based on Requirements

A well-balanced test suite typically includes:

| Goal | Appropriate Tool | Evidence to Collect |
| --- | --- | --- |
| Controller accepting `OAuth2User` / `OidcUser` | `oauth2Login()` / `oidcLogin()` | Response, principal, claims |
| Access control by authorities | Helper + mock authorities | 200/403 |
| Login initiation, right IdP | `MockMvc GET /oauth2/authorization/{registrationId}` | 302, `Location`, `state`, client/redirect |
| Callback validating `state` | Real login filter + prior session | Wrong state rejected, matching state processed |
| Real code exchange | Real callback + token endpoint HTTP stub | POST `/token`, code/redirect/client authentication |
| User-info integration | HTTP stub + real `OAuth2UserService`/`OidcUserService` | HTTP request and attribute mapping |
| ID token signature, issuer, audience, expiry | Real decoder/validators with signed JWK/token | Good token accepted, bad token rejected |
| OIDC nonce correlation | Full login start and callback | Mismatched nonce fails when required |
| Post-callback session | Multi-request MockMvc sharing session | Access granted after login; lost after logout/session loss |
| Browser and IdP end-to-end | Browser automation + test IdP | Redirect/cookie/TLS/consent in real environment |

You do not need every layer in every test. Most authorization variations should be tested quickly with helpers. A few dedicated integration tests provide evidence for redirects, code exchange, ID token validation, and sessions.

### Practice Exercise

Create three test groups for the `/api/oidc` endpoint:

1. **Mock principal:** Send a request with `oidcLogin().idToken(t -> t.claim("sub", "alice"))`, verifying the endpoint returns `alice`. Explicitly note that this tests handling of an already-created principal.
2. **Authorization redirect:** Send `GET /oauth2/authorization/demo`, verifying `302`, `Location` containing the right provider, `state`, and `client_id`. Explain why this step does not yet prove token exchange.
3. **Callback + ID token:** Reuse session/state from step 2; have a local HTTP stub receive POST `/token` and return an ID token signed with a test key. Verify a valid ID token is accepted while an ID token with a bad issuer/audience/signature is rejected by the real decoder. Observe the session on a request after a successful login.

Then add a callback with a mismatched `state` and confirm the application creates no valid login session. Try replacing the real decoder with a mock, then point out which evidence regarding signature/issuer/audience is lost.

**Completion criteria:** Learners distinguish three independent propositions: **(1)** helpers create an authenticated user for authorization testing, **(2)** real redirects and callbacks pass through Spring Security login filters, and **(3)** real ID tokens are verified by decoders/validators using configured keys and claims. A `200` from `oidcLogin()` only suffices to prove the first proposition; proving the remaining two requires dedicated protocol and token tests.
