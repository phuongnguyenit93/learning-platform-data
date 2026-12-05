# CRUD, Derived Queries, and @Query with Reactive Return Types

A Spring application needs to fetch booking status, save orders, list transactions for a day, or display customer history. With Spring Data Cassandra, developers can write a Repository to perform CRUD, derive queries from method names (**derived queries**), or use `@Query` to declare explicit CQL. When the application uses **Reactive Spring**, these operations typically return **`Mono<T>`** or **`Flux<T>`** instead of returning an entity or `List` immediately at call time.

A common misconception: **reactive return types do not change how Cassandra partitions data, CQL restrictions, or write semantics**. A `Flux<Booking> findByStatus(...)` method does not turn a query missing a partition key into an efficient query; `save(...)` can still perform an upsert; `Mono<Void>` from `deleteById(...)` does not mean multiple tables were deleted in one transaction. Reactive enables asynchronous I/O streams and composable backpressure-aware pipelines, yet the application must still design **tables around queries, consistency, paging, and load control**.

This lesson belongs to the **Reactive Access** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module focuses on accessing Apache Cassandra using entity mapping, Repositories, `CassandraTemplate`, CQL queries, partition key design, consistency, paging, and performance in distributed data systems. This lesson covers **CRUD, derived queries, and `@Query` for Reactive Repositories**, and does not replace dedicated coverage of Reactor internals or Cassandra transactions.

**After this lesson, you will be able to:**

1. Explain why `Mono<T>` fits 0–1 results while `Flux<T>` fits many results.
2. Create a `ReactiveCassandraRepository<Entity, ID>` and perform `save`, `findById`, `findAllById`, `existsById`, `count`, and `deleteById`.
3. Write derived queries based on **partition keys/clustering keys**, including composite primary keys.
4. Use `@Query` with `?0`, `?1` placeholders and explicit CQL `SELECT` statements.
5. Distinguish queries that Spring Data **parses syntactically** from queries that Cassandra **accepts and executes efficiently**.
6. Combine `map`, `flatMap`, `switchIfEmpty`, `concatMap`, `flatMap(..., concurrency)`, and `onErrorResume` in a controlled way.
7. Understand **cold** reactive publishers, subscriptions, cancellation, paging, backpressure, and limiting in-flight requests.
8. Test CRUD/query flows with Reactor Test/`StepVerifier` and integration tests against real Cassandra.

## 1. What problem do Reactive Repositories solve?

A synchronous Repository returns `Booking` or `List<Booking>` once the read completes. While the Cassandra coordinator/replicas are processing, the calling thread must wait.

A Reactive Repository models the work as a **Publisher**:

```java
Mono<BookingById> one = repository.findById(bookingId);
Flux<BookingByDay> many =
        dayRepository.findByKey_TenantIdAndKey_BookingDay(
                tenantId, day);
```

Here `one` and `many` are not already-fetched records. They describe a **pipeline that emits results when subscribed**. WebFlux, `StepVerifier`, or another subscriber is responsible for consuming the pipeline.

```mermaid
flowchart LR
    A["HTTP/WebFlux subscriber"] --> B["Reactive service"]
    B --> C["Reactive Repository"]
    C --> D["Spring Data mapping"]
    D --> E["Async Cassandra Driver"]
    E --> F["Cassandra cluster"]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

Expected benefits: avoiding holding a blocking thread per query waiting on I/O, cleanly expressing data/error/completion flows, and integrating with reactive stacks. **Trade-offs**: you must understand subscriptions, lifecycles, schedulers, backpressure, and side effects.

## 2. What results do Mono and Flux represent?

Reactor provides two common types:

| Type | Element count | Example | Notes |
| --- | ---: | --- | --- |
| `Mono<BookingById>` | 0 or 1 | `findById(id)` | Not found normally **completes empty**, never emits `null` |
| `Mono<Boolean>` | 1 boolean result on success | `existsById(id)` | `false` is a valid result, not an exception |
| `Mono<Long>` | 1 number | `count()` | Full-table counts can be very expensive on Cassandra |
| `Mono<Void>` | 0 values, completion signal | `deleteById(id)` | Completion does not imply a multi-table transaction |
| `Flux<BookingByDay>` | 0 to many | Query by tenant/day | May span multiple Cassandra pages |
| `Flux<BookingById>` | 0 to many | `findAllById(ids)` | Must bound the number of IDs and queries |

Key signal terms:

- **`onNext`**: emits a value.
- **`onComplete`**: finishes successfully.
- **`onError`**: finishes with failure, e.g., timeout, schema error, or mapping error.

`Mono.empty()` differs from `Mono.error(...)`:

```java
Mono<BookingById> notFound = Mono.empty();
Mono<BookingById> storageError =
        Mono.error(new IllegalStateException("Cassandra unavailable"));
```

Never use `Mono.just(null)` to represent "not found": Reactor forbids emitting `null` as a normal element.

## 3. Required project components

A Spring Boot project using Reactive Spring Data Cassandra typically includes:

1. **Spring Data Cassandra** with reactive support and repository scanning configured.
2. **Apache Cassandra Java Driver 4.x** compatible with the chosen Spring Data version.
3. **Project Reactor** (`Mono`/`Flux`), and **Spring WebFlux** if HTTP endpoints are also reactive.
4. **CqlSession**, mapping context, converters, and Spring-managed keyspace/connection configuration.
5. **Reactor Test** for `StepVerifier` in test scope; real Cassandra or Testcontainers for integration tests.

Dependencies must align with the **Spring Boot BOM / release train**; never mix arbitrary Spring Data and Java Driver versions. In the examples below, we use reactive Cassandra API names common in modern releases. When a project pins an older version, verify its exact signatures and repository/mapper configuration.

### Enabling repositories

Spring Boot can auto-configure reactive repositories when dependencies and configuration match. If explicit declaration is needed:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.repository.config
        .EnableReactiveCassandraRepositories;

@Configuration
@EnableReactiveCassandraRepositories(
        basePackages = "example.booking.data")
public class ReactiveRepositoryConfiguration {
}
```

Do not arbitrarily enable duplicate configuration if Boot already scans packages; ensure packages and beans are registered properly. `@EnableReactiveCassandraRepositories` is specifically for reactive repositories, distinct from synchronous repository configuration.

## 4. Designing tables before writing Repositories

Suppose a product needs two read paths:

1. Find a booking by `booking_id`.
2. List bookings for **one tenant on one day** in chronological order.

A single table rarely serves two distinct read paths well when they require different partition keys. We design two tables:

```sql
CREATE TABLE IF NOT EXISTS bookings_by_id (
    booking_id uuid PRIMARY KEY,
    tenant_id uuid,
    status text,
    created_at timestamp,
    total_amount_cents bigint
);

CREATE TABLE IF NOT EXISTS bookings_by_tenant_day (
    tenant_id uuid,
    booking_day date,
    created_at timestamp,
    booking_id uuid,
    status text,
    total_amount_cents bigint,
    PRIMARY KEY (
        (tenant_id, booking_day),
        created_at,
        booking_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    booking_id ASC
);
```

