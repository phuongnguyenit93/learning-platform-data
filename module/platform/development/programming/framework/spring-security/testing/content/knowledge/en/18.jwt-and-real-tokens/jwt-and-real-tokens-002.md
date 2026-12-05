# Using Independent Test Keys to Sign and Verify Tokens

When testing JWTs, tests need one key to create a signature and a public key to verify that signature. This key pair should belong exclusively to the test environment. It does not depend on the signing key of a running Identity Provider and does not use a production private key.

This setup lets tests deliberately produce valid tokens, expired tokens, tokens with a wrong issuer, or tokens signed by a different key. Tests also verify that the decoder trusts only the configured public key. The examples use RSA and RS256 with Spring Boot 3, Spring Security 6, and Nimbus JOSE.

After this lesson, you will be able to:

- Generate RSA key pairs dedicated to tests and distinguish the private key from the public key.
- Configure a JwtEncoder to sign using the test private key.
- Configure a JwtDecoder to verify using the corresponding public key.
- Prove that tokens signed with a different key pair are rejected.
- Manage key IDs, test fixtures, and key scope within a test suite.

## 1. Why Are Separate Test Keys Needed?

A digitally signed JWT consists of a header, a payload, and a signature. When creating a token, the issuer uses a private key to sign it. The Resource Server uses a trusted public key to verify the signature before accepting the claims.

In tests, we need control over both sides:

- **Signing key:** a private key used solely to generate test tokens.
- **Verification key:** the matching public key configured on the decoder under test.
- **Untrusted key:** a different key pair used to generate tokens that the decoder must reject.

Never pull production private keys, IdP secrets, or keys used in shared environments to run tests. If tests use real keys, test outcomes depend on external configuration and key lifecycles; at the same time, private keys could leak through logs, artifacts, or workspace copies.

| Key Type | Where It Is Used | Role in Tests |
|---|---|---|
| Trusted test private key | Test JwtEncoder | Signs valid JWTs |
| Trusted test public key | Application JwtDecoder in tests | Verifies signatures |
| Untrusted test private key | Secondary test encoder | Signs JWTs to test rejection cases |
| Production/IdP public key | Deployment environment | Not needed for this isolated test |

A good test does more than prove that a valid token is accepted. It must also prove that a token with identical claims signed by a different key does not pass signature verification.

## 2. Generating Dedicated RSA Key Pairs for Tests

Keys can be generated directly inside the test configuration using Nimbus JOSE. The Spring test context manages beans as singletons, so the encoder and decoder in the same context share the same stable key pair for the duration of that test run. The key generation method lives in the fixture so every encoder and decoder shares the exact same key set.

Configuration generating two independent key pairs:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class IndependentJwtTestConfiguration {

    static final String ISSUER = "https://issuer.test";
    static final String AUDIENCE = "inventory-api";

    record KeyMaterial(RSAKey trusted, RSAKey untrusted) {}

    @Bean
    KeyMaterial testKeyMaterial() throws JOSEException {
        return new KeyMaterial(
            generateSigningKey("trusted-test-key"),
            generateSigningKey("untrusted-test-key"));
    }

    private static RSAKey generateSigningKey(String keyId)
            throws JOSEException {
        return new RSAKeyGenerator(2048)
            .keyUse(KeyUse.SIGNATURE)
            .algorithm(JWSAlgorithm.RS256)
            .keyID(keyId)
            .generate();
    }
}
~~~

**trusted** and **untrusted** are two distinct RSA key pairs. Each pair has its own private key and public key. Tests use the **trusted** private key to sign valid tokens; the decoder receives only the **trusted** public key. The **untrusted** pair is kept to mint forged tokens in negative tests.

The keys are generated when Spring creates the test context. This means token strings may differ across test runs, yet tests remain deterministic because signing and verification always use the same fixture. Do not assert that the entire JWT string equals a hardcoded value; assert on status codes, claims, or decoded output instead.

## 3. Creating a JwtEncoder Using Only the Test Private Key

