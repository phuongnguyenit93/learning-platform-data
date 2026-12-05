# DateTimeProvider and Deterministic Test Time

## 1. Decoupling the time source from auditing logic

In the **Auditing** chapter of the **SPRING_DATA_COMMONS** module, fields such as `createdAt` and `lastModifiedAt` are usually populated automatically by the auditing infrastructure.

If a test compares them against another call to `Instant.now()`, the values may differ because the two clock reads do not happen at the exact same instant. Using `Thread.sleep(...)` to create a gap between two saves also makes tests slow and environment-dependent.

`DateTimeProvider` lets you supply the time source used by auditing. When wired to `java.time.Clock`, the application can use a real clock in production and a controllable clock in tests.

The goal is not merely making assertions easier to write. Tests need to distinguish:

- Creation time is assigned when a new entity is processed.
- Modification time is updated when a subsequent change occurs.
- Creation time is not overwritten during an update.
- Values are persisted and read back accurately within the store's precision limits.

A deterministic time source lets you verify these behaviors without waiting for wall-clock time to pass.

## 2. What does DateTimeProvider provide?

The interface belongs to Spring Data Commons:

~~~java
import java.time.temporal.TemporalAccessor;
import java.util.Optional;

public interface DateTimeProvider {

    Optional<TemporalAccessor> getNow();
}
~~~

This is the contract signature shown for explanation. When writing applications, use the library interface `org.springframework.data.auditing.DateTimeProvider`, not a custom interface of the same name.

`getNow()` returns a temporal value if the provider can supply a timestamp for that pass.

| Result | Intended meaning |
| --- | --- |
| `Optional.of(instant)` | A timestamp value is available for auditing infrastructure to use |
| `Optional.empty()` | No timestamp is provided for that processing pass |
| `null` instead of `Optional` | Contract violation; not the way to express "no timestamp" |

`Instant` implements `TemporalAccessor`, so it fits this contract. However, the temporal type returned by the provider and the type accepted by the auditing field must still be compatible with the module's conversion mechanism.

### 2.1. The provider does not persist data itself

`DateTimeProvider` is solely a time source. It does not:

- Locate fields annotated with `@CreatedDate`.
- Decide whether an entity is new or existing.
- Enable auditing automatically.
- Write to the database or open a transaction.

Those tasks belong to metadata, the auditing handler, and the store's lifecycle integration points.

High-level flow:

~~~mermaid
flowchart LR
    A["Lifecycle point with auditing integration"] --> B["Auditing handler"]
    B --> C["DateTimeProvider.getNow()"]
    C --> D["Timestamp value"]
    D --> E["Assign matching audit field"]
    E --> F["Persistence pipeline continues"]
~~~

Having a provider bean alone is not enough; the actual auditing infrastructure must be configured to use that bean.

### 2.2. Time and actor are two separate sources

`DateTimeProvider` provides time. `AuditorAware<T>` provides actor information under the synchronous auditing contract.

In the corresponding reactive infrastructure, `ReactiveAuditorAware<T>` may handle resolving the auditor. That does not turn `DateTimeProvider.getNow()` into a method returning `Mono`.

If a reactive module uses this provider, the time lookup method must still be fast and non-blocking. Do not perform network calls or call `block()` to obtain a timestamp inside the provider.

## 3. Using Clock to control time

`Clock` is Java's abstraction for a time source and zone. A provider backed by `Clock` can use the exact same logic in production and in tests.

### 3.1. Type-clear implementation

~~~java
import java.time.Clock;
import java.time.temporal.TemporalAccessor;
import java.util.Objects;
import java.util.Optional;

import org.springframework.data.auditing.DateTimeProvider;

