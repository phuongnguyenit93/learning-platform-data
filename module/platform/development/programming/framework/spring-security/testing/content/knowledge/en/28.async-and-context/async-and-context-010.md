# Virtual Time for Reactor Timers Differs from the Clock Used to Verify Token Expiration

In Spring Security Reactive testing, two similar-sounding questions belong to **two completely different time mechanisms**:

1. "What will a Reactor chain using `delay`, `timeout`, or `retryWhen` do after 10 minutes?" — tested with Reactor's **virtual time**, typically via `StepVerifier.withVirtualTime(...)`.
2. "Has this JWT expired per its `exp` claim, or is it not yet valid per `nbf`?" — tested with the **`java.time.Clock` used by the JWT validator**, along with clock skew policy and other validators.

Calling `thenAwait(Duration.ofHours(2))` in `StepVerifier` **does not mean the system clock or Spring Security's clock moved forward by two hours**. A passing test with `StepVerifier.withVirtualTime(...)` does not prove an expired token will be rejected. Conversely, `Clock.fixed(...)` makes JWT expiration tests deterministic, yet does not make `Mono.delay(...)` fire immediately.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, combining HTTP authentication/authorization testing via `WebTestClient`, `SecurityContext`, JWT/OAuth2/opaque tokens with testing asynchronous flows via Reactor. Its goal is choosing **the right kind of clock for each responsibility**, avoiding tests that mock timers while drawing false conclusions about token validity.

## 1. Overview: Two Independent Time Axes

```mermaid
flowchart TD
    T["A Spring Security Reactive test"] --> V["Axis A: Reactor Scheduler time"]
    T --> C["Axis B: Security validator wall/clock time"]

    V --> S["VirtualTimeScheduler"]
    S --> D["Mono.delay / delayElement / timeout / retryWhen"]
    D --> P["StepVerifier: thenAwait, expectNoEvent"]

    C --> CLOCK["java.time.Clock"]
    CLOCK --> VAL["JwtTimestampValidator"]
    VAL --> EXP["Check exp / nbf, clock skew"]
    EXP --> DEC["NimbusReactiveJwtDecoder / Resource Server"]

    P -. "Does not automatically alter" .-> CLOCK
    CLOCK -. "Does not automatically advance" .-> S
```

| Concept | Where does time come from? | What alters it in tests? | Meaning |
| --- | --- | --- | --- |
| `Mono.delay(Duration)` | Reactor `Scheduler` | `VirtualTimeScheduler`, `StepVerifier.withVirtualTime` | When the publisher emits its signal |
| `Flux.interval(Duration)` | Reactor `Scheduler` | Virtual time | When periodic ticks occur |
| `Mono.timeout(Duration)` | Reactor scheduler for timeout | Virtual time | When `TimeoutException` is emitted |
| `retryWhen(Retry.fixedDelay(...))` | Scheduler used by retry strategy | Virtual time when scheduler is wired properly | When retry attempts occur |
| `JwtTimestampValidator` | Validator's `Clock` | `setClock(Clock)` | Whether `exp`/`nbf` are valid "now" |
| `JwtValidators.createDefault...` | Active validators; timestamps normally use system clock | Configure validator/Clock per version | Token validation policy |
| `Instant.now()` in arbitrary code | System clock (when no `Clock` is passed) | Inject `Clock` into code instead of calling directly | Point in time of application logic |
| Opaque token `active` state | Introspection endpoint / provider | Stub HTTP endpoint or test environment | Whether token is still active per authority |
| OAuth2 authorized-client expiration | OAuth2 client provider's clock/policy | Matching provider test seam/clock | Whether to reuse, refresh, or fetch a new token |

Key point to remember: **virtual time does not mean "every clock in the JVM is virtual"**. It replaces how a set of Reactor schedulers schedules tasks; `Clock.systemUTC()`, `System.currentTimeMillis()`, JWT claims, other HTTP servers, and Authorization Servers do not advance with it.

## 2. Example Environment Setup

Uses Java 17+, Reactor, Spring Boot 3.x, Spring Security, and JUnit 5. Examples are split into **Reactor timing unit tests**, **JWT validator unit tests**, and **Reactive Resource Server integration tests**. Do not cram everything into one test class if bean setups differ.

Typical Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

