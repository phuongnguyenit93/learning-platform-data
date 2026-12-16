# Verifying Tests Are Repeatable While Still Catching Real Integration Bugs

## 1. Problem: The Test Runs Consistently, Yet Is It Testing the Real System?

In the **Time and Determinism** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, integration testing aims to verify **real** interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation must make test suites trustworthy in CI, yet "trustworthy" does not simply mean "always green".

An invoice service sends notifications when invoices fall due:

```text
HTTP / scheduler
       |
       v
InvoiceReminderService
       |    Clock
       v
PostgreSQL: invoices + reminder_outbox
       |
       v
NotificationDispatcher ---> HTTP notification provider
```

Teams run into two opposite failures:

- **Unrepeatable tests:** pass before 00:00 and fail after 00:00; Kafka consumers lag in CI; fixed IDs collide with stale data; external HTTP provider sandboxes respond inconsistently. These are uncontrolled sources of non-determinism.
- **Always-green tests that miss real bugs:** mock `InvoiceRepository`, mock `Clock`, mock `NotificationGateway`, and assert only `verify(gateway).send(...)`; when a SQL migration is broken, a transaction fails to commit, a serializer renames a JSON field, or an HTTP endpoint signs headers wrong, the test still passes. That is an **illusion of safety** created by mocking away integration boundaries.

This lesson aims to achieve both simultaneously:

1. **Repeatability:** given identical preconditions, inputs, and observations, the verdict remains consistent across runs without depending on lucky timing or test order.
2. **Defect sensitivity:** tests are real enough to fail on SQL, transaction, schema, serialization, HTTP, broker, consistency, or timing bugs they claim to guard.
3. **Diagnosability:** when red, you know whether the defect sits in business logic, protocol, clocks, resources, or the harness—not merely a failed `Thread.sleep` or generic timeout.
4. **Maintainability:** fast enough for CI, isolated in resources, bounded in waits, and backed by reproducible evidence.

> **Core principle:** control **non-contractual sources of non-determinism** (clocks, randomness, fixtures, triggers, ordering), while **keeping real the boundaries where integration defects happen** (databases, transactions, HTTP serialization, messaging, storage). Never mock everything away just to stay green.

## 2. "Repeatable" and "Realistic" Are Two Independent Axes

Two distinct questions:

- **Repeatability:** if we rerun the exact scenario, does it reach the same pass/fail verdict?
- **Fidelity:** does the tested interaction faithfully represent how the application works in production?

| Test Design | Repeatability | Integration Bug Detection |
| --- | --- | --- |
| Mockito on all repositories + gateways | Usually high | Low for SQL, transactions, and HTTP |
| Live production cloud calls, `Instant.now()`, fixed sleeps | Often low | Real boundaries, yet high state/external contamination |
| PostgreSQL Testcontainers + fixed Clock + protocol-level HTTP fake | High when properly isolated | High across real SQL, transactions, and HTTP wire contracts |
| Kafka Testcontainers + real consumer + condition await + unique IDs | Higher than sleeps/shared offsets | Catches real broker, serialization, consumer, and commit bugs |
| Provider sandbox + dedicated test credentials/policies, contracted tests | Environment-dependent | Catches provider-specific quirks unsimulated locally |

**There is no "100% deterministic integration test" in the sense of identical thread scheduling, network packets, and Docker startup every run.** The practical target is a **deterministic verdict**: when the system upholds its contract within budget, the test passes reliably; when an invariant breaks, the test fails with clear evidence.

### 2.1. What Should Determinism Cover?

A test can be non-deterministic in **event arrival order** while staying deterministic in **business outcome**:

```text
Two notification messages processed in order A,B or B,A
  -> final projection holds exact two records, no duplicate IDs
  -> test asserts the result set rather than accidental order.
```

Conversely, when a contract **mandates ordering** (such as event version 1 before version 2 in the same partition), verify that order rigorously instead of replacing it with `containsExactlyInAnyOrder` just to turn a test green.

### 2.2. What Must Be Invariant vs. Allowed to Vary

| Property | Normally Needs to Be Invariant? | Example Assertion |
| --- | --- | --- |
| Business outcome | Yes | Each eligible invoice yields exactly one reminder intent |
| Byte/field integrity | Yes | JSON event carries exact `invoiceId`, `tenantId`, and deadline |
| Transaction atomicity | Yes | Invoice state and outbox intent commit or roll back together |
| Business error codes | Yes, per contract | 409 on version conflict, 404 when ID missing |
| Fixture UUIDs | Not fixed suite-wide | Allocate fresh IDs per test and assert **those exact** IDs |
| Testcontainers host ports | No | Read dynamic mapped ports; never hardcode 5432 |
| When scheduler thread fires | No, unless testing scheduler | Invoke service deliberately or await outcome |
| Row order without `ORDER BY` | No | Assert set membership or sort deliberately |
| Millisecond-exact runtime | No in functional CI | Finite deadline; keep SLO/performance tests separate |

## 3. Picking Integration Boundaries That Stay Fast Yet Catch Real Defects

```mermaid
flowchart LR
    J["JUnit test"] --> S["Real Spring service"]
    S --> C["Controllable fake Clock"]
    S --> JDB["Real Spring JDBC/JPA"]
    JDB --> PG[("PostgreSQL Testcontainers")]
    S --> OUT["Real outbox/consumer"]
    OUT --> HTTP["Real RestClient"]
    HTTP --> STUB[("MockWebServer/WireMock")]
    STUB -. "Captures request journal" .-> J
```

**Sensible substitution boundaries:** clocks and **external third-party services outside your control** (like email/payment providers) can be fake HTTP servers. Yet your application code building requests, serializing JSON, opening transactions, persisting rows, and invoking the real HTTP client must still execute.

### 3.1. "Keep Real — Control/Substitute — Evidence" Matrix

| Test | Keep Real | Control / Substitute | Defects Caught |
| --- | --- | --- | --- |
| SQL integration | Repository, JDBC, PostgreSQL migrations | Clock, fixtures, isolated Postgres container | Broken queries, constraints, transactions |
| HTTP adapter | `RestClient`/`WebClient`, serializers, headers, HTTP sockets | `MockWebServer`/WireMock | Wrong method/path/headers/body, status mapping, timeouts/retries |
| API -> DB | Controllers, scoped security, services, DB | Clock, IDs/fixtures, downstream HTTP stub | Binding, validation, transactions, response contracts |
| DB -> Kafka -> projection | Publisher, Kafka broker, consumer, database | Testcontainers broker, IDs, clock, trigger | Serdes, offsets, commits, eventual projections |
| Storage | Real S3 SDK, S3-compatible object store | MinIO Testcontainers | Buckets/keys, PUT/GET/HEAD/LIST/DELETE, bytes and metadata |
| Cloud contract | Real SDK and provider sandbox | Isolated test resources/credentials | IAM/KMS/region/provider-specific behavior |

**Never** use MinIO alone to conclude everything about AWS KMS, or `MockWebServer` to conclude the live provider genuinely enforces idempotency. These tests protect **the boundaries kept real**, not every class of contract test.

### 3.2. Sensitivity Must Be Proven, Not Claimed

A strong test has at least one **defect counterexample**:

- Change SQL `<= deadline` to `< deadline`: the exact-boundary test must fail.
- Drop the outbox unique constraint: the concurrent duplicate test must fail.
- Drop `@Transactional` or split two writes: the rollback test must fail.
- Rename `Content-Type` or a JSON property: the HTTP request assertion must fail.
- Change the Kafka routing key: the consumer/projection test must fail.

You do not need to **run project-wide mutation testing inside one lesson**; this is how to reason when writing test oracles. If a bug right at the claimed boundary does not turn the test red, the test does not verify what it claims.

## 4. Sources of Non-Determinism and Classification

| Source of Non-Determinism | Example | Control | Limitation |
| --- | --- | --- | --- |
| Wall clock | `Instant.now()` shifts between two assertions | Inject `java.time.Clock` | DB `now()` / broker time may still use another clock |
| Timezone/DST | `LocalDate` shifts when CI runs UTC | Declare business `ZoneId` and test DST points | Cannot alter providers' timezone rules |
| Randomness | UUIDs, property-test inputs | Stable seeds where needed; fresh UUIDs for isolation | Fixed suite-wide UUIDs cause collisions |
| Concurrent scheduling | Two threads run in varying order | Latches/barriers at exact checkpoints | Cannot cover all schedules |
| Network latency | HTTP broker/MinIO responds slowly | Local test servers + bounded deadlines | Does not measure production latency |
| Async delivery | Consumer commits slower than test | Await committed predicates | Never use sleeps to infer lost events |
| DB state | Stale fixtures, sequences/identities | Dedicated containers/schemas/IDs, cleanup | Shared static containers retain state across tests |
| Test order | Test A leaves rows for Test B | Independent tests; run reversed order | One green run does not prove order independence |
| Host environment | Locale, TZ, Docker CPU, OS | Explicit configs; pin images/BOMs | Cannot fully replicate production hardware |
| Third-party policies | Rate limits, IAM, tokens | Local HTTP fakes + sandbox contracts | Fakes are not real providers |

**Control principle:** vary **one source at a time** when isolating root causes; when intentionally testing real variability (retries, failovers, async ordering), inject **controlled variation** and assert stable invariants.

## 5. Time Involves More Than One Clock

In integration tests, at least four kinds of time coexist:

1. **Business/application time:** services read `Clock.instant()` to decide whether an invoice is due.
2. **Database time:** PostgreSQL `CURRENT_TIMESTAMP`/`now()`; in PostgreSQL, `now()`/`transaction_timestamp()` reflect **transaction start time**, not an advancing clock inside long transactions.
3. **Broker/external time:** Kafka record timestamps, token expiries, provider TTLs, Object Lock, retry headers.
4. **Monotonic elapsed time:** `System.nanoTime()`, measuring deadlines and latency inside one JVM.

Never freeze Java's `Clock` and claim **all** time in PostgreSQL, Kafka, and HTTP providers is frozen too. When two clocks disagree, tests still flake.

### 5.1. Pick One Time Source per Business Decision

If the rule is "send a reminder when `invoice.dueAt <= now`", read `now` from the injected `Clock` **once** and pass that value into SQL:

```java
Instant now = clock.instant();
jdbc.query("""
        SELECT id FROM invoices
        WHERE status = 'OPEN'
          AND due_at <= ?
        """, mapper, Timestamp.from(now));
```

This avoids comparing Java with a fake Clock while SQL evaluates PostgreSQL `now()` in real time. If production **intentionally** uses the DB clock as truth, design tests around DB semantics rather than quietly substituting another clock.

### 5.2. Use `Instant` for Points in Time, `Duration` for Spans, `ZoneId` for Local Rules

- `Instant` stores absolute instants for expiries/deadlines; maps to `TIMESTAMPTZ`.
- `Duration` expresses "15 minutes later" when the contract specifies an elapsed span.
- `LocalDate` + `ZoneId` expresses "start of business day in `Asia/Ho_Chi_Minh`" or a tenant's chosen timezone.
- `Period`/local calendars express "same day next month", unlike adding a fixed 30 × 24 hours.

Example:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate dueDate = LocalDate.of(2026, 12, 31);
Instant cutoff = dueDate
        .plusDays(1)
        .atStartOfDay(businessZone)
        .toInstant();
```

This illustrates a **start-of-next-day** cutoff when the rule says "through the end of Dec 31 local time"; never assume `dueDate.atStartOfDay()` means end-of-day expiry. In DST zones, calendar days are not always 24 hours; test transitions and local dates whenever relevant.

## 6. `java.time.Clock`: Fake Time Logic, Real DB Path

Inject `Clock` via constructor:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ReminderEligibility {
    private final Clock clock;

    public ReminderEligibility(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isDue(Instant dueAt) {
        return !dueAt.isAfter(clock.instant());
    }
}
```

