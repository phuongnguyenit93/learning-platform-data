# DateTimeProvider, Timezones, and Deterministic Test Time

This lesson belongs to the **Auditing** chapter of the **SPRING_DATA_NEO4J** module. When Spring Data Neo4j writes an entity, auditing can automatically populate creation and update timestamps via `@CreatedDate` and `@LastModifiedDate`. The time source is supplied by `DateTimeProvider`, a Spring Data Commons SPI. Choosing the right time source and date-time data type determines whether auditing is consistent across environments and whether it can be tested accurately.

A sound configuration for audit timestamps typically uses `Instant` and an injected `Clock`. Production applications use `Clock.systemUTC()`, while tests use `Clock.fixed(...)` or an adjustable clock. This approach removes dependencies on the host machine's default timezone and eliminates waiting for wall-clock time to pass in tests.

## 1. Where Does DateTimeProvider Fit in Auditing?

Spring Data Neo4j uses Spring Data's common auditing infrastructure. When an entity is saved via a repository or template, auditing reads the metadata on the entity and populates the date-time fields as configured.

Two annotations are commonly used for timestamps:

- `@CreatedDate`: timestamp when the entity was created.
- `@LastModifiedDate`: timestamp when the entity was last updated.

`DateTimeProvider` supplies the time value for these fields. The interface has a single method:

```java
package org.springframework.data.auditing;

import java.time.temporal.TemporalAccessor;
import java.util.Optional;

public interface DateTimeProvider {

    Optional<TemporalAccessor> getNow();
}
```

`getNow()` returns `Optional<TemporalAccessor>`, allowing the provider to supply a Java Time API type. Spring Data uses `CurrentDateTimeProvider` by default. The default provider creates a new `LocalDateTime` on each invocation.

If the application needs timezone control, consistent timestamps across multiple machines, or fixed time in tests, provide a custom `DateTimeProvider` and connect it to `@EnableNeo4jAuditing` via `dateTimeProviderRef`.

## 2. Enabling Auditing for Spring Data Neo4j

Auditing annotations live in `org.springframework.data.annotation`:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Document")
public class Document {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    public Document() {
    }

    public Document(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }
}
```

Repository declaration:

```java
import com.example.graph.domain.Document;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface DocumentRepository extends Neo4jRepository<Document, Long> {
}
```

Auditing must be enabled in Spring configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing
public class Neo4jAuditingConfiguration {
}
```

If `@EnableNeo4jAuditing` is not enabled, merely placing `@CreatedDate` or `@LastModifiedDate` on an entity is not enough for Spring to automatically populate those fields.

Time fields can use JDK date-time types such as `Instant`, `LocalDateTime`, `ZonedDateTime`, `OffsetDateTime`, `LocalDate`, `LocalTime`, `OffsetTime`, as well as `long`, `Long`, and legacy types like `Date` and `Calendar`. Choose the type based on business semantics rather than just display formatting.

## 3. Configuring DateTimeProvider via dateTimeProviderRef

`@EnableNeo4jAuditing` has a `dateTimeProviderRef` attribute to specify the bean name providing the time. Example:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.TemporalAccessor;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(
    dateTimeProviderRef = "auditDateTimeProvider",
    modifyOnCreate = true
)
public class Neo4jAuditingConfiguration {

    @Bean
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider auditDateTimeProvider(Clock auditClock) {
        return () -> Optional.<TemporalAccessor>of(Instant.now(auditClock));
    }
}
```

The two components have distinct roles:

- `Clock` is the time source. `Clock.systemUTC()` obtains the current instant in UTC.
- `DateTimeProvider` converts the time source into an `Optional<TemporalAccessor>` used by Spring Data auditing.

The name `auditDateTimeProvider` in `dateTimeProviderRef` must match the bean name. Injecting `Clock` allows swapping the time source in tests without modifying entities or business code.

If you only track creation and update dates, there is no need to declare an `AuditorAware`. `AuditorAware<T>` is only required when the entity has `@CreatedBy` or `@LastModifiedBy` to obtain the user or process performing the change.

## 4. Meaning of modifyOnCreate and setDates

`@EnableNeo4jAuditing` has two attributes related to recording timestamps:

| Attribute | Default | Meaning |
|---|---:|---|
| `modifyOnCreate` | `true` | Record modification info upon entity creation as well |
| `setDates` | `true` | Allow auditing to populate date-time fields |

With `modifyOnCreate = true`, on entity creation, both `@CreatedDate` and `@LastModifiedDate` can receive the same timestamp. This is appropriate when the application wants `lastModifiedAt` to always have a value after the initial save.

If business rules define `lastModifiedAt` as appearing only after the first update following creation, use `modifyOnCreate = false`:

This is an alternative configuration to the previous section; keep the existing `Clock` and `DateTimeProvider` beans in the same configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(
    dateTimeProviderRef = "auditDateTimeProvider",
    modifyOnCreate = false
)
public class Neo4jAuditingConfiguration {
    // Clock and DateTimeProvider are declared as in the previous example.
}
```

