# Consent Denial, Invalid Codes, Replayed Callbacks, and Token Endpoint Failures in Real OAuth2 Flows

In an application using OAuth2 or OpenID Connect (OIDC) login, `.with(oauth2Login())` or `.with(oidcLogin())` tests can quickly create a logged-in user. However, those tests **do not perform the authorization redirect, do not receive an authorization code from the browser, and do not exchange the code for tokens**. Therefore, they fail to detect errors when a user denies consent, a code expires, a callback is replayed, or the token endpoint fails.

This is part of the **Real OAuth2 Flows** chapter in the **`SPRING_SECURITY_TESTING`** module, where learners verify authentication, authorization, and HTTP protection using Spring Security Test on Servlet and Reactive applications. This lesson focuses on the **Authorization Code flow with real redirects through the Spring Security filters** and a **simulated identity provider over HTTP**, allowing you to model error scenarios without depending on external IdP accounts or networks.

After this lesson, you will be able to:

- Distinguish the **authorization request/consent**, **callback**, **code-for-token exchange**, and **Authentication/session creation** phases.
- Properly test the roles of `state`, session, single-use authorization codes, PKCE (`code_verifier`), and OIDC `nonce`.
- Use `MockMvc` and an HTTP stub server such as WireMock to simulate `access_denied`, `invalid_grant`, callback replay, and `temporarily_unavailable`.
- Read HTTP status codes, `Location`, login state, and token endpoint call counts to pinpoint at which step a failure occurs.
- Understand why a `302` response does not by itself prove successful login and why `oauth2Login()`/`oidcLogin()` helpers do not replace real-flow tests.

## 1. The Authorization Code Flow and Potential Failure Points

In Spring Security Servlet, the login initiation URL is typically `/oauth2/authorization/{registrationId}`; the default callback is typically `/login/oauth2/code/{registrationId}`. These URLs can change via `authorizationEndpoint(...)` or `redirectionEndpoint(...)` configuration.

```mermaid
sequenceDiagram
    participant B as Browser / MockMvc
    participant C as OAuth2 Client (Spring Security)
    participant P as Authorization Server (IdP)
    B->>C: GET /oauth2/authorization/demo
    C->>C: Generate state, save OAuth2AuthorizationRequest in session
    C-->>B: 302 Location: /authorize?...&state=...
    B->>P: Open authorization URL, log in and confirm consent
    alt Consent denied
        P-->>B: Redirect callback?error=access_denied&state=...
        B->>C: GET callback with error and state
        C-->>B: Login failure via failure handler
    else Consent granted
        P-->>B: Redirect callback?code=...&state=...
        B->>C: GET callback with code and state
        C->>C: Look up authorization request by state/session
        C->>P: POST token endpoint with authorization_code
        alt Token exchange fails
            P-->>C: OAuth2 error (invalid_grant, temporarily_unavailable...)
            C-->>B: Login failure via failure handler
        else Token exchange succeeds
            P-->>C: access_token (and id_token if OIDC)
            C->>C: Process user/ID token; create Authentication
            C-->>B: 302 Location: success URL
        end
    end
```

At the Servlet layer, the main components include:

| Component | Responsibility |
| --- | --- |
| `OAuth2AuthorizationRequestRedirectFilter` | Creates the authorization request and redirects the user to the IdP |
| `OAuth2AuthorizationRequestRepository` | Stores the initial request along with `state`, commonly tied to the HTTP session by default |
| `OAuth2LoginAuthenticationFilter` | Receives success or error callbacks; matches the prior request |
| `OAuth2AuthorizationCodeAuthenticationProvider` | Exchanges the authorization code for an access token for OAuth2 Login |
| `OAuth2AccessTokenResponseClient` | Sends the HTTP request to the token endpoint and processes the response |
| `OidcAuthorizationCodeAuthenticationProvider` | Handles the OIDC branch, including validating the ID token and fetching appropriate user info |
| `AuthenticationSuccessHandler` / `AuthenticationFailureHandler` | Chooses the redirect or response after authentication succeeds/fails |

**Three non-interchangeable artifacts:**

- `state` links the authorization request to the callback, protecting against CSRF/login CSRF and mismatched requests. Tests must take the real `state` from the redirect and send it back with the same session.
- `code` is a short-lived authorization code that **may only be exchanged for tokens once** per Authorization Server rules. A callback containing a code does not mean authentication has succeeded.
- `nonce` in OIDC links the ID token to the prior OIDC login request. It does not replace `state`. For clients using PKCE, `code_challenge`/`code_verifier` further binds the token exchange to the initial authorization request.

