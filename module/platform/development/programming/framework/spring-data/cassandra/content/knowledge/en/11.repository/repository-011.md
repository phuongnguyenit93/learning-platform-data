# Limits of Repositories and Criteria for Using Template

Spring Data Cassandra provides two primary ways to access Apache Cassandra: **Repository** and **`CassandraTemplate`**. Repositories let you write CRUD operations and known queries with minimal code, whereas Template gives direct control over query construction and execution, criteria selection, result limits, and write options. Neither API can automatically fix a table with the wrong partition key or turn Cassandra into a relational database with JOINs, multi-table transactions, and arbitrary offset pagination.

This lesson belongs to the **Repository** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module aims to access Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL queries while working properly within the **distributed data model**: query-driven table design, partition keys, consistency levels, paging, and performance control.

**After this lesson, you will know:**

1. What repositories excel at and the limits of derived queries, `@Query`, and CRUD.
2. When to switch to `CassandraTemplate` and when to drop down to the Java Driver / `CqlSession`.
3. Why "switching APIs" cannot fix queries missing a partition key, hot partitions, or excessive data scans.
4. How to build both a repository and a template service over the same CQL table.
5. How to choose based on **code clarity, flexibility, CQL requirements, paging, consistency, and operational cost**.

## 1. Four Layers of Responsibility: Schema, Mapping, Repository, and Template

```mermaid
flowchart TD
    A["Business service"] --> B["CassandraRepository"]
    A --> C["CassandraTemplate"]
    A --> D["CqlSession / Java Driver when specialized CQL is needed"]
    B --> E["Spring Data mapping + Cassandra infrastructure"]
    C --> E
    E --> F["CqlSession / Java Driver"]
    D --> F
    F --> G["Apache Cassandra: partitions, replicas, consistency"]
    H["CQL schema + partition key"] --> G
```

In the diagram:

- **CQL schema** defines tables, primary keys, partition keys, clustering order, column types, and keyspace replication. It determines which queries can run efficiently.
- **Entity mapping** uses `@Table`, `@PrimaryKey`/`@PrimaryKeyClass`, and `@Column` to link Java objects to CQL tables, columns, and keys.
- **Repository** provides a typed interface with CRUD operations, query methods, and `@Query` for well-known access paths.
- **`CassandraTemplate`** is a data-access API below repositories that builds queries via `Query`/`Criteria`, leverages entity mapping metadata, and specifies per-operation options.
- **`CqlSession`** is the direct Java Driver API. When specialized features are not fully expressed by higher-level abstractions, this is where you drop down to write CQL and control statements/driver behavior.

**Repositories and Templates are not two independent connection systems.** In a properly configured Spring application, both share the Spring Data Cassandra infrastructure and the `CqlSession` managed by the application context. Never open a separate session per repository or per request.

## 2. Where Are Repositories Strong?

Repositories fit well when business logic uses **stable queries tightly coupled to one entity** and query options do not vary wildly.

| Need | Benefit of Using Repository |
| --- | --- |
| Lookup entity by full key | Ready-made `findById`, `existsById`, and familiar CRUD methods |
| Save or delete by entity/key | `save`, `delete`, `deleteById` keep code concise and type-safe |
| Fixed queries | Query methods or `@Query` state intent directly on the interface |
| Simple business services | Easy to mock repositories, readable flow, minimal boilerplate |
| Architectural consistency with Spring Data | Reuses the same entity mapping and conversion rules |

Basic repository example:

```java
public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {
}
```

In this example, `CustomerProfile` must have `@Table`, a `UUID` key, and mapping matching the CQL table. Built-in `findById` is a great convenience, yet it is **only truly meaningful** when the ID type matches the full key and is mapped accurately.

### A Repository Does Not Mean "Every Method Name Is a Good Query"

A method like `findByStatus(String status)` might look reasonable from a SQL mindset, yet in Cassandra **it is only valid/efficient** if the schema and query design support filtering by `status`. If `status` is merely a regular column while the partition key is `customer_id`, a Repository cannot efficiently scan the entire cluster to find every customer with a given status.

**Rule:** start by asking "which CQL table serves this query?", then decide whether to write a repository method or use Template.

## 3. Running Example: Bookings by Customer and Day

Suppose a booking application needs two kinds of operations:

1. View the **50 newest bookings** for a customer on a given day.
2. On an operations screen, pick a **flexible limit** and optionally filter a time range **within the same partition**.

We design the table around the query:

```sql
CREATE TABLE IF NOT EXISTS bookings_by_customer_day (
    customer_id uuid,
    booking_day date,
    created_at timestamp,
    booking_id uuid,
    status text,
    total_amount_cents bigint,
    PRIMARY KEY ((customer_id, booking_day), created_at, booking_id)
) WITH CLUSTERING ORDER BY (created_at DESC, booking_id ASC);
```

| Key Component | Role |
| --- | --- |
| `customer_id` | Part 1 of the partition key |
| `booking_day` | Part 2 of the partition key |
| `created_at` | Clustering column, descending order within partition |
| `booking_id` | Clustering column distinguishing bookings with the same timestamp |

Appropriate query:

```sql
SELECT customer_id, booking_day, created_at,
       booking_id, status, total_amount_cents
FROM bookings_by_customer_day
WHERE customer_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND booking_day = '2026-11-25'
LIMIT 50;
```

Cassandra locates the exact partition and reads rows in clustering order without a full-table scan. Over the exact same data, a query with only `WHERE status = 'CONFIRMED'` is **not guaranteed to work** just because we use a repository or template.

## 4. Preparing Entity Mapping for Both Repository and Template