`setDates = false` disables automatic population of date-time fields by auditing. Choose this setting only when the application has another mechanism responsible for writing those values, such as a custom callback or database-level logic. Do not disable `setDates` if you expect `@CreatedDate` and `@LastModifiedDate` to be updated automatically.

## 5. CurrentDateTimeProvider and the Default Timezone

The default `CurrentDateTimeProvider` produces a `LocalDateTime`. `LocalDateTime` represents a date and time on a wall clock, without storing a timezone or offset. When created via `LocalDateTime.now()` without passing a `Clock`, Java uses the system clock with the machine's default timezone.

This can introduce discrepancies across environments. For example, an application node running with the UTC timezone might record `2026-05-10T03:00`, while another node running with the Vietnam timezone might record `2026-05-10T10:00` for the exact same actual moment. These two `LocalDateTime` values contain no information to determine whether they represent the same instant.

When an application runs across multiple containers, servers, or deployment regions, do not let audit timestamps depend on each machine's default timezone configuration. Choose a consistent policy and express that policy in both the data type and `DateTimeProvider`.

## 6. Distinguishing Instant, LocalDateTime, and ZonedDateTime

Three common types express three different meanings:

| Type | Meaning | Has Timezone Info? | Suitable Use Case |
|---|---|---|---|
| `Instant` | A single point on the timeline | Does not store ZoneId; represents a UTC instant | Audit logs, creation/update timestamps, events |
| `LocalDateTime` | Date and time on a local wall clock | No | Opening hours, local appointments when zone is managed separately |
| `ZonedDateTime` | Date and time with timezone and zone rules | Yes | Business schedules needing to preserve a timezone like `Asia/Ho_Chi_Minh` or `Europe/Paris` |

For audit timestamps, `Instant` is usually the easiest choice to compare. It represents an instant on a single unified timeline, regardless of where the application is running.

`LocalDateTime` cannot uniquely identify an instant without a zone or offset. For example, `2026-05-10T10:00` can correspond to multiple different instants depending on the timezone. Do not use `LocalDateTime` as a system-wide timestamp if components need to compare points in time across regions.

`ZonedDateTime` is suitable when the timezone itself is part of the business data. For example, an appointment at 09:00 in `Asia/Ho_Chi_Minh` needs to preserve the zone's rules, especially when handling schedules in regions with daylight saving time transitions. A fixed offset like `+07:00` does not fully replace a `ZoneId` with historical and future rules.

## 7. Why Clock.systemUTC and Instant Are Suitable for Auditing

In a production configuration:

```java
import java.time.Clock;
import java.time.Instant;

Clock clock = Clock.systemUTC();
Instant now = Instant.now(clock);
```

`Clock.systemUTC()` provides a time source in UTC. `Instant.now(clock)` obtains an absolute point in time from that source. When multiple application instances follow the same policy, timestamps can be compared directly without guessing the timezone of the machine that recorded them.

`Clock.systemUTC()` only standardizes how instants are represented; it does not synchronize physical clocks across machines. In multi-instance systems, infrastructure still needs to synchronize system clocks using NTP or an equivalent time service. If one node's clock runs faster than another's, timestamps generated by the two nodes can still skew even though both use UTC.

