# Configuring JDBC Time Zones, SQL Logging, and Statistics in Hibernate ORM

## 1. Lesson Objectives

When starting to use Hibernate ORM with a relational database, three configuration areas directly impact operability and debugging:

1. **JDBC time zone:** controls how suitable date/time values are converted between Java, the JDBC driver, and the database.
2. **Displaying and logging SQL:** shows what statements Hibernate actually sends to the database, which parameters are bound, and how many statements execute.
3. **Hibernate Statistics:** measures statement executions, entity loads, collection fetches, cache usage, and internal `SessionFactory` activity.

This lesson uses Java 17+, Spring Boot 3.x with Hibernate ORM 6.x, and PostgreSQL as the illustrative context. Core configuration concepts apply equally when configuring Hibernate/JPA directly; exact logger names or temporal type mappings may vary across versions and JDBC drivers. Examples use the `jakarta.persistence.*` package.

**Desired outcome:** you can store and read UTC instants without environment-induced time shifts, enable logging to diagnose SQL bugs or N+1 queries, and read statistics to identify optimization targets. These observability features carry overhead and data-exposure risks, so development and production settings must differ.

## 2. Visualizing the Full Data Flow

Suppose an order management system records when a customer places an order. The application runs in Vietnam, the JDBC driver connects to PostgreSQL, and another deployment server runs with an OS time zone of UTC. The same real instant must be stored and read consistently.

```mermaid
flowchart LR
    A[Java Instant / OffsetDateTime] --> B[Hibernate mapping]
    B --> C[JDBC driver]
    C --> D[(Database)]
    D --> C
    C --> B
    B --> E[Java application]
    E --> F[Display in user ZoneId]
    B -. generates statements .-> G[SQL log]
    C -. bind parameters .-> G
    B -. counts events .-> H[Hibernate Statistics]
```

Three layers of information must be kept distinct:

| Layer | Question It Answers | Example |
|---|---|---|
| Temporal data | Does the value represent an **instant** or a **wall-clock local time**? | `Instant` differs from `LocalDateTime`. |
| SQL log | What SQL and parameters did Hibernate/JDBC process? | `select ... where id=?` with bind value `42`. |
| Hibernate Statistics | How many statements were prepared, entities loaded, or cache hits occurred? | `prepareStatementCount = 12`. |

**SQL logs and Statistics assist diagnostics; they do not replace end-to-end system tracing/metrics.** Hibernate does not observe full HTTP timing, business processing, network latency, connection pool wait times, or response rendering.

## 3. Understanding Date/Time Types Before Configuring JDBC

The Java Time API defines several types with distinct semantics:

| Java Type | Meaning | Example Use Case |
|---|---|---|
| `Instant` | An absolute point on the UTC timeline. | Order creation time, payment timestamp, audit events. |
| `OffsetDateTime` | Date/time with a specific offset such as `+07:00`; represents an instant. | API integration data carrying an offset, when preserving offset aligns with storage policy. |
| `ZonedDateTime` | Date/time with an IANA zone like `Asia/Ho_Chi_Minh`, including time zone rules. | Schedules tied to a specific region; requires an explicit zone storage strategy. |
| `LocalDateTime` | Date/time **without an offset or time zone**. | Wall-clock appointment time when the zone is stored separately. |
| `LocalDate` | A calendar date, not an instant. | Birthdate, holiday, invoice date. |
| `LocalTime` | A wall-clock time without date or zone. | Daily opening hour. |

Example of the same instant:

```java
Instant orderedAt = Instant.parse("2026-07-10T09:30:00Z");

ZonedDateTime vietnamTime = orderedAt.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(orderedAt);   // 2026-07-10T09:30:00Z
System.out.println(vietnamTime); // 2026-07-10T16:30+07:00[Asia/Ho_Chi_Minh]
```

`2026-07-10 09:30 UTC` and `2026-07-10 16:30 Asia/Ho_Chi_Minh` are **the exact same instant**. Conversely, `"2026-07-10T16:30:00"` as a `LocalDateTime` cannot identify an instant without time zone/offset context.

