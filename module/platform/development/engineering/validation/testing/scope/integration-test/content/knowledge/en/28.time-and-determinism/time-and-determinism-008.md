# Recording Timestamp, Seed, and Environment Conditions on Failure

> **Chapter:** Time and Determinism  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson builds on JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable in CI.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Identify the information **that must be recorded immediately when an integration test fails** so it can be reproduced: UTC timestamp, zone, clock mode, seed, scenario, configuration, container images, versions, correlation IDs, dependency state, and observed checkpoints.
2. Distinguish **wall-clock time**, **monotonic elapsed time**, event time, processing time, database time, and runner/container time; avoid comparing incompatible clock sources.
3. Use `java.time.Clock` to control business time and fixed seeds for randomly generated data; understand a seed's limits across thread scheduling, Kafka delivery, networking, and database concurrency.
4. Design a **failure evidence bundle** containing a structured manifest, timeline, seed, versions, and replay command without leaking tokens, passwords, or customer data.
5. Write JUnit/Spring Boot tests that can be re-executed with the exact same clock/seed/fixture while collecting CI, PostgreSQL, Kafka, and Testcontainers context within scope.
6. Distinguish reproducing **the same inputs**, reproducing **the same event order**, and reproducing **the same failure**; never claim full determinism when uncontrolled sources remain.
7. Apply a systematic flaky-test investigation workflow and standardize metadata to debug CI-only failures.

## 2. Why Is "Test Failed at 02:00 UTC" a Technical Fact?

Consider this scenario: the Order API issues promo codes expiring at `2026-12-12T02:00:00Z`. Running the integration test on a developer laptop midday always passes; in CI, one shard runs right at the expiration boundary and the API returns `409 EXPIRED` when the test expects `201 CREATED`.

A log like this is **insufficient**:

~~~text
OrderExpiryIT > shouldApplyCoupon FAILED
Expected: 201
Actual: 409
~~~

The team does not know:

- Was the application's business clock real-time or fixed?
- Did the test send the request before or after the deadline, and which clock produced that timestamp?
- Did PostgreSQL use `now()`, `clock_timestamp()`, or a timestamp passed down by the application?
- What timezone did the runner use; what was the JVM's `user.timezone`; did the container have its own timezone?
- Which seed and algorithm generated the coupon, price, and quantity fixtures?
- Which consumers/workers ran alongside the test; were there retries, queues, or CPU contention?
- Which Git commit, Java version, PostgreSQL image, broker image, and migrations were active?

A useful failure report must answer **"what were the initial conditions, what did the system observe, and what is needed to reproduce it?"** rather than merely dumping a stack trace.

### 2.1. Illustrative Investigation Flow

~~~mermaid
flowchart TD
    A[Integration test FAILS] --> B[Record failure UTC timestamp and elapsed time]
    B --> C[Record scenario, seed, clock, timezone]
    C --> D[Record versions, container images, DB/broker state]
    D --> E[Record correlation IDs and timeline]
    E --> F[Replay with identical fixture + seed + clock]
    F --> G{Failure reproduced?}
    G -->|Yes| H[Isolate logic / contract / transaction]
    G -->|No| I[Investigate scheduling, latency, shared state, CI environment]
    I --> J[Add controlled instrumentation / fault injection]
~~~

Investigation should never begin by raising timeouts or adding `Thread.sleep`, because those actions mask race conditions instead of fixing root causes.

## 3. Six Minimum Components of Failure Context

| Group | What to Record | Why Needed |
|---|---|---|
| Test identity | Test class/method/display name, parameter case, test run ID, attempt/shard | Pinpoint the exact failing case and avoid confusing reruns |
| Time | Failure UTC timestamp, business clock instant, zone ID, deadline, elapsed time, event time | Reconstruct timelines and catch zone/clock mismatches |
| Inputs | Random seed, PRNG algorithm, fixture version, request/event/aggregate IDs, redacted inputs | Regenerate the exact scenario and query the right data |
| Code / run | Git commit SHA, build/job ID, JDK, framework version, test task, flags | Rule out code or runtime differences |
| Dependencies | PostgreSQL/Kafka/Redis image+version, isolation config, network faults, clock mode | Catch environment-specific failures |
| Observations | Expected/actual, root exception, status/SQLSTATE, partition/offset, transaction outcome, trace/correlation IDs | Prove the failure point instead of guessing |

Not every test needs every field: a SQL repository test needs no Kafka offsets, and an HTTP contract test needs no Redis details. However, **timestamps, seeds (if randomized), configuration context, and correlation IDs** should be standard harness metadata.

### 3.1. Separate Inputs from Observations

- **Input**: seed `68341`, expiry deadline, amount, account fixture, broker topic, retry policy, clock mode.
- **Observation**: actual HTTP 409, SQLSTATE, remaining DB rows, consumer lag, root cause, elapsed duration.
- **Environment**: Java 21, OS, timezone, container images, CPU quota, JDBC driver.
- **Identity**: test ID, build ID, correlation ID, event ID.

Do not record HTTP 409 under "inputs"; do not infer that a clock was fixed just because logs show an old timestamp. Keep field names and schemas stable for each group.

## 4. Time Types Are Not Interchangeable

| Time Source | Example | Proper Use | Common Mistake |
|---|---|---|---|
| Wall clock | `Instant.now(clock)` | Absolute instants, expiry, audits | Subtracting wall-clock readings to measure latency |
| Monotonic clock | `System.nanoTime()` | Measuring elapsed time within one JVM/process | Converting `nanoTime` into an epoch timestamp |
| Zoned local time | `ZonedDateTime` | Regional schedules, opening hours | Treating local time without offset as an instant |
| DB transaction timestamp | PostgreSQL `CURRENT_TIMESTAMP` / `now()` | Transaction start instant on DB | Expecting it to advance after each statement in the same tx |
| DB wall timestamp | PostgreSQL `clock_timestamp()` | DB clock at function call time | Treating it as identical to app clock |
| Event time | `event.occurredAt` | When business event reportedly occurred | Treating it as consumer processing time |
| Processing time | `receivedAt/processedAt` | When consumer observed/processed it | Concluding the real event happened upon receipt |
| Kafka record timestamp | Producer create time or log append time per topic policy | Broker ordering/telemetry | Assuming it always equals business event time |

One message can have `occurredAt=02:00:00Z`, Kafka record append `02:00:02Z`, and consumer commit `02:00:08Z`. All three instants are valid, yet describe three distinct milestones.

### 4.1. Wall Clock for Instants, Monotonic for Durations

~~~java
Clock clock = Clock.systemUTC();

Instant observedAt = Instant.now(clock);
long startNanos = System.nanoTime();

callExternalService();

long durationNanos = System.nanoTime() - startNanos;
Duration elapsed = Duration.ofNanos(durationNanos);
~~~