`spring-boot-starter-test` normally brings `reactor-test` in a Spring Boot WebFlux project; if your project's dependency management does not include it, declare `testImplementation 'io.projectreactor:reactor-test'` per your BOM. In test code, use:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
```

Static imports from AssertJ, Mockito, Spring Security, and JUnit are added in each test class. `reactor-test` is not a security API: it tests publisher signal emission progress.

## 3. Using StepVerifier.withVirtualTime for Its Intended Purpose

A naive test like this will wait in real wall time:

```java
@Test
void delayedSignalUsingWallTime() {
    StepVerifier.create(
            Mono.delay(Duration.ofMinutes(10))
                .map(tick -> "ready")
        )
        .expectNext("ready")
        .verifyComplete();
}
```

In practice you do not want a CI test running for 10 minutes. Virtual time fast-forwards scheduler time directly inside the test:

```java
@Test
void reactorDelayRunsWithVirtualTime() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofMinutes(10))
                .map(tick -> "ready")
        )
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(9))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("ready")
        .verifyComplete();
}
```

`withVirtualTime` accepts a **`Supplier<Publisher<?>>`**, not a pre-built publisher. The supplier runs after the test installs the virtual scheduler, so `Mono.delay(...)` uses the virtual scheduler instead of capturing a real scheduler beforehand.

Explanation:

- `expectSubscription()` confirms subscription before waiting for subsequent signals. Do not call `expectNoEvent(...)` before receiving the subscription unless you want to trip on the `onSubscribe` signal.
- `expectNoEvent(9 minutes)` verifies no premature `onNext`/`onComplete` occurred.
- `thenAwait(1 minute)` advances virtual time without waiting one real clock minute.
- `expectNext("ready")` and `verifyComplete()` prove the logic emits after 10 total minutes of virtual time.

This is solid evidence for **Reactor timer mechanics**, not evidence that a JWT expires after 10 minutes.

### 3.1. Testing Timeouts and Retries

Timeout example:

```java
@Test
void timeoutUsesReactorVirtualClock() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofMinutes(5))
        )
        .expectSubscription()
        .thenAwait(Duration.ofMinutes(5))
        .expectError(TimeoutException.class)
        .verify();
}
```

Fixed-backoff retry example:

```java
@Test
void retryDelayUsesVirtualTime() {
    AtomicInteger attempts = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                attempts.incrementAndGet();
                return Mono.<String>error(
                    new IllegalStateException("Temporary failure")
                );
            }).retryWhen(
                Retry.fixedDelay(2, Duration.ofSeconds(30))
            )
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(60))
        .expectErrorMatches(ex ->
            Exceptions.isRetryExhausted(ex)
                && ex.getCause() instanceof IllegalStateException
        )
        .verify();

    assertThat(attempts.get()).isEqualTo(3);
}
```

The second test expects one initial subscription and **two retries**. Once retries are exhausted, Reactor emits a *retry exhausted* error wrapping the original `IllegalStateException`, so the test uses `Exceptions.isRetryExhausted(...)` (in `reactor.core.Exceptions`) rather than expecting the raw error directly. The 30-second interval between attempts is fast-forwarded by the virtual scheduler. When using `Retry.backoff(...)`, jitter can make exact timing non-deterministic; if testing exact timestamps, configure transparent backoff/jitter or use `Retry.fixedDelay`.

**Note:** schedulers created outside the supplier, publishers already subscribed before the test, `ScheduledExecutorService`, `Thread.sleep`, network timeouts, and non-Reactor clocks may still run in wall time. Do not treat virtual time as "freezing" the entire system.

## 4. JWT Expiration Uses Clock, Not VirtualTimeScheduler

In JWTs, the `exp` and `nbf` claims represent absolute points in time, typically encoded as NumericDate. Spring Security provides `JwtTimestampValidator` to evaluate those timestamps against a `Clock` and an allowed clock skew.

- `exp` (*expiration time*): token is no longer valid after passing the expiration instant, accounting for policy clock skew.
- `nbf` (*not before*): token cannot be used before its validity start instant, also accounting for clock skew.
- `iat` (*issued at*): issuance time. **Do not assume having `iat` implies a TTL check**; if the app requires limiting token age by `iat`, configure a matching validator/policy.

### 4.1. Unit Testing JwtTimestampValidator with a Fixed Clock

This test has nothing to do with Reactor schedulers and needs no `WebTestClient`. It demonstrates the exact token-expiration verification mechanism.

```java
class JwtTimestampValidatorClockTest {

    private static final Instant T0 =
        Instant.parse("2026-11-25T09:00:00Z");