For system event timestamps, prefer `Instant`. When displaying to users, convert `Instant` to `ZonedDateTime` in the user's time zone. Never use `LocalDateTime.now()` to represent an absolute instant across servers running in different time zones.

## 4. What Does `hibernate.jdbc.time_zone` Actually Do?

Hibernate provides the property:

```properties
hibernate.jdbc.time_zone=UTC
```

When mapping types converted via appropriate JDBC temporal APIs, Hibernate can pass a `Calendar` configured with that time zone to calls such as:

```java
preparedStatement.setTimestamp(index, timestamp, utcCalendar);
resultSet.getTimestamp(index, utcCalendar);
```

This ensures reading and writing timestamps through JDBC shares a consistent time interpretation, especially when the JVM, driver, and database run in different time zones. Exact behavior still depends on the Java type, JDBC type, Hibernate version, dialect, and driver; for example, `Instant`, `OffsetDateTime`, or timezone-aware SQL types may follow different mapping paths than legacy `java.sql.Timestamp`.

### 4.1. What This Property Does Not Do Automatically

- **Does not change the OS or JVM default time zone.** `ZoneId.systemDefault()` still reads the JVM/host setting.
- **Is not equivalent to `SET TIME ZONE 'UTC'`** on a PostgreSQL session; the database session time zone is configured separately.
- **Does not turn `LocalDateTime` into an absolute instant.** It inherently carries no time zone.
- **Does not guarantee preserving the original offset or zone ID of `OffsetDateTime`/`ZonedDateTime`.** That depends on column type, dialect, and Hibernate's timezone storage strategy.
- **Does not control JSON serialized to the frontend.** Jackson, ISO-8601 formatting, user time zones, and API contracts must be configured separately.

Therefore, setting `hibernate.jdbc.time_zone=UTC` is one piece of a consistent time-handling policy, not a single silver bullet for every time-zone bug.

### 4.2. SQL Column Types Also Determine Meaning

In PostgreSQL, two commonly confused types are:

| SQL Type | Meaning | Consequence |
|---|---|---|
| `TIMESTAMP WITHOUT TIME ZONE` (`timestamp`) | Stores wall-clock date/time **without offset or zone**. | Requires an explicit convention on which zone (or UTC) it represents. |
| `TIMESTAMP WITH TIME ZONE` (`timestamptz`) | Represents an instant; PostgreSQL normalizes to UTC internally and renders in the session's time zone. | Does not preserve the original input offset or zone name. |

For instance, reading the same `timestamptz` instant, PostgreSQL can display `09:30+00` in a UTC session and `16:30+07` in an `Asia/Ho_Chi_Minh` session. The stored value represents **one** instant; changing display formatting does not mean the stored data changed.

```sql
SHOW TIME ZONE;

SELECT TIMESTAMPTZ '2026-07-10 09:30:00+00';

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT TIMESTAMPTZ '2026-07-10 09:30:00+00';
```

Run the snippet above on **a dedicated standalone connection for practice**, never running arbitrary `SET TIME ZONE` commands on connections shared via a pool. With connection pools, session-state changes must be managed consistently and restored before returning the connection.

In Hibernate 6, choosing JDBC types for `java.time` and storing `OffsetDateTime`/`ZonedDateTime` also depends on the dialect and timezone-storage settings. If an application needs to retain the original `ZoneId` (e.g., `Europe/Paris`), store a separate domain column `zone_id` rather than assuming `timestamptz` preserves it.

## 5. Configuring Hibernate via Spring Boot

An `application.yml` configuration for a Spring Boot project using JPA/Hibernate might look like:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_user
    password: ${DB_PASSWORD}
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        jdbc:
          time_zone: UTC
        format_sql: true
        use_sql_comments: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
    org.hibernate.stat: DEBUG
