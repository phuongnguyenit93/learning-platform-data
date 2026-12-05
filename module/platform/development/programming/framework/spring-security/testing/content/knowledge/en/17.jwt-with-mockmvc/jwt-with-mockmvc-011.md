# Testing Token Rejection When the Decoder Throws an Error

An API using JWTs normally accepts requests carrying an `Authorization: Bearer <token>` header. However, **seeing the header** does not mean the token is accepted. With Spring Security OAuth2 Resource Server, the JWT must be passed to `JwtDecoder` to parse it, verify its signature as configured, and validate configured constraints (such as expiration or issuer). When a token is invalid, the request must stop at the security layer before any controller executes.

In the **JWT with MockMvc** chapter of the `SPRING_SECURITY_TESTING` module, this lesson focuses on the question: **How do we prove the API returns an authentication error when `JwtDecoder` rejects a token?** We will write Servlet tests with `MockMvc`, replace `JwtDecoder` with a controlled mock, make it throw the right exception, and inspect the HTTP status, challenge header, and decoder invocation.

The most important point: `with(jwt())` from `spring-security-test` is great for testing authorization, but it supplies a ready-made `JwtAuthenticationToken` to the request. That approach **does not call `JwtDecoder.decode()`**, so never use it alone to conclude "tokens are rejected when the decoder fails".

## 1. Objectives and Prerequisites for This Practice Lesson

After this lesson, you will be able to:

- Send a Bearer token via a real HTTP header in a `MockMvc` request to trigger `BearerTokenAuthenticationFilter`.
- Configure a mock `JwtDecoder` to return a valid `Jwt` or throw `BadJwtException`.
- Verify rejected tokens return **401 Unauthorized**, a `WWW-Authenticate` challenge containing `invalid_token`, and confirm the decoder was called with the exact token.
- Distinguish **401** for an invalid token, **403** for an authenticated user lacking permissions, and system errors when the decoder cannot function.
- Spot tests taking shortcuts with `jwt()`, forgetting to register the filter chain, or asserting status alone without verifying execution flow.

Examples use Java 17+, a Spring Boot Servlet app, Spring Security 6.x, and Spring Security Test. The `@MockitoBean` annotation was introduced in Spring Framework 6.2 (commonly Spring Boot 3.4); if your project uses an older version, substitute the mock-bean registration method for that version, such as `@MockBean` in Spring Boot versions that still support it. Import packages for some test annotations may differ in newer Spring Boot generations; use packages matching your project's actual dependencies.

## 2. Which Components Does a JWT Pass Through?

When a request arrives at an API with a Bearer token, the basic flow is:

~~~mermaid
sequenceDiagram
    participant C as Client / MockMvc
    participant F as BearerTokenAuthenticationFilter
    participant P as JwtAuthenticationProvider
    participant D as JwtDecoder
    participant A as Controller
    C->>F: GET /api/me + Authorization: Bearer ...
    F->>P: Request Bearer token authentication
    P->>D: decode(rawToken)
    alt Valid JWT
        D-->>P: Verified, parsed, validated Jwt
        P-->>F: JwtAuthenticationToken
        F->>A: Allow through
        A-->>C: 200 OK
    else Invalid token
        D-->>P: BadJwtException
        P-->>F: InvalidBearerTokenException
        F-->>C: 401 + WWW-Authenticate: Bearer ... invalid_token
    end
~~~

Responsibilities must not be conflated:

| Component | Responsibility | What to prove in tests |
| --- | --- | --- |
| `BearerTokenResolver` | Extracts Bearer token from the request | Is the header syntactically valid to proceed? |
| `BearerTokenAuthenticationFilter` | Creates authentication requests, coordinates errors | Are failing requests blocked before the controller? |
| `JwtAuthenticationProvider` | Asks the decoder to decode and converts JWT to authentication | Are JWT errors translated into the right authentication error? |
| `JwtDecoder` | Validates/decodes JWT per configuration | Is `decode(token)` called and returning a JWT or throwing as expected? |
| `BearerTokenAuthenticationEntryPoint` | Builds responses for unauthenticated requests | Are HTTP status and `WWW-Authenticate` right? |
| `AuthorizationFilter` | Checks permissions post-authentication | Does a valid token lacking permission receive 403? |

