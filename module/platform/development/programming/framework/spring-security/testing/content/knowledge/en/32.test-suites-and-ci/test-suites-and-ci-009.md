# Reproducible Random Data and Controlling Time

In the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module, the test suite must not only catch authentication or authorization bugs; it must also **reproduce failures** on developer machines and in CI. Two major sources of *flaky tests* are unseeded random data generation and time comparisons tied to the real wall clock. For example, a JWT generated right near its expiration timestamp may pass locally yet be rejected in CI; a randomly generated tenant ID may collide with another fixture; or a test may create a fresh subject every run without logging the data needed to replay it.

In Spring Security Test, fixtures such as `@WithMockUser`, `jwt()`, `opaqueToken()`, and `oidcLogin()` on Servlet/MockMvc or `mockJwt()`, `mockOpaqueToken()`, and `mockOidcLogin()` on Reactive/WebTestClient verify **post-authentication** behavior. To keep them reliable, you need reproducible data, controlled time, explicit allow/deny case matrices, and outcomes independent of test execution order. When the goal is testing a real decoder, introspection, or OIDC callback, you must add tokens signed with test keys or provider stubs; a mock principal never replaces real authentication.

## 1. Forms of instability to eliminate

| Symptom | Potential cause | Impact on security tests |
| --- | --- | --- |
| Test fails once and cannot be reproduced | Unseeded `new Random()`, `UUID.randomUUID()` used in data needing replay | Cannot tell which principal, tenant, and resource ID failed |
| JWT expires right as request hits filter | Calling `Instant.now()` repeatedly without accounting for clock skew | 200/401 flips with machine speed and CI load |
| Test uses system date/time | `LocalDate.now()` and default timezone | Expiration rules change outcomes by timezone or time of day |
| Testing async behavior with `Thread.sleep(...)` | Scheduler/CPU/GC lack fixed deadlines | Tests pass or fail on timing rather than permissions |
| Test passes alone, fails in parallel | Reusing the same seed and same DB keys/IDs across tests | Data collisions, leaked `SecurityContext`, or dirty fixtures |
| CI reports failure without enough info | Seed, case ID, clock, or timezone not logged | No way to replay the previous scenario |
| Testing expired JWT with `mockJwt()` | Mock injects an already-authenticated principal into context | Fails to prove `JwtDecoder` enforces `exp`/`nbf` |

**The goal is not eliminating all randomness.** The goal is for every random variable to have **an explicit seed source** and every time rule to have **a controlled reference point**. Distinguish random fixture data from **cryptographically security-critical randomness**: never use `java.util.Random` or `SplittableRandom` to generate real secrets, session tokens, or production keys.

## 2. Model of a reproducible test

A reproducible test typically has four parts:

```text
Test case (fixed ID)
    |
    +--> Fixed or logged seed
    |       +--> subject, resource ID, tenant, status fixture
    |
    +--> Fixed Clock/ZoneId
    |       +--> nbf, exp, business window, date boundary
    |
    +--> Right security mechanism
    |       +--> jwt(), opaqueToken(), oidcLogin(), mockJwt() ...
    |
    +--> Independent assertions
            +--> Exact HTTP 200/401/403 and body
            +--> Exact authority and tenant
            +--> Zero unauthorized data/side effects
```

Information sufficient to replay a failing case usually consists of **test class, test method/case ID, seed, clock instant, timezone, security config version**, and input fixture state. Never log client secrets, private keys, real Bearer tokens, or real user data in exchange for reproducibility.

## 3. Generating random fixtures with an explicit seed

In Java, `SplittableRandom` is well-suited for generating **deterministic** dummy data when initialized with the same seed and invoked in the same order. Example factory for user fixtures:

```java
import java.util.SplittableRandom;

record SecurityFixture(
    String subject,
    String tenantId,
    String documentId
) {}

final class SecurityFixtures {
    private final SplittableRandom random;

    SecurityFixtures(long seed) {
        this.random = new SplittableRandom(seed);
    }

    SecurityFixture next() {
        int id = random.nextInt(100_000, 1_000_000);
        return new SecurityFixture(
            "sub-fixture-" + id,
            "tenant-fixture-" + id,
            "doc-fixture-" + id
        );
    }
}
```