| Table | Partition key | Clustering key | Matching query |
| --- | --- | --- | --- |
| `bookings_by_id` | `booking_id` | None | `WHERE booking_id = ?` |
| `bookings_by_tenant_day` | `(tenant_id, booking_day)` | `(created_at, booking_id)` | `WHERE tenant_id = ? AND booking_day = ?`; can add valid time-range predicates |

**Two notes:**

- `status` is only a regular column in both tables. A `findByStatus(...)` method **does not automatically** get an efficient query path.
- The two tables are **two denormalized copies serving two query shapes**. Writing to one **does not automatically update** the other; you need a write workflow, event/outbox, or reconciliation mechanism.

In this example, `booking_id` is a `uuid`. Clustering by `created_at` orders chronologically, while `booking_id` breaks ties for bookings created at the same timestamp. Do not infer chronological order from random UUIDs.

## 5. Entity for lookup by ID

```java
package example.booking.data;

import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("bookings_by_id")
public class BookingById {

    @PrimaryKey("booking_id")
    private UUID bookingId;

    @Column("tenant_id")
    private UUID tenantId;

    @Column("status")
    private String status;

    @Column("created_at")
    private Instant createdAt;

    @Column("total_amount_cents")
    private Long totalAmountCents;

    public BookingById() {
    }

    public UUID getBookingId() { return bookingId; }
    public void setBookingId(UUID value) { bookingId = value; }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }

    public Long getTotalAmountCents() { return totalAmountCents; }
    public void setTotalAmountCents(Long value) {
        totalAmountCents = value;
    }
}
```

`@Table` specifies the table; `@PrimaryKey` identifies the key; `@Column` maps explicit column names. For `timestamp`, we use `Instant`; for `bigint`, we use `Long`.

**Do not add a field missing from the schema and expect Spring Data to add the column automatically.** Cassandra requires existing tables/columns with compatible types; reactive mapping obeys the same schema rules as synchronous repositories.

## 6. ReactiveCassandraRepository for CRUD

A minimal interface already provides many CRUD methods:

```java
package example.booking.data;

import java.util.UUID;
import org.springframework.data.cassandra.repository
        .ReactiveCassandraRepository;

public interface BookingByIdRepository
        extends ReactiveCassandraRepository<BookingById, UUID> {
}
```

Representative methods:

| Method | Result type | Meaning |
| --- | --- | --- |
| `save(entity)` | `Mono<BookingById>` | Writes entity per Spring Data contract |
| `saveAll(entities)` | `Flux<BookingById>` | Writes multiple entities; **does not form a multi-partition transaction** |
| `findById(id)` | `Mono<BookingById>` | Returns at most one entity |
| `existsById(id)` | `Mono<Boolean>` | Checks whether the row exists |
| `findAllById(ids)` | `Flux<BookingById>` | Reads the specified IDs |
| `findAll()` | `Flux<BookingById>` | Can be very dangerous on large tables |
| `count()` | `Mono<Long>` | Counts rows per API; can be very costly |
| `deleteById(id)` | `Mono<Void>` | Deletes by key |
| `delete(entity)` | `Mono<Void>` | Deletes entity per contract |

**Version note:** exact method names and overloads can vary across Spring Data release trains. These signatures represent the common API group; verify compilation and integration tests on your actual version.

### Why avoid overusing findAll and count?

A backpressure-capable `Flux` **does not make a full table scan cheap**. Cassandra is designed for efficient lookups when the partition key is known. Using `findAll()` to scan millions of bookings or calling `count()` repeatedly for dashboards drives up CPU, I/O, network traffic, and cluster-wide load. For analytics screens, consider dedicated summary tables shaped for the query rather than scanning.

## 7. Creating records: save is an upsert, not conditional INSERT

Example entity creation:

```java
BookingById booking = new BookingById();
booking.setBookingId(bookingId);
booking.setTenantId(tenantId);
booking.setStatus("PENDING");
booking.setCreatedAt(Instant.now());
booking.setTotalAmountCents(175_000L);

Mono<BookingById> saved = repository.save(booking);
```

In Cassandra, standard writes follow **upsert** semantics: an existing primary key can be overwritten rather than raising a uniqueness error. Consequently, `repository.save(...)` **does not by itself guarantee** that "each booking ID is created only once."

If the requirement is **create only if absent**, use `INSERT ... IF NOT EXISTS`/LWT, framework-supported `@Version` where appropriate, or another conditional gateway. And **always inspect the applied/conflict outcome**; reactive return types alone provide no CAS guarantee.

### saveAll is not a SQL transaction

```java
Flux<BookingById> savedMany =
        repository.saveAll(bookings);
```

This code does not guarantee that if the third entity fails, previously saved entities are rolled back. Do not treat `Flux<BookingById>` as a multi-partition ACID batch transaction. When multiple projections and side effects are involved, use idempotency, retries/reconciliation, and proper workflows.

## 8. Reading records: Mono.empty means not found

```java
Mono<BookingById> found =
        repository.findById(bookingId);
```

If a row exists, the `Mono` emits one `BookingById` and completes; if not, it **completes empty**. You can convert empty into a business error:

```java
public Mono<BookingById> requireBooking(UUID id) {
    return repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new BookingNotFoundException(id)));
}
```

This example assumes `BookingNotFoundException` is an application-defined business exception. Never apply `onErrorResume(error -> Mono.empty())` to all exceptions: when Cassandra times out, you **must not** report "booking not found."

### existsById is not a transactional lock

```java
Mono<Boolean> exists = repository.existsById(bookingId);
```

If code checks `existsById` and then calls `save`, there is a **race window** between the two operations:

```text
Client A -> existsById(X) = false
Client B -> existsById(X) = false
Client A -> save(X)
Client B -> save(X)
```

To enforce unique creation or version checks, use atomic conditions in Cassandra; never combine two reactive methods to fake a transaction.

## 9. Deleting records: Mono<Void> does not confirm side effects

```java
Mono<Void> deleted = repository.deleteById(bookingId);
```

`Mono<Void>` signals completion once the operation is acknowledged per the access layer's contract. It does not emit the deleted entity. To sequence follow-up work:

```java
Mono<Void> removeAndLog(UUID id) {
    return repository.deleteById(id)
            .then(auditService.recordDeletedAsync(id));
}
```

These are **two sequential operations**, not an atomic Cassandra + audit transaction. If the delete succeeds and the audit fails, the delete **does not roll back**. Audits and outboxes require their own idempotency and recovery strategies.

### Should you delete assuming a row existed?

Cassandra has its own delete and tombstone semantics. `deleteById` completing does not prove a row existed and was deleted for the first time. If business rules require "delete only if version/owner still matches," use an appropriate conditional delete/LWT rather than inferring it from `Mono<Void>`.

## 10. Cold Publishers: calling a method does not execute the query

In Reactor, many Publishers returned by Reactive Repositories are **cold**: execution starts only when a subscriber arrives.

```java
Mono<BookingById> pipeline =
        repository.findById(bookingId);

// Without a subscriber, never assume the query has run.
```

In WebFlux, the framework subscribes to the `Mono`/`Flux` returned by the controller. In tests, `StepVerifier` subscribes. If you manually call `subscribe` twice on a cold pipeline, it will normally **execute the access path twice**:

```java
Mono<BookingById> lookup = repository.findById(bookingId);

lookup.subscribe(this::useForMetrics);
lookup.subscribe(this::useForResponse);
```

This can trigger **two SELECTs**. For reads, that may just be extra overhead; for non-idempotent writes, it can be far more dangerous. If you truly need to share a result over a short scope, consider `cache`/`share` per contract while accounting for **stale data, memory, and lifecycles**.

**Service-layer rule:** return the Publisher to the caller instead of subscribing yourself and returning an immediate default value.

## 11. Using reactive pipelines in a service with tenant checks

The `bookings_by_id` table has `booking_id` as its partition key, while `tenant_id` is a regular column. Once looked up by booking ID, verify the caller is authorized for that tenant:

```java
import java.util.UUID;
import reactor.core.publisher.Mono;

public final class BookingLookupService {
    private final BookingByIdRepository repository;

    public BookingLookupService(BookingByIdRepository repository) {
        this.repository = repository;
    }

    public Mono<BookingById> findForTenant(
            UUID bookingId, UUID authenticatedTenantId) {

        return repository.findById(bookingId)
                .switchIfEmpty(Mono.error(
                        new BookingNotFoundException(bookingId)))
                .flatMap(booking -> {
                    if (!authenticatedTenantId.equals(
                            booking.getTenantId())) {
                        return Mono.error(
                            new BookingAccessDeniedException(bookingId));
                    }
                    return Mono.just(booking);
                });
    }
}
```

The exception classes shown are application-defined. Never return another tenant's data just because a caller guessed a `booking_id`. When queries routinely filter by tenant, consider keying tables by tenant rather than relying solely on post-read checks.

### Why flatMap?

Here `flatMap` lets each branch return either `Mono<BookingById>` or `Mono.error(...)`. If you are only transforming `BookingById` into a DTO synchronously, `map` is simpler.

## 12. Composite keys for tenant/day queries

The `bookings_by_tenant_day` table uses a composite partition key and composite clustering key. Spring Data Cassandra maps this via `@PrimaryKeyClass` and `@PrimaryKeyColumn`:

```java
package example.booking.data;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping
        .PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping
        .PrimaryKeyColumn;
import org.springframework.data.cassandra.core.cql
        .PrimaryKeyType;

@PrimaryKeyClass
public class BookingByDayKey implements Serializable {

    @PrimaryKeyColumn(
            name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
            name = "booking_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate bookingDay;

    @PrimaryKeyColumn(
            name = "created_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private Instant createdAt;

    @PrimaryKeyColumn(
            name = "booking_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED)
    private UUID bookingId;

    public BookingByDayKey() {
    }

    // Add constructors, getters, setters,
    // and equals/hashCode per key identity rules.
}
```

**Import note:** depending on the Spring Data Cassandra version, the `PrimaryKeyType` enum may reside in `org.springframework.data.cassandra.core.cql.PrimaryKeyType`; verify against your dependencies when compiling. Some older docs use a different package.

Entity:

```java
package example.booking.data;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("bookings_by_tenant_day")
public class BookingByDay {

    @PrimaryKey
    private BookingByDayKey key;

    @Column("status")
    private String status;

    @Column("total_amount_cents")
    private Long totalAmountCents;

    public BookingByDay() {
    }

    public BookingByDayKey getKey() { return key; }
    public void setKey(BookingByDayKey value) { key = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public Long getTotalAmountCents() { return totalAmountCents; }
    public void setTotalAmountCents(Long value) {
        totalAmountCents = value;
    }
}
```

These mapping examples omit the full key `equals/hashCode` and convenience constructors. In production, complete them as required by Spring Data and verify clustering order against the DDL. Never try to alter the table's clustering order merely by changing an entity annotation without checking the actual schema.

## 13. Reactive Repository on a composite key

```java
package example.booking.data;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import reactor.core.publisher.Flux;
import org.springframework.data.cassandra.repository
        .ReactiveCassandraRepository;

public interface BookingByDayRepository
        extends ReactiveCassandraRepository<
                BookingByDay, BookingByDayKey> {

    Flux<BookingByDay> findByKey_TenantIdAndKey_BookingDay(
            UUID tenantId, LocalDate bookingDay);

    Flux<BookingByDay>
    findByKey_TenantIdAndKey_BookingDayAndKey_CreatedAtLessThan(
            UUID tenantId, LocalDate bookingDay, Instant before);
}
```

**Method name breakdown:**

- `key` is the composite primary key property on `BookingByDay`.
- `Key_TenantId` and `Key_BookingDay` traverse nested properties inside `key`; the underscore `_` clarifies property boundaries for the parser.
- The tenant and day parameters supply **all parts of the partition key**.
- `Key_CreatedAtLessThan` adds a range condition on the first clustering column, `created_at`.
- Because a single day can have many bookings, `Flux<BookingByDay>` is the right return type.

**Constraints:** derived query parsers and composite key mapping vary in detail across Spring Data versions. If a method fails to resolve cleanly or generates suboptimal CQL, use an explicit `@Query` and run startup/schema/integration tests. Never assume every keyword combination from Spring Data JPA works identically in Cassandra.

## 14. Derived queries do not fix the data model

Spring Data can parse a method name into query predicates, yet Cassandra still has to execute valid CQL.

Dangerous example on `bookings_by_id`:

```java
// Not a good query just because Spring can parse the method name:
Flux<BookingById> findByStatus(String status);
```

`status` is not part of `bookings_by_id`'s primary key. Without an index or supported access path, CQL like `WHERE status = ?` can be rejected by Cassandra or force an inefficient scan/filter.

| Method name | Target table | Assessment |
| --- | --- | --- |
| `findById(bookingId)` | `bookings_by_id` | Point lookup by partition key |
| `findByKey_TenantIdAndKey_BookingDay(...)` | `bookings_by_tenant_day` | Supplies full composite partition key |
| `findByKey_TenantIdAndKey_BookingDayAndKey_CreatedAtLessThan(...)` | `bookings_by_tenant_day` | Valid clustering range when supported |
| `findByStatus("CONFIRMED")` | `bookings_by_id` | Lacks a key-based access path |
| `findByTenantId(...)` | `bookings_by_id` | `tenant_id` is only a regular column in this table |
| `findByKey_BookingDay(...)` | `bookings_by_tenant_day` | Missing `tenant_id` from the partition key |

If the product genuinely needs "find all confirmed bookings for a tenant on a given day," consider a **dedicated table keyed by status** or an index such as SAI where appropriate for your Cassandra version and workload; do not lean on `ALLOW FILTERING`.

### Distinguishing derived queries from supported queries

A method name parsing at startup does not prove the query is **performant**. Conversely, an unparseable method will fail bean creation at startup. **Test both parsing and actual CQL execution against the real schema**.

## 15. @Query for declaring exact SELECT CQL

When a query needs explicit predicates or the derived method name grows unwieldy, use `@Query`:

```java
package example.booking.data;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import reactor.core.publisher.Flux;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.cassandra.repository
        .ReactiveCassandraRepository;

public interface BookingByDayQueries
        extends ReactiveCassandraRepository<
                BookingByDay, BookingByDayKey> {

    @Query("""
        SELECT *
        FROM bookings_by_tenant_day
        WHERE tenant_id = ?0
          AND booking_day = ?1
        """)
    Flux<BookingByDay> forTenantDay(
            UUID tenantId, LocalDate bookingDay);

    @Query("""
        SELECT *
        FROM bookings_by_tenant_day
        WHERE tenant_id = ?0
          AND booking_day = ?1
          AND created_at < ?2
        LIMIT 50
        """)
    Flux<BookingByDay> olderThan(
            UUID tenantId, LocalDate bookingDay, Instant before);
}
```

**`?0`, `?1`, `?2`** are Spring Data Cassandra positional parameter markers for repository query methods: they map to 0-based method parameter indexes. The framework binds the values safely; **never concatenate strings** from user input to build CQL.

### Why cap with LIMIT 50?

When a screen only needs recent bookings, `LIMIT` **in CQL** caps how many rows the query returns. Client-side `Flux.take(50)` stops consumption early, yet should not be treated as a general substitute for a **server-side query limit**. Cassandra paging may have already fetched rows or buffered a page before downstream cancels.

Because data is ordered `created_at DESC`, `created_at < before` fetches rows older than a cutoff. When rows share the same timestamp, a cursor containing only `created_at` can skip or duplicate records; see the paging section for tie-breaking.

## 16. @Query and safe parameter binding

A sound custom CQL query should:

1. Keep **table/column names and query structure static**.
2. Bind user-supplied values via parameter markers.
3. Filter only on columns supported by the schema or indexes.
4. Never interpolate dynamic table or column names from arbitrary input.
5. Never tack on `ALLOW FILTERING` just "to make it run."
6. Never assume a write becomes conditional merely because the method returns `Mono<Boolean>`.

Example:

```java
@Query("""
    SELECT *
    FROM bookings_by_tenant_day
    WHERE tenant_id = ?0
      AND booking_day = ?1
      AND created_at >= ?2
      AND created_at < ?3
    """)
Flux<BookingByDay> betweenCreatedAt(
        UUID tenantId,
        LocalDate bookingDay,
        Instant fromInclusive,
        Instant untilExclusive);
```

In Cassandra, range predicates on the first clustering column must align with key ordering and the CQL rules of your running version. That is `@Query`'s strength: you can read and review the **actual CQL** directly.

### Does @Query turn the result into Flux?

`@Query` specifies the **statement**; reactive return types are handled by the Repository signature and abstraction. If a `SELECT` returns multiple rows while the method declares `Mono<T>`, behavior depends on the framework's mapping/cardinality contract. Choose `Flux<T>` for multi-row queries and `Mono<T>` for 0–1 row point lookups.

## 17. @Query for point lookups

Example when you want explicit column selection:

```java
import java.util.UUID;
import reactor.core.publisher.Mono;
import org.springframework.data.cassandra.repository.Query;

@Query("""
    SELECT booking_id, tenant_id, status,
           created_at, total_amount_cents
    FROM bookings_by_id
    WHERE booking_id = ?0
    """)
Mono<BookingById> findDetailedById(UUID bookingId);
```

This is a full projection covering all fields of `BookingById`. If you only `SELECT` a subset of columns and map into the full entity, unselected fields will be null/default; **never save a partially loaded entity back** without understanding how the framework handles omitted fields.

To optimize payloads, use **interface/DTO projections** supported by your Spring Data Cassandra version, or `ReactiveCassandraTemplate`/`RowMapper`/CQL driver to control the column list. Measure actual bytes and CPU instead of assuming every projection trims the `SELECT`.

## 18. Derived queries by method name: naming rules

Familiar Spring Data keywords:

| Naming pattern | Intent | Cassandra caveat |
| --- | --- | --- |
| `findBy...` | Find one or more records by property | Properties must map cleanly and form a valid query |
| `findFirstBy...` / `findTopBy...` | Limit results | Verify generated CQL and ordering |
| `...LessThan` | Less-than comparison | Typically fits valid clustering ranges |
| `...GreaterThanEqual` | Greater-than-or-equal comparison | Must match column type and partition key |
| `...And...` | Combine predicates | Does not waive the full partition key requirement |
| `...OrderBy...` | Request sorting | Cassandra only supports `ORDER BY` within clustering/partition constraints |

**Not every keyword from Spring Data Commons/JPA is accepted by the Cassandra module or produces efficient CQL**. Avoid assuming `findByNameContaining` or `findByStatusIgnoreCase` magically gives Cassandra full-text search. Such capabilities depend on indexes/search layers and version support.

### Prefer short, clear, testable names

Derived queries excel for simple key-based lookups. When a method name grows too long to easily audit partitioning rules, switch to `@Query` so every CQL condition is explicit.

## 19. Reactive queries must still respect clustering order

On `bookings_by_tenant_day`:

```sql
PRIMARY KEY ((tenant_id, booking_day), created_at, booking_id)
```

Reasonable query:

```sql
SELECT *
FROM bookings_by_tenant_day
WHERE tenant_id = ?
  AND booking_day = ?
  AND created_at < ?
LIMIT 50;
```

Suspect query:

```sql
SELECT *
FROM bookings_by_tenant_day
WHERE tenant_id = ?
  AND booking_day = ?
  AND status = 'CONFIRMED';
```

`status` is neither a clustering column nor indexed in this schema, so filtering directly by `status` lacks a guaranteed access path. Even though Java declares `Flux<BookingByDay>`, Cassandra will reject it or perform heavy scanning/filtering if forced.

### Avoid querying wide partitions

If a single tenant/day accumulates millions of bookings, an oversized partition hurts latency and memory. Consider **hourly buckets**, sharding strategies, or modeling tables for real query patterns, and ensure readers never materialize the entire `Flux` into a giant list.

## 20. Mono.map and Flux.map: transforming entities to DTOs

At the API layer, you do not need to return raw entities:

```java
public record BookingSummary(
        UUID bookingId, String status, Instant createdAt) {
}

Mono<BookingSummary> summary = repository.findById(bookingId)
    .map(booking -> new BookingSummary(
            booking.getBookingId(),
            booking.getStatus(),
            booking.getCreatedAt()));
```

`map` performs a **synchronous transformation** from one item to another. With `Flux`:

```java
Flux<String> statuses = dayRepository
    .findByKey_TenantIdAndKey_BookingDay(tenantId, day)
    .map(BookingByDay::getStatus);
```

**Do not confuse:** mapping an entity to a DTO **after reading** does not prove Cassandra only sent the DTO's columns. To reduce network payload, `SELECT` only needed columns using appropriate projections or mappings.

## 21. flatMap and concatMap: chaining additional async steps

Suppose you need to read a booking and then call another reactive service:

```java
Mono<BookingWithPayment> result =
    repository.findById(bookingId)
        .switchIfEmpty(Mono.error(
                new BookingNotFoundException(bookingId)))
        .flatMap(booking ->
            paymentGateway.findByBookingId(booking.getBookingId())
                .map(payment -> new BookingWithPayment(
                        booking, payment)));
```