In Spring Security's default Resource Server flow, when `JwtDecoder` throws `BadJwtException`, `JwtAuthenticationProvider` treats it as an **invalid Bearer token**, typically producing **401** with `WWW-Authenticate: Bearer error="invalid_token"`. Exact error message details may vary across versions and custom `AuthenticationEntryPoint`s; assert the stable contract parts first.

**Why not test `JwtDecoder` with a unit test alone?** A unit test calling `decoder.decode()` directly can prove the decoder spots malformed tokens. However, it does not prove the filter chain halts the request, handles the exception, or returns HTTP 401. To verify endpoint behavior when the decoder fails, requests must travel through the security chain.

## 3. Preparing a JWT-Protected Servlet API

Minimum dependencies for the example typically include:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

Use Spring Boot's BOM or dependency management so versions align. The examples below assume the app has a `@SpringBootApplication` class and configuration/controller classes reside in component-scanned packages.

### 3.1. SecurityFilterChain

We protect `/api/me`, allow reading `/api/orders` only with the `SCOPE_orders.read` authority, and enable resource server JWT:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class JwtApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

`oauth2ResourceServer(...jwt(...))` requires the application to provide a `JwtDecoder` to verify Bearer tokens. In production, the decoder may be configured with an issuer/JWK Set URI and verification keys. **In this test, we replace that bean with a mock**, letting us force invalid-signature or expired-token scenarios without generating real signed JWTs.

`SessionCreationPolicy.STATELESS` expresses a per-request token model; it does not mean disabling authentication. Every request must send a Bearer token. This lesson uses only GET requests, so CSRF does not affect outcomes; for POST/PUT/DELETE, factor in your actual CSRF policy rather than extrapolating from GET tests.

### 3.2. Controller to Observe Allowed Requests

~~~java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class JwtApiController {

    @GetMapping("/api/me")
    Map<String, String> me(@AuthenticationPrincipal Jwt jwt) {
        return Map.of("subject", jwt.getSubject());
    }

    @GetMapping("/api/orders")
    String orders() {
        return "orders-visible";
    }
}
~~~

When the JWT is valid, `@AuthenticationPrincipal Jwt` retrieves the principal authenticated by the resource server. When the JWT is rejected, Spring Security must return a response from the filter chain **before** `me()` or `orders()` is ever invoked.

## 4. Core Technique: Mock JwtDecoder, Then Send a Real Bearer Header

The sample test below uses:

- `@SpringBootTest` to load the context and `SecurityFilterChain`.
- `@AutoConfigureMockMvc` to route requests through MVC and filters.
- `@MockitoBean JwtDecoder` to control the outcome of `decode()`.
- `Authorization: Bearer ...` header via `MockMvcRequestBuilders.get()`.
- `verify(jwtDecoder).decode(...)` to confirm the request actually reached the decoder.

### 4.1. A Token with an Invalid Signature Must Return 401

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JwtDecoderFailureTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    JwtDecoder jwtDecoder;

    @Test
    void invalidSignatureIsRejectedWithBearerChallenge() throws Exception {
        String rawToken = "token-with-invalid-signature";

        when(jwtDecoder.decode(rawToken))
            .thenThrow(new BadJwtException("Invalid JWT signature"));

        mockMvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + rawToken))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("error=\"invalid_token\"")
            ))
            .andExpect(unauthenticated());

        verify(jwtDecoder).decode(rawToken);
    }
}
~~~

Here `rawToken` is simply an input string syntactically valid as a Bearer token so it reaches the decoder; it **does not need to be a three-part JWT** because the decoder is mocked. If a client sends an HTTP-malformed token from the start, `BearerTokenResolver` may reject it before calling the decoder — which is a separate case.