Composite keys should be explicitly modeled in Spring Data Cassandra:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class BookingKey implements Serializable {

    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "booking_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate bookingDay;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "booking_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID bookingId;

    // Add constructors, getters/setters, equals, and hashCode.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("bookings_by_customer_day")
public class BookingByCustomerDay {

    @PrimaryKey
    private BookingKey key;

    @Column("status")
    private String status;

    @Column("total_amount_cents")
    private Long totalAmountCents;

    // Add constructors and getters/setters.
}
```

This is an **illustrative mapping snippet**, not two complete Java classes: add appropriate methods, `equals`/`hashCode` on `BookingKey`, and entity scanning setup. The CQL schema and annotations must agree on **column names, key ordering, partition/clustering types, and clustering order**.

**Core takeaway:** the exact same entity is shared by both Repository and Template. Switching the API from Repository to Template **does not change the partition key**, does not alter how replicas store data, and does not change the schema.

## 5. Repositories for Fixed Queries: Clear and Concise

A fixed query path can be declared with `@Query`:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface BookingRepository
        extends CassandraRepository<BookingByCustomerDay, BookingKey> {

    @Query("""
        SELECT customer_id, booking_day, created_at, booking_id,
               status, total_amount_cents
        FROM bookings_by_customer_day
        WHERE customer_id = ?0 AND booking_day = ?1
        LIMIT 50
        """)
    List<BookingByCustomerDay> latestFifty(
            UUID customerId, LocalDate bookingDay);
}
```

This is a **fixed query**:

- `latestFifty` clearly expresses application intent and contract.
- CQL reads only a single partition since both `customer_id` and `booking_day` are provided.
- `LIMIT 50` caps the rows returned by this query.
- Spring Data handles mapping results into `BookingByCustomerDay`.

When business logic always needs "the 50 newest bookings for the day", a repository is the cleanest choice. There is no reason to switch to Template merely to rewrite the exact same CQL across more lines of Java.

### Can You Use Derived Queries Instead of @Query?

Spring Data supports query methods derived from method names for supported query shapes. However, with **composite keys**, nested properties (`key.customerId`, `key.bookingDay`), and Cassandra's key-condition rules, long method names can make reading and auditing the CQL harder.

For critical read paths, explicit `@Query` usually helps reviewers verify immediately **whether the full partition key is present**, whether `LIMIT` exists, and what bounds apply. If using derived queries, test the actual generated CQL and rely strictly on Cassandra-supported query shapes; **never treat Spring's ability to parse a method name as proof of an efficient query**.

## 6. First Limit: Repositories Do Not Replace Cassandra Data Modeling

**A repository is a code abstraction, not a query planner that can bypass partition key rules.**

Suppose Product asks to "fetch every booking with `status = 'CONFIRMED'` across all customers this month". `bookings_by_customer_day` is not partitioned by `status` or month; the query below is not an access path designed for this table:

```sql
-- Not an optimized query for the example schema:
SELECT * FROM bookings_by_customer_day
WHERE status = 'CONFIRMED';
```

Writing a repository method named `findByStatus`, using `@Query`, or using `CassandraTemplate` **does not make this query efficient**. Cassandra may reject the key-less request or require suitable indexing/filtering; forcing `ALLOW FILTERING` can trigger unpredictable broad scans.

If this query is important, evaluate:

1. A dedicated query-driven table, such as `bookings_by_status_day` with an appropriate partition key/bucket and sync process.
2. Secondary indexes / SAI when your Cassandra version and workload permit, after assessing selectivity, cardinality, and operational cost.
3. A separate search/analytics engine when flexible cross-partition search or analytics are needed.

**Choosing Repository vs. Template comes after designing the access path**, never before.

## 7. Second Limit: Dynamic Queries Make Repositories Bloated and Hard to Maintain

An operations screen has optional parameters:

- `customerId` and `bookingDay`: required.
- `before`: optional, fetch only bookings before a given timestamp.
- `limit`: caps returned rows, clamped within a safe range.
- `status`: used for display or post-filtering once a suitable data strategy is chosen—never appended to `WHERE` without a supporting access path.

If you create separate repository methods for every combination:

```text
findByCustomerAndDay(...)
findByCustomerAndDayBefore(...)
findByCustomerAndDayLimit(...)
findByCustomerAndDayBeforeLimit(...)
findByCustomerAndDayAndStatus(...)
...
```

the interface grows unwieldy and can hide combinations that yield **invalid CQL**. This is where `CassandraTemplate` with `Query`/`Criteria` shines: query-building logic based on inputs stays encapsulated in a testable service/DAO.

### Template Example: Flexible Clustering Criteria and Limits

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class BookingLookup {
    private final CassandraTemplate template;

    public BookingLookup(CassandraTemplate template) {
        this.template = template;
    }

    public List<BookingByCustomerDay> list(
            UUID customerId, LocalDate bookingDay,
            Instant before, int requestedLimit) {

        int limit = Math.max(1, Math.min(requestedLimit, 100));

        Query query = Query.query(
            Criteria.where("customer_id").is(customerId),
            Criteria.where("booking_day").is(bookingDay)
        );

        if (before != null) {
            query = query.and(
                Criteria.where("created_at").lt(before)
            );
        }

        return template.select(query.limit(limit),
                BookingByCustomerDay.class);
    }
}
```

Meaning:

- Both `customer_id` and `booking_day` predicates are **always present**, pinpointing a single partition.
- `before` filters on the clustering column `created_at` **within that partition**, matching the designed sort order.
- `limit` is capped at 100 under an **illustrative policy**; production caps should align with payload size and SLAs.
- Template uses `BookingByCustomerDay`'s mapping to resolve the table and convert `Row`s into entities.
- Data is still returned in the table's clustering order when the query does not request another valid ordering.

This snippet demonstrates building a dynamic `Query` using common Spring Data Cassandra APIs. Verify against your Spring Data version and write integration tests on a real schema. **Dynamic querying does not mean adding arbitrary `Criteria` freely**: predicates must still obey CQL rules, partition keys, clustering restrictions, and Cassandra indexing limits.

### When Does Template Improve Nothing?

If an API executes a single fixed query already clearly declared on a repository, switching to Template only lengthens code, scatters CQL logic into services, and adds testing overhead with no measurable gain.

**Use Template when flexibility provides real value**, not out of a belief that "Template is always faster than Repository".

## 8. Third Limit: Convenient CRUD Does Not Mean Relational Transactions

Repositories provide `save`, `deleteById`, and `findById`, yet Cassandra has different semantics from relational databases:

| Repository Operation | Accurate Understanding in Cassandra |
| --- | --- |
| `save(entity)` | Typically expresses a key-based upsert; does not guarantee "insert only if absent" by default |
| `deleteById(id)` | Creates a delete/tombstone mutation; does not physically purge from SSTables immediately |
| `findById(id)` | Reads by key and operation consistency level; does not guarantee all replicas synced instantaneously |
| `saveAll(entities)` | Not an automatic multi-partition ACID transaction |
| `count()` or `findAll()` on large tables | May have to process vast amounts of data; never treat as lightweight operations |

**Do not infer from Spring Data API names that Cassandra provides RDBMS-style locking, JOINs, foreign keys, or transactions.**

For example, "create a booking only if no booking with that ID exists" requires evaluating conditional writes/LWT with `IF NOT EXISTS`:

```sql
INSERT INTO bookings_by_customer_day (
    customer_id, booking_day, created_at, booking_id,
    status, total_amount_cents
) VALUES (
    8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae,
    '2026-11-25',
    '2026-11-25T04:00:00Z',
    4200b4ee-6a52-45fa-9530-44c85bd6268f,
    'NEW',
    250000
) IF NOT EXISTS;
```

LWT statements carry consistency/consensus cost and require inspecting `[applied]`. Never assume `repository.save(...)` executes `IF NOT EXISTS` or returns an equivalent conditional write result.

For specialized CQL operations, `CassandraTemplate`, custom repository implementations, or `CqlSession` can express intent more clearly; choose the API level based on the **semantics you must control** and actual support in your Spring Data version.

## 9. Fourth Limit: Result Bounds and Paging Are Not OFFSET

Cassandra does not support large offset pagination like relational SQL. Across many rows, the Driver uses **paging state** to fetch subsequent pages.

### LIMIT and Page Size Have Different Meanings

| Mechanism | Meaning |
| --- | --- |
| `LIMIT 50` in CQL | The query returns at most 50 matching rows total |
| Driver `page size = 50` | One network fetch returns roughly one page of rows; more pages may remain |
| `paging state` | Opaque token used by the driver/Cassandra to resume the same query path |
| SQL-style `OFFSET 50` | Not a natural paging model for Cassandra |

With repositories, Spring Data Cassandra supports paging constructs like `Slice`/`Pageable` depending on API and version, yet continuing to the next page still relies on **paging state** and the query path. Never build an API to "jump straight to page 10,000" by skipping all prior pages.

With `CassandraTemplate` or the Java Driver, you gain fine-grained control over queries, page size, and storing/resuming paging state. Nevertheless, Template **does not remove Cassandra's paging constraints**.

### Multi-Partition Read Scenarios

Suppose you want "the 50 newest bookings over 7 days". If the table buckets by `(customer_id, booking_day)`, the application must read multiple daily partitions and merge them chronologically. A paging state from **one daily partition query** does not automatically turn into a global 7-day cursor.

You can implement this in a service using repositories or templates per bucket, provided you:

1. Cap the maximum number of buckets read in one request.
2. Bound concurrency and the number of CQL requests issued.
3. Track per-bucket pagination state when needed.
4. Merge results in a deterministic order (`created_at` plus tie-breaker key).
5. Bound memory and total bytes returned.

**API selection criterion:** if each screen reads a single partition with a fixed query, a repository is simple. If you must coordinate multiple query shapes/buckets and manage cursors, consider a **query service/DAO** backed by Template or the driver rather than stuffing pagination mechanics into repository method names.

## 10. Fifth Limit: Per-Operation CQL Options

In Cassandra, different operations often need different options:

- **TTL** for data retained only for a bounded duration.
- **Consistency level** aligned with topology, replication factor, and read/write targets.
- **Write timestamp** when the system has a deliberate reason to control timestamps.
- **Conditional statements**/LWT when conditional updates must be enforced.
- **Page size, execution profiles, and timeouts** for query flows with distinct characteristics.

A generic CRUD method does not always expose all of those options cleanly. With Template or the driver, you can use APIs accepting **per-operation options**, while verifying support in your exact version.

Example writing an entity with TTL via Template:

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.InsertOptions;

InsertOptions options = InsertOptions.builder()
        .ttl(Duration.ofDays(7))
        .build();

cassandraTemplate.insert(booking, options);
```

This snippet illustrates `CassandraTemplate.insert` with `InsertOptions` and assumes `booking` is already constructed with valid mapping. TTL governs the logical lifetime of written values; Cassandra still relies on tombstones/compaction to reclaim disk space once expired. Never treat TTL as a guarantee that disk usage drops the exact second expiration hits.

### Switching APIs Does Not Upgrade Consistency Automatically

If an application uses `LOCAL_QUORUM`, switching `repository.findById` to `template.selectOne` does not alter replication factors or consistency guarantees. Check `CqlSession`/driver config, execution profiles, and statement overrides. Choose consistency based on data requirements, not API preference.

## 11. Repository + @Query Remains Valuable When Explicit CQL Is Needed

A common myth is "whenever you need CQL, you must use Template". In reality, Repositories can use `@Query` to run **static parameterized queries**.

Compare:

**Repository + `@Query`:**

```java
@Query("""
    SELECT customer_id, booking_day, created_at, booking_id,
           status, total_amount_cents
    FROM bookings_by_customer_day
    WHERE customer_id = ?0 AND booking_day = ?1
    LIMIT 50
    """)
List<BookingByCustomerDay> latestFifty(
        UUID customerId, LocalDate bookingDay);
```

**`CassandraTemplate`:**

```java
Query query = Query.query(
        Criteria.where("customer_id").is(customerId),
        Criteria.where("booking_day").is(bookingDay)
).limit(50);

List<BookingByCustomerDay> bookings =
        cassandraTemplate.select(query, BookingByCustomerDay.class);
```

Both produce equivalent query paths. In the first case, Repository is **shorter and more self-documenting**. In the second case, the service can append valid clustering conditions, vary limits, or reuse query builders based on inputs. Choose based on real requirements and testability.

### Distinguishing Four Levels of Extension

| Level | Tool | When Appropriate |
| --- | --- | --- |
| 1 | Repository CRUD / derived methods | Simple, fixed, entity-mapped queries |
| 2 | Repository + `@Query` | Fixed CQL that should be explicit and parameterized |
| 3 | Custom Repository / service using `CassandraTemplate` | Dynamic conditions, per-operation options, controlled reusable query logic |
| 4 | `CqlSession` / driver API | Special CQL/statements, driver-specific features, or fine control beyond higher abstractions |

You do not need to pick **one single level** for the entire application. A project can use Repositories for CRUD, Template for dynamic queries, and the direct driver for a few specialized operations.

## 12. Separating Custom Repository Implementations from Business Services

If dynamic querying is shared across multiple services, do not copy-paste identical `Query`/`Criteria` logic into every service. One clean organization is a **custom repository fragment** or query gateway:

```text
BookingController
    |
BookingService (business rules)
    |
    +-- BookingRepository (CRUD, fixed queries)
    |
    +-- BookingSearchGateway (flexible queries)
            |
            +-- CassandraTemplate
            +-- Partition key / limit / paging rules
```

Contract interface:

```java
public interface BookingSearchGateway {
    List<BookingByCustomerDay> list(
            UUID customerId,
            LocalDate bookingDay,
            Instant before,
            int limit);
}
```

Its implementation can use `CassandraTemplate` as in Section 7. If you prefer integrating it into the repository interface via a **repository fragment**, follow Spring Data's naming and registration conventions; Spring will not magically locate an arbitrarily named class under every configuration.

**Benefits of separation:**

- Business services stay free of CQL construction logic.
- You get a single enforcement point for full partition keys and result limits.
- You can test query builders with edge inputs and optional conditions.
- When dropping down from Template to the driver, only the gateway implementation changes.

Avoid turning a gateway into an `execute(String cql)` method accepting arbitrary user CQL. Keep intentional query shapes fixed; bind **data values** as parameters, and draw table/column names strictly from controlled allowlists.

## 13. When Template Still Falls Short: Using CqlSession Purposefully

`CassandraTemplate` and entity mapping cut boilerplate, yet not every driver/CQL feature has a high-level equivalent. Examples:

- Fine-grained control over `PreparedStatement` and `BoundStatement`.
- Working directly with `AsyncResultSet`, paging state, or specific driver options.
- Reading `Row`, `UdtValue`, or `TupleValue` via specialized metadata.
- Inspecting detailed responses of a conditional CQL/LWT statement that higher-level abstraction methods do not return.
- Administrative, schema, or specialized CQL operations that do not fit entity CRUD.

Direct driver example:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement statement = session.prepare("""
    SELECT customer_id, booking_day, created_at, booking_id,
           status, total_amount_cents
    FROM bookings_by_customer_day
    WHERE customer_id = ? AND booking_day = ?
    LIMIT 50
    """);

ResultSet result = session.execute(
        statement.bind(customerId, bookingDay));
```

When using the driver:

1. **Reuse the `CqlSession`** managed by Spring; never create/close sessions per request.
2. Prepare and reuse `PreparedStatement`s for repeated CQL.
3. Bind values rather than concatenating input strings.
4. Own `Row`-to-DTO conversion, request errors, paging, and proper observability.
5. Never assume the driver is automatically faster; **benchmark with identical query shapes, consistency, page sizes, and data**.

Follow the principle of the **lowest necessary abstraction**, rather than dropping to manual CQL just to run a query that a repository already expresses cleanly.

## 14. Decision Matrix: Choosing Repository, Template, or Driver

| Question | Repository | CassandraTemplate | CqlSession / Driver |
| --- | --- | --- | --- |
| CRUD by full ID | **Preferred** | Usable, often unnecessary | Usually excessive boilerplate |
| Fixed, easily parameterized queries | **Preferred**, especially with `@Query` | Reasonable if centralizing query builders | Unneeded if higher abstractions suffice |
| Optional clustering predicates within valid partition key | May cause method explosion | **Well suited** | Consider if specialized statement options are needed |
| Per-operation TTL/options | Some mechanisms, API-dependent | **Well suited** via options APIs | Best for full control |
| Projection/DTO outputs | Supported via query methods/projections | Fits custom mapping/queries | Flexible, manual mapping |
| Cassandra-native paging | `Slice`/paging APIs per version | Can build queries and handle via supported APIs | **Direct control** over paging state |
| Specialized Batch/LWT/CQL | Possible via `@Query` if contract fits | Feature/version-dependent | **Well suited** for specialized semantics/responses |
| Queries missing partition key | **Cannot fix** | **Cannot fix** | **Cannot fix** |
| Topology/replica/consistency control | Relies on driver/session | Relies on driver/session | More direct tuning, still governed by Cassandra |
| CRUD testability and maintainability | Very convenient | Good behind a gateway/DAO | Requires extensive mapping and statement tests |

**Decision formula:**

- Choose **Repository** when the query shape is stable, mapping fits, and operations read cleanly on an interface.
- Choose **Repository + `@Query`** when you want fixed, readable CQL directly on the repository.
- Choose **`CassandraTemplate`** when you have clear drivers such as dynamic predicates, per-operation options, or a reusable query gateway.
- Choose **`CqlSession`** when driver/CQL control exceeds what Repository/Template express and you accept greater mapping/paging/observability responsibility.
- If a query requires wide scans or a different lookup key, **revisit the table design**, not just the Java API.

## 15. Performance: API Choice Matters Less Than Query Shape

Consider an API reading 50 bookings for a customer/day. All three implementations can execute the exact same CQL. Actual latency is far more heavily shaped by:

| Factor | Why It Matters |
| --- | --- |
| Partition key | Can it pinpoint one partition or must it read many? |
| Partition size / hotness | A huge or heavily contended partition loads its replica set |
| Clustering order and `LIMIT` | Does it read only the needed rows in the right order? |
| Tombstones / TTL | Must it scan past many deleted versions/markers before returning live rows? |
| Consistency level / RF | How many replicas must reply; how healthy are network and replicas? |
| Prepared statements and routing | Can the driver resolve routing keys and reuse statements? |
| Page size / payload | How much data and how many network round trips per request? |
| Retries and concurrency | Does load amplify when the cluster slows or a node fails? |
| Mapping / conversion | Does decoding large columns/UDTs/tuples burn application CPU? |

A fair benchmark must **hold CQL, outputs, dataset, RF, consistency, page size, and concurrent load constant** when comparing Repository and Template. Never declare Template faster if you accidentally dropped a filter, projected fewer columns, or tested on a different dataset.

Metrics to watch: client p50/p95/p99 latency, throughput, timeouts/retries, rows and bytes per response, app CPU/heap, node CPU/I/O/compaction, and relevant partition/tombstone stats. Measure **Cassandra query time** separately from **web response serialization time** to pinpoint the real bottleneck.

### Avoid "Optimizing" with findAll and count on Large Data

In Cassandra's distributed model, `findAll()` or `count()` on huge tables can burn immense resources and is unsuitable for online requests. If you need daily/tenant totals, consider summary tables, dedicated pipelines, or precomputed results. Whether using Repository or Template, a full-table scan remains a wide scan.

## 16. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "Template is faster than Repository in all situations." | No. With identical CQL and options, there is no default reason Template would be substantially faster. |
| "Repositories cannot write CQL." | False. `@Query` handles fixed CQL statements cleanly. |
| "Derived methods on any column automatically create fast read paths." | False. Cassandra still requires matching partition keys, indexes, or query shapes. |
| "Calling `save` always means insert-only." | False. Semantics are usually key-based upsert; conditional operations are needed for insert-if-absent. |
| "Once deleted, data vanishes from disk immediately." | False. Cassandra uses tombstones and compaction. |
| "`Pageable` lets you jump to random offsets on any page." | No. Cassandra paging relies on paging state, with constraints different from SQL OFFSET. |
| "Switching from Repository to Template enables table joins." | False. The API does not alter Cassandra's JOIN capabilities or data model. |
| "Use multiple CqlSessions to spread out a hot partition." | False. The partition key determines tokens/replicas; extra sessions do not split a partition. |
| "`ALLOW FILTERING` is a quick fix for a failing query method." | False. It can trigger expensive, data-dependent wide scans. |
| "Raising consistency level turns read-modify-write into a transaction." | False. Consistency levels and conditional updates/LWT are separate mechanisms. |

## 17. Practical Scenario: Picking Tools for Three APIs

### API A: View One Booking by Full ID

The application has a table designed for lookup by `booking_id` and an entity with the matching key. This is classic CRUD: **use Repository** with `findById`, unless explicit driver-specific requirements exist.

### API B: View a Customer/Day's Bookings with Optional Time Cutoff

`bookings_by_customer_day` supports reading by `customer_id`, `booking_day`, and ranges on `created_at`. If there is only one fixed query ("50 newest records"), **Repository + `@Query`** is plenty clear.

If the API allows varying `before`, `limit`, and other valid options, use **`CassandraTemplate` inside a query gateway** to build conditional `Query` objects. Always keep the mandatory partition key and row limits.

### API C: Update Only If Status Has Not Changed

This business flow requires **write-concurrency semantics**, not plain CRUD. Evaluate a conditional write/LWT:

```sql
UPDATE bookings_by_customer_day
SET status = 'CANCELLED'
WHERE customer_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND booking_day = '2026-11-25'
  AND created_at = '2026-11-25T04:00:00Z'
  AND booking_id = 4200b4ee-6a52-45fa-9530-44c85bd6268f
IF status = 'CONFIRMED';
```

If your Repository/Template does not adequately expose conditional update outcomes, use a **custom implementation or driver** to inspect `[applied]`. Business correctness matters more than forcing every operation into a single repository interface.

### Lesson from the Three APIs

Never pick an API out of personal preference and force every operation to fit it. **Classify query shapes and semantics first**, then choose the simplest abstraction that still expresses the behavior accurately:

- CRUD by full ID → Repository.
- Valid fixed query → Repository/`@Query`.
- Flexible bounded query → Template via gateway.
- Conditional writes or driver-specific control → custom DAO/`CqlSession` when needed.

## 18. Checklist When Reviewing a Cassandra Query in Spring

Before choosing Repository or Template, verify:

1. **Was the CQL table designed for this query?** Is the full partition key present?
2. Do predicates on clustering columns obey CQL ordering and restrictions?
3. Does it use `ALLOW FILTERING`, `findAll`, or cross-partition queries without cost assessment?
4. How large can partition size, read/write rate, and tombstone ratio grow?
5. Does the result need **one page** or multiple pages? Is paging state required?
6. Does the statement require specific TTL, consistency level, write timestamp, or conditional semantics?
7. Can a single repository method describe the contract cleanly, or would it explode into method combinations?
8. Does Template genuinely centralize query logic/bounds, or merely make code longer?
9. Is dropping down to `CqlSession` truly necessary for specialized driver APIs?
10. Are there integration tests against a real schema and representative data?
11. Are latency/timeouts/retries tracked and benchmarked at peak load?
12. If introducing a new query shape, have you evaluated creating **another query-driven table**?

## 19. Hands-On Exercise Comparing Repository and Template

**Step 1 — Prepare the schema:** create `bookings_by_customer_day` from Section 3 in a practice keyspace and verify the schema. Never experiment on production data.

**Step 2 — Mapping:** create `BookingKey` and `BookingByCustomerDay` from Section 4, adding constructors, getters/setters, `equals`, and `hashCode`.

**Step 3 — Repository:** run `latestFifty(customerId, day)` from Section 5. Verify a maximum of 50 rows and descending `created_at` order per the table.

**Step 4 — Template:** run `BookingLookup.list(customerId, day, null, 50)` and compare results. Next, pass `before` to fetch rows prior to a timestamp and `requestedLimit = 1000` to verify the code caps it at 100.

**Step 5 — Observe:** enable relevant driver/app metrics; measure p95/p99 and response bytes for the exact same query shape. Never compare performance if one path returns 50 rows and the other returns 500.

**Step 6 — Test a bad query shape safely:** in the practice environment, try writing a query filtering only by `status` without a partition key. Observe the CQL error/constraint; do **not** turn on `ALLOW FILTERING` or scan a huge table just to force it to run.

**Step 7 — Decide:** evaluate which API produces cleaner, more testable code for the fixed query vs. the optional `before` filter; note explicitly that **changing APIs does not change data distribution**.

## 20. Self-Check Questions

**Question 1.** An API only needs `findById` with a valid primary key. Do you need Template to optimize performance?

<details>
<summary>Answer Hint</summary>

Normally no. Repository is the right, concise, clear abstraction. Switch only if a specific requirement cannot be met by the repository after measuring and inspecting the actual query.
</details>

**Question 2.** A repository has `findByStatus`, while the table is partitioned by `customer_id`. Why might the method fail or perform poorly?

<details>
<summary>Answer Hint</summary>

Because Cassandra does not support cluster-wide queries on an arbitrary regular column just from a method name. You need a query-driven table/index or an appropriate search engine.
</details>

**Question 3.** When does `CassandraTemplate` offer clearer benefits than Repository?

<details>
<summary>Answer Hint</summary>

When building dynamic predicates **that still obey partition/clustering rules**, enforcing bounds and per-operation options, or centralizing query logic inside a testable query gateway.
</details>

**Question 4.** Does `repository.save(entity)` guarantee a record is created only if it does not yet exist?

<details>
<summary>Answer Hint</summary>

Not by default. Cassandra normally performs upserts. When insert-if-absent is required, design a conditional write such as `IF NOT EXISTS` and handle the application-level result.
</details>

**Question 5.** Does switching from Repository to Template let you jump to page 10,000 via offset?

<details>
<summary>Answer Hint</summary>

No. Cassandra paging relies on paging state, not random offsets. Design cursor/next-page APIs and preserve matching query state.
</details>

**Question 6.** A fixed-query API uses `@Query`. Is that a sign to switch to Template?

<details>
<summary>Answer Hint</summary>

No. `@Query` is a valid way for repositories to express fixed CQL. Switch when dynamic queries or semantics/driver control exceed what fits cleanly on a repository contract.
</details>

**Question 7.** A query by city is slow because it reads many partitions. Will writing a new entity converter or calling `CqlSession` directly fix it?

<details>
<summary>Answer Hint</summary>

It will not fix the root cause. Re-evaluate the data model, partition key/indexes, and a city-keyed query table; converters and sessions only change the access/mapping layer.
</details>

## 21. Key Takeaways

- **Repository is a strong default for CRUD and fixed queries**, especially when `@Query` keeps CQL explicit.
- **`CassandraTemplate` helps when dynamic conditions or fine-grained operation options are needed**, yet does not make Cassandra forget partition keys, clustering, and paging rules.
- **`CqlSession` is the driver-level choice** when controlling CQL/statements/responses beyond Spring Data abstractions; it carries greater mapping and observability responsibility.
- **`save` generally means upsert and `delete` creates tombstones**, without multi-partition relational SQL transactions by default.
- **LIMIT, page size, and paging state differ**. Never apply large-OFFSET thinking when designing Cassandra APIs.
- **Data model and query shape accuracy matter far more than API choice.** Measure latency, retries, partition sizes, tombstones, and replica load on representative datasets.
- **Hybrid architectures are normal:** repositories for standard operations, templates for flexible query gateways, and the driver for specialized CQL.

### References

- [Spring Data for Apache Cassandra – Repository support](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html)
- [Spring Data for Apache Cassandra – Query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Object mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/index.html)
