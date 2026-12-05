# CompletableFuture in Entity Mapping Operations

When an application reads hundreds of bookings from Apache Cassandra, developers often start by calling a Repository or `CassandraTemplate` synchronously: send the query, wait for the result, map rows into entities, and return the response. In a system with high concurrency, **blocking a thread while waiting for the network** can consume substantial resources. Java provides `CompletionStage` and `CompletableFuture` to represent **a result available in the future** and chain processing steps without forcing the calling thread to block.

However, there is a crucial distinction:

- **Asynchronous CQL execution**: the driver layer actually uses a non-blocking API, such as `CqlSession.executeAsync(...)`.
- **Asynchronous entity mapping**: once a `Row` arrives, code converts data into an entity/DTO inside a callback; this mapping step still **consumes CPU and runs on a concrete thread**.
- **Wrapping a synchronous call in CompletableFuture**: can offload waiting to a thread pool, but **does not turn synchronous I/O into non-blocking I/O**.

This lesson belongs to the **Asynchronous Access** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module focuses on accessing Apache Cassandra via entity mapping, Repositories, `CassandraTemplate`, and CQL; query-driven table design, partition keys, consistency, paging, and performance to work properly with distributed systems. We will use **Java Driver 4.x**, Spring Data Cassandra's mapping tools, and the `CompletableFuture` API to build asynchronous read/write paths while defining thread boundaries, timeouts, backpressure, and error handling.

**After this lesson, you will be able to:**

1. Distinguish `CompletionStage<T>`, `CompletableFuture<T>`, and Cassandra Java Driver's `AsyncResultSet`.
2. Read rows via `executeAsync`, mapping `Row` into an **entity** using `CassandraConverter` or into a **DTO** using explicit mapping code.
3. Write asynchronous entity persistence operations via prepared statements without calling `get()`/`join()` on the request path.
4. Combine `thenApply`, `thenCompose`, `exceptionally`, `handle`, and `whenComplete` for their intended purposes.
5. Traverse paged data using `currentPage()`, `hasMorePages()`, and `fetchNextPage()`.
6. Understand when to use `thenApplyAsync(..., Executor)` to avoid tying up driver I/O threads.
7. Implement sensible limits on concurrent requests, timeouts, cancellation, consistency, and idempotency.
8. Know when to choose Reactive Spring Data Cassandra over manually creating many `CompletableFuture` instances.

## 1. Where Do Synchronous and Asynchronous Differ?

With the synchronous method:

```java
Row row = session.execute(statement).one();
BookingSummary summary = row == null ? null : mapSummary(row);
return summary;
```

The thread calling `execute` must wait for the I/O operation to complete before receiving the `ResultSet`. When a Cassandra query takes tens of milliseconds, most of that time may be **waiting on the network/coordinator/replicas**.

With the asynchronous API:

```java
CompletionStage<AsyncResultSet> stage =
        session.executeAsync(statement);

CompletionStage<BookingSummary> mapped =
        stage.thenApply(result -> {
            java.util.Iterator<Row> rows =
                    result.currentPage().iterator();
            return rows.hasNext() ? mapSummary(rows.next()) : null;
        });
```

The method can **return the stage immediately**, and mapping runs when the result is ready. The calling thread does not have to wait synchronously for rows.

### Processing Diagram

```mermaid
sequenceDiagram
    participant H as HTTP/Service thread
    participant D as Cassandra Driver
    participant C as Cassandra Cluster
    participant M as Mapping callback
    H->>D: executeAsync(boundStatement)
    D->>C: Send CQL
    D-->>H: CompletionStage<AsyncResultSet> immediately
    Note over H: Can serve other work
    C-->>D: Response
    D->>M: Complete stage/callback
    M-->>H: Entity/DTO future completes
```

The diagram illustrates asynchronous flow **at the application layer**, without guaranteeing which thread executes a callback. `CompletableFuture` does not automatically turn other CPU/DB work inside a callback into non-blocking operations.

## 2. Three Core Types

| Type | Library | Role |
| --- | --- | --- |
| `CompletionStage<T>` | Java `java.util.concurrent` | Interface for composing a pipeline when result `T` completes |
| `CompletableFuture<T>` | Java `java.util.concurrent` | Implementation of `CompletionStage`, supporting active completion and additional utilities |
| `AsyncResultSet` | Cassandra Java Driver 4.x | Asynchronous query result, containing **the current page** and capability to fetch the next page |
| `Row` | Java Driver | A CQL row with column definitions and typed getters |
| `CassandraConverter` | Spring Data Cassandra | Mapping between CQL rows and application objects based on entity metadata |

Typical API usage:

```java
CompletionStage<AsyncResultSet> stage =
        session.executeAsync(boundStatement);

CompletableFuture<AsyncResultSet> future =
        stage.toCompletableFuture();
```

**Key point:** `executeAsync` returns `CompletionStage`, not always declaring `CompletableFuture` directly in the driver signature. You can **keep `CompletionStage` inside the DAO layer** to restrict arbitrary completion, or convert to `CompletableFuture` when the application API requires it.

### A Future Does Not Mean the Query Has Finished

`CompletableFuture<BookingRecord>` is **a promise of a result or an exception**. Creating that object does not prove the CQL statement has returned, nor does it automatically perform validation/authorization or guarantee consistency.

## 3. Cassandra Table and Entity Used Throughout

To focus on async mechanics and mapping, we pick a lookup table for **a booking by ID**:

```sql
CREATE TABLE IF NOT EXISTS bookings_by_id (
    booking_id uuid PRIMARY KEY,
    tenant_id uuid,
    status text,
    created_at timestamp,
    total_amount_cents bigint
);
```

| Column | Purpose |
| --- | --- |
| `booking_id` | Partition key; point lookup by booking ID |
| `tenant_id` | Tenant owning the booking; requires authorization check |
| `status` | Business status |
| `created_at` | Booking creation timestamp |
| `total_amount_cents` | Monetary amount in minor units to avoid floating-point rounding errors |

Query for a single booking:

```sql
SELECT booking_id, tenant_id, status,
       created_at, total_amount_cents
FROM bookings_by_id
WHERE booking_id = ?;
```

**Multi-tenant note:** this table locates rows by `booking_id`, while `tenant_id` is a **regular column**. You cannot casually add `AND tenant_id = ?` as if tenant were part of the partition key; you must **verify tenant ownership after reading** or design a table whose partition key includes tenant if that is a security/primary query requirement. Async mapping does not replace authorization.

### Spring Data Cassandra Entity

```java
package example.booking.data;

import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("bookings_by_id")
public class BookingRecord {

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

    public BookingRecord() {
    }

    public UUID getBookingId() { return bookingId; }
    public UUID getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Long getTotalAmountCents() { return totalAmountCents; }

    public void setBookingId(UUID value) { bookingId = value; }
    public void setTenantId(UUID value) { tenantId = value; }
    public void setStatus(String value) { status = value; }
    public void setCreatedAt(Instant value) { createdAt = value; }
    public void setTotalAmountCents(Long value) {
        totalAmountCents = value;
    }
}
```

