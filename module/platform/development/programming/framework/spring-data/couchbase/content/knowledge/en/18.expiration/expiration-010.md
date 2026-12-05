# Testing Expiration Without Relying on Arbitrary Waits

## 1. Why Is `Thread.sleep` Not a Valid TTL Testing Strategy?

In **Spring Data Couchbase**, a document can be given a lifetime via `@Document(expiry = ...)`, SDK `expiry(Duration)`/`expiry(Instant)`, or a version-specific dynamic expiry mechanism. If you write a test by creating a document, calling `Thread.sleep(5000)`, and asserting it no longer exists, the test can easily fail randomly or even **pass for the wrong reason**.

Example:

~~~java
// Anti-pattern: only illustrates how NOT to write integration tests.
collection.upsert("otp::test", payload,
        UpsertOptions.upsertOptions().expiry(Duration.ofSeconds(5)));

Thread.sleep(5000);

assertThat(collection.exists("otp::test").exists()).isFalse();
~~~

There are at least five problems:

1. The wait duration starts on the **client**, not at the exact instant the server records expiry.
2. Expiry metadata resolution, client/server clocks, and scheduling introduce jitter.
3. An overloaded build agent can shift when the observation executes.
4. If the write targeted the wrong keyspace or the document never existed, a "not found" assertion can still pass by accident.
5. Long fixed sleeps across every test slow down the suite unnecessarily.

The lesson **"Testing Expiration Without Relying on Arbitrary Waits"** belongs to the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. The content connects to document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

After this lesson, you will be able to:

- Separate **time-policy unit tests** from **server-TTL integration tests**.
- Use `Clock.fixed` or `Clock.offset` to test time boundaries without waiting.
- Read `expiryTime()` to prove a mutation assigned the deadline before the document disappears.
- Use **bounded polling**, clear stopping conditions, and reasonable tolerances instead of arbitrary sleeps.
- Verify expiry for `insert`/`upsert`/`replace`, `preserveExpiry`, `touch`, and `getAndTouch`.
- Distinguish KV expiry from index visibility, cache TTL, concurrency, and Query consistency.
- Avoid using **Reactor virtual time** to pretend to speed up Couchbase Server's clock.

Examples follow Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, Couchbase Java SDK 3.x, JUnit 5, AssertJ, and Awaitility style. Exact APIs must be verified against resolved dependencies. Neither Gradle nor Couchbase Server needs to be running to read and prepare this lesson; integration tests execute only when test infrastructure is provisioned.

## 2. Separate Three Kinds of Time to Measure

First, know what the test intends to prove.

| Time Layer | Question | Suitable Technique |
| --- | --- | --- |
| **Business time** | When does a session expire? Is an OTP extended on retry? | `Clock.fixed`, pure functions, unit tests |
| **Couchbase expiry metadata** | Which deadline did the server actually attach? | KV GET with `withExpiry(true)`, time-window comparison |
| **Post-expiry readability** | Does KV eventually stop returning the document once due? | Bounded polling on `exists`/`get` |

There is also another layer: **SQL++ index visibility**. It requires separate tests because the Query/Index service, scan consistency, and index cleanup have different semantics from KV GET.

~~~mermaid
flowchart TD
    A["Expiry testing requirement"] --> B{"What needs to be proven?"}
    B -- "Deadline rules" --> C["Unit test + Clock.fixed"]
    B -- "Mutation sets right deadline" --> D["Read expiry metadata"]
    B -- "Document unreadable via KV" --> E["Bounded polling"]
    B -- "Query/index sees change" --> F["Separate SQL++ / consistency test"]
    C --> G["Explainable results"]
    D --> G
    E --> G
    F --> G
~~~

Without separating goals, a test can "pass" because KV does not find the document, without ever proving the Spring Data annotation was applied by the mapper or `maxTTL` matched requirements.

## 3. Three Invariants to Verify for an Expiring Document

A solid TTL integration test typically proves, in order:

1. **Write succeeded:** the document genuinely exists right after the operation, with the expected key and content.
2. **Expiry set properly:** expiry metadata falls within the expected window or matches the absolute deadline within supported precision.
3. **Became invalid:** after the deadline, a KV lookup eventually returns not-found within a bounded polling window.

Example timeline:

~~~text
T_before       Send mutation to server
T_after        Mutation completes
T_observe      GET expiry metadata + content
T_expiry       Effective deadline returned by server
T_poll         Bounded repeated GET/EXISTS after expiry
T_stop         Assertion passes or test timeout expires
~~~

Do not assume `T_expiry = T_before + TTL` to the exact millisecond. For relative TTLs, when the mutation applies lies within a **window** relative to the request; APIs and servers also have their own resolution.

## 4. Pure Tests Without a Cluster: Inject `Clock` into Business Logic

A session has a 20-minute idle timeout and an 8-hour hard lifetime. The deadline calculation needs no Couchbase call:

~~~java
import java.time.Duration;
import java.time.Instant;

public final class ExpirationPolicy {

    private ExpirationPolicy() {
    }

    public static Instant sessionDeadline(
            Instant issuedAt,
            Instant lastActivityAt,
            Duration idleTimeout,
            Duration absoluteLifetime) {

        Instant idleUntil = lastActivityAt.plus(idleTimeout);
        Instant hardUntil = issuedAt.plus(absoluteLifetime);

        return idleUntil.isBefore(hardUntil)
                ? idleUntil
                : hardUntil;
    }

    public static boolean isActive(Instant now, Instant deadline) {
        return now.isBefore(deadline);
    }
}
~~~

This is a **pure function**: identical inputs yield identical outputs regardless of CI timing. It separates:

- `issuedAt`: initial issuance time, never reset on activity.
- `lastActivityAt`: latest valid event permitted to extend.
- `idleTimeout`: duration from the last activity.
- `absoluteLifetime`: ceiling measured from issuance.

### 4.1. When a Service Needs Current Time