**NimbusJwtEncoder** requires a **JWKSource**. With the fixture above, create two separate encoders: the trusted encoder uses the **trusted** private key; the other encoder uses the **untrusted** private key.

~~~java
private static JwtEncoder encoderFor(RSAKey signingKey) {
    JWKSource<SecurityContext> jwkSource =
        new ImmutableJWKSet<>(new JWKSet(signingKey));
    return new NimbusJwtEncoder(jwkSource);
}

@Bean("trustedTestJwtEncoder")
JwtEncoder trustedTestJwtEncoder(KeyMaterial keys) {
    return encoderFor(keys.trusted());
}

@Bean("untrustedTestJwtEncoder")
JwtEncoder untrustedTestJwtEncoder(KeyMaterial keys) {
    return encoderFor(keys.untrusted());
}
~~~

These **@Bean** methods are declared inside **IndependentJwtTestConfiguration**. The **JWKSet** holds the signing keys, including the private key within the test process. Only inject the encoders into tests that issue tokens; never include test private keys or test signing encoders in production application configuration.

When building the **JwsHeader**, the algorithm must match the key's algorithm:

~~~java
private static String issueToken(
        JwtEncoder encoder,
        String keyId,
        String scope,
        Instant expiresAt) {

    Instant now = Instant.now();

    JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer(IndependentJwtTestConfiguration.ISSUER)
        .subject("test-user")
        .audience(List.of(IndependentJwtTestConfiguration.AUDIENCE))
        .issuedAt(now.minusSeconds(5))
        .expiresAt(expiresAt)
        .claim("scope", scope)
        .build();

    JwsHeader headers = JwsHeader.with(SignatureAlgorithm.RS256)
        .keyId(keyId)
        .build();

    return encoder.encode(
        JwtEncoderParameters.from(headers, claims)).getTokenValue();
}
~~~

The **keyId** parameter lets the token header indicate the identifier of the key that signed it. For example, tokens created with **trustedTestJwtEncoder** use **trusted-test-key**; tokens from the other encoder use **untrusted-test-key**.

Place the **issueToken** helper in the test class or a test helper class. The tests in later sections call this helper to generate tokens from the respective encoder.

**kid** is not a secret, nor does it by itself make a token trustworthy. It is an identifier that helps the system select a candidate key from a configured key set. The signature must still verify successfully against a public key belonging to the trusted key set.

## 4. Configuring JwtDecoder to Trust Only the Matching Public Key

The test decoder receives the public key from **trusted**. Do not pass the private key into the decoder. Beyond the signature, validators must check issuer, expiration, and audience so the test reflects the Resource Server's acceptance criteria.

~~~java
@Bean
@Primary
JwtDecoder testJwtDecoder(KeyMaterial keys) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withPublicKey(
            keys.trusted().toRSAPublicKey()).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains(AUDIENCE)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Token is not intended for inventory-api",
                    null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));

    return decoder;
}
~~~

**NimbusJwtDecoder.withPublicKey(...)** configures the signature verification key. **JwtValidators.createDefaultWithIssuer(...)** validates the issuer and default timing checks such as **exp** and **nbf**. The audience validator ensures the token was issued for the intended API.

**@Primary** helps the Resource Server choose the test decoder when the context contains multiple beans of the same type. If the application already declares its own decoder or has multiple security configurations, make sure the filter chain under test actually receives this test bean. You can use **@Import(IndependentJwtTestConfiguration.class)** in the test context and check bean wiring according to how the application builds its Resource Server.

Do not use **@Primary** as a substitute for understanding your configuration. If the application constructs **JwtDecoder** inline in the DSL or uses a qualified bean, adjust the test configuration to replace the exact decoder used by the filter chain.

## 5. Proving That Tokens Signed with the Right Key Are Accepted

