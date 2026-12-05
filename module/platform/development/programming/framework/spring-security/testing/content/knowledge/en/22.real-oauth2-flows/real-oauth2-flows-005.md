# Exchanging an Authorization Code for Tokens and Inspecting the Token Endpoint Request

An OAuth2 login test may get a `302` at `/oauth2/authorization/{registrationId}` and still fail to prove that the application **exchanged the authorization code for an access token properly**. Redirecting to the Authorization Server is only the initiation phase. The next critical part happens between the backend and the **token endpoint**: the application sends an HTTP POST containing `grant_type=authorization_code`, the authorization code, the redirect URI, and the appropriate client authentication; if PKCE is used, it must also include `code_verifier`. Only after verifying those values does the Authorization Server return tokens.

This lesson belongs to the **Real OAuth2 Flows** chapter of **SPRING_SECURITY_TESTING**. In this module, learners use `spring-security-test` to verify authentication, authorization, and real HTTP protection on both **Servlet** with `MockMvc` and **Reactive** with `WebTestClient`. We also use `SecurityContext`, `@WithMockUser`, and mocked OAuth2/OIDC/JWT principals to test permissions. However, when the requirement is to **inspect the real request sent to the token endpoint**, Spring Security must actually execute the Authorization Code flow in a test environment with a simulated Authorization Server.

## 1. What Are the Phases of the Authorization Code Flow?

OAuth2 Authorization Code is the flow that allows an OAuth2 Client to obtain tokens after the user is sent to the Authorization Server to authenticate and grant consent. In a Spring Security application acting as an OAuth2 Client:

```mermaid
sequenceDiagram
    actor Browser
    participant Client as Spring Security OAuth2 Client
    participant Store as AuthorizationRequestRepository
    participant AS as Authorization Server
    Browser->>Client: GET /oauth2/authorization/portal
    Client->>Store: Save state, redirect_uri, PKCE verifier (if any)
    Client-->>Browser: 302 /authorize?response_type=code&client_id=...&state=...
    Browser->>AS: GET /authorize (user logs in)
    AS-->>Browser: 302 callback?code=abc&state=xyz
    Browser->>Client: GET /login/oauth2/code/portal?code=abc&state=xyz
    Client->>Store: Look up request by state and session
    Client->>AS: POST /token, grant_type=authorization_code
    AS-->>Client: JSON access_token, token_type, expires_in, ...
    opt OIDC or OAuth2 UserInfo
        Client->>AS: Verify ID token / fetch UserInfo if needed
        AS-->>Client: Claims or UserInfo
    end
    Client->>Client: Create Authentication + store SecurityContext
    Client-->>Browser: 302 to post-login page
```

Points to distinguish:

- **Authorization endpoint**: the browser sends the request, carrying `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, and possibly `code_challenge`.
- **Application callback**: the browser carries `code` and `state` back to the registered URL. Having a code in the URL does not prove the code is valid.
- **Token endpoint**: the **backend** sends a POST to exchange the code for tokens. This is a separate request; the browser does not send it directly to the token endpoint.
- **Resource endpoint**: only then does the application use the access token to call APIs or pass it to the authorized-client service; only when authentication/login succeeds is the appropriate SecurityContext created.

In OIDC Login, the token response also includes an **ID token**, and the application must verify issuer, audience, expiration, and nonce/signature per configuration. In OAuth2 Login without OIDC, the application usually needs the UserInfo endpoint and `OAuth2User` mapping to obtain user identity. These differences do not alter the core requirements of the Authorization Code token request.

## 2. What Does the HTTP POST to the Token Endpoint Look Like?

For a **confidential client** using `client_secret_basic`, the request typically looks like:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64-of-client-credentials>

grant_type=authorization_code&code=code-123&redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foauth2%2Fcode%2Fportal
```

The snippet above is illustrative. The value in the `Authorization` header must be constructed according to **HTTP Basic rules for OAuth2 client authentication**; do not copy a fake Base64 string as real credentials.

| Component | Meaning | Assertions to Write |
|---|---|---|
| HTTP method `POST` | Token exchange is a backend-to-backend request | Assert method equals `POST` |
| Path/token URL | Where the client is registered to exchange codes | Assert the right endpoint is called |
| `Content-Type: application/x-www-form-urlencoded` | Parameters are in the request body using form encoding | Assert media type and parse the form body |
| `grant_type=authorization_code` | Distinguishes from client credentials/refresh token/password grants | Assert exact equality |
| `code` | Authorization code returned from the callback | Assert code equals the test value and is only used in this step |
| `redirect_uri` | Must be consistent with the redirect URI used when requesting the code, when required | Assert decoded value, including scheme/host/path |
| Client authentication | Proves the client is allowed to exchange the code; transmission depends on registration | Assert Basic/form/mTLS according to method |
| `code_verifier` | PKCE proof binding the authorization request to the token request | Assert when the flow uses PKCE |