`System.nanoTime()` is a **relative benchmark within the same process**, with no direct relationship to Unix epoch. Never serialize `nanoTime` from host A and compare it with host B; measure durations only within the same monotonic clock domain. Conversely, `Instant.now()` works well to correlate logs, yet NTP adjustments can jump the wall clock, so never subtract two epoch instants to measure fine-grained performance.

### 4.2. Clock Precision Does Not Equal Log Precision

Millisecond timestamps in logs do not imply microsecond/nanosecond resolution or that a transaction executed within a single millisecond. Log batching, buffering, database locks, thread scheduling, and clock sync all introduce skew. Record **required precision** and permitted tolerances when writing assertions.

## 5. Java `Clock`: Controlling Business Time at Necessary Boundaries

Hard-to-test code:

~~~java
public boolean isExpired(Instant deadline) {
    return !Instant.now().isBefore(deadline);
}
~~~

This function invokes the real wall clock, so outcomes depend on execution time. Replace with an injected clock:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    // Deadline is considered expired right at that exact instant.
    public boolean isExpired(Instant deadline) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
~~~

Boundary tests become completely deterministic:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpiryPolicyTest {
    private static final Instant DEADLINE =
        Instant.parse("2026-12-12T02:00:00Z");

    @Test
    void expiresExactlyAtDeadline() {
        Clock before = Clock.fixed(
            DEADLINE.minusNanos(1), ZoneOffset.UTC);
        Clock exactly = Clock.fixed(DEADLINE, ZoneOffset.UTC);
        Clock after = Clock.fixed(
            DEADLINE.plusNanos(1), ZoneOffset.UTC);

        assertThat(new ExpiryPolicy(before).isExpired(DEADLINE))
            .isFalse();
        assertThat(new ExpiryPolicy(exactly).isExpired(DEADLINE))
            .isTrue();
        assertThat(new ExpiryPolicy(after).isExpired(DEADLINE))
            .isTrue();
    }
}
~~~

Under an inclusive-expiry contract, one nanosecond before deadline is not expired, while at deadline and after are expired. If persistence or JSON stores only microseconds or milliseconds, design tests around **the real system's precision**; never expect a DB to retain exact nanoseconds if the type or driver rounds or truncates.

### 5.1. Configuring `Clock` in Spring Boot

~~~java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TimeConfiguration {
    @Bean
    Clock businessClock() {
        return Clock.systemUTC();
    }
}
~~~

A test-specific Clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class FixedBusinessTimeITConfig {
    static final Instant TEST_NOW =
        Instant.parse("2026-12-12T01:59:59Z");

    @Bean
    @Primary
    Clock testBusinessClock() {
        return Clock.fixed(TEST_NOW, ZoneOffset.UTC);
    }
}
~~~

Production services should accept `Clock` via constructor injection. Use `@Import(FixedBusinessTimeITConfig.class)` in integration tests to inject the test bean. When multiple `Clock` beans exist, configure appropriate qualifiers; `@Primary` sets precedence without removing existing beans. Spring context caching means test classes sharing the same config share the Clock instance: **never mutate a shared global clock** across parallel tests.

### 5.2. `Clock.fixed`, `Clock.offset`, and Controllable Clocks

- `Clock.fixed(instant, zone)`: test logic at one fixed instant.
- `Clock.offset(base, duration)`: shifts time relative to a base clock; if the base clock runs live, results **still drift**.
- `Clock.systemUTC()`: real production business clock, not frozen time.
- Custom mutable/test clock: helpful for stepping time forward across stages, provided it is thread-safe and scoped per test.

Never replace `Thread.sleep(5000)` with `Clock.offset(Clock.systemUTC(), FIVE_SECONDS)` and claim the test is deterministic; the underlying clock keeps ticking.

## 6. Boundaries Between Application Clock, Database Clock, and Broker Clock

Suppose a service uses an injected `Clock.fixed`, yet the repository runs:

~~~sql
insert into coupons(code, expires_at, created_at)
values (:code, :expiresAt, now());
~~~

`expiresAt` passed by the app may use fixed time, while `now()` reads PostgreSQL's **real transaction clock**. A test asserting `created_at` equals the fixed application instant fails unless this design is controlled.

### 6.1. Intentional Handling

1. **Application ownership**: when business time belongs to the application, pass the instant explicitly into SQL, e.g., `created_at = :nowFromClock`. Unit/integration tests inject a fixed `Clock`.
2. **Database ownership**: when audit fields follow the DB clock, query DB time or assert within a reasonable range—**never** compare against a fixed Java clock.
3. **Cross-system contracts**: state explicitly who supplies timestamps, at what precision, in which timezone, and whether deadlines are inclusive.
4. **Event-driven flows**: consumers must not assume `event.occurredAt == Instant.now()`; separate event time from processing time.

PostgreSQL `now()`/`transaction_timestamp()` return transaction start time. `statement_timestamp()` returns statement start time, and `clock_timestamp()` returns current wall clock at invocation. Choose the function matching intent and record which function was used in failure context when relevant.

### 6.2. Integration Testing with Database Time

When verifying "row was created around request time", bracket before and after the business operation:

~~~java
Instant lowerBound = Instant.now();
callOrderApi();
Instant upperBound = Instant.now();

Instant stored = jdbc.queryForObject(
    "select created_at from orders where request_key = ?",
    (rs, rowNum) ->
        rs.getObject("created_at", java.time.OffsetDateTime.class)
          .toInstant(),
    requestKey);

assertThat(stored).isBetween(
    lowerBound.minusSeconds(2),
    upperBound.plusSeconds(2));
~~~

This is a **bounded wall-clock approximation** for scenarios where DB time is not frozen; the allowance must come from the contract and environment. If CI experiences clock skew between JVM and PostgreSQL container, assertions can flake. For exact business timing, prefer app-controlled timestamps or query the DB's own clock in the same time domain instead of adding an arbitrary "2 seconds".

## 7. Time Zones, Locales, DST, and Precision

A Unix instant like `2026-12-12T02:00:00Z` denotes an absolute point in time. Display differs in `Asia/Ho_Chi_Minh`, `UTC`, and `Europe/Berlin`. If a test relies on `ZoneId.systemDefault()`, the exact same code and seed can pass on one runner and fail on another.

### 7.1. Specify `ZoneId` and Offset Explicitly

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant instant = Instant.parse("2026-12-12T02:00:00Z");

ZonedDateTime vietnam =
    instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
ZonedDateTime utc =
    instant.atZone(ZoneId.of("UTC"));
~~~

Store audits and deadlines as `Instant` or timezone-aware types where appropriate; convert to local zones only at presentation or calendar boundaries. `LocalDateTime` lacks zone/offset and therefore cannot identify a unique instant around DST gaps or overlaps.