## 2. Four Error Branches and What to Observe

| Situation | Input Signal | Failing Step | What to Verify |
| --- | --- | --- | --- |
| User denies consent | Callback has `error=access_denied`, `state` | Authorization endpoint / callback | No token exchange; failure handler runs; no new login created |
| Invalid/expired/used authorization code | Callback has valid `code` and `state`; token endpoint returns `invalid_grant` | Token exchange | POST to token endpoint occurred; no successful `Authentication` |
| Callback is replayed | Same `code` and `state` appear a second time | Request correlation or token exchange | Authorization request was already consumed; no second login created |
| Token endpoint error | Timeout/network or HTTP 5xx / OAuth2 `temporarily_unavailable` | Back-channel token request | Authentication fails; distinguish infrastructure errors from `invalid_grant` |

In default browser login configuration, many errors **redirect back to the login page with an error indicator**, such as `302 Location: /login?error`. That is the output of the **failure handler**, not the status code returned by the IdP. An application may choose a custom failure handler to return 4xx/5xx JSON; tests must therefore follow the application's own configuration.

OAuth2 error codes such as `access_denied`, `invalid_grant`, `invalid_request`, and `temporarily_unavailable` are **values of the `error` field in the protocol**. They do not always match the HTTP status of the callback response. A token endpoint may return HTTP 400 with JSON `{"error":"invalid_grant"}`, while the browser only sees a `302` redirect to login after Spring processes the error.

## 3. Designing the Test Environment: Real Filters, Simulated HTTP IdP

A realistic flow test should retain the following components:

1. The real Spring Security filter chain, `ClientRegistrationRepository`, and OAuth2 Login config in the test context.
2. `MockMvc` calling the authorization initiation endpoint and callback using the same session.
3. An HTTP stub server acting as the IdP, with an authorization URI used to produce redirects, plus token and user-info endpoints returning scenario-based responses.
4. HTTP assertions on the application **and** assertions on the call count/details of requests reaching the stub token endpoint.

No real browser is needed in these tests. MockMvc explicitly simulates both HTTP turns on the browser side; the HTTP stub server receives the back-channel request from Spring Security when exchanging the code for tokens.

Typical dependencies for Java 17+, Spring Boot 3.x, Spring Security 6.x:

```text
Implementation:
  spring-boot-starter-web
  spring-boot-starter-security
  spring-boot-starter-oauth2-client

Test:
  spring-boot-starter-test
  spring-security-test
  WireMock 3.x (e.g., org.wiremock:wiremock-standalone, compatible version)
```

To focus on Authorization Code errors, the example below uses a **standard OAuth2 Login provider** that does not require an OIDC `id_token`. OIDC is analyzed separately in section 8 because it adds signature, issuer, audience, and nonce verification. The `localhost`/`example.test` URLs and credentials below are for tests only.

## 4. MockMvc + WireMock Integration Example

The example illustrates a test class with its own application context featuring a `/private` endpoint, an `oauth2Login()` filter chain, and registration `demo`. Tests begin with `GET /oauth2/authorization/demo`, capture the **real state and session**, and then call the callback with responses supplied by the simulated IdP.

### 4.1. Setting Up the Test Application and ClientRegistration

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.client.WireMock;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.containing;
import static com.github.tomakehurst.wiremock.client.WireMock.postRequestedFor;
import static com.github.tomakehurst.wiremock.client.WireMock.urlEqualTo;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(classes = OAuth2FlowFailuresTest.TestApplication.class)
@AutoConfigureMockMvc
class OAuth2FlowFailuresTest {

    private static final WireMockServer idp = startIdp();

    private static WireMockServer startIdp() {
        WireMockServer server =
                new WireMockServer(wireMockConfig().dynamicPort());
        server.start();
        return server;
    }

    @Autowired
    MockMvc mvc;

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({SecurityConfig.class, ProviderConfig.class, PrivateEndpoint.class})
    static class TestApplication {}

    @Configuration(proxyBeanMethods = false)
    static class ProviderConfig {

