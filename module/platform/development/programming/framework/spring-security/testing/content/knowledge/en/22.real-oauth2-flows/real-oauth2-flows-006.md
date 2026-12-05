# PKCE When Required by the Application Flow

In an OAuth 2.0 Authorization Code flow, the application redirects the browser to the identity provider's (Authorization Server) **authorization endpoint**, receives an **authorization code**, and then exchanges the code for tokens at the **token endpoint**. If an attacker intercepts the code while it travels through the browser or an intermediary app, a flow lacking proper safeguards can open an opportunity to reuse the code.

**Proof Key for Code Exchange (PKCE, RFC 7636)** adds proof that the party exchanging the authorization code is the same party that initiated the authorization request. The application generates a temporary secret string called `code_verifier`, sends a derived `code_challenge` in the authorization step, and then sends **that exact verifier** when exchanging the code for tokens. The Authorization Server must verify the match before issuing tokens.

In the `SPRING_SECURITY_TESTING` module, the **Real OAuth2 Flows** chapter focuses on verifying protective behaviors that occur over HTTP and the security filter chain. This lesson dives into the question: **When an application or provider requires PKCE, how do you test both the authorization redirect and the token exchange using Spring Security Test?** The examples use Servlet, `MockMvc`, and a local HTTP stub for the Authorization Server; the end of the lesson outlines how to translate this mindset to Reactive applications.

## 1. Understanding When an Application Needs PKCE

PKCE is especially important for **public clients**: native apps, SPAs using the Authorization Code Flow, or other clients that cannot reliably keep a client secret confidential. For **confidential clients** (such as a backend capable of protecting a client secret), PKCE remains a recommended layer of defense and may be mandated by the Authorization Server or security policy.

When writing tests, read the policy of the flow your application implements:

- If `ClientRegistration` is a public client with `ClientAuthenticationMethod.NONE`, current versions of Spring Security OAuth2 Client support applying PKCE automatically. Do not assume this across every version or custom resolver; observe the actual authorization request.
- If the Authorization Server requires PKCE even for confidential clients, the application must generate the appropriate challenge/verifier, for instance by configuring `OAuth2AuthorizationRequestCustomizers.withPkce()` on `DefaultOAuth2AuthorizationRequestResolver`.
- If the current flow does not enable PKCE and no policy requires it, a test demanding `code_challenge` reflects an **unconfigured requirement**. Clarify the policy before treating it as an application bug.
- When PKCE is chosen, use the `S256` method. The `plain` method does not provide equivalent protection against authorization request exposure.

**PKCE does not replace `state`, `nonce`, or client authentication.** `state` binds the callback to the initial authorization request and helps protect against CSRF in the login flow; `nonce` is OIDC's dedicated binding when using an ID token; a client secret (if present) still serves to authenticate a confidential client. PKCE has its own goal: binding the authorization code to the `code_verifier` created by the client.

### Learning Outcomes

You will be able to:

1. Recognize `code_challenge` and `code_challenge_method=S256` on the redirect to the Authorization Server.
2. Preserve the right HTTP session and `state` between login initiation and callback in `MockMvc`.
3. Verify that the HTTP POST to the token endpoint contains `code_verifier`, along with `grant_type=authorization_code` and the received authorization code.
4. Recompute the challenge from the verifier to prove both steps are linked by the exact same PKCE value.
5. Design negative tests when the verifier is wrong, missing, or belongs to a different authorization request.
6. Distinguish tests using `oauth2Login()`/`oidcLogin()` from a test that runs the real Authorization Code + PKCE flow.

## 2. How PKCE Works: Verifier, Challenge, and Matching

A PKCE flow using the S256 method has two core steps.

**Step A — initiating authorization:** The client generates a sufficiently random `code_verifier`, computes:

\[
\text{code\_challenge} =
\operatorname{BASE64URL\_NO\_PADDING}\bigl(
\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier}))
\bigr)
\]

Then it redirects the browser to the authorization endpoint with `code_challenge` and `code_challenge_method=S256`. **Never include `code_verifier` in the redirect URL.**

**Step B — exchanging the code for tokens:** After a valid callback, the client sends `code_verifier` in the HTTP POST to the token endpoint. The Authorization Server recomputes the challenge from the verifier and compares it with the challenge bound to the authorization code.