`BookingWithPayment` and `paymentGateway` are illustrative application types. `flatMap` takes an item and returns another Publisher; it **never blocks** with `block()`.

For multi-element `Flux` streams, choose carefully:

| Operator | Characteristics | When to use |
| --- | --- | --- |
| `map` | Synchronous per-item transformation | Lightweight DTO mapping |
| `flatMap` | Merges inner Publishers; may **interleave** outputs | Independent queries needing throughput |
| `flatMap(fn, concurrency)` | Caps maximum active inner Publishers | Fan-out needing bounded concurrency |
| `concatMap` | Processes inner Publishers strictly sequentially | Preserving order / avoiding concurrency |
| `flatMapSequential` | Allows concurrency while buffering output to match source order | When output order matters |

**Never use unbounded `flatMap` casually** on a `Flux` of tens of thousands of bookings that issues an extra CQL/HTTP call per item.

## 22. Limiting fan-out to protect Cassandra

Suppose each booking requires an extra lookup by ID:

```java
Flux<BookingDetails> details = dayRepository
    .findByKey_TenantIdAndKey_BookingDay(tenantId, day)
    .take(100)
    .flatMap(
        booking -> detailsGateway.findById(
                booking.getKey().getBookingId()),
        8
    );
```

This assumes `BookingByDayKey` exposes `getBookingId()`. The snippet uses `take(100)` to limit how many upstream items the service consumes and `flatMap(..., 8)` to cap **8 concurrent inner tasks** instead of launching 100 queries at once.

**Caveats:**

- `take(100)` is a **Reactor-level** limit, not equivalent in all cases to CQL `LIMIT 100`.
- Cassandra may already have loaded a large page before downstream stops.
- For critical screens and APIs, pair **query-level `LIMIT`/page size/cursors** with an explicit fan-out limit.
- `8` is an illustrative number; benchmark against RF, payload size, QPS, and SLOs.

## 23. @Query and LIMIT, paging, and cursors

A `Flux` can pull rows across multiple internal driver pages. Do not equate the two:

```text
Repository Flux<T>
    = a result stream potentially backed by driver paging
    ≠ HTTP pagination with a stable cursor per business contract
```

**For large lists**, an API typically must define:

1. Maximum items per page.
2. Appropriate keyset predicates or paging state.
3. Supported clustering order.
4. Cursor encoding between requests, expiration, and validation.
5. Tolerance for data changing mid-scroll—never assume an immutable snapshot.

Cassandra paging state is **opaque** and bound to the query, bindings, and driver/server context; never expose raw paging state directly on a public API unprotected. For a table clustered by `created_at` and `booking_id`, a cursor using **both components** avoids skipped or duplicated items better than a timestamp-only cursor, provided the CQL keyset condition obeys Cassandra's syntax and constraints.

### Why isn't Flux.take REST pagination?

`take(20)` ends the **current subscription** after 20 items; it yields no position marker to resume on the next HTTP request. Next-page navigation requires an explicit query and cursor design.

## 24. Backpressure: benefits and limits

Reactive Streams lets downstream throttle how many items it requests from a Publisher. However:

- The Cassandra driver fetches data in **pages**, not one dedicated network round trip per item.
- Downstream demand can influence fetching the next page, yet an already-fetched page still consumes memory and network bandwidth.
- `Flux` does not make an oversized partition, a missing-partition-key query, or a hot key cheap.
- A pipeline with `collectList()` buffers **every item** in RAM if unbounded.
- Cancelling a subscription does not guarantee that in-flight requests already sent to the cluster abort cleanly.

Example preventing unbounded materialization:

```java
Mono<List<BookingByDay>> firstTwenty =
    dayRepository.findByKey_TenantIdAndKey_BookingDay(tenantId, day)
        .take(20)
        .collectList();
```

This is only appropriate if the business intent truly is at most 20 items. In production APIs, combine **query `LIMIT`/cursors** to avoid fetching unnecessary rows.

## 25. Reactive streams must not call block() on the request path

WebFlux anti-pattern:

```java
public BookingById findBlocking(UUID id) {
    return repository.findById(id).block();
}
```

`block()` forces the current thread to wait until the Publisher completes. Called on the **Netty event loop** or any non-blocking scheduler, it can cause thread starvation, latency spikes, or Reactor errors.

Better approach:

```java
public Mono<BookingById> findReactive(UUID id) {
    return repository.findById(id);
}
```

### Is block ever acceptable?

In console utilities or integration tests running **outside the reactive request path**, `block()` is sometimes used at the edge to await results. Inside reactive services and controllers, **returning `Mono`/`Flux` and composing with operators** is the right design.

**Never turn a blocking JDBC call into "reactive" via `Mono.just(blockingCall())`.** The blocking call executes eagerly when constructing the `Mono`. If integrating a legacy blocking API is unavoidable, use deferred execution on an appropriately configured scheduler, recognizing the underlying I/O remains blocking.

## 26. Error signals: not found, conflict, timeout

A CRUD API usually has at least three distinct states:

| Scenario | Reactive signal | Meaning |
| --- | --- | --- |
| Read succeeds with row | `onNext(entity)` then `onComplete` | Found |
| Read succeeds with no row | `onComplete` with no items | Not found |
| Cassandra failure/timeout | `onError(error)` | Outcome unknown / unconfirmed |
| LWT returns `[applied] = false` | Domain conflict result/value | Not a timeout |
| Mapping failure | `onError(mappingError)` | Not necessarily Cassandra unavailable |

Anti-pattern:

```java
return repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

This makes timeouts, permission errors, invalid CQL, and mapping bugs **all look identical**: "booking not found." That is especially dangerous if an API issues refunds, cancels bookings, or overwrites state based on "not found."

### Map errors only after classification

```java
return repository.findById(id)
    .onErrorMap(
        org.springframework.dao.DataAccessException.class,
        cause -> new BookingStorageException(
                "Cannot read booking", cause));
```

`BookingStorageException` is an application-defined exception. If retrying, check specifically for **transient errors** from the driver/Spring Data; never retry every `DataAccessException` (schema/config errors will not self-heal).

## 27. Reactor retries are not always safe for writes

`retryWhen` **re-subscribes** to upstream, which with cold Publishers **re-sends CQL**.

Example **strictly for idempotent reads**:

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<BookingById> retriedRead = repository.findById(bookingId)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientReadFailure));
```

Here `isTransientReadFailure` is an application-defined predicate returning true only for errors genuinely worth retrying. `2` is an example retry count, not a universal recommendation.

**Do not copy that retry blindly to every write:**

- `save` is usually an upsert, yet retry semantics still interact with timestamps, generated IDs, and side effects.
- `INSERT IF NOT EXISTS` after a first attempt actually applied will return not-applied on retry.
- Counter increments are **not idempotent**; retrying can double-count.
- A timed-out write **may already have been applied**.
- Retrying a multi-step pipeline differs from retrying a single query.

When multiple writes exist, enforce **idempotency keys, outcome classification, reconciliation**, and per-step retry rules.

## 28. Timeouts and cancellation do not mean rollback

Reactor provides:

```java
Mono<BookingById> bounded = repository.findById(id)
    .timeout(Duration.ofSeconds(2));
```