        @Bean
        ClientRegistrationRepository registrations() {
            ClientRegistration demo = ClientRegistration
                    .withRegistrationId("demo")
                    .clientId("demo-client")
                    .clientSecret("test-only-client-secret")
                    .clientAuthenticationMethod(
                            ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                    .authorizationGrantType(
                            AuthorizationGrantType.AUTHORIZATION_CODE)
                    .redirectUri(
                            "{baseUrl}/login/oauth2/code/{registrationId}")
                    .authorizationUri(idp.baseUrl() + "/authorize")
                    .tokenUri(idp.baseUrl() + "/token")
                    .userInfoUri(idp.baseUrl() + "/userinfo")
                    .userNameAttributeName("sub")
                    .scope("profile")
                    .clientName("Demo IdP")
                    .build();
            return new InMemoryClientRegistrationRepository(demo);
        }
    }

    @Configuration(proxyBeanMethods = false)
    static class SecurityConfig {
        @Bean
        SecurityFilterChain testSecurity(HttpSecurity http)
                throws Exception {
            return http
                    .authorizeHttpRequests(auth -> auth
                            .requestMatchers("/login", "/error").permitAll()
                            .anyRequest().authenticated())
                    .oauth2Login(login -> login
                            .defaultSuccessUrl("/private", true)
                            .failureUrl("/login?error"))
                    .build();
        }
    }

    @RestController
    static class PrivateEndpoint {
        @GetMapping("/private")
        String privateData(Authentication authentication) {
            return "Hello " + authentication.getName();
        }
    }

    @BeforeEach
    void resetIdp() {
        idp.resetAll();
    }

    @AfterAll
    static void stopIdp() {
        idp.stop();
    }

    record StartedLogin(MockHttpSession session, String state) {}

    private StartedLogin beginLogin() throws Exception {
        MvcResult launched = mvc.perform(
                    get("/oauth2/authorization/demo"))
                .andExpect(status().isFound())
                .andExpect(header().string(
                        HttpHeaders.LOCATION, containsString("/authorize?")))
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) launched.getRequest().getSession(false);
        String redirect = launched.getResponse().getRedirectedUrl();
        String state = UriComponentsBuilder
                .fromUriString(redirect)
                .build()
                .getQueryParams()
                .getFirst("state");

        assertThat(session).isNotNull();
        assertThat(state).isNotBlank();
        return new StartedLogin(session, state);
    }

    private MockHttpServletRequestBuilder callback(
            StartedLogin started, String code) {
        return get("/login/oauth2/code/demo")
                .session(started.session())
                .param("code", code)
                .param("state", started.state());
    }

    // Subsequent @Test methods are placed in the same class.
}
```

In Java, the `@Test` snippets in the following sections belong **inside `OAuth2FlowFailuresTest` before the closing `}` of the class**. This is a skeleton to plug into a test project; the nested configuration classes are for the exercise only.

**Key point:** `beginLogin()` does not invent a state; it extracts the value from the real redirect emitted by `OAuth2AuthorizationRequestRedirectFilter` and retains the `MockHttpSession`. In a default application, `HttpSessionOAuth2AuthorizationRequestRepository` stores the authorization request in that session. A callback with a different state or missing session will not locate a matching request. Tests must not hardcode state, drop the session, or construct a fake `OAuth2AuthenticationToken` and claim to have tested the real flow.

The client registration uses `scope("profile")` and `userInfoUri(...)` so that after receiving the access token, `DefaultOAuth2UserService` can fetch user details at `/userinfo`. With an OIDC-only IdP using scope `openid`, you must also handle `id_token` and other OIDC rules.

### 4.2. Consent Denied: No Code-for-Token Exchange

The user clicks "Cancel" or declines to share permissions on the IdP's consent screen. Per OAuth2, the IdP sends the browser back to `redirect_uri` with an error:

```http
GET /login/oauth2/code/demo?error=access_denied&state=<issued-state>
```

Test:

```java
@Test
void consentDenied_redirectsToFailureWithoutTokenExchange()
        throws Exception {
    StartedLogin started = beginLogin();

    mvc.perform(get("/login/oauth2/code/demo")
                    .session(started.session())
                    .param("error", "access_denied")
                    .param("error_description", "User denied consent")
                    .param("state", started.state()))
            .andExpect(status().isFound())
            .andExpect(redirectedUrl("/login?error"));

    idp.verify(0, postRequestedFor(urlEqualTo("/token")));
}
```

This is a **front-channel authorization response** error, so **there is no authorization code to exchange** and the token endpoint is never called. Authentication failure is routed through `AuthenticationFailureHandler`; the example explicitly configures `failureUrl("/login?error")`.

Additional checks on a real application: the UI should not treat a consent error as a password failure; the client may show a permission-denied message or allow the user to retry. Do not log access tokens because there is no token. `error_description` provided by the IdP is external input: never render it verbatim unescaped into HTML.

### 4.3. Invalid or Expired Authorization Code: Token Endpoint Returns `invalid_grant`

The IdP redirected to the callback URL successfully, but the token endpoint rejects the authorization code. Under OAuth2, reasons can include an invalid, expired, or already-used code, or a mismatch with client/redirect URI/PKCE verifier.

Simulated HTTP from the token endpoint:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "invalid_grant",
  "error_description": "Authorization code invalid, expired or already used"
}
```