    private static Jwt jwt(
            Instant notBefore,
            Instant expiresAt) {

        return Jwt.withTokenValue("fixture-not-a-signed-jwt")
            .header("alg", "RS256")
            .subject("alice")
            .issuedAt(T0.minusSeconds(3600))
            .notBefore(notBefore)
            .expiresAt(expiresAt)
            .build();
    }

    private static JwtTimestampValidator validatorAt(Instant instant) {
        JwtTimestampValidator validator =
            new JwtTimestampValidator(Duration.ZERO);

        validator.setClock(Clock.fixed(instant, ZoneOffset.UTC));
        return validator;
    }

    @Test
    void tokenWithExpiryInTheFutureIsAccepted() {
        Jwt token = jwt(
            T0.minusSeconds(60),
            T0.plusSeconds(30)
        );

        assertThat(validatorAt(T0).validate(token).hasErrors())
            .isFalse();
    }

    @Test
    void expiredTokenIsRejectedByFixedClock() {
        Jwt token = jwt(
            T0.minusSeconds(3600),
            T0.minusSeconds(30)
        );

        assertThat(validatorAt(T0).validate(token).hasErrors())
            .isTrue();
    }

    @Test
    void notBeforeInTheFutureIsRejected() {
        Jwt token = jwt(
            T0.plusSeconds(120),
            T0.plusSeconds(3600)
        );

        assertThat(validatorAt(T0).validate(token).hasErrors())
            .isTrue();
    }

    @Test
    void advancingInjectedClockChangesValidationResult() {
        Jwt token = jwt(
            T0.minusSeconds(60),
            T0.plusSeconds(30)
        );

        assertThat(validatorAt(T0).validate(token).hasErrors())
            .isFalse();

        assertThat(
            validatorAt(T0.plusSeconds(90))
                .validate(token)
                .hasErrors()
        ).isTrue();
    }
}
```

In this unit test, `Jwt` is constructed directly with `Jwt.withTokenValue(...)` because the goal **is solely testing `JwtTimestampValidator`**. The string `fixture-not-a-signed-jwt` has no real signature; this test does not check JWS signatures. To verify both signatures and claims, use a real decoder as in section 7.

Using `Duration.ZERO` for clock skew cleanly separates boundaries. Spring Security may allow a default clock skew (often 60 seconds, depending on config/version). Avoid creating a token expired only a few seconds in the past and expecting `401` if the production validator still allows skew. In boundary-hugging tests, state the skew policy explicitly; to avoid edge differences at **the exact second matching `exp`**, the example uses timestamps spaced away from boundaries.

### 4.2. Why Doesn't Clock.fixed() Make Timers Fire Immediately?

`Clock.fixed(T0, UTC)` always returns `T0` when calling `clock.instant()`. It does not advance with wall time or virtual time. Similarly, `Clock.offset(base, duration)` represents a base clock shifted by an offset rather than altering Reactor scheduling.

Therefore:

- To test **when a publisher completes**: control the `Scheduler`.
- To test **whether a token is valid at a given Instant**: control the validator's `Clock`.
- To test **both**: control *both components explicitly*.

## 5. Demonstrating the Trap: Advancing Virtual Time Yet JWT Remains Valid

This example is especially instructive because it can lead to false conclusions if you only look at a passing test.

```java
@Test
void twoHoursOfVirtualTimeDoNotExpireJwtByThemselves() {
    Instant t0 = Instant.parse("2026-11-25T09:00:00Z");

    Jwt token = Jwt.withTokenValue("fixture")
        .header("alg", "RS256")
        .subject("alice")
        .expiresAt(t0.plusSeconds(60))
        .build();

    JwtTimestampValidator validator =
        new JwtTimestampValidator(Duration.ZERO);

    validator.setClock(Clock.fixed(t0, ZoneOffset.UTC));

    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofHours(2))
                .map(unused -> validator.validate(token).hasErrors())
        )
        .expectSubscription()
        .thenAwait(Duration.ofHours(2))
        .expectNext(false) // JWT is still valid under Clock.fixed(t0).
        .verifyComplete();
}
```

Even though `Mono.delay` "elapsed" two hours of virtual time, `JwtTimestampValidator` still reads `T0` from `Clock.fixed`. The token expires at `T0 + 60 seconds`, so it is **still considered unexpired by that clock**.

This example deliberately verifies the independence of the two clocks; it is **not how you write a test to verify expiration**. To verify expiration, have the validator read a `Clock` positioned past `exp`:

```java
Instant afterExpiry = t0.plusSeconds(61);

JwtTimestampValidator validatorAfterExpiry =
    new JwtTimestampValidator(Duration.ZERO);