### 7.2. Test DST Gaps/Overlaps Instead of Hardcoding Clocks

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDateTime requested =
    LocalDateTime.of(2025, 10, 26, 2, 30);

int validOffsetCount =
    zone.getRules().getValidOffsets(requested).size();

// During an overlap, two valid offsets can exist.
assertThat(validOffsetCount).isEqualTo(2);
~~~

Schedule tests should verify behavior when a local time does not exist (DST gap) or has two valid offsets (DST overlap). Record the IANA zone name and tzdb/JDK version on failure; specify timezones explicitly instead of relying on the developer's host. Even with identical seeds, tzdb updates can alter scheduling in certain regions.

### 7.3. Align Precision

| Boundary | Risk |
|---|---|
| Java `Instant` | Supports nanosecond precision |
| PostgreSQL `timestamp/timestamptz` | Typically stores microsecond precision |
| JSON numeric epoch milliseconds | Truncates micro/nanoseconds |
| Message event time | May be seconds or milliseconds per schema |
| API deadline | Inclusive vs. exclusive comparison differences |

Never use `assertEquals` on two instants if one side serialized at lower precision. Contracts must declare precision and normalization; use exact equality in tests only when genuinely guaranteed, or compare within explicitly defined bounds instead of adding "a few seconds just in case".

## 8. Seeds: Turning Random Data into Reproducible Inputs

A test generates account IDs, quantities, SKUs, amounts, event lists, or fixture orders randomly. If the seed comes from `System.currentTimeMillis()` and goes unlogged, failures cannot be reproduced with the exact data.

### 8.1. Use CI-Provided Seeds and Log Right at Test Start

~~~java
import java.util.SplittableRandom;

public final class TestRandom {
    public static long configuredSeed() {
        return Long.parseLong(
            System.getProperty("it.seed", "20261212"));
    }

    public static SplittableRandom forScenario(String caseId) {
        long seed = configuredSeed();
        // Illustrative only. For stability across JDKs/algorithms,
        // define a versioned hash/PRNG or save generated fixtures.
        long derived = seed ^ (long) caseId.hashCode();
        return new SplittableRandom(derived);
    }
}
~~~

~~~java
@Test
void createsOrderWithSeededQuantity() {
    long seed = TestRandom.configuredSeed();
    SplittableRandom random =
        TestRandom.forScenario("createsOrderWithSeededQuantity");
    int quantity = random.nextInt(1, 6);

    System.out.printf(
        "TEST_SEED=%d quantity=%d%n", seed, quantity);
    // Seed + case ID + PRNG version + call order must all stay stable.
}
~~~

Store `seed` as signed 64-bit or define a clear canonical format; never log "randomized" while omitting the seed. When using a property-based testing framework, use the **framework-reported seed/counterexample** and its replay command rather than guessing another PRNG's seed.

### 8.2. Why Can the Same Seed Produce Different Data?

- PRNG call order changes when a fixture or branch is added.
- A shared `Random` is consumed concurrently across threads under varying schedules.
- Iterating over `HashMap`/`HashSet` or SQL results without `ORDER BY` before drawing random values.
- Hash/PRNG library or algorithm changes between versions.
- Seeds control only input generation; `UUID.randomUUID()`, clocks, networks, DB sequences, and Kafka offsets still vary.
- External services run their own RNGs outside JUnit's seed control.

**Rule:** treat seed + algorithm/version + fixture + call order as a single unit. For critical inputs, record the **redacted generated inputs** themselves, not only the seed.

### 8.3. Never Use Test Seeds for Security

`SplittableRandom` and `Random` are reproducible, not cryptographically secure entropy sources for production keys or tokens. Tests may use seeded PRNGs for synthetic fixtures; production secrets must use secure APIs and stay out of failure artifacts.

## 9. Non-Deterministic Sources a Seed Cannot Freeze

Even with a fixed clock and fixed seed:

- Threads can be scheduled in different orders.
- Kafka partition assignments and consumer rebalances vary.
- PostgreSQL row locks and transaction commit orders vary.
- TCP timeouts, packet loss, DNS caches, and connection pools vary.
- Retry/backoff jitter and circuit breaker states vary.
- Docker image tags can point to newer builds; runner CPU quotas vary.
- External providers do not necessarily support deterministic replay.

Race example:

~~~text
Thread A: reads stock=1
Thread B: reads stock=1
Thread A: updates stock=0
Thread B: updates stock=0
~~~

If a test relies on `Thread.sleep` to "order" threads, it can pass or fail randomly even with the exact same seed.

### 9.1. Controlling Interleavings When Needed

- Use `CountDownLatch`/`CyclicBarrier` at valid checkpoints to guarantee two transactions reach the point of contention.
- Give each thread its own transaction/connection when testing optimistic locking or deadlocks.
- Always pass finite timeouts to barriers so an early thread failure does not hang the suite.
- Log the sequence of milestones ("A read", "B read", "A commit", "B rollback") with correlation/test thread IDs.
- Never turn test-only barriers into production behavior; enable hooks only for integration tests where appropriate.

**Limitation:** a barrier reproduces one specific interleaving, not proof that all schedules are safe. Seeds do not replay OS schedulers; capture timelines/traces and test multiple deliberate interleavings.

## 10. Correlated Timestamps: Traces and Timelines

A consumer failure may originate from an HTTP request seconds earlier, an outbox publisher, a broker, or the database. Record timelines using **logical milestones + UTC timestamps**:

~~~text
runId=ci-58241 attempt=1 test=OrderExpiryIT
seed=68341 clockMode=FIXED businessNow=2026-12-12T01:59:59Z
2026-12-12T02:00:00.001Z [API] request-start requestKey=it-7fe...
2026-12-12T02:00:00.028Z [DB] order/outbox transaction committed
2026-12-12T02:00:00.081Z [Kafka] producer ack partition=0 offset=39
2026-12-12T02:00:00.127Z [consumer] event received eventId=e83...
2026-12-12T02:00:00.179Z [consumer] transaction rolled back SQLSTATE=23505
2026-12-12T02:00:00.355Z [test] expected=APPLIED actual=RETRYING
~~~

This is an illustrative log sample; instrumentation itself must emit real observations. Never "fill in" unobserved milestones or claim a transaction committed based on a pre-commit log.

### 10.1. Separate Correlation IDs

| ID | Purpose |
|---|---|
| `runId` | Single pipeline invocation |
| `testCaseId` | Single scenario / parameterized test |
| `attempt` | Run/retry attempt of the test |
| `requestKey` | Single business intent / API request |
| `traceId` | Cross-service distributed trace |
| `eventId` | Single logical event preserved across redeliveries |
| `orderId` | Aggregate/business identity |
| `seed` | Input to random generator, not a business ID |

Never collapse these into one UUID if their lifecycles differ; one request can emit multiple events, and one event can undergo multiple processing attempts.

### 10.2. Record Two Metrics for Latency