```

Explanation of each part:

- `spring.jpa.properties.hibernate.jdbc.time_zone=UTC` is a Hibernate property forwarded by Spring Boot to the JPA provider. Nested YAML as above has the exact same effect.
- `spring.jpa.hibernate.ddl-auto=validate` checks mappings against the existing schema, appropriate when schemas are managed by migrations. For learning projects using in-memory H2, `create-drop` can be used **strictly in a test profile**, never with data that must persist.
- `spring.jpa.open-in-view=false` clarifies persistence context boundaries; lazy associations must be loaded inside appropriate services/transactions.
- `hibernate.format_sql=true` adds line breaks and indentation for readability. This is purely output formatting and does not speed up queries.
- `hibernate.use_sql_comments=true` lets Hibernate attach comments identifying query origins, useful during debugging.
- `hibernate.generate_statistics=true` enables Statistics collection.
- `logging.level.org.hibernate.SQL=DEBUG` logs Hibernate-generated SQL statements.
- `logging.level.org.hibernate.orm.jdbc.bind=TRACE` logs bind parameter values (in Hibernate 6.x).
- `logging.level.org.hibernate.stat=DEBUG` shows logged statistics depending on component and version; exact counts can be read via `SessionFactory.getStatistics()` as shown below.

**This is an illustrative local/dev configuration**, because `TRACE` parameter logging and Statistics can produce high log volumes or expose sensitive data. In production, enable them only as needed for diagnostics under operational policy.

### 5.1. Direct Hibernate vs. Spring Boot Configuration

| Direct Hibernate Configuration | Spring Boot Configuration |
|---|---|
| `hibernate.jdbc.time_zone=UTC` | `spring.jpa.properties.hibernate.jdbc.time_zone=UTC` |
| `hibernate.show_sql=true` | `spring.jpa.show-sql=true` or pass Hibernate property |
| `hibernate.format_sql=true` | `spring.jpa.properties.hibernate.format_sql=true` |
| `hibernate.generate_statistics=true` | `spring.jpa.properties.hibernate.generate_statistics=true` |
| Logger `org.hibernate.SQL` | `logging.level.org.hibernate.SQL=DEBUG` |
| Logger `org.hibernate.orm.jdbc.bind` | `logging.level.org.hibernate.orm.jdbc.bind=TRACE` |

Logging configuration belongs to the application's logging system (e.g., Logback); not every logger corresponds to a Hibernate property under `spring.jpa.properties`.

### 5.2. Using Profiles to Control Observability Levels

Use a safe baseline in `application.yml`:

```yaml
spring:
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        jdbc:
          time_zone: UTC
        format_sql: true
        generate_statistics: false

logging:
  level:
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: OFF
```

In `application-local.yml`, used strictly when debugging locally:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true
        use_sql_comments: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Activate the `local` profile via Spring Boot, such as setting `SPRING_PROFILES_ACTIVE=local`. This illustrates **two configuration options**, not a recommendation to leave TRACE enabled in production.

### 5.3. Explicitly Formatting Application Display Time Zones

JDBC time zone governs part of the persistence boundary. Display formatting must apply the business/user zone:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

Instant createdAt = Instant.parse("2026-07-10T09:30:00Z");
ZoneId viewerZone = ZoneId.of("Asia/Ho_Chi_Minh");

String text = DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm z")
    .withZone(viewerZone)
    .format(createdAt);

System.out.println(text); // 10/07/2026 16:30 ICT (abbreviation varies by locale/runtime)
```

In APIs, standardize on ISO-8601 timestamps with `Z` or an offset, letting the frontend render in the user's time zone. Avoid sending zone-less strings like `"2026-07-10 09:30:00"` for absolute events, as clients interpret them inconsistently.

## 6. Example Entity with Temporal Field

Consider a `purchase_orders` table and a small entity to observe values:

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {}

    public PurchaseOrder(Long customerId, Instant createdAt) {
        this.customerId = customerId;
        this.createdAt = createdAt;
    }

    public Long getId() { return id; }
    public Instant getCreatedAt() { return createdAt; }
}
```

If managing schema explicitly via PostgreSQL migrations:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

To keep the lesson focused, `customer_id` here is a `Long`. In a full application, add a foreign key to `customers` and a `@ManyToOne` association matching your relational model. `TIMESTAMP WITH TIME ZONE` is the clear semantic choice for an **instant** in PostgreSQL; verify that the JDBC/Hibernate mapping matches your running dialect.

A Spring Data JPA repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

A service writing and reading back in separate transactions:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Instant;

@Service
public class OrderTimeService {
    private final PurchaseOrderRepository orders;

    public OrderTimeService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Long create(Long customerId) {
        Instant time = Instant.now();
        return orders.save(new PurchaseOrder(customerId, time)).getId();
    }

    @Transactional(readOnly = true)
    public Instant readCreatedAt(Long orderId) {
        return orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"))
            .getCreatedAt();
    }
}
```