These assertions verify three layers of responsibility:

1. `verify(jwtDecoder).decode(rawToken)` proves the filter chain forwarded the exact token to the decoder.
2. `401 Unauthorized` and `WWW-Authenticate` containing `invalid_token` prove the system rejected the token at the HTTP authentication layer.
3. `unauthenticated()` proves the request did not receive a valid authenticated identity after the error.

If you mock the decoder without sending the header in `mockMvc.perform(...)`, the stub will not be called. If you also add `@WithMockUser` or `with(jwt())`, the request may already be considered authenticated before the filter runs, preventing the test from measuring the failure case.

### 4.2. Expired Tokens and JWTs Failing Validation

Expired `exp`, wrong `iss` issuer, invalid `aud` audience, or failing custom validators are common reasons to reject a JWT. In an application using `NimbusJwtDecoder` with appropriate validators, JWT validation failures are typically represented by `BadJwtException` or a subtype (such as `JwtValidationException`).

If the goal is testing the HTTP response **when the decoder reports an expired token**, simulate it like this in the same test class:

~~~java
@Test
void expiredTokenReportedByDecoderIsRejected() throws Exception {
    String rawToken = "expired-token";

    when(jwtDecoder.decode(rawToken))
        .thenThrow(new BadJwtException("JWT expired"));

    mockMvc.perform(get("/api/me")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + rawToken))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")
        ))
        .andExpect(unauthenticated());

    verify(jwtDecoder).decode(rawToken);
}
~~~

**Limitation of mocking:** this test does not prove Java checked `exp` against the clock or verified a real RSA/ECDSA signature. It proves **the HTTP layer properly handles a rejection result from the decoder**. Testing the algorithm or validator itself belongs in a separate test with a real decoder and controlled JWT inputs.

Never build an "expired token test" by having `Mockito` return a `Jwt` object with a past `expiresAt` and expecting the filter to catch it automatically. When mocking `JwtDecoder.decode()` to return a `Jwt`, real decoder validation is bypassed; `JwtAuthenticationProvider` normally trusts the `Jwt` returned by the decoder.

## 5. Include a Positive Control: Token Accepted by the Decoder

If all tests return 401, the application might be rejecting every request due to a missing filter, missing converter, or misconfiguration. A valid-token case confirms the happy path works and verifies the mock targets the right component.

Add these imports to `JwtDecoderFailureTest`:

~~~java
import java.time.Instant;
import org.springframework.security.oauth2.jwt.Jwt;

import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
~~~

Then add the method:

~~~java
@Test
void acceptedTokenPassesDecoderAndReachesController() throws Exception {
    String rawToken = "accepted-token";
    Instant now = Instant.now();

    Jwt jwt = Jwt.withTokenValue(rawToken)
        .header("alg", "RS256")
        .subject("alice")
        .issuedAt(now)
        .expiresAt(now.plusSeconds(600))
        .claim("scope", "profile orders.read")
        .build();

    when(jwtDecoder.decode(rawToken)).thenReturn(jwt);

    mockMvc.perform(get("/api/me")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + rawToken))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.subject").value("alice"));

    verify(jwtDecoder).decode(rawToken);
}
~~~

In this test, `JwtDecoder` returns a pre-built `Jwt`. `JwtAuthenticationProvider` converts it into a `JwtAuthenticationToken`, and the controller receives subject `alice`. The 200 status shows the pipeline configuration accepts Bearer JWTs provided by the decoder.

The `.header("alg", "RS256")` entry illustrates a JWT header; it **does not make the mock perform RS256 verification**. The line `when(jwtDecoder.decode(rawToken)).thenReturn(jwt)` is what determines the authentication result in this test.

### 5.1. A Valid Token Still Gets 403 When Lacking Permissions

