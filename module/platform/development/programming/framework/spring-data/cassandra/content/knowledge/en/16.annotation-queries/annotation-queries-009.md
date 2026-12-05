# Collection Parameters, IN, and Input Size Limits

When writing queries with **`@Query` in Spring Data Cassandra**, you may need to accept **a set of IDs** from the application to fetch multiple records: "View details of 10 bookings on a day," "Reconcile 20 selected event IDs," or "Fetch a group of orders by key." CQL supports the **`IN`** operator and **collection parameter binding** for certain key conditions. However, a larger ID list **does not automatically stay an efficient query**: it can increase coordinator load, the number of contacted partitions, latency, request payload size, and application memory pressure.

This lesson belongs to the **`@Query` Queries** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module covers entity mapping, repositories, `CassandraTemplate`, and CQL alongside query-driven table design, partition keys, consistency levels, paging, and distributed performance. The focus here is **using `IN` within proper bounds, binding lists safely, capping input sizes, and knowing when to switch query patterns**.

**After this lesson, you will be able to:**

1. Distinguish a collection **used as a value list in `IN`** from a CQL column of type `list`, `set`, or `map`.
2. Write `@Query` with `IN ?N` and a Java `List<UUID>` parameter, avoiding raw string concatenation of user input into CQL.
3. Understand the difference between `IN` on a clustering column within **one partition** and `IN` on a partition key touching **multiple partitions**.
4. Enforce limits on **ID count, request size, null/empty values, duplicates, tenant authorization, and processing time**.
5. Distinguish `IN` input cardinality, `LIMIT`, and Java Driver **page size**.
6. Choose between repository `@Query`, `CassandraTemplate`/`CqlOperations`, and `CqlSession` when finer control is needed.

## 1. What Does `IN` Do and What Does It Not Do?

In CQL, `IN` checks whether a column value belongs to a candidate set, for example:

```sql
SELECT booking_id, status
FROM bookings_by_id
WHERE booking_id IN (
    6f555d2f-167d-41aa-b6e0-33d0d38ec610,
    8cd0996a-0c94-4db5-b3db-7a6cce4a0271
);
```

Here, `booking_id` is the partition key of `bookings_by_id` (defined in section 3). The two UUIDs are **two candidate keys** to look up. Cassandra may need to read multiple partitions accordingly. `IN` is not a JOIN, does not mean the data is stored in a list, and **does not guarantee result ordering matches the input list order**.

### Distinguishing Three Kinds of "Collection"

| Concept | Example | Meaning |
| --- | --- | --- |
| Value list for `IN` | `WHERE booking_id IN ?` | Candidate set compared against a validly queryable key/column |
| Collection CQL column | `tags set<text>`, `scores list<int>` | Data **stored inside one column**, not automatically an `IN` target |
| Java collection | `List<UUID> ids` | Java type used to pass multiple IDs into a bound parameter |

For a CQL column `tags set<text>`, checking "rows containing tag `VIP`" uses the `CONTAINS` operator and requires a matching query path/index; it is **not** `WHERE tags IN ?` to test membership in a set.

**Rule:** before writing `IN`, ask **whether the column on the left of `IN` is part of the key or has a Cassandra-supported access path.** Passing a list into a repository method does not make a regular column searchable.

## 2. Two Important `IN` Scopes in Cassandra

There are two distinct scenarios:

**A. Multiple clustering values within one partition.** For example, `tenant_id` and `booking_day` are fixed while `booking_id` takes multiple values. Cassandra locates one partition and selects matching rows inside it.

**B. Multiple partition keys.** For example, `booking_id` is the sole partition key and `WHERE booking_id IN (...)` supplies 20 IDs. The query can contact **many partitions/replicas**; its cost is not equivalent to a single point lookup.

```mermaid
flowchart TD
    A["API receives a list of bookingIds"] --> B{"Schema/table used to read?"}
    B -->|"By tenant and day"| C["WHERE tenant_id = ? AND booking_day = ? AND booking_id IN ?"]
    B -->|"By booking_id alone"| D["WHERE booking_id IN ?"]
    C --> E["Single partition, multiple clustering keys"]
    D --> F["Potentially multiple partitions/replicas"]
    E --> G["Cap ID count and measure latency"]
    F --> G
```

**Both A and B must enforce input caps.** Case A typically stays easier to bound because the full partition key is present, though large or hot partitions still carry cost. Case B must never become a "multi-get" API accepting thousands or millions of IDs merely because CQL syntax accepts a list.

## 3. Schema Setup for the Primary Example: Single-Partition `IN`

Suppose the requirement is: "Fetch up to 20 selected bookings for **one tenant on one day**." Table design:

```sql
CREATE TABLE IF NOT EXISTS bookings_by_tenant_day (
    tenant_id uuid,
    booking_day date,
    booking_id uuid,
    created_at timestamp,
    status text,
    total_amount_cents bigint,
    PRIMARY KEY ((tenant_id, booking_day), booking_id)
);
```