For deterministic tests, use a fixed `Instant` instead of `Instant.now()`. Never compare `toString()` output from a SQL console whose session time zone differs; compare **`Instant` values** in Java or normalize both sides to UTC before asserting.

## 7. Enabling SQL Logs: `show_sql` or Logger?

There are two common ways to inspect Hibernate-generated SQL.

### 7.1. `hibernate.show_sql`

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

In Spring Boot:

```yaml
spring:
  jpa:
    show-sql: true
    properties:
      hibernate:
        format_sql: true
```

`show_sql` prints SQL directly to standard output, typically prefixed with `Hibernate:`. It is handy for quick inspection during exercises, yet bypasses your logging pipeline's levels, formatting, correlation IDs, and log sinks. If `org.hibernate.SQL=DEBUG` is also enabled, each SQL statement will appear twice.

### 7.2. Logging via SLF4J/Logback

In practice, prefer the logger:

```yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: true

logging:
  level:
    org.hibernate.SQL: DEBUG
```

Example log (illustrative; exact syntax depends on dialect):

```text
DEBUG org.hibernate.SQL -
    select
        po1_0.id,
        po1_0.created_at,
        po1_0.customer_id
    from
        purchase_orders po1_0
    where
        po1_0.id=?
```

The `?` placeholder means SQL executes via a **prepared statement** with bound parameters; it does not mean Hibernate forgot to bind values.

### 7.3. Inspecting Bind Parameter Values

In Hibernate ORM 6.x:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Example:

```text
DEBUG org.hibernate.SQL - select ... from purchase_orders po1_0 where po1_0.id=?
TRACE org.hibernate.orm.jdbc.bind - binding parameter (1:BIGINT) <- [42]
```

In Hibernate 5.x, the parameter logger is typically `org.hibernate.type.descriptor.sql.BasicBinder` at `TRACE`, rather than Hibernate 6's logger. Check your actual version before concluding bind logs are unavailable.

Useful Hibernate 6 loggers for deeper investigation:

| Logger | Reference Level | When to Use |
|---|---|---|
| `org.hibernate.SQL` | `DEBUG` | View generated SQL statements. |
| `org.hibernate.orm.jdbc.bind` | `TRACE` | View parameter values bound to `PreparedStatement`. |
| `org.hibernate.orm.jdbc.extract` | `TRACE` | Inspect values extracted from `ResultSet` during deep debugging. |
| `org.hibernate.stat` | `DEBUG` | Observe logged statistics summaries. |
| `org.hibernate.SQL_SLOW` | `INFO` (version-dependent) | Observe queries exceeding the slow-query threshold when configured. |

Because bind/extract logs can contain customer emails, phone numbers, tokens, or sensitive table values, enable them only when truly needed and enforce access controls, retention limits, and redaction/masking policies. SQL logs can also capture application-supplied SQL comments; never put secrets inside SQL comments.

### 7.4. `format_sql`, `highlight_sql`, and `use_sql_comments`

```properties
hibernate.format_sql=true
hibernate.highlight_sql=true
hibernate.use_sql_comments=true
```

- `format_sql`: adds line breaks and indentation, making multi-join queries easier to read.
- `highlight_sql`: emits ANSI color codes in output, helpful in color terminals yet potentially noisy in centralized log aggregators; choose based on log destination.
- `use_sql_comments`: adds comments tracing SQL back to the originating Hibernate/JPA query; exact content depends on query type and version.

These are **observability settings**; they do not optimize SQL, create indexes, or speed up queries. For performance tuning, inspect actual SQL, database execution plans, and query counts.

