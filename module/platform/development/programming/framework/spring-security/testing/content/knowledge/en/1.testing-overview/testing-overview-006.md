# Mocking Tokens vs. Testing Real Signature Verification or Introspection

## Learning Objectives

When testing an API protected by bearer tokens, a test can pre-build a mock JWT user and receive `200 OK`. That result proves the application grants access properly for **an identity constructed inside the test**; it does not prove that a token sent over HTTP has a valid signature, is unexpired, comes from the right issuer, or is accepted by the authorization server.

After this lesson, you will be able to:

- Distinguish **mocking JWT/opaque tokens** from sending bearer tokens through the real authentication flow.
- Understand what `jwt()`, `mockJwt()`, `opaqueToken()`, and `mockOpaqueToken()` set up inside a test.
- Write Servlet tests with `MockMvc` and Reactive tests with `WebTestClient` for both mock tokens and real tokens.
- Verify JWT signatures, expiration, issuer, audience, and claim-to-authority mapping.
- Test OAuth2 Token Introspection using a stub endpoint, distinguishing `active=true` and `active=false` responses.
- Recognize the limits of mock OAuth2/OIDC login tests and choose the required integration scope.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications.

## 1. Two Distinct Questions When an API Receives a Bearer Token

Suppose `GET /api/orders` accepts only access tokens with the `orders.read` permission. Two questions need verification:

1. **Is the token accepted as valid identity proof?** For JWTs, the server must verify the signature and validation claims such as expiration, issuer, and audience per policy. For opaque tokens, the server typically queries the authorization server via an introspection endpoint to determine whether the token is active.
2. **Is the post-authentication identity permitted to call the API?** The server checks authorities, scopes, roles, and other authorization conditions.

A test focused only on the second question can skip the first by pre-creating an authentication object. This is a useful way to write fast authorization tests, provided we name it accurately: **mock token** or **mock authentication**.

### 1.1. JWTs and Opaque Tokens Differ at the Verification Step

| Aspect | JWT | Opaque Access Token |
| --- | --- | --- |
| Format | Usually a Base64URL-encoded string with header, payload, and signature segments. | A token string without self-contained claims that the resource server can read and trust on its own. |
| How the resource server verifies | Decodes, verifies signature with a trusted key, and runs claim/validator checks. | Sends the token to the authorization server's introspection endpoint. |
| Spring Security components | `JwtDecoder` and `JwtAuthenticationConverter`. | `OpaqueTokenIntrospector`. |
| Invalid token checks | Bad signature, expired, invalid issuer/audience, or claims failing policy. | Introspection returns `active: false`, endpoint errors, or invalid responses. |
| Permission data | Usually extracted from claims like `scope`, `scp`, `roles` and mapped to authorities. | Taken from introspection payload fields like `scope`, `username`, `sub`. |
| Common mock tests | `jwt()` / `mockJwt()`. | `opaqueToken()` / `mockOpaqueToken()`. |

### 1.2. Real Flow vs. Mock Flow

~~~mermaid
flowchart TD
    A["Authorization: Bearer ..."] --> B["BearerTokenAuthenticationFilter / WebFilter"]
    B --> C{"Token type"}
    C -->|JWT| D["JwtDecoder: signature + validators"]
    C -->|Opaque| E["OpaqueTokenIntrospector: HTTP introspection"]
    D --> F{"Token valid?"}
    E --> F
    F -->|No| X["401 Unauthorized"]
    F -->|Yes| G["Authentication + authorities"]
    G --> H["Authorization: scope / role / policy"]
    H -->|Allowed| I["Controller / Handler"]
    H -->|Denied| Y["403 Forbidden"]
    M["jwt() / mockJwt() / opaqueToken()"] -. "Build authentication in test" .-> G
~~~

The dashed line shows the mock mechanism: the test sets up authentication inside the application to test downstream steps. It does not execute the token verification step at the beginning of the pipeline.

## 2. Mock JWT in Servlet: What Does jwt() Test?