With the same seed and the same algorithm/fixture code version, `new SecurityFixtures(17L).next()` yields the exact same three values on every run. The names/IDs in this example are **not** credentials, passwords, or tokens. If a suite needs two distinct tenants, construct intentionally distinct IDs rather than hoping two random draws do not collide:

```java
SecurityFixture base = new SecurityFixtures(17L).next();
String allowedTenant = base.tenantId();
String forbiddenTenant = base.tenantId() + "-other";

assertNotEquals(allowedTenant, forbiddenTenant);
```

If events must be **unique in a database** across concurrent CI jobs, a fixed seed **does not guarantee global uniqueness**. Isolate each job's schema/database, namespace fixtures per test case, or clean up by test-owned keys. Never let "reproducibility" turn into collisions under parallel runs.

### Reading the seed from a JVM property and printing it on failure

```java
@Test
void sameSeedReproducesPrincipalAndResource(TestReporter reporter) {
    long seed = Long.getLong("test.seed", 910_007L);
    SecurityFixture fixture = new SecurityFixtures(seed).next();

    reporter.publishEntry("test.seed", Long.toString(seed));
    reporter.publishEntry("test.case", "principal-and-resource");

    assertTrue(fixture.subject().startsWith("sub-fixture-"),
        "Reproduce with -Dtest.seed=" + seed);
    assertTrue(fixture.documentId().startsWith("doc-fixture-"));
}
```

`TestReporter` is a JUnit Jupiter injected parameter. `Long.getLong("test.seed", 910_007L)` reads a **system property** (not an environment variable) and falls back to the default when unset. Watch the syntax: `Long.getLong` does not parse an arbitrary numeric string like `Long.parseLong`; it looks up a property by **key name**.

For critical tests, also include the seed in the **assertion message** or CI report metadata. If a test fails in a run without a custom property, pass the logged seed to replay it locally. **There is no need to dump full JWTs or credentials** to verify a seed.

## 4. Avoiding dependence on generation order and test order

A fixed seed can still produce unstable results if multiple tests share **the same mutable `Random` instance**: whether test A calls `nextInt()` before or after test B alters the inputs. Parallel execution also changes consumption order.

**Wrong:** sharing a global generator:

```java
static final SplittableRandom GLOBAL_RANDOM = new SplittableRandom(17L);

// Two tests both call GLOBAL_RANDOM.nextInt().
// Each test's inputs depend on call order.
```

**Right:** create a new generator **inside each test case** or assign a per-case seed:

```java
@ParameterizedTest(name = "seed={0}")
@ValueSource(longs = {17L, 101L, 20261125L})
void fixtureShapeDoesNotDependOnPreviousTests(long caseSeed) {
    SecurityFixture f = new SecurityFixtures(caseSeed).next();

    assertFalse(f.subject().isBlank());
    assertFalse(f.tenantId().isBlank());
    assertFalse(f.documentId().isBlank());
}
```

When using property-based testing or fuzzing, each failure must log **the seed, the *shrunk counterexample*, and case parameters**. When running multiple fuzz iterations, derive per-case seeds from the run seed and a fixed case index rather than relying on execution order or a global counter. Fuzz inputs must respect domain constraints, such as valid ID formats, valid timestamps, intentionally matching/mismatching tenants, and distinct authorities.

**Cryptographic note:** seeded deterministic PRNGs fit *identifier fixtures*. They are **not** suitable for generating real passwords, CSRF secrets, production OAuth2 state/nonces, or cryptographic private keys requiring protection. For signature tests, use dedicated test-only keys never reused in deployed environments; if a test must verify cryptographic randomness, use `SecureRandom` and assert against the cryptographic contract rather than forcing the product to produce predictable secrets.

## 5. Controlling time with `Clock` instead of calling `Instant.now()` arbitrarily