Boundary test:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-01-02T12:00:00Z"),
        ZoneOffset.UTC);
ReminderEligibility eligibility =
        new ReminderEligibility(fixed);

assertThat(eligibility.isDue(
        Instant.parse("2026-01-02T11:59:59Z")))
        .isTrue();
assertThat(eligibility.isDue(
        Instant.parse("2026-01-02T12:00:00Z")))
        .isTrue();
assertThat(eligibility.isDue(
        Instant.parse("2026-01-02T12:00:01Z")))
        .isFalse();
```

This is a fast unit-level boundary check. Yet to catch broken SQL, you must **execute the equivalent condition against real PostgreSQL** in an integration test. A fake Clock makes DB tests stable; it **does not replace the DB with a mock**.

### 6.1. Fixed Clocks Prevent "Only Fails Across Midnight" Bugs

Avoid:

```java
LocalDate today = LocalDate.now();
createInvoiceDueAt(today);
Thread.sleep(3000);
assertReminderCreated();
```

If a test runs across timezones or crosses 00:00, `today` shifts. Use an anchor `Instant` and explicit business timezone; create overdue and future invoices relative to that anchor. Never read `Instant.now()` once in the fixture and again inside the service.

### 6.2. Watch Out for Shared Clocks in Spring Context Cache

A `MutableClock` helps test multiple points in time, yet as a shared singleton bean, parallel tests mutate each other's time. Options:

- Use immutable `Clock.fixed` scoped per class or dedicated context.
- Pass explicit time transparently into controlled use-case parameters if the API is designed that way.
- Use a mutable clock with parallel execution disabled for the class, resetting in `@BeforeEach`, ensuring no workers remain running.
- When tests need independent clocks, scope contexts/beans appropriately; never let a shared mutable static field silently corrupt other suites.

To avoid coupling, the PostgreSQL walkthrough below prefers an **immutable fixed Clock**.

## 7. Running Problem: Due-Invoice Reminders via Outbox

Suppose every open invoice receives **one first reminder** when `dueAt <= now`. If the job fires again or two replicas run concurrently, no second reminder intent may be created for that invoice; the notification provider may receive multiple delivery attempts, each carrying the same idempotency key.

### 7.1. Contract Specification

```text
Given:
  invoice OPEN, due_at <= business clock -> eligible
  invoice OPEN, due_at > business clock  -> not yet eligible
  invoice PAID                           -> ineligible

When:
  enqueuer runs through real Spring service against real PostgreSQL

Then:
  each eligible invoice has exactly one reminder_outbox row
  re-running enqueuer adds zero rows
  outbox belongs to right tenant/invoice
  delivered_at remains NULL before dispatch
  provider receives right HTTP JSON + Idempotency-Key
  after success response, row is marked delivered
```

A variant contract might permit periodic reminders; in that case `dedupe_key` must include `reminder_cycle_id` or business date rather than assuming once per invoice lifetime.

### 7.2. PostgreSQL Schema Using Real Migrations

```sql
CREATE TABLE invoices (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('OPEN', 'PAID', 'CANCELLED')),
    due_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE reminder_outbox (
    event_id UUID PRIMARY KEY,
    invoice_id UUID NOT NULL REFERENCES invoices(id),
    dedupe_key VARCHAR(180) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ
);

CREATE INDEX idx_invoices_tenant_due
    ON invoices (tenant_id, due_at, id)
    WHERE status = 'OPEN';
```

Tests run **PostgreSQL Testcontainers** with the application's actual migrations; never auto-generate tables with Hibernate `ddl-auto=create` and conclude production migrations are valid. `TIMESTAMPTZ` stores absolute instants without keeping original timezone names; apply local business rules before persisting or comparing deadlines.

**Invariants:**

- `UNIQUE(dedupe_key)` blocks double-enqueue even when two transactions race.
- `invoice_id` is a real foreign key; never enqueue for non-existent invoices.
- `created_at` is supplied by the application from its test-controlled `Clock`.
- `delivered_at` starts `NULL`; marking delivered is a separate step with the external provider.
- Database transactions protect DB writes only; they **do not** commit atomically with HTTP requests.

### 7.3. Execution Path and Time

```mermaid
sequenceDiagram
    participant T as JUnit / Scheduler
    participant C as Clock
    participant S as ReminderEnqueuer
    participant DB as PostgreSQL
    participant D as ReminderDispatcher
    participant H as HTTP Provider
    T->>S: enqueueDue(tenantId)
    S->>C: instant() -> fixed business now
    S->>DB: SELECT invoices due_at <= now
    DB-->>S: eligible rows
    S->>DB: INSERT outbox ON CONFLICT DO NOTHING
    S->>DB: COMMIT
    T->>D: dispatch(invoiceId)
    D->>DB: SELECT committed outbox
    D->>H: POST Idempotency-Key + JSON
    H-->>D: 202 Accepted
    D->>DB: UPDATE delivered_at