Log both `observedAtUtc` and `elapsedMillis` measured by a monotonic clock. Across hosts with clock skew, comparing wall timestamps can misorder events; trace propagation, server spans, broker offsets, and causal sequences establish true order. Never calculate network latency by subtracting two wall timestamps from unsynchronized machines.

## 11. Failure Manifest: Structured Data for Replay

Sample artifact (synthetic placeholder data, **not** output from an actual test run):

~~~json
{
  "schemaVersion": "test-failure-context/v1",
  "runId": "ci-58241",
  "attempt": 1,
  "test": {
    "class": "com.example.order.OrderExpiryIT",
    "method": "expiresExactlyAtDeadline",
    "displayName": "expiry boundary / coupon",
    "parameterCase": "at-deadline"
  },
  "failure": {
    "observedAtUtc": "2026-12-12T02:00:00.412Z",
    "type": "AssertionFailedError",
    "expected": "HTTP 201",
    "actual": "HTTP 409",
    "traceId": "7b93...",
    "requestKey": "it-7fe..."
  },
  "time": {
    "businessClockMode": "FIXED",
    "businessInstant": "2026-12-12T01:59:59Z",
    "jvmZone": "UTC",
    "locale": "vi-VN",
    "dbTimeSource": "PostgreSQL transaction_timestamp",
    "deadline": "2026-12-12T02:00:00Z"
  },
  "random": {
    "seed": "68341",
    "generator": "SplittableRandom",
    "generatorVersion": "JDK-21",
    "fixtureVersion": "coupon-fixture-v3"
  },
  "build": {
    "commit": "a1b2c3d4",
    "jdk": "21.0.x",
    "testTask": "integrationTest",
    "ciJobId": "58241",
    "shard": "2-of-6"
  },
  "environment": {
    "os": "linux-x64",
    "postgresImage": "postgres:16-alpine",
    "kafkaImage": "apache/kafka-native:3.8.0",
    "springProfile": "integration-test",
    "dockerAvailable": true,
    "timezoneDataVersion": "record-from-runtime"
  },
  "observations": {
    "ordersCommitted": 0,
    "outboxCommitted": 0,
    "consumerLastState": "NOT_APPLICABLE"
  },
  "replay": {
    "clock": "2026-12-12T01:59:59Z",
    "seed": "68341",
    "requires": "same fixture, migrations, broker/DB versions"
  }
}
~~~

**Never write placeholder strings like `"record-from-runtime"` into real artifacts**: at runtime, populate the actual collected version or honestly record `unknown`/`unavailable`. Never claim this manifest guarantees reproducing network races simply because all fields are present.

### 11.1. Separating Manifests from Sensitive Data

Apply allowlist logging:

- Allowed: test ID, non-secret feature flags, JVM timezone, image versions, SQLSTATE, topic names, record offsets, synthetic fixture IDs.
- Needs redaction: raw HTTP bodies with PII, SQL bind values containing customer info, payment fields, access tokens, cookies, JDBC URLs with credentials.
- Strictly forbidden: raw env dumps, private keys, passwords, auth tokens, production customer data.
- Filter secrets from exception messages before writing CI artifacts.
- For JSON snapshots/fixtures, use synthetic data or encrypt/hash sensitive fields per policy.

Failure artifact retention and access permissions must match sensitivity levels. Never let correlation IDs become a place to embed real emails or phone numbers.

## 12. Capturing Environment Metadata Without Dumping the Entire Environment

Illustrative test helper:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

public final class TestEnvironmentSnapshot {

    public static Map<String, String> capture() {
        Map<String, String> values = new LinkedHashMap<>();
        values.put("observedAtUtc", Instant.now().toString());
        values.put("jvmZone", ZoneId.systemDefault().getId());
        values.put("locale", Locale.getDefault().toLanguageTag());
        values.put("javaVersion",
            System.getProperty("java.version", "unknown"));
        values.put("osName",
            System.getProperty("os.name", "unknown"));
        values.put("osArch",
            System.getProperty("os.arch", "unknown"));
        values.put("seed",
            System.getProperty("it.seed", "20261212"));
        values.put("clockMode",
            System.getProperty("it.clock.mode", "SYSTEM_UTC"));

        // Only explicitly allowlisted environment variables.
        values.put("ciRunId",
            System.getenv().getOrDefault("CI_RUN_ID", "local"));
        values.put("commit",
            System.getenv().getOrDefault("GIT_COMMIT", "unknown"));
        return values;
    }
}
~~~

**Note:** `System.getenv()` here queries **only two allowlisted names**; never serialize the entire environment map because it often holds secrets. Actual CI env variable names differ across GitHub Actions, GitLab, and Jenkins; map them to `CI_RUN_ID`/`GIT_COMMIT` in the runner or write an appropriate adapter.

In every test, log versions and seeds **before executing steps that might fail**. Recording only in `@AfterEach` risks losing the manifest on process kills, OOMs, or hangs. Emit metadata at test start and append failure details in a later callback.

## 13. JUnit Jupiter Extension: Writing Artifacts on Test Failure

One approach registers an extension that records metadata at test start and writes JSON when a test method throws an exception or assertion failure.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.extension.AfterTestExecutionCallback;
import org.junit.jupiter.api.extension.BeforeEachCallback;
import org.junit.jupiter.api.extension.ExtensionContext;

public final class FailureContextExtension
        implements BeforeEachCallback, AfterTestExecutionCallback {

    private static final ExtensionContext.Namespace NS =
        ExtensionContext.Namespace.create(
            FailureContextExtension.class);

    private static final ObjectMapper JSON = new ObjectMapper();

    @Override
    public void beforeEach(ExtensionContext context) {
        context.getStore(NS).put(
            "startedNanos", System.nanoTime());

        // Emit metadata early for CI, even if a timeout
        // or crash happens before the final callback.
        context.publishReportEntry(Map.of(
            "testId", context.getUniqueId(),
            "it.seed", System.getProperty("it.seed", "20261212"),
            "it.clock.instant",
                System.getProperty("it.clock.instant", "SYSTEM"),
            "java.version",
                System.getProperty("java.version", "unknown")
        ));
    }

    @Override
    public void afterTestExecution(ExtensionContext context) {
        if (context.getExecutionException().isEmpty()) {
            return;
        }

        long start = context.getStore(NS)
            .get("startedNanos", Long.class);
        long elapsedNanos = System.nanoTime() - start;

        String runId = System.getenv()
            .getOrDefault("CI_RUN_ID", "local");
        String attempt =
            System.getProperty("it.attempt", "1");

        Map<String, Object> report = new LinkedHashMap<>();
        report.put("schemaVersion", "it-failure/v1");
        report.put("testId", context.getUniqueId());
        report.put("testName", context.getDisplayName());
        report.put("runId", runId);
        report.put("attempt", attempt);
        report.put("failedAtUtc", Instant.now().toString());
        report.put("elapsedNanos", elapsedNanos);
        report.put("seed",
            System.getProperty("it.seed", "20261212"));
        report.put("businessClockInstant",
            System.getProperty("it.clock.instant", "SYSTEM"));
        report.put("zone",
            java.time.ZoneId.systemDefault().getId());
        report.put("javaVersion",
            System.getProperty("java.version", "unknown"));
        report.put("exceptionType",
            context.getExecutionException().orElseThrow()
                .getClass().getName());

        // Do not store raw unredacted exception messages/stack traces.
        // Test artifacts must allowlist vetted fields only.
        String filename =
            "failure-" + UUID.randomUUID() + ".json";
        Path target = Path.of(
            "build", "reports", "integration-failures", filename);

        try {
            Files.createDirectories(target.getParent());
            String json = JSON.writerWithDefaultPrettyPrinter()
                .writeValueAsString(report);
            Files.writeString(
                target, json, StandardCharsets.UTF_8);
            context.publishReportEntry(
                "failureContextFile", target.toString());
        } catch (IOException ex) {
            // Never mask the original assertion failure with a diagnostic write error.
            context.publishReportEntry(
                "failureContextWriteError",
                ex.getClass().getSimpleName());
        }
    }
}
~~~

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@ExtendWith(FailureContextExtension.class)
class OrderExpiryIT {
    // Tests with Clock, fixtures, Testcontainers...
}
~~~