This is an application-layer pipeline timeout. It does not prove Cassandra stopped executing CQL on the server. For writes:

```text
Service sends CQL write
    -> Cassandra may have applied it
    -> Reactor times out / caller cancels
    -> Service is uncertain of the final outcome
```

Consequences:

1. Never treat a write timeout as "definitely not written."
2. Never blindly retry the same intent under a new ID.
3. With LWT, distinguish `[applied] = false` from **no response received**.
4. When a UI subscriber disconnects, avoid eagerly fetching extra unnecessary pages.
5. Record request correlation/idempotency keys so reconciliation is possible.

**Reactive cancellation** is a pipeline signal. It is not equivalent to an RDBMS transaction rollback.

## 29. @Version and optimistic locking in reactive repositories

Spring Data Cassandra supports optimistic locking via `@Version` in compatible versions. Example entity field:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;

@Version
@Column("business_version")
private Long businessVersion;
```

When declared properly on an entity mapped to a schema containing a `business_version bigint` column, and supported by the framework, updates carrying a stale version fail with an **optimistic-locking error** instead of silently overwriting data.

In a reactive pipeline:

```java
Mono<BookingById> updated = repository.save(changedBooking)
    .onErrorMap(
        org.springframework.dao.OptimisticLockingFailureException.class,
        cause -> new BookingVersionConflictException(cause));
```

`BookingVersionConflictException` is an illustrative domain exception. **Never add `@Version` to an entity without adding the corresponding column to the table.** And never treat `@Version` as a multi-table transaction: it guards versions on framework-managed operations, without updating other projections.

### Naming alone is not enough

A field merely named `businessVersion` is not automatically used by Cassandra as a version check. You must apply `@Version` per the framework contract or write explicit `IF business_version = ?`/LWT. Every write path touching the same invariant must follow the same policy.

## 30. @Query for mutations: do not infer behavior from Mono<Boolean>

A `@Query` method containing `UPDATE`/`DELETE` cannot be judged solely by its return type:

```java
// Do not treat this signature as proof the framework will
// read [applied] or turn UPDATE into CAS automatically.
// @Query("UPDATE ... WHERE ...")
// Mono<Boolean> updateSomething(...);
```

For mutating queries, Spring Data Cassandra versions may require **`@Modifying`**, specific return types, or dedicated APIs. Exact behavior must be checked against your Spring Data version. **Never declare `Mono<Boolean>` and assume the boolean always reflects LWT's `[applied]` column**.

When you need explicit conditions, `[applied]`/current field results, serial consistency, and timeout classification:

- Consider **`ReactiveCassandraTemplate`** with the appropriate operations API.
- Or use **Java Driver `CqlSession.executeAsync(...)`** in a custom gateway, adapting `CompletionStage` to a Publisher.
- Write integration tests verifying return values for applied, not-applied, and timeout scenarios.

**CQL defines the semantics**; Reactor merely transports the signals.

## 31. When to use ReactiveCassandraTemplate instead of Repository?

Reactive Repositories suit CRUD and stable query methods. `ReactiveCassandraTemplate` or `ReactiveCassandraOperations` helps when:

1. Query conditions are built dynamically with `Query`/`Criteria` in a controlled manner.
2. Specific operations are awkward to express via derived methods.
3. Explicit control over mapping or target entity class is needed.
4. Many framework-supported query variations exist without wanting an explosion of `@Query` methods.

Example reading a booking:

```java
import java.util.UUID;
import reactor.core.publisher.Mono;
import org.springframework.data.cassandra.core
        .ReactiveCassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public final class BookingQueryGateway {
    private final ReactiveCassandraOperations operations;

    public BookingQueryGateway(ReactiveCassandraOperations operations) {
        this.operations = operations;
    }

    public Mono<BookingById> find(UUID id) {
        Query query = Query.query(
                Criteria.where("booking_id").is(id));
        return operations.selectOne(query, BookingById.class);
    }
}
```

This snippet has CQL semantics equivalent to a primary-key point lookup. It does not make filtering on a regular column efficient if the schema lacks an access path.

**Avoid:** running synchronous `CassandraTemplate` inside `Mono.map(...)` on the event loop and calling it reactive; use `ReactiveCassandraOperations` directly or explicitly offload blocking when integrating legacy code.

## 32. Repositories and Reactive Template do not create multi-table transactions

Suppose you need to write:

- `bookings_by_id` for lookup by ID.
- `bookings_by_tenant_day` for tenant/day history.
- An event to a notification system.

Pipeline:

```java
return byIdRepository.save(byId)
    .then(dayRepository.save(byDay))
    .then(notificationService.publish(event));
```

**What happens:** each Publisher is subscribed sequentially via `then`; the next step runs only if the prior step completes successfully. **What does not happen:** Cassandra does not wrap all three into a multi-partition ACID transaction and roll everything back if step three fails.

When consistency guarantees are required:

1. Identify which table is the **source of truth**.
2. Establish a stable **event ID/idempotency key**.
3. Implement retries/reconciliation when projection tables lag or miss updates.
4. Use a state machine for multi-step or contended workflows.
5. Never slap on `@Transactional` assuming relational transaction semantics apply across Cassandra, HTTP, and message brokers.

In reactive Spring, transaction operators/managers only govern resources and semantics they natively support; they do not provide global rollback across Cassandra and external systems.

## 33. WebFlux controllers returning Mono/Flux

A REST controller returns a Publisher so Spring WebFlux subscribes and writes the HTTP response as data arrives.

```java
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/bookings")
public final class BookingController {
    private final BookingLookupService service;