| Component | Key Role | Purpose |
| --- | --- | --- |
| `tenant_id` | Partition key, part 1 | Tenant isolation |
| `booking_day` | Partition key, part 2 | Daily bucket to keep partitions bounded |
| `booking_id` | Clustering column | Identifies rows within the partition |
| `created_at` | Regular column | Business timestamp; **cannot be used in `ORDER BY` directly** |
| `status` | Regular column | Booking status |
| `total_amount_cents` | Regular column | Monetary amount in smallest unit to avoid floating-point errors |

Matching query:

```sql
SELECT tenant_id, booking_day, booking_id,
       created_at, status, total_amount_cents
FROM bookings_by_tenant_day
WHERE tenant_id = 7847cc7a-8a8d-4970-924b-95cd53f8b3a5
  AND booking_day = '2026-11-25'
  AND booking_id IN (
      6f555d2f-167d-41aa-b6e0-33d0d38ec610,
      8cd0996a-0c94-4db5-b3db-7a6cce4a0271
  );
```

Here, **both partition key columns are supplied** and `IN` applies to the **single clustering column** `booking_id`. This is a well-bounded case for `@Query`. Rules governing `IN` placement and clustering predicates still depend on the primary key shape; **never assume you can put `IN` on any column or mix it freely with range conditions**.

### Note on Result Ordering

The query returns rows in the **partition's clustering order** (here by `booking_id` in default order), **not in the order of the passed-in ID list**. Because `created_at` is not a clustering column, you cannot add `ORDER BY created_at DESC` directly on this table and expect Cassandra to sort it.

If the requirement is "newest bookings," a table clustered by `created_at` fits better. If you only need results ordered to match **the client's input ID order**, reorder them in Java after fetching a **small, bounded result set**.

## 4. Entity Mapping for the Composite Key

Spring Data needs exact primary-key metadata. Example key class:

```java
package example.booking.data;

import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class BookingKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "booking_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate bookingDay;

    @PrimaryKeyColumn(name = "booking_id", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private UUID bookingId;

    public BookingKey() {}

    // Add constructor, getters/setters, equals, and hashCode.
}
```

Entity:

```java
package example.booking.data;

import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("bookings_by_tenant_day")
public class BookingByTenantDay {

    @PrimaryKey
    private BookingKey key;

    @Column("created_at")
    private Instant createdAt;

    @Column("status")
    private String status;

    @Column("total_amount_cents")
    private Long totalAmountCents;

    public BookingByTenantDay() {}

    // Add constructor/getters/setters; use key.getBookingId() after
    // completing the accessors on BookingKey.
}
```

This is an **illustrative mapping snippet**, not two complete Java classes. Fill in the noted members before compiling and check Java types against Spring Data's driver/conversions. `@Table` names the table, `@PrimaryKey` attaches the composite key to the entity, and `@PrimaryKeyColumn` describes each partition/clustering column.

## 5. Using `@Query` with a Collection Parameter

In a repository, `@Query` accepts explicit CQL where `?0`, `?1`, `?2` are Spring Data's **positional method parameters**:

```java
package example.booking.data;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface BookingRepository
        extends CassandraRepository<BookingByTenantDay, BookingKey> {

    @Query("""
        SELECT tenant_id, booking_day, booking_id,
               created_at, status, total_amount_cents
        FROM bookings_by_tenant_day
        WHERE tenant_id = ?0
          AND booking_day = ?1
          AND booking_id IN ?2
        """)
    List<BookingByTenantDay> findSelectedInDay(
            UUID tenantId,
            LocalDate bookingDay,
            List<UUID> bookingIds);
}
```

In this method:

1. `?0` receives a `UUID` for `tenant_id`.
2. `?1` receives a `LocalDate` for `booking_day`.
3. `?2` receives a **`List<UUID>`** representing the `booking_id` list in the `IN` operator.
4. Spring Data Cassandra maps rows into `List<BookingByTenantDay>`.
5. The method name states clearly "fetch **selected bookings in a day**" without hiding the partition scope.

**Syntax and version note:** this example uses `IN ?2` (a single marker representing a list of values). Spring Data resolves `?0`, `?1`, `?2` through its repository query binder. Marker generation and collection binding must be verified with integration tests on your **actual Spring Data Cassandra, Cassandra Java Driver, and Cassandra server versions**. `IN (?, ?, ?)` uses multiple distinct markers, **unlike** `IN ?` which uses one collection-valued marker.

### Why Not Concatenate the UUID List into a String?

**Avoid this:**

```java
// Wrong practice: turning a data list into a raw CQL fragment.
String idsText = bookingIds.stream()
        .map(UUID::toString)
        .collect(java.util.stream.Collectors.joining(", "));
String cql = "SELECT * FROM bookings_by_tenant_day " +
        "WHERE tenant_id = " + tenantId +
        " AND booking_day = '" + day + "'" +
        " AND booking_id IN (" + idsText + ")";
```

Besides syntax/injection risks whenever parts of input are unchecked, this creates distinct query text for every ID combination, complicating observability and prepared-statement reuse. Use **typed bind arguments** to separate CQL structure from data.

## 6. How Do CQL `IN ?` and `IN (?, ?, ?)` Differ?

Two forms commonly cause confusion:

```sql
-- One bind marker accepting a list of valid values for IN:
SELECT * FROM bookings_by_tenant_day
WHERE tenant_id = ?
  AND booking_day = ?
  AND booking_id IN ?;

-- Three separate bind markers corresponding to three values:
SELECT * FROM bookings_by_tenant_day
WHERE tenant_id = ?
  AND booking_day = ?
  AND booking_id IN (?, ?, ?);
```

| Form | Argument Passing | Trade-off |
| --- | --- | --- |
| `IN ?` | Single `List<UUID>` for the last marker | Stable query text regardless of list size; needs compatible collection binding |
| `IN (?, ?, ?)` | Three separate `UUID`s, fixed at three markers | Changing ID count alters CQL shape and requires re-preparing |
| Concatenating `IN (literal1, ...)` | CQL string embedding each literal | Unsafe for dynamic input; hard to cache and audit |

When the caller passes anywhere from 1 to 20 IDs, a **single collection marker** is cleaner. Still, verify that your running server and Spring Data/driver stack support collection binding as expected. If an API does not support collection binding in the way you want, never compensate by splicing unchecked input into raw CQL; switch to a supporting driver API or a small set of controlled query shapes.

### A Collection Parameter Is Not a Collection Column

`booking_id IN ?` passes a **list of UUID values** compared against a **scalar `uuid` column**. `booking_id` is **not `list<uuid>`**, and accepting `List<UUID>` in the binder does not alter the column's CQL type.

## 7. Capping ID Count: Part of the API Contract

Input caps must run **before calling the Repository**, at the HTTP/service boundary and enforced by gateways. An example policy for an online read API:

- Allow at most **30 IDs** per request.
- If the list is empty: **return an empty collection** without sending CQL.
- If the input contains any `null` element: reject to avoid invalid bind values.
- If more than 30: return a validation error/`400 Bad Request` (or error code per API contract).
- Deduplicate only **after** checking the **raw input** cap; never accept a million duplicate elements just to deduplicate them afterward.

**30 is not a hard Cassandra limit**; it is an **illustrative threshold**. Choose real limits by benchmarking row sizes, QPS, topology, partition count, and system SLOs.

### Service Enforcing Input Controls

```java
package example.booking.service;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import example.booking.data.BookingByTenantDay;
import example.booking.data.BookingRepository;

public class BookingSelectionService {
    private static final int MAX_IDS = 30;
    private final BookingRepository repository;

    public BookingSelectionService(BookingRepository repository) {
        this.repository = repository;
    }

    public List<BookingByTenantDay> fetch(
            UUID authorizedTenantId,
            LocalDate bookingDay,
            List<UUID> bookingIds) {

        Objects.requireNonNull(authorizedTenantId, "tenant");
        Objects.requireNonNull(bookingDay, "day");
        Objects.requireNonNull(bookingIds, "ids");

        if (bookingIds.isEmpty()) {
            return List.of(); // Do not send an empty IN to Cassandra.
        }
        if (bookingIds.size() > MAX_IDS) {
            throw new IllegalArgumentException("Too many booking IDs");
        }
        if (bookingIds.stream().anyMatch(Objects::isNull)) {
            throw new IllegalArgumentException("Null booking ID");
        }

        List<UUID> uniqueIds =
                new ArrayList<>(new LinkedHashSet<>(bookingIds));

        return repository.findSelectedInDay(
                authorizedTenantId, bookingDay, uniqueIds);
    }
}
```

**Note:** `authorizedTenantId` must come from a **trusted authentication and authorization context**, never blindly trusted from a client-supplied field. The code above handles **capping and normalizing the ID list**; controllers should translate `IllegalArgumentException` into proper validation responses, and **HTTP request byte limits** must also be configured.

**Why check size before deduplication?** If a request sends 500,000 identical UUIDs, deduplicating down to one ID afterward still incurs parsing and memory allocation costs. Capping raw input early stops payload abuse immediately.

## 8. Empty Inputs, Nulls, Duplicates, and Missing Elements

Key edge cases requiring an explicit contract:

| Input | Recommended Behavior | Reason |
| --- | --- | --- |
| `ids = null` | Reject invalid input | Cannot be interpreted as a valid list |
| `ids = []` | Return `List.of()`, skip Cassandra | Avoids relying on how the server handles empty `IN` |
| `ids = [a, a, b]` | Cap raw list first, then deduplicate to `[a, b]` | Avoids redundant key lookups |
| `ids = [a, null]` | Reject | Avoids invalid key values or ambiguous semantics |
| `ids = [a, missing]` | Return only existing authorized rows | Never synthesize phantom records for missing IDs |
| `ids.size() > MAX_IDS` | Fail before querying | Prevents oversized resource-heavy requests |

**Never treat `ids = []` as "skip filtering and return everything"** unless the API has a completely different, explicitly designed contract. That bug turns "no booking selected" into "dump all bookings for the tenant."

### Returned List Does Not Preserve Input Order

Suppose a client sends `[bookingB, bookingA, bookingC]`. CQL `IN` does not promise rows in that order. If the API must preserve caller order, **reorder after querying**:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<UUID, BookingByTenantDay> byId = rows.stream()
    .collect(Collectors.toMap(
        row -> row.getKey().getBookingId(),
        Function.identity()));

List<BookingByTenantDay> ordered = uniqueIds.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