### 13.1. What This Extension Proves and Does Not Prove

- `beforeEach` captures monotonic start and publishes seed/clock properties before the test method runs.
- `afterTestExecution` observes exceptions from **the test method** and writes minimal JSON; on assertion failure, the file helps reconstruct the scenario.
- Failures inside `@BeforeEach`, `@AfterEach`, process crashes, JVM OOMs, abrupt terminations, or CI runner kills may **not be fully captured** by this extension. Pair it with JUnit Platform listeners, test-task reports, runner logs, and artifact upload policies to cover other lifecycle phases.
- `TestWatcher` is another option for observing finished test outcomes, yet callbacks are still unguaranteed on JVM kill and do not replace build-level diagnostics.
- `Instant.now()` inside the extension is **real failure observation time**; never substitute it for a frozen business `Clock`. Property `it.clock.instant` is merely a declared setting; if the Clock bean pulls its instant elsewhere, record **the actual Clock bean** or snapshot at the domain boundary.
- A UUID-suffixed filename per run avoids collisions for artifact identity; replay relies on seed/test ID/config inside the file, not the filename.
- Exception messages and SQL bind values can contain sensitive data; log only exception types or redacted text.

**Necessary additions for a production-grade harness:** version the failure manifest schema, verify directory write permissions, upload artifacts with retention policies, and surface write errors clearly. Never silently treat "no artifact found" as proof the test passed.

## 14. Controlled Replay Commands: Gradle, JUnit, and `Clock`

For a truly reproducible replay command, properties passed to Gradle **must be forwarded to the test JVM**, rather than living solely in the Gradle daemon.

### 14.1. Example Gradle Groovy DSL Configuration

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()

    systemProperty 'it.seed',
        (project.findProperty('itSeed') ?: '68341').toString()

    systemProperty 'it.clock.instant',
        (project.findProperty('itClock')
            ?: '2026-12-12T01:59:59Z').toString()

    systemProperty 'it.zone',
        (project.findProperty('itZone') ?: 'UTC').toString()

    systemProperty 'user.timezone',
        (project.findProperty('itZone') ?: 'UTC').toString()

    systemProperty 'it.attempt',
        (project.findProperty('itAttempt') ?: '1').toString()

    testLogging {
        events 'FAILED', 'SKIPPED'
        exceptionFormat 'FULL'
    }
}
~~~

If the build defines a separate `integrationTest` task, ensure it receives this configuration too (e.g., it is also of type `Test`). Never assume classes ending in `IT` are automatically discovered by Gradle's `test` task; configure source sets, filtering, and task wiring explicitly in the project.

### 14.2. Clock Bean Reading Replay Properties

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class ReplayClockITConfig {
    @Bean
    @Primary
    Clock replayClock() {
        Instant fixed = Instant.parse(
            System.getProperty(
                "it.clock.instant", "2026-12-12T01:59:59Z"));
        ZoneId zone = ZoneId.of(
            System.getProperty("it.zone", "UTC"));
        return Clock.fixed(fixed, zone);
    }
}
~~~

This forwards `-PitClock` into system property `it.clock.instant` and reads it inside the test bean. Never leave `Clock.systemUTC()` active in a replay bean while writing `"FIXED"` in the manifest.

### 14.3. Illustrative Replay Command

~~~bash
./gradlew integrationTest \
  --tests 'com.example.order.OrderExpiryIT' \
  -PitSeed=68341 \
  -PitClock=2026-12-12T01:59:59Z \
  -PitZone=UTC \
  -PitAttempt=2
~~~

This command is meaningful only when the project defines the `integrationTest` task, test filter, and service fixtures. On Windows PowerShell, use `.\gradlew.bat` and put options on one line or use PowerShell line continuation; the backslash syntax above is for POSIX shells.

**Full-context replay** also needs the Git SHA, Testcontainers images, migration versions, generated inputs, feature flags, retry history, and fault injections. Matching `itSeed` and `itClock` alone does not synchronize broker consumers or DB schedulers.

### 14.4. Seeds for Parameterized Tests

With `@ParameterizedTest`, each case needs a stable identity to derive its PRNG:

~~~java
@ParameterizedTest(name = "quantity {0}")
@ValueSource(ints = {1, 2, 5})
void checksQuantity(int quantity) {
    SplittableRandom random = TestRandom.forScenario(
        "checksQuantity/q=" + quantity);
    int discount = random.nextInt(0, 100);
    // Assertions using quantity and discount.
}
~~~

If the test name or parameter order changes, string-derived seeds shift. Therefore, on failure, **record the actual generated inputs**; never rely solely on framework-rendered display names.

## 15. Testcontainers and Environment Metadata on Failure

When integration tests depend on PostgreSQL, Kafka, Redis, or HTTP stubs, record which versions and configurations ran.

### 15.1. Useful Metadata to Capture

| Component | Should Record | Should Not Record |
|---|---|---|
| PostgreSQL container | Image tag/digest if known, `server_version`, `TimeZone`, isolation, migration version, startup/health | Passwords, raw JDBC URLs containing credentials |
| Kafka container | Image/tag, topic, partition count, serializer, group ID, offset, ack mode, retry/DLT policy | SASL credentials, secrets |
| Redis container | Image/version, TTL config/key prefix, logical test DB | Entire keyspaces from other environments |
| HTTP stub/provider | Stub version/scenario, response status, delay/fault mode, request count | Authorization headers, raw PII payloads |
| Docker/CI runner | Docker availability, architecture, CPU/memory limits, shard, runner type | Host secrets / full env dumps |
| Spring application | Active profiles, relevant feature flags, Spring/JDK versions | Entire `application.yml` if containing secrets |