Instead of calling `Instant.now()` everywhere, inject `Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class SessionPolicyService {

    private final Clock clock;

    public SessionPolicyService(Clock clock) {
        this.clock = clock;
    }

    public boolean isNotExpired(Instant expiresAt) {
        return Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

A Spring configuration can provide a `Clock.systemUTC()` bean for production; tests pass `Clock.fixed(...)`. Do not mutate the JVM's default timezone to simulate deadlines when logic uses `Instant`; test timezone conversions in dedicated functions.

## 5. `Clock.fixed`: Test Exact Boundaries Without Sleeping

Suppose a session is issued at 09:00 UTC with valid activity at 16:50. Idle is 20 minutes, yet the hard deadline is 17:00.

~~~java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ExpirationPolicyTest {

    @Test
    void idleDeadlineIsCappedByAbsoluteLifetime() {
        Instant issued = Instant.parse("2026-12-01T09:00:00Z");
        Instant lastActivity = Instant.parse("2026-12-01T16:50:00Z");

        Instant expiry = ExpirationPolicy.sessionDeadline(
                issued,
                lastActivity,
                Duration.ofMinutes(20),
                Duration.ofHours(8)
        );

        assertThat(expiry).isEqualTo(
                Instant.parse("2026-12-01T17:00:00Z")
        );
    }
}
~~~

No waiting. The test does not depend on wall-clock date or machine speed.

### 5.1. Testing Right Before, Exactly At, and After the Deadline

~~~java
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ExpirationBoundaryTest {

    @Test
    void deadlineIsExclusive() {
        Instant deadline = Instant.parse("2026-12-01T17:00:00Z");

        assertThat(ExpirationPolicy.isActive(
                deadline.minusNanos(1), deadline)).isTrue();

        assertThat(ExpirationPolicy.isActive(
                deadline, deadline)).isFalse();

        assertThat(ExpirationPolicy.isActive(
                deadline.plusNanos(1), deadline)).isFalse();
    }
}
~~~

This is a **business rule** you can define accurately at nanosecond precision in Java. Do not confuse this precision with Couchbase Server's expiry metadata resolution.

### 5.2. `Clock.fixed` for a Service with a Time Dependency

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class SessionPolicyServiceTest {

    @Test
    void checksBoundaryUsingInjectedClock() {
        Instant deadline = Instant.parse("2026-12-01T17:00:00Z");
        Clock before = Clock.fixed(
                deadline.minusSeconds(1), ZoneOffset.UTC);
        Clock at = Clock.fixed(deadline, ZoneOffset.UTC);

        assertThat(new SessionPolicyService(before)
                .isNotExpired(deadline)).isTrue();

        assertThat(new SessionPolicyService(at)
                .isNotExpired(deadline)).isFalse();
    }
}
~~~

No real-time wait needed. For complex temporal rules, test boundaries, timezones, and invalid inputs with pure tests before hitting Couchbase.

## 6. Using `Clock.offset` to Simulate Time Progression

`Clock.offset(baseClock, duration)` creates a clock shifted relative to a base clock. It is handy when testing a `Clock`-dependent service across multiple steps.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Clock base = Clock.fixed(
        Instant.parse("2026-12-01T10:00:00Z"),
        ZoneOffset.UTC
);

Clock fiveMinutesLater = Clock.offset(
        base, Duration.ofMinutes(5)
);
~~~

**Boundary:** `Clock.offset` only changes how Java code reads time from `Clock`. It **does not alter Couchbase Server's clock**, does not trigger the expiry pager, and cannot turn a real 5-minute TTL into a few milliseconds in an integration test.

This is the most important distinction in this lesson.

## 7. Why Not Use `System.setProperty` or Change the OS Clock?

Some time-mocking shortcuts cause unintended side effects:

- Changing the OS clock to "push" server expiry can break TLS certificates, logs, cluster coordination, and distributed protocols.
- Mutating the JVM default timezone can affect unrelated tests in the same process.
- Stubbing static `Instant.now()` globally obscures design and breaks across multi-library flows.
- Running a fake server that doesn't implement Couchbase expiry cannot prove real Couchbase behavior.

**Principle:** time travel belongs only at the application logic layer via an injected clock. For Couchbase expiration integration tests, use short controlled TTLs, metadata readback, and bounded polling against a real server.

## 8. Choosing an Isolated Integration Test Environment

A Couchbase cluster used for testing should have:

- Dedicated bucket/scope/collection for tests.
- Known `maxTTL` compatible with the tests.
- A user with sufficient RBAC for test operations, without production admin privileges.
- Pre-created indexes if running SQL++ tests.
- Unique key generation so parallel tests do not collide.
- Safe post-test cleanup if documents remain.
- Synchronized client and server clocks for comparing relative/absolute deadlines.

Example:

~~~text
Cluster test
Bucket: integration_test
Scope: expiration
Collections:
  relative_ttl
  fixed_deadline
  max_ttl_10s
  no_default_expiry
~~~

The test collection `max_ttl_10s` is only an **example name**: the name does not create the policy. You must actually configure `maxTTL` on the server if tests depend on it.

Tools like Testcontainers can spin up Couchbase in CI, provided buckets/collections, indexes, feature flags, and the specific image version are provisioned properly. Do not build tests against a container lacking the keyspace or running a different server version than production.

## 9. Test Dependencies: JUnit, AssertJ, and Awaitility

In Spring Boot projects, `spring-boot-starter-test` typically provides JUnit 5 and AssertJ. For expressive polling, you can add **Awaitility** in `test` scope if not already present:

~~~xml
<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <scope>test</scope>
</dependency>
~~~

The snippet omits a version because many projects manage it via dependency management/BOM. If your BOM does not manage it, declare an appropriate version explicitly.

You can write polling in plain Java with an overall deadline and sleep interval, though Awaitility makes waiting on an **observable condition** much clearer than unexplained sleeps.

### 9.1. Tooling Dependencies Do Not Change the Test Contract

Awaitility does not make documents expire faster; it simply **re-checks until the condition holds or the wait timeout expires**. Tests still need pre-expiry checks and metadata readback to prevent false passes.

## 10. Generate Unique Test Keys and Verify Write Success

Never use a fixed key like `otp::test` across parallel tests, because another test may delete or TOUCH that key.

~~~java
import java.util.UUID;

String key = "expiry-it::" + UUID.randomUUID();
~~~

A test fixture can create a document with the SDK:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

Duration ttl = Duration.ofSeconds(10);

testCollection.upsert(
        key,
        JsonObject.create()
                .put("kind", "expiry-test")
                .put("marker", "created"),
        UpsertOptions.upsertOptions().expiry(ttl)
);
~~~

**Immediately afterward**, GET and assert content:

~~~java
var initial = testCollection.get(key);
assertThat(initial.contentAsObject().getString("marker"))
        .isEqualTo("created");
~~~

If a test only asserts `exists(key) == false` after waiting, a test with a wrong key or unexecuted write can also pass. Reading before expiration proves the create operation took effect.

## 11. Read Expiry Metadata Before the Deadline Arrives

Couchbase Java SDK 3.x provides the ability to request expiry metadata:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var read = testCollection.get(
        key,
        GetOptions.getOptions().withExpiry(true)
);

var expiry = read.expiryTime().orElseThrow();
~~~

`expiryTime()` in supporting SDKs returns an optional value. If the test expects the document to **have an expiry**, `orElseThrow()` is a sound assertion: the test fails when metadata is absent. If testing a **non-TTL** document, write a different assertion matching the actual API contract/version.

Metadata must be checked **early**, before the document expires. After expiry, KV GET may return not-found, so the test can no longer read metadata via a normal GET.

## 12. Compare Relative TTL Using a Window, Not an Exact Timestamp

Suppose the server receives `Duration.ofSeconds(10)`. We know the mutation executed between client start and completion timestamps:

~~~java
import java.time.Instant;
import java.time.Duration;

Instant before = Instant.now();

testCollection.upsert(
        key,
        JsonObject.create().put("kind", "expiry-test"),
        UpsertOptions.upsertOptions().expiry(Duration.ofSeconds(10))
);

Instant after = Instant.now();

Instant actual = testCollection.get(
        key,
        GetOptions.getOptions().withExpiry(true)
).expiryTime().orElseThrow();
~~~

Use a window instead of demanding exact equality:

~~~java
Duration ttl = Duration.ofSeconds(10);
Duration tolerance = Duration.ofSeconds(2);

Instant earliest = before.plus(ttl).minus(tolerance);
Instant latest = after.plus(ttl).plus(tolerance);

assertThat(actual).isBetween(earliest, latest);
~~~

This window is an example for a fairly stable test environment; **it is not a Couchbase-guaranteed bound**. Tolerance must account for SDK/server resolution, clock sync, and environment latency. If you ever need to widen tolerance excessively, diagnose the root cause instead of making the test meaningless.

### 12.1. Client and Server Clocks

If client and server clocks differ significantly, comparing Java's `Instant.now()` against expiry metadata can produce false failures. Before widening tolerance, check NTP/clock synchronization. For absolute deadlines, defining `Instant` also requires consistent clocks and timezones.

## 13. Testing Absolute Expiry with a Fixed `Instant`

When business logic uses a fixed deadline, the test can choose an `Instant` far enough in the future that the document will not vanish before the metadata GET:

~~~java
import java.time.Instant;
import com.couchbase.client.java.kv.UpsertOptions;

Instant deadline = Instant.now().plusSeconds(30);

testCollection.upsert(
        key,
        JsonObject.create().put("type", "absolute"),
        UpsertOptions.upsertOptions().expiry(deadline)
);

Instant actual = testCollection.get(
        key,
        GetOptions.getOptions().withExpiry(true)
).expiryTime().orElseThrow();
~~~

Compare at the actual SDK/server precision:

~~~java
assertThat(actual.getEpochSecond())
        .isEqualTo(deadline.getEpochSecond());
~~~

Using `getEpochSecond()` here is a **second-level test convention**, not an assertion that every server version only has second precision. If server `maxTTL` is shorter, the test may not retain the requested deadline; verify the keyspace policy.

Never use a deadline in the past or too close to now for metadata tests, because the document may expire immediately and become unreadable.

## 14. Conditional Polling with an Overall Timeout Using Awaitility

After verifying the document exists and has the real deadline, the test waits for the **KV non-existence state**.

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

await()
        .atMost(Duration.ofSeconds(25))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            assertThat(testCollection.exists(key).exists())
                    .isFalse();
        });
~~~

Unlike `Thread.sleep`, polling:

- **Stops early** once the condition holds, without wasting the full 25 seconds.
- Has an **upper bound** so tests never hang forever.
- Re-evaluates against the real API rather than guessing from the client clock.
- Fails clearly if the condition never becomes true within the timeout.

The 25-second timeout in the example fits a 10-second test TTL with headroom. It is not a mandatory configuration. Avoid overly tight polling intervals that place needless load on the Data service.

### 14.1. Never Allow a Test to Pass Simply Because the Document Never Existed

**Always assert existence right after writing** before starting to poll for not-found. When using reactive libraries, verify the write publisher actually subscribed and completed before checking.

### 14.2. KV Polling Does Not Prove Physical Deletion

`exists(key) == false` shows the key does not validly exist via KV at the observation time; it does not mean every byte has been purged from storage, replicas, backups, or downstream caches.

## 15. Fairly Complete Relative Integration Test Example

Assume a `testCollection` fixture pre-created by the test harness, pointing to a collection without a `maxTTL` shorter than the test TTL. The test uses JUnit 5, AssertJ, Awaitility, and the Couchbase SDK:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.java.kv.UpsertOptions;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

class CouchbaseExpiryIntegrationTest {

    private Collection testCollection; // Provided by test fixture.

    @Test
    void expiresAfterRequestedDuration() {
        String key = "expiry-it::" + UUID.randomUUID();
        Duration ttl = Duration.ofSeconds(10);

        try {
            Instant before = Instant.now();
            testCollection.upsert(
                    key,
                    JsonObject.create().put("marker", "written"),
                    UpsertOptions.upsertOptions().expiry(ttl)
            );
            Instant after = Instant.now();

            var initial = testCollection.get(
                    key, GetOptions.getOptions().withExpiry(true));

            assertThat(initial.contentAsObject().getString("marker"))
                    .isEqualTo("written");

            Instant actual = initial.expiryTime().orElseThrow();
            assertThat(actual).isBetween(
                    before.plus(ttl).minusSeconds(2),
                    after.plus(ttl).plusSeconds(2)
            );

            await()
                    .atMost(Duration.ofSeconds(25))
                    .pollInterval(Duration.ofMillis(200))
                    .untilAsserted(() ->
                            assertThat(testCollection.exists(key).exists())
                                    .isFalse()
                    );
        } finally {
            try {
                testCollection.remove(key);
            } catch (DocumentNotFoundException ignored) {
                // Already expired: nothing left to clean up.
            }
        }
    }
}
~~~

**Explicitly noted limitation:** the `testCollection` field is an uninitialized fixture in this snippet, since creating buckets/scopes/collections depends on project test infrastructure. This illustrates a test method inside a class wired to a real fixture, not a standalone runnable file without a cluster. In CI, configure RBAC, time synchronization, and appropriate server `maxTTL`.

### 15.1. Cleanup Should Delete Only Its Own Test Key

Never run `DELETE FROM collection` or wipe an entire bucket just to clean up one test. UUID-based keys prevent collisions and allow safe cleanup.

If cleanup fails due to an outage, the test harness should report the failure per policy; do not silently swallow all errors and leave large volumes of long-lived test documents behind.

## 16. Testing No Expiry and Server `maxTTL`

A document without a client-level TTL may still receive a default policy if the bucket/collection has a `maxTTL`.

Testing a "non-expiring document" requires:

1. A test collection confirmed to have an appropriate effective `maxTTL` that does not force TTL.
2. Writing the document without passing expiry.
3. Reading metadata per SDK version to understand the "no deadline" representation.
4. Re-reading after a reasonable observation interval, **without multi-hour waits in CI**.
5. Actively cleaning up the test key.

Do not try to prove **"eternal existence"** with a 30-second test. A test can only prove "no expiry metadata was assigned at observation time" and "still readable after a short window" under controlled server settings.

### 16.1. Test `maxTTL` Separately from Annotation TTL

If a test collection has a 10-second `maxTTL` and the client requests a 30-second TTL, read metadata right after writing to confirm what server policy applied. Do not wait a full 30 seconds just to conclude "the document vanished early."

~~~text
Client requests:     30 seconds
Server maxTTL:       10 seconds
Observed metadata:   deadline ~10 seconds from mutation
~~~

This is an **illustrative verification expectation** for the example config, not automatically identical across every server version/policy/operation. Tests must verify the provisioned policy first.

## 17. Testing Spring Data `@Document(expiry)`

An entity with a static TTL:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(expiry = 20) // 20 seconds per supported release.
public class EphemeralDocument {

    @Id
    private String id;
    private String value;

    protected EphemeralDocument() {
    }

    public EphemeralDocument(String id, String value) {
        this.id = id;
        this.value = value;
    }

    public String getId() { return id; }
    public String getValue() { return value; }
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface EphemeralRepository
        extends CouchbaseRepository<EphemeralDocument, String> {
}
~~~

Integration tests should:

1. Create an entity with a unique key.
2. Call `repository.save(entity)`.
3. Re-read via the repository or SDK GET and verify content.
4. Use the SDK to read expiry metadata from the **exact bucket/scope/collection the entity maps to**.
5. Compare the server-assigned deadline against the expected range for `@Document(expiry = 20)`.
6. Poll KV after the deadline and verify not-found.
7. Clean up the key if the test fails.

If entity mapping points to the default collection while the SDK reads from a different named collection, the test can pass with a false "not-found." Verifying content and keyspace is mandatory.

### 17.1. For the Same Entity, Test Create and Update Separately

Calling `repository.save(entity)` on creation and calling `save(entity)` on update can have different expiry semantics depending on mapper/version. Never infer update behavior from an insert test.

Test separately:

~~~text
10:00  Save new entity with 20-second TTL
10:05  Save modified entity
       → Does metadata keep the original deadline?
       → Or reset the deadline per annotation TTL?
       → Is it subject to maxTTL?
~~~

Read metadata **before and after** the update to draw a conclusion. If policy calls for a fixed deadline, do not rely on a test that only checks "the document still exists" to prove preservation.

## 18. Testing Preserve Expiry When Updating JSON

For OTPs, updating the failed attempt counter **must not extend the lifetime**. You can use `ReplaceOptions.preserveExpiry(true)` with CAS:

~~~java
import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.java.kv.ReplaceOptions;

var before = otpCodes.get(
        otpKey, GetOptions.getOptions().withExpiry(true));

var oldDeadline = before.expiryTime().orElseThrow();
var updated = before.contentAsObject();

updated.put("failedAttempts", 2);

otpCodes.replace(
        otpKey,
        updated,
        ReplaceOptions.replaceOptions()
                .cas(before.cas())
                .preserveExpiry(true)
);

var after = otpCodes.get(
        otpKey, GetOptions.getOptions().withExpiry(true));

assertThat(after.contentAsObject().getInt("failedAttempts"))
        .isEqualTo(2);

assertThat(after.expiryTime().orElseThrow().getEpochSecond())
        .isEqualTo(oldDeadline.getEpochSecond());
~~~

This test verifies **both content and expiry metadata**. Asserting only content lets a mutation that accidentally resets TTL still pass.

### 18.1. Use a Test Key with a Sufficiently Long TTL

If you create a test OTP with a 1-second TTL and run multiple GET/REPLACE/GET steps, the document can expire mid-test, causing errors unrelated to preserve. Choose a TTL long enough to observe metadata, and test expiration races in a **separate** test.

### 18.2. Tests Must Not Resurrect Expired OTPs

Once a document has expired, `replace` typically returns not-found; do not fall back to `upsert` unless business logic truly issues a brand-new challenge.

## 19. Testing Expiry Refresh with `touch`

A shopping cart can be extended after a valid edit:

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.GetOptions;

Instant oldDeadline = carts.get(
        key,
        GetOptions.getOptions().withExpiry(true)
).expiryTime().orElseThrow();

carts.touch(key, Duration.ofSeconds(20));

Instant newDeadline = carts.get(
        key,
        GetOptions.getOptions().withExpiry(true)
).expiryTime().orElseThrow();
~~~

Tests should confirm:

- JSON content is unchanged by TOUCH.
- The new deadline matches the requested duration.
- If proving **forward extension**, let enough time elapse before TOUCH or intentionally set a shorter initial deadline and touch with a longer one.
- Server `maxTTL` does not cap behavior unexpectedly.
- When a key has expired, TOUCH does not create a new document.

An assertion `newDeadline.isAfter(oldDeadline)` is only meaningful if the setup guarantees the new renewal must fall later. With a shorter new TTL, the correct outcome may actually be **shortening** the deadline.

### 19.1. Verify `getAndTouch` Behaves Differently from `get`

Create a document with fixed JSON and read its metadata. Call `getAndTouch(id, ttl)`, verify the returned content and new metadata. Then call plain `get(id)` and confirm it **does not change expiry again**.

Never use `getAndTouch` inside helpers like `readOtp` or `getSessionForAuth` when business rules forbid extending before checking deadlines/revocation.

## 20. Testing That Retries Do Not Drift Fixed Deadlines

Suppose an OTP is created at T0 with deadline T0 + 5 minutes. A technical retry at T0 + 30 seconds must not turn the deadline into T0 + 5 minutes 30 seconds.

A unit test can prove the **compute-once policy**:

~~~java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class FixedExpiryRetryTest {

    @Test
    void retryKeepsOriginalDeadline() {
        Instant issuedAt =
                Instant.parse("2026-12-01T10:00:00Z");

        Instant fixedDeadline = issuedAt.plus(
                Duration.ofMinutes(5)
        );

        Instant retryAt =
                Instant.parse("2026-12-01T10:00:30Z");

        assertThat(fixedDeadline).isEqualTo(
                Instant.parse("2026-12-01T10:05:00Z")
        );

        assertThat(retryAt.plus(Duration.ofMinutes(5)))
                .isNotEqualTo(fixedDeadline);
    }
}
~~~

This tests the math only. To verify service code **actually passes the exact same deadline** into the SDK on retries, use a fake/spy at the appropriate boundary to capture the `Instant` argument or inspect the recorded invocation independently with an SDK mock. Follow with an integration test for a retryable mutation, reading metadata to detect drift.

### 20.1. Ambiguous Mutation Timeouts

On `AmbiguousTimeoutException`, the client cannot know whether the server succeeded in writing. A retry might re-send the operation and alter expiry. Tests must not assume a timeout means "no write occurred."

For OTP challenges, use stable identity, fixed deadlines, idempotency, and state reconciliation. Never unconditionally create a new challenge or send a new code after a timeout just to make a test look successful.

## 21. CAS and Documents Expiring Between Two Operations

A scenario:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant CB as Couchbase
    A->>CB: GET OTP -> CAS c1
    B->>CB: REPLACE OTP -> CAS c2
    A->>CB: REPLACE with CAS c1
    CB-->>A: CAS mismatch
    Note over CB: Alternative case: document expires before REPLACE
    A->>CB: REPLACE when document already expired
    CB-->>A: Not found
~~~

Do not write race tests by picking `Thread.sleep(37)` and hoping two requests interleave at the exact moment.

For CAS conflicts, you can coordinate deterministically:

1. Create a test document and read CAS c1.
2. Writer B mutates using CAS c1 and succeeds, producing a new CAS.
3. Writer A attempts to replace using the stale CAS c1.
4. Assert the CAS mismatch error type per SDK version.
5. Verify expiry metadata was not extended beyond policy.

**This tests concurrent updates**; the document does not need to expire during the test.

### 21.1. Racing with Expiration Is a Separate Integration Test

To verify behavior when a document vanishes between GET and REPLACE, you can:

- Read a document with a short deadline of a few seconds.
- Wait via deadline-bounded polling until KV confirms the document is no longer valid.
- Attempt `replace` on the old key.
- Assert not-found and **no automatic `upsert`**.

This test verifies behavior once the document has expired. It does not prove a specific thread schedule forced a race between two exact instructions, yet it still covers the business branch that must be handled.

## 22. Testing Sessions with Idle and Absolute Deadlines

Sessions typically have two conditions:

~~~text
issuedAt:           09:00
lastActivityAt:     16:50
idle TTL:           20 minutes
absolute lifetime:  8 hours
idle deadline:      17:10
hard deadline:      17:00
effective expiry:   17:00
~~~

Use the unit tests presented above for deadline calculations. Add service tests:

- When `revoked=true`, do not call an extending mutation.
- When `now >= hardDeadline`, reject immediately.
- When 10 minutes remain until the hard deadline, do not call `touch(Duration.ofMinutes(20))` as if there were no cap.
- When the session has not expired, the mutation sets `expiry(effectiveInstant)` or an equivalent controlled option.
- On CAS conflicts, re-read and never reset `issuedAt`.

### 22.1. Separate Business Clocks from the Server Clock

`Clock.fixed` can simulate a session expiring after eight hours **at the Java layer** in a few milliseconds of test time. However, if code sends an `Instant` already in the past to a real test Couchbase instance, the document may expire immediately; that is not a way to speed up an end-to-end idle-policy test.

Good design has **unit tests for policy** and **integration tests for wiring to expiry metadata** using real deadlines far enough out to observe.

## 23. Testing One-Time OTPs, Not Just Expiry

An OTP has requirements:

- Expires 5 minutes from issuance.
- Not extended on wrong entries.
- Attempt count is bounded.
- Can succeed only once.

Tests must cover far more than `exists(key) == false`:

| Scenario | Assertion |
| --- | --- |
| Issuance | Metadata deadline near `issuedAt + 5m` |
| Wrong attempt | Counter changes; deadline unchanged |
| Correct attempt | Only one state transition succeeds |
| Two concurrent requests | CAS prevents two consumptions from succeeding |
| After deadline | Code cannot be verified |
| Timeout retry | Does not create a new deadline |
| Trigger revocation | Cannot be verified even if expiry metadata has not elapsed |
| Wrong purpose/subject | Rejected immediately even while document still exists |

For deadlines and counters, use `Clock.fixed` unit tests; for CAS one-time transitions, use integration tests or fakes with modeled document versions/state. When external side effects like payment or ordering are involved, use idempotency and dedicated flow tests; CAS on the OTP does not create an external transaction.

## 24. Testing Reactive with `StepVerifier.withVirtualTime`: Know the Limits

Reactor provides **virtual time** tools to test `Mono.delay`, `Flux.interval`, and time-based operators **inside the pipeline** without waiting on the wall clock.

Example without Couchbase:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofMinutes(5))
                .thenReturn("EXPIRED")
)
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(4))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("EXPIRED")
        .verifyComplete();
~~~

This verifies that an **in-JVM publisher** emits a signal after the simulated virtual duration.

**It does NOT make Couchbase Server run 5 minutes faster.** If the reactive SDK executes `collection.reactive().get(key)` against a real server, results still depend on the server clock and network. Never wrap a `withVirtualTime` test around an SDK GET expecting a 5-minute server TTL document to expire as soon as Reactor's scheduler advances five minutes.

### 24.1. Separate Reactive Policy from Reactive Integration

A clean design:

- Pure function `ExpirationPolicy` using `Clock` for deadlines.
- Reactive service calling the policy, then invoking a `SessionStore` port.
- Unit tests using a fake port and `StepVerifier` to check signals/errors, optionally using virtual time for retry delays.
- Integration tests using the real reactive SDK with short TTLs and real bounded KV polling.

This separates **in-JVM logical clocks** from **expiry metadata on Couchbase**.

## 25. Reactor Retries Can Unintentionally Extend TTL

Suppose the pipeline is:

~~~java
Mono<?> write = carts.reactive().upsert(
        key,
        content,
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

If the publisher is resubscribed or `retryWhen` resends the mutation, a relative TTL may be applied again and push the deadline out. That may be acceptable for a cart after a real edit, yet it is wrong for a fixed-deadline OTP.

Retry policy tests should:

1. Compute an `Instant fixedDeadline` at business issuance time.
2. Reuse the exact same instant across permitted retry mutations.
3. Assert no new ID or unintended duplicate side effect is created.
4. Never conflate technical retries with business renewal authority.
5. Reconcile state on ambiguous mutation timeouts.

Do not simply slap `retry(3)` onto every mutating command with side effects and assume tests prove the system is safe.

## 26. Test SQL++ Separately from KV Expiry

A derived repository query or `CouchbaseTemplate` predicate query typically uses the SQL++/Index service. Visibility of a mutation or an expired document can be affected by index propagation, query plans, and scan consistency.

Example:

~~~sql
SELECT META(d).id AS id, d.kind
FROM `integration_test`.`expiration`.`relative_ttl` AS d
WHERE d.kind = "expiry-test";
~~~

A query returning no rows is not sole proof that a document expired:

- The secondary index may not yet reflect a recent mutation.
- The query may target the wrong scope/collection.
- The Query/Index service may have an error or mismatched query plan.
- A document may be logically expired while cleanup/index updates proceed on their own schedule.

### 26.1. `REQUEST_PLUS` Does Not Speed Up the TTL Clock

If a test needs read-after-write via SQL++, the Query service offers `QueryScanConsistency.REQUEST_PLUS` per the SDK contract:

~~~java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
        "SELECT META(d).id AS id " +
        "FROM `integration_test`.`expiration`.`relative_ttl` AS d " +
        "WHERE d.kind = $kind",
        QueryOptions.queryOptions()
                .parameters(
                        JsonObject.create().put("kind", "expiry-test"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

`REQUEST_PLUS` brings the index to consistency with mutations at request time per Query service semantics. It **does not force the expiry pager to delete documents immediately as time passes**, and does not replace KV + expiry metadata checks.

### 26.2. Define Clear Query Visibility Tests

When you need to observe the lag between KV and SQL++:

1. Create an isolated test key with a TTL and verify via KV.
2. Use a query with a ready index and test-only key/marker.
3. Run the query at a defined consistency level and record the plan/latency.
4. After the deadline, poll KV to confirm the document no longer validly exists.
5. Measure query visibility separately, noting it as an observation on that cluster/version.
6. Do not conflate Query visibility with millisecond-accurate TTL assertions.

## 27. Test Cache TTL Separately from Couchbase TTL

An application may use Caffeine, Redis, Spring `@Cacheable`, or `Mono.cache`. Application cache TTL is a **different mechanism** from Couchbase expiry metadata.

For example, a session in Couchbase expired at 10:05, yet the cache keeps its read entry until 10:30. A cache hit can return an expired session if the application fails to check the deadline on use.

Test separately:

- The cache never returns data past the business deadline.
- Logout/revocation invalidates per design.
- A cache hit does not unintentionally call Couchbase get-and-touch.
- Cache expiry is never used as proof of server expiry.
- For sensitive documents, stale cached user profiles never bypass session validation at decision points.

Do not `Thread.sleep` for 30 minutes to test cache expiration if the cache library supports a fake ticker/virtual clock; use the cache's own time-control hook. Still, that does **not** replace Couchbase Server's clock.

## 28. Testing Effective-Time Precision and TOCTOU

A request may read an OTP before the deadline yet finish processing after the deadline:

~~~text
T - 100 ms: GET OTP succeeds
T:          OTP deadline
T + 200 ms: Service attempts to accept OTP
~~~

If policy states "accepted only before T," a successful GET is not enough. Test business logic with `Clock.fixed`:

- `now = T - 1 ns` → valid if other state matches.
- `now = T` → rejected.
- `now = T + 1 ns` → rejected.

Then test concurrency/CAS with Couchbase as covered above; do not try to force the server's real scheduler across a nanosecond boundary. For external side effects, establish a clear business confirmation point and appropriate transaction/idempotency controls.

## 29. Verify Error Types: Not-Found Differs from Timeout

A test can see an operation fail to return a document for multiple reasons.

| Error / Signal | What Can Be Concluded |
| --- | --- |
| `DocumentNotFoundException` | Key does not validly exist at read time; may be expired, removed, or never existed |
| `TimeoutException` | Operation did not return before timeout; unknown whether document is live or expired |
| `AmbiguousTimeoutException` on mutation | Unclear whether the server applied the mutation |
| CAS mismatch | Another writer modified the document since the read version |
| Query/index error | SQL++ path has an issue; does not mean TTL is broken |
| Scope/collection does not exist | Misconfigured keyspace; not expiry |
| Authentication failure | Permission/connection failure; cannot be interpreted as expired |

**Never write a test** that "catches every exception and asserts expired." That can turn a cluster outage into a passing test.

A classification example:

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;

boolean noLongerReadable;

try {
    testCollection.get(key);
    noLongerReadable = false;
} catch (DocumentNotFoundException ex) {
    noLongerReadable = true;
}

assertThat(noLongerReadable).isTrue();
~~~

The code catches **not-found** only. Other infrastructure errors are allowed to fail the test so the true cause surfaces.

## 30. Polling Can Also Mislead If Left Unbounded or Unstructured

Polling is not magic. An `await().until(...)` test can still be flaky or useless if:

1. The condition could already pass before the data was written.
2. The overall timeout is shorter than the actual TTL.
3. The polling interval is too aggressive and overloads the server.
4. The test reads the wrong collection.
5. The test treats any exception as success.
6. Another test using the same key calls TOUCH or upserts it again.
7. `maxTTL` configuration changed without the fixture checking it.
8. The test computes deadlines client-side while client/server clocks have major skew.

Therefore always structure tests as:

~~~text
Arrange:
  unique test key
  known test collection and maxTTL
  TTL long enough for initial verification

Act:
  mutation succeeds

Assert before:
  GET content succeeds
  read expiry metadata

Assert after:
  bounded KV polling for not-found

Cleanup:
  delete only the key created by this test
~~~

## 31. Add Diagnostics When Tests Fail

When a TTL test fails in CI, helpful diagnostics include:

- Client start/end timestamps of the mutation.
- Requested TTL or `Instant`.
- Expiry metadata observed before expiration.
- Test bucket/scope/collection and `maxTTL` configuration.
- Polling start time, attempt count, and poll interval.
- Final error: not-found, timeout, CAS mismatch, or Query error.
- Server/SDK/Spring Data versions and test cluster health.
- Any concurrent TOUCH/REPLACE/UPSERT operations.

Never log real OTPs, raw session tokens, passwords, or sensitive JSON just to debug lifetimes. Log sanitized test keys, correlation IDs, and normalized TTL values.

### 31.1. Common Pitfalls

| Symptom | Hypothesis | Resolution |
| --- | --- | --- |
| Test occasionally fails right at 5 seconds | Sleeping at exact boundary | Use metadata and polling with headroom |
| Test "passes" even when write failed | Only asserted not-found | Assert content exists immediately after write |
| Fake `Clock` doesn't expire server docs | `Clock` only affects Java | Use real integration TTL |
| `StepVerifier.withVirtualTime` doesn't drop key | Virtual scheduler doesn't advance Couchbase clock | Separate reactive policy tests |
| No-TTL test still sees expiry | Server `maxTTL` | Inspect effective policy |
| Preserve test sees deadline shift | Non-preserving mutation or different mapper path | Check options and metadata before/after |
| Refresh test doesn't see deadline increase | Short new TTL or `maxTTL` cap | Design a valid timeline |
| Query test fails while KV passes | Index/scan consistency | Test SQL++ separately |
| CAS conflict test is flaky | Two threads uncoordinated | Use stale CAS deterministically |
| Timeout test misclassified as expired | Catching all exceptions | Classify errors accurately |
| Suite runs too slowly overall | Overly long TTLs or pointless sleeps | Split unit/integration, use short controlled TTLs |
| Parallel runs alter test outcomes | Shared key or collection state | Unique keys, isolated fixtures |
| Document expired yet disk hasn't dropped | Physical cleanup differs from logical expiry | Never assert disk usage as TTL proof |
| Test expects millisecond precision | Rounding and clock skew | Use justified tolerances |

## 32. Minimum Test Matrix for the Module

A reliable test suite should cover these business paths:

| Group | Fast Tests (No Couchbase) | Integration Tests (Real Couchbase) |
| --- | --- | --- |
| Relative TTL | `Duration` validation, units | SDK expiry metadata and KV expiry |
| Absolute deadline | `Clock.fixed`, timezones, boundaries | `expiry(Instant)` metadata |
| Session idle/hard limit | `min(idle, hard)` and revoked | Never renew past deadline, CAS |
| One-time OTP | Deadlines, max attempts, status | Preserve expiry, CAS consumption |
| `@Document(expiry)` | Type/mapping config per version | Save create/update and metadata |
| TOUCH / GET-AND-TOUCH | Business decision allowing renewal | Before/after expiry, JSON unchanged |
| Bucket/collection `maxTTL` | Configuration contract | Fixture matching server policy, readback |
| Reactive | `StepVerifier`/virtual time for publisher | Reactive SDK + bounded KV polling |
| SQL++ indexes | Query builder/sanitization | Separate query plan/scan consistency |
| Retry/ambiguous | Idempotency / fixed deadlines | Coordinated or fault-injected scenarios |
| Caches | Cache fake ticker/clock | Cache invalidation + backend expiry |

Not every test needs to run on every commit at the same layer. Unit tests should be fast and deterministic; integration tests can run in a dedicated pipeline with a controlled environment, yet must be thorough enough to catch real misconfigurations.

## 33. Practice Scenario: Redesigning a Broken Time-Based Test Suite

A `checkout-service` has:

~~~text
commerce.auth.sessions
commerce.auth.otp_challenges
commerce.checkout.carts
commerce.processing.temporary_results
~~~

Policies:

- Session: 20-minute idle, 8-hour hard lifetime.
- OTP: 5 minutes from issuance, not extended on wrong entries.
- Cart: 30 minutes after valid edit.
- Temporary result: 24 hours after generation finishes.
- Collection `carts` has a 10-minute `maxTTL`.
- Operations go through repositories, blocking SDK, and reactive SDK.

Old test suite:

~~~java
// Intentional anti-pattern:
repository.save(entity);
Thread.sleep(5000);
assertThat(repository.findById(entity.getId())).isEmpty();
~~~

**Questions:**

1. Why could this test pass even if the entity was never saved successfully?
2. If the annotation TTL is 30 seconds, why is sleeping 5 seconds and expecting expiration wrong?
3. Is there a way to confirm via the SDK that the mapper attached expiry without waiting 30 seconds?
4. How do you test an OTP deadline from issuance using `Clock.fixed`?
5. Why doesn't `StepVerifier.withVirtualTime` speed up server TTL?
6. What test proves incrementing the OTP counter does not refresh expiry?
7. How do you catch a 10-minute collection `maxTTL` breaking a 30-minute cart requirement?
8. For a session hard deadline, should exact boundary checks be tested at the unit layer or server layer?
9. When checking why Query results differ from KV, which factors must be separated?
10. How do you test a CAS conflict without using sleep to manufacture a race?
11. How can a retry after timeout alter an OTP deadline?
12. Rewrite the naive TTL test as **arrange → write → immediate GET + metadata → bounded poll → cleanup**.

**Guided Answers:**

- Verify document existence before waiting.
- Use a fixed `Clock` for business time logic.
- Read expiry metadata right after writing to prove TTL was applied.
- Use bounded polling instead of arbitrary sleeps.
- Test Query/indexes and caches separately from KV.
- Use a stale CAS value to trigger conflicts deterministically.
- For OTPs use fixed deadlines and preserve expiry; for carts account for server `maxTTL`.
- Never treat TTL as a scheduler or an immediate physical erasure guarantee.

## 34. Checklist for a Good TTL Test

- [ ] Test has a clear goal: deadline math, metadata, or KV unreadability.
- [ ] Business time logic is isolated for unit testing with `Clock.fixed`.
- [ ] Couchbase Server's clock is never altered to speed up tests.
- [ ] `Thread.sleep` is not used as the sole proof of expiration.
- [ ] Test keys are unique and contain no real user data.
- [ ] Bucket/scope/collection are explicitly set up and `maxTTL` is verified.
- [ ] Write mutation completes before GET and polling.
- [ ] Content existence is asserted immediately after write.
- [ ] Expiry metadata is read back before the deadline.
- [ ] Relative TTL is checked against a time window, not exact milliseconds.
- [ ] Absolute deadlines are checked at SDK/server-supported precision.
- [ ] Polling has sensible `atMost` and `pollInterval` bounds, never infinite.
- [ ] Only document-not-found counts as missing document; not all exceptions are swallowed.
- [ ] KV not-found is not taken to prove data was purged from backups.
- [ ] Separate tests cover `@Document` create/update and preserve/refresh expiry.
- [ ] Reactive virtual time is used only for in-JVM publishers.
- [ ] SQL++ scan consistency is not used as a tool to force the expiry pager to run.
- [ ] CAS conflicts are tested via coordinated state rather than sleeps.
- [ ] Retries do not generate new deadlines under fixed-deadline policies.
- [ ] Cleanup deletes only keys created by the test itself.
- [ ] Suites are not turned into multi-minute waits when unit tests can prove policy.
- [ ] Test conditions, versions, and diagnostics are recorded on CI failures.

## 35. Summary

Testing expiration in **Spring Data Couchbase** should never rely on "sleep N seconds and hope the document vanishes." A sustainable strategy has **two layers**:

1. **Unit tests with `Clock.fixed`/`Clock.offset`** to verify exact deadline boundaries, idle TTLs, absolute lifetimes, non-extending OTPs, and retry rules with zero waiting.
2. **Integration tests against real Couchbase** to verify writes, read expiry metadata immediately after mutations, and perform **bounded KV polling** until the document becomes invalid.

Keep SQL++ index visibility, cache, and reactive virtual-time tests separate from the server's expiry clock. At the same time, verify `maxTTL`, CAS, timeouts, retries, and repository/`CouchbaseTemplate`/SDK write paths against the exact target keyspace and version.

By testing invariants, measuring at the right layer, and diagnosing observation points systematically, TTL test suites become faster, far less flaky, and genuinely protective of data lifecycles instead of merely testing whether CI waited long enough.