Suppose the system grants document access over the interval `[notBefore, expiresAt)`: allowed at `notBefore` itself and **no longer valid starting at `expiresAt`**. Calling `Instant.now()` directly inside services forces tests to wait on the clock or gamble on timing.

Inject `java.time.Clock` into business logic:

```java
import java.time.Clock;
import java.time.Instant;

final class AccessWindowPolicy {
    private final Clock clock;

    AccessWindowPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isActive(Instant notBefore, Instant expiresAt) {
        Instant now = clock.instant();
        return !now.isBefore(notBefore) && now.isBefore(expiresAt);
    }
}
```

With `Clock.fixed(...)`, tests verify exact boundary instants:

```java
@Test
void timeWindowHasDeterministicBoundaries() {
    Instant start = Instant.parse("2026-06-01T10:00:00Z");
    Instant end = start.plusSeconds(600);

    AccessWindowPolicy before = new AccessWindowPolicy(
        Clock.fixed(start.minusNanos(1), ZoneOffset.UTC));
    AccessWindowPolicy atStart = new AccessWindowPolicy(
        Clock.fixed(start, ZoneOffset.UTC));
    AccessWindowPolicy beforeEnd = new AccessWindowPolicy(
        Clock.fixed(end.minusNanos(1), ZoneOffset.UTC));
    AccessWindowPolicy atEnd = new AccessWindowPolicy(
        Clock.fixed(end, ZoneOffset.UTC));

    assertFalse(before.isActive(start, end));
    assertTrue(atStart.isActive(start, end));
    assertTrue(beforeEnd.isActive(start, end));
    assertFalse(atEnd.isActive(start, end));
}
```

No `Thread.sleep(...)`, no dependence on when CI runs, and the check **catches `<=` vs. `<` off-by-one bugs** right at expiration. That is the greatest benefit of controlling time: testing **legal/business boundaries** instead of picking arbitrary well-separated timestamps.

### Providing `Clock` in the Spring application context

In the real application:

```java
@Configuration(proxyBeanMethods = false)
class AppClockConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

When a fixed clock is needed in integration tests:

```java
@TestConfiguration(proxyBeanMethods = false)
class FrozenClockTestConfiguration {