**Do not assume `client_id` and `client_secret` are always in the body.** With `client_secret_basic`, client credentials typically travel in the Basic header. With `client_secret_post`, credentials reside in the form body. With a public client using `none`, there is no client secret, and `client_id` is typically sent in the body. With `private_key_jwt` or mTLS, the authentication mechanism differs again.

A successful token response typically looks like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "test-access-token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "profile"
}
```

In a real HTTP response, the JSON above must be a valid JSON body. Fields that do not always appear: `refresh_token` depends on policy/grant, `id_token` appears in OIDC in the appropriate context, and `scope` may be omitted when identical to the requested scope. **Do not log or distribute real access tokens**; the value above is for testing only.

## 3. How ClientRegistration Determines the Generated Request

Suppose a Servlet application needs to log in through client `portal`:

```java
ClientRegistration registration =
        ClientRegistration.withRegistrationId("portal")
                .clientId("portal-client")
                .clientSecret("local-secret")
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE)
                .redirectUri(
                        "{baseUrl}/login/oauth2/code/{registrationId}")
                .scope("profile")
                .authorizationUri("http://localhost:9999/authorize")
                .tokenUri("http://localhost:9999/token")
                .userInfoUri("http://localhost:9999/userinfo")
                .userNameAttributeName("sub")
                .clientName("Local OAuth2 Client")
                .build();
```

This is an example of **OAuth2 Login without OIDC** because the scope does not contain `openid`. We use this configuration to focus on the token endpoint POST body, avoiding the need to set up RSA-signed ID tokens, JWKS, issuer, and nonce in our first test. `localhost`/HTTP paths are for local tests only; production must use TLS when communicating with the token endpoint.

Directly relevant properties:

- `tokenUri` determines the URL receiving the code-exchange POST.
- `clientAuthenticationMethod` determines which header/body carries client credentials.
- `clientId` and `clientSecret` are used according to the selected authentication method.
- `redirectUri` is typically expanded into the callback URI; the token exchange must use a URI consistent with the initial authorization request.
- `scope` is requested in the authorization step and **is not automatically resent in the code-exchange POST form**.

`registrationId` identifies the client within Spring Security; it is not necessarily the value of the `client_id` field at the token endpoint. A wrong callback or wrong registration can cause the Authorization Server to return `invalid_grant` or `invalid_client` even when the preceding authorization redirect looked right.

## 4. Why @WithMockUser, oauth2Login(), and oidcLogin() Are Not Enough

Spring Security Test provides shortcuts to test controllers and authorization:

```java
mockMvc.perform(get("/me")
        .with(oauth2Login()))
        .andExpect(status().isOk());

mockMvc.perform(get("/me")
        .with(oidcLogin()))
        .andExpect(status().isOk());
```

These two post-processors **attach a mocked Authentication to the request**. They are useful when testing roles, claims, and `SecurityContext`, but they **do not initiate an authorization redirect, produce a real authorization code, or call the token endpoint**. `@WithMockUser` has the same limitation: it creates a mocked principal and does not execute the Authorization Code flow.

| Test Type | Primary Verification | HTTP POST to Token Endpoint? |
|---|---|---|
| `@WithMockUser` | Mocked user's roles/authorities | No |
| `oauth2Login()` / `oidcLogin()` | Controllers and policies with a mocked OAuth2/OIDC principal | No |
| `GET /oauth2/authorization/portal` | Spring selects the registration, generates state, and redirects to the AS | Not yet |
| Callback through filter chain with session + mock AS | Looks up authorization request, exchanges code, handles token/UserInfo | **Yes**, when the flow reaches the exchange step |
| Full HTTP test with a test IdP | End-to-end interaction across browser/backend/provider | Yes, along with real or test IdP behavior |

This lesson targets the fourth row: sending the callback through the **real** Spring Security OAuth2 Login filter chain while replacing the Authorization Server with an HTTP mock server so we can observe and control the token request.

## 5. Testing Strategy: Mocked AS, Real Client

A reliable test must control three things:

1. **The real Spring Security filter chain**: `OAuth2AuthorizationRequestRedirectFilter` handles login initiation; `OAuth2LoginAuthenticationFilter` handles the callback; the token response client actually sends HTTP requests.
2. **The browser session**: the initiation step saves the authorization request containing `state`, redirect URI, and PKCE verifier if enabled. The callback must return with **the same session**.
3. **An HTTP mock server**: returns test-controlled token and UserInfo/ID token responses; records the HTTP method, URL, headers, and raw body sent to the token endpoint.

```mermaid
flowchart TD
    A["MockMvc: GET /oauth2/authorization/portal"] --> B["302 authorizationUri; create session + state"]
    B --> C["Read state from Location, keep MockHttpSession"]
    C --> D["MockMvc: GET callback?code=abc&state=... with same session"]
    D --> E["OAuth2LoginAuthenticationFilter"]
    E --> F["POST /token to MockWebServer"]
    F --> G["Record headers and form body"]
    G --> H["MockWebServer returns access_token"]
    H --> I["Spring calls /userinfo (OAuth2 Login)"]
    I --> J["Session contains valid Authentication"]
    J --> K["Assert /me endpoint is accessible"]