```

In functional integration tests, we **explicitly invoke** `enqueueDue` and `dispatch` instead of waiting for cron. That verifies real logic and boundaries, though it **does not prove** the production scheduler fires on schedule. Scheduler trigger tests belong in a separate suite.

## 8. Real Spring Service: Clock Controls Input, PostgreSQL Executes SQL

Illustrative implementation (Java 17+, Spring JDBC):

```java
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReminderEnqueuer {

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public ReminderEnqueuer(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public int enqueueDue(UUID tenantId) {
        Instant businessNow = clock.instant(); // read exactly once

        List<UUID> eligible = jdbc.query("""
                SELECT id FROM invoices
                WHERE tenant_id = ?
                  AND status = 'OPEN'
                  AND due_at <= ?
                ORDER BY id
                """,
                (rs, index) ->
                        rs.getObject("id", UUID.class),
                tenantId, Timestamp.from(businessNow));

        int inserted = 0;
        for (UUID invoiceId : eligible) {
            String key = "invoice:" + invoiceId
                    + ":first-reminder";

            inserted += jdbc.update("""
                    INSERT INTO reminder_outbox(
                        event_id, invoice_id, dedupe_key,
                        created_at, delivered_at)
                    VALUES (?, ?, ?, ?, NULL)
                    ON CONFLICT (dedupe_key) DO NOTHING
                    """,
                    UUID.randomUUID(), invoiceId, key,
                    Timestamp.from(businessNow));
        }

        return inserted;
    }
}
```

What is **kept real** here is `JdbcTemplate`, SQL queries, unique constraints, DB transactions, and schema; what is controlled is `Clock.instant()`.

**Key detail:** `UUID.randomUUID()` generates an `event_id` per insert attempt while `dedupe_key` remains stable per invoice. If two transactions enqueue concurrently, one attempt may generate a different UUID and get skipped by the unique constraint. That is valid because only the winning row persists. Never generate a fresh random UUID as the **dedupe key** on every retry.

At large scale, "SELECT many invoices -> INSERT row by row" can incur memory overhead and contention; production code might use `INSERT ... SELECT ... ON CONFLICT DO NOTHING`, batching, or cursor-based claiming. Here we prioritize an observable, testable flow rather than claiming production throughput.

### 8.1. Why Is Filtering by `tenant_id` Part of the Contract?

In a suite sharing a PostgreSQL container, a test with due invoices for tenant A must never enqueue tenant B's invoices from another test. `tenantId` is a business scope / trusted scheduler parameter; on HTTP endpoints, verify the authenticated tenant rather than trusting an unauthorized query parameter.

### 8.2. Test Oracle Is Not "INSERT Did Not Throw"

After calling the service, verify:

1. Return count equals the exact number **newly** enqueued.
2. `reminder_outbox` holds **the exact eligible invoice IDs**.
3. Dedupe keys match per invoice without duplicates across retries.
4. `created_at` matches the fixed business time.
5. `delivered_at IS NULL` prior to dispatch.
6. Zero rows exist for future-due or `PAID` invoices.

A test asserting only `assertDoesNotThrow(() -> enqueueDue(...))` passes even if SQL filters status/deadlines wrong or writes to the wrong table.

## 9. Real HTTP Adapter, Fake Provider at the Network Boundary

We want to verify how the app sends real HTTP requests without emailing/SMSing real users or relying on external provider sandboxes on every PR.

### 9.1. Adapter Using Real Spring `RestClient`

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class NotificationHttpClient {

    private final RestClient http;

    public NotificationHttpClient(
            RestClient.Builder builder, URI baseUri) {
        this.http = builder
                .baseUrl(baseUri.toString())
                .build();
    }

    public void notifyInvoice(
            UUID invoiceId, String idempotencyKey) {
        http.post()
                .uri("/v1/reminders")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(Map.of(
                        "invoiceId", invoiceId.toString(),
                        "kind", "FIRST_REMINDER"))
                .retrieve()
                .toBodilessEntity();
    }
}
```

`RestClient` requires Spring Framework 6.1+ and a matching HTTP/Jackson converter. Tests must keep **the real bean/adapter** to verify `POST`, path, `Content-Type`, JSON fields, and idempotency keys. `MockWebServer`/WireMock executes real HTTP sockets in tests, though it **is not the production provider**.

### 9.2. Dispatcher Reads Committed Outbox and Calls Provider

```java
import java.sql.Timestamp;
import java.time.Clock;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReminderDispatcher {

    record Pending(UUID invoiceId, String dedupeKey) {}

    private final JdbcTemplate jdbc;
    private final NotificationHttpClient provider;
    private final Clock clock;

    public ReminderDispatcher(
            JdbcTemplate jdbc,
            NotificationHttpClient provider,
            Clock clock) {
        this.jdbc = jdbc;
        this.provider = provider;
        this.clock = clock;
    }

    public boolean dispatchOne(UUID invoiceId) {
        List<Pending> rows = jdbc.query("""
                SELECT invoice_id, dedupe_key
                FROM reminder_outbox
                WHERE invoice_id = ?
                  AND delivered_at IS NULL
                """,
                (rs, index) -> new Pending(
                        rs.getObject("invoice_id", UUID.class),
                        rs.getString("dedupe_key")),
                invoiceId);

        if (rows.isEmpty()) {
            return false;
        }

        Pending pending = rows.get(0);
        provider.notifyInvoice(
                pending.invoiceId(), pending.dedupeKey());

        int marked = jdbc.update("""
                UPDATE reminder_outbox
                SET delivered_at = ?
                WHERE invoice_id = ?
                  AND dedupe_key = ?
                  AND delivered_at IS NULL
                """,
                Timestamp.from(clock.instant()),
                pending.invoiceId(),
                pending.dedupeKey());
        return marked == 1;
    }
}
```

**Explicit limitation:** this code can fire two HTTP requests if two dispatchers race or a worker crashes after provider processing yet before marking `delivered_at`. Idempotency keys help **providers with deduplication support** handle retries of the same logical operation; they **do nothing automatically** if the provider lacks idempotency support. Production code should add claiming/leasing/outbox workers or consumer coordination, retries/backoff, reconciliation, and dedicated race tests.

Calling HTTP **outside** a long transaction avoids holding DB row locks across the network; still, updating the marker and calling the external provider are **not atomic**. Normal tests illustrate the interaction; fault/retry tests must check lost-response scenarios and logical effect counts at the provider.

### 9.3. Never "Fake" the Adapter to Turn Tests Green

Wrong when the goal is verifying HTTP serialization:

```java
@MockBean NotificationHttpClient provider;
verify(provider).notifyInvoice(invoiceId, key);
```

This sends no HTTP, skips Jackson, checks no URL/path/headers, and catches no 409/503 handling bugs. Mockito still fits **service orchestration unit tests** with narrower goals, not the network interaction checks designed here.

## 10. Integration Harness: Spring TestContext, PostgreSQL, and Local HTTP Server

Example stack:

- JUnit Jupiter, Spring Boot Test, Spring JDBC, and PostgreSQL driver.
- PostgreSQL Testcontainers + JUnit extension.
- AssertJ.
- `MockWebServer` (OkHttp): local HTTP server with request journal.
- Real Spring `RestClient` with JSON converter.
- Immutable `Clock` fixed at `2026-01-02T12:00:00Z`.

### 10.1. Test Configuration with Dedicated `Clock` Bean

```java
import java.io.IOException;
import java.net.URI;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.client.RestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties = {
        "reminder.scheduler-enabled=false",
        "spring.datasource.hikari.maximum-pool-size=6"
})
@Import(ReminderIntegrationIT.IntegrationBeans.class)
@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class ReminderIntegrationIT {

    private static final Instant FROZEN =
            Instant.parse("2026-01-02T12:00:00Z");

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProps(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class IntegrationBeans {

        @Bean
        @Primary
        Clock deterministicClock() {
            return Clock.fixed(
                    FROZEN, ZoneOffset.UTC);
        }

        @Bean(destroyMethod = "shutdown")
        MockWebServer fakeProvider() throws IOException {
            MockWebServer server = new MockWebServer();
            server.start();
            return server;
        }

        @Bean
        @Primary
        NotificationHttpClient localNotificationClient(
                MockWebServer fakeProvider) {
            return new NotificationHttpClient(
                    RestClient.builder(),
                    fakeProvider.url("/").uri());
        }
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired ReminderEnqueuer enqueuer;
    @Autowired ReminderDispatcher dispatcher;
    @Autowired MockWebServer fakeProvider;

    final List<UUID> createdInvoices = new ArrayList<>();

    UUID insertInvoice(
            UUID tenant, Instant dueAt, String status) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(
                    id, tenant_id, status, due_at)
                VALUES (?, ?, ?, ?)
                """,
                id, tenant, status, Timestamp.from(dueAt));
        createdInvoices.add(id);
        return id;
    }

    @AfterEach
    void cleanup() {
        // All test data was committed; there is no outer test transaction.
        // Clean up by test-created IDs, child rows before parent rows.
        for (UUID invoiceId : createdInvoices) {
            jdbc.update("""
                    DELETE FROM reminder_outbox
                    WHERE invoice_id = ?
                    """, invoiceId);
            jdbc.update("""
                    DELETE FROM invoices
                    WHERE id = ?
                    """, invoiceId);
        }
        createdInvoices.clear();
    }

    // @Test methods from sections 11–13 belong in this class.
}
```

**Mandatory assumptions for this example:**

- The test application has a Spring Boot entry point scanning `ReminderEnqueuer`/`ReminderDispatcher` and the schema migration from section 7, with no unintended external scheduler modifying data during tests.
- Production `Clock`/`NotificationHttpClient` beans, if present, yield to `@Primary` test beans and do not fail creation due to missing live properties. Real projects can use `@ConditionalOnProperty` or test profiles to disable live provider configurations.
- `NotificationHttpClient` is an adapter that sends no HTTP traffic to production on startup.
- `MockWebServer` starts inside the Spring context, so its base URL is computed only after `start()` succeeds; avoid hardcoding ports or concatenating hosts manually.
- `@Execution(SAME_THREAD)` serializes methods **within this class** per JUnit config; if other classes share the DB/context/resources, enforce suite-level isolation too.

**Do not put `@Transactional` on test methods** when real services must commit outbox rows for a dispatcher on another connection to read. Test-method rollback cannot roll back sent HTTP requests either.

### 10.2. Why Is `Clock` `@Primary` Instead of a Mock?

`Clock.fixed` is a real Java time implementation with deterministic behavior—no Mockito needed. Services call `clock.instant()` just like production; only **the time source** changes. Tests still traverse real SQL and business logic.

In production, you might declare:

```java
@Configuration(proxyBeanMethods = false)
class ApplicationTimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

The `@Primary` test bean overrides the production `Clock`, leaving the database untouched. When production intentionally relies on database-driven timestamps, keep the DB source intact and test accordingly instead of changing production behavior just to simplify tests.

### 10.3. Verifying the Test Actually Connects to PostgreSQL Testcontainers

`@DynamicPropertySource` injects the container's URL, username, and password; this matters because if tests accidentally point to a local or shared database:

- Test data can corrupt or wipe someone else's data.
- Results depend on leftover tables or rows.
- Migrations/schemas may differ from CI.
- Tests may pass from stale state rather than newly inserted rows.

Verify DB-specific capabilities such as PostgreSQL `TIMESTAMPTZ` or unique constraints, or log `SELECT current_database(), version()` safely in diagnostics; never merely assert `jdbcTemplate != null` and claim real PostgreSQL was tested.

## 11. Testing Time Boundaries with PostgreSQL, Not Just Unit Logic

### 11.1. Three Points: Before, At, and After Deadline

```java
@Test
void enqueuesOnlyOpenInvoicesDueAtOrBeforeFrozenTime() {

    UUID tenant = UUID.randomUUID();
    UUID before = insertInvoice(
            tenant, FROZEN.minusSeconds(1), "OPEN");
    UUID exactly = insertInvoice(
            tenant, FROZEN, "OPEN");
    UUID after = insertInvoice(
            tenant, FROZEN.plusSeconds(1), "OPEN");
    UUID paid = insertInvoice(
            tenant, FROZEN.minusSeconds(100), "PAID");

    int newlyEnqueued = enqueuer.enqueueDue(tenant);
    assertThat(newlyEnqueued).isEqualTo(2);

    List<UUID> actual = jdbc.query("""
            SELECT r.invoice_id
            FROM reminder_outbox r
            JOIN invoices i ON i.id = r.invoice_id
            WHERE i.tenant_id = ?
            """,
            (rs, rowNum) ->
                    rs.getObject("invoice_id", UUID.class),
            tenant);

    assertThat(actual)
            .containsExactlyInAnyOrder(before, exactly)
            .doesNotContain(after, paid);

    Long pending = jdbc.queryForObject("""
            SELECT count(*)
            FROM reminder_outbox r
            JOIN invoices i ON i.id = r.invoice_id
            WHERE i.tenant_id = ?
              AND r.delivered_at IS NULL
            """, Long.class, tenant);
    assertThat(pending).isEqualTo(2L);
}
```

**Evidence:**

1. `Clock.fixed` keeps `now` constant throughout the test.
2. Real PostgreSQL receives `TIMESTAMPTZ` and filters `due_at <= ?`.
3. The invoice due right at the deadline is included; changing `<=` to `<` turns the test red.
4. The `PAID` invoice creates no reminder despite having a past `dueAt`.
5. Assertions verify **exact identities** and cardinality, not merely `count > 0`.

**Precision note:** Java `Instant` has nanoseconds; PostgreSQL `TIMESTAMPTZ` usually stores microsecond precision. The test above uses **whole-second timestamps** to avoid unintentional nanosecond rounding/truncation. When business rules require sub-microsecond precision, define explicit normalization/rounding rather than assuming DBs preserve nanoseconds intact.

### 11.2. Re-Running the Use Case Creates No Duplicate Outbox Rows

```java
@Test
void runningSameEnqueueTwiceHasSameFinalBusinessResult() {

    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(60), "OPEN");

    int first = enqueuer.enqueueDue(tenant);
    int second = enqueuer.enqueueDue(tenant);

    assertThat(first).isEqualTo(1);
    assertThat(second).isZero();

    Long rows = jdbc.queryForObject("""
            SELECT count(*) FROM reminder_outbox
            WHERE invoice_id = ?
            """, Long.class, invoice);
    assertThat(rows).isEqualTo(1L);

    String key = jdbc.queryForObject("""
            SELECT dedupe_key
            FROM reminder_outbox
            WHERE invoice_id = ?
            """, String.class, invoice);
    assertThat(key).isEqualTo(
            "invoice:" + invoice + ":first-reminder");

    Instant persistedCreatedAt = jdbc.queryForObject("""
            SELECT created_at FROM reminder_outbox
            WHERE invoice_id = ?
            """,
            (rs, rowNum) ->
                    rs.getTimestamp("created_at").toInstant(),
            invoice);
    assertThat(persistedCreatedAt).isEqualTo(FROZEN);
}
```

**Identical business outcomes do not mean identical runtime values.** `event_id` varies across runs because `invoiceId` is a fresh UUID, yet the invariant **one row with the exact invoice/key/time** stays identical. Hardcoding the same event ID across runs causes collisions and breaks isolation.

### 11.3. Verifying Timestamps Are Unaffected by JVM Timezone

Changing the CI environment timezone must not shift `Instant` values written to or queried from `TIMESTAMPTZ`. Verify how code converts `Timestamp`, datasource driver/session timezone, and DB types. When business logic uses `LocalDate`, convert via an explicit `ZoneId` rather than hidden defaults.

Never call `TimeZone.setDefault(...)` JVM-wide in parallel tests: it is global mutable state that breaks other tests. A timezone-specific suite should use separate process configs or inject `ZoneId` explicitly.

## 12. Concurrency Retry Tests: Controlling Time Does Not Replace Unique Constraints

Even with a fixed `Clock`, two schedulers or replicas can try to enqueue the same invoice simultaneously:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as PostgreSQL
    A->>DB: SELECT OPEN due invoices
    B->>DB: SELECT OPEN due invoices
    DB-->>A: invoice X
    DB-->>B: invoice X
    A->>DB: INSERT outbox dedupe_key=K
    B->>DB: INSERT outbox dedupe_key=K
    Note over DB: UNIQUE(dedupe_key) lets only one row commit
```

Sequential double-execution of `enqueueDue` covers basic retry idempotency, while testing **concurrent duplicates** requires two threads and a real DB.

### 12.1. Two Threads, One Invoice, One Outbox Row

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void twoWorkersCanEnqueueSameInvoiceWithoutDuplicateRow()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(60), "OPEN");

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<Integer> work = () -> {
        ready.countDown();
        if (!start.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "test gate timed out");
        }
        return enqueuer.enqueueDue(tenant);
    };

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Integer> a = pool.submit(work);
        Future<Integer> b = pool.submit(work);
        assertThat(ready.await(10, TimeUnit.SECONDS))
                .isTrue();
        start.countDown();

        int countA = a.get(20, TimeUnit.SECONDS);
        int countB = b.get(20, TimeUnit.SECONDS);
        assertThat(countA + countB).isEqualTo(1);

        Long rows = jdbc.queryForObject("""
                SELECT count(*)
                FROM reminder_outbox
                WHERE invoice_id = ?
                """, Long.class, invoice);
        assertThat(rows).isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                10, TimeUnit.SECONDS)).isTrue();
    }
}
```

**Why is this the right boundary?** `enqueuer` is a real `@Transactional` Spring bean called from two independent threads. `INSERT ... ON CONFLICT DO NOTHING` and the unique constraint are enforced by PostgreSQL under racing transactions. The fixed Clock merely removes eligibility timing drift; it **does not simulate DB concurrency**.

**Limitation:** the start gate ensures both tasks are ready before releasing, without guaranteeing both threads' `SELECT` statements hit the DB at the exact same nanosecond. Still, single-row uniqueness is enforced on the real DB. When reproducing a specific lock conflict, add hooks/barriers at the relevant transaction checkpoint rather than spawning unbounded threads.

### 12.2. Why Not Put `@Transactional` on the Test Itself?

If JUnit creates the invoice inside an uncommitted test-managed transaction, other threads cannot see it. Conversely, if the test rolls back at completion, async producers/consumers will not see the outbox before the transaction ends.

Commit fixtures via completed transactions/auto-commit, invoke the service through the Spring proxy, await both futures, and **only then** query committed data. Clean up explicitly because committed transactions do not roll back automatically.

## 13. Testing Real HTTP Interactions: Request Journals, Not Mere Method Calls

In `ReminderIntegrationIT`, the fake provider is **an HTTP server listening on a dynamic port**. The real `NotificationHttpClient` sends a `POST` via Spring `RestClient`, serialized by Jackson.

### 13.1. One Eligible Invoice, One Protocol-Compliant Request

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;

@Test
void publishesRealHttpRequestWithStableBusinessIdentity()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(60), "OPEN");
    int requestCountBefore = fakeProvider.getRequestCount();

    assertThat(enqueuer.enqueueDue(tenant)).isEqualTo(1);

    fakeProvider.enqueue(
            new MockResponse().setResponseCode(202));

    assertThat(dispatcher.dispatchOne(invoice)).isTrue();

    RecordedRequest request =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("POST");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/reminders");
    assertThat(request.getHeader("Content-Type"))
            .startsWith("application/json");
    assertThat(request.getHeader("Idempotency-Key"))
            .isEqualTo(
                    "invoice:" + invoice + ":first-reminder");

    var json = new ObjectMapper()
            .readTree(request.getBody().readUtf8());
    assertThat(json.path("invoiceId").asText())
            .isEqualTo(invoice.toString());
    assertThat(json.path("kind").asText())
            .isEqualTo("FIRST_REMINDER");

    assertThat(fakeProvider.getRequestCount())
            .isEqualTo(requestCountBefore + 1);

    Instant deliveredAt = jdbc.queryForObject("""
            SELECT delivered_at
            FROM reminder_outbox
            WHERE invoice_id = ?
            """,
            (rs, row) ->
                    rs.getTimestamp("delivered_at")
                            .toInstant(),
            invoice);
    assertThat(deliveredAt).isEqualTo(FROZEN);
}
```