This assumes `BookingKey` exposes `getBookingId()`, `rows` holds query results, `uniqueIds` was validated, and IDs are unique in the results. It **never creates fake entries for missing IDs** and relies on the input list already being bounded. Preserving input order is **application logic**, not a guarantee of CQL `IN`.

## 9. Scenario B: `IN` on the Partition Key (Multiple Partitions)

Another table may be designed for direct global booking lookup by ID:

```sql
CREATE TABLE IF NOT EXISTS bookings_by_id (
    booking_id uuid PRIMARY KEY,
    tenant_id uuid,
    booking_day date,
    status text
);
```

Query:

```sql
SELECT booking_id, tenant_id, booking_day, status
FROM bookings_by_id
WHERE booking_id IN (
    6f555d2f-167d-41aa-b6e0-33d0d38ec610,
    8cd0996a-0c94-4db5-b3db-7a6cce4a0271
);
```

Here, `IN` operates on **partition key `booking_id`**. The two IDs can map to different partitions and replica sets. Growing the list to 100 or 10,000 IDs causes heavy fan-out and cannot be treated like a single-lookup query.

**Key considerations:**

1. Multi-partition queries increase internal cluster RPCs/round-trips and coordinator load.
2. Result order across multiple partitions has **no global sort guarantee**.
3. Large requests easily suffer high p99 latency, timeouts, and load-amplifying retries.
4. The driver's token-aware routing works best with **a single routing key**; a multi-partition `IN` does not collapse into one point lookup.
5. `bookings_by_id` stores `tenant_id` as a **regular column**, so you cannot simply tack `AND tenant_id = ?` onto arbitrary CQL as if it were part of the partition key. **Tenant authorization** must be handled in the API or data model.

In multi-tenant systems, verify authorization on every returned record before returning it, or prefer a table/key design that scopes queries by tenant directly in CQL. **Blocking clients from reading another tenant's IDs is a security requirement, not just a performance tip.**

## 10. Combining Multiple Key Columns with `IN`: Do Not Guess

Cassandra allows `IN` only under **specific rules for partition keys and clustering columns**—not every SQL combination is valid. On `bookings_by_tenant_day` from section 3:

```sql
SELECT booking_id, status
FROM bookings_by_tenant_day
WHERE tenant_id = ?
  AND booking_day = ?
  AND booking_id IN ?;
```

has a **complete** partition key and `IN` on the table's clustering column.

By contrast:

```sql
-- Missing booking_day from the composite partition key.
-- Cannot assume this reads a single partition efficiently:
-- SELECT * FROM bookings_by_tenant_day
-- WHERE tenant_id = ? AND booking_id IN ?;

-- status is a regular column, unsupported by the current access path:
-- SELECT * FROM bookings_by_tenant_day
-- WHERE status IN ?;
```

Even when `IN` on a multi-part partition key or clustering column is allowed in a particular Cassandra version, **the position of `IN` relative to other key columns, range conditions, and `ORDER BY`** still obeys strict CQL rules. Whenever changing schemas or `WHERE` clauses, verify with integration tests rather than copying SQL patterns.

### Why Avoid `ALLOW FILTERING`?

`ALLOW FILTERING` lets certain non-partition-key queries run by reading and discarding rows. However, it can turn small requests into **multi-partition scans with unpredictable cost**. If "filter by status" becomes a core feature, design a `bookings_by_status_day` table or evaluate indexes/SAI for your version, cardinality, and workload instead of slapping `ALLOW FILTERING` onto `@Query`.

## 11. Collection Values Must Be Bound, Never Expanded Arbitrarily as SQL

In `@Query`:

```java
@Query("""
    SELECT tenant_id, booking_day, booking_id, status
    FROM bookings_by_tenant_day
    WHERE tenant_id = ?0 AND booking_day = ?1
      AND booking_id IN ?2
    """)
List<BookingByTenantDay> findSelectedInDay(
    UUID tenantId, LocalDate day, List<UUID> ids);
```

`?2` is a method parameter bound by Spring Data; **never a slot for inserting raw CQL text from an ID list**. The goal is passing a typed collection through the binding layer. When CQL uses `IN ?`, the marker type must match a **list of that column's element type**.

**About `List` and `Set`:** `List<UUID>` is a clean, clear example type. Even if an HTTP API deserializes a `Set`, know the collection conversion contract of Spring Data and the driver. At the Java Driver level, `setList(index, ids, UUID.class)` makes the marker type explicit. Never assume every Java collection type encodes identically for every CQL `IN` marker.

### Do Named Parameters Change Performance?

Some Spring Data versions support named parameters via `@Param` alongside positional parameters. Naming improves readability in long queries, **without reducing how many partitions are read**. If switching from `?2` to a named parameter, verify repository `@Query` syntax on your version and keep all input and partition-key checks intact.

## 12. Java Driver: `PreparedStatement` with `IN ?`