Image tags like `postgres:16-alpine` can change over time. For long-term replay, record the image digest/immutable reference and how the real version was fetched rather than assuming a mutable tag always yields identical bytes.

### 15.2. Querying Real Settings from PostgreSQL

~~~sql
select current_setting('server_version') as pg_version;
select current_setting('TimeZone') as pg_timezone;
select current_setting('transaction_isolation') as isolation;
select clock_timestamp() as db_observed_at;
~~~

`server_version` and timezone can be retrieved via the application's JDBC connection. With migration tools like Flyway/Liquibase, you can record the schema history version **if relevant to test scope**; do not inspect unrelated configuration files outside scope during worker tasks.

### 15.3. Bounded Comparison of App Clock vs. DB Clock

~~~java
Instant appBefore = Instant.now();
OffsetDateTime dbObserved = jdbc.queryForObject(
    "select clock_timestamp()",
    (rs, i) -> rs.getObject(1, OffsetDateTime.class));
Instant appAfter = Instant.now();
Instant dbInstant = dbObserved.toInstant();
~~~

If both processes' clocks are well synchronized, `dbInstant` normally falls near `[appBefore, appAfter]`. Network latency, driver buffering, and skew exist, so never treat this measurement as microsecond-accurate evidence. If the DB instant falls far outside the expected range, log suspected clock skew and inspect NTP/container time. Never alter a shared CI runner's system clock to "fix" a test.

### 15.4. Context Caching and Lifecycle Affect Replay

Spring TestContext can cache `ApplicationContext` instances containing `Clock` beans, connection pools, and Testcontainers wiring. If a test mutates a `Clock` bean or fake provider without resetting, subsequent tests inherit stale state. If containers are reused, databases/topics hold leftover state.

- Prefer an immutable fixed `Clock` per context variant.
- Use dedicated fixture ownership and correlation IDs.
- Reset fake server queues and probes within proper scopes.
- Never stop a container still referenced by a cached context.
- When strict isolation is needed, use dedicated databases/schemas/containers or distinct context configs.
- Record reuse/no-reuse mode, context profiles, and initialization/migration state.

## 16. Failure Checkpoints Across Every API–DB–Messaging Boundary

An order test spanning multiple services needs evidence at each boundary, not a single end timestamp.

### 16.1. API and External HTTP

Record at minimum:

- Request ID / correlation ID and request start timestamp.
- HTTP method, URL **template** (omit PII query parameters), timeout policy, attempt number.
- Response status, codec/contract outcome, or root cause exception type.
- Elapsed time measured via monotonic timer.
- Business response code distinguishing timeouts from validation rejections.

**Do not treat** an HTTP 503 returned by the API as direct proof of a remote HTTP 503: the API may map a TCP timeout to 503. Inspect the provider/stub journal and root cause to tell them apart.

### 16.2. Service and Transaction

Record:

- Transaction started, committed, rolled back, or unknown; never log "committed" before commit completes.
- Request/event/aggregate ID to query owned rows.
- `SQLSTATE` when a database exception occurs.
- Isolation level and lock wait/timeout if races involve transactions.
- Data fixture version and schema migration version.
- Count of **committed** order/outbox/dedup rows, not merely entities persisted in an open `EntityManager` transaction.

### 16.3. Messaging

Record:

- Producer ACK timestamp and topic/partition/offset from `SendResult`.
- Stable event ID, Kafka key, header schema version.
- Consumer received/processed/failed timestamps alongside group ID and attempt number.
- DLT reason/exception type and retry budget.
- Offset commits whenever commit semantics are under test.
- Downstream projection/ledger effects and terminal business outcome by event ID.

Producer ACK and consumer DB commit are separate checkpoints. Bugs appearing only during consumer rebalances or retries may not replay from seed alone without recording attempts, partitions, and event order.

### 16.4. Timeline with Causal Ordering

~~~text
run=ci-58241 seed=68341
t=02:00:00.001Z api.start requestKey=R
t=02:00:00.028Z db.commit outbox.eventId=E
t=02:00:00.081Z kafka.ack partition=0 offset=39
t=02:00:00.127Z consumer.receive eventId=E attempt=1
t=02:00:00.179Z db.rollback SQLSTATE=23505
t=02:00:00.355Z test.timeout expected=APPLIED actual=RETRYING
~~~

This is an illustrative example. Because logs across processes can suffer clock skew, **correlation IDs, trace parent-child spans, partition offsets, and business states** are just as important as timestamps. `db.rollback` must be emitted by transaction instrumentation, not guessed from an arbitrary logged exception.

## 17. Fixed Clocks Do Not Replace Asynchronous Waiting

A test can freeze business time while Kafka consumers still poll on real schedulers, PostgreSQL runs transactions in real time, and network timeouts measure wall elapsed time.

### 17.1. Awaitility Polls Conditions Instead of Sleeping

~~~java
publisher.publish(event);

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row = probe.findByEventId(event.eventId())
            .orElseThrow();
        assertThat(row.status()).isEqualTo("APPLIED");
    });
~~~

`Clock.fixed` keeps business-logic outputs deterministic; `Awaitility` handles consumers finishing **at a later moment**. They solve two different problems.

When proving no side effect occurred, do not merely wait for a timeout and query empty. Wait for the terminal `REJECTED`/DLT outcome or a defined handler-completion checkpoint, and only then assert the row does not exist.

### 17.2. Virtual Time Only Affects Configured Schedulers

In Reactor, `StepVerifier.withVirtualTime` controls specific reactive schedulers/timers. It **does not advance time for Kafka brokers, PostgreSQL, TCP sockets, or external `ScheduledExecutorService` instances**. A reactive virtual-time test proves behavior only within the virtualized scheduler/stream boundary.

### 17.3. Do Not Demand Millisecond-Exact Timeouts

Assertions like "must time out in exactly 500 ms" flake under CI load, GC, and pool contention. Verify instead:

1. Right error type (e.g., read timeout rather than business rejection).
2. No invalid domain outcome.
3. Finite total deadline.
4. No unexpected side effects after the terminal point.
5. Real elapsed duration logged for investigation, without using `±1 ms` as a correctness oracle unless contracted.

## 18. Synchronizing Concurrency: Seeds, Barriers, and Timelines Complement Each Other

Two runs with identical seeds can still produce different outcomes under different transaction interleavings. To reproduce lost updates or optimistic conflicts deterministically, place a barrier after reading state.

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch releaseWrites = new CountDownLatch(1);

// Inside each worker transaction, after reading the same version:
bothRead.countDown();
if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting for release");
}
// Then attempt the update in an independent transaction.