This test catches defects that Mockito `verify(provider).notifyInvoice(...)` misses:

- Wrong HTTP method (`GET` instead of `POST`).
- Wrong URL path.
- Missing or malformed `Content-Type` or `Idempotency-Key`.
- Serializer changing `invoiceId` to `invoice_id` against contract.
- Dispatcher marking delivered without sending the HTTP request.
- Dispatcher sending HTTP without updating the DB marker after provider response.

**Conclusion limit:** a `202` response proves only that the fake HTTP server accepted the request; it does not prove the real notification provider emailed the recipient. Provider sandbox/contract tests are needed separately when 202 semantics, idempotency TTLs, or authentication matter.

### 13.2. Tests Must Not Depend on Prior Request Counts

`MockWebServer.getRequestCount()` is a server-instance counter that persists across test methods. Hardcoding `requestCount == 1` couples the test to execution order. Above, we record a **baseline** and assert an increment of one.

For response queues, each test should consume exactly the requests it triggers, run sequentially if sharing the queue, or spin up a **per-method** server. Never let an unconsumed request from a prior test cause the next test to read stale headers or bodies.

### 13.3. Determinism Does Not Mean Swallowing HTTP Errors

If the adapter uses the wrong path or omits a header, the test must fail. Never configure an HTTP fake to return 202 to every request and assert only `delivered_at != null`, because broken serialization or headers would still pass. Responses can be faked, yet **request matching** and assertions must enforce the full contract.

## 14. Fault Injection: Deliberately Varying Responses While Keeping Results Explainable

Happy-path-only suites leave 503s and lost responses untested. For repeatability, **script explicit error scenarios** rather than hoping Docker networking occasionally glitches.

### 14.1. A 503 Response Must Not Mark the Outbox Delivered

```java
import org.springframework.web.client.RestClientResponseException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void providerFailureLeavesOutboxUndelivered()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(30), "OPEN");

    enqueuer.enqueueDue(tenant);
    fakeProvider.enqueue(
            new MockResponse().setResponseCode(503));

    assertThatThrownBy(() ->
            dispatcher.dispatchOne(invoice))
            .isInstanceOf(RestClientResponseException.class);

    Long pending = jdbc.queryForObject("""
            SELECT count(*) FROM reminder_outbox
            WHERE invoice_id = ? AND delivered_at IS NULL
            """, Long.class, invoice);
    assertThat(pending).isEqualTo(1L);

    RecordedRequest failedAttempt =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(failedAttempt).isNotNull();
    assertThat(failedAttempt.getHeader(
            "Idempotency-Key"))
            .isEqualTo(
                    "invoice:" + invoice + ":first-reminder");
}
```

**Why is this scenario deterministic?** The fake provider returns 503 **by test setup**, not flaky internet conditions. Transactions and markers run in real PostgreSQL, exceptions flow through real `RestClient`, and the test checks DB state after failure.

Note that a 503 does not prove the provider **performed no effect**. A gateway can execute the operation and then return 503 on a post-write error, or drop the response mid-flight. To verify "never send two emails even on retry", build a **fake with a business-effect ledger**, not merely a `MockWebServer` response list.

### 14.2. Retrying with the Same Key After an Unknown Error

Illustrative fault-recovery test for the dispatcher:

```java
@Test
void retriesUseSameHttpKeyAndEventuallyMarkDelivered()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(30), "OPEN");
    enqueuer.enqueueDue(tenant);

    fakeProvider.enqueue(
            new MockResponse().setResponseCode(503));
    fakeProvider.enqueue(
            new MockResponse().setResponseCode(202));

    assertThatThrownBy(() ->
            dispatcher.dispatchOne(invoice))
            .isInstanceOf(RestClientResponseException.class);

    assertThat(dispatcher.dispatchOne(invoice)).isTrue();

    RecordedRequest first =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);
    RecordedRequest second =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);

    assertThat(first).isNotNull();
    assertThat(second).isNotNull();
    assertThat(second.getHeader("Idempotency-Key"))
            .isEqualTo(first.getHeader("Idempotency-Key"));
    assertThat(second.getBody().readUtf8())
            .isEqualTo(first.getBody().readUtf8());

    assertThat(dispatcher.dispatchOne(invoice)).isFalse();
}
```

This assumes the HTTP client **does not auto-retry** on 503; if production configures a retry filter/SDK, observed attempt counts change and tests must match the **real retry policy**. The key invariants are preserving the business key/payload across attempts and updating the DB marker only after an accepted response.

**Do not claim "logical effect = 1" merely from two requests sharing a key.** That requires the provider itself to support idempotency; test with a deduplicating fake and/or provider sandbox contract tests.

### 14.3. Fake Provider with an Effect Ledger to Catch Real Duplicates

An HTTP fake can track:

```java
Set<String> acceptedKeys =
        java.util.concurrent.ConcurrentHashMap.newKeySet();
AtomicInteger logicalEffects = new AtomicInteger();

// Inside the HTTP fake handler/Dispatcher:
String key = request.getHeader("Idempotency-Key");
if (acceptedKeys.add(key)) {
    logicalEffects.incrementAndGet();
}
// May return 503 on the first attempt, 202 on a later attempt.
```

This is a **handler snippet** (not a complete JUnit method). Tests must wait for/verify **both HTTP attempts actually reached the handler** before asserting `logicalEffects == 1`. Checking effect count right after scheduling the second request can miss a late duplicate.

A thorough fake provider also hashes/compares **payloads** per key: reusing a key with a different payload must return a conflict per contract rather than silently treating conflicting operations as equivalent.

### 14.4. Fault Injection Targets Specific Locations, Not Only Status Codes

| Fault Point | Deterministic Setup | Oracle |
| --- | --- | --- |
| Before HTTP request | Fake adapter/transport throws controlled connection error | Not marked delivered; error classified |
| After provider effect, before response | Fake effect ledger records effect then returns 503/drops | Retries reuse key; one logical effect if provider supports |
| After 202 response, before DB marker | Test fault hook in dispatcher before UPDATE | Outbox stays pending; recovery emits no duplicate effect |
| SQL outbox insert fails | Fixture/constraint failure in tx | Transaction rolls back cleanly; no partial state |
| Slow consumer | Gate/latch before projection commit | Bounded await stays unsatisfied until release; converges after |
| DLT / terminal error | Deliberate poison payload/schema | Clear error state/record; fails fast without pointless waiting |

Fault-injection tests must clearly scope hook ownership, release gates in `finally`, and avoid making production code test-dependent. Never randomly kill containers and call the resulting 503 "close enough to production".

## 15. Keep Real Transactions While Controlling the Commit Point

One of the largest sources of false positives is annotating JUnit tests with `@Transactional` and reading uncommitted state on that same connection.

### 15.1. Test Transactions Differ from Service Transactions

```java
@Transactional
@Test
void riskyTest() {
    enqueuer.enqueueDue(tenantId);
    // May see the outbox row inside the same transaction,
    // even though the transaction rolls back when the test ends.
}
```

If `enqueueDue` joins the test-managed transaction, method return **does not mean commit**. Workers on other threads will not see the row; Kafka/HTTP side effects will not roll back with the DB. Test transaction topology diverges from production.

### 15.2. Verify Committed Visibility

Instead of wrapping the JUnit method in a transaction:

1. Seed fixtures on a committed JDBC connection/transaction.
2. Call the service bean via its Spring proxy so `@Transactional` commits itself.
3. After the method returns, read the outbox via a fresh query.
4. Run dispatcher/consumer at its own boundary with bounded waits if asynchronous.
5. Clean up committed rows via owned IDs rather than relying on default rollback.

### 15.3. Rollback Tests Must Not Rely on Outer Test Rollbacks

Suppose you want to prove invoice insert and outbox insert are **atomic**:

```text
BEGIN production service transaction
  INSERT invoice
  INSERT outbox -> simulated constraint error
ROLLBACK

Assertion on fresh connection:
  invoice does not exist
  outbox does not exist
```

If the test method wraps everything in a default rollback, it can pass **even when the service commits the invoice in a separate transaction by mistake**; inject the fault at the real service boundary and inspect committed state after failure.

With PostgreSQL, use a migration/fixture constraint to trigger failure on the second write, or a test-only fault hook placed **right after the first DB write**. Never mock the repository and claim real transaction rollback was tested.

### 15.4. Commit Time vs. Timestamp

`created_at = Clock.instant()` in our example is the **service-recorded business timestamp**, not necessarily PostgreSQL's exact commit instant. `now()` in PostgreSQL reflects transaction start, while `clock_timestamp()` reflects wall clock at invocation; the two differ.

If the contract mandates "events are emitted only after commit", verify **visibility, after-commit callbacks, or outbox behavior** rather than comparing `created_at` to millisecond boundaries. Timestamps are not transaction or lock barriers.

## 16. Waiting for Async Outcomes Without Guessing Durations

For Kafka, SSE, or async jobs, completion by a fixed `Thread.sleep(200)` is never guaranteed. Functional integration tests must wait on **state predicates**:

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await("reminder projection for " + invoiceId)
        .atMost(Duration.ofSeconds(20))
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            List<ReminderProjection> actual =
                    projectionRepository.findByInvoice(invoiceId);
            assertThat(actual)
                    .containsExactly(expectedProjection);
        });