```mermaid
sequenceDiagram
    participant B as Browser / MockMvc
    participant C as OAuth2 Client (Spring Security)
    participant S as Authorization Server
    B->>C: GET /oauth2/authorization/demo
    C->>C: Generate random verifier, compute S256 challenge, save state/verifier
    C-->>B: 302 Location: /authorize?...state&code_challenge&method=S256
    B->>S: Authorization request (via browser)
    S->>S: Record challenge alongside authorization code
    S-->>B: 302 /login/oauth2/code/demo?code=abc&state=xyz
    B->>C: Callback code=abc&state=xyz, same session
    C->>C: Match state, retrieve saved verifier
    C->>S: POST /token: code=abc, code_verifier=...
    S->>S: S256(verifier) == stored challenge?
    alt Match
        S-->>C: OAuth2 token response
        C-->>B: Login succeeds
    else Mismatch
        S-->>C: invalid_grant / OAuth2 error
        C-->>B: Login fails
    end
```

### Values to Understand Precisely

| Component | Where Created and Used? | Can It Appear in Browser URLs? |
| --- | --- | --- |
| `code_verifier` | Client creates and keeps throughout the flow; sent when calling the token endpoint | Must **not** appear on the authorization redirect |
| `code_challenge` | Client derives from verifier; Authorization Server binds it to the code | **Yes**, as an authorization request parameter |
| `code_challenge_method` | Selects derivation method, typically `S256` | **Yes** |
| `state` | Client creates, stores, and matches on callback | **Yes**, on the authorization request and callback |
| `code` | Authorization Server issues after authorization | **Yes**, on the callback; single-use |
| `client_secret` | Confidential client authenticates at the token endpoint when applicable | Must **not** be exposed on browser redirects |

Under RFC 7636, `code_verifier` is a string of **43 to 128 characters** from the unreserved set: letters, digits, `-`, `.`, `_`, and `~`. The verifier must have adequate entropy from a cryptographic random generator, never fixed or predictable. With `S256`, the challenge is typically a 43-character Base64URL string without `=` padding.

PKCE prevents reusing an **authorization code without the right verifier**. It does not prevent every form of token theft once a token has been issued; nor does it validate ID token signatures or prove that the Authorization Server actually enforces PKCE if the test only mocks the Client side.

## 3. Example OAuth2 Client Configuration for Spring Boot Servlet

Commonly required dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

To test the HTTP token endpoint in deeper examples, you can add an HTTP stub library such as MockWebServer or WireMock. Use a version compatible with your project's dependency management.