Route `/api/orders` requires the `SCOPE_orders.read` authority. The resource server's default converter extracts `scope` or `scp` and creates authorities prefixed with `SCOPE_`.

~~~java
@Test
void validTokenWithoutRequiredScopeGetsForbidden() throws Exception {
    String rawToken = "token-without-orders-scope";
    Instant now = Instant.now();

    Jwt jwt = Jwt.withTokenValue(rawToken)
        .header("alg", "RS256")
        .subject("alice")
        .issuedAt(now)
        .expiresAt(now.plusSeconds(600))
        .claim("scope", "profile")
        .build();

    when(jwtDecoder.decode(rawToken)).thenReturn(jwt);

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + rawToken))
        .andExpect(status().isForbidden());

    verify(jwtDecoder).decode(rawToken);
}
~~~

Compare the three scenarios:

| Scenario | Authentication | Typical HTTP status |
| --- | --- | --- |
| Decoder throws `BadJwtException` | No valid authentication formed | **401** |
| Decoder returns valid JWT without `SCOPE_orders.read` | Authenticated, but insufficient authority | **403** |
| Decoder returns valid JWT with `SCOPE_orders.read` | Authenticated with sufficient permission | **200** |

If the application uses a custom `JwtAuthenticationConverter` or different policy, adjust 403/200 expectations to the actual authorities. The 401 case for invalid tokens still belongs to the authentication layer before authorization.

## 6. Why BadJwtException and JwtException Are Not Identical

"The decoder throws an error" is broad. Do not expect every exception type to produce 401 across every configuration.

Different exceptions carry different meanings:

| Error source | Example | Responsible component | Common expectation |
| --- | --- | --- | --- |
| Missing Bearer token | Missing `Authorization` | Entry point / filter chain | **401**, `Bearer` challenge; may omit `invalid_token` |
| Malformed Bearer header | Duplicate header, illegal token characters | `BearerTokenResolver` | Filter rejects before decoder; status/error depends on error kind |
| `BadJwtException` | Invalid JWT, bad signature, failed validation | `JwtDecoder` → `JwtAuthenticationProvider` | **401**, `invalid_token` |
| `JwtValidationException` | Expired/issuer/audience violated configured validator | JWT validator/decoder | Typically **401**, `invalid_token` |
| Other `JwtException` reflecting infrastructure errors | Unable to load JWKS, broken key/config, decoder system error | Decoder or related infrastructure | May become `AuthenticationServiceException` and surface as a system error; **do not assume 401** |
| Valid token, missing scope | JWT decoded fine, authorization denied | `AuthorizationFilter` / access denied handler | **403** |

In Spring Security Resource Server, `JwtAuthenticationProvider` handles `BadJwtException` by reporting an invalid Bearer token (`InvalidBearerTokenException`). For other `JwtException`s, it may wrap the error as an `AuthenticationServiceException` to distinguish system outages from bad credentials. Failure handlers may rethrow service exceptions instead of converting them into `401 invalid_token`.

Therefore, tests targeting "**JWT rejected because the decoder concluded the token is invalid**" should explicitly mock `BadJwtException`. If you want to test JWKS/decoder outages, write a separate test covering your system's 5xx error contract, fallback mechanisms, monitoring, and handlers.

The snippet below merely illustrates another error category, **without asserting HTTP 401**:

~~~java
when(jwtDecoder.decode("token-service-failure"))
    .thenThrow(new org.springframework.security.oauth2.jwt.JwtException(
        "Unable to retrieve verification keys"
    ));
~~~

Test design must answer: "Did the client send a bad token?" or "Could the system not verify the token due to an internal error?". Both should be recorded distinctly even though neither allows access to protected resources.

### 6.1. Verifying the Right Challenge Header

For an invalid Bearer token, an illustrative response is:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token", error_description="..."
~~~

Instead of matching the entire `WWW-Authenticate` string including exception descriptions, use:

~~~java
.andExpect(status().isUnauthorized())
.andExpect(header().string(
    HttpHeaders.WWW_AUTHENTICATE,
    containsString("error=\"invalid_token\"")
))
~~~