```

This snippet assumes `ReminderProjection`/`projectionRepository` exist for a read model; they are not part of the minimal outbox schema in section 7. When the read model sits in PostgreSQL, poll queries must observe **committed data** via fresh transactions rather than holding a stale snapshot/cache throughout the loop.

**Be specific in predicates:** match exact invoice ID/tenant, status, version, payload/checksum, and cardinality—never just `count() > 0`. Stale rows from another test must never satisfy the predicate.

### 16.1. Awaitility Makes Verdicts Deterministic, Not the System Fast

If a healthy consumer takes 700 ms, `await` finishes right when the condition holds instead of sleeping a hardcoded 5 seconds. If the Kafka broker breaks, `await` times out with a **bounded** failure.

However, passing with `atMost(20s)` **does not prove** production P99 latency is under 20 seconds. SLOs require performance/telemetry tests with many samples under representative load.

### 16.2. Avoid Overly Broad `ignoreExceptions()`

If a projection query throws `BadSqlGrammarException` due to a broken migration, that is **not** "eventual consistency to wait out". Configuring Awaitility to ignore all exceptions masks SQL/permission bugs as 20-second timeouts.

Classify carefully:

- **Contractual transients:** projection absent yet, lower version, job `PENDING`.
- **Terminal states:** job `FAILED_PERMANENTLY`, poison message routed to DLT.
- **Infrastructure/config bugs:** invalid SQL, missing topic, rejected credentials, wrong port.

For terminal states with evidence, fail fast (using your Awaitility version's support); for SQL/config errors, let exceptions surface immediately unless an explicit retry policy applies.

### 16.3. Positive Liveness Does Not Prove Perpetual Safety

Seeing `projection.status == 'PAID'` on poll three does not prove a stale event will not overwrite it back to `NEW` on poll four. To guard against version regression:

1. Write a test enforcing **processing order** event v2 then v1.
2. Wait until both deliveries/attempts actually complete.
3. Assert the final projection retains the highest version.
4. Combine with DB version guards/invariants instead of merely polling across a short window.

**Safety** and **liveness** are distinct properties; `await` passing is a finite observation of liveness, not proof of safety across all schedules.

## 17. Messaging: Keep Kafka Broker and Consumer Real, Control Fixtures and Targets

A system pipeline:

```mermaid
flowchart LR
    DB[("PostgreSQL + outbox")] --> PUB["Outbox publisher"]
    PUB --> K[("Kafka Testcontainers")]
    K --> CON["Spring @KafkaListener"]
    CON --> PROJ[("Projection DB")]
    PROJ --> ASSERT["JUnit/Awaitility query committed state"]
```

When verifying **serializers, topics, consumer groups, offsets, and transaction propagation**, do not mock `KafkaTemplate` and claim events reach real consumers. Run Kafka Testcontainers on key flows while controlling:

- Fixture invoice/event/tenant IDs.
- Event schemas and expected payloads.
- Test-run or class-scoped topics/groups where architecture permits.
- Consumer readiness prior to publish, or deliberate offset-reset policies.
- Emission timing (trigger publisher explicitly after DB commit).
- Committed projection predicates, deadlines, and timeout diagnostics.

### 17.1. Kafka Testcontainers Configuration Example

With Testcontainers versions providing `org.testcontainers.kafka.KafkaContainer`:

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.junit.jupiter.Container;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@Container
static final KafkaContainer kafka = new KafkaContainer(
        DockerImageName.parse(
                "apache/kafka-native:3.8.0"));

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
}
```

This is an **illustrative snippet for a separate Kafka test class**, not to be pasted with a duplicate `@DynamicPropertySource` name into an existing PostgreSQL class without proper lifecycle wiring. Exact images/APIs depend on the project's pinned Testcontainers version. Never use `latest` tags that silently drift in CI.

### 17.2. Readiness Conditions Before Publishing Messages

A new Kafka consumer group may not yet have partition assignments when the test publishes. With `auto-offset-reset=latest` and no committed offset, events published before assignment can be missed. Controls:

- Create topics ahead of publishing, or let Spring `KafkaAdmin` provision them per test config.
- Use a group ID distinct from other tests and control offset policies; new groups often need `earliest`.
- When testing live delivery after consumer readiness, await listener container partition assignment via a test helper/probe **before** publishing.
- Never mix tests sharing topics/groups with identical fixed IDs.
- Use aggregate keys per schema when per-aggregate ordering is needed; never infer global ordering across partitions.

**Do not construct a flawed negative test:** publishing before listener readiness and asserting the consumer never receives the event. The listener might initialize fast and legitimately receive it. To test "unprocessed" states, deliberately gate or pause the listener.

### 17.3. Kafka At-Least-Once and the "Duplicate" Question

An event can be redelivered if a consumer commits to the DB yet crashes before committing offsets. Tests should deliberately deliver the same `eventId` twice and assert deduplication/unique business keys in the projection, rather than merely counting `@KafkaListener` invocations.

```text
Given eventId=E, invoiceId=I, version=1
When producer sends E twice through Kafka test broker
Then consumer processes both deliveries per test probe/offset evidence
And projection contains exactly one logical effect for E/I
```

**Caution:** sending two records and immediately asserting one projection row **does not prove** the second record was processed. Wait for a listener probe, processed-attempt metric, or offset advancement before asserting safety.

### 17.4. Test Committed Data, Not Single-Transaction Caches

If consumers run on separate threads, outbox rows must commit before the publisher reads them, and projection updates must commit before observers query them. Spring's test-managed `@Transactional` holds uncommitted rows and makes consumers "never see events". Let production services manage their own transactions and read from independent connections.

## 18. Virtual Time: Use Properly for Reactive Pipelines, Not Real Networks

Tests involving `Mono.delay`/`Flux.interval`/backoff schedulers can run slowly under wall time, yet Reactor supplies virtual schedulers when operators use virtualized schedulers.

### 18.1. Reactor `StepVerifier.withVirtualTime`

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void reactiveDelayCanBeVerifiedWithVirtualTime() {
    StepVerifier.withVirtualTime(() ->
            Mono.just("reminder-due")
                    .delayElement(Duration.ofHours(2)))
            .expectSubscription()
            .expectNoEvent(Duration.ofMinutes(119))
            .thenAwait(Duration.ofMinutes(1))
            .expectNext("reminder-due")
            .verifyComplete();
}
```

**Important note:** build the publisher **inside the supplier** passed to `withVirtualTime`. If `Mono.delay`/`Flux.interval` was created beforehand and captured a real scheduler, virtual time cannot swap it out, causing real-time waits or wrong outcomes. Verify Reactor version/operator scheduler wiring when using virtual time.

### 18.2. Virtual Time vs. Real Integration

| Boundary | Controllable via Virtual Time? | What to Use Instead |
| --- | --- | --- |
| `Mono.delay` on virtualized scheduler | Yes | `StepVerifier` / virtual scheduler |
| Pure Reactor retry/backoff | Yes if pipeline scheduler virtualized | Test attempt counts / error ordering |
| Business `Clock.instant()` | Uses fake `Clock`, not Reactor virtual time | Inject/advance `Clock` explicitly |
| PostgreSQL `now()` | No | Pass fixed `Instant` or align fixture/DB clock semantics |
| Real Kafka broker/consumer | No | Testcontainers + bounded state/event await |
| Real HTTP sockets/timeouts | No, not automatically | Fake HTTP server/fault proxy + bounded real timeout |
| Spring `@Scheduled` on prod scheduler | Not automatically virtualized by Reactor | Dedicated scheduler/Clock/`TaskScheduler` test |

Never "advance a virtual clock two hours" expecting out-of-process Kafka, PostgreSQL, or HTTP calls to finish automatically. **Virtual time controls only schedulers the test genuinely replaced**, not every subsystem with a notion of time.

### 18.3. `expectNoEvent` Does Not Prove a Distributed System Emitted Nothing

In a pure Reactor pipeline, `expectNoEvent` prior to the delay verifies scheduled signal timing. When the real app emits Kafka events on another thread, `expectNoEvent` does not prove the broker received nothing unless the publisher is wired into that exact pipeline.

Testing "do not send notifications before deadline" should assert **no PostgreSQL outbox row exists** while `Clock` precedes the deadline (as in section 11), plus real-scheduler publish checks at the appropriate boundary. Never mistake silence in a fake stream for business non-emission.

## 19. Time Zones, DST, Precision, and Leap Days: Commonly Missed Cases

### 19.1. Absolute Instants vs. Local Date-Times

Requirement: "remind invoice at 09:00 Ho Chi Minh time". Code should express:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate date = LocalDate.of(2026, 1, 2);
Instant reminderAt = date
        .atTime(9, 0)
        .atZone(businessZone)
        .toInstant();
```

Tests must know which `Instant` `reminderAt` resolves to in the business zone without depending on the laptop/CI `ZoneId.systemDefault()`. For multi-tenant systems, persist and resolve each tenant's zone explicitly rather than using server defaults.

### 19.2. DST: A Local Hour May Not Exist or May Repeat

In zones like `America/New_York`, when switching to daylight saving time, a local hour **does not exist**; when switching back to standard time, a local hour has **two valid offsets**.

Tests should cover:

- Instants right before/after DST transitions.
- Local times falling in gaps/overlaps per `ZoneRules`.
- Non-existent time policy: shift to next valid time, reject schedule, or documented rule.
- Repeated time policy: pick earlier/later offset or run once per business date.

Example:

```java
ZoneId zone = ZoneId.of("America/New_York");
LocalDate date = LocalDate.of(2026, 3, 8);
LocalDateTime twoThirty =
        date.atTime(2, 30); // Local time falls in DST gap

List<ZoneOffset> validOffsets = zone
        .getRules()
        .getValidOffsets(twoThirty);

assertThat(validOffsets).isEmpty();
```

This tests the JDK/tzdata rules installed in the runtime; if historical/future schedule accuracy across JDKs matters, pin runtime/tzdata versions and document scope. Never mix timezone-less `LocalDateTime` fixtures with `Instant` and blame Kafka timing.

### 19.3. Database Timestamp Precision Differs from Java

`Instant` carries nanosecond resolution; PostgreSQL `TIMESTAMPTZ` usually stores microseconds. Instants:

```text
2026-01-02T12:00:00.000000000Z
2026-01-02T12:00:00.000000001Z
2026-01-02T12:00:00.000001000Z
```

can be rounded or truncated by the DB/driver. For exact deadline tests, choose fixture timestamps at contract-supported precision; if comparing approximately, use an explicit tight tolerance (e.g., matching microseconds), never an arbitrary `isCloseTo(..., within(10 seconds))` that lets a 9-second-early reminder slip through.

### 19.4. `System.nanoTime` for Spans, `Instant` for Points in Time

`Instant.now()`/`Clock.instant()` are wall times subject to OS/NTP jumps. Measure in-JVM elapsed spans monotonically:

```java
long startedNanos = System.nanoTime();
// call under test
Duration elapsed = Duration.ofNanos(
        System.nanoTime() - startedNanos);
```

Never assert millisecond-exact elapsed spans in functional CI. For SLOs, collect distributions across many samples while separating startup/warmup from operation latency; across services, account for inter-host clock skew.

## 20. Randomness, Seeds, and Uniqueness: Two Conflicting Needs

### 20.1. Fixed Seeds for Reproducible Random Inputs

Example property generator or fuzzer:

```java
long seed = 0x5EED_2026L;
java.util.Random random =
        new java.util.Random(seed);
int count = random.nextInt(500);

// Print seed on failure for replay.
```

A fixed seed reproduces **input sequences** under the same algorithm/runtime, yet does not control thread scheduling, HTTP, DB commit order, or third-party library RNGs. Property frameworks often track shrinking/seeds themselves; use the replay mechanism supplied by the framework.

### 20.2. Never Reuse Fixed IDs for Shared Resources

```java
UUID invoiceId = UUID.fromString(
        "00000000-0000-0000-0000-000000000001");
```

If all tests insert the same `invoiceId` in a shared DB/tenant, they collide, hit duplicate-key errors, or falsely pass off old outbox rows. In integration tests with side effects or committed fixtures, allocate `UUID.randomUUID()` for **resource identity**, then assert against that exact ID.

### 20.3. Combining Seeds and Isolation

Use stable seeds to recreate **payloads, enums, amounts, and operation sequences** when needed, while assigning isolated namespaces/run IDs for external resources:

```text
seed: 20260102
dataset: amounts/statuses from seed -> replayable
runId: fresh per CI run
invoiceId: unique UUID per test
eventId: unique UUID per business event
expected: amounts/statuses per seed, identities match allocated IDs
```