// On the orchestration thread:
if (!bothRead.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Workers did not reach read point");
}
releaseWrites.countDown();
~~~

This is an illustrative code sketch, not a standalone test: it needs an executor, separate Spring `TransactionTemplate`/transactions per thread, `try`/`finally` latch releases, and cleanup. If a worker fails before reaching the barrier, the orchestrator must unblock and fail with diagnostics rather than hanging CI.

Record in the failure artifact:

- Seed and initial row/version data.
- Thread/transaction IDs at each checkpoint.
- Logical event order: `A.read`, `B.read`, `A.write`, `B.rollback`.
- Isolation level and optimistic lock/`SQLSTATE` if applicable.
- Lock wait duration and final transaction states.

**Limitation:** a barrier controls only a few specific points; it does not prove correctness across all possible interleavings. Closer replay requires fault hooks, simulated deterministic schedulers, or model-based exploration.

## 19. When Replay Fails to Reproduce: Three Distinct Levels

| Level | Held Fixed | Not Held Fixed | Valid Conclusion |
|---|---|---|---|
| Replay input | Seed, fixture, request payload, clock instant | Scheduling, broker, network, lock order | Same input, not guaranteed same failure |
| Replay scenario | Input + environment images/config + fault scenario + correlation | Partial interleavings/host load | Closer to original conditions, outcome may still vary |
| Replay interleaving | Input + synchronization checkpoints/fault injection + tx isolation | Uncontrolled external dependencies/clocks | Likely to reproduce the specific race |
| End-to-end reproduction | All critical boundaries reconstructed | Production-only dependencies | Strong evidence, though never 100% identical to prod |

"Could not reproduce" does not mean the bug does not exist. It can signal differing inputs, a missed timing window, an uncontrolled race, or environment drift.

### 19.1. Step-by-Step Investigation Plan

1. Verify the test filter/task actually ran the right test and parameter case.
2. Rerun with identical Git SHA, seed, fixture, fixed clock, timezone, image, and migrations.
3. Compare generated inputs and initial DB/broker state, not just the seed.
4. Compare the first divergent event in the timeline and terminal states.
5. Disable shared state across tests; run standalone, then full suite/shard to detect order dependence.
6. If it fails only in parallel, record and control interleavings using barriers or fault injection.
7. If it fails only in CI, inspect CPU quotas, networking, timezone/tzdb, Docker version, clock skew, connection pools, and test reports.
8. Once fixed, keep a regression test focused on the business invariant rather than padding retries or sleeps to turn the pipeline green.

## 20. Matrix of Time Failures and Evidence to Preserve

| ID | Symptom | Minimum Capture | Proper Test Design |
|---|---|---|---|
| TD-01 | Expiry fails near deadline | Business instant, deadline, zone, precision | Fixed Clock; test before/at/after boundary |
| TD-02 | Fails only on differently zoned runner | `ZoneId`, JVM timezone, `Locale` | Explicit UTC + boundary conversion |
| TD-03 | DST transition failures | IANA zone, local time, tzdb/JDK version | Valid offsets / gap-overlap cases |
| TD-04 | DB `created_at` differs from Java time | App/DB timestamps, SQL function, skew | Shared clock owner or bounded assertion |
| TD-05 | Redis TTL expires unexpectedly | Redis TTL/key/prefix, app time, network delay | Real TTL probe + bounded wait; do not just freeze JVM |
| TD-06 | Retry backoff test flakes | Attempt count, jitter seed, elapsed, deadline | Bounded policy, poll terminal state |
| TD-07 | Same seed, different fixtures | PRNG version, generated inputs, call order | Record actual inputs and case ID |
| TD-08 | Concurrency fails only in parallel | Barrier milestones, thread/tx IDs, lock state | Controlled transactions/interleavings |
| TD-09 | Consumer lag | Event time, broker append, partition/offset, group lag | Await eventual effect with timeout |
| TD-10 | Kafka duplicate processing | Event ID, attempt, DB marker, offset | Idempotent side effects |
| TD-11 | Docker image drift | Image digest/version, migration, test task | Pin versions/digests sensibly |
| TD-12 | Passes locally, fails in CI | Commit, JVM flags, CPU, shard, timezone, env | Replay exact run context |
| TD-13 | `AfterEach` cleanup masks side effects | Cleanup timing, request ID, SQL probe | Assert before cleanup; delete by owner |
| TD-14 | CI rerun passes after first failure | Distinct attempt/run ID, original artifact | Preserve first-failure evidence |
| TD-15 | Clock fixed yet scheduler does not fire | Clock mode, executor scheduler, task trigger | Control scheduler independently |
| TD-16 | Randomized test cannot replay | Seed, PRNG algorithm, generated values | Seeded inputs + example-based regression |

Never collapse everything into one "determinism integration test": TD-01/03 fit unit/clock level; TD-04/05 need real DB/Redis; TD-09/10 need real brokers/consumers; TD-08 needs transaction synchronization.

## 21. CI Runner: Metadata Must Survive Even Pre-Assertion Failures

A capture pipeline can use **three layers**:

1. **Preflight manifest:** at job/test start, record Git SHA, task, JDK, OS, zone, seed, clock config, shard, image versions, and allowlisted feature flags.
2. **Per-scenario evidence:** request/event IDs, generated fixtures, fault injections, and correlated observations/timelines.
3. **Failure bundle:** JUnit XML, exception types, redacted logs, SQL/broker probes, replay command, and last known state. Configure CI workflows to upload even when the test task fails.

### 21.1. Distinguish Application Retries from CI Reruns

- Application retries: one operation issuing multiple HTTP/Kafka attempts within **the same test run**.
- CI rerun: a test method/chunk re-executed after failure with a distinct **attempt**.

If CI auto-reruns turn a job green, retain the **attempt=1** artifact and flag the test as flaky/rerun. Never overwrite attempt 1's failure with attempt 2's pass and lose the original seed/clock.

### 21.2. Never Collect Environment Metadata by Dumping All Secrets

Never put raw `env`, `printenv`, full Spring environments, or all system properties into artifacts where secrets exist. Use an explicit allowlist (e.g., `JAVA_VERSION`, `CI_RUN_ID`, `GIT_COMMIT`, `TZ`), and for Docker record only necessary container metadata—never container env passwords.

### 21.3. Avoid Oversharing and Unstable Data

- Record test source identifiers if needed, without leaking personal laptop home directories or usernames into public logs.
- Use UTC ISO-8601 timestamps; include zone IDs when business logic depends on local time.
- Prefer test run IDs, event IDs, and fixture keys over dumping entire database tables.
- Never log full request bodies containing PII; use payload schemas/hashes and synthetic test data.
- Never log credentials, `Authorization` headers, or cookies.
- If storing network traces, enforce dedicated retention and redaction policies.