```

**There is no need to call a real IdP's authorization endpoint in this test.** The first step executes through Spring Security's filter to create the authorization request and state; we simulate the provider returning `code` on callback. The test still verifies the **backend path for exchanging the code for tokens and saving the security context**, while code validity/single-use enforcement at the Authorization Server is verified separately on the AS or via a mock with corresponding logic.

## 6. Dependencies and Servlet Test Class

A Spring Boot Servlet application using OAuth2 Client and MockMvc needs the corresponding dependencies:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:<compatible-version>")
}
```

Replace `<compatible-version>` with a MockWebServer version compatible with your project's OkHttp/BOM; for example, using the `okhttp3.mockwebserver` package. JUnit 5 and AssertJ are typically provided by `spring-boot-starter-test`.

Below is the structure of a **self-contained integration test**. It creates a minimal Servlet application context for testing; `MockWebServer` is started before repository beans need the endpoint address. We use both the token endpoint and the UserInfo endpoint on the same server:

```java
import java.io.IOException;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.Authentication;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(classes = OAuth2CodeExchangeMvcTest.TestApp.class)
@AutoConfigureMockMvc
class OAuth2CodeExchangeMvcTest {

    private static final MockWebServer IDP = startIdp();

    private static MockWebServer startIdp() {
        try {
            var server = new MockWebServer();
            server.start();
            return server;
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    @AfterAll
    static void stopIdp() throws IOException {
        IDP.shutdown();
    }

    @Autowired MockMvc mvc;

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApp {
        @Bean
        ClientRegistrationRepository registrations() {
            var registration =
                    ClientRegistration.withRegistrationId("portal")
                            .clientId("portal-client")
                            .clientSecret("local-secret")
                            .clientAuthenticationMethod(
                                ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                            .authorizationGrantType(
                                AuthorizationGrantType.AUTHORIZATION_CODE)
                            .redirectUri(
                                "{baseUrl}/login/oauth2/code/{registrationId}")
                            .scope("profile")
                            .authorizationUri(
                                IDP.url("/authorize").toString())
                            .tokenUri(IDP.url("/token").toString())
                            .userInfoUri(IDP.url("/userinfo").toString())
                            .userNameAttributeName("sub")
                            .build();

            return new InMemoryClientRegistrationRepository(registration);
        }

        @Bean
        SecurityFilterChain chain(HttpSecurity http) throws Exception {
            http.authorizeHttpRequests(auth -> auth
                    .anyRequest().authenticated());
            http.oauth2Login(Customizer.withDefaults());
            return http.build();
        }

        @Bean
        ProfileController profileController() {
            return new ProfileController();
        }
    }

    @RestController
    static class ProfileController {
        @GetMapping("/me")
        String me(Authentication authentication) {
            return authentication.getName();
        }
    }

    // Test methods in the next section.
}
```

When running multiple tests in parallel, do not share the queue of a single `MockWebServer` if responses could be consumed by the wrong test. This minimal example suits sequential execution; when scaling up, create a separate server/context per fixture or use a request-routing dispatcher to handle multiple scenarios deterministically.

In real projects that already have `@SpringBootApplication`, instead of duplicating `TestApp`, configure `@TestConfiguration` and `@Import` to add test registrations/IdP settings. Ensure the application does not have another `ClientRegistrationRepository` or `SecurityFilterChain` overriding the behavior under test.

## 7. Positive Test: Inspecting the HTTP Token Request with RecordedRequest

Add the following methods **inside `OAuth2CodeExchangeMvcTest`**:

```java
@Test
void exchangesAuthorizationCodeAtTheConfiguredTokenEndpoint()
        throws Exception {
    // The browser does not directly call the token endpoint.
    // The callback causes the backend to call /token, then /userinfo.
    IDP.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                    {
                      "access_token": "local-access-token",
                      "token_type": "Bearer",
                      "expires_in": 300,
                      "scope": "profile"
                    }
                    """));

    IDP.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                    {
                      "sub": "user-42",
                      "name": "Lan"
                    }
                    """));

    // Phase 1: Spring generates state and saves the authorization request.
    MvcResult start = mvc.perform(
                    get("/oauth2/authorization/portal"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

    String redirectToIdp = start.getResponse().getRedirectedUrl();
    assertThat(redirectToIdp).isNotNull();
    assertThat(redirectToIdp)
            .startsWith(IDP.url("/authorize").toString());

    String state = UriComponentsBuilder
            .fromUriString(redirectToIdp)
            .build()
            .getQueryParams()
            .getFirst("state");
    assertThat(state).isNotBlank();

    MockHttpSession session =
            (MockHttpSession) start.getRequest().getSession(false);
    assertThat(session).isNotNull();

    // Phase 2: simulate the browser returning with a valid code and state.
    mvc.perform(get("/login/oauth2/code/portal")
                    .param("code", "code-123")
                    .param("state", state)
                    .session(session))
            .andExpect(status().is3xxRedirection());

    // Verify the actual backend request sent to the token endpoint.
    RecordedRequest tokenRequest =
            IDP.takeRequest(3, TimeUnit.SECONDS);
    assertThat(tokenRequest).isNotNull();
    assertThat(tokenRequest.getMethod()).isEqualTo("POST");
    assertThat(tokenRequest.getPath()).isEqualTo("/token");
    assertThat(tokenRequest.getHeader("Content-Type"))
            .startsWith("application/x-www-form-urlencoded");

    Map<String, String> form =
            parseForm(tokenRequest.getBody().readUtf8());
    assertThat(form).containsEntry(
            "grant_type", "authorization_code");
    assertThat(form).containsEntry("code", "code-123");
    assertThat(form).containsEntry(
            "redirect_uri",
            "http://localhost/login/oauth2/code/portal");

    String basicCredentials = Base64.getEncoder()
            .encodeToString(
                "portal-client:local-secret".getBytes(
                    StandardCharsets.UTF_8));
    assertThat(tokenRequest.getHeader("Authorization"))
            .isEqualTo("Basic " + basicCredentials);

    // Do not stop at getting a token: prove the user service fetches user info.
    RecordedRequest userInfoRequest =
            IDP.takeRequest(3, TimeUnit.SECONDS);
    assertThat(userInfoRequest).isNotNull();
    assertThat(userInfoRequest.getMethod()).isEqualTo("GET");
    assertThat(userInfoRequest.getPath()).isEqualTo("/userinfo");
    assertThat(userInfoRequest.getHeader("Authorization"))
            .isEqualTo("Bearer local-access-token");

    // The same session is now logged in, so the protected endpoint is accessible.
    mvc.perform(get("/me").session(session))
            .andExpect(status().isOk());
}

private static Map<String, String> parseForm(String raw) {
    Map<String, String> fields = new LinkedHashMap<>();
    for (String pair : raw.split("&")) {
        String[] parts = pair.split("=", 2);
        String name = URLDecoder.decode(
                parts[0], StandardCharsets.UTF_8);
        String value = URLDecoder.decode(
                parts.length > 1 ? parts[1] : "",
                StandardCharsets.UTF_8);
        fields.put(name, value);
    }
    return fields;
}
```

`parseForm` illustrates reading a **percent-encoded form** so assertions do not depend on parameter order. This is a parser for unique fields in tests; if you need to detect duplicate field names, use `MultiValueMap` or a parser that retains all values rather than an overwriting `Map`.

### Why Is This Test Valuable?

- `GET /oauth2/authorization/portal` went through the real filter chain and created an authorization request with `state`.
- The callback was sent with **the same session**, allowing Spring Security to verify it corresponds to the login initiation.
- `RecordedRequest` proves the client actually sent a **POST to `/token`**, rather than merely creating a mocked authentication.
- The request body checks `authorization_code`, code, and redirect URI; the header checks the right client authentication method.
- `/userinfo` proves the resulting token is used further in OAuth2 Login.
- The follow-up request to `/me` passes policy checks thanks to the SecurityContext established in the session.

In production, never assert or expose a secret directly in logs. In isolated tests, `local-secret` is a dummy value safe to verify; **do not print full Authorization headers or raw token requests to CI console logs**.

## 8. What Should Be Checked in the Redirect Before Token Exchange?

There must be a tight relationship between the authorization redirect and the token request. Beyond `state`, the test should parse query parameters from the initial `Location`:

| Field in Authorization Request | Value to Check |
|---|---|
| `response_type` | `code` |
| `client_id` | Matching `ClientRegistration.clientId` |
| `redirect_uri` | Exact callback URI that the token request will use |
| `scope` | Includes the scopes required by login |
| `state` | Non-empty, matches the state sent back to callback |
| `code_challenge`/`code_challenge_method` | Present when PKCE is enabled |
| `nonce` | Must be checked when using OIDC per configuration/flow |

Example storing the redirect URI to compare against the token request form:

```java
var authorizationParams = UriComponentsBuilder
        .fromUriString(redirectToIdp)
        .build()
        .getQueryParams();

assertThat(authorizationParams.getFirst("response_type"))
        .isEqualTo("code");
assertThat(authorizationParams.getFirst("client_id"))
        .isEqualTo("portal-client");
assertThat(authorizationParams.getFirst("state"))
        .isEqualTo(state);

// If values are percent-encoded, decode them before comparing.
String authorizationRedirectUri = URLDecoder.decode(
        authorizationParams.getFirst("redirect_uri"),
        StandardCharsets.UTF_8);
assertThat(form.get("redirect_uri"))
        .isEqualTo(authorizationRedirectUri);
```