Annotations specify the table/column names and primary key. The `CassandraConverter` layer uses entity metadata to map a `Row` into a `BookingRecord`. `Instant` maps to CQL `timestamp`, `UUID` maps to `uuid`, and `Long` maps to `bigint` when compatible codecs/conversions exist.

**Boundary to remember:** entity mapping does not create async requests by itself; that is the responsibility of the driver or query-execution abstraction.

## 4. DTO Projections Reduce the Data to Map

A list screen only needs ID, status, and timestamp; reading every column is unnecessary.

```java
package example.booking.api;

import java.time.Instant;
import java.util.UUID;

public record BookingSummary(
        UUID bookingId,
        String status,
        Instant createdAt) {
}
```

Prepared query:

```sql
SELECT booking_id, status, created_at
FROM bookings_by_id
WHERE booking_id = ?;
```

Mapping function:

```java
import com.datastax.oss.driver.api.core.cql.Row;

static BookingSummary mapSummary(Row row) {
    return new BookingSummary(
            row.getUuid("booking_id"),
            row.getString("status"),
            row.getInstant("created_at"));
}
```

**Benefit:** fewer columns read from Cassandra, fewer bytes over the network, and less mapping work. This is **projection at the CQL level**, rather than converting a full entity to a DTO after reading all columns.

**Do not assume every interface projection selects fewer columns**: some Spring Data projection mechanisms instantiate the projection after reading full rows; if payload optimization matters, verify the actual CQL statement executed.

## 5. CompletableFuture Reading an Entity via CassandraConverter

Spring Data Cassandra provides a mapping converter capable of reading a `Row` into an entity. With Java Driver 4.x, you can combine **driver async** and **Spring Data conversion**:

```java
package example.booking.data;

import java.util.Iterator;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import org.springframework.data.cassandra.core.convert.CassandraConverter;

public final class AsyncBookingReader {
    private final CqlSession session;
    private final CassandraConverter converter;
    private final PreparedStatement selectById;

    public AsyncBookingReader(
            CqlSession session, CassandraConverter converter) {
        this.session = session;
        this.converter = converter;
        this.selectById = session.prepare("""
            SELECT booking_id, tenant_id, status,
                   created_at, total_amount_cents
            FROM bookings_by_id
            WHERE booking_id = ?
            """);
    }

    public CompletableFuture<Optional<BookingRecord>> findById(
            UUID bookingId) {

        BoundStatement statement = selectById.bind(bookingId)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setIdempotent(true);

        return session.executeAsync(statement)
                .thenApply(this::mapFirstRow)
                .toCompletableFuture();
    }

    private Optional<BookingRecord> mapFirstRow(
            AsyncResultSet result) {
        Iterator<Row> rows = result.currentPage().iterator();
        if (!rows.hasNext()) {
            return Optional.empty();
        }
        BookingRecord entity = converter.read(
                BookingRecord.class, rows.next());
        return Optional.of(entity);
    }
}
```

In this code:

1. `session.prepare(...)` runs **once during gateway initialization** (here as synchronous setup), rather than re-preparing on every request.
2. `executeAsync` executes CQL without blocking the calling thread while waiting for I/O.
3. `thenApply` runs only after the first stage succeeds and `AsyncResultSet` is ready.
4. `CassandraConverter.read(BookingRecord.class, row)` uses Spring Data metadata to map the full entity.
5. If the query returns no rows, the method returns `Optional.empty()` inside the future.
6. If the driver or mapping throws an exception, the future **completes exceptionally**, rather than returning null as success.

**Regarding versions:** examples target Spring Data Cassandra with Java Driver 4.x and the `CassandraConverter.read(Class<T>, Row)` API. Verify the exact converter signature and supported types in your actual dependency; if no matching mapping API exists or a small projection is needed, use a manual `RowMapper`/DTO as in section 4. Never instantiate a standalone converter missing the application's custom conversions, naming strategy, and mapping context.

## 6. Why Call currentPage() Instead of Iterating the Entire ResultSet?

`AsyncResultSet` differs from the synchronous `ResultSet` that provides an iterator over all results automatically. With Java Driver 4.x:

```java
for (Row row : asyncResultSet.currentPage()) {
    // Only the rows currently available in this page.
}
```

`currentPage()` is only **the already-loaded page**. To get the next page, you must check `hasMorePages()` and call `fetchNextPage()`.

In a point lookup by `booking_id`, there are most likely zero or one rows, so taking the first element of `currentPage()` is reasonable. However, for a query on **a partition with many rows**, mapping only `currentPage()` and treating it as complete will **drop data**.

| Query | Expected Result | Behavior to Implement |
| --- | --- | --- |
| `WHERE booking_id = ?`, unique partition key | 0–1 row | Map the first row or empty |
| `WHERE tenant_id = ? AND day = ?` | Possibly many rows | Paging with `fetchNextPage()` |
| Multi-partition query with `IN` | Multiple partitions, fan-out | Watch the ID count and page size |
| Broad analytics/scan | Many rows, heavy load | Revisit data model or dedicated pipeline |

**Async does not make a wide scan cheap**. Access paths must still respect partition keys and bounded result sizes.

## 7. CompletableFuture Reading a DTO Without a Converter

When reading a narrow projection with few columns, converting `Row` to a DTO directly can be easier to control:

```java
import java.util.Iterator;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public CompletableFuture<Optional<BookingSummary>> findSummary(
        UUID bookingId) {
    return session.executeAsync(selectSummary.bind(bookingId))
        .thenApply((AsyncResultSet result) -> {
            Iterator<Row> rows = result.currentPage().iterator();
            if (!rows.hasNext()) {
                return Optional.<BookingSummary>empty();
            }
            return Optional.of(mapSummary(rows.next()));
        })
        .toCompletableFuture();
}
```

This snippet assumes `session`, the prepared statement `selectSummary`, and `mapSummary` are defined on the gateway. Compared to the converter:

| Mapping Approach | Suitable When | Trade-off |
| --- | --- | --- |
| `CassandraConverter.read(...)` | Entity mapping with annotations and custom conversions | Requires properly configured Spring Data converter |
| Manual `Row` getters | Small projections, explicit query shapes | Boilerplate mapping code if rows have many fields |
| Repository/`CassandraTemplate` | Routine CRUD/queries | Does not itself guarantee driver-level async execution |
| Reactive mapping | Streaming/backpressure pipelines | Requires reactive architecture and Publisher understanding |

**Choose a mapping strategy consistent with the data being read**, rather than forcing a DTO into an entity just to reuse a converter.

## 8. CompletableFuture for Entity Write Operations

A write operation can also be executed via `executeAsync`. Assuming the application has already validated the entity and authorization:

```java
import java.util.concurrent.CompletableFuture;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

private final PreparedStatement insertBooking =
        session.prepare("""
            INSERT INTO bookings_by_id (
                booking_id, tenant_id, status,
                created_at, total_amount_cents
            ) VALUES (?, ?, ?, ?, ?)
            """);

public CompletableFuture<Void> insertAsync(BookingRecord entity) {
    BoundStatement statement = insertBooking.bind(
            entity.getBookingId(),
            entity.getTenantId(),
            entity.getStatus(),
            entity.getCreatedAt(),
            entity.getTotalAmountCents());

    return session.executeAsync(statement)
            .thenApply(ignored -> (Void) null)
            .toCompletableFuture();
}
```

This snippet is a **method illustration** placed inside a gateway; do not use it as a complete class since `session`/constructor declarations sit outside. Here **entity-to-bind mapping is written explicitly**: we extract entity fields and bind them in marker order.

**Major note:** `INSERT` in Cassandra normally has **upsert** semantics, not “create only if absent”. If you require “do not overwrite an existing booking”, you need `IF NOT EXISTS`/LWT and to read `[applied]`; async does not alter these semantics.

### What Does Future<Void> Say?

`CompletableFuture<Void>` completing successfully means the driver received a success response at the statement's consistency level. It does not mean:

- Every DC worldwide immediately sees the data.
- Other denormalized tables have been updated.
- Side effects like payments/emails have finished.
- A multi-table transaction has committed.

**Never call `future.complete(null)` manually on a driver-provided future** to pretend a query has finished.

## 9. Conditional Writes: Future<Boolean> with LWT

When using `INSERT ... IF NOT EXISTS` or `UPDATE ... IF`, Cassandra returns a **conditional result**. With the Java Driver, you can read `AsyncResultSet.wasApplied()`:

```java
import java.util.concurrent.CompletableFuture;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

private final PreparedStatement insertIfAbsent =
        session.prepare("""
            INSERT INTO bookings_by_id (
                booking_id, tenant_id, status
            ) VALUES (?, ?, ?)
            IF NOT EXISTS
            """);

public CompletableFuture<Boolean> insertIfAbsentAsync(
        UUID bookingId, UUID tenantId, String status) {

    BoundStatement bound = insertIfAbsent.bind(
                    bookingId, tenantId, status)
            .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_SERIAL)
            .setIdempotent(false);

    return session.executeAsync(bound)
            .thenApply(AsyncResultSet::wasApplied)
            .toCompletableFuture();
}
```

The `IF NOT EXISTS` clause is **LWT/Paxos**; `[applied] = false` means **not created because the condition did not match**, not a driver timeout.

If the future completes **exceptionally** due to a timeout, the result may be **unknown from the client's perspective**. Do not automatically convert every exception to `false`. To explain a conflict using current data, you can inspect the `Row` of the conditional response or run another SELECT, along with authorization checks.

With multiple datacenters, choosing `LOCAL_SERIAL` vs. `SERIAL` must align with writer scope and business invariants; **do not assume `LOCAL_SERIAL` across two DCs protects global uniqueness**.

## 10. thenApply: Transforming a Result Once Row Is Available

`thenApply(Function<T,R>)` is used when you **immediately compute a new value** from an input result without initiating another asynchronous operation.

```java
CompletableFuture<Optional<BookingRecord>> entityFuture =
        reader.findById(bookingId);

CompletableFuture<Optional<String>> statusFuture =
        entityFuture.thenApply(
                maybeBooking -> maybeBooking.map(
                        BookingRecord::getStatus));
```

Pipeline:

```text
CompletionStage<AsyncResultSet>
    -> thenApply(Row -> BookingRecord)
    -> thenApply(BookingRecord -> status)
    -> CompletableFuture<status>
```

**Avoid inserting network I/O or long blocking work inside `thenApply`**. The callback may run on the stage-completing thread, including threads tied to the driver; heavy work starves the I/O layer.

## 11. thenCompose: When the Next Step Is Also Asynchronous

`thenCompose` chains sequential async operations without creating nested futures.

Example: reading a booking and then reading another details table if the booking exists and the caller is authorized:

```java
CompletableFuture<Optional<BookingDetails>> details =
        reader.findById(bookingId)
            .thenCompose(maybeBooking -> {
                if (maybeBooking.isEmpty()) {
                    return CompletableFuture.completedFuture(
                            Optional.<BookingDetails>empty());
                }
                BookingRecord booking = maybeBooking.get();
                authorizeTenant(booking, authenticatedTenantId);
                return detailsGateway.findAsync(
                        booking.getBookingId());
            });
```

This example assumes `detailsGateway.findAsync(...)` returns `CompletableFuture<Optional<BookingDetails>>` and `authorizeTenant(...)` throws an exception when unauthorized. This is a **pipeline illustration**, not a complete class.

**Distinguishing types:**

```java
// Creates nested futures:
CompletableFuture<CompletableFuture<Details>> nested =
        bookingFuture.thenApply(b -> findDetailsAsync(b));

// Flattens into one future:
CompletableFuture<Details> flat =
        bookingFuture.thenCompose(b -> findDetailsAsync(b));
```

**Rule of thumb:** if the lambda returns `T` → usually use `thenApply`; if the lambda returns `CompletionStage<T>` → usually use `thenCompose`.

## 12. thenCombine and allOf: Combining Independent Queries

Two pieces of data can be read **in parallel** if they do not depend on each other:

```java
CompletableFuture<Optional<BookingRecord>> booking =
        reader.findById(bookingId);

CompletableFuture<Optional<PaymentSummary>> payment =
        paymentGateway.findByBookingIdAsync(bookingId);

CompletableFuture<BookingPageDto> page =
        booking.thenCombine(payment, (b, p) ->
                buildPageDto(b, p));
```

This snippet assumes `paymentGateway` accesses data via an appropriate API and `buildPageDto` does lightweight CPU work; **it does not mean both sources participate in a single transaction**.

If multiple futures are needed:

```java
CompletableFuture<Void> all =
        CompletableFuture.allOf(future1, future2, future3);

CompletableFuture<List<BookingSummary>> combined =
        all.thenApply(ignored -> List.of(
                future1.join(), future2.join(), future3.join()));
```

`join()` here only runs **after `allOf` completes successfully**, so the component futures are already done; do not copy `join()` onto a request thread before `allOf` finishes.

**Trade-off:** `allOf` does not automatically bound concurrency, in-flight Cassandra requests, or memory. Do not create tens of thousands of futures at once hoping the driver will protect the system on its own.

## 13. CompletableFuture Is Not Backpressure

A `findById` method returning a future immediately makes it easy for callers to launch 20,000 concurrent queries:

```java
// Anti-pattern: firing too many unbounded requests.
for (UUID id : massiveIdList) {
    futures.add(reader.findById(id));
}
```

Potential harms:

1. Spikes in-flight requests at the driver and coordinator.
2. Consumes large amounts of heap for futures, rows, and entities.
3. Pushes uneven load onto hot partitions.
4. Triggers timeouts, load-amplifying retries, and elevated p99.
5. When responses return simultaneously, mapping callbacks can cause CPU bursts.

**Backpressure/concurrency limits must be an explicit policy**. Use bounded queues, non-blocking semaphores, executors with bounded queues, rate limits, or a stream framework supporting demand.