    public BookingController(BookingLookupService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public Mono<BookingById> getById(
            @PathVariable UUID id) {
        UUID authenticatedTenantId = currentTenantFromSecurity();
        return service.findForTenant(id, authenticatedTenantId);
    }

    private UUID currentTenantFromSecurity() {
        // Illustrative only: implement via SecurityContext/reactive context.
        throw new UnsupportedOperationException(
                "Wire reactive security context");
    }
}
```

**The controller above intentionally leaves tenant extraction unimplemented**, as retrieving the principal depends on Spring Security and your auth setup. In production, never invoke a blocking lookup or trust an unverified query parameter for tenant ID. In WebFlux, security details are typically propagated and read via the **reactive security context** with type-safe APIs.

### Mapping errors to HTTP

Typically a `@RestControllerAdvice` or WebFlux error handler translates:

- Not found -> 404.
- Forbidden / tenant mismatch -> 403 or 404 per policy.
- Version conflict -> 409 or 412 when using ETag/If-Match.
- Cassandra unavailable/timeout -> 503 or retry/reconcile status per contract.

Never map every `onError` to HTTP 404.

## 34. Testing with StepVerifier

`StepVerifier` verifies `onNext`/`onComplete`/`onError` sequences without calling `block()` in assertions.

Example test with a mocked Repository:

```java
import static org.mockito.Mockito.when;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void findByIdReturnsBooking() {
    UUID id = UUID.randomUUID();
    BookingById booking = new BookingById();
    booking.setBookingId(id);
    booking.setStatus("PENDING");

    when(repository.findById(id))
            .thenReturn(Mono.just(booking));

    StepVerifier.create(repository.findById(id))
            .expectNextMatches(value ->
                    value.getBookingId().equals(id)
                    && "PENDING".equals(value.getStatus()))
            .verifyComplete();
}
```

This snippet assumes `repository` is an injected/initialized mock in the test. To test service logic (authorization, error mapping, transformations), construct the service with mocks and run `StepVerifier` on service methods rather than calling the mocked repository directly.

### Testing missing rows

```java
when(repository.findById(id))
        .thenReturn(Mono.empty());

StepVerifier.create(repository.findById(id))
        .verifyComplete();
```

### Testing errors

```java
when(repository.findById(id))
        .thenReturn(Mono.error(
                new IllegalStateException("Synthetic failure")));

StepVerifier.create(repository.findById(id))
        .expectError(IllegalStateException.class)
        .verify();
```

**Unit tests do not prove Cassandra queries are valid**. They only verify Reactor pipelines and domain logic at the mock layer.

## 35. Mandatory integration tests for derived queries and @Query

Against real Cassandra or a production-equivalent integration environment:

1. Create the schema from Section 4 in a test keyspace.
2. Insert data keyed by `booking_id` and tenant/day.
3. Verify `repository.findById(id)` returns the matching entity and an unknown ID completes empty.
4. Verify `save(...)`/`deleteById(...)` match expected semantics.
5. Verify composite key mapping `BookingByDayKey` and CQL fields.
6. Call `findByKey_TenantIdAndKey_BookingDay(...)`; confirm the parser builds valid CQL and Cassandra accepts it.
7. Call `findByKey_...CreatedAtLessThan(...)`; confirm clustering predicates work as expected.
8. Call `@Query forTenantDay` and `olderThan`; verify `?0/?1/?2` binding and `LIMIT`.
9. Test multi-row datasets, clustering order, and paging.
10. Test partition sizes, throughput, backpressure, and cancellation under realistic load.
11. Test timeouts and reconnect/unavailable replicas via fault injection **in test environments only**.
12. Ensure no query lacks a partition key or sneaks in `ALLOW FILTERING`.

**Never conclude "the query is safe" just because the method compiles.** CQL can still be rejected by Cassandra at runtime or perform disastrously against real data volumes.

## 36. Hands-on exercise A: booking CRUD by ID

**Step 1.** Create the `bookings_by_id` table.

**Step 2.** Create `BookingById` with `@Table`, `@PrimaryKey`, and `@Column` mappings as in Section 5.

**Step 3.** Declare `BookingByIdRepository extends ReactiveCassandraRepository<BookingById, UUID>`.

**Step 4.** Construct a new booking and run:

```java
Mono<BookingById> created = repository.save(booking);
```

**Step 5.** Use `StepVerifier` to verify one entity is emitted and the stream completes.

**Step 6.** Call `findById` with the matching ID and a different ID; verify `Mono<BookingById>` vs. empty.

**Step 7.** Exercise `existsById` and `deleteById`, and explain why `exists` + `save` is not CAS.

**Step 8.** Try upserting an entity with the same ID and a different status; observe the value change per standard write semantics. Never run this on real production data.

**Step 9.** Add tenant authorization to the service; never read another tenant's data solely by ID.

**Step 10.** Log **success, empty, and error** outcomes distinctly without collapsing them via `onErrorResume`.

## 37. Hands-on exercise B: derived queries and @Query

**Step 1.** Create `bookings_by_tenant_day` with the composite partition key.

**Step 2.** Create `BookingByDayKey`/`BookingByDay` and the repository as in Sections 12–13.

**Step 3.** Seed at least 30 test bookings for the same tenant/day with varied timestamps and booking IDs, plus data for other tenants/days.

**Step 4.** Call:

```java
Flux<BookingByDay> results =
    dayRepository.findByKey_TenantIdAndKey_BookingDay(
            tenantId, bookingDay);
```

Ensure only the target partition is returned without leaking other tenants/days.

**Step 5.** Call the derived range query with `CreatedAtLessThan`. Inspect mapping, ordering, and tie-breaking for identical timestamps.

**Step 6.** Write an `@Query` `SELECT` with the same conditions using `?0`/`?1`; compare results against the derived method.

**Step 7.** Write `@Query olderThan` with `LIMIT 50`; evaluate server-side limiting and throughput.

**Step 8.** Try a derived query filtering only on `status` or missing part of the partition key in the test keyspace; document the error/limitation instead of hiding it with `ALLOW FILTERING`.

**Step 9.** Design a dedicated table/query shape if the UI needs filtering by `status`.

**Step 10.** Explain why `Flux.take(20)` does not supply a REST cursor for the next page.

## 38. Hands-on exercise C: backpressure, errors, and retries

**Goal:** protect Cassandra from request bursts, distinguish empty from timeout, and avoid blind write retries.

1. Build a `dayRepository.findBy...` pipeline bounded by an appropriate query limit.
2. Enrich each item by calling another service by `bookingId` using `flatMap(..., 8)`; measure in-flight sub-requests.
3. Switch to `concatMap`; compare output order, throughput, and latency.
4. Use `StepVerifier` to test empty vs. error outcomes.
5. Add `timeout(Duration.ofSeconds(2))` to reads and handle errors by category.
6. Retry **only transient read errors**, capping attempts and adding backoff.
7. Do not apply the same retry policy to counter increments or multi-step write workflows.
8. Simulate a user cancelling the subscription; explain why you cannot claim a write was rolled back.
9. Measure p95/p99 latency, in-flight request count, heap usage, and rows/page.
10. Design an overload response when concurrency exceeds cluster capacity.

## 39. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `Flux` as an already-loaded list | Misunderstands when the query runs | Understand subscriptions and cold publishers |
| Calling `subscribe()` immediately in a service | Side effects detach from the returned pipeline | Return `Mono`/`Flux` to WebFlux/caller |
| Calling `block()` in a controller | Blocks the event loop, increases latency | Compose and return Publishers |
| Using `Mono.just(blockingDao.find())` | Blocking executes eagerly | Use a reactive API or offload properly |
| Using `findAll()` on large tables | Full scan / cluster load | Design tables around queries/partition keys |
| Writing `findByStatus` when `status` is a regular column | Query errors or expensive scans | Dedicated table or appropriate index |
| Concatenating user input into `@Query` | Injection risks / invalid queries | Bind `?0/?1` with static queries |
| Treating `Flux.take` as CQL `LIMIT`/cursor | Wasted fetch load, no next-page cursor | Server-side `LIMIT` and paging strategy |
| Using `collectList()` on unbounded `Flux` | Steep memory growth | Bound rows/pages/bytes |
| Unbounded `flatMap` fan-out | Too many concurrent CQL queries | Cap concurrency |
| Mapping all errors to `Mono.empty()` | Timeouts look like not-found | Classify `onError` properly |
| Retrying every `save`/write | Duplicate writes / repeated side effects | Idempotency and reconciliation |
| Using `existsById` then `save` for uniqueness | Race condition | LWT `IF NOT EXISTS` |
| Treating `saveAll` as a transaction | Partial success | Workflows, outbox, retries |
| Treating `@Version` as a plain numeric field | Lost optimistic locking | Follow framework mapping/version rules |
| Assuming `@Query UPDATE` with `Mono<Boolean>` is LWT | Wrong result semantics | Verify `@Modifying`/LWT contract |
| Skipping tenant ownership checks | Data exposure | Authorization and tenant-aware modeling |
| Skipping integration tests for derived queries | CQL fails against real Cassandra | Test against exact schema and version |

## 40. Self-check questions

**Question 1.** Why does `findById` return `Mono<T>` while a tenant/day query returns `Flux<T>`?

<details>
<summary>Hint</summary>

A point lookup by `booking_id` returns at most one row; querying a tenant/day partition can return many rows. `Mono` emits 0–1 items, while `Flux` emits 0–n items.
</details>

**Question 2.** Is `Mono.empty()` the same as `Mono.error(timeout)`?

<details>
<summary>Hint</summary>

No. Empty is a successful completion with no record; timeout is a failure. Conflating them causes the app to report "not found" during database outages.
</details>

**Question 3.** Does `ReactiveCassandraRepository.save` automatically enforce `INSERT IF NOT EXISTS`?

<details>
<summary>Hint</summary>

Never assume that. Standard Cassandra writes have upsert semantics; unique creation requires LWT or appropriate conditional mechanisms.
</details>

**Question 4.** Why can a derived method `findByStatus` fail to run efficiently?

<details>
<summary>Hint</summary>

Because `status` is a regular column outside the table's partition/clustering keys. Spring Data being able to parse the name does not create an index or access path.
</details>

**Question 5.** In `@Query`, what do `?0` and `?1` represent?

<details>
<summary>Hint</summary>

They are 0-based positional placeholders referencing method arguments in Spring Data Cassandra, safely binding values instead of concatenating CQL strings.
</details>

**Question 6.** Is `Flux.take(20)` identical to `SELECT ... LIMIT 20` and does it provide a next-page cursor?

<details>
<summary>Hint</summary>

No. `take` limits consumption on the Reactor side; CQL `LIMIT` caps rows on the database side; a next-page cursor requires its own design.
</details>

**Question 7.** How do `flatMap` and `concatMap` differ?

<details>
<summary>Hint</summary>

`flatMap` can run multiple inner Publishers concurrently and interleave results; `concatMap` chains Publishers sequentially. For fan-out, cap concurrency with `flatMap(fn, concurrency)`.
</details>

**Question 8.** What is wrong with a catch-all `onErrorResume(error -> Mono.empty())`?

<details>
<summary>Hint</summary>

It turns Cassandra failures, mapping bugs, and permission errors into "not found." Classify errors and return appropriate domain errors.
</details>

**Question 9.** Why aren't `saveAll` and `then(writeB)` transactions?

<details>
<summary>Hint</summary>

Reactor only orchestrates Publishers. Cassandra does not automatically roll back writes across partitions or tables if a later step fails.
</details>

**Question 10.** What issue can `retryWhen` cause for a counter increment?

<details>
<summary>Hint</summary>

Resubscription can re-send the increment, double-counting it. Counter updates are not idempotent, so they need dedicated retry/reconciliation policies.
</details>

**Question 11.** How does `@Query` help compared to a very long derived method name?

<details>
<summary>Hint</summary>

It displays the CQL directly, making it easy to review partition keys, clustering predicates, `LIMIT`, column lists, and parameter bindings. Still, it must obey Cassandra's schema.
</details>

**Question 12.** Do Reactive Repositories eliminate all Cassandra performance problems?

<details>
<summary>Hint</summary>

No. Async/non-blocking I/O cannot fix bad queries, hot partitions, full scans, tombstones, or excessive fan-out. Data modeling and performance bounds remain the application's responsibility.
</details>

## 41. Pre-deployment checklist

1. **Are tables designed per query shape?** Point lookups separated from tenant/day lists?
2. Is the full **partition key** present in every derived query/`@Query`?
3. Are clustering ranges and ordering valid for the Cassandra schema?
4. Is `Mono` used for 0–1 items and `Flux` for many items?
5. Are `Mono.just(null)` and swallowing timeouts into empty avoided?
6. Do reads use appropriate projections to avoid loading unnecessary columns?
7. Are `save`/`saveAll` understood as writes that do not form transactions?
8. Does unique creation use CAS/LWT where needed instead of exists-then-save?
9. Are `@Version`/optimistic locking aligned with the schema and dependency version?
10. Are `findAll()`/`count()` avoided on large tables?
11. Do `@Query` statements bind parameters instead of concatenating input strings?
12. Are query `LIMIT` and explicit paging/cursors defined for large lists?
13. Is Reactor `Flux` backpressure distinguished from server-side CQL paging?
14. Are rows/bytes/pages and `flatMap` concurrency bounded?
15. Are `block()` and manual `subscribe()` kept out of services/WebFlux?
16. Are retries restricted to safe errors without re-sending non-idempotent writes?
17. Are timeouts and cancellations handled with awareness that **rollback is not guaranteed**?
18. Is tenant authorization enforced throughout the pipeline?
19. Are Spring reactive Repository, converter, Java Driver, and schema versions compatible?
20. Do both `StepVerifier` tests **and** real integration tests cover CRUD, derived queries, and `@Query`?
21. Are metrics in place for p95/p99, slow queries, retry rate, in-flight requests, row counts, and hot keys?
22. Is recovery/reconciliation in place for denormalized data across tables?

## 42. Key takeaways

- **ReactiveCassandraRepository** provides CRUD and query methods returning `Mono`/`Flux`; callers receive a **Publisher**, not synchronous results.
- **`Mono<T>` emits at most one item**, while `Flux<T>` can emit many. `Mono.empty()` means no result, **distinct** from timeouts or errors.
- **`save` generally has Cassandra upsert semantics**; unique creation and optimistic locking require explicit conditions/versions rather than being inferred from reactive types.
- **Derived queries only generate queries**; they do not create partition keys or indexes. Query-driven table design remains essential.
- **`@Query` uses explicit CQL and positional bindings `?0`/`?1`**, ideal for complex queries or ones needing clear review.
- **Reactive does not eliminate paging/scan costs**. `Flux.take` is neither a CQL `LIMIT` nor a REST cursor.
- **`map` transforms values**, `flatMap` chains Publishers and requires concurrency caps, and `concatMap` preserves order at the expense of throughput.
- **Never block in WebFlux**, never manually subscribe in services, and never trigger unbounded fan-out; backpressure must pair with query and in-flight limits.
- **Retries, timeouts, and cancellation do not turn writes into transactions**; enforce idempotency and handle unknown outcomes explicitly.
- **Repositories, `ReactiveCassandraTemplate`, and Java Driver** are API layers. Correctness depends on schema, consistency, Cassandra constraints, and business invariants.

### References

- [Spring Data Cassandra – Reactive Cassandra](https://docs.spring.io/spring-data/cassandra/reference/cassandra/reactive-cassandra.html)
- [Spring Data Cassandra – Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra – Cassandra Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories.html)
- [Spring Data Cassandra – Entity Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data Cassandra – Cassandra Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Commons – Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Project Reactor – Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Project Reactor – StepVerifier Testing](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Apache Cassandra – Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra Java Driver – Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