This snippet connects to the test in section 7 once `redirectToIdp`, `state`, and `form` are available. Depending on how your parser handles encoded queries, avoid **double-decoding**. For example, with `+` characters or percent encoding, pick one consistent parser and compare normalized URLs per contract. Do not merely assert that `redirect_uri` "contains callback", because the token endpoint may reject a mismatched scheme, host, port, or path.

## 9. PKCE: code_verifier Only Appears in the Token Request

PKCE (Proof Key for Code Exchange) prevents an attacker who only intercepts the authorization code from using that code without possessing the original `code_verifier`. During initiation:

1. The client generates a sufficiently strong random `code_verifier` and stores it securely alongside the authorization request.
2. The client derives `code_challenge`, typically via SHA-256 followed by unpadded Base64url encoding (`S256` method).
3. The authorization request carries `code_challenge` and `code_challenge_method=S256`; it **does not carry `code_verifier`**.
4. The token request sends `code_verifier` so the Authorization Server can recompute the challenge and compare.

```mermaid
flowchart LR
    A["Random code_verifier"] --> B["SHA-256"]
    B --> C["Unpadded Base64url"]
    C --> D["code_challenge on /authorize"]
    A --> E["code_verifier on POST /token"]
    D --> F["Authorization Server"]
    E --> F
    F --> G{"Challenge matches?"}
    G -->|"Yes"| H["May issue token if other checks pass"]
    G -->|"No"| I["Reject token request"]
```

On Servlet, one way to enable PKCE via the authorization request resolver is:

```java
DefaultOAuth2AuthorizationRequestResolver resolver =
        new DefaultOAuth2AuthorizationRequestResolver(
                registrations, "/oauth2/authorization");

resolver.setAuthorizationRequestCustomizer(
        OAuth2AuthorizationRequestCustomizers.withPkce());

http.oauth2Login(login -> login
        .authorizationEndpoint(endpoint ->
                endpoint.authorizationRequestResolver(resolver)));
```

This is an **additional configuration snippet** inside a security configuration that has suitable `registrations` and `http` variables. Use the corresponding Spring Security OAuth2 Client imports for `DefaultOAuth2AuthorizationRequestResolver`/`OAuth2AuthorizationRequestCustomizers`. Depending on version and client type, Spring Security may already apply PKCE automatically; verify actual behavior before adding new configuration.

When PKCE is enabled, extend the test in section 7:

```java
String challenge = authorizationParams.getFirst("code_challenge");
assertThat(challenge).isNotBlank();
assertThat(authorizationParams.getFirst("code_challenge_method"))
        .isEqualTo("S256");

String verifier = form.get("code_verifier");
assertThat(verifier).isNotBlank();

byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(verifier.getBytes(StandardCharsets.US_ASCII));
String recalculated = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(digest);

assertThat(recalculated).isEqualTo(challenge);
```

Add imports `java.security.MessageDigest` and `java.nio.charset.StandardCharsets`. Make sure to parse encoded query fields properly before comparing. Never use `code_challenge` as `code_verifier`: they play different roles. In this flow, a client secret (for a confidential client) and PKCE can **coexist**, each addressing a different threat.

### Testing PKCE Failure

To prove that the Authorization Server actually enforces PKCE, the mock server cannot always return `200` regardless of `code_verifier`. Either have the mock token endpoint store the challenge keyed by code and validate the verifier itself, or use a test Authorization Server that supports PKCE; when the verifier is wrong/missing, it must return an error such as `invalid_grant` per policy. If the mock only records requests and returns a fixed response, the test confirms **the client sent a verifier** but does not confirm **the AS actually rejected a wrong verifier**.

## 10. Client Authentication: Basic, POST, and Public Clients

The token endpoint typically distinguishes **client authentication** from **user authentication**. A client secret proves the identity of a confidential client; an authorization code ties to the user's authorization; PKCE binds the code to the original request.

| Client Configuration | Typical Header/Body | What the Test Needs to Assert |
|---|---|---|
| `CLIENT_SECRET_BASIC` | `Authorization: Basic ...`; form has grant/code/redirect | Basic matches test client ID + secret; form does not rely on body credentials |
| `CLIENT_SECRET_POST` | Form contains `client_id` and `client_secret` | Fields have test values; avoid exposing outside secure channels |
| `NONE` (public client) | No client secret; form typically contains `client_id`, code, redirect, and PKCE verifier | Does not send secret/Basic; verify `code_verifier` |
| `private_key_jwt` or mTLS | Client assertion or TLS certificate | Verify exact method required by the IdP |