Error descriptions and attribute ordering may change between versions or custom entry points. Furthermore, production applications must not leak sensitive details such as keystore paths or internal decoder information in error descriptions.

If a request **has no header**, the 401 response may only contain `WWW-Authenticate: Bearer`. Do not apply the `invalid_token` assertion for bad tokens to a case where no token was sent.

## 7. Distinguishing Decoder Tests from spring-security-test's jwt() Helper

`SecurityMockMvcRequestPostProcessors.jwt()` pre-configures a JWT authentication for authorization testing. Example:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void mockedJwtAuthenticationDoesNotUseDecoder() throws Exception {
    mockMvc.perform(get("/api/me")
            .with(jwt().jwt(token -> token.subject("alice"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.subject").value("alice"));

    verifyNoInteractions(jwtDecoder);
}
~~~

This test is still valuable. It quickly confirms the endpoint uses the `Jwt` principal and authorization rules with mock claims/scopes. However, `verifyNoInteractions(jwtDecoder)` demonstrates that the decoder never processed an input token on that request.

To prove decoder errors cause HTTP rejection, compare:

~~~java
// AUTHORIZATION TEST: pre-populated JwtAuthenticationToken.
mockMvc.perform(get("/api/me").with(jwt()));

// HEADER AUTHENTICATION TEST: send token so the filter invokes JwtDecoder.
mockMvc.perform(get("/api/me")
    .header(HttpHeaders.AUTHORIZATION, "Bearer token-with-invalid-signature"));
~~~

Similarly, `@WithMockUser` and `with(user("alice"))` establish mock principals; they do not test JWT decoding, signatures, or the Bearer filter. Never mix mock-authentication post-processors with failing `decode()` tests, because the request may already hold an authentication before the filter inspects headers.

When you need coverage of both behaviors, keep two clear test groups:

- **Authorization unit/integration tests:** use `jwt()` to set desired scopes and principals and verify 200/403 quickly.
- **HTTP Bearer authentication tests:** send headers, control or run a real decoder, and verify 200/401/403 and `decode()` invocations.

## 8. Additional Negative Cases to Prove the Exact Failure Point

### 8.1. No Bearer Token Sent: Decoder Is Not Called

In the same class, you can write:

~~~java
@Test
void missingTokenIsRejectedBeforeDecoder() throws Exception {
    mockMvc.perform(get("/api/me"))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(jwtDecoder);
}
~~~

Import `verifyNoInteractions` from Mockito. Without a header, the resolver has no token to pass down to the decoder. A 401 here proves the resource is protected, **not** that the decoder rejected a token.

### 8.2. Token Rejected by Parser/Header Resolver Before the Decoder

If the header is malformed, `BearerTokenResolver` can fail before `JwtDecoder` sees any input:

~~~java
@Test
void malformedBearerHeaderIsRejectedBeforeDecoder() throws Exception {
    mockMvc.perform(get("/api/me")
            .header(HttpHeaders.AUTHORIZATION, "Bearer token with spaces"))
        .andExpect(status().is4xxClientError());

    verifyNoInteractions(jwtDecoder);
}
~~~

This is an example with the default `DefaultBearerTokenResolver`: a token containing spaces violates Bearer credential syntax; the filter rejects it with a client error response, with OAuth2 error codes and HTTP status depending on the case or resolver/entry point configuration. The key point is that **the decoder is not called** when the request is blocked at header parsing.

Do not pass a "broken-looking JWT" string and assume the filter definitely called the decoder. Always confirm via `verify(jwtDecoder).decode(rawToken)` or an equivalent check.

### 8.3. Does MockMvc Actually Run Spring Security Filters?

Building `MockMvc` with `standaloneSetup(controller)` skips the filter chain. With manual `WebApplicationContext` setup, integrate Spring Security:

~~~java
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;

MockMvc securedMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
~~~

`@SpringBootTest` combined with `@AutoConfigureMockMvc` normally integrates filters automatically. Avoid `@AutoConfigureMockMvc(addFilters = false)` in tests that must verify Bearer authentication. A telltale sign of missing filters is an unauthenticated request returning 200 or the mock decoder receiving zero calls.

### 8.4. Multiple SecurityFilterChains Can Change Outcomes

An application may configure multiple chains: `/api/**` using Bearer JWT and `/web/**` using form login. If a request lands on a chain without `oauth2ResourceServer().jwt()`, `JwtDecoder` will not be invoked, and the client may receive a 302 redirect instead of a 401 challenge.

In tests, target the exact endpoint protected by the resource server, keep `MockMvc` close to runtime configuration, and test both valid and invalid tokens. Do not change an expected 401 to 302 just to make tests green when chain routing behaves unexpectedly.

## 9. Testing Real JWTs Differs from Mocking Decoder Errors

Mocking the decoder reliably tests the mapping *exception → HTTP behavior*. It fits when you want to verify whether the Servlet security layer blocks requests on `BadJwtException`, independent of keys, issuers, and networking.

To verify **actual JWT decoding and validation**, add tests using a real decoder—such as `NimbusJwtDecoder` built from a test public key, tokens signed with the corresponding private key, and issuer/audience/expiry validators matching the application's setup. Then prepare:

1. Properly signed, unexpired JWT: decoder accepts.
2. JWT with tampered payload keeping old signature: decoder rejects.
3. Expired JWT: decoder rejects if expiry validator is enabled.
4. JWT with wrong `iss`/`aud`: decoder rejects **if** the app configures validators for those claims.
5. Unreachable JWKS/issuer: test operational errors separately instead of treating them as bad passwords or signatures.

If the system uses a JWKS-backed decoder from an IdP, separate invalid-token tests from network outage or key rotation tests. For regular unit/integration tests, avoid depending on an external IdP; use static key fixtures or a mock JWKS endpoint when integration testing is genuinely needed.

In both test types, one principle stays constant: **JWTs must travel through the authentication entry point and filter chain actually used by the system**. A `200 OK` from the `jwt()` post-processor does not replace evidence of verified JWT signatures.

## 10. Recommended Test Case Table

| Case | Request / Stub | Decoder called? | Expected |
| --- | --- | --- | --- |
| JWT invalid signature | Bearer token; `decode()` throws `BadJwtException` | Yes | **401**, `invalid_token`, unauthenticated |
| Expired JWT | Bearer token; mock decoder throws `BadJwtException` | Yes | **401**, `invalid_token` |
| Valid JWT | Bearer token; mock decoder returns `Jwt` | Yes | **200**, subject appears in response |
| Valid JWT missing scope | Bearer token; decoder returns JWT lacking authority | Yes | **403** |
| Missing token | No header sent | No | **401** with Bearer challenge |
| Malformed Bearer header | Header contains token with illegal spaces | No | **4xx** handled by resolver/entry point; check exact code per config |
| Using `with(jwt())` | Mock principal, no Bearer header | No | 200/403 by authority, does not test decoder |
| Decoder service error | Decoder throws non-`BadJwtException` `JwtException` | Yes | Verify system error policy; do not assume 401 |
| Real validation errors | Badly signed, expired, wrong issuer/audience JWT | Yes, real decoder | Depends on configured validators; invalid tokens rejected |

**Practice completion criteria:** At least one Bearer request causes mock `JwtDecoder.decode()` to throw `BadJwtException`, yielding **401 Unauthorized**, `WWW-Authenticate` containing `invalid_token`, `unauthenticated()`, and a successful `verify(decoder).decode(...)`. Another request where the decoder returns a valid JWT reaches the controller; a missing token is blocked before the decoder. By distinguishing these branches, the test suite proves the application **handles decoder errors on MockMvc's real HTTP authentication flow** rather than merely simulating logged-in users.