Never log a replayable seed while letting two CI pipelines collide on cloud sandbox keys. Seeds diagnose inputs; namespaces isolate state—they serve distinct roles.

### 20.4. Deliberately Testing Non-Determinism

Distributed systems can receive two events in either order. Tests should vary order intentionally:

```text
Test 1: event v1 -> event v2, expect state v2.
Test 2: event v2 -> event v1, expect state v2.
Test 3: event v2 -> event v2 duplicate, expect one effect.
```

The goal is not catching random schedules by luck, but testing **meaningful business permutations** and shared invariants. When strict order is required by business rules, assert ordering rather than "sorting data so tests always pass".

## 21. Isolation: Fixtures, Containers, Contexts, and Test Order

A test with a fixed `Clock` still flakes if it shares databases, consumer groups, or HTTP request queues without clear ownership.

### 21.1. Isolation Strategies from Narrow to Broad

| Isolation Level | Mechanism | When Appropriate | What to Verify |
| --- | --- | --- | --- |
| Business identity | Unique tenant/invoice/event ID per test | Shared tables with proper query filters | Never passes off another row; cleanup by ID |
| Database schema | Dedicated schema per class/run | Many tests touching same table names | Migrations, `search_path`, datasource aligned |
| Database / container | Dedicated `PostgreSQLContainer` per class/suite | Strong isolation or schema-altering tests | Startup cost, context lifecycles |
| Broker | Dedicated topic/group or Kafka container | Testing offsets, delivery, poison events | Never reads old events or steals consumer groups |
| HTTP provider | Per-method `MockWebServer` or journal baseline | Testing retries, faults, headers, bodies | Response queues/journals never bleed across tests |
| Cloud sandbox | Dedicated bucket/prefix/credentials per run | Provider-specific contract tests | Cleanup never touches prod or shared prefixes |

**Having Testcontainers does not guarantee clean data:** a `static @Container` is shared across test methods, so every method must still allocate fresh IDs and clean up. With container reuse across runs, state persists even longer. Never mistake a single pass on a freshly booted Docker container for proof of state independence.

### 21.2. Separating Fixture Time from Observation Time

Two time groups exist:

- **Fixture timestamps:** `due_at`, `created_at`, `expires_at`, `updated_at` — supplied by tests.
- **Observation/poll time:** when tests query projections, HTTP client timeouts, Kafka offsets, Docker readiness.

Fixture instants can be fixed, while async wait deadlines must use bounded **real elapsed time**. Replacing Awaitility's scheduler with the service's frozen `Clock` can hang timeouts forever or stop real processing.

### 21.3. Spring Context Cache and `Clock` Beans

Spring TestContext caches contexts by configuration key. If class A mutates a test `Clock` or shuts down an HTTP endpoint, class B sharing the key receives broken state:

- Prefer immutable `Clock.fixed` in contexts.
- Scope test configurations/`@Import`/profiles cleanly.
- If a container stops before the cached context expires, use a longer-lived shared container or `@DirtiesContext` at class boundaries—not blindly per method.
- When using a mutable test clock, reset/isolate per method and control parallelism.
- Never stash a test `Clock` in a global static singleton mutated across suites.

### 21.4. Teardown Must Wait for Background Work to Stop

If JUnit deletes an invoice right at method end while a Kafka consumer is processing that ID, the consumer hits foreign-key errors or emits late events into the next test. For async scenarios:

1. Use unique correlation/tenant/partition namespaces.
2. Wait for the workflow to reach terminal state or explicitly stop listeners/workers.
3. Verify no tasks still own that fixture before cleaning up.
4. Delete child rows before parent rows in the DB.
5. Never `TRUNCATE` shared tables while parallel tests run.

On cleanup failure, never `catch (Exception ignored)` and pass the test; teardown bugs cause mysterious failures in subsequent tests.

## 22. Verifying **Repeatability Directly** Instead of Running Once

A single green pass does not prove stability. Measure repeatability deliberately across iterations, inspect failures, and separate data contamination from genuine concurrency bugs.

### 22.1. `@RepeatedTest` and Proper Usage

JUnit Jupiter supports:

```java
import org.junit.jupiter.api.RepeatedTest;

@RepeatedTest(20)
void repeatedEnqueueKeepsOneRowPerNewInvoice() {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(1), "OPEN");

    assertThat(enqueuer.enqueueDue(tenant)).isEqualTo(1);
    assertThat(enqueuer.enqueueDue(tenant)).isZero();

    Long rows = jdbc.queryForObject("""
            SELECT count(*) FROM reminder_outbox
            WHERE invoice_id = ?
            """, Long.class, invoice);
    assertThat(rows).isEqualTo(1L);
}
```

`@AfterEach` in the harness cleans up created IDs after each repetition, so the test does not assume "the database starts completely empty each iteration". Keep `@Execution(SAME_THREAD)` when sharing an HTTP server, clock, or mutable fixture list; for parallel repetitions, use thread-safe isolated fixture tracking.

**Do not overuse 20 repetitions on every PR test if expensive.** Pick representative tests for merge gates and run deeper repetitions in nightly pipelines. If a test fails 1 out of 20 times, investigate that failure—never discard the red run and cite the 19 passes as proof of health.

### 22.2. Testing Reversed Order, Clean Environments, and Intentionally Dirty Environments

Additional checks:

1. Run a test standalone.
2. Run the full class in normal order.
3. Run the suite shuffled or in reversed order.
4. Rerun inside a warm JVM/context.
5. Run in CI from fresh containers/databases.
6. Run in parallel mode when CI runs parallel and resources are isolated.

If test A passes alone yet fails after B, do not raise timeouts—inspect leftover DB rows, HTTP queues, mutable Clocks, static caches, Kafka offsets, and lingering background threads.

### 22.3. Interpreting Pass Rates Properly

If a test passes 99/100 times, that proves **at least one failure mode exists**, not "99% production reliability". That 1% failure may be a harness bug or a rare product race; inspect stack traces, correlations, and event sequences.

High pass rates help detect environment flakiness, yet never replace **strong test oracles**: a fully mocked test can pass 1000/1000 runs while missing a broken SQL migration.

### 22.4. "Deterministic Verdict" Does Not Mean Identical Bytes Every Run

Two CI runs may show:

```text
Run A: invoiceId=2f..., postgresPort=55412, duration=1.2s
Run B: invoiceId=89..., postgresPort=55908, duration=1.8s
```

while sharing the exact verdict:

```text
2 invoices eligible -> 2 outbox records
same invoice enqueued twice -> only 1 outbox record
HTTP POST -> correct path/header/JSON
error 503 -> marker remains pending
```

That is **contract-level repeatability**, far more meaningful than forcing fixed ports, UUIDs, or durations.

## 23. Verifying Tests Are Sensitive to Real Defects

Easily forgotten once a suite stays green: prove that if **an in-scope defect** occurs, the test turns **red**.

### 23.1. Hypothetical Faults and Which Test Must Catch Each

| Deliberately Injected Fault | Test That Must Fail | Why |
| --- | --- | --- |
| Change `due_at <= ?` to `due_at < ?` | Section 11 boundary test | Invoice due at exact deadline skipped |
| Drop `status='OPEN'` filter | OPEN/PAID test | `PAID` invoice erroneously receives reminder |
| Drop `tenant_id=?` filter | Multi-tenant test | Service enqueues another tenant's invoices |
| Drop unique `dedupe_key` / randomize key | Repeated/concurrent enqueue test | Duplicate outbox rows appear |
| Drop `@Transactional` across multiple writes | Rollback/fault-injection test | Partial DB writes commit when second write fails |
| Omit `Idempotency-Key` header | HTTP request journal test | Missing required header |
| Rename JSON `invoiceId` to `id` | HTTP JSON assertion | Consumer/provider contract broken |
| Mark delivered **before** HTTP call | Provider 503 test | Marker wrongly set `delivered_at NOT NULL` |
| Change Kafka topic/group/serializer | Kafka Testcontainers flow | Consumer misses or misparses events |
| Read projection from source table directly | API/read-model integration test | Misses projection lag or mapping bugs |
| Drop timeout on lock/network call | Fault-injection deadline test | Suite hangs or exceeds protective budget |

This is not suggesting reckless edits to production code. Verify via mutation testing on a sandbox branch or by "mutant reasoning": **if this line mutates to defect X, which assertion fails?** If none, the test is weak at that boundary.

### 23.2. Positive and Negative Controls

**Positive control:** valid data, provider returns 202, DB commits; test must pass.

**Negative control:** same scenario except provider returns 503 or SQL violates contract; test must fail on **the exact assertion/exception** (or execute a permitted fallback), never passing by accident.

A test checking only:

```java
assertThat(dispatcher).isNotNull();
```

passes even if the client hits the wrong URL, the provider returns 503, or the outbox table does not exist. Replace with the request journal and DB marker assertions from sections 13–14.

### 23.3. Avoid "Fixing" Tests by Over-Relaxing Oracles

When tests fail from unstable ordering, two cases apply:

- **Order is not in the contract:** use `containsExactlyInAnyOrder` or sort by business key.
- **Order is contracted:** e.g., versioned per-aggregate events—never drop ordering checks to stay green; fix the publisher, consumer, partitioning, or harness semantics.

When tests fail by millisecond deadline differences:

- Inspect actual timezones, precision, and truncation, then agree on contract tolerance.
- Never widen tolerance from 1 ms to 1 minute if that lets reminders fire 59 seconds early against business rules.

**Conclusion:** repeatability must never be bought by dulling sensitivity until real bugs pass.

## 24. CI Strategy: Fast, Controlled, and Evidence-Preserving

A CI pipeline can be tiered:

| Tier | When It Runs | Primary Goal | Boundary |
| --- | --- | --- | --- |
| Unit + pure time tests | Every PR | Deadline/DST/seed/rounding logic | Fake Clock, no DB |
| PostgreSQL integration | Every PR | Migrations, SQL, transactions, uniqueness/concurrency | PostgreSQL Testcontainers |
| HTTP adapter integration | Every PR | JSON/headers/paths/status/retry policy | Real `RestClient` + HTTP fake |
| Kafka/async integration | Key PRs or targeted suite | Broker/consumer/schema/offset/DB commit | Kafka + DB Testcontainers, bounded await |
| Full API orchestration | Scoped PRs | Security/filters, serialization, DB, downstream stubs | `@SpringBootTest` + real HTTP app as needed |
| Cloud/provider contract | Scheduled / release gate | IAM/KMS/live provider idempotency/sandbox | Dedicated test account; secret/resource controls |
| Load/chaos/soak | Nightly / release / perf | Tail latency, outages, leaks, saturation | Representative load/env, telemetry |

### 24.1. Pin Versions to Curb Environment Drift

- Pin/maintain CI-verified PostgreSQL/Kafka/MinIO image versions instead of random `latest` tags.
- Use BOMs/dependency locks for Spring Boot, Testcontainers, JDBC drivers, Jackson, and Awaitility.
- Pin major JDK, locale/timezone settings; record environment versions when tests are tzdata-sensitive.
- Read dynamic Testcontainers hosts/ports rather than hardcoding values that clash across CI jobs.
- Keep migrations real; hand-crafted "close enough" schemas missing constraints destroy fidelity.

### 24.2. Readiness Differs from `sleep`

If a container process started yet the DB or broker is unready, tests fail with connection refused. Use Testcontainers wait strategies and Spring context initialization for **service readiness** via real health checks instead of `Thread.sleep(3000)` after Docker start.

**Never rely solely on an open TCP port:** a Kafka broker may accept sockets before topics/consumer groups are ready; a DB may accept TCP before migrations finish. Tie readiness to the capability the test actually needs.

### 24.3. Layered Timeouts