## 8. Reading SQL Logs for a Business Request

Suppose `GET /orders/42` runs:

```java
PurchaseOrder order = orders.findById(42L).orElseThrow();
```

The logs might look like:

```text
DEBUG org.hibernate.SQL - select po1_0.id,po1_0.created_at,po1_0.customer_id
    from purchase_orders po1_0 where po1_0.id=?
TRACE org.hibernate.orm.jdbc.bind - binding parameter (1:BIGINT) <- [42]
```

When reading logs, answer in order:

1. **Is the query count right?** A request expected to execute one SQL statement that triggers dozens may indicate N+1.
2. **Are only needed columns selected?** `SELECT`ing entire entities when only a DTO is needed fetches excess data.
3. **Do `WHERE`, `JOIN`, and `ORDER BY` match business logic?** Missing filters can force the DB to scan many rows.
4. **Are bind types and values correct?** Wrong IDs, date ranges, or shifted time zones yield wrong results.
5. **Is an index needed?** Only the database execution plan confirms physical bottlenecks.

Hibernate logs normally do not inline `?` placeholders with literal values ready to paste into a SQL console. Prepared statements transmit SQL and bind values separately through the driver protocol. When reproducing in a DB tool, reconstruct parameterized queries with matching types instead of assuming raw log text executes directly.

## 9. Enabling Hibernate Statistics

Hibernate exposes `org.hibernate.stat.Statistics` on `SessionFactory`, providing global counters scoped to an active `SessionFactory`.

```properties
hibernate.generate_statistics=true
```

Spring Boot:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true
```

When disabled, Hibernate does not collect full statistics for this API. When enabled, counters are valuable yet incur overhead, so production should enable them only selectively for diagnostics or rely on metrics infrastructure built for continuous operations.

### 9.1. Reading Statistics in Java

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.springframework.stereotype.Component;

@Component
public class HibernateStatisticsReader {
    private final SessionFactory sessionFactory;

    public HibernateStatisticsReader(EntityManagerFactory emf) {
        this.sessionFactory = emf.unwrap(SessionFactory.class);
    }

    public StatisticsSnapshot snapshot() {
        Statistics stats = sessionFactory.getStatistics();
        return new StatisticsSnapshot(
            stats.getPrepareStatementCount(),
            stats.getEntityLoadCount(),
            stats.getEntityFetchCount(),
            stats.getCollectionFetchCount(),
            stats.getQueryExecutionCount(),
            stats.getSecondLevelCacheHitCount(),
            stats.getSecondLevelCacheMissCount()
        );
    }

    public record StatisticsSnapshot(
        long preparedStatements,
        long entityLoads,
        long entityFetches,
        long collectionFetches,
        long queryExecutions,
        long secondLevelCacheHits,
        long secondLevelCacheMisses
    ) {}
}
```

These metrics are **cumulative totals since startup/enablement or reset**, shared across all requests using that `SessionFactory`. They are not scoped to `GET /orders/42` or a single transaction by default. To measure a single scenario in an isolated test, take `before/after` snapshots and compute deltas without concurrent requests interfering.

### 9.2. Interpreting Common Counters

| Counter | What to Understand | What Not to Infer |
|---|---|---|
| `getPrepareStatementCount()` | Number of JDBC prepared statements prepared as tracked by Hibernate. | Not directly equal to network round-trips or total DB time. |
| `getEntityLoadCount()` | Number of entity loads from the persistence layer tracked by statistics. | Not equal to SQL row count or HTTP requests. |
| `getEntityFetchCount()` | Additional entity fetches recorded. | Do not use this single metric alone to prove/disprove N+1. |
| `getCollectionFetchCount()` | Collection fetch operations. | Not the number of elements inside collections. |
| `getQueryExecutionCount()` | Number of JPQL/HQL/Criteria queries executed. | Not total SQL count, because entity loads, JDBC batching, and caches count differently. |
| `getSecondLevelCacheHitCount()` | Reads served from second-level cache. | Does not reflect the first-level persistence context cache. |
| `getSecondLevelCacheMissCount()` | Second-level cache lookups with no hit. | Misses are not necessarily errors; second-level cache may simply be disabled. |