## 22. Practice Exercises

### Exercise A — Designing a Failure Manifest

`OrderExpiryIT` fails in CI yet passes locally. The only log is `"Expected 201, actual 409"`.

**Task:** design a manifest with at least ten fields across four groups: time, seed/input, environment, and observation. Explain which field identifies **business Clock** and which records **when the test harness observed the failure**.

**Guided Answer:** `businessClockInstant`, `deadline`, `timestampUtc`, JVM zone, DB timezone, seed, generated inputs, Git SHA, JDK, image versions, `requestKey`/`traceId`, expected/actual status, and `SQLSTATE` if present.

### Exercise B — Boundary Expiry and Precision

A coupon deadline is `2026-12-12T02:00:00Z`; the contract states it expires at or after the deadline. Write three cases: before deadline, exact deadline, and after deadline. Inject `Clock.fixed` in each case. If the DB stores only microsecond precision, explain why test instants must align or normalize precision.

**Hint:** before deadline `false`, exact deadline `true`, after deadline `true`. Never use `Thread.sleep` to wait for the boundary.

### Exercise C — Same Seed, Different Outcomes

Two runners share seed `68341` and identical JSON payloads, yet one run creates a duplicate order while the other creates one. List at least five **non-seed** causes: thread interleaving, transaction isolation, Kafka redelivery, listener offsets, retries, shared fixtures, container drift, external provider latency. Design barriers/correlations and DB probes to prove the race.

### Exercise D — Which Clock Is Actually Frozen?

A Spring service injects a fixed `Clock`, yet the repository runs `INSERT ... created_at = now()`. A test asserting `created_at == businessClockInstant` fails. Explain the discrepancy, pick one clear clock owner, and fix the test/application per business intent.

### Exercise E — Gradle Replay

Given the failure manifest:

~~~json
{
  "test": "com.example.order.OrderExpiryIT",
  "seed": "68341",
  "businessInstant": "2026-12-12T01:59:59Z",
  "zone": "UTC",
  "task": "integrationTest"
}
~~~

Write the `./gradlew integrationTest --tests ...` command and the Gradle `systemProperties` needing forwarding. Name three additional facts that make replay more reliable: Git SHA, image digest/migration version, and generated fixture/attempt.

### Exercise F — Log Ordering Across Multiple Hosts

An API host logs `02:00:00.200Z` while a Kafka worker logs `02:00:00.100Z` for an event emitted by that API. Did the worker definitely run before the API?

**Answer:** No. Host clock skew, log buffering, and differing event creation vs. processing timestamps explain the inversion. Use parent-child trace spans, Kafka offsets, correlation/event IDs, and commit checkpoints to establish causal order; measure durations with a monotonic clock within each process.

### Exercise G — Failing Fast Without Losing Diagnostics

A consumer test waits 10 seconds for a side effect and times out. Add missing failure details:

- Event ID, topic/partition/offset, group ID, key.
- Whether producer ACK succeeded or failed.
- Latest outcome / DB marker / projection state.
- Consumer retry/DLT state and root exception type.
- Clock mode, seed, timezone, run/attempt ID.
- Replay command and image versions.

Explain why simply raising the timeout from 10 to 60 seconds can mask defects.

### Exercise H — Reproducing a Race

Two concurrent transactions read the same row version. Use `CountDownLatch` to guarantee both finish reading before either writes, then assert one commits and one hits an optimistic conflict per contract. Record initial version, thread IDs, commit/rollback outcomes, and isolation level. The same seed alone does not replace barriers.

## 23. Checklist Before Concluding a Test Is Reproducible

- [ ] Test title/purpose and exact scenario/parameter case are recorded.
- [ ] Run ID, attempt/shard ID, and Git SHA are captured.
- [ ] Failure timestamp is UTC ISO-8601, kept distinct from business clock instant.
- [ ] Both wall-clock observations and monotonic elapsed times are recorded when measuring durations.
- [ ] `ZoneId`, JVM timezone/locale, and tzdb/JDK version are recorded when calendar logic depends on zones.
- [ ] Clock ownership is explicitly identified: application, DB, provider, or broker.
- [ ] When business time must be fixed, services receive `Clock` via DI with no hidden `Instant.now()` at relevant boundaries.
- [ ] DB `now()`/`clock_timestamp()` are never assumed to obey a fixed Java `Clock`.
- [ ] Timestamp precision/rounding and inclusive/exclusive deadlines are documented in the contract.
- [ ] Randomized tests record seeds, PRNG algorithm/version, and enough generated inputs to replay.
- [ ] PRNGs are never shared uncontrollably across threads.
- [ ] Fixtures, queries, and sorts have deterministic order without relying on iteration order or `SELECT` without `ORDER BY`.
- [ ] Fixed seeds are never used to generate production secrets.
- [ ] Properly scoped correlation IDs, `requestKey`, `eventId`, and aggregate IDs exist.
- [ ] Tests wait on conditions with finite timeouts rather than fixed sleeps as oracles.
- [ ] Negative assertions verify terminal states or explicit processing completion checkpoints.
- [ ] Controlled barriers/fault injection are used when concurrency interleavings must be reproduced.
- [ ] Spring TestContext and Testcontainers lifecycles do not leak state across tests.
- [ ] PostgreSQL/Kafka/Redis image versions and runner environment details are logged when relevant.
- [ ] Same seed is never assumed to yield identical scheduler, network, or offset ordering.
- [ ] Failure artifacts capture expected/actual and root exception type rather than generic statuses hiding the failing layer.
- [ ] Replay commands forward the right Gradle properties into the test JVM.
- [ ] Test tasks/filters genuinely discover and execute the intended scenario.
- [ ] Original failure artifacts are preserved even if a CI rerun passes.
- [ ] Logging/redaction never leaks credentials, PII, raw sensitive payloads, or full env dumps.
- [ ] Conclusions state only what was **observed and verified**, avoiding unsupported claims of full determinism.

## 24. Summary

**Recording timestamps, seeds, and environment conditions on failure is part of test design, not an afterthought once CI turns red.** Absolute instants must be recorded in UTC with explicit clock sources; elapsed durations must use monotonic timers; deadline-driven business logic must inject `Clock`; randomized inputs need logged seeds, algorithms, and fixtures; and every failure needs run/attempt IDs, Git/JDK/container versions, correlation IDs, and actual observations.

Identical seeds do not guarantee reproducing thread scheduling, Kafka redeliveries, PostgreSQL lock ordering, or network timeouts. Combining **fixed business time + seeded inputs + fixture ownership + observation timelines + controlled interleavings when needed** produces actionable evidence to isolate flaky tests. With JUnit, Spring TestContext, and Testcontainers, an early, redacted, structured failure manifest lets teams replay key conditions and pinpoint failing boundaries rather than masking races with sleeps, retries, or bigger timeouts.