Test:

```java
@Test
void invalidCode_failsAfterCallingTokenEndpoint()
        throws Exception {
    idp.stubFor(WireMock.post(urlEqualTo("/token"))
            .willReturn(aResponse()
                    .withStatus(400)
                    .withHeader("Content-Type", "application/json")
                    .withBody(
                        "{\"error\":\"invalid_grant\","
                        + "\"error_description\":\"code rejected\"}")));

    StartedLogin started = beginLogin();

    mvc.perform(callback(started, "code-invalid"))
            .andExpect(status().isFound())
            .andExpect(redirectedUrl("/login?error"));

    idp.verify(1, postRequestedFor(urlEqualTo("/token")));
}
```

Here, **the callback has a valid state and was processed**, unlike the consent-denial branch. Spring Security proceeds to send an HTTP POST to the token endpoint and fails upon receiving the OAuth2 error. Do not assert only `302`: both success and error redirects can be 302. Add `redirectedUrl("/login?error")` and `verify(1, token POST)`.

`invalid_grant` is an error code in the OAuth2 response, not a dedicated HTTP status. Do not translate it into a 403 "forbidden": the application has not established a valid login session; this is an **authentication failure**, not a post-login authorization failure.

### 4.4. Replayed Callback After Successful Login

An authorization code is single-use data. In addition, the authorization request stored by the client is typically **fetched and removed from the repository during the first callback**. Therefore, an identical callback sent a second time may fail right at the step of retrieving the authorization request, **before** attempting to exchange the code a second time.

To simulate a successful login before replaying the callback, stub both HTTP endpoints:

```java
private void stubSuccessfulProvider() {
    idp.stubFor(WireMock.post(urlEqualTo("/token"))
            .willReturn(aResponse()
                    .withStatus(200)
                    .withHeader("Content-Type", "application/json")
                    .withBody(
                        "{\"access_token\":\"token-for-tests\","
                        + "\"token_type\":\"Bearer\","
                        + "\"expires_in\":600,"
                        + "\"scope\":\"profile\"}")));

    idp.stubFor(WireMock.get(urlEqualTo("/userinfo"))
            .willReturn(aResponse()
                    .withStatus(200)
                    .withHeader("Content-Type", "application/json")
                    .withBody(
                        "{\"sub\":\"alice\",\"name\":\"Alice\"}")));
}
```

Then:

```java
@Test
void callbackReplay_isRejected_withoutAnotherTokenExchange()
        throws Exception {
    stubSuccessfulProvider();
    StartedLogin started = beginLogin();

    MvcResult first = mvc.perform(callback(started, "code-once"))
            .andExpect(status().isFound())
            .andExpect(redirectedUrl("/private"))
            .andReturn();

    // Session fixation protection may occur after login;
    // retrieve the session after the callback rather than rigidly reusing the old session.
    MockHttpSession afterLogin =
            (MockHttpSession) first.getRequest().getSession(false);
    assertThat(afterLogin).isNotNull();

    mvc.perform(get("/private").session(afterLogin))
            .andExpect(status().isOk())
            .andExpect(content().string("Hello alice"));

    mvc.perform(get("/login/oauth2/code/demo")
                    .session(afterLogin)
                    .param("code", "code-once")
                    .param("state", started.state()))
            .andExpect(status().isFound())
            .andExpect(redirectedUrl("/login?error"));

    idp.verify(1, postRequestedFor(urlEqualTo("/token")));
}
```

