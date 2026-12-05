# Measuring Event Wait and State Change Wait Times

In a Spring Modulith application, **receiving an event** and **having the new business state committed and readable from the database** are two distinct milestones. Collapsing them into a single wait lets a test pass even when the consumer's transaction has not finished—or is about to roll back. This lesson builds separate measurements for each milestone using Java, JUnit 5, `@ApplicationModuleTest`, `Scenario`, and Awaitility, enabling you to pinpoint slowness or asynchronous handling defects.

The goal belongs to the **Performance tests** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: measuring cross-module behavior accurately while preserving module boundary verification, database checks, and CI quality gates. Measurements from integration tests reflect **test-observed latency**, which is not automatically pure internal listener latency or production load data.

## 1. Distinguishing Two Kinds of Wait Time

Suppose the `registration` module publishes `MemberSignedUp`; the `profile` module processes the event, creates a profile in status `READY`, and publishes `ProfileReady`. There are at least three important timestamps:

| Milestone | Observable event | Meaning |
| --- | --- | --- |
| `t0` | Test is about to invoke `RegistrationService.signUp()` | Start of end-to-end measurement |
| `t1` | Test observes `ProfileReady` | Listener has reached the result-event publication call |
| `t2` | An independent query sees profile status `READY` | State change is committed and readable |

From these we define:

- **Event wait** = `t1 − t0`: elapsed time until the test observes the outcome event.
- **State wait** = `t2 − t0`: elapsed time until the test observes durable data.
- **Post-event visibility wait** = `t2 − t1`: additional observation interval after the event until the state becomes readable.

Here `t1` is when **the test probe receives the awaited event**, not the exact instant the publisher called `publishEvent()`; `t2` is **the first poll that observes the data**, not the database commit timestamp. That distinction matters when interpreting millisecond-level numbers.

## 2. Understanding Ordering Between Events and Commits

The flow below illustrates a listener publishing `ProfileReady` inside its own transaction:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant R as registration
    participant L as profile listener
    participant DB as Database
    T->>R: signUp(memberId) [t0]
    R->>DB: INSERT member
    R-->>DB: COMMIT
    R-->>L: MemberSignedUp (after commit)
    L->>DB: INSERT profile READY (uncommitted)
    L-->>T: ProfileReady [event observed: t1]
    L-->>DB: COMMIT profile
    loop Poll with timeout
        T->>DB: SELECT profile by memberId
        DB-->>T: READY [t2 when observed]
    end
```

Spring Modulith's `@ApplicationModuleListener` supports post-commit event handling with its own transaction and asynchronous execution. Configure async execution appropriately—for instance, `@EnableAsync` with an executor suited to the application. Never assume that publishing `ProfileReady` inside the listener body guarantees the profile-writing transaction committed. **When an event is published, when an observer receives it, and when data becomes visible are separate things.**

For synchronous event flows or non-transactional listeners, ordering can differ. Always pick `t1` and `t2` according to *the actual business contract*, rather than assuming every listener follows this exact diagram.

## 3. Choosing Verifiable Wait Conditions

Test design starts with two conditions:

1. The `ProfileReady` event must carry the exact `memberId` just generated; event waiting accepts only that ID.
2. A database query in **an independent read transaction** must find exactly one row `profiles(member_id, status = 'READY')`.

`memberId` serves as the correlation ID across event and state. Generate a fresh `UUID` for every measurement iteration to avoid matching an event or profile from another run. Never use “the listener ran” or “wait an extra 1 second” as completion criteria because neither proves the outcome.

Watch out for three sources of measurement error: a JUnit thread holding an uncommitted transaction; a query running in the same persistence context and reading cached state; and leftover data satisfying the wait condition. For this measurement, **do not place `@Transactional` at the test level**, use `JdbcTemplate` for fresh queries by unique ID, and clean fixtures outside the timed region when looping.

## 4. Building a Sample Flow with Two Observation Milestones

The example below uses two application modules under the root package `demo.members`. Place each `public` class/record in its own matching `.java` file; Spring Boot JDBC, transaction, Spring Modulith events, and Spring Modulith test dependencies are required.

The `registration` module inserts a member and publishes the event inside a transaction:

```java
// demo/members/registration/MemberSignedUp.java
package demo.members.registration;

import java.util.UUID;

public record MemberSignedUp(UUID memberId) {}
```

```java
// demo/members/registration/RegistrationService.java
package demo.members.registration;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RegistrationService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public RegistrationService(JdbcTemplate jdbc,
                               ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @Transactional
    public void signUp(UUID memberId) {
        jdbc.update("insert into members (member_id) values (?)", memberId);
        publisher.publishEvent(new MemberSignedUp(memberId));
    }
}
```

The `profile` module listens for the event and publishes the outcome event **after the INSERT statement but before the listener method returns**:

```java
// demo/members/profile/ProfileReady.java
package demo.members.profile;

