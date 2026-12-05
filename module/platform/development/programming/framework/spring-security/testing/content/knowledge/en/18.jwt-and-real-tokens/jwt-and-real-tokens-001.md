# Sending a Real Authorization Bearer Header Through the Filter Chain

In an authorization test, you can use **jwt()** to construct a **JwtAuthenticationToken** directly with the desired subject and authorities. That approach is useful when you only need to verify whether an endpoint allows or denies a permission. However, it does not prove that the application can receive and verify a JWT sent over HTTP.

This lesson tests the Resource Server authentication flow using a genuinely signed JWT: the test creates a token with an RSA private key, sends it in the **Authorization: Bearer** header, and lets the application's actual security configuration read and verify the token. No external Identity Provider is needed; a test-dedicated issuer together with a test key pair is enough to verify the filter chain and validators.

After this lesson, you will be able to:

- Distinguish **jwt()**/**@WithMockUser** tests from Bearer token tests flowing through the Resource Server.
- Generate a signed JWT with a test private key and configure the decoder to trust only the corresponding public key.
- Validate the token's signature, issuer, audience, and expiration window.
- Distinguish **401 Unauthorized** when a token is invalid from **403 Forbidden** when the user is authenticated but lacks the required permission.
- Send the same kind of Bearer token via MockMvc or WebTestClient.

## 1. Which Flow Is Being Tested?

For a Servlet Resource Server, a request carrying a Bearer token goes through these main steps:

1. **BearerTokenAuthenticationFilter** extracts the token from the **Authorization** header.
2. The filter passes the token to **AuthenticationManager**.
3. **JwtAuthenticationProvider** invokes **JwtDecoder**.
4. The decoder parses the JWT, verifies the signature, and runs the validators.
5. If valid, Spring Security creates a **JwtAuthenticationToken** with authorities mapped from claims.
6. The authorization filter checks endpoint permissions before the request reaches the controller.

For WebFlux, **AuthenticationWebFilter** and **ReactiveJwtDecoder** perform the corresponding reactive flow.

The key point is that the token must be sent as an HTTP credential. The test does not place an Authentication directly into **SecurityContext**, because doing so bypasses Bearer token extraction and JWT decoding.

| Testing Approach | Mechanism | What Gets Tested |
|---|---|---|
| **@WithMockUser** | Injects a mock user into SecurityContext | Authorization rules and method security |
| **jwt()** | Creates a mock JwtAuthenticationToken for the request | Rules based on pre-built JWT claims/authorities |
| **Authorization: Bearer <token>** header | Sends a signed compact JWT over HTTP | Bearer extraction, JwtDecoder, signature, validators, authority mapping, and authorization |

Example using **jwt()**:

~~~java
mockMvc.perform(get("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
~~~

This is a good test for permission rules. However, this request post-processor supplies a pre-created Authentication; it does not send a signed JWT through **BearerTokenAuthenticationFilter** and does not invoke **JwtDecoder**. When the goal is to test token authentication, send the real header.

## 2. Resource Server Configuration and Verification Rules

The examples below use Spring Boot 3 and Spring Security 6. The **/api/orders/** endpoint requires the **orders.read** scope. The Resource Server verifies the JWT using an RSA public key and only accepts tokens with the configured issuer and audience.

Servlet filter chain configuration:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
~~~

The decoder needs to verify both the signature and critical claims. **NimbusJwtDecoder.withPublicKey(...)** verifies the RSA signature using the public key. **JwtValidators.createDefaultWithIssuer(...)** combines default timestamp validation—covering **exp** and **nbf**—with issuer validation. Audience typically requires a custom validator matching the identifier of the API protected by the Resource Server.

~~~java
private static final String ISSUER = "https://issuer.test";
private static final String AUDIENCE = "orders-api";

@Bean
JwtDecoder jwtDecoder(RSAPublicKey verificationKey) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withPublicKey(verificationKey).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains(AUDIENCE)) {
            return OAuth2TokenValidatorResult.success();
        }

        OAuth2Error error = new OAuth2Error(
            "invalid_token", "Token is missing the required audience", null);
        return OAuth2TokenValidatorResult.failure(error);
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));

    return decoder;
}
~~~

Here **https://issuer.test** is a test-only issuer value. When using a decoder configured directly with a public key, Spring simply compares the **iss** claim against the expected value; it does not need to connect to this address. This keeps tests reliable and independent of DNS, network access, or a running IdP.

If the application uses **issuer-uri** so Spring automatically discovers metadata and JWKS, that is a different flow: testing discovery/JWKS requires a local HTTP endpoint mocking the metadata and JWKS. The examples in this lesson focus on signature verification with a known public key.

## 3. Generating a Real Signed Token in Tests

The test needs to hold the private key to sign tokens and provide the matching public key to the decoder. The key pair is generated inside the test context, so each run can use a fresh pair. Never use a real production private key in tests.

You can declare a test configuration as follows. The example uses Nimbus JOSE, which is brought in transitively via Spring Security's OAuth2 JOSE dependency.

~~~java
@TestConfiguration(proxyBeanMethods = false)
class JwtTestConfiguration {

    static final String ISSUER = "https://issuer.test";
    static final String AUDIENCE = "orders-api";

    @Bean
    RSAKey testRsaKey() throws JOSEException {
        return new RSAKeyGenerator(2048)
            .keyUse(KeyUse.SIGNATURE)
            .algorithm(JWSAlgorithm.RS256)
            .keyID("test-key")
            .generate();
    }

    @Bean
    JwtEncoder testJwtEncoder(RSAKey key) {
        JWKSource<SecurityContext> jwkSource =
            new ImmutableJWKSet<>(new JWKSet(key));
        return new NimbusJwtEncoder(jwkSource);
    }

    @Bean
    @Primary
    JwtDecoder testJwtDecoder(RSAKey key) throws JOSEException {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withPublicKey(key.toRSAPublicKey()).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Token is missing the required audience", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
        return decoder;
    }
}
~~~

Here **RSAKey** contains both the public key and the private key. **JwtEncoder** uses the private key to sign the token; **JwtDecoder** only receives the public key to verify the signature. The test decoder bean is annotated with **@Primary** so the Resource Server picks the test decoder in the integration test context. If the application defines its own decoder configuration, place the test configuration in the appropriate test profile/context so the selected bean is the decoder using the test key pair.

A token-issuing helper can accept issuer, audience, scope, and issued/expiration timestamps so each test can intentionally construct the scenario under test:

~~~java
private String issueToken(
        JwtEncoder encoder,
        String issuer,
        List<String> audience,
        String scope,
        Instant issuedAt,
        Instant expiresAt) {

    JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer(issuer)
        .subject("alice")
        .audience(audience)
        .issuedAt(issuedAt)
        .expiresAt(expiresAt)
        .claim("scope", scope)
        .build();

    JwsHeader headers = JwsHeader.with(SignatureAlgorithm.RS256)
        .keyId("test-key")
        .build();

    return encoder.encode(
        JwtEncoderParameters.from(headers, claims)).getTokenValue();
}
~~~

The returned token is a signed compact JWT consisting of three dot-separated parts. The **scope** claim holds a space-delimited scope string; the default Resource Server converter maps **orders.read** to the **SCOPE_orders.read** authority.

Place the **issueToken** helper in the test class or a shared fixture class; subsequent examples call this helper to build tokens for each scenario.

## 4. Sending the Bearer Token via MockMvc

Use **@SpringBootTest** together with **@AutoConfigureMockMvc** to create a MockMvc wired with the application's Spring Security filter chain. Import the test configuration so the encoder signs tokens and the decoder verifies them with the same key pair.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import(JwtTestConfiguration.class)
class RealBearerTokenMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    JwtEncoder jwtEncoder;

    private String validToken() {
        Instant now = Instant.now();
        return issueToken(
            jwtEncoder,
            JwtTestConfiguration.ISSUER,
            List.of(JwtTestConfiguration.AUDIENCE),
            "orders.read",
            now.minusSeconds(5),
            now.plusSeconds(300));
    }

    @Test
    void acceptsSignedBearerToken() throws Exception {
        String token = validToken();

        mockMvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk());
    }
}
~~~

In the request above, the test does not call **.with(jwt())**. The header is sent through MockMvc, the Spring Security filter chain extracts the Bearer token, the decoder verifies the signature and claims, and then authorization checks the scope.

If you build MockMvc manually instead of using **@AutoConfigureMockMvc**, you must register the Spring Security filter chain on MockMvc, typically with **apply(springSecurity())**. If the filter chain is not registered in MockMvc, the test may bypass the very filters you are trying to verify.

## 5. Testing Rejected Tokens and Missing Permissions

An integration test should cover cases at both the authentication step and the authorization step. With the default Resource Server configuration, a missing or invalid token typically results in **401**; a valid token lacking the required authority results in **403**.

~~~java
@Test
void rejectsExpiredToken() throws Exception {
    Instant now = Instant.now();
    String token = issueToken(
        jwtEncoder,
        JwtTestConfiguration.ISSUER,
        List.of(JwtTestConfiguration.AUDIENCE),
        "orders.read",
        now.minusSeconds(120),
        now.minusSeconds(60));

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}

@Test
void rejectsWrongAudience() throws Exception {
    Instant now = Instant.now();
    String token = issueToken(
        jwtEncoder,
        JwtTestConfiguration.ISSUER,
        List.of("billing-api"),
        "orders.read",
        now.minusSeconds(5),
        now.plusSeconds(300));

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}

@Test
void forbidsValidTokenWithoutRequiredScope() throws Exception {
    Instant now = Instant.now();
    String token = issueToken(
        jwtEncoder,
        JwtTestConfiguration.ISSUER,
        List.of(JwtTestConfiguration.AUDIENCE),
        "orders.write",
        now.minusSeconds(5),
        now.plusSeconds(300));

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isForbidden());
}
~~~

You can add the following cases to increase coverage:

| Scenario | Typical Expected Result | Component Tested |
|---|---:|---|
| No Authorization header sent | **401** | Resource Server requires authentication |
| Expired token (**exp** in the past) | **401** | Timestamp validator |
| Mismatched **iss** | **401** | Issuer validator |
| **aud** does not contain **orders-api** | **401** | Audience validator |
| Token signed with a different private key | **401** | Signature verification against trusted public key |
| Valid token missing **orders.read** | **403** | Authority-based authorization |
| Valid token, correct audience, and has **orders.read** | **200** | Full authentication and authorization flow |

To test an invalid signature, create another encoder backed by a different RSA key pair and send a token signed by that encoder. The decoder still only holds the public key from **testRsaKey**, so it must reject the token. Do not tamper with the token payload after signing to construct this case: modifying the payload invalidates the signature too, whereas using a different key clearly demonstrates that the decoder trusts only the configured key.

When a token is rejected, inspect both the status code and the security logs to distinguish parse errors, signature failures, expiration, issuer mismatches, or audience mismatches. Do not assume every token error returns the same response message; the Resource Server usually returns a generic 401 response and logs the details server-side.

## 6. Sending the Same Token via WebTestClient

For a WebFlux application, configure the security chain using **SecurityWebFilterChain** and the reactive Resource Server:

~~~java
@Bean
SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(authorize -> authorize
            .pathMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
~~~

In WebFlux tests, the test configuration must provide a **ReactiveJwtDecoder** using the public key from the same key pair as **JwtEncoder**. You can declare the decoder in a separate test configuration:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class ReactiveJwtTestConfiguration {

    @Bean
    @Primary
    ReactiveJwtDecoder testReactiveJwtDecoder(RSAKey key) throws JOSEException {
        NimbusReactiveJwtDecoder decoder =
            NimbusReactiveJwtDecoder.withPublicKey(key.toRSAPublicKey()).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(
                JwtTestConfiguration.ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains(JwtTestConfiguration.AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Token is missing the required audience", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
        return decoder;
    }
}
~~~

Import both **JwtTestConfiguration** (which provides the RSA key and **JwtEncoder**) and **ReactiveJwtTestConfiguration** (which provides **ReactiveJwtDecoder**). Then send the token using **setBearerAuth**:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
@Import({JwtTestConfiguration.class, ReactiveJwtTestConfiguration.class})
class RealBearerTokenWebFluxTest {

    @Autowired
    WebTestClient webTestClient;

    @Autowired
    JwtEncoder jwtEncoder;

    @Test
    void acceptsSignedBearerToken() {
        Instant now = Instant.now();
        String token = issueToken(
            jwtEncoder,
            JwtTestConfiguration.ISSUER,
            List.of(JwtTestConfiguration.AUDIENCE),
            "orders.read",
            now.minusSeconds(5),
            now.plusSeconds(300));

        webTestClient.get()
            .uri("/api/orders")
            .headers(headers -> headers.setBearerAuth(token))
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

**setBearerAuth(token)** sets the **Authorization: Bearer <token>** header. The request goes through the WebFlux security web filters and **ReactiveJwtDecoder**. Cases for expired tokens, wrong issuer/audience, invalid signatures, or missing scopes can be tested similarly to the MockMvc tests.

## 7. Choosing the Right Test Type

Not every test needs to sign a token. Choose the tool based on what you need to prove:

- Use **@WithMockUser** when you need to test role/authority-based permissions or method security without depending on JWTs.
- Use **jwt()** when you need to quickly test how an endpoint handles a known set of claims/authorities.
- Use a Bearer header with a JWT signed by a test key when you need to verify the filter chain, token extraction, decoder, signature, and validators.
- Use a mock JWKS server or local issuer server when you also need to test metadata discovery, key loading, caching, or key rotation.

A test sending a real Bearer token through the filter chain is still an in-process integration test. It proves that the Resource Server handles tokens correctly according to the configured key and validators. It does not prove that an external IdP issued the token, nor does it test network connectivity to the IdP if the test uses a directly supplied public key.

## 8. Common Pitfalls

**Valid token signature but receiving 401:** check **iss**, **aud**, **exp**, **nbf**, the signing algorithm, and the public key used by the decoder. Check the system clock if the test is time-sensitive. Ensure the issuer in the token matches the issuer validator exactly, including scheme and trailing **/** if present.