The most meaningful assertion is **two callbacks yet only one token exchange**. The second attempt has no matching authorization request to proceed. With the first callback having succeeded, the browser may still hold the logged-in session; the fact that the replayed callback returns an error **does not necessarily prove the first session was revoked**. Separate clearly: "a replayed callback does not create a new successful authentication transaction" and "whether the current session remains authenticated" are two distinct test conditions.

There is another scenario: the browser **starts a new authorization request** with a new state, yet tries to reuse an **already-consumed code**. In that case, Spring Security finds the new authorization request, sends the code to the token endpoint, and **the IdP must return `invalid_grant`** because codes are single-use. That tests the Authorization Server's responsibility and can be simulated with an `invalid_grant` stub as in section 4.3.

### 4.5. Token Endpoint Fails with HTTP 503

The token endpoint may be unavailable even when both authorization code and state are valid. For example, returning a structured OAuth2 error response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "error": "temporarily_unavailable",
  "error_description": "Token service is temporarily unavailable"
}
```

In configurations/versions where the token client converts this OAuth2 error response into an `OAuth2AuthorizationException`, OAuth2 Login's failure handler is triggered:

```java
@Test
void tokenEndpointOAuthError_doesNotCreateLogin()
        throws Exception {
    idp.stubFor(WireMock.post(urlEqualTo("/token"))
            .willReturn(aResponse()
                    .withStatus(503)
                    .withHeader("Content-Type", "application/json")
                    .withBody(
                        "{\"error\":\"temporarily_unavailable\","
                        + "\"error_description\":\"upstream unavailable\"}")));

    StartedLogin started = beginLogin();

    mvc.perform(callback(started, "code-valid-but-upstream-down"))
            .andExpect(status().isFound())
            .andExpect(redirectedUrl("/login?error"));

    idp.verify(1, postRequestedFor(urlEqualTo("/token")));
}
```

**Limits of the assertion:** not every token endpoint failure follows the same handling path. Socket timeouts, DNS failures, TLS errors, HTTP 500s without a valid OAuth2 body, or unreadable responses may trigger different exceptions depending on `OAuth2AccessTokenResponseClient` and Spring Security version. For timeout/network branches, confirm your application's contract and verify the corresponding outcome: it may be a login error redirect, a handler-mapped 5xx error response, or an exception handled by another layer. Do not assume "every IdP error turns into a 302," and never turn a network error into "user password/token invalid."

Applications should **fail closed**: when an authorization code cannot be exchanged for a valid token, never create a newly authenticated Authentication. Automatic retries on token exchange also require caution: a single-use code may already have been consumed by the IdP before the client encountered a response read error; resending the same code could receive `invalid_grant`.

## 5. Using the Right Session, State, and Saved Request in Tests

Common confusing failures stem from simulating an incomplete browser context. Keep three artifacts distinct:

| Artifact | Where Obtained? | Where Used? |
| --- | --- | --- |
| `MockHttpSession` | From the initiating request `/oauth2/authorization/demo` | Passed to the callback via `.session(session)` |
| `state` | From the query string of the `Location` header redirecting to the IdP | Sent back verbatim via callback `.param("state", state)` |
| `code` | Issued by the IdP when the user grants consent | Sent in the callback; Spring uses it to call the token endpoint |

Example of a callback that lost its session:

```java
StartedLogin started = beginLogin();

// Do not send the session that stored the authorization request.
mvc.perform(get("/login/oauth2/code/demo")
                .param("code", "any-code")
                .param("state", started.state()))
        .andExpect(status().isFound())
        .andExpect(redirectedUrl("/login?error"));

idp.verify(0, postRequestedFor(urlEqualTo("/token")));
```

Under the default session-backed repository, failure occurs **before the token endpoint** because no authorization request is found. If the application uses a cookie repository or custom distributed repository, adjust the test to carry the corresponding artifact.

A callback with a wrong `state` must also be rejected before code exchange in standard configurations:

```java
StartedLogin started = beginLogin();

mvc.perform(get("/login/oauth2/code/demo")
                .session(started.session())
                .param("code", "any-code")
                .param("state", "tampered-state"))
        .andExpect(status().isFound())
        .andExpect(redirectedUrl("/login?error"));