`spring-security-test` provides the `jwt()` request post-processor for `MockMvc`. This utility creates a mock JWT and authentication attached to the request so tests can verify URL authorization or downstream logic.

Example assuming the application has an endpoint requiring `SCOPE_orders.read`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JwtMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void jwtWithRequiredScopeCanReadOrders() throws Exception {
        mvc.perform(get("/api/orders")
                .with(jwt().jwt(jwt -> jwt
                    .claim("sub", "linh")
                    .claim("scope", "orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void jwtWithoutRequiredScopeIsDenied() throws Exception {
        mvc.perform(get("/api/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_profile.read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

The example assumes the security configuration has a `hasAuthority("SCOPE_orders.read")` rule on the endpoint and the controller returns `200` when allowed.

There are two common setup styles:

- `jwt().jwt(...)` customizes claims on the mock JWT. With the default authority converter configuration, the scope claim can be mapped to an authority prefixed with `SCOPE_`.
- `jwt().authorities(...)` passes authorities directly to the mock authentication. This is handy when isolating authorization rules, though it bypasses claim-to-authority mapping.

**What jwt() proves:** given the constructed principal/claims/authorities, Spring Security enforces the request's access policy as expected.

**What jwt() does not prove:**

- That a bearer token is read and parsed properly from the HTTP header.
- That a JWT signature is verified against a trusted public key.
- That expired tokens, wrong issuers, or wrong audiences are rejected.
- That the JWK Set is fetched/refreshed properly or key rotation works.
- That the application's custom claim converter runs, if the test supplied authorities directly.
- That the authorization server actually issued that token.

### 2.1. Why Can a Mock JWT Test Pass Even If the Decoder Is Misconfigured?

In the test above, `jwt()` constructs a mock authentication. If you misconfigure the JWKS URL, supply the wrong public key, or omit issuer checks in the decoder, the authorization test can still pass because it never asks the decoder to verify a bearer token.

Therefore, name tests accurately for their scope:

- `jwtWithRequiredScopeCanReadOrders`: authorization test with a mock JWT.
- `signedBearerTokenIsAcceptedByResourceServer`: real JWT verification path test.
- `tokenSignedByUnknownKeyIsRejected`: signature verification test.

Test names help reviewers understand what evidence is being produced.

## 3. Mock JWT in Reactive: mockJwt() Also Skips the Decoder

With WebFlux, `SecurityMockServerConfigurers.mockJwt()` uses the same idea: setting up a mock JWT authentication for a `WebTestClient` bound to a mock server/application context.

Example WebFlux application with a `GET /api/orders` endpoint requiring the `orders.read` scope:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.*;

@SpringBootTest
class ReactiveJwtMockTest {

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

    @Test
    void jwtWithScopeCanReadOrders() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.claim("scope", "orders.read")))
            .get().uri("/api/orders")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void jwtWithoutScopeIsDenied() {
        client.mutateWith(mockJwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_profile.read")))
            .get().uri("/api/orders")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This example is for a **separate WebFlux application** that already defines a `SecurityWebFilterChain`. It tests Reactive authorization with a mock JWT. To test signature, expiration, or issuer validation on a bearer token, send the token in the `Authorization` header so the resource server invokes a real `ReactiveJwtDecoder`.

Do not use `mockJwt()` to conclude that the application verifies real JWTs properly. When `WebTestClient` calls a server on a real port, a mock principal in the test process is not transmitted over the network either; send a real token to the server.

## 4. Testing Real JWTs: Signature, Expiration, Issuer, and Audience

A real JWT verification test needs to pass through these steps:

1. Send the `Authorization: Bearer <token>` header.
2. The bearer token filter extracts the token from the request.
3. `JwtDecoder` verifies the signature using a trusted key.
4. Validators check validation claims such as `exp`, `nbf`, `iss`, and `aud` per configuration.
5. A valid JWT is converted into a `JwtAuthenticationToken`, and authorization checks permissions.

### 4.1. Configuring a JWT Resource Server

Servlet configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.web.SecurityFilterChain;

import java.security.interfaces.RSAPublicKey;

@Configuration
class JwtResourceServerConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    JwtDecoder jwtDecoder(RSAPublicKey trustedPublicKey) {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withPublicKey(trustedPublicKey).build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Required audience is missing", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                new JwtTimestampValidator(),
                new JwtIssuerValidator("https://issuer.test"),
                audienceValidator
            )
        );

        return decoder;
    }
}
~~~

The example above uses an RSA public key supplied to the test context. In real environments, the public key may be fetched from a JWKS endpoint via issuer or JWK Set URI configuration. Validators are declared explicitly so tests do not inadvertently skip issuer and audience checks.

`JwtTimestampValidator` checks timestamps such as `exp` and `nbf` according to its rules. `JwtIssuerValidator` checks the issuer. The custom validator checks the `orders-api` audience. The signature is verified by the decoder before the token becomes an authentication.

### 4.2. Creating Signed Test Tokens

For integration tests, generate a dedicated RSA key pair for the test environment. Keep the private key in the test fixture and configure the application to trust only the corresponding public key. Never use production keys or real secrets in tests.

You can create signed tokens using `JwtEncoder`. Illustrative helper example:

~~~java
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;

import java.time.Instant;
import java.util.List;

String createToken(
        JwtEncoder encoder,
        Instant issuedAt,
        Instant expiresAt,
        String issuer,
        List<String> audience) {

    JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer(issuer)
        .subject("linh")
        .issuedAt(issuedAt)
        .expiresAt(expiresAt)
        .audience(audience)
        .claim("scope", "orders.read")
        .build();

    JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256).build();

    return encoder.encode(
        JwtEncoderParameters.from(header, claims)
    ).getTokenValue();
}
~~~

The `JwtEncoder` in the fixture is built from the test private key; the application's `JwtDecoder` trusts only the matching public key. To create a token with an invalid signature, sign with **a different key pair** while sending the token to the decoder that trusts the original public key. The token still has valid structure, yet its signature fails verification.

### 4.3. Sending Tokens in the Header to Reach the Decoder

~~~java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JwtValidationIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    JwtTestTokens tokens;

    @Test
    void validSignedBearerTokenIsAccepted() throws Exception {
        String token = tokens.validToken();

        mvc.perform(get("/api/orders")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk());
    }

    @Test
    void tokenSignedByUnknownKeyIsRejected() throws Exception {
        String token = tokens.signedByDifferentKey();

        mvc.perform(get("/api/orders")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void expiredTokenIsRejected() throws Exception {
        String token = tokens.expiredToken();

        mvc.perform(get("/api/orders")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void tokenWithWrongIssuerIsRejected() throws Exception {
        String token = tokens.tokenFromOtherIssuer();

        mvc.perform(get("/api/orders")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void tokenWithWrongAudienceIsRejected() throws Exception {
        String token = tokens.tokenForOtherAudience();

        mvc.perform(get("/api/orders")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }
}
~~~

`JwtTestTokens` is a custom fixture built from `JwtEncoder` and test key pairs; each method must generate the matching variant:

- `validToken()`: signed with the trusted private key, unexpired, valid issuer and audience.
- `signedByDifferentKey()`: signed with a different private key.
- `expiredToken()`: signed with the trusted key, with `exp` set in the past.
- `tokenFromOtherIssuer()`: valid signature, wrong issuer.
- `tokenForOtherAudience()`: valid signature, audience does not contain `orders-api`.

This way, issuer/audience failure tests are not confused with signature failures. They prove each validator is enforced individually. If the application intentionally returns another status via a custom authentication entry point, adjust the expected status to match the real contract; with the default bearer resource server config, invalid tokens generally result in `401 Unauthorized`.

### 4.4. Testing the Converter That Maps Scopes to Authorities

A valid signature is not enough for a request to be allowed. The token must also carry the right permission claim and the converter must map it according to policy.

For example, a mock JWT test using `.authorities(...)` passes authorities directly and **bypasses the converter**. If your goal is testing a custom converter, unit-test the converter separately; then add an integration test using a signed token sent through the bearer filter to verify the mapping result end-to-end.

| Test | Setup | What Is Proven |
| --- | --- | --- |
| Converter unit test | Construct a `Jwt` in memory and call the converter. | Claims map to the expected authorities. |
| Authorization mock test | `jwt().authorities(...)`. | Access policy handles the mock authority properly. |
| Signed JWT integration test | Bearer header + real decoder + real converter. | Signature/validators, mapping, and authorization work together. |

## 5. Opaque Tokens: Mock Principals vs. the Introspection Endpoint

With opaque tokens, the resource server does not verify signatures or inspect embedded claims itself. It sends the token to the **OAuth2 Token Introspection Endpoint** to ask the authorization server. The response usually includes an `active` field and may contain `sub`, `scope`, `client_id`, `exp`, `aud`, and other metadata.

### 5.1. Mock Opaque Tokens in MockMvc

Spring Security Test's `opaqueToken()` creates a pre-authenticated principal for Servlet requests. Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void activeOpaquePrincipalWithScopeCanReadOrders()
            throws Exception {
        mvc.perform(get("/api/orders")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put("sub", "linh"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void opaquePrincipalWithoutScopeIsDenied()
            throws Exception {
        mvc.perform(get("/api/orders")
                .with(opaqueToken()
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_profile.read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

This tests **post-introspection authorization** using a mock authentication. It does not send requests to an introspection endpoint, check client authentication, or verify that an authorization server returned `active: true`.

### 5.2. Mock Opaque Tokens in WebFlux

In Reactive applications, use `mockOpaqueToken()` with a `WebTestClient` bound to the application context:

~~~java
client.mutateWith(mockOpaqueToken()
        .attributes(attrs -> attrs.put("sub", "linh"))
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.read")))
    .get().uri("/api/orders")
    .exchange()
    .expectStatus().isOk();
~~~

This example assumes `client` was created with `bindToApplicationContext(...)` and `springSecurity()`. It shares the same limit as Servlet's `opaqueToken()`: it builds the principal and authorities inside the test without calling an introspection server.

### 5.3. Testing Real Introspection Through a Stub HTTP Endpoint

To verify that the resource server actually sends tokens to the introspection endpoint, run the application with a real `OpaqueTokenIntrospector` and point the endpoint to a local mock HTTP server in tests. Example Spring Boot configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://localhost:9099/introspect
          client-id: test-resource-server
          client-secret: test-secret
~~~

The security filter chain must enable the opaque token resource server:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
~~~

The mock server can return a standard introspection response, for example:

~~~json
{
  "active": true,
  "sub": "linh",
  "username": "linh",
  "scope": "orders.read profile.read",
  "client_id": "mobile-app",
  "token_type": "Bearer"
}
~~~

The test sends a regular bearer token:

~~~java
@Test
void activeOpaqueTokenIsIntrospectedAndAccepted() throws Exception {
    mvc.perform(get("/api/orders")
            .header("Authorization", "Bearer opaque-token-123"))
        .andExpect(status().isOk());

    // Also verify the mock server received POST /introspect,
    // with the token to introspect and valid client authentication.
}
~~~

For an inactive token, the mock endpoint returns:

~~~json
{
  "active": false
}
~~~

and the test expects:

~~~java
@Test
void inactiveOpaqueTokenIsRejected() throws Exception {
    mvc.perform(get("/api/orders")
            .header("Authorization", "Bearer revoked-token"))
        .andExpect(status().isUnauthorized());
}
~~~

You can use WireMock, MockWebServer, or an equivalent HTTP stub server to:

- Verify the resource server sends the right HTTP method/path to the introspection endpoint.
- Verify the token is passed in the request body in standard introspection format.
- Verify client authentication is sent per configuration.
- Return `active: true` and verify scopes are mapped to authorities.
- Return `active: false` or endpoint errors to verify the application rejects tokens appropriately.

This is **integration testing against a stub introspection endpoint**. It exercises the application's HTTP client and `OpaqueTokenIntrospector`, but it does not prove that an external authorization server properly manages token revocation state. To verify a real identity provider, write a dedicated contract/integration test against that provider's test environment.

## 6. Mock OAuth2 Login and OIDC Login Do Not Verify Real Tokens Either

Spring Security Test's `oauth2Login()` and `oidcLogin()` utilities establish a logged-in principal to test downstream application logic. They work well when controllers/services read attributes such as name, email, subject, or authorities after login.

They do not execute the full OAuth2 Authorization Code Flow or OIDC:

- They do not redirect the browser to the provider's authorization endpoint.
- They do not verify callbacks, `state`, or `nonce` against a real transaction session.
- They do not verify the ID token signature using a real JWKS.
- They do not exchange the authorization code for tokens at a real token endpoint.
- They do not prove the UserInfo endpoint or the application's session/cookies behave properly.

If you want to test that the application displays a profile using an OIDC principal, `oidcLogin()` is sufficient for post-login logic tests. If you want to test an ID token signed by an issuer, `nonce`, redirect URI, or code exchange, stand up an appropriate test/stub IdP or use the provider's integration environment.

Name tests to communicate scope:

| Suggested Test Name | Scope |
| --- | --- |
| `oidcPrincipalCanReadOwnProfile` | Application logic with a mock OIDC principal. |
| `idTokenSignedByTrustedIssuerIsAccepted` | ID token verification under the application's issuer/decoder config. |
| `authorizationCodeCallbackValidatesStateAndNonce` | OAuth2/OIDC callback/transaction flow. |

## 7. Choosing the Right Testing Approach for Each Question

| Question | Appropriate Test Approach | Avoid Overclaiming |
| --- | --- | --- |
| Can a caller with this scope call the API? | `jwt()` / `mockJwt()` with the matching scope or authority. | Do not claim the token signature was verified. |
| Is a caller missing the scope denied? | Mock JWT pair with/without authority, checking `403`. | Ensure the test isn't blocked by CSRF or another condition. |
| Is the scope claim mapped properly? | Unit test `JwtAuthenticationConverter`/authority converter. | Do not claim the filter chain uses the converter without integration. |
| Is a JWT with a bad signature rejected? | Real bearer header through `JwtDecoder` with trusted key. | Do not use `jwt()` for this question. |
| Are expired/wrong-issuer/wrong-audience JWTs rejected? | Sign test tokens with invalid claims, pass through decoder and validators. | Keep the signature valid to isolate the validator under test. |
| Are active/inactive opaque tokens handled properly? | `opaqueToken()` for authorization; HTTP introspection stub for integration. | Mock principals do not call the introspection endpoint. |
| Does the resource server send proper client auth? | Introspection stub inspecting real HTTP requests. | Do not conclude an external IdP operates properly. |
| Are OAuth2/OIDC principals used properly? | `oauth2Login()` / `oidcLogin()`. | Do not claim code flow, state, nonce, or ID token signature was verified. |
| Are real tokens from a test IdP accepted? | Integration test with real test issuer/JWKS/introspection. | Never use production credentials or data in tests. |

## 8. Common Mistakes When Mixing Mocks and Real Verification

### 8.1. Sending Authorization: Bearer ... While Still Using jwt()

If a request includes both a bearer header and `jwt()`, the test may be using the authentication injected by the test post-processor. Never combine the two when the goal is verifying the decoder. To test a real token, send only the bearer header and let the resource server authenticate it.

### 8.2. Passing Authorities Directly and Concluding the Claim Converter Works

`jwt().authorities(...)` and `opaqueToken().authorities(...)` specify authorities directly, skipping claim/scope mapping. Test the converter separately, then run an integration test with a real token to confirm the converter is wired into the resource server.

### 8.3. Using Signed JWTs While the Decoder Fails to Check Issuer/Audience

A valid signature only proves the token was signed by the matching key. The application may still need to enforce issuer, audience, expiration, algorithm, and other claims. Configure validators and craft signed test tokens where each claim is individually invalid.

### 8.4. Signing with Another Key and Accidentally Testing the Wrong Cause

When testing issuer validation, sign the token with the trusted key and change only the issuer. When testing audience validation, change only the audience. When testing signature verification, keep claims valid and change the signing key. Each test should vary one primary condition so failures have a clear cause.

### 8.5. Mocking the Introspector and Concluding HTTP Introspection Works

A mock `OpaqueTokenIntrospector` bean returning `OAuth2AuthenticatedPrincipal` generates no HTTP requests. That works for unit or authorization tests; it does not test endpoint URLs, request bodies, client authentication, timeouts, or introspection response parsing. To test the HTTP client, point a real introspector to a stub server.

### 8.6. Assuming an Introspection Stub Validates the Real Authorization Server

A stub server only replies according to the test script. It tests the resource server's client and how the application handles responses. Token revocation rules, active-state storage, client permissions, and real IdP availability must be tested separately.

### 8.7. Expecting 403 for Invalid Tokens

Invalid tokens are typically rejected during authentication and return `401 Unauthorized`. `403 Forbidden` is typically for a valid authentication lacking permissions. Do not confuse these two outcomes in assertions.

### 8.8. Forgetting That WebFlux Uses Reactive Decoders/Introspectors

In WebFlux, configure and test `ReactiveJwtDecoder` or `ReactiveOpaqueTokenIntrospector` for the Reactive stack. Tests using `mockJwt()` only verify downstream authorization; they do not test reactive decoders or reactive introspection HTTP clients.

## 9. Comprehensive Hands-On Exercise

Create a test resource server with `GET /api/orders` requiring `SCOPE_orders.read`. Complete the following steps:

1. **Mock JWT:** use `MockMvc` and `jwt()` to test both allowed and denied scopes. Explicitly note that this test does not invoke the decoder.
2. **Converter:** unit-test mapping the `scope` claim to authorities. Cover missing claims, multiple scopes, empty strings, and malformed claims per the application contract.
3. **Real JWT:** generate a test RSA key pair, configure the decoder with the public key, and send a signed bearer token in the header. Verify the valid token is accepted.
4. **Signature:** sign a token with a different private key while keeping issuer/audience/expiration valid, and verify the server rejects it.
5. **Validators:** create tokens with a valid signature that are expired, have a wrong issuer, or have a wrong audience. Change only one claim per test.
6. **Mock opaque token:** use `opaqueToken()` to test permissions without calling introspection.
7. **Introspection stub:** run an HTTP stub returning `active: true` with scopes and `active: false`; send bearer tokens through the app and verify the introspection request is made.
8. **Reactive:** repeat one mock JWT case and one real JWT case using `WebTestClient` in a separate WebFlux application. If testing opaque tokens, use a reactive introspector and matching stub.

**Completion criteria:** you can clearly point out which test only constructs authentication, which invokes the decoder, which sends an introspection request, and which verifies post-authentication authorization policies.

## 10. Key Takeaways

`jwt()`, `mockJwt()`, `opaqueToken()`, and `mockOpaqueToken()` are effective tools for building mock identities, testing authorities, and verifying authorization decisions. They keep tests fast, stable, and focused on post-authentication logic.

Testing JWT signatures requires sending a bearer token through a real `JwtDecoder` and validators. Testing opaque tokens requires sending a bearer token through an `OpaqueTokenIntrospector` and can use an HTTP stub to verify introspection requests and responses. OAuth2/OIDC login mocks test logic with an already-logged-in principal; they do not replace protocol tests or token verification from an issuer.

An accurate test report must state clearly **whether the token was mocked or verified, which component performed the verification, and how far that evidence extends**.