`getEntityLoadCount()` and `getPrepareStatementCount()` often differ substantially. For example, one query returning 50 entities in a single statement increases `entityLoadCount` far more than `prepareStatementCount`. Conversely, N+1 can make statement counts climb rapidly even when a UI displays only a few fields.

For optimization, combine **multiple signals**: SQL logs, statement counts, fetch/collection counters, application-side latency, and PostgreSQL `EXPLAIN (ANALYZE)` on target queries.

### 9.3. Resetting Statistics in Isolated Tests

```java
SessionFactory sessionFactory = emf.unwrap(SessionFactory.class);
Statistics statistics = sessionFactory.getStatistics();

statistics.clear();

// Execute exactly one business operation with no concurrent requests running.
long statements = statistics.getPrepareStatementCount();
System.out.println("Statements prepared: " + statements);
```

`clear()` resets statistics for the **entire `SessionFactory`**, so never call it from an endpoint or live production traffic. In tests, clearly separate test-data setup, the reset point, the measured action, and `flush`/`clear` calls so the first-level cache does not skew results.

### 9.4. Logging Per-Session Metrics

Hibernate supports logging per-session statistics via session events. In supported versions, reference settings are:

```properties
hibernate.generate_statistics=true
hibernate.session.events.log=true
```

And to view details, enable the listener logger:

```yaml
logging:
  level:
    org.hibernate.engine.internal.StatisticalLoggingSessionEventListener: DEBUG
```

Output can include time spent acquiring connections, preparing/executing JDBC statements, batch counts, flushes, cache access, and internal session timings. Exact logger/property names and formats depend on your Hibernate version; verify with a test run on your current release. **Session metrics do not equal HTTP response latency**, and long-lived sessions or multi-step transactions can be hard to attribute to a single API request.

## 10. Combining Logs and Statistics to Detect N+1

Suppose we have `Customer` and `PurchaseOrder`, where each order references a customer:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

Business code:

```java
List<PurchaseOrder> page = queryOrders();
for (PurchaseOrder order : page) {
    System.out.println(order.getCustomer().getName());
}
```

If many orders reference different customers not yet loaded, Hibernate may execute **one query for the order list plus many queries for individual customers**. This is the N+1 pattern: query count grows with the number of iterated elements.

```text
select ... from purchase_orders ...        -- order list
select ... from customers where id = ?    -- customer for order A
select ... from customers where id = ?    -- customer for order B
select ... from customers where id = ?    -- ...
```

If several orders share the same customer, the persistence context can reuse the already-loaded entity, so total statements may be less than `1 + order count`. Hence the reliable evaluation approach is **reading logs and counting prepared statements on representative datasets**, rather than assuming N+1 always equals `1 + N`.

Remediation depends on the use case:

- For **single-order detail**, `JOIN FETCH` genuinely needed associations and return a DTO from the service.
- For **paginated lists**, prefer DTO projections selecting only required columns; consider two-step fetching when collections must be loaded.
- For repeated lazy traversal, evaluate batch fetching (`hibernate.default_batch_fetch_size`) when it fits access patterns.

Never blindly convert all `LAZY` associations to `EAGER`, as that generally produces bloated, hard-to-control queries. Nor should you apply `JOIN FETCH` on a collection alongside pagination without understanding row multiplication.

### Example Comparing Two Read Approaches

Suppose a test environment seeds 100 orders and their associated customers:

| Read Approach | Observable Behavior |
|---|---|
| Fetch order list, then call `getCustomer()` per record | Multiple SQL SELECTs when customers are not already in the persistence context. |
| Fetch projection `select new ... (o.id, c.name)` | One query returning columns needed for the list view (plus any filter, count query, and paging). |

Measurement methodology: run each approach in an isolated test/transaction, clear the persistence context before each run, reset statistics with no concurrent traffic, capture statement counts, inspect SQL, and compare returned results. Exact counts depend on query generation and settings, so do not hard-code fixed numbers across versions.