idp.verify(0, postRequestedFor(urlEqualTo("/token")));
```

On a state mismatch, whether the repository retains or deletes the original request after a failed callback depends on the implementation. Tests should verify **no token exchange and no new login**; do not infer internal cleanup behavior unless that is an explicit design contract to guarantee.

### Why Keep the Session *After* Login?

Spring Security may change the session ID upon successful authentication to prevent session fixation. If a test subsequently calls `GET /private` using an old session that was replaced/invalidated, test failures may come from browser simulation rather than OAuth2. Obtain the session from the `MvcResult` of the successful callback (or an appropriately managed cookie/HTTP client mechanism) to test subsequent requests.

### When a Saved Request Exists Before Login

If a user visits `GET /private` first, the application may save the intercepted request and then redirect to the login screen. The default success handler may send the user back to the original URL. In the example suite above, `defaultSuccessUrl("/private", true)` was chosen explicitly for stable assertions. If you omit `true` and rely on saved requests, the test must retain the exact session from the intercepted request, complete login, and expect a redirect to the cached request rather than hardcoding a single URL.

## 6. Distinguishing IdP HTTP Statuses from Application HTTP Statuses

When debugging errors, always state **which HTTP hop** you are observing:

```text
Browser -> App:
  GET /oauth2/authorization/demo
  <- 302 Location: https://idp/authorize?...&state=...

IdP -> Browser -> App:
  GET /login/oauth2/code/demo?code=...&state=...

App -> IdP (back-channel):
  POST /token   -> 400 JSON {"error":"invalid_grant"}

App -> Browser:
  <- 302 Location: /login?error  (failure handler in the example)
```

HTTP statuses across the three channels serve different responsibilities:

- `302` from the app when **starting OAuth2** only sends the browser to the authorization endpoint.
- `302` from the app after a **successful callback** only points to the next page; you must verify session/identity or protected endpoint access.
- `302` from the app after a **failed callback** only means the failure handler chose to redirect to the login page.
- `400 invalid_grant` or `503 temporarily_unavailable` belongs to the **HTTP exchange between the app and token endpoint**; the browser never directly sees that response.
- `401` or `403` from a **protected endpoint after login** reflects authentication/authorization for the new request, not a replacement for the OAuth2 error code inside the callback.

A test asserting only `status().isFound()` on the callback can PASS both when login succeeds and when it fails. Add `redirectedUrl(...)`, post-login principal state, and exact token endpoint call counts.

## 7. Verifying the Real Request Sent to the Token Endpoint

After testing `invalidCode_failsAfterCallingTokenEndpoint`, you can strengthen verification:

```java
idp.verify(1, postRequestedFor(urlEqualTo("/token"))
        .withRequestBody(containing("grant_type=authorization_code"))
        .withRequestBody(containing("code=code-invalid")));
```

When using `ClientAuthenticationMethod.CLIENT_SECRET_BASIC`, the request typically carries HTTP Basic client authentication. If inspecting the actual header value, use test credentials only and avoid printing the header to logs. In other configurations (client secret POST, private key JWT, public client), client authentication and request body contents differ.

Verify additional key contracts:

1. `redirect_uri` in the token request is consistent with the registered URI used in the authorization request.
2. If PKCE is enabled, the token request includes `code_verifier` matching `code_challenge` from the authorization request; missing/mismatched verifiers must be rejected by the IdP.
3. For consent denial or state-mismatched callbacks, the token endpoint call count must be **0**.
4. For an invalid code, the token endpoint is called **1 time**, returns `invalid_grant`, and does not create a successful login.
5. For a replayed callback after success, the repository consumes the authorization request so the replay triggers no new exchange; total token endpoint calls in the example remain **1**.

To verify the token request with exact fields, use WireMock `matching(...)` or inspect the request journal; avoid relying on meaningless query/body ordering or printing full authorization headers.

**Do not test PKCE merely by checking that the `code_challenge` string appears.** A proper test must verify that the Authorization Server or simulated token endpoint actually rejects a mismatched `code_verifier`. Spring Security supports PKCE depending on configuration/client profile; exact enablement conditions, formulas, and configuration APIs must match the version in use.

## 8. Moving from OAuth2 Login to OIDC Login

OIDC uses Authorization Code on top of OAuth2, adding a vital step: validating the **ID token** containing claims about the user's identity. After token exchange, an OIDC provider typically returns:

```json
{
  "access_token": "opaque-or-jwt-access-token",
  "token_type": "Bearer",
  "expires_in": 600,
  "id_token": "<signed-oidc-id-token>"
}
```

The ID token cannot be replaced with an arbitrary string in a real OIDC test. Spring Security must verify appropriate conditions such as signature (per issuer/JWK config), `iss`, `aud`, validity timestamps, and `nonce` when nonce is used. Only then does the application receive an `OidcUser`/`OAuth2AuthenticationToken`.

In an OIDC integration test, you typically also need:

- An OIDC `ClientRegistration` with scope `openid` and valid provider metadata.
- A simulated JWKS endpoint or configured verification key, with the ID token signed by the corresponding test key.
- Claims `iss`, `aud`, `sub`, `iat`, `exp`, `nonce` consistent with the authorization request and validation rules.
- Dedicated tests for `access_denied` at callback, `invalid_grant` at token endpoint, JWKS errors, and ID token `nonce`/`aud`/`iss` mismatches.

Example OIDC error matrix:

| Branch | OAuth2 or OIDC? | Blocking Stage |
| --- | --- | --- |
| `error=access_denied` | Both | Callback, before token exchange |
| `invalid_grant` | Both | Token exchange |
| Wrong state / lost session | Both | Callback correlation |
| Reused code | Both | Callback repository or token endpoint |
| ID token invalid signature/issuer/audience | OIDC | ID token validation after token exchange |
| Nonce mismatch | OIDC | Binding ID token to login request |

**State and nonce serve two different purposes.** State binds the authorization response to the initiating request and browser; nonce binds the ID token to the OIDC authentication session. Never substitute one test for the other, or use `.with(oidcLogin())` and conclude those checks ran.

## 9. Why Aren't `oauth2Login()` and `oidcLogin()` Enough for These Errors?

Spring Security Test offers fast principal setup:

```java
mockMvc.perform(get("/private")
        .with(oauth2Login()))
        .andExpect(status().isOk());