| Limit | Example | Why |
| --- | --- | --- |
| Database lock/statement timeout | 1–5 s per scenario | Prevents JDBC from hanging indefinitely on bugs |
| HTTP connect/read/attempt timeout | Small justified budget | Prevents client hangs if stub stalls |
| Awaitility `atMost` | 10–20 s for async tests | Predicate must settle within CI budget |
| `Future#get`/latch timeout | Slightly above covered work | Prevents test harness deadlocks |
| JUnit `@Timeout` / CI task timeout | Encloses inner limits | Aborts stuck tests/jobs cleanly |

Values are **examples**, not production SLOs. Never set a 3-second JUnit timeout when Docker cold starts or workers need `atMost(20s)`; keep timeout layers consistent.

### 24.4. Green CI Builds That Ran Zero Tests

Build tools filtering `*Test` can skip `*IT`, or an integration profile stays disabled. Passing with **0 tests executed** proves neither repeatability nor defect detection. Check JUnit XML/test summaries, executed counts, tags/tasks, and CI artifacts; merge gates must fail if required integration suites were skipped.

### 24.5. Never "Fix" Flaky Tests with Outer Test Retries

A JUnit retry plugin can be **temporarily useful to gather evidence**, yet solves nothing. If run 1 failed from a race or data leak, auto-retrying and reporting green hides the defect. Always preserve first-attempt failures and investigate root causes; retry business operations inside the system only per contract.

## 25. Diagnostics: How to Identify Why a Test Is Unrepeatable

### 25.1. Common Symptoms

| Symptom | Likely Cause | First Check |
| --- | --- | --- |
| Fails only near 00:00 | `LocalDate.now()` / default timezone | Fixed `Clock` and business `ZoneId`; before/at/after boundaries |
| Fails in CI UTC, passes on local laptop | `ZoneId.systemDefault()` / implicit `LocalDateTime` conversion | Explicit UTC/tenant zone, `TIMESTAMPTZ` semantics |
| Microsecond/nanosecond assertions fail | DB precision / driver rounding | Check Timestamp round-trip; test supported precision |
| Passes alone, fails in full suite | Shared DB rows, static state, `MockWebServer` queue, background scheduler | ID ownership, request baseline, lifecycles |
| Intermittent unique-key violations | Fixed fixture ID or broken dedupe key | Fresh UUIDs, properly scoped business keys |
| Awaitility times out yet DB has row | Wrong tenant/version query, stale snapshot/cache | Last observed state, fresh tx, predicate filters |
| Event in Kafka yet consumer ignores it | Group offsets, readiness, serializer/topic, listener error | Topic/group/assignment/offset logs, DLT |
| Consumer ran yet UI shows old state | Read model/cache lag or API querying wrong datasource | Check projection DB, cache path, API response |
| `Thread.sleep(1000)` passes locally, fails in CI | Different CI scheduling / async delivery | Await predicate with deadline + diagnostics |
| Virtual-time test hangs | Publisher/scheduler built outside supplier, using real scheduler | `StepVerifier` setup, scheduler ownership |
| Provider HTTP 503 marked "delivered" | Marker updated before HTTP or exception swallowed | Fake response, marker query, request journal |
| HTTP request count varies across tests | Shared server/queue or uncontrolled SDK retries | Fresh server/baseline, retry policy, bounded calls |
| "Dedup" test passes yet duplicates email | Asserted only DB row, skipped external logical effects | Fake provider effect ledger; await all attempts |
| Build green yet `*IT` never ran | Discovery/filter/task config | JUnit XML / Gradle / Maven reports and counts |
| Spring client hits old container port | Cached context pointing to stopped container | Dynamic properties / context lifecycle, container ownership |
| Race fails only after another test | Lingering worker/consumer, premature cleanup | Thread liveness, listener stop, namespaced fixtures |

### 25.2. Record the Exact Facts Needed to Reproduce

On test failure, log deliberately:

```text
Test: ReminderIntegrationIT.publishesRealHttpRequestWithStableBusinessIdentity
Scenario: provider returns 202 after committed outbox
Frozen time: 2026-01-02T12:00:00Z
Business zone: UTC
Tenant ID: <test-only UUID>
Invoice ID: <test-only UUID>
Expected dueAt: fixed time - 60 seconds
DB: PostgreSQLContainer postgres:16-alpine
DB isolation/transaction: application @Transactional, commit before dispatch
HTTP fake: localhost:<mapped port>
Expected: POST /v1/reminders, key=invoice:<ID>:first-reminder
Actual: <HTTP status, path, sanitized JSON field names>
Outbox: <count, dedupe key, delivered marker>
Await condition: <predicate/deadline/last observed row>
Seed: <value or not applicable>
CI environment: <JDK, Spring/Testcontainers/image versions>
```

This is a **diagnostic template**, not output from an executed CI run. When real data is involved, tenant/record IDs can be sensitive—mask/hash them and enforce retention/permissions. Never log bearer tokens, presigned URLs, provider API secrets, payment details, or full user documents.

### 25.3. Classify Failures by Layer

1. **Precondition failure:** missing migration, container unready, uncommitted fixture, wrong key/tenant.
2. **Business assertion failure:** invoice due/paid misclassified, wrong dedupe key, wrong payload.
3. **Transport/infrastructure failure:** connection refused, timeouts, `SQLSTATE`, broker auth, pool exhaustion.
4. **Observation failure:** asserted too early, queried stale cache/snapshot, second event unfinished.
5. **Harness failure:** barrier/latch deadlock, global state in test code, empty `MockWebServer` queue, cleanup race.

**Never** swallow all exceptions and retry for "stability". When the DB schema is broken, fail near the cause (`SQLSTATE`/grammar error) rather than waiting 20 seconds only to report a missing projection.

### 25.4. Isolate with One Change at a Time

Effective investigation workflow:

```text
1. Reproduce with identical input/seed + same dependency versions.
2. Run test standalone, keeping Clock/fixtures identical.
3. Run full class/suite; compare shared state and ordering.
4. Inspect first failure and root cause, not merely retry results.
5. Enable diagnostics temporarily: SQLSTATE, consumer lag, outbox rows,
   sanitized HTTP journal, container readiness.
6. Pick one hypothesis: time, ordering, transaction, transport, or cache.
7. Fix the exact boundary and add a regression assertion.
8. Rerun after fix and verify the test still turns red against mutants/negative cases.
```

If a test fails once and cannot be reproduced right away, keep the event timeline, fixture IDs, logs, and build config instead of deleting the test or adding sleeps.

## 26. Anti-Patterns: Both Extremes Hurt Quality

1. **Mocking all dependencies** and claiming API -> DB -> broker -> provider is tested: that leaves only unit orchestration tests.
2. **Calling production clouds** on every PR: expensive, leaks secrets, pollutes state, depends on rate limits/networks.
3. **Calling `Instant.now()`/`LocalDate.now()` directly in services** and asserting real time: drifts between reads, breaks across midnight.
4. **Freezing Java's `Clock` and assuming PostgreSQL `now()` froze too:** the two clocks do not share a source.
5. **Using `Thread.sleep` to await events:** slow and flaky.
6. **Using `Thread.sleep` to force races:** fails to guarantee threads meet at the checkpoint.
7. **Polling with side-effecting operations:** Awaitility may submit or enqueue repeatedly.
8. **Omitting `atMost` or future timeouts:** CI can hang indefinitely.
9. **Waiting too briefly and calling it a business violation:** timeout tests differ from defined SLOs.
10. **Using one fixed UUID across all tests:** collisions and data contamination.
11. **Using a fixed seed and claiming concurrency scheduling is deterministic:** seeds do not control thread order.
12. **Placing barriers after row locks on the same resource:** self-deadlocks the test.
13. **Putting `@Transactional` on multi-threaded async tests:** uncommitted rows stay invisible; rollback hides defects.
14. **Putting `@DirtiesContext` after every method without reason:** slows suites without fixing fixture ownership.
15. **Using `containsExactlyInAnyOrder` to mask contracted ordering bugs:** misses stale-event regressions.
16. **Asserting `count() > 0`:** passes off stale rows or other tenants.
17. **Mocking `RestClient` when testing HTTP JSON/headers:** misses wire contracts.
18. **Mocking `KafkaTemplate` when testing brokers/consumers:** misses topics, serializers, and offsets.
19. **Letting HTTP fakes return 202 unconditionally without verifying paths/bodies:** mapping bugs pass.
20. **Equating request count with logical effect count:** valid retries create multiple requests for one effect.
21. **Asserting effect counts before all attempts finish:** misses late duplicates.
22. **Ignoring provider idempotency contracts:** sending a header does not make a provider deduplicate automatically.
23. **Raising Awaitility timeouts to mask schema/config bugs:** avoids fixing the root cause.
24. **Using virtual schedulers to wait on real PostgreSQL/Kafka/HTTP:** virtual time does not control external processes.
25. **Catching everything via `ignoreExceptions()`:** hides root causes and turns config bugs into timeouts.
26. **Dismissing a red JUnit run after a green retry:** hides flakiness and races.
27. **Ignoring test execution reports:** green builds may have skipped integration tests.
28. **Using fixed timestamps as sole unique business identities:** concurrent operations collide on the same instant.
29. **Cleaning up the DB before async workers finish:** late events mutate or fail against deleted fixtures.
30. **Treating local MinIO/HTTP fakes as proof of all production cloud behavior:** misstates fidelity scope.

## 27. Case Studies and Guided Solutions

### Case A — Reminders Fail Only After 00:00

A service calls `LocalDate.now()` to compute due dates; the test seeds fixtures via `LocalDate.now()` before calling the service. Occasionally the test crosses midnight between the two calls.

**Solution:** inject `Clock`, read the instant once in the service, and convert dates using the business `ZoneId`; test before/at/after boundaries with a fixed `Clock`. Include real PostgreSQL integration to catch wrong SQL datetime predicates.

### Case B — Unit Tests Stay Green When Migration Lacks Unique Index/Constraint

A Mockito repository returns stubbed invoices, yet the production table lacks `UNIQUE(dedupe_key)`. Two workers enqueue duplicate reminders.

**Solution:** use PostgreSQL Testcontainers + real migrations, run concurrent enqueues, and assert a single outbox row. Mocked unit tests still help orchestration, not DB uniqueness guarantees.

### Case C — CI Runs in UTC, Laptop in Vietnam

Invoice `dueAt` is stored as `TIMESTAMP WITHOUT TIME ZONE` from `LocalDateTime.now()`; deadlines shift whenever JDBC session timezones change.

**Solution:** define the `Instant` vs. local-business-time contract, use `TIMESTAMPTZ` for absolute instants, convert via `ZoneId`, and test round-trips against real DBs with explicit timezone environments.

### Case D — Slow Kafka Consumer Makes `sleep(500)` Flake

An integration test publishes an event, sleeps 500 ms, and asserts the read model; passes locally, fails when CI is slow.

**Solution:** await the projection **for the exact ID/version/fields** within a finite deadline, verify consumer readiness and offsets, and capture logs on timeout. Never simply bump sleep to 10 seconds.

### Case E — HTTP Test Always Passes Despite Broken JSON

The service test mocks `NotificationHttpClient` and calls `verify(send(...))`. Production serializes `invoice_id` instead of `invoiceId`.

**Solution:** keep the real `RestClient`/Jackson client, send to `MockWebServer`/WireMock, and assert HTTP method, path, `Content-Type`, JSON fields, and idempotency header. Let the fake provider return deliberate statuses.

### Case F — Provider Returns 503 Yet DB Still Marks Delivered

The dispatcher updates `delivered_at` before sending the `POST`; when the provider errors, the marker stays populated.

**Solution:** configure the fake HTTP server to return 503 and assert the committed marker stays `NULL`; positive control with 202 sets the marker. When provider outcome is unknown, maintain stable idempotency and reconciliation rather than assuming 503 always means "unsent".