If you need to display the time to users in Vietnam, convert at the presentation layer:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant recordedAt = document.getCreatedAt();
ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime displayTime = recordedAt.atZone(userZone);
```

The stored value remains an `Instant`; only the display representation is converted to the user's timezone. Do not manually add seven hours to an `Instant` to create local time.

If you need to preserve the original zone in the data, use `ZonedDateTime` or store an additional `ZoneId` as a separate property. Spring Data Neo4j maps `ZonedDateTime` to Cypher `DateTime`; `Instant` is also mapped to Cypher `DateTime`. `LocalDateTime` is mapped to Cypher `LocalDateTime`, which has no zone information.

## 8. Configuring a Provider for Business Logic Requiring a Specific Timezone

If an audit field needs to carry a timezone rather than an instant, create a `Clock` with an explicit zone and return the corresponding type:

This is an alternative configuration in which auditing uses a provider returning `ZonedDateTime`:

```java
import java.time.Clock;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.temporal.TemporalAccessor;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(dateTimeProviderRef = "businessDateTimeProvider")
class BusinessTimeConfiguration {

    @Bean
    Clock businessClock() {
        return Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
    }

    @Bean
    DateTimeProvider businessDateTimeProvider(Clock businessClock) {
        return () -> Optional.<TemporalAccessor>of(ZonedDateTime.now(businessClock));
    }
}
```

The entity uses `ZonedDateTime` for the corresponding audit fields:

```java
import java.time.ZonedDateTime;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;

// These fields reside inside a @Node entity.
@CreatedDate
private ZonedDateTime createdAt;

@LastModifiedDate
private ZonedDateTime lastModifiedAt;
```

There is no need to create a separate provider per timezone just to format data in API responses. For system-wide auditing, keeping `Instant` is usually simpler; convert to the user's zone when displaying. Use `ZonedDateTime` only when the zone is meaningful business data that must be stored with the event.

## 9. Testing DateTimeProvider with Clock.fixed

`Clock.fixed(...)` always returns the same instant. This is a simple way to write tests independent of the system clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.TemporalAccessor;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.data.auditing.DateTimeProvider;

import static org.assertj.core.api.Assertions.assertThat;

class AuditDateTimeProviderTest {

    @Test
    void shouldReturnTheConfiguredInstant() {
        Instant expected = Instant.parse("2026-05-10T03:00:00Z");
        Clock fixedClock = Clock.fixed(expected, ZoneOffset.UTC);

        DateTimeProvider provider = () ->
            Optional.<TemporalAccessor>of(Instant.now(fixedClock));

        assertThat(provider.getNow()).contains(expected);
    }
}
```

This test verifies that the provider returns the configured instant. It does not wait, does not need `Thread.sleep()`, and is unaffected by the default timezone of the machine running the test.

## 10. Using an Adjustable Clock to Test Both Creation and Updates