// OIDC applications can use:
mockMvc.perform(get("/private")
        .with(oidcLogin()))
        .andExpect(status().isOk());
```

These post-processors attach a pre-built test authentication to the request and can create a simulated authorized client tied to login. They are suitable for testing authorization or controllers **after authentication has already occurred**, but they do not run `OAuth2AuthorizationRequestRedirectFilter`, callbacks, `state`, authorization code exchange, or the token endpoint.

| Goal | Appropriate Tool |
| --- | --- |
| Controller returns data based on OAuth2/OIDC principal | `oauth2Login()` or `oidcLogin()` |
| Route allowed or blocked by role/scope | Mock principal + MockMvc/WebTestClient |
| Does it build the right redirect to the authorization endpoint? | MockMvc calling `/oauth2/authorization/{id}` |
| Does it handle `error=access_denied` without calling the token endpoint? | MockMvc callback + real session/state + WireMock verify |
| Code rejected by token endpoint with `invalid_grant` | MockMvc callback + token endpoint HTTP stub |
| Replayed callback | Two callbacks using same code/state; inspect token exchange and login |
| OIDC ID token validation | Simulated provider/JWKS with genuinely signed ID token |
| Network timeout / token endpoint 503 | HTTP stub server + exception/error contract verification |

With WebFlux, use `WebTestClient` and `SecurityWebFilterChain`; HTTP OAuth2 redirect/callback likewise needs corresponding state, session/cookie, and an IdP stub. `mockOAuth2Login()`/`mockOidcLogin()` in Reactive are authentication shortcuts similar to the Servlet helpers. **Never use `MockMvc` to verify a Reactive filter chain**, and never treat a test with a mock principal as a real exchange test.

## 10. Common Implementation and Testing Pitfalls

**Fabricating `state` and calling the callback directly:** Spring Security cannot find a saved authorization request. When testing the token endpoint, you must go through the OAuth2 initiation request and reuse the real session/state.

**Dropping the session between redirect and callback:** `HttpSessionOAuth2AuthorizationRequestRepository` will not recognize the initial request; tests may fail correlation before ever touching the token endpoint. Pass the appropriate session or cookie per the configured repository.

**Treating `/login?error` redirect as an HTTP 401:** That is a redirect from the failure handler. If an API requires JSON 401/503, the application must define the appropriate contract and handler, and tests must verify that contract.

**Stubbing `GET /token` instead of `POST /token`:** The Authorization Code grant exchanges codes via HTTP POST. A stub with the wrong method will not match, producing misleading errors.

**Having the token endpoint always return success even for used codes:** A simple stub does not enforce single-use codes automatically. If testing replay enforcement at the Authorization Server itself, build a stateful stub/state machine so the second token request returns `invalid_grant`, or use a test IdP with real behavior.

**Assuming a replayed callback must always POST to `/token` a second time:** Most flows remove the session authorization request after the first handling; replay failure can happen before token exchange. Tests should pinpoint the exact failing stage.

**Confusing `invalid_grant` with post-login missing-permission errors:** `invalid_grant` means the code could not be exchanged; `403` on a protected resource usually means a principal exists but lacks an authority.

**Mixing up OIDC ID tokens with access tokens:** `id_token` undergoes identity and nonce validation; the access token serves resource access. Test both targets when the application supports OIDC.

**Hardcoding every token endpoint error as a 302:** OAuth2 JSON errors may map to authentication failure, while timeouts/TLS/invalid payloads may follow different exception branches. Simulate each failure type and document the application's error contract.

**Using an HTTP stub without checking the request journal:** A 302 test can PASS even when the token endpoint was never called. `verify(0)` or `verify(1)` clarifies which steps real requests actually traversed.

**Putting real credentials/tokens in tests:** Use test values only; never commit production client secrets or log real authorization codes/access tokens. Assert headers/bodies using matchers without printing sensitive payloads.

**Tests not simulating browser cookies/sessions:** After a successful callback, use the new/current session to test protected resources. To test continuity across reverse proxies, SameSite cookies, or domain redirects, add higher-level HTTP/browser tests.

## 11. Verification Checklist and Practice Exercises

A real-flow OAuth2 test suite should provide all of the following evidence:

1. **Authorization initiation**: response redirects to the right authorization endpoint with `client_id`, `response_type=code`, `redirect_uri`, and `state`; the session saved the request.
2. **Consent denied**: callback carries `error=access_denied` and state, failure handler runs, token endpoint receives **0 requests**.
3. **Invalid/expired code**: valid callback state; token endpoint receives a POST with the right grant/code and returns `invalid_grant`; app creates no successful login.
4. **Callback replay**: send the same callback twice; first succeeds when token/user-info are valid, second is rejected with no new token exchange.
5. **Token endpoint 5xx/timeout**: application fails closed; HTTP/exception behavior matches policy; logs strip secrets.
6. **Wrong state/session**: request fails before the token endpoint; no Authentication is created.
7. **If OIDC is used**: ID token is signed and validated properly; add cases for wrong nonce, wrong issuer/audience, and unavailable JWKS.
8. **Post-outcome state**: after success, a new request with valid session/cookie accesses protected resources; after failure, no unintended login is created.

**Exercise 1:** Add a test for `error=login_required` on the callback (IdP could not authenticate the user), checking the failure redirect and `verify(0, POST /token)`. Compare the outcome with `access_denied`.

**Exercise 2:** Send a callback with the right session but wrong `state`. Explain why `GET /login/oauth2/code/demo` is called yet the token endpoint still receives zero requests.

**Exercise 3:** Replace the `invalid_grant` stub with an HTTP 500 response containing no valid OAuth2 JSON. Observe the actual exception/status under your project's dependencies/versions; define the desired application contract and write matching assertions.

**Exercise 4:** Reuse the first code, but initiate a new authorization request and use the new state for the second callback. Stub the IdP to reject the already-used code with `invalid_grant`; explain the difference between client-side replay checks and IdP single-use code enforcement.

**Exercise 5:** Build an OIDC branch with test JWKS and an ID token signed with a test key. Change `nonce` in the ID token and verify that the OIDC mechanism rejects the token after token exchange.

### References

- [Spring Security — OAuth2 Login (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/core.html)
- [Spring Security — Testing OAuth2 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [OAuth 2.0 Authorization Framework — RFC 6749, Authorization Code section](https://www.rfc-editor.org/rfc/rfc6749#section-4.1)
- [Proof Key for Code Exchange — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)

A valuable OAuth2/OIDC test must prove **at which stage an error occurred and which requests were actually executed**. MockMvc preserves the Servlet filter chain and session; the HTTP IdP stub lets you control consent callbacks, token endpoint responses, and user-info; combining `state`, `Location`, `Authentication`, and exchange-count assertions distinguishes real authentication failures from test-simulation bugs. Understanding this boundary lets learners use both mock principals for fast authorization checks and real OAuth2 flow tests to safeguard sensitive login paths.