For OAuth2 HTTP Basic, names/secrets containing special characters must be encoded properly before Base64-encoding. The test in section 7 uses a simple ASCII string `portal-client:local-secret` so results are easy to observe, rather than re-implementing encoding rules for every secret. Let Spring Security construct the header in production code.

Switching `ClientAuthenticationMethod.CLIENT_SECRET_BASIC` to `CLIENT_SECRET_POST` in the fixture will **change the shape of the token request**. If the test still insists on asserting a Basic header, that is a bug in test expectations. Never send both Basic and body secrets simultaneously unless a specific spec/auth method requires it, because sending multiple methods may be rejected by the Authorization Server.

## 11. Testing Token Endpoint Errors in a Controlled Way

A single happy-path scenario is not enough. You need to know what Spring Security does when the AS returns standard errors:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant",
  "error_description": "Authorization code expired or already used"
}
```

Error codes to distinguish:

| OAuth2 Code | Typical Situation | What to Check |
|---|---|---|
| `invalid_grant` | Expired or already-used code, issued to another client, mismatched redirect URI, or invalid PKCE verifier | No authentication created; are code/redirect/verifier from the request right? |
| `invalid_client` | Client authentication failed: wrong secret, wrong Basic header, wrong client ID | Actual client method/credentials sent |
| `unauthorized_client` | Client is not allowed to use this grant | Grant type and client registration policy |
| `unsupported_grant_type` | AS does not support the sent `grant_type` | `grant_type` in form and AS configuration |
| `invalid_request` | Missing required field or malformed field | Form encoding and fields per request |

Per OAuth2, `invalid_client` can result in HTTP `401` (especially when using an HTTP Authorization header), whereas many other errors use HTTP `400`. **Do not assume every token endpoint error is HTTP 400.** Moreover, the HTTP status from the IdP is not necessarily passed verbatim back to the browser: Spring Security typically routes login errors to a failure handler, such as redirecting to a login error page.

### Testing the invalid_grant Scenario

Reuse the login initiation from section 7 to obtain `state` and `session`, but replace the first response from the mock server:

```java
IDP.enqueue(new MockResponse()
        .setResponseCode(400)
        .setHeader("Content-Type", "application/json")
        .setBody("""
                {
                  "error": "invalid_grant",
                  "error_description": "Code rejected by test provider"
                }
                """));

MvcResult callback = mvc.perform(
        get("/login/oauth2/code/portal")
                .param("code", "rejected-code")
                .param("state", state)
                .session(session))
        .andExpect(status().is3xxRedirection())
        .andReturn();

RecordedRequest request = IDP.takeRequest(3, TimeUnit.SECONDS);
assertThat(request).isNotNull();
assertThat(request.getPath()).isEqualTo("/token");
assertThat(parseForm(request.getBody().readUtf8()))
        .containsEntry("code", "rejected-code");

// Under default login failure configuration, the handler typically redirects to login?error.
assertThat(callback.getResponse().getRedirectedUrl())
        .contains("error");

// The same session must not access protected resources as an authenticated user.
mvc.perform(get("/me").session(session))
        .andExpect(status().is3xxRedirection());