When you need explicit control over statement caching or collection binding diagnostics, drop down to Java Driver 4.x:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public class BookingDriverQueries {
    private final CqlSession session;
    private final PreparedStatement selected;

    public BookingDriverQueries(CqlSession session) {
        this.session = session;
        this.selected = session.prepare("""
            SELECT tenant_id, booking_day, booking_id,
                   created_at, status, total_amount_cents
            FROM bookings_by_tenant_day
            WHERE tenant_id = ?
              AND booking_day = ?
              AND booking_id IN ?
            """);
    }

    public ResultSet fetch(
            UUID tenantId, LocalDate day, List<UUID> ids) {
        if (ids == null || ids.isEmpty() || ids.size() > 30) {
            throw new IllegalArgumentException("IDs must contain 1..30 items");
        }
        if (ids.stream().anyMatch(java.util.Objects::isNull)) {
            throw new IllegalArgumentException("Null booking ID");
        }

        BoundStatement bound = selected.bind()
                .setUuid(0, tenantId)
                .setLocalDate(1, day)
                .setList(2, ids, UUID.class)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        return session.execute(bound);
    }
}
```

Explanation:

- `session.prepare(...)` creates a reusable **prepared query shape**; never re-prepare per request.
- `setUuid(0, ...)` and `setLocalDate(1, ...)` bind both parts of the partition key.
- `setList(2, ids, UUID.class)` binds **a list of UUIDs** to the `IN ?` marker at index 2.
- `LOCAL_QUORUM` is **illustrative**; choose the real consistency level based on RF, topology, and business needs.
- `CqlSession` is a shared Spring-managed resource; never call `close()` inside `fetch`.

This snippet demonstrates the driver API; production code should also include **null checks for tenant/day, authorization, byte caps, metrics, and result mapping**. Keep a service like section 7 enforcing a unified input policy across repositories, templates, and driver helpers.

### What `PreparedStatement` Helps With—and What It Doesn't

A single collection marker `IN ?` preserves the **same query text** as the ID count varies, letting the driver reuse prepared metadata for that query shape. Still, `IN` can fan out across partitions and the server still evaluates every candidate key; a prepared statement **does not make that work free**.

## 13. `CassandraTemplate` or `CqlOperations` When You Need More Control Than `@Query`

Repository `@Query` works well when CQL has a fixed shape and returns entities. When you need lightweight projections, callbacks, or custom binding, use **`CqlOperations`** from `CassandraTemplate`:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.cql.CqlOperations;

CqlOperations cql = cassandraTemplate.getCqlOperations();
```

Example low-level CQL path with bound arguments:

```java
List<UUID> returnedIds = cql.query("""
    SELECT booking_id
    FROM bookings_by_tenant_day
    WHERE tenant_id = ? AND booking_day = ?
      AND booking_id IN ?
    """,
    (row, rowNumber) -> row.getUuid("booking_id"),
    tenantId, bookingDay, validatedBookingIds);
```

Verify this against the `CqlOperations.query(String, RowMapper, Object...)` overload in your Spring Data Cassandra version, especially passing `List<UUID>` for `IN ?`. When strict control over typed collection binding and preparation is required, **`CqlSession` + `BoundStatement.setList`** from section 12 is the clearest option.

`CassandraTemplate` with `Query`/`Criteria` also supports building entity queries dynamically. When adding collection filters, verify how `Criteria.in(...)` passes values in your version; **do not assume passing a `List` always expands to N markers or binds identically everywhere**.

**Why not write everything directly against the driver?** Repositories and templates save boilerplate mapping and exception translation for standard operations. Drop down only when higher-level abstractions cannot express the contract or you need finer statement/performance control.

## 14. `IN`, `LIMIT`, and Page Size Are Three Different Limits

Three numbers that are easily confused:

| Limit | What Does It Control? | Example |
| --- | --- | --- |
| **`IN` element count** | Number of candidate keys sent in one request | 20 booking IDs |
| **CQL `LIMIT`** | Maximum rows returned by the `SELECT` query | `LIMIT 20` |
| **Driver page size** | Target rows fetched per network page | `setPageSize(10)` |

Suppose you pass 30 IDs to `IN` with `LIMIT 10`:

```sql
SELECT booking_id, status
FROM bookings_by_tenant_day
WHERE tenant_id = ?
  AND booking_day = ?
  AND booking_id IN ?
LIMIT 10;
```

**`LIMIT 10` does not mean the coordinator inspects only the first 10 IDs** in a 30-item list, nor does it guarantee returning the first 10 IDs from the input order. It only caps total rows returned per CQL semantics. Therefore, **cap the ID list before sending**, independently of `LIMIT`.

With Java Driver:

```java
BoundStatement query = prepared.bind()
    .setUuid(0, tenantId)
    .setLocalDate(1, day)
    .setList(2, ids, UUID.class)
    .setPageSize(10);
```

`setPageSize(10)` does not replace the 30-ID cap, nor does it replace `LIMIT 10`. When a query spans multiple pages, synchronous `ResultSet` fetches subsequent pages automatically during iteration; `AsyncResultSet` lets you drive pages asynchronously. When exposing paginated APIs, preserve the exact query parameters, paging state, and total result bounds.

## 15. Input Magnitude: Item Count Is Not Everything

With `List<UUID>`, element sizes are fixed and predictable compared to arbitrary strings. Still, APIs accepting large collections, long strings, or nested objects can amplify load via:

- **Request body size and JSON parsing** before reaching the repository.
- **Validation and deduplication** scanning the incoming list.
- **Serialization/binding** from Java types onto the CQL wire protocol.
- **Coordinator and replicas** looking up every candidate key.
- **Response size**, which can carry entities far larger than the request UUIDs.
- **GC/heap and logging overhead** if logging full ID lists or materializing many rows.

Enforce limits across **multiple layers**:

1. **HTTP gateway/controller:** max request bytes, authentication, rate limiting.
2. **Service:** max ID count, UUID format/type checks, null/empty/duplicate checks, tenant ownership.
3. **DAO:** fixed query shape, result caps, paging/concurrency bounds.
4. **Driver/cluster:** timeouts, in-flight request caps, retries, metrics, capacity planning.

There is no universal "30-ID limit" for every Cassandra cluster. Determine safe thresholds by benchmarking representative data and **setting SLAs** for latency, CPU, bytes, and partition fan-out.

### Why Not Send a Million IDs and Slice with `LIMIT`?

CQL `LIMIT` caps **returned rows**, not predicate candidates. A list of a million IDs still creates massive request payloads and parsing/binding/coordination overhead. **Reject oversized requests** or use **concurrency-bounded batch/background jobs** when business workflows genuinely must process many IDs.

## 16. Tenant Authorization and Data Safety

In multi-tenant systems, booking IDs might be guessed or leaked across callers. Never assume `IN` alone enforces access control.

For `bookings_by_tenant_day`, the query requires:

```sql
WHERE tenant_id = ?
  AND booking_day = ?
  AND booking_id IN ?
```

Take `tenant_id` from an **authenticated/authorized principal**, not an unverified JSON field supplied by the caller. Also validate `booking_day` permissions/bounds. If results contain personal data, enforce authorization and data minimization before returning responses.

For `bookings_by_id`, where the partition key is only `booking_id`, an `IN` query does not isolate tenants on its own. The service must verify ownership on **every returned record** or move to a data model scoped by tenant in CQL. Never try to patch this by adding `AND tenant_id = ?` on an unindexed regular column where CQL rejects it.

**Avoid logging full lists of UUIDs or customer identifiers unnecessarily.** Usually logging **ID count**, query shape, latency, correlation ID, and permitted tenant metadata is enough.

## 17. Retries, Timeouts, and Fan-Out with Multi-Partition `IN`

A `WHERE booking_id IN ?` request on `bookings_by_id` can make the coordinator work far harder than a single point query. Under load:

1. One slow replica drags out the entire request.
2. The driver hits a timeout and may retry per retry policy.
3. Retrying a multi-partition request can **multiply cluster load**, worsening saturation.
4. Blindly raising timeouts leaves more requests queued, increasing memory and connection pressure.

**Mitigations:**

- Cap ID counts per request/day/tenant according to workload; multi-partition `IN` normally requires stricter caps.
- Keep concurrency and retries bounded and tested; apply backpressure and rate limiting.
- Pick consistency aligned with replication factor and SLAs rather than lowering consistency to "patch" a flawed query model.
- Monitor p95/p99 latency, in-flight requests, retries, read timeouts, CPU/I/O/compaction, and hot partitions.
- When fetching many IDs, benchmark **concurrency-bounded parallel point reads** against a large `IN`, or introduce a dedicated query-driven table.

### Batching Reads Does Not Mean Using CQL `BATCH`

CQL `BATCH` is meant for grouping write mutations, **not speeding up multi-ID `SELECT`s**. "Batch reading" at the application layer means splitting inputs into bounded chunks and running separate read queries. Choose between `IN` and bounded parallel point reads via **measurement**, since the winner depends on partition count, topology, and load.

## 18. Ordering, Missing Results, and Consistency

A request with 20 IDs might return only 17 rows because 3 IDs never existed, were deleted/TTL-expired, or are not yet visible under the read consistency level. That **does not prove the query is broken**.

**Contract questions to define upfront:**

- Return a list containing **only found rows**, or fail if any ID is missing?
- Must the API preserve **input ID order**?
- Must results be sorted **chronologically**? If so, does the schema support it?
- Does the flow require **read-your-writes** under the chosen consistency and topology?
- If rows mutate while reading across partitions, does the caller expect transactional snapshot isolation?

`IN` does not provide **consistent multi-partition snapshots**, and Cassandra has no relational multi-partition JOINs or read transactions. Choose consistency levels per operation against replication factor and business requirements; CL neither preserves input order nor guarantees all requested keys exist.

When an API needs **caller input order**, reorder rows in the service after fetching. When it needs **top N chronologically**, model the table with clustering order and `LIMIT`; never grab 20 arbitrary rows via `IN`, sort them in Java, and call it a global top 20.

## 19. When Not to Use `IN`