### 3.1. Protecting Endpoints and Enabling OAuth2 Login

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BrowserSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/app/**").authenticated()
                .anyRequest().permitAll()
            )
            .oauth2Login(login -> login
                .defaultSuccessUrl("/app/home", true)
            );
        return http.build();
    }
}
```

With this configuration, the default login initiation URL for registrationId `demo` is:

So that post-login request examples have concrete endpoints, add a simple controller to the same application:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PkceDemoController {

    @GetMapping("/app/home")
    String home() {
        return "home";
    }

    @GetMapping("/app/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }
}
```

This controller only reads authentication after the filter chain has processed it; it does not perform PKCE on behalf of the OAuth2 Client.

```http
GET /oauth2/authorization/demo HTTP/1.1
```

Default callback receiving the authorization code:

```http
GET /login/oauth2/code/demo?code=test-code&state=some-state HTTP/1.1
```

Both URLs can be customized via configuration. Tests must use the application's actual paths.

### 3.2. Public Client ClientRegistration Example

An illustrative `ClientRegistration` can be constructed in Java:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

@Bean
ClientRegistrationRepository clientRegistrationRepository() {
    ClientRegistration client = ClientRegistration
        .withRegistrationId("demo")
        .clientId("public-browser-client")
        .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
        .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
        .authorizationUri("https://idp.example.test/authorize")
        .tokenUri("https://idp.example.test/token")
        .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
        .scope("profile")
        .userInfoUri("https://idp.example.test/userinfo")
        .userNameAttributeName("sub")
        .clientName("Demo Public Client")
        .build();

    return new InMemoryClientRegistrationRepository(client);
}
```

Place this `@Bean` method inside a real `@Configuration` class. The `example.test` URLs are illustrative only; they are not a running Authorization Server. When writing HTTP integration tests, replace those URIs with the address of a **local stub server**.

For a public client, `ClientAuthenticationMethod.NONE` indicates that the client does not send a client secret to authenticate at the token endpoint. This makes PKCE even more important. Even so, **having `NONE` is not enough to assert PKCE works**: you must observe the login initiation URL and the token exchange request in the Spring Security version/configuration in use.

### 3.3. Explicitly Requiring PKCE with an Authorization Request Resolver

If the application needs to enable PKCE for registrations where it is not enabled by default (e.g., confidential clients per IdP policy), you can use an authorization request customizer:

```java
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.DefaultOAuth2AuthorizationRequestResolver;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestCustomizers;

// Place inside the SecurityFilterChain configuration, with existing registrations.
DefaultOAuth2AuthorizationRequestResolver resolver =
    new DefaultOAuth2AuthorizationRequestResolver(
        registrations, "/oauth2/authorization"
    );

resolver.setAuthorizationRequestCustomizer(
    OAuth2AuthorizationRequestCustomizers.withPkce()
);

http.oauth2Login(oauth -> oauth
    .authorizationEndpoint(endpoint ->
        endpoint.authorizationRequestResolver(resolver))
);
```

The snippet above is a component configuration to plug into a `SecurityFilterChain`, **not** a standalone `@Bean` snippet you can paste outside a class. `registrations` is the application's `ClientRegistrationRepository`, injected where the chain is built. If another custom resolver is already in use, integrate PKCE into that resolver and preserve existing valid customizations. Never declare two competing `SecurityFilterChain` beans for the same URLs just to add PKCE.

Different Spring Security versions have different default PKCE activation rules depending on client type and configuration. The final outcome on the HTTP redirect and token request is what tests must verify.

## 4. Testing the First Step: Redirect Has code_challenge=S256

You do not need to call an Authorization Server to test **whether the application generates the right authorization request**. Simply send `GET /oauth2/authorization/demo` through `MockMvc`, observe the 302, and extract the query parameters from the `Location` header.

```java
import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.util.UriComponentsBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PkceAuthorizationRedirectTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void authorizationRedirectUsesS256Challenge() throws Exception {
        MvcResult start = mockMvc.perform(
                get("/oauth2/authorization/demo"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        String location = start.getResponse().getRedirectedUrl();
        assertThat(location).isNotBlank();

        var query = UriComponentsBuilder
            .fromUri(URI.create(location))
            .build()
            .getQueryParams();

        assertThat(query.getFirst("response_type")).isEqualTo("code");
        assertThat(query.getFirst("client_id"))
            .isEqualTo("public-browser-client");
        assertThat(query.getFirst("state")).isNotBlank();
        assertThat(query.getFirst("code_challenge")).isNotBlank();
        assertThat(query.getFirst("code_challenge_method"))
            .isEqualTo("S256");
        assertThat(query.getFirst("code_verifier")).isNull();

        MockHttpSession session =
            (MockHttpSession) start.getRequest().getSession(false);
        assertThat(session).isNotNull();
    }
}
```

**Scope proved:** Spring Security passed through `OAuth2AuthorizationRequestRedirectFilter` and produced a redirect with the appropriate PKCE challenge. The test also verifies that `state` and a session exist, which are both required to connect the callback step.

**Scope not proved:** This is not yet proof that the client will send `code_verifier` when exchanging the code, nor does it prove that the Authorization Server verifies the challenge. `MockMvc` does not automatically open the `Location` URL or interact with an IdP.

If `code_challenge` is missing, check `ClientAuthenticationMethod`, version/default config, custom resolvers, and whether the request path matched the expected filter chain. Do not "fix" the test by stuffing a hardcoded `code_challenge` into the expected URL.

### 4.1. Never Hardcode state, challenge, or verifier

These values should differ across independent initiations. A good test never compares against a fixed literal. Instead, it checks:

- `state` and `code_challenge` are present and non-blank.
- `code_challenge_method` equals `S256` when that is the policy.
- `code_verifier` is not leaked in the redirect.
- A new authorization request generates a new challenge with overwhelming probability.

Comparing two different challenges across two invocations can serve as a supporting sanity check, but **does not replace** verifying randomness by design and is not a cryptographic proof method. The key point of this lesson is the relationship between the challenge and the verifier used in the token exchange step.

## 5. Preserving State and Session for the Real Callback

The authorization request is typically stored by Spring Security in an `AuthorizationRequestRepository`, commonly defaulting to `HttpSessionOAuth2AuthorizationRequestRepository`. When the Authorization Server returns the browser to the callback, Spring Security retrieves the saved request and validates `state` before proceeding to code exchange.

When using `MockMvc`, **two calls to `perform()` do not automatically share a browser session**. You must pass back the session obtained from the login-initiation request:

```java
MvcResult start = mockMvc.perform(
        get("/oauth2/authorization/demo"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) start.getRequest().getSession(false);

String location = start.getResponse().getRedirectedUrl();
String state = UriComponentsBuilder
    .fromUriString(location)
    .build()
    .getQueryParams()
    .getFirst("state");

// Authorization Server approved, callback to the application.
mockMvc.perform(get("/login/oauth2/code/demo")
        .param("code", "authorization-code-from-test-idp")
        .param("state", state)
        .session(session));
```

This is only a **callback skeleton**, not yet a passing test: the callback will need a token endpoint returning an appropriate response, and possibly a user-info endpoint or OIDC ID token depending on `ClientRegistration`. Without standing up an HTTP stub, the request may attempt to call an unreachable URI.

Never skip state validation, reuse the wrong session, or fabricate an arbitrary authorization request just to get a success status. PKCE protects the code exchange, while state protects the link between the callback and login initiation.

### 5.1. Testing Wrong State

An important negative case is a callback whose `state` does not match the saved request:

```java
MvcResult start = mockMvc.perform(
        get("/oauth2/authorization/demo"))
    .andReturn();

MockHttpSession session =
    (MockHttpSession) start.getRequest().getSession(false);

mockMvc.perform(get("/login/oauth2/code/demo")
        .param("code", "test-code")
        .param("state", "wrong-state")
        .session(session))
    .andExpect(status().is3xxRedirection());
```

With the default failure handler, login typically redirects to an error page. To be sure the request was rejected, assert the failure URL, verify the session holds no valid authentication, and confirm **the token endpoint received no POST**. Asserting `302` alone is weak: successful login can also return `302`.

Wrong-state handling happens **before** PKCE verification at the Authorization Server. If the callback was blocked due to state, never describe the outcome as "the Authorization Server rejected `code_verifier`."

## 6. Verifying That the Token Request Contains the Verifier Matching the Challenge

HTTP-level testing needs an appropriate **introspection/token/authorization server stub**; for PKCE, the exact focus is the **token endpoint** (not the opaque-token introspection endpoint). We will use a local HTTP stub for `/token` and `/userinfo`, while the `/authorize` redirect is only observed via `Location` without needing a real browser to open it.

Suppose the OAuth2 Client has registrationId `demo`, `ClientAuthenticationMethod.NONE`, and scope `profile` (without `openid` so the example stays separate from OIDC ID token validation). With Spring Boot, the URIs can be supplied via properties:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          demo:
            client-id: public-browser-client
            client-authentication-method: none
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: profile
            provider: demo
        provider:
          demo:
            authorization-uri: http://localhost:18080/authorize
            token-uri: http://localhost:18080/token
            user-info-uri: http://localhost:18080/userinfo
            user-name-attribute: sub
```

Port `18080` is illustrative only. Parallel test runs or CI should use a **dynamic port** and inject the URIs into the Spring context before `ClientRegistration` is initialized.

### 6.1. Designing an HTTP-Observable Integration Test

The following example uses `okhttp3.mockwebserver.MockWebServer` (add a `testImplementation` dependency for a compatible MockWebServer to your project's test dependencies). To keep the code concise, it assumes the `SecurityFilterChain` configuration from section 3.1 and the `GET /app/me` controller returning `Authentication.getName()`.

Spring Boot creates `ClientRegistrationRepository` from the properties in `@DynamicPropertySource`; do not also register the illustrative `ClientRegistrationRepository` bean from section 3.2 in the same context.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.DynamicPropertyRegistry;
import org.springframework.boot.test.context.DynamicPropertySource;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.util.UriComponentsBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OAuth2PkceHttpFlowTest {

    private static final MockWebServer idp = startIdp();

    @Autowired
    MockMvc mockMvc;

    private static MockWebServer startIdp() {
        MockWebServer server = new MockWebServer();
        try {
            server.start();
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
        return server;
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        String prefix = "spring.security.oauth2.client.";

        registry.add(prefix + "registration.demo.client-id",
            () -> "public-browser-client");
        registry.add(
            prefix + "registration.demo.client-authentication-method",
            () -> "none");
        registry.add(
            prefix + "registration.demo.authorization-grant-type",
            () -> "authorization_code");
        registry.add(prefix + "registration.demo.redirect-uri",
            () -> "{baseUrl}/login/oauth2/code/{registrationId}");
        registry.add(prefix + "registration.demo.scope",
            () -> "profile");
        registry.add(prefix + "registration.demo.provider",
            () -> "demo");

        registry.add(prefix + "provider.demo.authorization-uri",
            () -> idp.url("/authorize").toString());
        registry.add(prefix + "provider.demo.token-uri",
            () -> idp.url("/token").toString());
        registry.add(prefix + "provider.demo.user-info-uri",
            () -> idp.url("/userinfo").toString());
        registry.add(prefix + "provider.demo.user-name-attribute",
            () -> "sub");
    }

    @AfterAll
    static void closeIdp() throws IOException {
        idp.shutdown();
    }

    @Test
    void tokenRequestContainsVerifierMatchingRedirectChallenge()
            throws Exception {

        // 1. Start login: Spring Security generates the PKCE redirect.
        MvcResult start = mockMvc.perform(
                get("/oauth2/authorization/demo"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        String location = start.getResponse().getRedirectedUrl();
        var query = UriComponentsBuilder
            .fromUri(URI.create(location))
            .build()
            .getQueryParams();

        assertThat(query.getFirst("code_challenge_method"))
            .isEqualTo("S256");

        String challenge = query.getFirst("code_challenge");
        String state = query.getFirst("state");

        assertThat(challenge).isNotBlank();
        assertThat(state).isNotBlank();
        assertThat(query.getFirst("code_verifier")).isNull();

        MockHttpSession session =
            (MockHttpSession) start.getRequest().getSession(false);
        assertThat(session).isNotNull();

        // 2. Queue responses from local token + user-info endpoints.
        idp.enqueue(new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "access_token": "access-token-from-stub",
                  "token_type": "Bearer",
                  "expires_in": 3600
                }
                """));

        idp.enqueue(new MockResponse()
            .setHeader("Content-Type", "application/json")
            .setBody("{\"sub\":\"alice\"}"));

        // 3. Callback with valid code and state of the exact session.
        mockMvc.perform(get("/login/oauth2/code/demo")
                .param("code", "code-abc")
                .param("state", state)
                .session(session))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/app/home"));

        // 4. Observe the token endpoint receiving the real HTTP POST.
        RecordedRequest tokenRequest =
            idp.takeRequest(5, TimeUnit.SECONDS);
        assertThat(tokenRequest).isNotNull();
        assertThat(tokenRequest.getMethod()).isEqualTo("POST");
        assertThat(tokenRequest.getPath()).isEqualTo("/token");

        Map<String, String> form =
            parseForm(tokenRequest.getBody().readUtf8());

        assertThat(form).containsEntry(
            "grant_type", "authorization_code");
        assertThat(form).containsEntry("code", "code-abc");
        assertThat(form.get("redirect_uri"))
            .endsWith("/login/oauth2/code/demo");

        String verifier = form.get("code_verifier");
        assertThat(verifier).isNotBlank();
        assertThat(verifier)
            .matches("[A-Za-z0-9._~-]{43,128}");

        // Important: verify the S256 relationship between the two requests.
        assertThat(s256Challenge(verifier)).isEqualTo(challenge);

        // 5. Client uses the access token to fetch user info.
        RecordedRequest userInfoRequest =
            idp.takeRequest(5, TimeUnit.SECONDS);
        assertThat(userInfoRequest).isNotNull();
        assertThat(userInfoRequest.getPath())
            .isEqualTo("/userinfo");
        assertThat(userInfoRequest.getHeader("Authorization"))
            .isEqualTo("Bearer access-token-from-stub");
    }

    private static Map<String, String> parseForm(String encoded) {
        return Arrays.stream(encoded.split("&"))
            .map(field -> field.split("=", 2))
            .collect(Collectors.toMap(
                pair -> URLDecoder.decode(
                    pair[0], StandardCharsets.UTF_8),
                pair -> URLDecoder.decode(
                    pair.length == 2 ? pair[1] : "",
                    StandardCharsets.UTF_8)
            ));
    }

    private static String s256Challenge(String verifier)
            throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(verifier.getBytes(StandardCharsets.US_ASCII));

        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
    }
}
```

**Notes when using this example:**

- `@DynamicPropertySource` overrides the URIs before the application constructs `ClientRegistration`; the stub server must already be started. The example uses a static server for a standalone test class; projects running multiple contexts in parallel must manage lifecycle carefully.
- Because the request does not go to a real browser/IdP, the test explicitly fabricates the callback `code-abc`. This tests **what the Client sends when exchanging the code**; it does not simulate a real user just having logged in at the IdP.
- The token endpoint stub here **returns a token without verifying the verifier itself**. The `s256Challenge(verifier) == challenge` assertion performed by the test proves that the OAuth2 Client generated and sent the matching pair. To prove that the Authorization Server side enforces PKCE, you need a stub with verification logic or integration with a real server enforcing PKCE rules.
- The `/userinfo` response completes OAuth2 login with principal `alice`. When using OIDC (scope `openid`), the token response also requires a valid ID token and dedicated ID token validation.
- `@AfterAll` shuts down the stub; there is no dependency on the Internet or a production IdP. In a test suite with multiple methods, place each test in an isolated context/fixture or explicitly drain queues/recorded requests to avoid order-dependent behavior.

### 6.2. What Does That Test Result Prove?

The evidence consists of two linked pieces:

| From Authorization Redirect | From Token Request |
| --- | --- |
| `code_challenge=C` | `code_verifier=V` |
| `code_challenge_method=S256` | `SHA256(V) → Base64URL = C` |
| `state=S` created at login start | Callback uses matching `S` and same session |
| `code_verifier` absent from URL | `code_verifier` present in POST to `/token` |

This proves that the client properly implements its share of PKCE within an Authorization Code flow. To prove that the Authorization Server enforces PKCE compliance, you must additionally test the server's rejection behavior when the verifier is wrong or missing.

## 7. Negative Testing: Wrong Verifier, Missing Verifier, and Stolen Code

An Authorization Server implementing PKCE must **bind the challenge to the authorization code** and reject the token request if the verifier does not match. Useful negative test cases include:

| Situation | Token Endpoint Request | Authorization Server Expectation |
| --- | --- | --- |
| Valid verifier | `code=abc, code_verifier=V` | Issues token if other conditions are valid |
| Missing verifier | `code=abc` without `code_verifier` when PKCE applies | Rejects token exchange |
| Verifier off by one character | `code=abc, code_verifier=V2`, `V2≠V` | Rejects |
| Verifier from another flow | `code=abc, code_verifier=V_other` | Rejects |
| Already-used code | Resend `code=abc` even with valid verifier | Rejects because code is single-use |
| Mismatched Redirect URI | `code=abc` with wrong `redirect_uri` | Rejects per binding rules |

At the token endpoint, the appropriate OAuth2 error typically takes the form:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

An integration test focused on the **authorization server** must send code/verifier pairs like those in the table above and verify the outcomes. For a Spring Security Client application, you can configure the stub to return `invalid_grant` and verify that the callback **does not create a successful login session**. Note, however, that a stub merely returning a pre-programmed error does not prove the real server actually checks PKCE. You must simulate the matching logic or use a test Authorization Server.

### 7.1. Designing an HTTP Stub That Validates PKCE

If you want to test both sides locally, the stub must record codes and challenges:

1. Upon starting authorization, the stub captures `code_challenge` and method `S256`, generates a random authorization code, and stores a record `code -> challenge, client_id, redirect_uri`.
2. Upon receiving `POST /token`, the stub reads `code_verifier` and recomputes `S256(verifier)`.
3. If the challenge matches the code's record, client/redirect URI match, and the code has not been used, the stub issues tokens and marks the code as used.
4. If the verifier is missing/wrong or the code was already used, the stub returns `invalid_grant` and issues no token.
5. The Spring Security Client test sends the callback using the code issued by the stub, inspects requests, and checks the result.

If the goal is to verify PKCE enforcement on the Authorization Server actually being deployed, using a test server that supports OAuth2/OIDC or a test IdP environment is better than hand-rolling a stub. A stub should only be viewed as simulating a defined contract.

## 8. PKCE, state, nonce, and Client Authentication Do Not Overlap

Some tests report "PKCE PASS" when they actually only checked `state`. Separate the objectives:

| Mechanism | Primary Data | Check Performed | Main Risk Mitigated |
| --- | --- | --- | --- |
| `state` | Authorization request and callback | Callback state matches stored request | Login CSRF, callbacks outside the initiating session |
| PKCE S256 | Challenge on authorization request, verifier on token request | S256(verifier) matches challenge bound to code | Reuse of a stolen authorization code without knowing the verifier |
| OIDC `nonce` | Authorization request and ID token | ID token nonce matches flow nonce | Certain replay/mix-up attacks involving ID tokens |
| Client authentication | Token endpoint | Client proves identity via registered method | Restricts token exchange to authenticated clients |
| Redirect URI binding | Authorization/token requests | URI matches registration and record | Prevents code exchange in an invalid redirect context |

PKCE adds protection to the Authorization Code Flow even when client authentication is already present. Conversely, using PKCE alone does not mean you can skip state/callback protection, ID token validation, or redirect URI checks.

### 8.1. PKCE in OIDC

When using the OIDC Authorization Code Flow, the authorization request typically adds scope `openid`, and the token response contains `id_token`. PKCE still acts as the code/verifier binding; in addition, the application must validate the ID token's signature, issuer, audience, expiration, and nonce per policy.

For OIDC, tests can be split into two groups:

- **PKCE tests:** verify the challenge on the authorization redirect and the verifier in the token request. These remain valuable even when the token response is stubbed.
- **OIDC validation tests:** use an ID token signed with a test key/JWK and a real decoder/validator to verify the ID token; never infer a valid signature just because challenge/verifier matched.

Both can coexist within an end-to-end test, but assertions must specify which component is being verified.

## 9. Why Don't oauth2Login() and oidcLogin() Test PKCE?

Spring Security Test provides these helpers:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oidcLogin;

mockMvc.perform(get("/app/home").with(oauth2Login()))
    .andExpect(status().isOk());

mockMvc.perform(get("/app/home").with(oidcLogin()))
    .andExpect(status().isOk());
```

They inject a pre-built authentication into the test request. The request does not start at `/oauth2/authorization/demo`, does not pass through the redirect filter, does not produce an authorization code, and does not send a token request. Therefore:

- You cannot assert that `code_challenge` was generated.
- You cannot assert that the session retained `code_verifier`.
- You cannot assert that the token request sent the right verifier.
- You cannot assert that the Authorization Server rejected a code without a verifier.

These helpers remain very useful for testing controllers and authorization: e.g., a user with a scope is allowed into `/app/orders`, while a user lacking the scope gets 403. When a test targets **PKCE**, the starting point must be the OAuth2 Client's real authorization request or a direct test of the components creating the authorization request and token exchange.

## 10. Common Mistakes That Render PKCE Tests Worthless

### 10.1. Only Asserting code_challenge Exists, Skipping the Token Request

Having a challenge does not guarantee the client still retains the right verifier to send when exchanging the code. If session repository state is lost or the code flow uses a custom token client that omits `code_verifier`, token exchange can fail. Verify both steps using the same state/session and the S256 formula.

### 10.2. Hardcoding a Verifier to Make Tests Predictable

`code_verifier` is a per-authorization-request temporary secret that must be generated sufficiently randomly. Hardcoding a verifier like `my-verifier` and injecting the matching challenge into a test may verify the formula, but it does not test Spring Security's PKCE generation and management mechanism. Real redirect tests should read the verifier/challenge generated by the application and verify their relationship in the token POST.

### 10.3. Calling the Callback Without a Session

If you fail to carry the session storing the authorization request into the callback, Spring Security may not find `state` and the verifier. The result is a failure before token exchange; you cannot use that error to conclude the Authorization Server rejected PKCE.

### 10.4. Comparing the Challenge Against Base64 of the Verifier

For `S256`, the right formula is **SHA-256 of the ASCII verifier then unpadded Base64URL**, not Base64 of the verifier itself. Also do not use standard Base64 containing `+`/`/` and `=` padding when checking an S256 challenge.

### 10.5. Failing to Check code_challenge_method

A request with `code_challenge` that declares `plain` does not satisfy a mandatory S256 policy. Tests must verify both the challenge value and the method.

### 10.6. Confusing HTTP 302 with Successful Login

Login initiation returns 302; successful login also often returns 302; failed login may return 302 to `/login?error`. Therefore, verify the redirect target, that the HTTP stub received the token request, session authentication, and post-callback resource access if testing successful login.

### 10.7. Disabling the Spring Security Filter Chain in MockMvc

If using bare `MockMvcBuilders.standaloneSetup(controller)` or `@AutoConfigureMockMvc(addFilters = false)`, requests may bypass `OAuth2AuthorizationRequestRedirectFilter`/`OAuth2LoginAuthenticationFilter`. With manual setup from `WebApplicationContext`, include:

```java
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;

MockMvc securedMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

In Spring Boot, `@SpringBootTest` + `@AutoConfigureMockMvc` normally integrates filters. If the system has multiple `SecurityFilterChain` beans, the test URL must match the chain carrying the desired `oauth2Login()` and PKCE resolver.

### 10.8. Confusing the Token Endpoint with the Introspection Endpoint

PKCE is verified **when the Authorization Server processes the token request exchanging an authorization code**. The opaque-token introspection endpoint checks the status of an existing access token, not where PKCE `code_verifier` is compared. A test hitting `/introspect` does not replace a `POST /token` test.

### 10.9. Exposing the Verifier in URLs, Logs, or Test Output

`code_verifier` must be stored long enough for token exchange, but must never be placed in browser redirects, unprotected browser storage, or production logs. Tests may read the verifier from the HTTP POST to a local stub for verification, yet should avoid printing that value unnecessarily into CI reports. If the application logs full token request bodies, consider sensitive-data masking rules in logging.

## 11. Reactive WebFlux Follows the Same Testing Principles

In Reactive applications, WebTestClient and Spring Security Test can attach mocked OAuth2 principals via configurers such as `mockOAuth2Login()` or `mockOidcLogin()`. Those configurers likewise **do not run Authorization Code + PKCE**.

To verify PKCE on WebFlux, run through the reactive security web filters, observe the authorization redirect and callback, preserve the appropriate state/cookie/session, and inspect the token request sent to a local HTTP stub. Reactive APIs for storing authorization requests and token response clients differ from Servlet; never paste `MockMvc` code verbatim into `WebTestClient`.

The general rule remains: **mock principals to test permissions; run the real HTTP OAuth2 flow to test redirects, state, code exchange, and PKCE**.

## 12. Recommended PKCE Test Matrix

| Test Case | Execution Layer | Core Assertion |
| --- | --- | --- |
| PKCE enabled per policy | `MockMvc GET /oauth2/authorization/demo` | `code_challenge` present, method `S256` |
| Verifier not leaked | HTTP redirect | `code_verifier` absent from URL |
| Callback uses right state/session | MockMvc start + callback | Callback matches stored authorization request |
| Code exchange sends verifier | MockMvc + HTTP token endpoint stub | `POST /token` contains `code_verifier` |
| Verifier matches challenge | Two-stage same test | `BASE64URL(SHA256(verifier)) == challenge` |
| Code exchange has complete data | HTTP token request | `grant_type=authorization_code`, code, redirect URI |
| Missing/wrong verifier rejected | Test Authorization Server or PKCE-aware stub | No token issued, OAuth2 error |
| Wrong state rejected | OAuth2 login filter | No token received / no authenticated session created |
| Token endpoint error | Callback + stub | Login does not succeed |
| Authorization for logged-in user | `oauth2Login()`/`oidcLogin()` | 200/403 per authorities; **do not conclude PKCE** |
| OIDC ID token signature tampered | Real decoder/validator + callback | Rejects ID token (distinct goal from PKCE) |

### Practice Exercise

Pick an application registration that requires PKCE and complete three verifications:

1. **Authorization request:** Use `MockMvc` to call the OAuth2 login initiation URL, extract `state` and `code_challenge` from the redirect; confirm method `S256`, no `code_verifier` in the URL, and that a session was created.
2. **Token exchange:** Issue a callback with a test authorization code, the same `state`, and session; use an HTTP token endpoint stub to capture `code_verifier`. Recompute `S256(verifier)` and compare it against the challenge from the previous step. Verify the token request occurred and the callback did not enter the failure handler.
3. **Negative:** Have the stub or test Authorization Server reject requests with a wrong/missing verifier; confirm no successful login session is established. Try a callback with a wrong state and verify the request is rejected **before** calling the token endpoint.

**Completion criteria:** You can distinguish between **the Spring Security Client generating a challenge**, **the Client sending the right verifier when exchanging the code**, and **the Authorization Server enforcing the verifier-matching rule**. A test that only sees `302 Location` with a challenge proves only the first step; a test using `with(oauth2Login())` returning 200 does not prove PKCE; and only an integration test observing both the redirect and the token POST provides complete evidence for the Client's share of PKCE.