import java.util.UUID;

public record ProfileReady(UUID memberId) {}
```

```java
// demo/members/profile/ProfileProjector.java
package demo.members.profile;

import demo.members.registration.MemberSignedUp;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class ProfileProjector {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public ProfileProjector(JdbcTemplate jdbc,
                            ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @ApplicationModuleListener
    public void on(MemberSignedUp event) {
        jdbc.update(
            "insert into profiles (member_id, status) values (?, ?)",
            event.memberId(), "READY"
        );
        publisher.publishEvent(new ProfileReady(event.memberId()));
    }
}
```

Because `profile` uses `registration`'s public event type, the dependency direction is `profile → registration`. Never introduce a reverse dependency from `registration` into `profile`'s internal services or repositories. In real deployments, add idempotency handling for redelivered events.

## 5. Initializing the Database and Scoping the Module Test

Two minimal tables can be created by a test migration (the syntax below works on PostgreSQL or H2 with `uuid` support):

```sql
create table members (
    member_id uuid primary key
);

create table profiles (
    member_id uuid primary key,
    status varchar(20) not null
);
```

Place the test class in package `demo.members.profile` and configure:

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ProfileWaitTimeTest {
    // ...
}
```

This bootstrap starts the `profile` module along with its direct dependency needed for the experiment, namely `registration`. Component scanning from root package `demo.members`, a datasource/test migration, a transaction manager, and Spring Modulith test support are required. In environments requiring async execution, enable `@EnableAsync` on the application and verify executor and pool limits in test configuration.

For measurements reflecting real database behavior, prefer the same database engine as production (e.g., via Testcontainers). An in-memory DB validates ordering and timeouts, but its numbers cannot be directly compared to a networked database.

## 6. Measuring Event Wait with `Scenario`

Spring Modulith Test's `Scenario` triggers an action and awaits the matching event without manual `CountDownLatch` wiring or `Thread.sleep()`. Here `ProfileReady` marks the observation point inside `profile`'s processing:

```java
AtomicLong eventObservedNs = new AtomicLong(-1L);
UUID memberId = UUID.randomUUID();
long startNs = System.nanoTime();

scenario.stimulate(() -> registration.signUp(memberId))
    .andWaitForEventOfType(ProfileReady.class)
    .matching(ProfileReady::memberId, memberId)
    .toArriveAndVerify(event -> {
        assertThat(event.memberId()).isEqualTo(memberId);
        eventObservedNs.set(System.nanoTime());
    });
```

`scenario` is a test-method parameter of type `org.springframework.modulith.test.Scenario`, `registration` is the injected `RegistrationService`, and required imports include `java.util.UUID`, `java.util.concurrent.atomic.AtomicLong`, and AssertJ. `matching` protects the test against events with a different correlation ID.

This only confirms the event reached the observer. If the handler publishes `ProfileReady` and then its transaction rolls back, the probe can still observe the event. Checking persisted state in the next section separates those cases.

## 7. Measuring State Wait with Awaitility and JDBC

Add an end-to-end test inside `ProfileWaitTimeTest`. Measure both milestones in **the same run**, using `System.nanoTime()` for monotonic durations and a `COUNT(*)` query to avoid exceptions before the row exists:

```java
package demo.members.profile;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import demo.members.registration.RegistrationService;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ProfileWaitTimeTest {

    @Autowired RegistrationService registration;
    @Autowired JdbcTemplate jdbc;

    @Test
    void measures_event_arrival_and_committed_state(Scenario scenario) {
        UUID id = UUID.randomUUID();
        AtomicLong eventObservedNs = new AtomicLong(-1L);
        long startedNs = System.nanoTime();

        scenario.stimulate(() -> registration.signUp(id))
            .andWaitForEventOfType(ProfileReady.class)
            .matching(ProfileReady::memberId, id)
            .toArriveAndVerify(event -> {
                assertThat(event.memberId()).isEqualTo(id);
                eventObservedNs.set(System.nanoTime());
            });

        await().pollDelay(Duration.ZERO)
            .pollInterval(Duration.ofMillis(10))
            .atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(readyProfileCount(id)).isEqualTo(1));

        long stateObservedNs = System.nanoTime();
        long eventNs = eventObservedNs.get();
        assertThat(eventNs).isGreaterThanOrEqualTo(startedNs);
        assertThat(stateObservedNs).isGreaterThanOrEqualTo(eventNs);

        System.out.printf(
            "event_wait=%.2f ms; state_wait=%.2f ms; after_event=%.2f ms%n",
            toMs(eventNs - startedNs),
            toMs(stateObservedNs - startedNs),
            toMs(stateObservedNs - eventNs)
        );
    }

    private int readyProfileCount(UUID id) {
        Integer count = jdbc.queryForObject(
            "select count(*) from profiles "
                + "where member_id = ? and status = ?",
            Integer.class, id, "READY"
        );
        return count == null ? 0 : count;
    }

    private static double toMs(long nanos) {
        return nanos / 1_000_000.0;
    }
}
```

When the listener commits cleanly, the log reports all three metrics and the test passes. If `ProfileReady` arrives while the INSERT rolls back, `untilAsserted` times out and the test fails. If no event arrives, `Scenario`'s wait fails—indicating a dispatch/listener or publisher failure rather than a state-query failure.

The `after_event` interval spans from when the test receives the event signal to when it reads the committed state, including test thread wakeup and JDBC polling. Even if the commit completed *before* the test callback ran, this figure stays positive due to inspection overhead; it **does not** measure exact “time from publish to commit.”

## 8. Clock Precision, Polling, and Timeouts

Recognize three main sources of measurement error:

| Source | Impact and how to control it |
| --- | --- |
| `System.nanoTime()` | Use for elapsed intervals within one JVM; never compare raw values across processes or against DB timestamps |
| `pollInterval(10 ms)` | State may have committed right after the prior poll; `t2` lags by up to one poll cycle plus query cost |
| Thread/executor scheduling | `t1` and `t2` include thread scheduling, connection acquisition, and test infrastructure latency |
| Event or state timeout | A hang-detection limit, **not** valid latency data; record timeout samples separately |
| Wall-clock (`Instant.now()`) | Useful for timestamps in logs/traces, though subject to clock skew and system time jumps |

Never substitute `Thread.sleep(...)` for an observable condition. Too small a poll interval adds DB load; too large an interval blurs observation precision. Pick a poll interval much smaller than your target latency, tune it for test load, and document the setting in reports.

When you need exact **transaction commit timestamps**, add instrumentation at the transaction layer or use database/tracing telemetry; polling from JUnit cannot pinpoint exact commit times on its own.

## 9. Analyzing Results and Tracking Down Slowness

An *illustrative* log line, not an actual project measurement:

```text
event_wait=42.80 ms; state_wait=57.30 ms; after_event=14.50 ms
```

This means the test observed `ProfileReady` ~42.8 ms after calling `signUp` and saw the `READY` state after ~57.3 ms. The remaining 14.5 ms can include commit time, scheduling, and polling; do not attribute it entirely to the database.

| Symptom | Hypothesis to check |
| --- | --- |
| `event_wait` grows while `after_event` stays steady | Slow dispatch, saturated executor, slow consumer logic before publishing |
| `event_wait` is low while `after_event` is high | Transaction commit, DB locks, polling interval, or connection pool |
| Event arrives, yet state times out | Rollback, insert failure, wedged transaction, or wrong ID/status query |
| Both climb over repeated iterations | Leftover data, event publication backlog, connection leaks, or contended CI resources |
| Only the first iteration is slow | JVM warmup, migrations, initial connections, or context startup |

To separate causes, attach `memberId` to structured logs/traces and record listener start time, SQL completion, commit, executor queue depth, and connection-pool wait time. Emit dedicated spans or metrics inside the application for deep profiling rather than expecting one aggregate JUnit timer to replace telemetry.

## 10. Integrating Results into CI Quality Gates

Split the quality gate into two layers:

1. **Functional and architectural correctness** (mandatory on every pull request): `ApplicationModules.of(MembersApplication.class).verify()` to check module dependencies; `Scenario` test must observe `ProfileReady` for the matching ID; Awaitility must see `READY` within the wait window. `MembersApplication` is the `@SpringBootApplication` class in root package `demo.members`.
2. **Performance in a stable environment** (separate job): run multiple independent samples, discard warmup iterations, store `event_wait` and `state_wait` distributions as separate series (e.g., p50/p95), and stabilize JVM, worker count, database, executor, and runner resources before setting regression thresholds.

Never treat timed-out samples as `5,000 ms` in percentile calculations as if they succeeded: report **timeout counts separately** and treat them as flow-completion failures. Avoid taking a single latency number measured on a developer laptop as a hard threshold for shared CI. To compare results across builds, hold polling configuration, warmup, sample count, and background load constant.

A test run passes criteria when it proves **the matching event arrived**, **the ID-matched state became visible after commit**, and **both wait intervals were measured and reported separately**. That separation quickly exposes dropped events, sluggish listeners, silent rollbacks, and database regressions in Spring Modulith architectures.