An async API **does not mean “send as many requests as you want”**.

## 14. Limiting In-Flight Requests with a Semaphore

Example **reject-on-overload** pattern instead of blocking driver I/O threads:

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class LimitedBookingReader {
    private final Semaphore permits = new Semaphore(100);
    private final AsyncBookingReader delegate;

    public LimitedBookingReader(AsyncBookingReader delegate) {
        this.delegate = delegate;
    }

    public CompletableFuture<Optional<BookingRecord>> findById(
            UUID id) {

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException(
                    "Too many Cassandra requests in flight"));
        }

        try {
            CompletionStage<Optional<BookingRecord>> stage =
                    delegate.findById(id);
            return stage.whenComplete(
                    (result, failure) -> permits.release())
                    .toCompletableFuture();
        } catch (RuntimeException ex) {
            permits.release();
            return CompletableFuture.failedFuture(ex);
        }
    }
}
```

Here:

- `tryAcquire()` **does not block** the thread; when slots run out, it returns a failed future so upper layers can apply an overload policy.
- The permit is released when the dependent stage completes, **whether it succeeds or fails**.
- `100` is an **illustrative threshold**; tune it by measuring topology, pools, row sizes, QPS, and SLAs.
- `CompletableFuture.failedFuture` requires Java 9+; modern Spring apps normally run on newer JDKs.

**Important caveat:** if callers invoke `orTimeout` or `cancel` on the returned future, **do not assume the underlying Cassandra request has stopped and in-flight resources are freed**. A production strategy must track **the lifecycle of the driver operation itself**, especially with multi-layer timeouts/cancellation. Never release permits early just because the HTTP caller stopped waiting while CQL is still executing.

## 15. Which Thread Do thenApply and thenApplyAsync Run On?

`CompletableFuture` has two primary continuation styles:

```java
// No executor specified:
stage.thenApply(result -> mapLightweight(result));

// Offload mapping to a controlled executor:
stage.thenApplyAsync(
        result -> mapExpensive(result),
        mappingExecutor);
```

**`thenApply`** typically executes on the thread that completes the stage (or the registering thread if the future is already complete), following `CompletableFuture` rules. With the driver, callbacks may run on threads critical to I/O completion.

**`thenApplyAsync`** dispatches the callback to an executor, isolating heavy mapping from completion threads. However, it adds thread-hopping/queueing overhead and **requires a bounded executor**.

| Work | Recommendation |
| --- | --- |
| Reading a few columns, building a small DTO | `thenApply` is usually enough |
| Mapping many rows/UDTs, heavy conversions | Consider `thenApplyAsync` with a bounded executor |
| Calling synchronous HTTP or reading files inside a callback | Avoid blocking; use async APIs or offload |
| Sending emails, encrypting/transforming large payloads | Separate task, dedicated executor, or queue |
| Reading many pages totaling hundreds of thousands of rows | Streaming/bounded paging, do not accumulate all |

**Do not default to `thenApplyAsync` for every row**: switching threads per record can cost more than the mapping itself, increasing overhead and context switching.

## 16. Configuring an Executor for Heavy Mapping

An example `ExecutorService` with a bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService mappingExecutor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

`AbortPolicy` rejects new tasks when both workers and the queue are full, rather than growing unboundedly in heap. In a Spring application, the executor should be a **lifecycle-managed bean**, shut down on context close, and sized via capacity testing.

### Risk When the Executor Rejects Mapping

`thenApplyAsync` can cause the dependent future to complete exceptionally with `RejectedExecutionException`. The Cassandra query may have **succeeded**, yet lacked mapping capacity to build the entity/DTO. Therefore:

- Do not treat every mapping exception as “Cassandra could not read”.
- Measure queue depth, rejection counts, and mapping latency.
- Define clear overload responses, input limits, and backpressure before querying.
- Do not share a single executor across all blocking tasks in the application.

**Heavy mapping cannot be fixed by growing thread pools indefinitely.** Reduce row/projection size and optimize queries first.

## 17. Async Paging with AsyncResultSet

For the problem: “Fetch a batch of bookings for a tenant on a given day”, use a table keyed by partition key:

```sql
CREATE TABLE IF NOT EXISTS bookings_by_tenant_day (
    tenant_id uuid,
    booking_day date,
    booking_id uuid,
    status text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, booking_day), booking_id)
);
```

CQL:

```sql
SELECT booking_id, status, created_at
FROM bookings_by_tenant_day
WHERE tenant_id = ?
  AND booking_day = ?;
```

With the Java Driver:

```java
BoundStatement statement = selectByTenantDay
        .bind(tenantId, day)
        .setPageSize(20);

CompletionStage<AsyncResultSet> firstPage =
        session.executeAsync(statement);

CompletionStage<AsyncResultSet> secondPage =
        firstPage.thenCompose(page ->
            page.hasMorePages()
                ? page.fetchNextPage()
                : CompletableFuture.completedFuture(page));
```

**Do not treat `setPageSize(20)` as a total row limit**. It is a per-page fetch target, not a guarantee that the whole request processes at most 20 rows. A query can return multiple pages, and full traversal can generate multiple round-trips.

## 18. Reading at Most Two Pages Without Blocking

Example with an explicit page limit instead of `while` + `join`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

private CompletionStage<List<BookingSummary>> collectPages(
        AsyncResultSet page,
        List<BookingSummary> collected,
        int remainingPages) {

    for (Row row : page.currentPage()) {
        collected.add(mapSummary(row));
    }

    if (remainingPages <= 1 || !page.hasMorePages()) {
        return CompletableFuture.completedFuture(
                List.copyOf(collected));
    }

    return page.fetchNextPage()
            .thenCompose(next ->
                collectPages(next, collected, remainingPages - 1));
}

public CompletableFuture<List<BookingSummary>> readTwoPages(
        BoundStatement query) {
    return session.executeAsync(query.setPageSize(20))
            .thenCompose(page ->
                collectPages(page, new ArrayList<>(), 2))
            .toCompletableFuture();
}
```

This code is a **gateway fragment**: `session` and `mapSummary` reside in the enclosing class. `collected` is mutated only by a **sequential callback chain**, never shared across concurrent requests. `remainingPages = 2` is an explicit bound.

### Additional Production Limits Needed

1. Maximum accepted rows and bytes, **independent of page size**.
2. Limits on `fetchNextPage` count and processing time.
3. Specify whether the client **receives a next-page cursor** or only an aggregated result.
4. Never return a `List` containing all rows of an unbounded partition.
5. Under concurrent reads/writes, do not assume pages form an **immutable transactional snapshot**.

**The code above buffers up to two pages in memory**; to process very large datasets, consider **streaming each page to a backpressure-aware consumer** rather than accumulating every entity in a list.

## 19. Why Avoid Calling join() Between Pages?

Anti-pattern:

```java
AsyncResultSet page = session.executeAsync(statement)
        .toCompletableFuture()
        .join();

while (page.hasMorePages()) {
    page = page.fetchNextPage()
            .toCompletableFuture()
            .join();
}
```