| Requirement | Does `IN` Fit? | Alternative to Consider |
| --- | --- | --- |
| 5–20 IDs in **one tenant/day partition** | Usually yes, with validation | `@Query` `IN` on clustering key |
| 1 ID with full key | Usually no `IN` needed | `findById` or `WHERE key = ?` |
| Thousands of IDs across many partitions | High fan-out/tail-latency risk | Bounded parallel reads, batch jobs, or dedicated data model |
| Latest 20 bookings for a tenant | `IN` is the wrong tool | Time-clustered table with `LIMIT` |
| Search by `status` or unindexed regular column | Does not solve it | Query-driven table or evaluated index/SAI |
| Full analytics exports | Unsuitable as one giant `IN` API | Dedicated batch/analytics pipeline |
| Filtering elements inside a `set`/`list` column | `IN` is not "contains" | `CONTAINS` with an appropriate index/access path |
| Exact input ID ordering | Not guaranteed by CQL | Reorder small result set in service |

**Rule:** use `IN` only when **candidate count is strictly bounded**, the query shape is Cassandra-supported, and cost is measured. Replacing several queries with "one CQL query" is not automatically faster.

## 20. Hands-on Walkthrough: From CQL to `@Query`

### Step 1 — Create the Practice Table

In the keyspace selected by your `CqlSession`:

```sql
CREATE TABLE IF NOT EXISTS bookings_by_tenant_day (
    tenant_id uuid,
    booking_day date,
    booking_id uuid,
    created_at timestamp,
    status text,
    total_amount_cents bigint,
    PRIMARY KEY ((tenant_id, booking_day), booking_id)
);
```

### Step 2 — Insert Three Bookings

```sql
INSERT INTO bookings_by_tenant_day (
    tenant_id, booking_day, booking_id, created_at,
    status, total_amount_cents
) VALUES (
    7847cc7a-8a8d-4970-924b-95cd53f8b3a5,
    '2026-11-25',
    6f555d2f-167d-41aa-b6e0-33d0d38ec610,
    '2026-11-25T03:00:00Z',
    'CONFIRMED',
    150000
);

INSERT INTO bookings_by_tenant_day (
    tenant_id, booking_day, booking_id, created_at,
    status, total_amount_cents
) VALUES (
    7847cc7a-8a8d-4970-924b-95cd53f8b3a5,
    '2026-11-25',
    8cd0996a-0c94-4db5-b3db-7a6cce4a0271,
    '2026-11-25T04:00:00Z',
    'PENDING',
    220000
);

INSERT INTO bookings_by_tenant_day (
    tenant_id, booking_day, booking_id, created_at,
    status, total_amount_cents
) VALUES (
    7847cc7a-8a8d-4970-924b-95cd53f8b3a5,
    '2026-11-25',
    19ed48fb-f131-4dd6-bdcb-74ece8e1c6fd,
    '2026-11-25T05:00:00Z',
    'CANCELLED',
    50000
);
```

### Step 3 — Verify `IN` in CQL

```sql
SELECT booking_id, status
FROM bookings_by_tenant_day
WHERE tenant_id = 7847cc7a-8a8d-4970-924b-95cd53f8b3a5
  AND booking_day = '2026-11-25'
  AND booking_id IN (
      8cd0996a-0c94-4db5-b3db-7a6cce4a0271,
      6f555d2f-167d-41aa-b6e0-33d0d38ec610
  );
```

Expect **the two matching bookings**, without any guarantee that they return in the exact order listed in `IN`.

### Step 4 — Read via the Repository

Complete the entity/`BookingKey` from section 4, use `BookingRepository` from section 5, and invoke:

```java
UUID tenantId = UUID.fromString(
    "7847cc7a-8a8d-4970-924b-95cd53f8b3a5");
LocalDate day = LocalDate.of(2026, 11, 25);

List<UUID> ids = List.of(
    UUID.fromString("8cd0996a-0c94-4db5-b3db-7a6cce4a0271"),
    UUID.fromString("6f555d2f-167d-41aa-b6e0-33d0d38ec610"));

List<BookingByTenantDay> found =
    repository.findSelectedInDay(tenantId, day, ids);
```

Assert the **set of returned booking IDs** rather than asserting they arrive in input order. If collection binding throws an error in your version, check repository/driver `IN ?2`/`IN ?` syntax and verify with the typed `BoundStatement.setList` path in section 12—**never concatenate IDs into a raw string**.

### Step 5 — Test Input Validation

Test these cases:

1. Empty list → sends no CQL, returns empty list.
2. One valid ID → returns at most one booking.
3. Two duplicate IDs → queries only one ID after normalization.
4. List containing `null` → rejected.
5. 31 IDs when `MAX_IDS = 30` → rejected before hitting the DAO.
6. Nonexistent ID → does not fabricate a fake row.
7. Unauthorized tenant → rejected by authorization before querying.

### Step 6 — Observe Performance