## 11. End-to-End Analysis of a Time-Zone Shift Bug

### Scenario

A customer confirms an order at 16:30 in Vietnam (UTC+07), i.e., `2026-07-10T09:30:00Z`. The API writes the timestamp to the database. Querying via SQL console, staff see `09:30`; opening the web app shows `16:30`. This behavior **can be completely correct** if the DB session is UTC while the frontend renders in `Asia/Ho_Chi_Minh`.

If the web UI displays `23:30` or adds 7 hours **twice**, inspect in order:

1. **Java type:** is the field modeling an instant using `Instant`, or only `LocalDateTime`?
2. **Input value:** does the incoming ISO timestamp include `Z`/offset, or is it a zone-less local string?
3. **SQL column type:** `timestamp` or `timestamptz`? Did an earlier migration cast types?
4. **JDBC/Hibernate:** is `hibernate.jdbc.time_zone` actually loaded into `EntityManagerFactory`? Which dialect/driver version is running?
5. **Database session:** what does `SHOW TIME ZONE` return? Does the connection pool alter time zones?
6. **API and frontend:** does JSON serialization/deserialization add/strip `Z`, or manually add an offset before calling `atZone`?
7. **Logs:** do insert/select statements and bind parameters reflect the expected JDBC type and time handling? Note that some bind/log formats do not display original offsets explicitly.

Do not "fix" bugs by adding or subtracting seven hours at multiple layers. Instead, define **which values are absolute instants and which are business-zone wall-clock dates/times**, then enforce conversions strictly at data boundaries.

### 11.1. Practice Exercise with a Fixed Timestamp

Run in a practice environment with PostgreSQL and a defined schema:

```java
Instant expected = Instant.parse("2026-07-10T09:30:00Z");

// Transaction 1: persist new PurchaseOrder(1L, expected)
// End transaction, open a fresh persistence context.
// Transaction 2: load the entity back and read getCreatedAt().

assert expected.equals(actualCreatedAt);
```

Comments represent steps in an integration test, not a standalone executable snippet. For reliable testing, seed a customer fixture if a FK exists, ensure the read truly hits the database via a fresh persistence context, and choose timestamp precision matching the DB column. Some DBs truncate to microseconds/milliseconds, so avoid asserting arbitrary nanoseconds if the database does not store them.

Try reading the same row from two JVMs with different default time zones and verify `Instant` still represents the exact same point in time. Use two separate test processes to avoid calling `TimeZone.setDefault(...)` globally, which affects parallel tests.

## 12. Slow Query Logging and Limits of Hibernate Statistics

Hibernate 6 supports configuring a slow-SQL threshold in milliseconds in supported versions:

```properties
hibernate.log_slow_query=1000
```

Statements exceeding the threshold generally appear in Hibernate's slow-SQL log category. Exact configuration and measurement/logging availability depend on Hibernate version, dialect, and JDBC; after enabling, verify against real workload rather than assuming every slow query appears. Driver measurement limitations or logging configs can prevent expected output.

Even when a "slow query" appears, do not automatically blame a missing index. A slow request can also come from:

- Too many short queries (N+1), none individually exceeding the threshold.
- Waiting for a connection from the pool, or transactions holding connections too long.
- Database locks, contention, and lock waits.
- Loading excessive entities/collections and spending CPU in DTO mapping or JSON serialization.
- Network overhead between app and DB, or non-DB business steps inside the request.

Ordered investigation workflow: measure end-to-end latency → identify slow requests/use cases → count generated SQL → pinpoint costly queries or locks → inspect database execution plans → fix the true root cause and re-measure. On PostgreSQL, run `EXPLAIN (ANALYZE, BUFFERS)` carefully because it executes the query and consumes resources; be especially cautious with data-modifying statements.

## 13. Common Configuration Mistakes