**Valid token but receiving 403:** authentication succeeded, but the authority does not match the rule. With the **scope: "orders.read"** claim, the rule usually requires **SCOPE_orders.read**. If the application uses a custom **JwtGrantedAuthoritiesConverter**, the test token must match that mapping.

**Tests always return 200 even with an invalid token:** confirm the request is passing through the Spring Security filter chain and the test does not attach **.with(jwt())**, **@WithMockUser**, or another mechanism that pre-populates Authentication. Check whether MockMvc has security filters installed.

**Tests make outbound network calls:** check whether the configuration uses **issuer-uri** or a JWKS URI requiring discovery. For fixed-key signature tests, configuring the decoder directly with the test public key and issuer validator avoids calling an IdP.

**Missing Nimbus algorithms or classes:** confirm the application has the Resource Server/OAuth2 JOSE dependencies compatible with the Spring Security version in use. With Spring Boot, the dependencies are typically:

~~~gradle
implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
testImplementation("org.springframework.security:spring-security-test")
~~~

APIs and packages may vary across Spring Security lines. Use the versions managed by Spring Boot dependency management and keep all Spring Security modules on the same version.

## 9. Self-Check

1. Why does **jwt()** not prove that **BearerTokenAuthenticationFilter** extracted and verified a token?
2. Which component verifies the JWT signature, and why does the decoder only need the public key?
3. Why must a token with a valid issuer but the wrong audience still be rejected?
4. Will a token with a valid signature, issuer, audience, and timestamp that lacks **orders.read** receive a 401 or a 403? Explain.
5. When should you stand up a local JWKS server instead of configuring the decoder directly with a test public key?

Once you can answer these questions and have tests covering valid tokens, invalid tokens, and insufficient-permission cases, you have verified the path of a Bearer JWT through the Resource Server from HTTP request to authorization decision.