This **blocks the current thread** at every `join()`. If executed on an HTTP request thread, the non-blocking goal is lost; if executed inside a driver callback, it can cause **thread starvation/deadlock-like behavior** as callbacks hold critical threads needed to receive responses.

**Solution:** use `thenCompose` to await the next page within the pipeline. If your requirement truly only needs a synchronous workflow, choose `session.execute(...)` explicitly rather than hiding blocking calls behind the word “Async”.

## 20. Asynchronous Reads and Writes Do Not Equal a Transaction

Suppose a service executes:

```java
return gateway.insertAsync(booking)
    .thenCompose(ignored ->
        eventsGateway.insertEventAsync(event));
```

This is **two sequential asynchronous steps**, not a multi-table/multi-partition Cassandra transaction. If step one succeeds and step two fails, step one **does not roll back automatically**.

Similarly:

```java
CompletableFuture<Void> both =
        CompletableFuture.allOf(
                gateway.insertAsync(booking),
                eventsGateway.insertEventAsync(event));
```

`allOf` **waits for both futures**, but does not create an atomic commit for them. If one future fails, the other operation may already have succeeded. You need **idempotency, outbox/reconciliation, or compensation** per business rules.

**Rule:** composition is application-level orchestration; transaction semantics belong to the storage engine and workflow design.

## 21. Exception Handling: CompletionException and Root Causes

When a future fails, the exception may arrive wrapped in `CompletionException` (or `ExecutionException` if blocking code calls `get()`). Root causes can include:

- Read/write timeouts from the driver.
- Unavailable/overload errors from the cluster.
- Syntax/schema/type mapping errors.
- Conversion exceptions when mapping `Row` to an entity.
- `RejectedExecutionException` from the mapping executor.
- Business authorization failures inside a callback.

Example classification helper:

```java
import java.util.concurrent.CompletionException;

static Throwable unwrap(Throwable failure) {
    Throwable current = failure;
    while (current instanceof CompletionException
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Do not simply write:

```java
future.exceptionally(failure -> null);
```

because it collapses **timeouts, missing rows, and mapping errors** into the exact same result. Use structured domain errors or exceptions, and preserve stack traces for operations.

### Missing Row Differs from a Failed Future

| Case | Representation |
| --- | --- |
| Query succeeds, no row found | `CompletableFuture.completedFuture(Optional.empty())` |
| Query succeeds, entity found | Future completes with `Optional.of(entity)` |
| Query errors/times out | Future completes **exceptionally** |
| LWT responds `[applied] = false` | Future completes **successfully** with a false condition result |
| Caller cancels / stops waiting | Local cancellation state; do not infer query was cancelled on the cluster |

## 22. exceptionally, handle, and whenComplete

Three APIs that are easy to confuse:

| API | Purpose | Changes the Result? |
| --- | --- | --- |
| `exceptionally(fn)` | Runs only when the stage fails; can supply a fallback | **Yes**, if it returns a replacement value |
| `handle((value,error) -> ...)` | Runs on both success and failure; transforms into another result | **Yes** |
| `whenComplete((value,error) -> ...)` | Observes completion for logging/metrics/cleanup | Typically **does not alter** the original outcome, unless the callback throws |

Example fallback **only for non-critical read caches**:

```java
CompletableFuture<Optional<BookingSummary>> result =
    gateway.findSummary(bookingId)
        .exceptionally(failure -> {
            recordFailure(unwrap(failure));
            return Optional.empty(); // Only when allowed by the API contract.
        });
```

**Warning:** the `Optional.empty()` fallback above **must not be used for bookings/payments that need to distinguish not-found from outages**. Only use fallbacks when UI/metrics have an explicit contract allowing a cache miss in place of an error.

Example observing metrics:

```java
long start = System.nanoTime();

return gateway.findSummary(bookingId)
    .whenComplete((value, error) -> {
        long elapsedNanos = System.nanoTime() - start;
        recordLatency(elapsedNanos, error == null);
    });
```

**Stop at lightweight telemetry** inside `whenComplete`. Do not call a synchronous database, send emails, or throw new exceptions from a logging callback.

## 23. Timeouts: Client Giving Up Does Not Mean the Mutation Did Not Happen

`CompletableFuture` provides a utility:

```java
CompletableFuture<Optional<BookingRecord>> timed =
        reader.findById(bookingId)
              .orTimeout(2, TimeUnit.SECONDS);
```

This is an **application-side future timeout**. It does not guarantee **CQL was cancelled on the server** or that Cassandra stopped executing. For a **write**:

```text
Client sends UPDATE/INSERT
  -> coordinator/replicas process
  -> HTTP future times out waiting
  -> mutation may already have been applied
```

Hence you must distinguish:

1. **Driver request timeout** configured at the Cassandra layer.
2. **Application/HTTP timeout** of the request.
3. **Client disconnect/cancellation**.
4. **Business timeout** (e.g., booking expiration).

Timeout layers do not synchronize automatically and do not trigger rollback. In a conditional write workflow, if no `[applied]` response arrives, the outcome may be **unknown** and require idempotency/reconciliation.

### A Note on orTimeout

`orTimeout` **mutates the state of the exact `CompletableFuture` it is called on**. If multiple consumers share a future, one consumer applying a timeout can cause other consumers to see that same timeout. When different timeout contracts are needed, construct separate wrapper/derived futures and define a clear policy for handling the underlying operation.

## 24. Cancellation Is Not Cancelling a Cassandra Transaction

An HTTP client closing the connection while a read is still in flight may prompt the application to cancel the future:

```java
future.cancel(true);
```

This is a cancellation signal at the Java `CompletableFuture` layer; the boolean argument does not guarantee **interrupting a driver thread**, **successfully sending a CQL cancel**, or **rolling back an already-sent mutation**.

**For reads:** forwarding the result may no longer be needed, but release resources and avoid fetching unnecessary subsequent pages.

**For writes/LWT:** if the request already reached the cluster, cancellation does not let you conclude “write failed”; treat the unknown outcome just like a timeout.

**For batch/page loops:** upon cancellation, stop **initiating further steps** whenever possible instead of continuing to push hundreds of new CQL queries to the cluster.

## 25. Spring @Async Differs from Driver executeAsync

Spring's `@Async` annotation can run a method on a different executor. For example, a service calling a synchronous repository:

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;

public class BlockingRepositoryAdapter {
    private final BookingRepository repository;

    public BlockingRepositoryAdapter(BookingRepository repository) {
        this.repository = repository;
    }

    @Async("bookingExecutor")
    public CompletableFuture<Optional<BookingRecord>> findAsync(
            UUID id) {
        Optional<BookingRecord> value =
                repository.findById(id); // Still a blocking call.
        return CompletableFuture.completedFuture(value);
    }
}
```

`@Async` requires **Spring async infrastructure/proxying enabled and the method invoked through the proxy**, not self-invocation. When configured properly, blocking I/O moves from the request thread onto a **thread in `bookingExecutor`**; `repository.findById` **remains blocking**.