    @Bean
    @Primary
    Clock fixedClockForTest() {
        return Clock.fixed(
            Instant.parse("2026-06-01T10:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

With `@SpringBootTest`, import the test configuration (e.g., `@Import(FrozenClockTestConfiguration.class)`) and ensure business code receives `Clock` via constructor injection. The `@Primary` bean is an **injection-preferred bean**, not a system clock override. If the application calls `Instant.now()` directly instead of the injected clock, the configuration above **does not control** those calls. Never call `TimeZone.setDefault(...)` or mutate JVM/global state across parallel tests to simulate time.

## 6. Defining security expirations and clock skew clearly

Time rules are easy to confuse:

| Field | Typical meaning | Verification to perform |
| --- | --- | --- |
| `nbf` (*not before*) | Token must not be accepted before this instant | Rejected before boundary; at/after boundary per validator and skew |
| `exp` (*expires at*) | Token is invalid after expiration | Test expired tokens well outside skew; test exact boundary if clock is controlled |
| `iat` (*issued at*) | Instant the token was issued | Verify matching time policy; do not assume every issuer uses the same skew |
| Session timeout | Session idle/absolute timeout | Configure expiry and clock on the actual session store |
| Business window | Tenant contract, invite, signed URL, one-time action | Inject `Clock` into service/policy; test both sides of the boundary |
| Database timestamp | `CURRENT_TIMESTAMP`, triggers, or SQL defaults | Control/observe the **database** clock; do not assume it matches the JVM Clock |

Spring Security typically applies **clock skew/leeway** when validating JWT/OIDC tokens. That does not mean you can ignore boundaries. Distinguish:

1. **Business Clock:** the clock injected into your service/application policies.
2. **Token Validator Clock:** the actual clock read by `JwtDecoder`/`JwtTimestampValidator` or OIDC decoders/validators.
3. **Database Clock:** the DB server's time when SQL/triggers compute expiration.
4. **Scheduler/Virtual Clock:** the time driving `Mono.delay` and Reactor operators.

Setting `Clock.fixed(...)` for a service **does not automatically** control the clock of the JWT validator, database, or Reactor scheduler. For real JWT decoder tests, configure the validator/clock per your Spring Security version's capabilities, or use test-key-signed tokens whose `nbf`/`exp` sit safely beyond current time and skew for allow/deny cases. Audience (`aud`) checks also require an **actually configured** audience validator/policy, since not every default decoder enforces the application's audience automatically. If testing right at the exact boundary, control **the exact clock the validator reads**; never use `mockJwt()` and claim the validator was tested.

## 7. MockMvc: seeded fixtures, fixed clock, and permission checks

Suppose Servlet API `GET /api/leases/{id}` lets a JWT principal with authority `SCOPE_leases.read` read a lease belonging to the matching tenant, provided the lease has not expired. An illustrative contract:

| Case | HTTP | Lease data |
| --- | --- | --- |
| Anonymous | 401 with bearer entry point | Discloses no data |
| Simulated authenticated JWT lacking authority | 403 | Discloses no data |
| Has authority but wrong tenant | 404 per ID-hiding policy | Discloses no other tenant's data |
| Right tenant but lease expired | 410 per illustrative contract | Returns no expired content |
| Right tenant, sufficient authority, unexpired | 200 | Returns exact lease ID and tenant |

The endpoint can be implemented using `@AuthenticationPrincipal Jwt` with a protected repository/service layer:

```java
record Lease(String id, String tenantId, Instant expiresAt) {}
record LeaseView(String id, String tenantId) {}

interface LeaseRegistry {
    Optional<Lease> findByIdAndTenantId(String id, String tenantId);
}

@RestController
class LeaseController {
    private final LeaseRegistry leases;
    private final Clock clock;

    LeaseController(LeaseRegistry leases, Clock clock) {
        this.leases = leases;
        this.clock = clock;
    }

    @GetMapping("/api/leases/{id}")
    @PreAuthorize("hasAuthority('SCOPE_leases.read')")
    LeaseView read(@PathVariable String id,
                   @AuthenticationPrincipal Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        Lease lease = leases.findByIdAndTenantId(id, tenant)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        if (!clock.instant().isBefore(lease.expiresAt())) {
            throw new ResponseStatusException(HttpStatus.GONE);
        }
        return new LeaseView(lease.id(), lease.tenantId());
    }
}
```

This example focuses on **the contract**; integration tests must supply `LeaseRegistry` (appropriate repository/in-memory fixture), configure the JWT resource server `SecurityFilterChain`, enable `@EnableMethodSecurity`, and fix `Clock` as in section 5. The authority check is enforced by **method security**, while the tenant claim and expiration are enforced by the controller. Tests only verify method security when invoking the controller/service through a Spring bean proxy.

An allow case in MockMvc:

```java
@Test
void seededLeaseCanBeReadByMatchingTenant() throws Exception {
    long seed = Long.getLong("test.seed", 910_007L);
    SecurityFixture fixture = new SecurityFixtures(seed).next();

    leasesForTest.save(new Lease(
        fixture.documentId(),
        fixture.tenantId(),
        Instant.parse("2026-06-01T10:10:00Z")));

    mvc.perform(get("/api/leases/{id}", fixture.documentId())
            .with(jwt().jwt(token -> token
                .subject(fixture.subject())
                .claim("tenant_id", fixture.tenantId()))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_leases.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(fixture.documentId()))
        .andExpect(jsonPath("$.tenantId").value(fixture.tenantId()));
}
```

The example assumes `leasesForTest.save(...)` is a fixture-seeding hook provided by the test class and the application `Clock` is fixed at `2026-06-01T10:00:00Z`. Data must be set up and cleaned up independently per test; picking seeded random IDs does not replace cleanup. `jwt()` from `SecurityMockMvcRequestPostProcessors` creates a simulated JWT authentication and **does not check signatures or expiration**.

### Negative cases with the same seed

Replay **the same fixture** while changing **one condition**:

```java
// Insufficient authority: authenticated user, wrong scope.
mvc.perform(get("/api/leases/{id}", fixture.documentId())
        .with(jwt().jwt(token -> token
            .subject(fixture.subject())
            .claim("tenant_id", fixture.tenantId()))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_profile.read"))))
    .andExpect(status().isForbidden());

// Sufficient authority but different tenant: no cross-tenant access.
mvc.perform(get("/api/leases/{id}", fixture.documentId())
        .with(jwt().jwt(token -> token
            .subject(fixture.subject())
            .claim("tenant_id", fixture.tenantId() + "-other"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_leases.read"))))
    .andExpect(status().isNotFound());
```

These snippets belong in a test that already seeded the lease and holds `fixture`. Using `@WithMockUser` instead of `jwt()` on a controller injecting `Jwt` supplies the wrong principal type; the test would no longer verify JWT/tenant claims. If authorities are derived by a mapper from the JWT `scope` claim, calling `.authorities(...)` only tests **the rule after granting authorities**, not the mapper; add dedicated tests for the converter/decoder.

## 8. Mock JWTs vs. real expiring tokens: two distinct tests

When a test calls:

```java
mvc.perform(get("/api/leases/fixture-id")
        .with(jwt().jwt(token -> token
            .claim("exp", Instant.parse("2020-01-01T00:00:00Z")))));
```

that is **not** a test proving expired JWTs are rejected: `jwt()` pre-populates authentication on the request, skipping decoding and verification of signatures, expiration, issuer, and audience. In WebFlux, `mockJwt()` has the exact same limitation. A real token-validation test must send:

```http
GET /api/leases/fixture-id HTTP/1.1
Authorization: Bearer <signed-jwt-from-test-key>
```

`<signed-jwt-from-test-key>` is only a placeholder, **not a usable token literal**. The suite must construct a JWS signed with a **test private key**, provide the matching test public key to `JwtDecoder`, and let Spring Security run the active version's validators. Prepare three groups:

- Valid JWT with accurate `iss`, `aud`, `nbf`, `exp`, and signature; request allowed when authority and tenant match.
- Expired or not-yet-valid JWT **outside clock skew**; rejected at the authentication layer, typically 401.
- JWT with wrong signature, issuer, or audience; rejected and never reaching protected data branches.

With a mock principal, data/permission-layer tests are easy to reproduce. With real signed tokens, authentication tests must fix or control the decoder's clock so failures never depend on fast or slow CI runners. Never relax security checks just to eliminate flaky tests.

Likewise, `opaqueToken()`/`mockOpaqueToken()` do not exercise HTTP introspection; `oidcLogin()`/`mockOidcLogin()` do not verify nonce, token exchange, issuer, or ID token signatures. When testing session timeouts, tokens, or OIDC, pick **the right layer** and use appropriate stubs.

## 9. Reactive: `StepVerifier.withVirtualTime` to avoid waiting on real clocks

In WebFlux, many operations create `Mono` or `Flux` pipelines with delays, retries/backoffs, expiry windows, or timeouts. Waiting on `Mono.delay(Duration.ofMinutes(10))` in wall-clock time makes tests painfully slow; using short `Thread.sleep` guesses makes tests unstable.

Reactor Test supports **virtual time**:

```java
@Test
void delayedPublisherCompletesWithoutTenRealMinutes() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofMinutes(10))
                .thenReturn("completed"))
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(9))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("completed")
        .verifyComplete();
}
```

Key detail: you must **instantiate the publisher inside the `withVirtualTime(...)` supplier** so operators using virtualizable schedulers are controlled. If the publisher or scheduler was already initialized before the virtual scheduler was installed, the test may still wait in real time.

### Do not confuse the virtual scheduler with the business policy `Clock`

`StepVerifier.withVirtualTime` controls schedulers for **Reactor operators using virtualized schedulers**; it does not change `Instant.now()`, `Clock.systemUTC()`, database timestamps, or the JWT decoder's clock. A service checking `expiresAt` with an injected `Clock` still needs `Clock.fixed`. If a service combines `Mono.delay` with `Clock.instant()`, the test suite must control **both time sources** or refactor to a unified time abstraction.

With a WebFlux API configured with `SecurityWebFilterChain`, request tests should assert both response status and body:

```java
webTestClient.mutateWith(mockJwt()
        .jwt(token -> token
            .subject(fixture.subject())
            .claim("tenant_id", fixture.tenantId()))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_leases.read")))
    .get().uri("/api/leases/{id}", fixture.documentId())
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.id").isEqualTo(fixture.documentId());
```

This snippet belongs in a WebFlux test with a contract matching `LeaseController`, a seeded `fixture`, and a `WebTestClient` bound to an application context with `springSecurity()` or Spring Boot test auto-configuration. When calling a server via `bindToServer()`, client-side mock configurers do not transmit authentication over the socket: send a real fixture JWT in the Bearer header to verify the server.

Testing a service publisher with method security requires `@EnableReactiveMethodSecurity` and `Authentication` inside `ReactiveSecurityContextHolder` at subscription time. Simply constructing a `Mono` without subscribing does not prove security enforcement ran; use `StepVerifier` to assert `onNext`, `onComplete`, or `onError(AccessDeniedException)` and side effects.

## 10. Avoid sleep or wall-clock time for async/security checks

Reproducible waiting techniques:

| Task | Prefer | Avoid |
| --- | --- | --- |
| Spring MVC `Callable`/`DeferredResult` | `request().asyncStarted()` then `asyncDispatch(...)` and assert final result | Asserting only async start or `Thread.sleep` |
| `CompletableFuture` | `get(timeout, unit)` and assert value/exception | Checking `future != null` or immediate `isDone()` |
| Finite `Mono`/`Flux` | `StepVerifier.expectNext(...).verifyComplete()` | Only `assertNotNull(publisher)` |
| Reactor delay/backoff | `StepVerifier.withVirtualTime(...)` | Waiting real seconds/minutes on wall clock |
| Worker awaiting signal | `CountDownLatch`, `Sinks.One`, controlled executor with timeout | Scheduler-dependent `Thread.sleep(100)` |
| JWT decoder `exp/nbf` | Validator clock/test tokens outside skew | Mocking JWT and claiming the decoder was tested |

**Finite** wait bounds remain essential even with deterministic data and Clocks. For instance, a test can use `future.get(3, TimeUnit.SECONDS)` for a short fixture task, or `StepVerifier.verify(Duration.ofSeconds(5))` for a finite stream. The bound **guards against hung tests**, not to prove expiration rules. On slow CI runners, raise timeouts reasonably rather than hiding bugs with infinite test retries.

## 11. Timezones, DST, locales, and database clocks

An `Instant` timestamp represents an absolute point in time, unlike a zone-less `LocalDateTime`. Common bugs include comparing expiration with `LocalDateTime.now()` on a CI machine in a different timezone, or converting `2026-03-29 02:30` in a DST region where that local time may not exist.

**Practical principles:**

1. Store security timestamps such as `exp`, `nbf`, created-at, and expires-at as `Instant` or types with an explicit offset/timezone.
2. Use `Clock.systemUTC()` at runtime where suitable; in tests, create `Clock.fixed(instant, ZoneOffset.UTC)` to stay independent of machine timezone.
3. If business rules depend on **local calendar date**, compute `LocalDate.now(clock.withZone(zone))` with an explicitly chosen `ZoneId`, such as the tenant's timezone; add dedicated tests for day/DST transitions.
4. When the database uses `CURRENT_TIMESTAMP`, triggers, or server-side TTL, Java's `Clock.fixed` **does not control** the database clock; check the exact clock read by SQL and test at the DB layer if required.
5. Never call `TimeZone.setDefault(...)` in a test running concurrently with other tests; it is JVM-global state prone to order-dependent bugs.

Example of an isolated "expires at end of day in tenant timezone" policy:

```java
boolean expiresAfterToday(
        LocalDate endDate, ZoneId tenantZone, Clock clock) {
    LocalDate today = LocalDate.now(clock.withZone(tenantZone));
    return !today.isAfter(endDate);
}
```

Test `today == endDate` and `today == endDate.plusDays(1)` with a fixed Clock. If the end date means expiring **at the start of the next day**, specify date comparison semantics explicitly and avoid mixing zone-less `LocalDateTime` into token data.

## 12. CI: passing seeds and test environments explicitly

In Gradle projects, you can **forward JVM system properties** from the Gradle command to the test JVM. Kotlin DSL example on the test task:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    systemProperty(
        "test.seed",
        System.getProperty("test.seed", "910007")
    )
    systemProperty("user.timezone", "UTC")
}
```

Run with the default seed or the seed from a failed run:

```bash
./gradlew test -Dtest.seed=910007
./gradlew test -Dtest.seed=314159
```

On Windows you can use `.\gradlew.bat test -Dtest.seed=314159`. The Gradle snippet is a **documentation template**, not an instruction to modify the module's current build. If the project uses Maven or another JUnit launcher, ensure the property is passed to the **actual test JVM**, not solely the build tool's JVM.

In CI, record at minimum:

- Failing test name and case ID.
- Seed used or list of seeds tried.
- `Clock` instant and `ZoneId` injected into relevant policies.
- Database/test container type (if used), JDK version, and framework dependency versions needed to reproduce.
- HTTP status, failing assertion, and exception type **with sensitive secrets scrubbed**.

When running multiple seeds in a pipeline, keep a fixed set of **regression seeds** running on every pull request, add a scheduled/separate-branch fuzz seed set, and preserve failing seeds. Never treat re-running a test until green as "fixing a flaky test"; when a test fails, the seed must reproduce the exact same conditions to pinpoint root cause.

### Example CI matrix

```text
PR gate:
  - Unit/security tests: seed=17, 101, 910007
  - Fixed Clock for business time boundaries
  - HTTP allowed/denied matrix
  - Database isolated per worker

Nightly:
  - Property-based/fuzz seeds, saving seeds on failure
  - Token validation with test keys and test issuers
  - Isolated stress/concurrency tests

Failure report:
  - class + method + case index
  - seed + fixed instant + zone
  - status/exception and non-sensitive data state
```

## 13. Negative cases must change one factor per check

Using the same seeded principal/resource ID, the same clock, and the same database state, construct a matrix:

| Test case | Intentional change | Expectation |
| --- | --- | --- |
| Happy path | Right authority, right tenant, within window | 200 and accurate body/side effects |
| Anonymous | Drop authentication | 401 with Bearer/Basic entry point; no data leaked |
| Insufficient authority | Keep subject/tenant, change `SCOPE_leases.read` to another scope | 403; resource not accessed |
| Wrong tenant | Keep scope and subject, change `tenant_id` | 404/403 per policy, no cross-tenant data leaked |
| Missing/wrong-type tenant claim | Keep remaining fields | Rejected per contract |
| Business expiry just before boundary | Fixed Clock = `expiresAt - 1ns` | Allowed when business rule defines a half-open interval |
| Business expiry right at boundary | Fixed Clock = `expiresAt` | Expired under `[start, end)` contract |
| JWT decoder rejects expired token | **No mock**; send test-signed JWT with exp past skew | Authentication failure, typically HTTP 401 |
| Token with wrong issuer/audience/signature | No mock; token fixture passes through decoder | Authentication failure, business logic not invoked |
| Inactive opaque token | Introspection stub `active:false`, not `mockOpaqueToken()` | Unauthenticated, zero side effects |
| OIDC nonce mismatch | Provider stub/Authorization Code flow, not `mockOidcLogin()` | OIDC session not established |

**One change per case** preserves diagnostic power: if you simultaneously alter seed, tenant, authority, and time, a 403/401 could stem from multiple causes and proves none of the targeted conditions. In database-backed integration tests, also verify no data changed on denied requests.

## 14. Subtle bugs under parallel testing

| Bug | Fix |
| --- | --- |
| Same fixed ID in two tests triggers unique constraint violation | Give each test its own schema/fixture namespace; clean up by owner key |
| Same generator shared across threads | Instantiate a dedicated generator per test/case; separate seeds |
| Test mutates a singleton `Clock` inside a cached context | Prefer immutable Clocks/separate test contexts, or reset fixture clock without parallel access |
| Test mutates JVM default timezone/locale | Inject `ZoneId`/`Clock` or isolate JVMs; never mutate global state in parallel |
| Assuming test transaction rollback rolled back real HTTP requests | Distinguish test vs. server transactions; verify DB post-commit/rollback with an independent session |
| `SecurityContextHolder` ThreadLocal leaks across worker pools | Use proper propagation and cleanup; test with two distinct users |
| Reactor virtual scheduler left installed from previous test | Construct publishers inside supplier and reset scheduler per Reactor Test workflow |
| Retrying tests until pass | Log seed, clock, and fixture, then fix root cause; never accept flaky tests in security gates |

The goal is **determinism in data and time** while still verifying safety invariants under concurrency. Real race conditions require dedicated tests with barriers/latches, Testcontainers, or explicit synchronization; fixing seeds alone does not eliminate concurrency races.

## 15. Practice exercise: reproducing 401/403 and expiry in CI

Build an API protecting documents or leases: `GET /api/leases/{id}` with `SCOPE_leases.read` and `tenant_id`, plus an `expiresAt` expiration rule. Data lives in an isolated test database/registry.

1. **Baseline:** use seed `910007` to generate subject, tenant, and document ID. Record the seed in the report and create an unexpired lease under `Clock.fixed(2026-06-01T10:00:00Z)`.
2. **Allowed:** use MockMvc `jwt()` (or WebTestClient `mockJwt()`) with the right authority and tenant; assert status 200 and subject/ID/tenant matching the fixture.
3. **Insufficient authority:** change only the authority to `SCOPE_profile.read`; assert 403 and zero data disclosed.
4. **Wrong tenant:** keep the authority but change the tenant; assert 403/404 per policy with no cross-tenant access.
5. **Time boundary:** write two clock tests for `expiresAt.minusNanos(1)` and `expiresAt`. The first is allowed; the second is rejected/expired. Do not use `sleep`.
6. **Seed replay:** re-run with `-Dtest.seed=910007`; switch to another seed and confirm permission and time invariants still hold.
7. **Reactive:** add a `Mono.delay` and `StepVerifier.withVirtualTime`; verify the result emits and completes without waiting wall-clock time.
8. **Real JWT:** write a separate integration test creating a JWT signed with a test key and `exp` past clock skew; verify the expired token returns 401 **without using `jwt()`/`mockJwt()`**.
9. **Parallel CI test:** run the cases in a CI job with multiple workers/test JVMs; if IDs collide, fix fixture isolation instead of removing the seed.
10. **Diagnosability check:** intentionally break one case and confirm the report lets you replay the exact class/method/seed/clock without exposing secrets.

### Completion criteria

- Every important random fixture uses a deterministic, reproducible seed and **logs the seed on failure**.
- No test depends on consumption order of a shared generator or leftover state from prior runs.
- Business expiration logic uses an injectable `Clock` and verifies exact boundary instants.
- Never confuse service `Clock.fixed`, Reactor virtual time, the JWT decoder clock, and the database clock.
- Include both allow and deny tests (401/403, wrong tenant, expiry), not just 200 tests.
- Mock-principal tests are cleanly separated from real token/OIDC/introspection validation.
- CI can replay a failing seed and never puts deployed credentials, keys, or tokens into fixtures/logs.

## Remember

**Random data helps coverage only when seeded for replay; time helps security only when controlled right where it is read.** In **SPRING_SECURITY_TESTING**, build fixtures with per-case seeded PRNGs, verify authorities and tenants with both allow/deny branches, use `Clock.fixed` for business expirations, and use `StepVerifier.withVirtualTime` for scheduler-based Reactor operators. Never use mock JWT/OAuth2/OIDC to claim real validators checked expiration, signatures, or issuers. When CI fails, class/method, seed, instant, timezone, and non-sensitive fixture data must be enough to replay it; never trade the correctness of HTTP protection for a suite that is only "occasionally green".