### Case G — Two HTTP Requests Yet Only One Notification

The provider supports idempotency; attempt 1 applies the effect and drops the response, while attempt 2 reuses the key and receives the cached result. A test asserting `requestCount == 1` fails despite correct behavior.

**Solution:** distinguish attempts from business effects; give the fake provider an effect ledger keyed by idempotency key/payload, wait for both requests to complete, and assert `requests = 2` / `effects = 1`. Verify real provider behavior in a sandbox if critical.

### Case H — Sharing One UUID Across All Tests

Tests A and B both insert `invoiceId=000...001`; they pass individually yet collide with unique violations or reuse stale outbox rows in the full suite.

**Solution:** allocate unique UUIDs per test and query by exact ID/tenant; fixed seeds belong to replayable input data, never suite-wide shared resource keys.

### Case I — Fixed-Clock Test Still Fails

A service uses an injected `Clock` to calculate deadlines while the SQL query runs `WHERE expires_at <= now()` against PostgreSQL's wall clock.

**Solution:** agree on a shared time source—pass `Timestamp.from(clock.instant())` into SQL if application clock is authoritative, or test fixtures/expectations against DB semantics if DB time is authoritative. Never mix two clocks and call it random flakiness.

### Case J — Team Uses Virtual Time to "Await" Kafka

`StepVerifier.withVirtualTime` advances 1 hour, yet the Kafka Testcontainers consumer never updates the projection.

**Solution:** virtual time controls only substituted reactive schedulers, not brokers or containers. For real Kafka, trigger real messages and use bounded Awaitility queries on committed state. Reserve `StepVerifier` virtual time for pure Reactor delay/retry pipelines.

### Case K — Reminder Fires at Exact Deadline Yet Test Misses the Boundary Bug

The test seeds only invoices due 10 minutes before and 10 minutes after. A developer changes `<=` to `<` and tests stay green.

**Solution:** add an invoice with `due_at == fixedNow` and assert eligibility. Match PostgreSQL precision so tests never drift unintentionally by nanoseconds.

### Case L — Spring Context Holds a Global Mutable `Clock`

Test A sets `Clock=2026-01-02`, Test B sets `Clock=2026-03-08`; running in parallel, Test A occasionally reads B's time.

**Solution:** use immutable fixed `Clock`s or separate contexts/scopes; if using a mutable `Clock`, reset it, disable parallel execution, and wait for workers to stop before changing the clock. Never share an unowned static mutable singleton.

### Case M — Integration Test Passes Standalone Yet Fails in Full Suite

In the full suite, `MockWebServer`'s queue still holds a 503 queued by an earlier test; the next test expects 202 and gets 503.

**Solution:** isolate HTTP fake servers per method or manage response queues and request journals with clean baselines and teardown; run tests in reversed order to prove independence. Never change the second test's expected status just to pass.

### Case N — Test Verifies Kafka Event Exists Yet API Remains Stale

The producer emitted the event and the broker accepted it, yet the consumer projection mapper is broken, leaving the API returning `status=PENDING`.

**Solution:** target the user-facing read model boundary and await the API/DB projection by ID/version/fields; broker ACK alone never proves consumers or projections. Keep real Kafka Testcontainers/consumers in critical end-to-end tests.

### Case O — Flaky Test "Fixed" via JUnit Retries

A test fails 1/20 runs. The team installs a retry plugin and marks builds green if attempt 2 passes.

**Solution:** keep first failures, repeat runs with seeds and diagnostics, and track down the real cause (clocks, races, readiness, shared rows, HTTP retries). Outer retries may temporarily collect evidence, never replace root-cause fixes.

### Case P — Overly Broad Test Assertion

A test asserts only `reminder_outbox count >= 1`; a leftover row from another tenant lets it pass even when the service inserted nothing.

**Solution:** use unique tenant/invoice IDs and assert the exact set of invoice IDs, dedupe keys, `createdAt`, and pending markers, plus negative cases for `PAID` and future invoices. Separate data isolation from oracle sensitivity.

### Case Q — Silent Docker Image Drift

CI uses `postgres:latest` and `apache/kafka:latest`; after an upstream image update, tests fail due to altered behavior/defaults.

**Solution:** pin image tags/digests intentionally in pipelines, record versions in failure artifacts, and upgrade purposefully via PRs and full suite runs. Pinning does not mean never updating; it means **updating with evidence** rather than silent drift.

### Case R — Test Conflates Email Delivery with DB Marker

Outbox `delivered_at` is non-null, yet the provider only returned `202 Accepted`; the team concludes the email arrived.

**Solution:** define business outcomes cleanly: "provider accepted" differs from "email delivered to recipient". When delivery receipts matter, test callbacks, status polling, or provider contracts rather than inflating DB marker claims.

### Comprehensive Practice Exercise: Proving Both Reproducibility **and** Fidelity

Build a progressive test suite:

1. **Clock boundary:** fixed `Clock` at a UTC instant; test before/equal/after and `OPEN`/`PAID` states.
2. **PostgreSQL migrations:** run real schema; observe `TIMESTAMPTZ`, unique, and FK semantics.
3. **Enqueue once:** one due invoice; invoke service twice; verify one outbox row.
4. **Concurrent enqueue:** two workers racing on the same tenant/invoice; unique key keeps one row.
5. **HTTP positive:** real `RestClient` hits `MockWebServer`; assert method, path, headers, JSON, and marker.
6. **HTTP negative:** fake returns 503; marker stays `NULL`; retry reuses idempotency key and payload.
7. **Fault after effect:** fake provider records one business effect then errors; verify two attempts produce one logical effect per contract.
8. **Async read model:** when Kafka/consumers are present, use Testcontainers + await exact invoice/version without sleeps.
9. **Virtual-time unit:** test pure reactive delay/retry inside `StepVerifier` supplier without claiming Kafka/DB control.
10. **Timezone/DST:** test local times, DST gaps/overlaps, and contracted timestamp precision.
11. **Order independence:** run standalone, full class, reversed suite order, and warm/cold containers.
12. **Repeated execution:** repeat key scenarios with unique fixture IDs, preserving first failures.
13. **Sensitivity check:** analyze or test mutants flipping `<=`, `status`, `Idempotency-Key`, JSON fields, and unique constraints.
14. **CI:** pin environments, bound waits, and verify executed test counts in reports.
15. **Scope statement:** document what local tests prove and which live provider behaviors still require sandbox contracts.

Every test needs **Given – When – Then**, business time, real vs. fake boundaries, transaction boundaries, scoped IDs/namespaces, expected observable state, deadlines, and failure diagnostics. A test that runs fast and repeats reliably yet cannot catch defects within its claimed scope **is not good enough**.

## 28. Checklist: Is the Test Both Repeatable **and** Capable of Catching Real Integration Bugs?

- [ ] Are business contracts, sources of truth, and observable states defined?
- [ ] Are repeatability, fidelity, and performance SLOs kept distinct rather than lumped into "green tests"?
- [ ] Are non-contractual sources of non-determinism identified: Clock, randomness, schedulers, fixtures, networks, broker readiness?
- [ ] Are only appropriate sources faked/controlled while keeping SQL, transactions, HTTP serializers, and brokers real where needed?
- [ ] Does business time flow through `Clock` or an explicit time source instead of scattered `Instant.now()` calls?
- [ ] Is a fixed `Clock` never confused with PostgreSQL `now()` or Kafka broker timestamps?
- [ ] Are `Instant`, `Duration`, `LocalDate`, and `ZoneId` chosen to match business semantics?
- [ ] Do deadline tests cover before/equal/after and negative cases rather than only far-off dates?
- [ ] Are PostgreSQL/JDBC datetime precision and rounding handled without arbitrary tolerances?
- [ ] Do timezone/DST tests use explicit zones rather than the runner's default timezone?
- [ ] Do Spring tests inject fixed `Clock`s in proper scopes without sharing mutable Clocks across parallel tests?
- [ ] Do PostgreSQL Testcontainers run real migrations and constraints rather than mocking repositories and claiming SQL coverage?
- [ ] Do test fixtures commit before workers/consumers run without outer test transactions hiding visibility?
- [ ] Are `@Transactional` services/adapters invoked through real Spring proxies?
- [ ] Do outboxes/operations use stable business keys with unique constraints catching duplicate/concurrent calls?
- [ ] Do real HTTP clients call local fake HTTP servers over sockets with assertions on method, path, headers, JSON, and status?
- [ ] Are HTTP fake request journals isolated per method/class with unpolluted response queues?
- [ ] Are fake providers never treated as proof of live provider idempotency, auth, or KMS behavior?
- [ ] Are failure responses and terminal states tested alongside happy paths?
- [ ] Do retries preserve business identities/payloads, with external logical effects verified at the proper boundary?
- [ ] Is there evidence all duplicate attempts finished processing before asserting final effect counts?
- [ ] Are real Kafka/consumer/storage Testcontainers used when testing broker/storage behavior instead of "equivalent" mocks?
- [ ] Are Kafka topics, groups, offsets, and readiness isolated and explicit without relying on stale events?
- [ ] Are async waits bounded via Awaitility/StepVerifier rather than fixed `Thread.sleep`?
- [ ] Is virtual time restricted strictly to replaced schedulers, never claimed to control PostgreSQL/HTTP/Kafka clocks?
- [ ] Do predicates match exact invoice/tenant/version/fields/cardinality rather than `count > 0`?
- [ ] Are SQL/permission/config errors allowed to fail fast instead of being swallowed by `ignoreExceptions()`?
- [ ] Are test ordering and parallel modes accounted for with scoped fixture identities and cleanups?
- [ ] Do background workers/consumers finish or stop before test data is deleted?
- [ ] Are Docker, JDK, Spring, Testcontainers, and tzdata versions pinned or recorded?
- [ ] Do connection, read, lock, Awaitility, and JUnit timeouts form a consistent finite hierarchy?
- [ ] Are seeds logged for replayable random inputs while physical resource IDs remain isolated?
- [ ] Are repeated, reversed-order, and warm/cold runs executed within budget while preserving first failures?
- [ ] Are negative controls/mutant checks applied so defects in `<=`, JSON headers, transactions, and unique constraints fail tests?
- [ ] Is flakiness never "fixed" by dropping critical assertions, widening tolerances blindly, or retrying JUnit infinitely?
- [ ] Do CI reports confirm integration tests actually executed rather than passing with 0 tests?
- [ ] Do logs/artifacts include test IDs, fixed times, sanitized SQLSTATE/request journals, and last observed conditions without exposing secrets/PII?
- [ ] Do test reports distinguish **what is proven from what remains unproven** (live cloud/provider quirks, SLOs, rare races)?

## 29. Conclusion

A high-value integration test must be **repeatable** while staying **realistic enough to catch integration bugs**. Replacing every dependency with mocks produces green suites that miss SQL migrations, transaction commits, HTTP serialization, Kafka delivery, and out-of-database state. Conversely, calling live production providers with real clocks and `Thread.sleep` preserves realism at the cost of unreproducible, hard-to-diagnose, CI-hostile failures.

The balanced approach **controls non-deterministic inputs**—`Clock`, business IDs, seeds, triggers, and scripted fault responses—while **keeping real the boundaries under protection** via Spring TestContext, PostgreSQL/Kafka/MinIO Testcontainers, and real HTTP clients hitting journaled fake servers. Verify committed states, exact business identities, bounded conditions, and sensitive oracles; then run repeated, order-reversed, and negative-control checks to prove tests don't merely "pass because mocks hid the bug".

**Ultimate criterion:** when the application is right, tests yield stable verdicts regardless of Docker ports, UUIDs, or irrelevant scheduling order; when a defect hits time, transactions, schemas, serializers, messaging, or side effects, tests **fail for the exact right reason with actionable diagnostic evidence**. That is determinism worth having in CI integration testing.