validatorAfterExpiry.setClock(
    Clock.fixed(afterExpiry, ZoneOffset.UTC)
);

assertThat(
    validatorAfterExpiry.validate(token).hasErrors()
).isTrue();
```

Another variant uses an adjustable test `Clock` and sets a new value before subscribing. If you do that, manage thread safety when multiple subscriptions or tests run in parallel; never use a mutable static clock shared across the entire suite.

**Never equate `thenAwait(2 hours)` with `clock.instant().plus(2 hours)`.** This is the core distinction of the lesson.

## 6. Clock Skew and Token Time Boundaries

Token issuers, Resource Servers, and test machines can have slight clock drift. `JwtTimestampValidator` supports `clockSkew` to avoid rejecting a valid token over tiny clock differences.

Example allowing 60 seconds of skew:

```java
JwtTimestampValidator withSkew =
    new JwtTimestampValidator(Duration.ofSeconds(60));
withSkew.setClock(Clock.fixed(T0, ZoneOffset.UTC));
```

When writing tests:

| Token | Inspection `Clock` | Clock skew | Expected conclusion |
| --- | --- | --- | --- |
| `exp = T0 + 5 minutes` | `T0` | 0 | Valid per `exp` |
| `exp = T0 - 5 minutes` | `T0` | 0 or 60 seconds | Expired |
| `exp = T0 - 30 seconds` | `T0` | 60 seconds | May be accepted within skew window |
| `nbf = T0 + 5 minutes` | `T0` | 0 or 60 seconds | Not yet valid |
| `nbf = T0 + 30 seconds` | `T0` | 60 seconds | May be accepted within skew window |
| Missing `exp` | `T0` | Any | Cannot assume token has a TTL unless validator/policy requires the claim |

When policy mandates `exp`/`nbf`, you need **a dedicated validator checking claim presence** if the default implementation only checks claims when present. Never treat "missing `exp` still passes" as safe business behavior; that can be a policy configuration gap.

If the API requires issuer, audience, token type, or max token age, add matching validators. Adjusting `Clock` only tests time checks; it **does not replace** identity, signature, issuer, or audience checks.

### 6.1. Do Not Alter Production Skew Just to Make Tests Pass

If production allows 60 seconds of skew and a test uses `Duration.ZERO`, state clearly that the test checks **an experimental test policy**. Add separate tests using the exact production configuration to verify real skew boundaries.

The real-decoder test in section 7 uses `Duration.ZERO` to clearly highlight the effect of `Clock.fixed`. When adapting it to a project, replace it with the production-approved skew and write tests both inside and outside the threshold.

## 7. Verifying JWT Expiration Over HTTP with a Real Decoder and WebTestClient

Unit testing `JwtTimestampValidator` proves the validator respects `Clock`. Yet a Spring Security API must also accept the Bearer header, parse the JWT, verify the signature, invoke validators, and enforce authorization. To test the full path, use a **real signed JWT + real `NimbusReactiveJwtDecoder` + `WebTestClient`**.

The snippets below describe a **dedicated test application context**, without using `mockJwt()` or `@WithMockUser` in cryptographic verification cases.

### 7.1. Sample Controller and SecurityWebFilterChain

```java
@RestController
class TimeProbeController {

    @GetMapping("/api/time-probe")
    Mono<Map<String, String>> current(
            @AuthenticationPrincipal Jwt jwt) {

        return Mono.just(Map.of(
            "subject", jwt.getSubject(),
            "result", "authorized"
        ));
    }
}

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class JwtTimeSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/time-probe")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

With standard Resource Server JWT configuration, `scope: "reports.read"` maps to `SCOPE_reports.read`. If the app uses a custom converter or multiple security chains, integration tests must load the matching production chain and converter.

### 7.2. Creating a Test-Only ReactiveJwtDecoder Using a Fixed Clock

Place the test class under a WebFlux application context containing `TimeProbeController` and `JwtTimeSecurityConfig`, or `@Import` both into an appropriate test context. Example using a Spring Boot application containing them:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
@Import(JwtExpirationHttpIT.TestDecoderConfig.class)
class JwtExpirationHttpIT {

    private static final Instant T0 =
        Instant.parse("2026-11-25T09:00:00Z");

    private static final String ISSUER =
        "https://issuer.example.test";

    private static final KeyPair TRUSTED_KEYS = newRsaKeyPair();

    @Autowired
    WebTestClient http;

    @TestConfiguration
    static class TestDecoderConfig {