Integration tests can import the test key configuration and send tokens in the Bearer header. Example using MockMvc:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import(IndependentJwtTestConfiguration.class)
class IndependentSigningKeyMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    @Qualifier("trustedTestJwtEncoder")
    JwtEncoder trustedEncoder;

    @Autowired
    @Qualifier("untrustedTestJwtEncoder")
    JwtEncoder untrustedEncoder;

    private String trustedToken() {
        return issueToken(
            trustedEncoder,
            "trusted-test-key",
            "inventory.read",
            Instant.now().plusSeconds(300));
    }

    private String untrustedToken() {
        return issueToken(
            untrustedEncoder,
            "untrusted-test-key",
            "inventory.read",
            Instant.now().plusSeconds(300));
    }

    @Test
    void acceptsTokenSignedByTrustedTestKey() throws Exception {
        mockMvc.perform(get("/api/inventory")
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + trustedToken()))
            .andExpect(status().isOk());
    }
}
~~~

The request sends a compact JWT over HTTP. The Resource Server extracts the token from the Bearer header, invokes the decoder, verifies the signature using the **trusted** public key, checks the claims, and only then applies authorization rules. This test exercises the authentication configuration attached to the application's filter chain.

The endpoint in the example should be configured to require the **inventory.read** scope, for instance:

~~~java
.requestMatchers("/api/inventory/**")
    .hasAuthority("SCOPE_inventory.read")
~~~

The **scope** claim contains **inventory.read**; the Resource Server's default converter maps it to the **SCOPE_inventory.read** authority.

The examples use **MockMvc**, **JwtEncoder**, **JwtDecoder**, and Nimbus classes. Ensure the project includes the Spring Boot OAuth2 Resource Server starter for the required JOSE/Resource Server APIs, along with **spring-security-test** for Spring Security testing utilities.

## 6. Proving That Tokens from Another Key Are Rejected

The next token has the exact same issuer, subject, audience, expiration, and scope as the valid token. The difference lies in the private key that signed the token. Because the decoder only holds the **trusted** public key, a signature from **untrusted** cannot be verified.

~~~java
@Test
void rejectsTokenSignedByUntrustedTestKey() throws Exception {
    mockMvc.perform(get("/api/inventory")
            .header(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + untrustedToken()))
        .andExpect(status().isUnauthorized());
}
~~~

The **401 Unauthorized** result shows that the request was rejected at the token authentication step. This is an important test to guard against a decoder configuration that accidentally trusts the wrong key or skips signature verification.

You can add direct decode tests to test the decoder layer independently of HTTP:

~~~java
@Autowired
JwtDecoder jwtDecoder;

@Test
void decoderAcceptsTrustedSignature() {
    Jwt decoded = jwtDecoder.decode(trustedToken());

    assertThat(decoded.getSubject()).isEqualTo("test-user");
    assertThat(decoded.getAudience())
        .contains(IndependentJwtTestConfiguration.AUDIENCE);
}

@Test
void decoderRejectsSignatureFromAnotherKey() {
    assertThatThrownBy(() -> jwtDecoder.decode(untrustedToken()))
        .isInstanceOf(JwtException.class);
}
~~~

Direct decode tests isolate failures at the token verification step. MockMvc tests confirm that the same decoder configuration works through the HTTP filter chain. These two test levels answer different questions and can coexist in the same test suite.

## 7. Key and Claim Test Matrix

Keep the trusted public key fixed in the decoder, then vary one token attribute at a time to know precisely which condition is under test.

| Test Token | Signature | Claims | Expected Verification Result |
|---|---|---|---|
| Signed with **trusted** private key | Valid | Correct issuer, audience, expiration | Succeeds |
| Signed with **untrusted** private key | Cannot be verified with trusted public key | Remaining claims valid | **401** |
| Signed with **trusted** | Valid | Wrong issuer | **401** |
| Signed with **trusted** | Valid | Wrong audience | **401** |
| Signed with **trusted** | Valid | Expired token | **401** |
| Signed with **trusted** | Valid | Missing required scope | **403** |

This table separates authentication from authorization. An invalid signature or authentication claim causes the decoder to reject the token, and the Resource Server typically returns **401**. A valid token lacking the appropriate authority passes authentication and is then denied at the authorization step with **403**.