**Do not conclude** this approach scales like `CqlSession.executeAsync`. `@Async`'s thread pool must also be bounded; if thousands of queries wait, it can saturate just like any thread-per-request system.

### Real Comparison

| Approach | Where Does Network Waiting Happen? | When to Consider |
| --- | --- | --- |
| Synchronous Repository/CassandraTemplate | On the calling thread | Simple logic, moderate concurrency |
| `@Async` wrapping synchronous repository | On an executor thread | Temporarily adapting a sync API |
| Driver `executeAsync` | I/O without blocking caller thread per driver model | High in-flight requests, explicit future pipelines |
| Spring Data Reactive Cassandra | Reactive Publisher, handles demand/backpressure | End-to-end reactive applications |

**Do not confuse a `Future` return type with true I/O behavior**. A `CompletableFuture<T>` signature only describes the result; it is not proof that internals are non-blocking.

## 26. Does Spring Data Cassandra Have Built-In Async APIs?

Versions of Spring Data Cassandra have gone through multiple generations of abstractions, including synchronous templates/repositories, certain historical async APIs, and **Reactive Cassandra** support. Specific future types and modules vary across release trains.

Therefore, do not blindly copy an `AsyncCassandraTemplate`/`AsyncCassandraOperations` snippet or a `CompletableFuture<T>` repository signature from **an article targeting another version** and assume your project exposes that exact API.

### Dependency Checklist

1. Check the actual resolved versions of **`spring-data-cassandra`** and **`spring-data-commons`**.
2. Check whether your driver provides `CqlSession.executeAsync`/`AsyncResultSet`.
3. Verify the converter bean and `CassandraConverter.read(...)` signature matching your version.
4. If using async repository annotations, verify **the Cassandra module supports that return/method type**, not merely that Spring Data Commons defines a similar abstraction.
5. If using reactive, verify `ReactiveCassandraRepository`/`ReactiveCassandraTemplate`, Reactor, and compatible dependencies.
6. Run integration tests, especially covering pagination, custom conversions, null mapping, and exception propagation.

**Approach in this lesson:** use driver 4.x `executeAsync` paired with `CassandraConverter` for entities, rather than relying on an async template whose name/API may vary across Spring Data branches.

## 27. When Should You Choose ReactiveCassandraTemplate?

`CompletableFuture` works well when you have **one or a finite set of queries** whose results need composition. For a very large stream, continuous multi-page reads, multiple subscribers, or **end-to-end backpressure**, a reactive pipeline may be a better fit.

Spring Data Cassandra includes reactive components such as `ReactiveCassandraTemplate` and `ReactiveCassandraRepository` on supported versions. Data is typically represented with Reactor's `Mono<T>` or `Flux<T>`.

| Need | CompletableFuture | Reactive |
| --- | --- | --- |
| Single booking by ID | Very suitable | Also suitable |
| Combining two independent queries | `thenCombine` | `zip` |
| Finite page of multiple rows | `CompletionStage<List<T>>` or DTO | `Flux<T>`/`collectList` |
| Continuous multi-page streaming | Manual flow control required | Built-in operator/backpressure support |
| Integrating existing services using Java Futures | Natural | Needs adapters if not already reactive |
| Blocking mapping inside callbacks | Must offload | Reactive also **forbids blocking the event loop** |

**Reactive is not automatically faster**: if the schema/query lacks a partition key, load is excessive, or mapping blocks threads, reactive only makes those problems harder to observe.

## 28. Thread Safety of Entities and Converters

A `CompletableFuture` may complete on any thread; entities created inside callbacks are passed downstream to subsequent stages.

**Important rules:**

- Do not share a mutable `BookingRecord` across multiple pipelines and let callbacks mutate fields concurrently without synchronization.
- If an entity is read-only data, convert to an **immutable DTO** (`record`) where appropriate.
- A `CassandraConverter` configured by Spring Data can be shared as a singleton bean across the app; **your custom converters and callbacks must still be thread-safe**.
- Do not retain mutable references to driver `Row` or buffer instances after lifecycle boundaries; map to independent values inside the callback.
- Do not mutate the same `ArrayList` from multiple parallel completion stages without synchronization.
- Do not directly update UI/HTTP responses from competing callbacks; compose one clear result and pass it to the boundary layer.

### Why Immutable DTOs Help

`BookingSummary` is a Java `record`, so once read, data can be passed more safely between callbacks provided its fields are also immutable. This reduces the risk of two tasks accidentally overwriting fields and simplifies testing.

## 29. Data Modeling Still Determines Performance

Async does not replace Cassandra design principles:

```text
Good query:
SELECT ... FROM bookings_by_id WHERE booking_id = ?
                  -> point lookup with partition key

Query to reconsider:
SELECT ... WHERE status = 'CONFIRMED'
                  -> regular column, missing proper access path
```

A wide query can consume heavy coordinator/replica resources even when the application does not block request threads. Factors that still must be evaluated:

1. Does the partition key provide all required values for the access path?
2. Does the query hit multiple partitions or use an `IN` fan-out?
3. What is the partition size and hot-key skew?
4. Do tombstones/TTLs/compaction affect how many rows must be scanned?
5. Does the projection select only needed columns or fetch huge payloads unnecessarily?
6. Are paging state and consistency level aligned with SLAs?
7. Are concurrent requests, response bytes, and timeouts bounded?

**Do not use `ALLOW FILTERING` as a trick to leverage async**. If the business frequently filters by status, design an appropriate table/index suited to your Cassandra version and workload.

## 30. Enforcing Tenant Authorization in Async Pipelines

A `findById(bookingId)` method may return an entity belonging to another tenant. If the caller is not authorized to read it, check before exposing it:

```java
CompletableFuture<Optional<BookingSummary>> authorized =
        reader.findById(bookingId)
            .thenApply(maybeBooking ->
                maybeBooking.map(record -> {
                    if (!authenticatedTenantId.equals(
                            record.getTenantId())) {
                        throw new SecurityException(
                                "Forbidden booking");
                    }
                    return new BookingSummary(
                            record.getBookingId(),
                            record.getStatus(),
                            record.getCreatedAt());
                }));
```

In production, authorization failures can be mapped to HTTP 403/404 per policy; **never silently turn them into empty results if that alters the contract or leaks information**.

**A better data-model approach** when queries are primarily partitioned by tenant: build a table with tenant in the partition key, e.g., `PRIMARY KEY ((tenant_id, day), booking_id)`. Note that this is a **different query shape**; do not simply tack a tenant filter onto a regular column of `bookings_by_id` and expect Cassandra to execute it efficiently.

## 31. Observing Async Latency and Errors

An async system with few blocked threads does not automatically mean it is healthy. Metrics to track:

| Group | Question |
| --- | --- |
| Driver latency p50/p95/p99 | How fast does Cassandra respond? |
| In-flight requests | How many queries are awaiting completion? |
| Executor queue | Are mapping tasks backing up? |
| Mapping latency | How much CPU does `Row` → entity/DTO consume? |
| Timeout/unknown write outcome | What is the rate of unconfirmed writes? |
| Rejection count | How many requests are rejected by rate limiter/semaphore/executor? |
| Driver retry | Are retries amplifying load or causing duplicate writes? |
| Rows/bytes per query | Is projection actually shrinking payloads? |
| Cassandra replica health | Are any nodes slow, compacting, or scanning tombstones? |
| Business result | Are empty queries, conflicts, permission denials, and mapping failures conflated? |

### Breaking Down Timing

Separate the components:

```text
T_total
  = wait time before calling (queue)
  + driver/network/Cassandra latency
  + mapping CPU + mapping executor queue
  + business composition
  + serialization/HTTP response
```

A 20 ms query paired with a 300 ms mapping executor backlog yields high p99 even when Cassandra is completely healthy. Measuring each stage accurately prevents scaling replicas unnecessarily.

## 32. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `join()` right after `executeAsync` | Turns the request blocking | Return future/compose pipeline |
| Assuming `CompletionStage` is `CompletableFuture` in every API | Type mismatches or implementation coupling | Use `toCompletableFuture()` when needed |
| Mapping only `currentPage()` and treating it as complete | Drops rows on subsequent pages | Use bounded `fetchNextPage()` |
| Heavy mapping on driver callbacks | Slows driver completion/I/O | Narrow projections, `thenApplyAsync` with bounded executor |
| Using the common pool for all blocking work | Starvation, rising latency | Dedicated bounded executor |
| Creating tens of thousands of futures with `allOf` | Memory/in-flight explosion | Bounded concurrency, partition-aware queries |
| Using `@Async` around sync queries and calling it non-blocking I/O | Still ties up waiting threads | Use `executeAsync` or reactive |
| Using `exceptionally(ex -> null)` for all errors | Timeouts mistaken for not-found | Classify errors, preserve domain contracts |
| Assuming `orTimeout` cancelled a Cassandra write | Incorrect business outcome | Idempotency/reconciliation |
| Treating `cancel(true)` as rollback | Write may already be applied | Distinguish local cancellation from server outcome |
| Creating a `CqlSession` per future | Connection overhead, resource exhaustion | Single shared session bean |
| Preparing CQL on every request | Redundant round-trips/metadata overhead | Cache/reuse `PreparedStatement` |
| Sharing mutable entities across callbacks | Race conditions, corrupted results | Immutable DTOs or clear ownership |
| Skipping tenant checks when reading by ID | Cross-tenant data leakage | Authorization and proper data model |
| Calling two async writes and assuming atomicity | Partial success | Outbox/saga/reconciliation |
| Marking counter increments idempotent | Retries double-count | Respect mutation semantics |
| Using async to perform wide table scans | Overloads coordinators/replicas | Partition-oriented query design |

## 33. Lab A: Asynchronous Entity Mapping

**Step 1 — Create the table** `bookings_by_id` as in section 3 in a test keyspace.

**Step 2 — Insert sample data:**

```sql
INSERT INTO bookings_by_id (
    booking_id, tenant_id, status,
    created_at, total_amount_cents
) VALUES (
    c9bb70ad-c8a3-451c-a8ac-a93b16e027ab,
    5e039fd0-19a2-4be5-a60c-d104b6fae7c1,
    'CONFIRMED',
    '2026-11-25T04:00:00Z',
    175000
);
```

**Step 3 — Configure Spring Data** with `CqlSession`, Cassandra keyspace/mapping context, and a compatible `CassandraConverter`.

**Step 4 — Write `AsyncBookingReader`** per section 5: prepare SELECT once, then `executeAsync` → `thenApply(converter.read)`.

**Step 5 — Invoke the method:**

```java
UUID id = UUID.fromString(
        "c9bb70ad-c8a3-451c-a8ac-a93b16e027ab");

CompletableFuture<Optional<BookingRecord>> result =
        reader.findById(id);

result.thenAccept(maybeBooking -> {
    maybeBooking.ifPresent(booking ->
            System.out.println(booking.getStatus()));
});
```

In a console/test lab you may use `join()` **only at the test program boundary** to await results; on a service request path, return the future for the framework to handle completion.

**Step 6 — Test non-existent ID:** the future completes successfully with `Optional.empty()`.

**Step 7 — Test errors:** intentionally break the query/table in a test environment; verify the future completes **exceptionally** and is not converted into empty.

**Step 8 — Compare DTO mapper:** test `SELECT` with only three columns and map `BookingSummary`; compare bytes and CPU if appropriate metrics are available.

## 34. Lab B: Two Non-Blocking Cassandra Pages

**Step 1 — Create the table** `bookings_by_tenant_day` as in section 17.

**Step 2 — Insert 55 bookings** for one tenant/day, each with a distinct booking ID.

**Step 3 — Prepare SELECT** with full `tenant_id` and `booking_day`; `setPageSize(20)`.

**Step 4 — Read the first page** with `executeAsync`. Print the row count from `currentPage()` and `hasMorePages()`.

**Step 5 — If more pages exist**, call `fetchNextPage()` inside `thenCompose`, without using `join()`.

**Step 6 — Test `collectPages` with `remainingPages = 2`:** the result contains only the processed pages, not automatically all 55 bookings.

**Step 7 — Add a practical 30–40 row cap**, handling the case where a page exceeds the expected count per contract; do not rely solely on `pageSize`.

**Step 8 — Test cancellation:** disconnect the client before page three is fetched, verifying the service stops issuing unnecessary queries and does not assume driver requests were rolled back.

**Step 9 — Measure mapping time:** compare `thenApply` vs. `thenApplyAsync` on 20–50 moderately sized rows. Do not assume the Async version is always faster; measure queue depth, CPU, and p95.

## 35. Lab C: Timeouts and In-Flight Capacity

**Requirement:** build a booking-read endpoint capped at a maximum of 100 concurrent CQL reads.

1. Use `Semaphore.tryAcquire()` before `executeAsync`; if permits are exhausted, return overload/failed future per API contract.
2. Release the permit when **the driver stage completes**, not merely when the HTTP caller stops waiting.
3. Test 10 concurrent requests: zero rejections in a healthy environment.
4. Test 200 concurrent requests: in-flight CQL requests stay bounded, excess requests receive overload feedback.
5. Simulate a driver timeout; verify permits never leak.
6. Test `orTimeout` at the HTTP boundary and verify the driver operation is not assumed to be definitively cancelled.
7. For writes, explicitly define **SUCCESS**, **CONFLICT**, **UNKNOWN**, and mapping error outcomes before writing HTTP handlers.
8. Collect p95/p99, error rate, queue/rejection counts, and mapping time.
9. Verify tenant authorization on every successful response.
10. Optimize queries/partition keys before raising concurrency limits.

## 36. Self-Check Questions

**Question 1.** Does `CompletableFuture<T>` prove an internal Cassandra call is non-blocking?

<details>
<summary>Suggested Answer</summary>

No. It could simply be `@Async` wrapping a synchronous Repository call. You must inspect whether code runs `CqlSession.executeAsync` or an appropriate reactive/async API.
</details>