        @Bean
        @Primary
        ReactiveJwtDecoder decoderForTest() {
            NimbusReactiveJwtDecoder decoder =
                NimbusReactiveJwtDecoder.withPublicKey(
                    (RSAPublicKey) TRUSTED_KEYS.getPublic()
                ).build();

            JwtTimestampValidator timestamp =
                new JwtTimestampValidator(Duration.ZERO);
            timestamp.setClock(
                Clock.fixed(T0, ZoneOffset.UTC)
            );

            decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    timestamp,
                    new JwtIssuerValidator(ISSUER)
                )
            );

            return decoder;
        }
    }

    private static KeyPair newRsaKeyPair() {
        try {
            KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(ex);
        }
    }

    // Token signing helper and @Test methods live in the same class.
}
```

`JwtTimestampValidator.setClock(...)` controls "now" for claim verification. `NimbusReactiveJwtDecoder.withPublicKey(...)` controls JWS signature verification. These steps are **separate** and both remain real in the integration test.

This example replaced the default validator set with a `DelegatingOAuth2TokenValidator` containing timestamp and issuer. This is an **intentional illustrative configuration**; in a real project, when calling `setJwtValidator(...)` you must preserve/restore **all required validators** (audience, token type, max age, custom constraints) so no production rule is accidentally dropped. `@Primary` does not override a decoder pinned directly on another filter chain; with custom beans/DSLs, isolate the test context or import the matching config.

### 7.3. Creating a Real RSA-Signed Compact JWT

Nimbus JOSE + JWT can build a `SignedJWT` and sign it with a test private key. Never use a production private key, and never log real tokens.

```java
private static String signedJwt(
        PrivateKey privateKey,
        Instant notBefore,
        Instant expiresAt,
        String scope) throws JOSEException {

    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .issuer(ISSUER)
        .subject("alice")
        .issueTime(Date.from(T0.minusSeconds(60)))
        .notBeforeTime(Date.from(notBefore))
        .expirationTime(Date.from(expiresAt))
        .claim("scope", scope)
        .build();

    SignedJWT signed = new SignedJWT(
        new JWSHeader.Builder(JWSAlgorithm.RS256)
            .type(JOSEObjectType.JWT)
            .build(),
        claims
    );

    signed.sign(new RSASSASigner(
        (RSAPrivateKey) privateKey
    ));

    return signed.serialize();
}
```

The `signedJwt` helper lives inside `JwtExpirationHttpIT` from section 7.2. `SignedJWT.serialize()` returns the compact `header.payload.signature` string; the signature is valid when the test uses `TRUSTED_KEYS.getPrivate()`.

### 7.4. Valid, Expired, Not-Yet-Valid, and Unauthorized Cases

```java
@Test
void signedJwtWithFutureExpiryIsAccepted() throws Exception {
    String token = signedJwt(
        TRUSTED_KEYS.getPrivate(),
        T0.minusSeconds(60),
        T0.plusSeconds(300),
        "reports.read"
    );

    http.get()
        .uri("/api/time-probe")
        .headers(h -> h.setBearerAuth(token))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.subject").isEqualTo("alice");
}