When testing wrong issuer or audience values, continue using the **trusted** key's encoder and change only the claim under test. That way, the test does not accidentally fail on an invalid signature before reaching the relevant validator.

## 8. Reusing the Same Fixture with WebTestClient

Test key pairs do not depend on the Servlet API. For WebFlux, you can configure **NimbusReactiveJwtDecoder** with the **trusted** public key, use the same **JwtEncoder** to issue tokens, and send them via **setBearerAuth**.

~~~java
@Bean
@Primary
ReactiveJwtDecoder testReactiveJwtDecoder(KeyMaterial keys) {
    NimbusReactiveJwtDecoder decoder =
        NimbusReactiveJwtDecoder.withPublicKey(
            keys.trusted().toRSAPublicKey()).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains(AUDIENCE)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token"));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));

    return decoder;
}
~~~

Test sending the token:

~~~java
webTestClient.get()
    .uri("/api/inventory")
    .headers(headers -> headers.setBearerAuth(trustedToken()))
    .exchange()
    .expectStatus().isOk();
~~~

To test the untrusted-key case, replace the token with the result of **untrustedToken()** and expect **401**. Import the same **KeyMaterial** and test encoders into the WebFlux test context; only the decoder used by the reactive Resource Server differs.

## 9. When to Generate Keys Dynamically vs. Using Fixed Fixtures?

Generating keys with **RSAKeyGenerator** in the test context is appropriate when tests only need to verify signing and verification behavior. Tests do not need an identical JWT string across runs, and no private key has to be committed to the repository.

Some systems need cross-process interoperability tests or need to test key rotation by **kid**. In those cases, you can store a test-dedicated PEM pair in **src/test/resources**, following these rules:

- The private key is used only in tests and can live alongside test source code as long as it is never used in real environments.
- The matching public key is loaded into the decoder or a test JWKS server.
- Never copy production private keys, staging keys, or IdP secrets into test resources.
- You can include a second key pair to test tokens signed by an untrusted key.
- If tests verify JWKS rotation, test both key selection by **kid** and signature verification using the corresponding public key.

Fixed keys allow fixtures to be shared across multiple processes, but they require careful management so they are never mistaken for operational keys. Dynamically generated keys are simpler and usually sufficient for tests within a single Spring context.

## 10. Common Pitfalls

**Encoder and decoder use two different key pairs:** the token is signed successfully, but the decoder cannot verify the signature. Check whether the fixture supplies **trusted** to both the encoder and decoder.

**Decoder accidentally receives the private key:** the decoder only needs the public key. Use **toRSAPublicKey()** when configuring the decoder to keep the boundary between signing and verification explicit.

**Wrong-key token test still returns 200:** check whether the request goes through the real filter chain; ensure **jwt()**, **@WithMockUser**, or a pre-built Authentication is not attached. Inspect which decoder the Resource Server actually uses.

**Both encoders share the same key:** the test can no longer prove rejection of a different key. Generate two independent RSA key pairs and assign distinct **kid** values for readable logs.

**Token gets 401 despite correct signature:** check **iss**, **aud**, **exp**, **nbf**, the header algorithm, and the validators attached to the decoder. Make sure test timing does not expire the token before the request is sent.

**Confusing kid with authentication:** **kid** only helps locate a candidate key. A token is valid only when its signature verifies against a public key present in the key set trusted by the Resource Server.

## 11. Self-Check

1. Why must the private key used to sign test tokens be independent of the production private key?
2. Does a decoder need the public key or the private key to verify an RSA signature?
3. Why must a token with identical claims signed by the **untrusted** key still be rejected?
4. Is **kid** alone enough to prove a token is trustworthy? Explain.
5. When should you generate keys dynamically in the test context, and when do you need fixed PEM fixtures?
6. If a test returns **403**, how does that differ from when the decoder rejects the signature and returns **401**?

When your tests can mint tokens with a dedicated private key, verify them with the corresponding public key, and reject tokens from a different key pair, you have verified the trust boundary of JWT signatures in Spring Security Testing.