Measure calls with 1, 5, 10, 20, and 30 IDs (on representative data): p95/p99 latency, payload bytes, returned row counts, and errors/retries. Then, if `bookings_by_id` is available, test multi-partition `IN` with the same ID counts to observe the difference. **Never treat a tiny benchmark as proof of a universal Cassandra threshold.**

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `IN` on an unindexed regular column | Query rejected or triggers wide scan | Design table/index for the access pattern |
| Providing only part of a composite partition key | Fails to route to intended partition | Bind all required partition key components |
| Concatenating value lists into CQL strings | Security risks, type errors, query-shape explosion | Bind `List<UUID>` or driver `setList` |
| Sending `IN ()` with an empty list without guarding | Errors or inconsistent server behavior | Return empty list early without querying |
| Seeing `IN` of 30 IDs with `LIMIT 10` and thinking only 10 keys are read | Misjudges query cost | Cap input list separately from `LIMIT` |
| Assuming `IN` preserves input ID order | Returns results violating API contract | Reorder in Java if required |
| Capping IDs only after deduplication | Huge requests still burn parsing and heap | Cap raw input before deduplication |
| Trusting client-supplied `tenantId` without auth | Cross-tenant data leak | Take tenant from authenticated principal/authz |
| Running huge multi-partition `IN` | Coordinator/replica overload, high p99 | Chunk with bounded concurrency or redesign |
| Adding `ALLOW FILTERING` to force status queries | Unpredictable scan cost | Use a query-driven table or evaluated index |
| Treating `setPageSize(20)` as an ID count cap | Does not cap predicate input size | Cap the collection before calling the driver |
| Auto-retrying multi-partition `IN` after timeouts | Amplifies fan-out load | Control retries, idempotency, and backpressure |

## 22. Self-Check Questions

**Question 1.** Does `List<UUID> bookingIds` in `@Query` with `booking_id IN ?2` mean column `booking_id` must be `list<uuid>`?

<details>
<summary>Suggested Answer</summary>

No. Column `booking_id` remains type `uuid`. `List<UUID>` is the candidate set of values tested by `IN` against that key column.
</details>

**Question 2.** Why can `bookings_by_tenant_day` in section 3 use `booking_id IN ?` once `tenant_id` and `booking_day` are known?

<details>
<summary>Suggested Answer</summary>

Because those two values specify the **full partition key**, while `booking_id` is a clustering column within that partition. This query shape is designed for selecting multiple IDs inside one partition.
</details>

**Question 3.** Is `WHERE booking_id IN ?` on `bookings_by_id` equivalent to a single point lookup?

<details>
<summary>Suggested Answer</summary>

No. Each ID can map to a different partition and replica set. The coordinator may coordinate multiple reads, so you must cap ID count and measure latency/load.
</details>

**Question 4.** If the list is empty, should you automatically drop the `IN` clause and return all bookings for the day?

<details>
<summary>Suggested Answer</summary>

No. In a "fetch selected IDs" API, an empty list means **no IDs were selected**. Returning an empty list without querying prevents accidentally leaking the whole day's data.
</details>

**Question 5.** Why does `LIMIT 10` not replace validating `bookingIds.size() <= 30`?

<details>
<summary>Suggested Answer</summary>

`LIMIT 10` caps **returned rows**, while the `IN` list could still carry hundreds or thousands of candidate keys for the server to evaluate. Input caps must be enforced independently of `LIMIT` and page size.
</details>

**Question 6.** Why must tenant ownership be verified in an API taking a list of IDs?

<details>
<summary>Suggested Answer</summary>

Because a caller might submit IDs belonging to a different tenant. Queries should scope by the authenticated tenant and/or verify ownership on every returned row depending on schema; `IN` does not enforce authorization automatically.
</details>

**Question 7.** How do `IN ?` and `IN (?, ?, ?)` differ when preparing statements?

<details>
<summary>Suggested Answer</summary>

`IN ?` uses **one marker** bound to a collection of values, whereas `IN (?, ?, ?)` uses **three separate markers**. A collection marker keeps the query shape stable as ID count varies, provided your API/version supports it.
</details>

**Question 8.** When should you stop using a large `IN` and change the design?

<details>
<summary>Suggested Answer</summary>

When the ID list is large, fans out across many partitions, p99/timeouts/retries climb, or the lookup becomes frequent and unbounded. Consider concurrency-bounded parallel point reads, batch jobs, or a dedicated query-driven table/index.
</details>

## 23. Key Takeaways

- **`IN` tests membership against multiple candidate values** on a CQL-supported column. It does not mean the column itself is a collection and does not replace partition-key design.
- Use **`@Query` with a bound `List<UUID>`**, such as `booking_id IN ?2`, instead of concatenating inputs into CQL strings. Verify collection binding on your exact Spring Data and driver versions.
- **Single-partition `IN`** has a very different cost profile from **multi-partition `IN`**. Both require strict caps, and multi-partition `IN` is far more prone to coordinator fan-out.
- Protect APIs with **ID count caps, request-byte limits, null/empty validation, deduplication, authorization, rate limits, and concurrency bounds**.
- **Collection input size, CQL `LIMIT`, and driver page size are three independent limits.** `LIMIT` does not make a thousand-ID list cheap.
- **`IN` results do not guarantee input ordering**, and fewer rows may return than requested due to missing data, TTL expiry, deletions, or visibility rules.
- **`CqlSession.prepare` + `BoundStatement.setList`** helps when explicit typed binding control is required; repositories/templates fit well when mapping and fixed query shapes already suffice.
- When queries suffer fan-out, hot partitions, or regular-column filtering, **revisit the data model and benchmark**, rather than reaching for `ALLOW FILTERING` or raising timeouts endlessly.

### References

- [Spring Data for Apache Cassandra – Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data for Apache Cassandra – CqlTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Apache Cassandra Java Driver – Prepared statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – CQL DML](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