```

This is a **continuation inside a separate test**: create a fresh state/session per section 7 before using it, and ensure no leftover success response is queued from another test. Asserting the `error` redirect applies to the fixture's default failure handler configuration; if the application uses a custom handler, assert its specific contract. Do not conclude "the AS prevents replay" merely because a mock server returns a hardcoded error body: to test single-use codes, the mock token endpoint must **track exchanged codes** or use a real test AS.

### Wrong State Must Be Blocked Before Token Exchange

When the client cannot find a matching authorization request in the session, it should not send the code to the AS:

```java
MvcResult start = mvc.perform(
        get("/oauth2/authorization/portal"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

MockHttpSession session =
        (MockHttpSession) start.getRequest().getSession(false);

mvc.perform(get("/login/oauth2/code/portal")
                .param("code", "code-123")
                .param("state", "tampered-state")
                .session(session))
        .andExpect(status().is3xxRedirection());

// Only assert no request was made when the request queue has been drained,
// the test runs in isolation and the mock server has no concurrent traffic.
assertThat(IDP.takeRequest(200, TimeUnit.MILLISECONDS)).isNull();
```

If a token request arrives in this test, investigate the authorization request storage mechanism and state verification. When multiple tests share a mock server, ensure prior requests have been drained before asserting `takeRequest() == null`. A `302` on a bad callback only reflects the failure handler; what must be proved is that **no authenticated session is created and no token exchange occurs**.

## 12. HTTP Requests Can Differ by PKCE, OIDC, and Spring Security Version

Several factors validly change the form/headers:

- **PKCE**: adds `code_verifier` to the form.
- **Public client**: does not send `client_secret`; how `client_id` is sent depends on the authentication method and specification.
- **OIDC Authorization Code**: the token response contains `id_token` and the app validates the OIDC ID token, issuer, audience, nonce, timestamps, and signature; the token request still uses the `authorization_code` grant.
- **Provider-specific extensions**: the IdP may require extra parameters defined in profiles/extensions; do not arbitrarily apply them to every provider.
- **HTTP libraries and Spring Security versions**: may change field order, header casing, encoding details, and exception messages.

A **good assertion strategy** parses the form body and checks meaningful fields, parses `Location` rather than comparing raw query strings, and checks headers per each authentication method's standard. Never lock down the order of `code`, `redirect_uri`, and `grant_type`; order has no protocol significance.

For `OAuth2AccessTokenResponseClient<OAuth2AuthorizationCodeGrantRequest>`, Spring Security lets you customize the client sending the token request using the APIs of the version in use. When replacing the HTTP client or adding an interceptor, rewrite request-recording tests to catch:

1. Token URL accidentally changed.
2. Missing `redirect_uri` or sending a URI different from the authorization request.
3. Missing `code_verifier` when PKCE is enabled.
4. Secret placed in the wrong location or leaked into URL/query parameters.
5. Incorrect `Content-Type` header or form encoding.

Do not create a fake token response client that always returns an access token if the main goal is to verify the HTTP request. A fake response client can be useful in unit tests, but it **completely bypasses the POST dispatch that this lesson aims to observe**.

## 13. Equivalent Testing on WebFlux with WebTestClient

In **Reactive**, Spring Security uses `ReactiveClientRegistrationRepository` and a `SecurityWebFilterChain` flow. The OAuth2 Login initiation/callback paths are conceptually similar to Servlet, but the session is **`WebSession`**, token exchange is reactive, and the test client differs.

Minimal configuration:

```java
@Bean
ReactiveClientRegistrationRepository reactiveRegistrations() {
    return new InMemoryReactiveClientRegistrationRepository(
            clientRegistrationForLocalIdp());
}

@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http.authorizeExchange(ex -> ex
            .anyExchange().authenticated())
        .oauth2Login(Customizer.withDefaults())
        .build();
}
```

`clientRegistrationForLocalIdp()` is a helper building a `ClientRegistration` as in section 3, but pointing endpoints to the local mock server. This is a **WebFlux configuration replacing Servlet**, not combining both security chain types in one context.

With a `WebTestClient` bound to the WebFlux application context **with Spring Security applied**, verify the initiation redirect:

```java
var start = webTestClient.get()
        .uri("/oauth2/authorization/portal")
        .exchange()
        .expectStatus().is3xxRedirection()
        .returnResult(Void.class);

String authorizationLocation =
        start.getResponseHeaders().getLocation().toString();
String state = UriComponentsBuilder
        .fromUriString(authorizationLocation).build()
        .getQueryParams().getFirst("state");

ResponseCookie webSession =
        start.getResponseCookies().getFirst("SESSION");
assertThat(webSession).isNotNull();

webTestClient.get()
        .uri(uriBuilder -> uriBuilder
                .path("/login/oauth2/code/portal")
                .queryParam("code", "reactive-code-123")
                .queryParam("state", state)
                .build())
        .cookie(webSession.getName(), webSession.getValue())
        .exchange()
        .expectStatus().is3xxRedirection();

RecordedRequest tokenRequest =
        mockIdp.takeRequest(3, TimeUnit.SECONDS);
assertThat(tokenRequest).isNotNull();
assertThat(tokenRequest.getMethod()).isEqualTo("POST");
assertThat(tokenRequest.getPath()).isEqualTo("/token");
assertThat(parseForm(tokenRequest.getBody().readUtf8()))
        .containsEntry("grant_type", "authorization_code")
        .containsEntry("code", "reactive-code-123");
```

This is a **snippet to plug into a WebFlux test with a fixture**: before the callback, queue token/UserInfo responses on `mockIdp`, provide the corresponding registration bean and controller, and import `ResponseCookie`/`RecordedRequest`/AssertJ. The session cookie name is typically `SESSION` in default WebFlux; if the application uses a different cookie, read its exact name from the response rather than hardcoding. Clients may use a cookie jar depending on setup; ensure the callback returns with **the same WebSession**.

As with Servlet, `mockOAuth2Login()`/`mockOidcLogin()` are used to test authorization with a mocked principal; they **do not cause `WebTestClient` to send a token request**. To verify the HTTP POST, go through the callback filter and use the real token response client (or separately test its implementation directly) with a mock server.

In some environments, reactive tests may need additional setup so `WebTestClient` attaches the right filter chain or live server. A 200 test without security filters does not prove that OAuth2 Login works.

## 14. Signs That Commonly Cause Misdiagnosis

| Symptom | Possible Cause | Verification to Perform |
|---|---|---|
| Authorization redirect is right, but no `POST /token` request occurs | Callback misses the filter; wrong state/session; wrong callback URL/registration ID | Check same session, callback URL, and failure handler |
| Token request has `code`, but AS returns `invalid_grant` | Expired/reused code, mismatched redirect URI, wrong PKCE verifier | Assert form and challenge/verifier; cross-check AS |
| Token endpoint returns `invalid_client` | Wrong secret, Basic encoding, client auth method, or client ID | Assert `Authorization`/form against registration |
| Server returns access token, yet OAuth2 Login still fails | Missing UserInfo, wrong `sub`/username attribute field, malformed token response | Inspect `/userinfo`, response JSON, and exception |
| OIDC callback fails despite token endpoint 200 | Missing/invalid ID token; wrong issuer/audience/nonce/JWKS | Test OIDC validators and JWKS separately |
| `oauth2Login()` mock passes, but token exchange test fails | Post-processor builds a fake Authentication without calling AS | Capture real HTTP requests with a mock server |
| Headers are right, yet redirect URI differs from expected | Base URL/proxy/forwarded headers misconfigured | Compare `redirect_uri` across authorization and token requests |
| Error-token test still ends up logged in | Response queues mixed up, stale session had SecurityContext, mock token client bypassed | Use fresh session/context, inspect request log and real filters |
| Code can be exchanged twice in mock test | Mock always returns tokens for any code | Use a stateful mock AS or a test AS enforcing single-use codes |

Note that a `401`/`403` response from the **token endpoint** does not equate to a `401`/`403` from the **application API**. The token endpoint rejects client/token exchange on the server-to-server leg; the application may render a login error or redirect the browser. Log and assert both response layers independently.

## 15. Protecting Secrets and Security Boundaries

- **Never put real authorization codes in logs.** Codes are short-lived credentials that can leak via callback URLs, browser history, reverse proxy logs, or traces.
- **Never send a client secret in a query string.** Use the proper authentication method, transmit over TLS, and protect secrets in config and CI.
- **Always validate `state` and store authorization requests per session.** Never pass an arbitrary code to the callback while bypassing state/session just to make tests pass.
- **Use PKCE when appropriate**, especially for public clients, and verify that the code verifier/challenge spans both stages properly.
- **Never reuse codes.** In a real AS, authorization codes must be short-lived and single-use; a mock returning fixed responses does not simulate this constraint automatically.
- **Verify `redirect_uri` accurately**, including public scheme/host/path behind reverse proxies, and register a strict allowlist at the AS.
- **Control secondary login requests.** OAuth2 UserInfo/OIDC JWKS may share the mock server or use another server; account for and stub all endpoints the real client will call.
- **Distinguish Authentication from Authorization.** Successfully obtaining an access token does not mean access to every endpoint. After login, continue testing allowed/denied permissions via SecurityContext/authorities.

## 16. Practice Exercise and Evaluation Criteria

Given a Spring Boot OAuth2 Client application with registration `billing`. Users initiate login at `/oauth2/authorization/billing`, callback is at `/login/oauth2/code/billing`, and the token endpoint is hosted on a mock HTTP server.

Build independent tests:

1. Initiate login with `MockMvc`, extract `state` and `MockHttpSession`, and confirm the authorization redirect contains `response_type=code`, `client_id`, `redirect_uri`, and scope.
2. Send a callback with `code=auth-code-42` and the matching `state`, preserving the session. Stub a successful token response, then use `RecordedRequest` to assert **POST**, `Content-Type`, `grant_type=authorization_code`, `code`, and `redirect_uri`.
3. Verify client authentication for `client_secret_basic`. Separately switch the fixture to `client_secret_post` and verify the header/body changes.
4. Enable PKCE. Assert the redirect contains `code_challenge_method=S256` and the token request contains the `code_verifier` matching the challenge.
5. Mock the token endpoint returning `invalid_grant`. Confirm login fails and subsequent requests to protected endpoints remain denied.
6. Send a callback with a wrong state. Prove no new token request reaches the AS.
7. Mock the AS to require single-use authorization codes; attempt to reuse the code and verify the AS rejects it.
8. If the application uses WebFlux, rewrite with `WebTestClient`, preserve the WebSession cookie, and inspect `POST /token` similarly.
9. If migrating to OIDC, add ID token/JWKS tests with valid/invalid issuer, audience, and nonce; distinguish code-exchange errors from ID token verification errors.

**Completion criteria:** The test suite provides evidence for **both phases**: the authorization request is properly built on the browser redirect and the backend actually sends a protocol-compliant token request. Passing `oauth2Login()` or `@WithMockUser` only proves a mocked principal; passing `GET /oauth2/authorization/...` only proves the redirect. To conclude that **Authorization Code exchange works**, you must observe the POST request to the token endpoint, the processed response, and the post-login SecurityContext.