To test `@CreatedDate` and `@LastModifiedDate` across multiple saves within the same application context, you can create a test `Clock` that allows changing the current instant. The example below uses `AtomicReference` to safely update the time between test steps:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {

    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    AdjustableClock(Instant initialInstant, ZoneId zone) {
        this(new AtomicReference<>(initialInstant), zone);
    }

    private AdjustableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    void setInstant(Instant instant) {
        current.set(instant);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new AdjustableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

In the test configuration, provide this clock as a `@Primary` bean. The `DateTimeProvider` bean in the auditing configuration will receive the test clock instead of `Clock.systemUTC()`:

```java
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class AdjustableAuditTimeConfiguration {

    @Bean
    @Primary
    AdjustableClock testAuditClock() {
        return new AdjustableClock(
            Instant.parse("2026-05-10T03:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

The test can verify both creation and modification times:

```java
import java.time.Instant;

import com.example.graph.domain.Document;
import com.example.graph.repository.DocumentRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.neo4j.test.Neo4jIntegrationTest;

import static org.assertj.core.api.Assertions.assertThat;

@Neo4jIntegrationTest
@DataNeo4jTest
@Import({Neo4jAuditingConfiguration.class, AdjustableAuditTimeConfiguration.class})
class DocumentAuditingIntegrationTest {

    @Autowired
    DocumentRepository repository;

    @Autowired
    AdjustableClock testAuditClock;

    @Test
    void shouldKeepCreationTimeAndAdvanceModificationTime() {
        Instant createdAt = Instant.parse("2026-05-10T03:00:00Z");
        Instant modifiedAt = Instant.parse("2026-05-10T03:05:00Z");

        testAuditClock.setInstant(createdAt);
        Document saved = repository.save(new Document("Draft"));

        assertThat(saved.getCreatedAt()).isEqualTo(createdAt);
        assertThat(saved.getLastModifiedAt()).isEqualTo(createdAt);

        testAuditClock.setInstant(modifiedAt);
        Document loaded = repository.findById(saved.getId()).orElseThrow();
        loaded.setTitle("Published");
        Document updated = repository.save(loaded);

        assertThat(updated.getCreatedAt()).isEqualTo(createdAt);
        assertThat(updated.getLastModifiedAt()).isEqualTo(modifiedAt);
    }
}
```

This is an integration test example: `DocumentRepository`, `Neo4jAuditingConfiguration`, and `AdjustableAuditTimeConfiguration` must be loaded into the test context along with a Neo4j test database. When using `@DataNeo4jTest`, import the auditing and test clock configurations into the slice test using `@Import`. `@Primary` ensures the provider selects the test clock when both production and test beans exist.

With `modifyOnCreate = true`, the initial save sets both fields to `createdAt`. Subsequent saves preserve `createdAt` and update `lastModifiedAt` to the new instant. If `modifyOnCreate = false` is configured, adjust the assertion for the initial save to match your business rules.

## 11. Do Not Compare Against Wall-Clock Time in Tests

A test like the following is prone to flakiness:

```java
import java.time.Instant;

import com.example.graph.domain.Document;
import com.example.graph.repository.DocumentRepository;

import static org.assertj.core.api.Assertions.assertThat;

// This snippet is inside a test using AdjustableAuditTimeConfiguration from the previous section.
Instant beforeSave = Instant.now();
Document saved = repository.save(new Document("Draft"));
Instant afterSave = Instant.now();

assertThat(saved.getCreatedAt()).isBetween(beforeSave, afterSave);
```

Such a test depends on wall-clock timing, clock resolution, execution duration, and timestamp conversion. When running slowly, in parallel, or on machines with different clocks, failures can be hard to reproduce.

With a test clock set to an expected instant, the test has an exact value to compare against. The following snippet is inside a test using `AdjustableAuditTimeConfiguration` from the previous section:

```java
Instant expected = Instant.parse("2026-05-10T03:00:00Z");
testAuditClock.setInstant(expected);

Document saved = repository.save(new Document("Draft"));

assertThat(saved.getCreatedAt()).isEqualTo(expected);
```

Avoid using `Thread.sleep()` to wait for `lastModifiedAt` to differ from `createdAt`. Controlling the clock directly keeps tests fast, deterministic, and expressive of the exact condition under verification.

## 12. Verifying the Time Type After Persisting to Neo4j

Auditing updates properties on the entity before SDN writes the data. SDN includes converters to map Java types to corresponding Cypher types:

| Java Type | Cypher Type in SDN |
|---|---|
| `Instant` | `DateTime` |
| `ZonedDateTime` | `DateTime` |
| `OffsetDateTime` | `DateTime` |
| `LocalDateTime` | `LocalDateTime` |
| `LocalDate` | `Date` |
| `LocalTime` | `LocalTime` |
| `OffsetTime` | `Time` |

With `Instant`, the application stores an instant. With `ZonedDateTime`, the data includes zone information. With `LocalDateTime`, the database receives a date-time value without a zone. Choose the right Java type before designing queries or testing persisted data.

You can verify both type and value with a Cypher query in an integration test:

```cypher
MATCH (d:Document {title: $title})
RETURN d.createdAt AS createdAt,
       d.lastModifiedAt AS lastModifiedAt,
       valueType(d.createdAt) AS createdAtType
```

Property names in the graph depend on entity mapping. If using different names or `@Property`, adjust the query to match that mapping. Direct inspection is helpful when confirming the stored data has the `DateTime` type rather than a manually concatenated ISO string.

## 13. DateTimeProvider and Reactive Auditing

Spring Data Neo4j also supports auditing for reactive infrastructure. Enable reactive auditing with `@EnableReactiveNeo4jAuditing`:

In reactive configurations, use this annotation instead of the imperative `@EnableNeo4jAuditing`. The `DateTimeProvider` bean can still use the `Clock`-based approach from earlier sections.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableReactiveNeo4jAuditing;

@Configuration
@EnableReactiveNeo4jAuditing(dateTimeProviderRef = "auditDateTimeProvider")
class ReactiveNeo4jAuditingConfiguration {
}
```

`DateTimeProvider` still supplies timestamps for date-time fields. If the entity also uses `@CreatedBy` or `@LastModifiedBy`, reactive infrastructure needs `ReactiveAuditorAware<T>` instead of `AuditorAware<T>` to retrieve the principal from the reactive context.

Example `ReactiveAuditorAware` using reactive Spring Security:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

class SecurityReactiveAuditorAware implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
            .mapNotNull(context -> context.getAuthentication())
            .filter(authentication -> authentication.isAuthenticated())
            .map(authentication -> authentication.getName());
    }
}
```

Do not read the imperative `SecurityContextHolder` in a reactive flow. Retrieving the auditor should follow the reactive context so it does not depend on the thread executing the publisher.

## 14. When Is BeforeBindCallback Needed?

`DateTimeProvider` is the standard choice when the goal is supplying timestamps for `@CreatedDate` and `@LastModifiedDate`. If more complex logic is required before an entity is written, Spring Data Neo4j allows declaring a `BeforeBindCallback<T>`; reactive applications have `ReactiveBeforeBindCallback<T>`.

A callback can modify the entity or return a new instance before SDN binds data to the graph. Multiple callbacks can be ordered using `Ordered` or `@Order`. Only use callbacks for genuinely necessary business rules; do not reimplement `DateTimeProvider` with a callback if you only need to change the time source.

A raw Cypher query via `Neo4jClient` does not go through the repository/template entity persistence pipeline. If updating audit fields via direct Cypher, the query must set timestamps explicitly or invoke an entity persistence flow with auditing enabled. Do not assume class-level annotations automatically run for every manual Cypher statement.

## 15. Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| `@CreatedDate` is always null | `@EnableNeo4jAuditing` not enabled or auditing not running through SDN entity persistence | Enable auditing and save via repository/template |
| Servers record different timestamps | Using `LocalDateTime` with different default timezones | Use `Instant` and `Clock.systemUTC()` |
| Flaky tests | Comparing against `Instant.now()` or using `Thread.sleep()` | Inject `Clock.fixed()` or an adjustable clock |
| Original timezone lost | Using `Instant` or `LocalDateTime` when business logic requires ZoneId | Use `ZonedDateTime` or store `ZoneId` separately |
| `@LastModifiedDate` populated on creation | `modifyOnCreate` defaults to `true` | Set `modifyOnCreate = false` if business rules require |
| Modifier name missing | `@CreatedBy`/`@LastModifiedBy` present without configured auditor provider | Provide `AuditorAware` or `ReactiveAuditorAware` |
| Tests accidentally use production clock | Provider does not inject `Clock` or test clock is not the selected bean | Inject `Clock` via constructor/bean and use `@Primary` in tests |
| Timestamps used for strict ordering | System clocks can skew or two operations can share the same timestamp | Use a version, sequence, or separate ID when strict ordering/identity is needed |

## 16. Rules to Remember

- `DateTimeProvider#getNow()` returns `Optional<TemporalAccessor>` for Spring Data auditing.
- The default `CurrentDateTimeProvider` produces `LocalDateTime`; this value carries no timezone.
- Enable auditing with `@EnableNeo4jAuditing` and specify the provider using `dateTimeProviderRef`.
- If recording only timestamps, `AuditorAware` is not needed.
- Use `Instant` for audit timestamps that need to be compared on a shared timeline.
- Use `Clock.systemUTC()` in production and inject `Clock` instead of calling `Instant.now()` directly inside the provider.
- Use `ZonedDateTime` or store `ZoneId` separately when the zone is business data that must be preserved.
- Use `Clock.fixed()` for deterministic single-point tests; use an adjustable clock when testing multiple updates.
- `modifyOnCreate` defaults to `true`; set it to `false` when you do not want `@LastModifiedDate` populated upon creation.
- Do not use timestamps as unique keys or strict ordering counters.

When configuring auditing, decide clearly whether the data to be stored is an instant or a local wall-clock time with a zone. `DateTimeProvider` paired with `Clock` decouples time policy from persistence code, ensuring every instance records consistent timestamps and enabling date-time testing without relying on the real clock.

## References

- [Spring Data Neo4j 8.1.2 – FAQ: How do I audit entities?](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j 8.2 – Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Neo4j 8.2 – Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Commons – DateTimeProvider API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/auditing/DateTimeProvider.html)
- [Spring Data Commons – CurrentDateTimeProvider API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/auditing/CurrentDateTimeProvider.html)
- [Java SE – java.time package](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/package-summary.html)
- [Java SE – Clock API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html)
- [Neo4j Java Driver – Data types and mapping to Cypher types](https://neo4j.com/docs/java-manual/current/data-types/)