@Test
void expiredSignedJwtIsRejectedWith401() throws Exception {
    String token = signedJwt(
        TRUSTED_KEYS.getPrivate(),
        T0.minusSeconds(3600),
        T0.minusSeconds(120),
        "reports.read"
    );

    http.get()
        .uri("/api/time-probe")
        .headers(h -> h.setBearerAuth(token))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void notBeforeInFutureIsRejectedWith401() throws Exception {
    String token = signedJwt(
        TRUSTED_KEYS.getPrivate(),
        T0.plusSeconds(120),
        T0.plusSeconds(3600),
        "reports.read"
    );

    http.get()
        .uri("/api/time-probe")
        .headers(h -> h.setBearerAuth(token))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void validJwtWithoutReadScopeGets403() throws Exception {
    String token = signedJwt(
        TRUSTED_KEYS.getPrivate(),
        T0.minusSeconds(60),
        T0.plusSeconds(300),
        "inventory.read"
    );

    http.get()
        .uri("/api/time-probe")
        .headers(h -> h.setBearerAuth(token))
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void signatureFromUntrustedKeyGets401() throws Exception {
    KeyPair untrusted = newRsaKeyPair();

    String token = signedJwt(
        untrusted.getPrivate(),
        T0.minusSeconds(60),
        T0.plusSeconds(300),
        "reports.read"
    );

    http.get()
        .uri("/api/time-probe")
        .headers(h -> h.setBearerAuth(token))
        .exchange()
        .expectStatus().isUnauthorized();
}
```

What this test suite proves:

- `200`: the token has a signature matching the public key, passed configured timestamp/issuer validators, and has the required scope.
- `401` with old `exp`: the token was rejected by the decoder/timestamp validator. The result does **not** rely on virtual time.
- `401` with future `nbf`: the token has not reached its valid start time.
- `403` with wrong scope: the token passed authentication yet failed authorization.
- `401` with untrusted key: JWS signature verification was genuinely exercised.

These tests do not prove production OAuth2 Authorization Server issuance, JWKS rotation, or issuer discovery. They verify **a test-trusted public key** and the validators configured in tests. To test `jwk-set-uri`, `kid`, caching, and key rotation, write separate tests with a mock JWKS HTTP server.

### 7.5. Do Not Use Instant.now() in Fixed-Expiration Verification Tests

If a test tries to create a token like this:

```java
Instant expiry = Instant.now().plusMillis(50);
String token = signWithExpiry(expiry);
```

outcomes can vary with CI runners, system load, schedulers, network latency, and clock skew. In the integration example above, tokens use an explicit `T0` and the decoder also uses `Clock.fixed(T0)`; thus the test runs identically today or next month.

**Attention:** other logic in the application might still use `Clock.systemUTC()` and ignore the test Clock. Tests must verify the decoder is actually wired with the controlled `Clock`; never assume merely defining `@Bean Clock` makes Spring Security use that bean automatically.

## 8. mockJwt() Does Not Replace Token Expiration Tests

At the policy-testing layer, `mockJwt()` is very useful:

```java
client.mutateWith(mockJwt()
        .jwt(jwt -> jwt
            .claim("sub", "alice")
            .claim("scope", "reports.read")
            .expiresAt(Instant.parse("2020-01-01T00:00:00Z"))
        )
        .authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")
        )
    )
    .get()
    .uri("/api/time-probe")
    .exchange()
    .expectStatus().isOk();
```

This is an example **in an in-process WebFlux test with `springSecurity()` applied**. It can return `200` even though `exp` is in the past, because `mockJwt()` builds a fake `JwtAuthenticationToken` and **does not invoke `ReactiveJwtDecoder`/`JwtTimestampValidator` to validate the token**.

Never conclude from this test that the production API accepts expired tokens. The test above only verifies authorization when principal and authorities are pre-supplied.

To test that the Resource Server reads the Bearer header and invokes the decoder interface without cryptographic verification, you can mock `ReactiveJwtDecoder`:

```java
when(decoder.decode("raw-fixture"))
    .thenReturn(Mono.just(jwtFromFixture));

client.get()
    .uri("/api/time-probe")
    .headers(h -> h.setBearerAuth("raw-fixture"))
    .exchange()
    .expectStatus().isOk();

verify(decoder).decode("raw-fixture");
```

This test level sits between `mockJwt()` and a real decoder. Mockito can return a `Jwt` with any arbitrary `exp`, so this test still **does not prove the validator checked expiration**. Use the real decoder and signed JWT cases from section 7 when you need evidence of expiration verification.

## 9. API Timeouts and Token Expiration Are Two Different Error Types

Suppose an endpoint calls a downstream API in a Reactive pipeline with a timeout:

```java
Mono<Report> loadReport() {
    return downstream.fetch()
        .timeout(Duration.ofSeconds(3));
}
```

`timeout(3 seconds)` reflects **waiting time for the publisher's completion signal**. When exceeded, it emits `TimeoutException` (or takes a designed fallback). JWT expiration reflects **the moment a token is no longer valid for authentication**. These two conditions are not equivalent.

| Phenomenon | Checking mechanism | Appropriate test |
| --- | --- | --- |
| Downstream emits no data within 3 seconds | Reactor `timeout` | `StepVerifier.withVirtualTime` |
| Retry after 30 seconds | Reactor `retryWhen` + scheduler | Virtual time and assert retry count |
| Token expired per `exp` | `JwtTimestampValidator` with `Clock` | Fixed/adjustable Clock and negative tests |
| Token before `nbf` | JWT timestamp validator | Clock before/after `nbf` |
| JWT has invalid signature | `ReactiveJwtDecoder`/JWS verifier | Token signed with another private key, expect `401` |
| Access token revoked | Introspection / authorization server | HTTP introspection or test issuer integration |
| Authorization client sees token nearing expiry and refreshes | `ReactiveOAuth2AuthorizedClientManager` and provider policy | Test manager/provider and matching clock seam |
| Response stream times out after body started | Reactor and HTTP transport/commit | Appropriate integration test, not just `StepVerifier` |

### 9.1. Do Not Turn Every Timeout into 401

If JWT authentication succeeded yet the downstream API timed out, the application may return `504`, `503`, or another policy-defined error response. That is **not automatically `401 Unauthorized`**. Conversely, when `ReactiveJwtDecoder` rejects an expired token, the request can be blocked right in the security filter chain without ever calling the downstream service.

A good HTTP test distinguishes:

- `401`: Invalid Bearer credential per real decoder/validators.
- `403`: Authenticated yet missing required authority.
- Timeout/`5xx`/fallback: Dependent system unresponsive or business failure; handle per contract, never disguise as an authentication error.

## 10. Common Traps with Virtual Time in Security Tests

### 10.1. Building the Publisher Before withVirtualTime

Semantically wrong test:

```java
Mono<Long> delay = Mono.delay(Duration.ofMinutes(10));

StepVerifier.withVirtualTime(() -> delay)
    .thenAwait(Duration.ofMinutes(10))
    .expectNext(0L)
    .verifyComplete();
```

The publisher may have captured a scheduler before virtual time was installed (depending on operators and assembly). Create time-based publishers **inside the supplier**, especially if your code creates schedulers or caches publishers during initialization.

### 10.2. Using Thread.sleep to "Wait for exp"

Do not write:

```java
Thread.sleep(61_000); // Wait for token to actually expire.
assertThat(responseIsUnauthorized()).isTrue();
```

This is slow, brittle, and CI-dependent. Use `Clock.fixed`/`Clock.offset` or an adjustable test clock for deterministic expiration tests. If testing an external system where clock injection is impossible, separate that test tier and use token fixtures with `exp` far enough from the current time to avoid boundary races.

### 10.3. Thinking VirtualTimeScheduler Replaces System.currentTimeMillis

`StepVerifier.withVirtualTime` does not replace `System.currentTimeMillis()`, `Instant.now()`, `Clock.systemUTC()`, or an out-of-process OAuth2 Authorization Server's clock. If code uses those calls, virtual time will not make a token expire.

If a service computes TTLs via `Instant.now()`, refactor it to inject `Clock`. Never monkey-patch global time APIs or force a shared mutable clock across parallel tests.

### 10.4. Mutating Default Schedulers in Other Tests

`VirtualTimeScheduler` and `Schedulers` factories carry shared state during test runs. If multiple tests relying on global virtual schedulers run in parallel or call `Schedulers.resetFactory()` at the wrong time, tests can interfere with one another.

Prefer `StepVerifier.withVirtualTime` and construct publishers inside the supplier. If controlling `VirtualTimeScheduler` directly, manage its lifecycle and clean up per your version's API; never alter global factories for the entire test suite unnecessarily.

### 10.5. Using Mutators in Integration Tests and Expecting Time Validators to Run

`mockJwt()` and `mockOpaqueToken()` construct fake authentications for authorization tests. They do not run the JWT decoder/introspector regardless of whether you use virtual schedulers or a fixed Clock. To test `exp`, send a compact Bearer token over HTTP into a real decoder; for opaque tokens, test `active` via an introspection endpoint.

### 10.6. Forgetting Reactor Context / SecurityContext

`ReactiveSecurityContextHolder` stores authentication in **Reactor Context**. It does not read time from `Clock` and is not "reset" just because you advance virtual time. A test issuing multiple requests with the same `WebTestClient` should keep authentications independent:

```java
WebTestClient alice = base.mutateWith(mockUser("alice"));
WebTestClient bob = base.mutateWith(mockUser("bob"));
```

When verifying identity and time behavior together, keep separate assertions for **identity** and **time behavior**. Never use a static/ThreadLocal `SecurityContextHolder` to simulate reactive requests.

### 10.7. Ignoring Skew When Comparing Extremely Tight Timestamps

Tests setting `exp` equal to `now` or a few milliseconds apart easily depend on NumericDate rounding, epoch-second precision, and validator comparison operators. In this lesson, timestamps are deliberately spaced tens or hundreds of seconds apart. Exact boundary tests should only be written when the contract specifies exact precision and skew.

## 11. Strategy for Combining Both Types of Tests

A real Reactive application may both run delayed/timeout tasks and protect endpoints with JWTs. Instead of writing one sprawling test mixing every responsibility, organize into layers:

1. **Reactor unit tests:** test `Mono.delay`, `Flux.interval`, `timeout`, and `retryWhen` with `StepVerifier.withVirtualTime`. No security context or access token needed.
2. **JWT validator unit tests:** build `Jwt` fixtures and call `JwtTimestampValidator.setClock(Clock.fixed(...))`. Test `exp`, `nbf`, and skew. Do not claim signatures were verified.
3. **Decoder integration tests:** sign test RSA tokens, use a real `NimbusReactiveJwtDecoder` with validators wired to the test Clock. Verify valid/invalid signatures, expired, not-yet-valid, and issuer.
4. **HTTP authorization tests:** send Bearer headers via `WebTestClient`, check `200/401/403`, and verify controllers are not invoked when authentication fails.
5. **OAuth2 provider tests (if applicable):** test token refresh/client credentials against a clock or fake server; do not confuse Reactor HTTP retry delays with Authorization Server token lifetimes.

A comparison table for PR reviews:

| Test name | Uses virtual scheduler? | Uses controlled Clock? | Verifies JWS? | Valid conclusion |
| --- | :---: | :---: | :---: | --- |
| `delayTenMinutesEmitsOnce` | Yes | No | No | Reactor delay emits on schedule |
| `timeoutAfterFiveMinutes` | Yes | No | No | Reactor timeout triggers at threshold |
| `jwtExpiredAtFixedInstant` | No | Yes | No | Timestamp validator rejects expired fixture token |
| `jwtSignedButExpiredReturns401` | No | Yes | Yes | Decoder and HTTP chain reject signed but expired JWS |
| `mockJwtAllowsReader` | Optional | No | No | Authorization works for mocked authentication |
| `opaqueTokenActiveFalseReturns401` | Optional | Per introspector/server | N/A | HTTP introspection rejects inactive token |

When reviewing results, strictly distinguish **tests without cryptographic verification** from **cryptographic verification tests with negative cases**.

## 12. Hands-On Exercise

1. Write `Mono.delay(Duration.ofMinutes(20))` and test it with `StepVerifier.withVirtualTime`. Use `expectNoEvent` for 19 minutes then `thenAwait` 1 minute, asserting the signal arrives on time.
2. Write the pipeline `Mono.never().timeout(Duration.ofMinutes(3))`. Use virtual time to assert `TimeoutException` without waiting three real minutes.
3. Build a `Jwt` with `exp = T0 + 60 seconds` and `nbf = T0 - 60 seconds`. Use `JwtTimestampValidator(Duration.ZERO)` with `Clock.fixed(T0)` and `Clock.fixed(T0 + 120 seconds)`. Verify before/after expiration outcomes differ.
4. Use `StepVerifier.withVirtualTime` to advance `Mono.delay` by two hours while **keeping `Clock.fixed(T0)` unchanged** on the validator. Explain why the token is still evaluated as valid.
5. Configure a real `NimbusReactiveJwtDecoder` with a test public key and a custom timestamp validator using a fixed Clock. Sign tokens with the test private key and send them via `WebTestClient`: valid token `200`, expired `401`, future `nbf` `401`, wrong scope `403`, and bad signature `401`.
6. Replace the token in step 5 with `mockJwt()` using a past `exp`. Observe that the policy test can still return `200` and explain why this is not a decoder result.
7. Review your test design to confirm timestamp, skew, issuer validator, and the distinction between virtual schedulers and `Clock` are explicitly documented.

**Completion criteria:** You use `VirtualTimeScheduler` for fast, deterministic Reactor timer tests, and a controlled `Clock` to verify JWT validity. When claiming an HTTP Resource Server rejects expired tokens, you have tests with **real signed Bearer tokens**, real decoders/validators, and `401` negative cases — not merely a passing `StepVerifier.thenAwait(...)` or `mockJwt()` test.

## References

- [Project Reactor — Testing / Manipulating Time](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier.withVirtualTime`, `thenAwait`, and `expectNoEvent`.
- [Reactor Test API — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): API for virtual time and verification.
- [Spring Security — Reactive OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): `ReactiveJwtDecoder`, JWT validation, and scope authorities.
- [Spring Security — JwtTimestampValidator API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/jwt/JwtTimestampValidator.html): `clockSkew` and `setClock(Clock)`.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOpaqueToken()`, and mutator boundaries.
- [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `springSecurity()` in WebFlux tests.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): NumericDate, `exp`, `nbf`, and `iat`.