**Question 2.** What type does `executeAsync` return in Java Driver 4.x?

<details>
<summary>Suggested Answer</summary>

Typically `CompletionStage<AsyncResultSet>`. When an application API requires `CompletableFuture`, call `toCompletableFuture()` on the stage.
</details>

**Question 3.** How do you map a `Row` into a Spring Data Cassandra entity?

<details>
<summary>Suggested Answer</summary>

Use `CassandraConverter.read(EntityClass.class, row)` with a Spring Data-configured converter and matching mapping metadata, or write a DTO mapper directly using `Row` getters.
</details>

**Question 4.** Why does `currentPage()` not guarantee all results have been read?

<details>
<summary>Suggested Answer</summary>

Because `AsyncResultSet` only holds one loaded page. If `hasMorePages()` is true, `fetchNextPage()` is needed to retrieve subsequent pages, with limits on rows/pages/bytes.
</details>

**Question 5.** When should you use `thenCompose` instead of `thenApply`?

<details>
<summary>Suggested Answer</summary>

When the next step **returns another CompletionStage/Future** and you want to flatten the pipeline. `thenApply` fits synchronous transformations from `T` to `R`.
</details>

**Question 6.** Does `thenApplyAsync` turn row mapping into non-blocking CPU work?

<details>
<summary>Suggested Answer</summary>

No. Mapping still consumes CPU; `thenApplyAsync` merely offloads the work to an executor, reducing the risk of occupying driver completion threads while requiring adequate queue/capacity.
</details>

**Question 7.** What problems can calling `join()` immediately after `executeAsync` cause?

<details>
<summary>Suggested Answer</summary>

It blocks the current thread, forfeits non-blocking benefits, and risks starvation if called inside a callback/driver thread.
</details>

**Question 8.** Does `CompletableFuture.allOf(writeA, writeB)` create a multi-table Cassandra transaction?

<details>
<summary>Suggested Answer</summary>

No. It only waits on two futures. If one write fails, the other may already be applied; use idempotency, outbox, saga, or reconciliation per business semantics.
</details>

**Question 9.** Does `orTimeout` or `cancel(true)` on a write future guarantee the mutation did not commit?

<details>
<summary>Suggested Answer</summary>

No. That state lives at the Java/app layer. The request may still be processed by Cassandra; for writes, classify unknown outcomes and reconcile.
</details>

**Question 10.** Why shouldn't you use `exceptionally(error -> Optional.empty())` for all errors?

<details>
<summary>Suggested Answer</summary>

Because it causes timeouts/permission/mapping failures to be misinterpreted as “record not found”. Preserve domain errors and classify exceptions explicitly.
</details>

**Question 11.** If a method returns a future immediately, why are concurrency limits still required?

<details>
<summary>Suggested Answer</summary>

Because too many in-flight requests can be fired, overloading coordinators, replicas, heap, and mapping executors. CompletableFuture does not provide built-in backpressure.
</details>

**Question 12.** When should you pick Reactive Cassandra over a Future pipeline?

<details>
<summary>Suggested Answer</summary>

When you need large data streams, end-to-end streaming/backpressure, or the application already follows a reactive architecture. For a finite number of queries, `CompletableFuture` is often simpler and sufficient.
</details>

## 37. Production Deployment Checklist

1. Does the query include the **full partition key** or an access path/index supported by Cassandra?
2. Have you distinguished **non-blocking driver APIs** from `@Async` merely offloading blocking calls?
3. Are `CqlSession` and `PreparedStatement` **reused**?
4. Does entity mapping use a `CassandraConverter`/custom conversions matching your Spring Data version?
5. Do DTO projections genuinely reduce **SELECT columns/bytes**?
6. Is `AsyncResultSet` traversed **page-by-page** with `hasMorePages/fetchNextPage`?
7. Are **rows, bytes, pages, partitions, and in-flight requests** capped?
8. Does `thenApply` only perform lightweight CPU work without blocking driver callbacks?
9. Does heavy mapping have a bounded executor/queue/rejection policy?
10. Are `join()`/`get()` avoided on request paths and driver callbacks?
11. Do `thenCompose`/`thenCombine` match actual data dependencies?
12. Does `allOf` enforce concurrency limits rather than firing uncontrolled requests?
13. Are missing rows represented differently from **exceptions/timeouts**?
14. Is LWT false distinguished from driver timeouts/unknown outcomes?
15. Is it understood that `orTimeout/cancel` **do not guarantee cancellation of Cassandra mutations**?
16. Are idempotency/reconciliation in place for writes and multi-table updates?
17. Do consistency levels/serial CLs fit RF, local DC, multi-DC, and business requirements?
18. Is tenant authorization enforced across the entire async path?
19. Is telemetry collected for driver latency, mapping latency, queue depth, p95/p99, and retries/rejections?
20. Do integration tests cover success, empty, multi-page, mapping failure, timeout, and overload?

## 38. Key Takeaways

- **`CompletableFuture` represents a result completing in the future**; a `Future` signature alone **does not prove non-blocking I/O**.
- **`CqlSession.executeAsync`** in Java Driver 4.x returns `CompletionStage<AsyncResultSet>` to issue CQL without tying up request threads waiting on the network.
- **Entity mapping** runs in callbacks via `CassandraConverter.read(...)` or manual DTO mapping; mapping still uses CPU and may require a bounded executor.
- **`thenApply` transforms a result**, `thenCompose` chains another async operation, and `thenCombine/allOf` coordinate branches without **creating a Cassandra transaction**.
- **`AsyncResultSet.currentPage()` is not all the data**. You must use `hasMorePages/fetchNextPage` and cap total rows/bytes/pages.
- **Never call `join/get` on request paths or driver callbacks**. Using `@Async` around a sync Repository offloads blocking; it is not non-blocking driver I/O.
- **CompletableFuture does not provide automatic backpressure**: cap in-flight requests, concurrency, mapping executors, and query payloads.
- **Application-level timeout/cancel is not a Cassandra rollback**. For writes/LWT, unknown outcomes can occur; handle with idempotency and reconciliation.
- **Spring Data Cassandra supports mapping, Repositories, CassandraTemplate, and Reactive APIs**, but choosing the right abstraction depends on version, thread model, and business requirements.
- **Query-driven table design, partition keys, consistency, and authorization remain foundational**, even when every method is written asynchronously.

### References

- [Java SE – CompletableFuture JavaDoc](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE – CompletionStage JavaDoc](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletionStage.html)
- [Apache Cassandra Java Driver 4.18 – Manual](https://apache.github.io/cassandra-java-driver/4.18.0/)
- [Apache Cassandra Java Driver – Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Apache Cassandra Java Driver – Prepared Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra Java Driver – Idempotence](https://apache.github.io/cassandra-java-driver/4.18.0/core/idempotence/)
- [Spring Data for Apache Cassandra – Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data for Apache Cassandra – Reference](https://docs.spring.io/spring-data/cassandra/reference/)
- [Apache Cassandra – Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