public final class ClockDateTimeProvider
        implements DateTimeProvider {

    private final Clock clock;

    public ClockDateTimeProvider(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    @Override
    public Optional<TemporalAccessor> getNow() {
        return Optional.<TemporalAccessor>of(clock.instant());
    }
}
~~~

Every time `getNow()` is called, the provider reads from the injected clock.

Do not compute `clock.instant()` once in the constructor and cache that result forever if the goal is to use a live clock in production.

### 3.2. Useful types of Clock

| Construction | Behavior | Purpose |
| --- | --- | --- |
| `Clock.systemUTC()` | Reads system time in UTC zone | Live time source for the application |
| `Clock.fixed(t0, ZoneOffset.UTC)` | Always returns the same `Instant` | Testing a single fixed instant |
| `Clock.offset(base, duration)` | Shifts the base clock's time | Simulating an intentional offset |
| Adjustable clock in tests | Test explicitly sets the current instant | Testing creation at `t0`, modification at `t1` |

`Clock.offset(Clock.systemUTC(), ...)` still depends on wall-clock time. It does not make tests deterministic on its own.

If you need a fixed instant with an offset, use a fixed base clock or compute the target `Instant` directly.

### 3.3. UTC is not a business timezone setting

When the provider calls `clock.instant()`, the result is a point on the timeline.

`Clock.systemUTC()` does not turn timestamps into calendar dates for every user. Nor does it dictate the UI's display timezone.

For example, the same `Instant` can be rendered in `Asia/Ho_Chi_Minh` or another zone without changing the underlying instant.

If a field uses `LocalDateTime` while the provider returns `Instant`, conversion may require additional zone rules. Do not assume using a UTC clock eliminates all implicit conversions in downstream layers.

In this lesson's primary examples, auditing fields use `Instant` to keep instant semantics unambiguous.

## 4. Wiring the provider into store auditing

The configuration below illustrates the auditing setup for a Spring Data JPA application using Jakarta Persistence.

It assumes the application already has a JPA provider, datasource, entity/repository scanning, and corresponding auditing dependencies. This is not a complete persistence configuration.

~~~java
import java.time.Clock;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(
        dateTimeProviderRef = "auditingDateTimeProvider",
        modifyOnCreate = true,
        setDates = true)
public class JpaAuditingConfiguration {

    @Bean("auditingClock")
    public Clock auditingClock() {
        return Clock.systemUTC();
    }

    @Bean("auditingDateTimeProvider")
    public DateTimeProvider auditingDateTimeProvider(
            @Qualifier("auditingClock") Clock clock) {

        return new ClockDateTimeProvider(clock);
    }
}
~~~

`dateTimeProviderRef` explicitly designates the provider bean that JPA auditing infrastructure must use. `@Qualifier` clarifies which clock the provider receives when the application defines multiple clocks.

Merely adding a `Clock.fixed(...)` bean in a test when the provider does not use that clock will not freeze auditing time.

Similarly, creating a separate `DateTimeProvider` bean while auditing configuration still points to another source means assertions may continue receiving real time.

### 4.1. Illustrative entity

When applying this, place each public type from the lesson in its own Java file.

~~~java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@Entity
@EntityListeners(AuditingEntityListener.class)
public class AuditNote {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @CreatedDate
    @Column(updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    protected AuditNote() {
    }

    public AuditNote(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }

    public void rename(String title) {
        this.title = title;
    }
}
~~~

Illustrative repository:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface AuditNoteRepository
        extends JpaRepository<AuditNote, Long> {
}
~~~

`@Column(updatable = false)` is a JPA mapping rule for the creation-timestamp column. It does not replace auditing and does not prove the handler will never mistakenly alter the in-memory value.

Therefore, tests should observe both the returned entity and the reloaded data.

### 4.2. Options affecting expectations

In this example:

- `setDates = true` allows date/time fields to be populated automatically.
- `modifyOnCreate = true` allows modification time to also be populated on creation.

If you choose `modifyOnCreate = false`, do not still assert that `lastModifiedAt` is populated as in the creation example.

If date assignment is disabled, even a properly configured provider does not mean the fields will be updated.

Auditing enablement annotations and options are module-specific. Do not carry `@EnableJpaAuditing` verbatim over to MongoDB or R2DBC.

## 5. Unit testing with a fixed instant

The small test below checks that the provider uses the injected clock:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;

import org.junit.jupiter.api.Test;

class ClockDateTimeProviderTest {

    @Test
    void returnsTheInstantFromTheInjectedClock() {
        Instant t0 =
                Instant.parse("2025-04-03T09:15:30.123Z");

        Clock clock = Clock.fixed(t0, ZoneOffset.UTC);
        ClockDateTimeProvider provider =
                new ClockDateTimeProvider(clock);

        assertEquals(Optional.of(t0), provider.getNow());
    }
}
~~~

No sleeping, no multi-second tolerance, and no modifying the OS clock are needed.

This test has a clear scope: verifying the provider. It does not prove:

- Auditing is enabled.
- The auditing handler uses the right provider.
- New entities are detected accurately.
- Fields are persisted and read back intact.

Those points must be verified along the appropriate integration path.

## 6. Adjusting time in tests without waiting for wall-clock time

`Clock.fixed(...)` works well for a single fixed instant. To test creation at `t0` followed by modification at `t1` within the same context, you can use an adjustable test clock.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class AdjustableClock extends Clock {

    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public AdjustableClock(Instant initial, ZoneId zone) {
        this(
                new AtomicReference<>(
                        Objects.requireNonNull(initial, "initial")),
                zone);
    }

    private AdjustableClock(
            AtomicReference<Instant> current,
            ZoneId zone) {

        this.current = current;
        this.zone = Objects.requireNonNull(zone, "zone");
    }

    public void setInstant(Instant instant) {
        current.set(Objects.requireNonNull(instant, "instant"));
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new AdjustableClock(current, zone);
    }
}
~~~

Clocks produced by `withZone(...)` in this implementation share the same adjustable `Instant` source. Changing the zone does not shift the instant itself.

This is a test utility. Production does not need an API allowing tests to arbitrarily reset "now."

`AtomicReference` keeps reading and setting the instant consistent at the reference level. It does not solve two concurrent tests mutating a shared clock at the same time.

Scope the instance appropriately per test and reset the instant at the start of each test. Do not use a mutable static variable as the time source for an entire test suite.

## 7. Test configuration using the same provider implementation

The integration example below uses a Spring Boot 3 test slice and JUnit 5. If your project uses a different test suite or annotation package, adjust the test infrastructure accordingly.

The test configuration still creates `ClockDateTimeProvider` just like production, swapping only the `Clock` source:

~~~java
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@TestConfiguration
@EnableJpaAuditing(
        dateTimeProviderRef = "auditingDateTimeProvider",
        modifyOnCreate = true,
        setDates = true)
public class JpaAuditingTestConfiguration {

    @Bean("auditingClock")
    public AdjustableClock auditingClock() {
        return new AdjustableClock(
                Instant.EPOCH, ZoneOffset.UTC);
    }

    @Bean("auditingDateTimeProvider")
    public DateTimeProvider auditingDateTimeProvider(
            @Qualifier("auditingClock") AdjustableClock clock) {

        return new ClockDateTimeProvider(clock);
    }
}
~~~

This configuration is intended for a test context that loads only this corresponding auditing configuration.

Do not simultaneously import the full production configuration with the same bean names and the same auditing enablement annotation. Choose explicitly which configuration is loaded rather than relying on bean overriding order.

If your project's tests already enable auditing via another configuration, you can keep that configuration and swap the time source using your project's test mechanism. The goal remains verifying the path:

~~~text
auditing handler → selected provider → test clock
~~~

Marking another clock with `@Primary` does not necessarily replace a clock selected via `@Qualifier("auditingClock")`.

Bean names, qualifiers, and `dateTimeProviderRef` must be consistent.

## 8. Testing creation and updates with two concrete instants

The following test assumes `AuditNote` and its repository are discovered by the test slice, the JPA provider supports `Instant` mapping, and the database retains the millisecond fraction in the example.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@Import(JpaAuditingTestConfiguration.class)
class AuditNoteAuditingTest {

    @Autowired
    private AuditNoteRepository repository;

    @Autowired
    private AdjustableClock auditingClock;

    @Autowired
    private EntityManager entityManager;

    @Test
    void keepsCreationTimeAndUpdatesModificationTime() {
        Instant t0 =
                Instant.parse("2025-04-03T09:15:30.123Z");

        Instant t1 = t0.plusSeconds(120);

        auditingClock.setInstant(t0);

        AuditNote created =
                repository.saveAndFlush(
                        new AuditNote("Initial title"));

        Long id = created.getId();

        assertEquals(t0, created.getCreatedAt());
        assertEquals(t0, created.getLastModifiedAt());

        entityManager.clear();

        AuditNote stored = repository.findById(id)
                .orElseThrow(AssertionError::new);

        assertEquals(t0, stored.getCreatedAt());
        assertEquals(t0, stored.getLastModifiedAt());

        auditingClock.setInstant(t1);
        stored.rename("Revised title");

        AuditNote updated = repository.saveAndFlush(stored);

        assertEquals(t0, updated.getCreatedAt());
        assertEquals(t1, updated.getLastModifiedAt());

        entityManager.clear();

        AuditNote reloaded = repository.findById(id)
                .orElseThrow(AssertionError::new);

        assertEquals("Revised title", reloaded.getTitle());
        assertEquals(t0, reloaded.getCreatedAt());
        assertEquals(t1, reloaded.getLastModifiedAt());
    }
}
~~~

Expected results to prove:

| Phase | `createdAt` | `lastModifiedAt` |
| --- | --- | --- |
| Created at `t0` | `t0` | `t0` per `modifyOnCreate` configuration |
| Read back after creation | `t0` | `t0` |
| Modified at `t1` | Keeps `t0` | `t1` |
| Read back after modification | Keeps `t0` | `t1` |

The two instants are two minutes apart in value, yet the test does not have to wait two minutes.

### 8.1. Why must a business field change?

In JPA, update lifecycle callbacks are tied to the persistence context detecting changes and flushing.

If you merely call `save` on an unchanged entity, do not assume the provider will emit an update and invoke auditing as desired.

`stored.rename("Revised title")` creates an explicit change. This lets the test verify an actual update rather than depending on an update statement that is not guaranteed to be issued.

### 8.2. Why use flush and clear?

`save` does not always mean every SQL statement has executed right at that call line.

`saveAndFlush` forces a flush at the desired test boundary. `entityManager.clear()` detaches managed entities from the persistence context so the subsequent find does not simply return the same in-memory object.

As a result, the test distinguishes:

- Auditing updated the entity.
- Reloaded data reflects how persistence stored and converted the values.

Flushing does not mean committing. A test slice may still run inside a transaction that rolls back at the end of the test. This example does not verify commit time or an after-commit listener.

### 8.3. Set the instant before auditing actually runs

The instant must be set before the corresponding save/flush or subscription, depending on the persistence path.

If you build a reactive publisher at `t0` but subscribe after advancing the clock to `t1`, do not assume auditing must receive `t0`. It may read the provider when the pipeline actually processes the entity.

Similarly, advancing the clock to `t1` before the first flush occurs can keep the test from representing "created at `t0`" as intended.

Tests must control both the time source and execution boundaries.

## 9. Assertions prone to false results

### 9.1. Comparing against another Instant.now call

Flaky pattern:

~~~java
repository.save(entity);
assertEquals(Instant.now(), entity.getCreatedAt());
~~~

The auditing call and the assertion call can observe two different `Instant` values.

A "within a few seconds" assertion can be useful in a real-time smoke test, but it does not prove auditing used the intended test provider.

For behavior tests requiring determinism, supply concrete instants and compare according to the precision contract.

### 9.2. Using the same instant for both creation and modification

If the clock remains fixed at `t0`, a test can observe `lastModifiedAt == t0` after an update even if the field was never updated at all.

Using a `t1` distinct from `t0` catches an update path that never executed.

### 9.3. Asserting the exact provider call count

A test tightly coupled to "`getNow` must be called exactly once" usually tests orchestration details rather than data requirements.

Call counts can vary with entity count, lifecycle hooks, flushes, and execution paths.

When the important contract is the date/time values, assert the fields and reloaded data. Only assert call counts when that is genuinely an explicit design requirement.

### 9.4. Sequential mocks by call order

A mock pattern like "first call returns `t0`, second call returns `t1`" can break if the framework calls the provider an extra time.

An adjustable clock per test phase usually expresses intent better: every read during the creation phase sees `t0`, and every read during the modification phase sees `t1`.

## 10. Optional.empty is not a default timestamp

A provider can return `Optional.empty()`. That means it does not supply a timestamp value for that auditing pass.

Do not interpret this result as:

- Defaulting to epoch.
- Defaulting to database time.
- Clearing date/time fields.
- Disabling all of auditing, including actor information.

If a field already has a value, having no new timestamp does not mean the field must be set to `null`. Exact assignment behavior still follows the handler and integration path.

If a column is required in the schema and a new entity receives no timestamp, the write may fail due to data constraints.

With a standard `Clock` source, the provider in this lesson always returns an `Instant`. Only return an empty result when that is a meaningful, verified choice—never use it to mask a clock configuration error.

## 11. Storage precision belongs in test expectations

`Instant` can carry nanoseconds. A store, driver, or converter does not necessarily retain the full fractional part.

For example, bridging through `java.util.Date`:

~~~java
import java.time.Instant;
import java.util.Date;

Instant source =
        Instant.parse("2025-04-03T09:15:30.123456789Z");

Instant restored = Date.from(source).toInstant();
~~~

Through this conversion, `restored` is:

~~~text
2025-04-03T09:15:30.123Z
~~~

This is sub-millisecond precision loss, not a malfunctioning test clock.

For SQL columns, document databases, or other storage types, understand the actual limits and truncation or rounding rules.

There are three reasonable ways to handle this depending on your goal:

1. Choose test instants aligned to the preserved precision, such as milliseconds in the example.
2. Normalize expectations according to the defined conversion contract.
3. Use higher precision if the business genuinely requires it and the entire persistence path supports it.

Do not add multi-second tolerances just to make every assertion pass. Wide tolerances can hide using the wrong time source or wrong timezone.

If the contract truncates sub-millisecond parts, you can use `truncatedTo(ChronoUnit.MILLIS)` in expectations. Do not apply that mechanically to a store that rounds or follows a different rule.

Also distinguish the in-memory entity before reload from data actually persisted. The entity may still retain nanoseconds that the database reduced in precision.

## 12. Time sources DateTimeProvider does not control

A test clock controls only calls that go through it.

| Source | Controlled by this lesson's provider? |
| --- | --- |
| `clock.instant()` in `ClockDateTimeProvider` | Yes |
| Direct `Instant.now()` calls in another service | No |
| Database `CURRENT_TIMESTAMP` default | No |
| Database triggers auto-updating timestamps | No |
| Transaction commit instant | No |
| Time an external system receives a notification | No |
| Clocks used for timeouts or other schedulers | No, unless wired separately |
| Actor information from `AuditorAware` | No; that is a separate data source |

If both the database and the application assign the same field, clarify which side owns the value.

A field populated with `t0` by auditing but overwritten with database time by a trigger will not be adequately tested by asserting on the entity before reloading.

If you intentionally rely on database-generated timestamps, test that mechanism under the database's contract. Do not expect `DateTimeProvider` to govern a time source outside its scope.

### 12.1. Auditing time is not automatically business time

`createdAt` populated by auditing typically describes when the entity passed through the application's auditing point.

Data ingested from another system might have:

~~~text
occurredAt: when the original event occurred
createdAt: when the record was created by the application
~~~

The two fields can legitimately differ.

Do not force a global `DateTimeProvider` to return per-record event timestamps if that is business data that should be stored separately.

Similarly, auditing timestamps are not monotonic sequence numbers. Real clocks can be adjusted, multiple entities can share the same timestamp, and transactions can complete in a different order than when timestamps were captured.

## 13. New entities, lifecycle, and store scope

A right time source is still insufficient if the infrastructure treats the entity in a different state than expected.

### 13.1. New-entity detection

Populating `createdDate` depends on auditing taking the creation or modification path.

New-entity detection may involve IDs, versions, `Persistable`, or store mechanisms. Do not apply a "non-null ID always means existing record" rule across every model.

If a test pre-assigns an entity ID while the store still needs a custom is-new strategy, configure it explicitly. `DateTimeProvider` cannot fix that classification mismatch.

### 13.2. Direct write APIs may bypass auditing

A SQL update, JPQL bulk update, or direct driver call may not traverse entity listeners/callbacks like `save(entity)`.

A fixed clock will not make callbacks appear on an execution path that does not integrate auditing.

If the application uses such update paths, decide how audit fields are assigned for each path, or use another suitable data mechanism.

### 13.3. Module-specific configuration

| Module | What to verify |
| --- | --- |
| Spring Data Commons | `DateTimeProvider` contract and shared auditing infrastructure |
| Spring Data JPA | Enable JPA auditing, register entity listener, and watch flush timing |
| Spring Data MongoDB | Enable module auditing, check mapping callbacks and stored temporal type |
| Spring Data JDBC | Verify aggregate auditing and module write paths |
| Spring Data R2DBC | Verify reactive auditing and when the pipeline actually executes |
| Other modules | Check auditing enablement mechanism, field types, and supported lifecycle paths |

Do not copy a JPA test using `EntityManager.clear()` directly into MongoDB or R2DBC. Each store needs its own reload verification and execution boundaries.

What is portable is the `Clock`-based provider and the pattern of creating at `t0` and modifying at `t1`.

## 14. Test isolation

An adjustable clock is intentionally mutable state. Scope it so tests do not interfere with one another.

Helpful practices:

- Reset the instant at the start of every test.
- Do not let two parallel tests drive the same clock without isolating scope.
- Do not change the JVM default timezone or OS clock to test a provider.
- Do not let fixtures accidentally call `save` before the test sets the intended instant.
- Complete the first persistence step at the required boundary before switching to the second instant.

If the Spring context is reused across tests, the clock bean may also be reused. Rolling back database changes does not automatically restore the clock's state.

Therefore, resetting data and resetting the time source are two separate steps.

With asynchronously executing publishers, do not advance the clock to a new instant while work from the earlier phase is still running and expected to observe the old instant.

## 15. Relationship to repositories and queries

Auditing-assigned timestamps affect queried data, not just post-save assertions.

### 15.1. Sorting and pagination

A test with a fixed clock may create multiple records sharing the same `createdAt`. That is a valid scenario that exposes pagination depending on a non-unique sort key.

If deterministic ordering is required, design an appropriate tie-breaker key, such as the ID according to the store's sorting capabilities.

Do not nudge the clock slightly for each record just to hide the fact that the application lacks a stable ordering contract.

### 15.2. Derived queries over time ranges

For queries like "created from `t0` to before `t1`," set clear test instants and verify boundary values precisely.

The provider controls the timestamp assigned to data. It does not automatically fix boundary operators in derived query method names or query statements.

If a query is based on a user's calendar date, still convert that date into a time range in the business timezone before comparing against `Instant`.

### 15.3. Query by Example and projections

A probe reused from a saved entity may contain non-null auditing fields. If you do not intend to match on them, configure the matcher or construct the probe appropriately.

A projection formatting dates in the user's timezone also does not alter the `Instant` stored in the auditing field.

Do not swap the provider for a display timezone just to make a DTO look right. Keep the instant source and presentation formatting as separate responsibilities.

## 16. Diagnosing common failures

| Symptom | Possibilities to check | How to address |
| --- | --- | --- |
| Still getting real time despite `Clock.fixed` in test | Auditing is not using that provider or clock | Check `dateTimeProviderRef`, bean names, and qualifiers |
| Date/time fields are always `null` | Auditing not enabled, missing listener/callback, `setDates` disabled, or empty provider | Inspect the full integration path, not just the provider |
| `lastModifiedAt` is `null` on creation | `modifyOnCreate` disabled or wrong creation path | Reconcile configuration and test contract |
| `lastModifiedAt` does not change on edit | Entity not dirty, not flushed, or update bypassed auditing | Introduce a real change and inspect execution checkpoint |
| `createdAt` treated as new during an update | Incorrect new-entity detection | Check ID, version, and is-new strategy |
| Right on entity, wrong after reload | Precision, converter, or database overwrite | Check actual persisted value and field ownership |
| Test passes alone, fails in suite | Mutable clock or shared fixture not reset | Isolate state and control parallel execution |
| Reactive gets `t1` even though publisher was built at `t0` | Auditing reads the clock when the publisher executes | Set the instant around the subscription boundary being tested |
| Adding `@Primary` does not swap the clock | Provider selects bean by explicit qualifier | Replace the exact dependency used by the provider |
| Trigger timestamp ignores test instant | Time source lives inside the database | Test the database mechanism separately |

Do not fix failures by adding sleeps or widening tolerances before identifying which time source is actually being used.

A clear checklist sequence is:

~~~text
Does auditing run?
Is the right provider selected?
Does the provider read the right clock?
Was the instant set before the execution point?
Does saved data preserve the expected precision?
~~~

The examples and test code in this lesson are illustrative documentation. They are not reports of executed tests or endorsements of a specific store configuration.

## 17. Self-check questions

**Does `DateTimeProvider` enable auditing automatically?**

No. It only supplies timestamps. The module must enable auditing and use that provider along the appropriate lifecycle path.

**Why might adding `Clock.fixed` to the context not be enough?**

Because the provider may not receive that clock, or the auditing handler may be using a different provider.

**Why are two instants `t0` and `t1` needed?**

To distinguish initial creation time from modification-time updates. A single fixed instant can mask a failure to update.

**Does `Optional.empty` mean fall back to database time?**

No. It simply indicates the provider supplied no timestamp for that pass.

**Does a fixed clock control `CURRENT_TIMESTAMP` or triggers?**

No. Those are separate database-side time sources.

**Do flush and clear prove a transaction committed?**

No. They verify the save and reload path within the transaction scope, without replacing commit verification.

**Does a deterministic time source guarantee unique record ordering?**

No. Multiple records can share the same timestamp. Queries and pagination still require an appropriate ordering key.

**What should you remember when applying this in Spring Data Commons?**

Extract the time source into an explicit dependency, wire it properly into the store's auditing, and verify values across concrete execution phases. Then reconcile precision, new-entity detection, and write paths that may bypass auditing.