| Symptom | Likely Cause | Fix |
|---|---|---|
| SQL appears twice in logs | Both `hibernate.show_sql=true` and `org.hibernate.SQL=DEBUG` enabled | Use the logger as primary output; disable `show_sql` |
| SQL shows `?` without values | Bind logger disabled, or wrong logger name for Hibernate version | On Hibernate 6 enable `org.hibernate.orm.jdbc.bind=TRACE` in appropriate environments |
| No SQL printed despite `format_sql=true` | `format_sql` only formats output; it does not enable logging | Enable `org.hibernate.SQL=DEBUG` or `show_sql=true` |
| Statistics are all zero | `generate_statistics` disabled, or no operations executed on that `SessionFactory` | Verify config and confirm you inspect the active `SessionFactory` |
| Statement counts vary across runs | Different persistence context/cache state, lazy loads, or concurrent requests | Isolate tests, control flush/clear, measure deltas |
| Timestamps appear shifted | Confusing `timestamp` vs. `timestamptz`, `LocalDateTime` vs. `Instant`, or shifting twice | Verify semantics at each layer and compare UTC instants |
| `hibernate.jdbc.time_zone` set yet SQL console shows different hour | JDBC time zone does not set PostgreSQL session time zone | Check `SHOW TIME ZONE`, column type, and client tool display |
| Low SQL count yet page is slow | Query returns too many rows, poor query plan, locks, or non-DB work | Combine application metrics and DB execution plans |
| Excessive logs or data exposure | Bind/extract TRACE and Statistics left on broadly | Lower log levels, filter sensitive data, restrict enablement window |

## 14. Comprehensive Practice Exercise

Prepare Spring Boot + Hibernate 6 + PostgreSQL, a `purchase_orders` table with `created_at` as `timestamptz`, and a repository finding orders by ID. Perform three rounds:

**Round A — Time Zone.** Set `hibernate.jdbc.time_zone=UTC` and save fixed `Instant` `2026-07-10T09:30:00Z`. Read it back in a new transaction. Use `SHOW TIME ZONE` and a PostgreSQL `SELECT` to observe how session time zone changes display formatting without altering the stored instant. Convert the `Instant` to `Asia/Ho_Chi_Minh` in Java to print `16:30`.

**Round B — SQL.** Disable `show_sql`, enable `org.hibernate.SQL=DEBUG`, `org.hibernate.orm.jdbc.bind=TRACE`, and `format_sql=true`. Call `findById(42L)` with an existing ID, then with a non-existent ID. Identify the SQL, `?` placeholders, JDBC types, and bound values. Temporarily enable `show_sql=true` to observe duplicate logging, then turn it back off.

**Round C — Statistics.** Enable `hibernate.generate_statistics=true` in a test environment. Read 20 orders and print customer names via lazy relations; record `prepareStatementCount` and SQL logs. Next, write a projection query fetching customer names via join, run on an equivalent dataset in an isolated test, and compare statement counts and returned data. To observe session metrics, try configuring the event listener logger and compare JDBC time against end-to-end HTTP latency.

### Completion Criteria

- Explain differences among `Instant`, `LocalDateTime`, `OffsetDateTime`, and IANA `ZoneId`.
- Know that `hibernate.jdbc.time_zone=UTC` governs JDBC timestamp interaction where applicable, **without changing DB session, JVM, or frontend time zones**.
- Configure version-appropriate SQL and bind loggers and know when to enable/disable `show_sql`.
- Retrieve `SessionFactory.getStatistics()`, understand counters are globally cumulative, and distinguish statement counts from entity loads.
- Combine SQL logs and Statistics to detect redundant queries and confirm findings with database execution plans when needed.
- Maintain a local debug configuration and a production configuration that avoids broad TRACE/Statistics and protects sensitive data in logs.

## 15. Takeaways for Production Environments

A consistent operational policy should establish: **store event instants with clear types (`Instant`), standardize time zones at the JDBC/database boundary, render in the user's zone, log deliberately, and measure performance from multiple telemetry sources**.

Hibernate maps entities to SQL, yet does not define full temporal semantics nor replace database monitoring tools. When troubleshooting, separate three questions: "what does this temporal value represent?", "what SQL and bind values did Hibernate send?", and "where is data-access cost spent?". Answering each with proper configuration, logs, and metrics solves issues accurately instead of making arbitrary time-zone offsets or guessing optimizations.
