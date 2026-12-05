# Mapping Query Results to Non-Entity Types

In **Spring Data Cassandra**, a table may hold many columns to support writes and multiple access paths, yet each screen usually needs only **a subset of the data**. For instance, an order list page may need `order_id`, status, and amount—not the full metadata, notes, or detailed payload. Reading the full entity and returning it directly from an API can cause unnecessary data loading, tightly couple the API contract to the storage layout, and inadvertently expose internal fields.

**Projection** and **DTO (Data Transfer Object)** techniques map query results into **Java types other than the entity**. In the **Projections and Pagination** chapter, this lesson focuses on choosing between repository interface projections, DTOs/records, and `RowMapper` with `CqlTemplate`; how to select columns in CQL; and how projections interact with partition keys, clustering order, paging, and Apache Cassandra performance.

## 1. Distinguishing entities, projections, and DTOs

| Concept | Purpose | Typical data |
| --- | --- | --- |
| **Entity** | Maps a Cassandra table's data, including primary key and domain columns | `OrderById` with `orderId`, `tenantId`, `statusCode`, `totalMinor`, `metadata` |
| **Interface projection** | Exposes a subset of entity properties via an interface implemented by Spring Data | `OrderCardView` declaring the needed getters |
| **DTO/record** | Concrete data type, typically used as a read-only result or an API boundary contract | `OrderCard(UUID, String, Long)` |
| **RowMapper** | Converts a Java Driver `Row` into a Java type using developer-defined rules | `Row -> OrderCard` |

A projection is not a "new table", does not alter the CQL schema, and does not automatically make a query efficient. It only changes **the shape of data leaving the data-access layer**. To actually save bandwidth, the CQL statement must also **select only the required columns**.

```mermaid
flowchart TD
    Q["Query contract: ID, list, next page"] --> CQL["SELECT required columns / WHERE on valid key"]
    CQL --> D[("Apache Cassandra")]
    D --> R["Java Driver Row"]
    R --> RM["Spring Data mapping / repository projection"]
    R --> MAN["CqlTemplate + RowMapper"]
    RM --> VIEW["Interface projection"]
    MAN --> DTO["DTO / Java record"]
    VIEW --> S["Service: authorization check, domain interpretation"]
    DTO --> S
    S --> API["Client response"]
```

**Do not confuse two kinds of optimization:** (1) reducing the number of columns/rows **returned**, and (2) reducing the number of **partitions read**. Projections can help with the first goal when CQL selects fewer columns, but they **do not change the partition key** to solve the second.

## 2. Example 1: ID lookup table and the order card screen

Suppose the application needs to look up an order by UUID. Simple table design:

```sql
CREATE TABLE orders_by_id (
    order_id       uuid PRIMARY KEY,
    tenant_id      text,
    customer_name  text,
    status_code    text,
    total_minor    bigint,
    metadata       map<text, text>,
    internal_notes text
);
```

`order_id` is the partition key. Querying with `WHERE order_id = ?` is a well-scoped point lookup, whereas `WHERE status_code = ?` on this table **does not automatically become a good read path**. If you need lists by tenant/status, you must define another access pattern or evaluate an appropriate index.

The entity can be mapped as follows:

```java
import java.util.Map;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("tenant_id")
    private String tenantId;

    @Column("customer_name")
    private String customerName;

    @Column("status_code")
    private String statusCode;

    @Column("total_minor")
    private Long totalMinor;

    @Column("metadata")
    private Map<String, String> metadata;

    @Column("internal_notes")
    private String internalNotes;

    public OrderById() {}

    public UUID getOrderId() { return orderId; }
    public String getTenantId() { return tenantId; }
    public String getCustomerName() { return customerName; }
    public String getStatusCode() { return statusCode; }
    public Long getTotalMinor() { return totalMinor; }
    public Map<String, String> getMetadata() { return metadata; }
    public String getInternalNotes() { return internalNotes; }

    // Add constructors/setters if the project's write model requires them.
}
```

Using `Long` instead of `long` preserves the **amount not yet present** (`null`) state for legacy records. `internal_notes` is stored for internal operations and has no reason to appear on every screen or response.

### Output contract

An order card only needs:

```java
import java.util.UUID;

public record OrderCard(
        UUID orderId,
        String statusCode,
        Long totalMinor) {
}
```

`OrderCard` is a **read model**: it is not annotated with `@Table` or `@PrimaryKey` and must not be passed as an entity to `save`. Omitting `internalNotes` is good data hygiene, but it **does not replace access control**: the service must still verify that the tenant/user is allowed to read the order.

## 3. Approach A: Interface-based projection in a repository

Spring Data supports declaring interface-based projections whose getters match entity properties:

```java
import java.util.UUID;

public interface OrderCardView {
    UUID getOrderId();
    String getTenantId();
    String getStatusCode();
    Long getTotalMinor();
}
```

Here `getTenantId()` serves **authorization checks in the service**, without necessarily appearing in the client response. Instead of serializing the projection proxy directly to JSON, the service can validate the tenant and convert it into an `OrderCard` containing only public fields.

Illustrative repository:

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    Optional<OrderCardView> findCardByOrderId(UUID orderId);
}
```

`findCardByOrderId` is a **query method with a descriptive `Card` subject before `By`**; Spring Data parses the `OrderId` predicate from the entity's `orderId` property. Because the return type is `OrderCardView`, Spring Data can produce a projection instead of requiring the service to handle the full `OrderById`.

Usage example:

```java
import java.util.Optional;
import java.util.UUID;

public Optional<OrderCard> findCardForTenant(
        OrderByIdRepository repository,
        UUID orderId, String authenticatedTenant) {

    return repository.findCardByOrderId(orderId)
            .filter(view -> authenticatedTenant.equals(view.getTenantId()))
            .map(view -> new OrderCard(
                    view.getOrderId(),
                    view.getStatusCode(),
                    view.getTotalMinor()));
}
```

Here, if the tenant does not match, the API can enforce a policy that avoids disclosing the order's existence. **Never take `authenticatedTenant` from an arbitrary client-supplied field**; that value must be derived from a trusted authentication/authorization context.

### 3.1. Closed projections and the scope of columns actually read

An interface whose getters match entity properties, like `OrderCardView`, is an example of a **closed projection**. On datastores and Spring Data versions that support projection optimization, the framework can use property metadata to reduce the data fetched. However, **you must not infer from the return type alone that CQL definitely `SELECT`s only four columns**: optimization depends on the store, version, and query shape.

To prove payload savings, you must **inspect the actual CQL** generated by the repository. If the query still uses `SELECT *`, the driver still receives every column requested by CQL, even though the interface exposes only a few getters.

### 3.2. Explicit projection via `@Query`

When you need control over the CQL projection, you can declare a dedicated query method:

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.Query;

// Declared inside OrderByIdRepository.
@Query("SELECT order_id, tenant_id, status_code, total_minor " +
       "FROM orders_by_id WHERE order_id = ?0")
Optional<OrderCardView> findCardSelected(UUID orderId);
```

The CQL statement selects only the needed columns and includes the partition key. Mapping the result of a `@Query` returning an interface projection must be **integration-tested on the Spring Data Cassandra version in use**; pay particular attention to column-to-Java property naming rules (`status_code` to `statusCode`), constructors, and custom converters.

This snippet is a declaration **inside the repository interface**, not a standalone Java method in a source file. If the system requires complex mapping rules, `CqlTemplate` with `RowMapper` in Section 5 is a more transparent option.

## 4. Approach B: DTO/class-based projections

A DTO can be a Java `record`, an immutable class, or a class with a suitable constructor. Unlike an interface projection, a DTO holds **concrete values**, making serialization, validation, and passing across application layer boundaries straightforward.

With constructor-based projections, Spring Data can rely on **constructor parameter names and entity metadata** to map certain DTO types in supported cases/versions. Because specific projection capabilities vary by store, do not assume every record whose field names match columns will automatically map from any `@Query`.

For `OrderCard`, two easy-to-control strategies are:

1. **Repository returns an interface projection**, and the service constructs `new OrderCard(...)`.
2. **`CqlTemplate` with `RowMapper`**, mapping each `Row` directly to `OrderCard` without relying on constructor rewriting or entity metadata.

| Option | Pros | Trade-offs |
| --- | --- | --- |
| Repository interface projection | Less boilerplate, uses entity property names, integrates with query methods | Must verify generated CQL and projection limitations in the specific version |
| Repository -> DTO in service | Clear API boundary; easy authorization checks and data transformation | Extra Java conversion step; may still read many columns from Cassandra |
| `CqlTemplate` -> DTO via `RowMapper` | Exact control over `SELECT` columns, nulls, and conversion rules | Must maintain CQL and `RowMapper` manually |
| `CassandraTemplate` -> entity -> DTO | Reuses existing mappings/converters and `Query` abstractions | If reading full entities, DTO conversion alone does not shrink the payload |

**Never treat a DTO as an entity just to reuse `CassandraRepository.save`.** In particular, an object loaded with only a few columns and missing the rest is unsafe to write back as a full row; absent fields may be written as `null` or cleared depending on the write semantics and configuration.

## 5. Approach C: `CqlTemplate` and `RowMapper` mapping directly to a record

For an explicit CQL query, `RowMapper` converts each Java Driver `Row` into any target type. Example:

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public final class OrderCardReader {
    private final CqlTemplate cql;

    public OrderCardReader(CqlTemplate cql) {
        this.cql = cql;
    }

    public Optional<OrderCard> findCard(
            UUID orderId, String authenticatedTenant) {
        if (orderId == null || authenticatedTenant == null
                || authenticatedTenant.isBlank()) {
            throw new IllegalArgumentException("Invalid input");
        }

        SimpleStatement statement = SimpleStatement.builder(
                "SELECT order_id, tenant_id, status_code, total_minor " +
                "FROM orders_by_id WHERE order_id = ?")
                .addPositionalValue(orderId)
                .build();

        List<OrderCard> cards = cql.query(statement, (row, rowNum) -> {
            String tenantId = row.getString("tenant_id");
            if (!authenticatedTenant.equals(tenantId)) {
                // Example rejecting data from crossing the application boundary;
                // production should apply a consistent error/404 policy.
                throw new SecurityException("Access denied");
            }

            Long amount = row.isNull("total_minor")
                    ? null : row.getLong("total_minor");

            return new OrderCard(
                    row.getUuid("order_id"),
                    row.getString("status_code"),
                    amount);
        });

        return cards.isEmpty() ? Optional.empty() :
                Optional.of(cards.get(0));
    }
}
```

This is an example of **reading a single partition by UUID**. CQL selects exactly four columns; `RowMapper` decides how to handle `null` and the type of each field. In a real system, move authorization enforcement to a consistent policy layer rather than throwing `SecurityException` directly inside the mapper as shown in this illustration.

### 5.1. Why must you check `row.isNull()`?

`total_minor bigint` may be absent on older rows. The primitive getter `row.getLong("total_minor")` cannot cleanly represent null with a Java `long`; check `row.isNull` first and assign a `Long`:

```java
Long amount = row.isNull("total_minor")
        ? null : row.getLong("total_minor");
```

Do not turn missing values into `0` if the business logic distinguishes "unknown" from "exactly zero". For reference columns like `String`, `row.getString(...)` can return `null` when a cell has no value, so define any fallback at the domain layer.

### 5.2. Column names must match the CQL projection

With `RowMapper`, the names passed to `row.getUuid("order_id")` and `row.getString("status_code")` are the **column names/labels** present in the result set. If CQL does not `SELECT total_minor`, calling `row.getLong("total_minor")` fails because the column does not exist in the result metadata—a different error from a column that exists with a `null` cell.

If you use an alias in CQL, `RowMapper` must read the exact alias. If a column is renamed during a migration, update `SELECT`, the mapper, and tests together; schema/codec errors should never be masked as empty values.

### 5.3. Using `CqlTemplate` does not imply prepared statements

A `SimpleStatement` with bind values keeps parameters separate from CQL syntax. It does not mean the query **has been prepared and cached** via `CqlSession.prepare()`. For high-frequency read paths, you can use `PreparedStatement`/`BoundStatement` and pass the statement to a supporting API, while properly managing lifecycle and driver configuration.

Never concatenate `orderId`, status values, or user input into CQL strings. **Table and column names stay fixed**, while filter values are bound by type.

## 6. Example 2: reading a list without returning heavy payloads

Suppose the application also has a screen for "the 20 most recent orders for a tenant on a UTC day". You need a table dedicated to the **list query**:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id      text,
    order_day      date,
    created_at     timestamp,
    order_id       uuid,
    customer_name  text,
    status_code    text,
    total_minor    bigint,
    internal_notes text,
    PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

This is a **dedicated read model** for the tenant-and-day access pattern. The system can write data to both `orders_by_id` and `orders_by_tenant_day`, trading write amplification and reconciliation needs for the ability to query along two paths without scanning the whole cluster.

The list query selects only four columns:

```sql
SELECT created_at, order_id, status_code, total_minor
FROM orders_by_tenant_day
WHERE tenant_id = ? AND order_day = ?
LIMIT 20;
```

The `SELECT` excludes `customer_name` and `internal_notes`. `created_at` and `order_id` are kept in the result because they are **clustering keys**, useful for row identity and pagination cursors.

Defining the DTO:

```java
import java.time.Instant;
import java.util.UUID;

public record DayOrderItem(
        Instant createdAt,
        UUID orderId,
        String statusCode,
        Long totalMinor) {
}
```

Querying with `CqlTemplate`:

```java
import java.time.LocalDate;
import java.util.List;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public List<DayOrderItem> latestInDay(
        CqlTemplate cql, String authorizedTenant, LocalDate day) {

    if (authorizedTenant == null || authorizedTenant.isBlank()
            || day == null) {
        throw new IllegalArgumentException("Missing partition key");
    }

    SimpleStatement statement = SimpleStatement.builder(
            "SELECT created_at, order_id, status_code, total_minor " +
            "FROM orders_by_tenant_day " +
            "WHERE tenant_id = ? AND order_day = ? LIMIT 20")
            .addPositionalValues(authorizedTenant, day)
            .setPageSize(20)
            .build();

    return cql.query(statement, (row, rowNum) ->
            new DayOrderItem(
                    row.getInstant("created_at"),
                    row.getUuid("order_id"),
                    row.getString("status_code"),
                    row.isNull("total_minor")
                            ? null : row.getLong("total_minor")));
}
```

Here, `authorizedTenant` must be a tenant already verified by the service. `LocalDate day` must follow **the exact same UTC/bucket rule** as the writer. The driver page size is set to 20 for illustration, but because CQL already specifies `LIMIT 20`, the total rows returned by this query is also at most 20; `setPageSize(20)` **does not create a "second HTTP page"**.

### Why can't a DTO fix a flawed query?

A DTO with just two properties still cannot make the following statement a valid read path:

```sql
-- Missing tenant_id and order_day from the partition key.
SELECT order_id, status_code
FROM orders_by_tenant_day
WHERE status_code = 'PAID';
```

This is an **access pattern** problem, not a result-mapping problem. If a screen needs paid orders across many tenants/days, design a table for that criterion or evaluate an index compatible with your Cassandra version, data distribution, and performance requirements.

## 7. Practical impact: reducing columns differs from reducing partitions

Suppose a row has 8 KiB of payload/internal notes while the card data is roughly 100 bytes. Reading 20 rows can make a large difference in **data volume transferred to the application** when selecting only the card columns instead of `SELECT *`.

However, there are three cost layers:

| Cost layer | What projection helps with | What it does NOT help with |
| --- | --- | --- |
| Network and Java mapping | With explicit column `SELECT`, reduces bytes returned and fields mapped | If CQL still runs `SELECT *`, an interface projection may not reduce bytes |
| API response object size | DTO/record shapes the response and limits exposed fields | Does not automatically alter access rights or data semantics |
| Partition routing and row reads | CQL targeting one partition with a valid key is a clean read path | Projections do not reduce partition count if a query fans out `B * S` |

These numbers only illustrate the trend; overhead, compression, protocol framing, partition size, and Cassandra execution all affect actual byte counts and latency. Measure `p95/p99`, bytes read/response, row count, and partition count rather than drawing conclusions from the number of Java fields.

**Put projection after query design:** first choose the partition key and clustering order for the use case, then pick the columns returned in the result. Reversing that order often yields a tidy DTO over a query that still scans too much data.

## 8. Combining projections with pagination

A list API typically needs both a **compact data type** and a **mechanism to advance to the next page**. These two concerns are independent:

- **Projection:** Which fields does each returned row contain?
- **Pagination:** Where does the next read start, how many rows does it fetch, and in what order?

With `orders_by_tenant_day`, Cassandra sorts by `created_at DESC, order_id DESC` within **one partition**. `LIMIT 20` fetches at most 20 rows in one read; it **does not create an offset**. Never try to emulate `OFFSET 10000` by reading and discarding 10,000 rows for a single request.

### 8.1. Cassandra paging state

The Java Driver supports paging state to resume a query without offsets. If you want to expose a cursor to an API, the service must manage:

1. **Identical CQL and parameters** when resuming: tenant, day, filters, and ordering must remain unchanged.
2. **Bounded/controlled state:** do not trust a client-tampered cursor; sign/encrypt it and bind it to the user's tenant/permissions, handling invalid or expired state cleanly.
3. **Avoid loading the entire result unintentionally:** a `CqlTemplate.query(...)` call returning a `List` can consume the full result set permitted by the query/driver, even though multiple driver fetch pages occur underneath. To control **each HTTP page**, use an API that supports page-by-page/async reading and extracts paging state properly.
4. **Consistency under concurrent writes:** paging across multiple points in time does not create an atomic snapshot; new or modified rows can affect the result sequence.

Never pass raw paging state out as an unrestricted access token. In multi-tenant systems, tokens must be bound to the exact request and authenticated permissions.

### 8.2. Cursors using clustering keys

Another option is keyset pagination: keep the **last row's key pair** `(created_at, order_id)`, then query subsequent rows in clustering order. Keeping only `created_at` causes **duplicates or skipped rows** when multiple orders share the same millisecond.

Constructing the continuation predicate must align with clustering column constraints, `DESC` ordering, and tuple comparison support in your Cassandra version; verify the exact CQL before implementing. Do not assume relational SQL syntax like `WHERE created_at < ? OR order_id < ?` works verbatim in Cassandra.

Because `DayOrderItem` retains both `createdAt` and `orderId`, the DTO provides enough information to construct a cursor without reverting to the full entity.

### 8.3. Multiple partitions do not give free global ordering

If a request asks for "the 20 newest orders across 30 days", the service may have to read multiple `(tenant_id, order_day)` partitions and merge the sorted results. An `ORDER BY` inside a single partition does not create a global order across 30 partitions. A projection shrinks each fetched row's size, yet **does not eliminate fan-out, tail latency, or merging work**.

If this is a very hot API, consider a read model for a recent feed, restrict the date range, or adjust the bucket strategy for predictable cost.

## 9. Nulls, data types, and schema evolution

Mapping to non-entity types readily exposes type and historical-data issues:

- **Null values:** use `Long` when `total_minor` may be absent; do not implicitly coerce it to `0`.
- **Timestamps:** CQL `timestamp` maps to `Instant` in Java Driver 4 with millisecond precision; if used in a cursor, preserve the exact value read rather than recomputing it.
- **UUIDs:** `uuid` and `timeuuid` have different semantics; `Row.getUuid` returns a `UUID`, while writes must match the column type.
- **Column names:** a `statusCode` property in entity mapping may correspond to CQL column `status_code`; raw `RowMapper` code must use the result set's column label.
- **New columns:** `ALTER TABLE ADD` leaves older rows without values; DTOs and services must support the transition period.
- **Dropped columns:** if `SELECT` still references a dropped column, the query fails with a CQL error; it is not a normal `null`.
- **Custom converters:** Spring Data entity mapping and a raw `RowMapper` do not automatically share the same converter registry. When using custom value objects or enums, `RowMapper` must interpret values according to the corresponding rules.

A dangerous mistake is reading an entity **missing some columns**, modifying one field, and saving the whole entity back. If unloaded fields hold `null`, a save operation can overwrite or delete existing data depending on write semantics. **Read-only DTOs/records** establish a clear boundary: never use them to represent records eligible to be written back to Cassandra.

## 10. Security and API response separation

Projections lower the risk of accidentally returning an entire entity, but they are not an authorization layer:

1. **Enforce tenant scope from the use case.** If the table's partition key is only `order_id`, the service must verify ownership before returning data; when tenant-scoped lookups are the primary read path, consider a table whose partition key includes `tenant_id`.
2. **Never serialize a projection proxy directly** if it includes internal getters like `getTenantId()`. Convert to a public response DTO after the authorization step.
3. **Do not log raw payloads** to diagnose mapping errors when they contain sensitive data; log table/column names and permitted keys per policy.
4. **Do not use DTOs to enforce Cassandra access permissions.** Access control, authentication, and data policies must be enforced at the appropriate layers.
5. **Select only required columns:** reduces internal fields crossing the network and application heap, though it must not be treated as the sole mechanism protecting sensitive data.

## 11. Testing: verifying both results and CQL statements

A useful test suite needs a test Cassandra instance with the corresponding schema, because unit-testing `new OrderCard(...)` does not prove a repository projection or `RowMapper` works.

| Test case | What to verify |
| --- | --- |
| Interface projection on repository | Getter names match properties; values are accurate; runs on the actual Spring Data version |
| `@Query` selecting a subset of columns | CQL actually selects the intended columns; projection mapping works |
| `CqlTemplate` -> DTO | `RowMapper` reads the right column names/types and never accesses missing columns |
| Legacy rows with `total_minor = null` | Reads `null` properly without silently turning it into `0` |
| Cross-tenant access | No internal information leaks into the response |
| `orders_by_tenant_day` within same millisecond | `created_at` + `order_id` preserves deterministic tie-breaking order |
| Multiple days/buckets | Service does not assume a single partition holds all data |
| Next page | No duplicates or omissions on a static dataset; cursor is bound to the request |
| Schema/codec/timeout errors | Categorized distinctly rather than turning every failure into an empty result |
| `SELECT *` vs. explicit-column projection | Measure bytes, p95/p99, and actual partition count |

To evaluate optimization, **observe the generated CQL**, not just the repository's return type. If a projection method still reads the full heavy payload, having fewer getters does not prove less data was transferred. Conversely, a CQL query selecting only four columns without a partition key can still be invalid or very expensive.

## 12. Common mistakes

| Mistake | Problem | How to fix |
| --- | --- | --- |
| Returning entities directly as JSON | Exposes internal fields; couples API to schema | Define an independent response DTO |
| Assuming `OrderCardView` always shrinks CQL `SELECT` | Repository may still `SELECT` all columns | Inspect CQL or use `@Query`/explicit-column `RowMapper` |
| `SELECT` omits a column that the mapper still reads | Getter on `Row` fails to find the column | Keep CQL projection and `RowMapper` in sync |
| DTO declares primitive `long` for a nullable column | Loses ability to distinguish missing data | Use `Long` and explicit validation |
| Saving back an entity loaded with partial columns | Risk of clearing/overwriting unloaded fields | Never use partial entities for full-row updates |
| Returning only `status_code` when pagination is needed | Missing clustering keys to build a cursor | Retain ID and ordering key fields in the DTO |
| Filtering on a non-key column just because the DTO has it | Query still lacks a valid access path | Design schema around queries or evaluate a valid index |
| Using `LIMIT` as a page number, or emulating `OFFSET` | Unpredictable read costs | Use paging state or an appropriate keyset cursor |
| Skipping auth checks because the DTO lacks secrets | Can still leak existence or status of another tenant's orders | Enforce authorization in the service and/or tenant-scoped keys |
| Ignoring consistency/timeouts | Results may fail or miss expected freshness | Pick CL per contract and handle errors explicitly |

## 13. Pre-deployment checklist

1. **Lock down the access pattern:** lookup by ID or list by tenant/day; know the complete partition key.
2. **Choose output fields:** separate internal fields, UI fields, and fields needed for paging/cursors.
3. **Pick the approach:** interface projection when repository integration fits; DTO + `RowMapper` when strict control over CQL and types is needed.
4. **Verify CQL:** use explicit `SELECT` when reducing load is the goal; inspect auto-generated queries instead of guessing.
5. **Nulls and legacy rows:** nullable Java types and converters/RowMappers that handle historical data.
6. **No partial-entity writes:** keep read models/DTOs isolated from full write paths.
7. **Plan pagination:** retain clustering keys and deterministic ordering; avoid offsets and unbound tokens.
8. **Enforce security:** verify authenticated tenant; keep internal getters out of response DTOs.
9. **Measure in a representative environment:** p95/p99, partition count, row count, bytes, timeouts, and consistency.
10. **Test round-trips and query shape:** do not stop at pure Java mapper unit tests.

## 14. Scenario exercises

**Exercise A.** A repository returns `OrderCardView` containing only `getStatusCode()`, but CQL tracing shows `SELECT * FROM orders_by_id WHERE order_id = ?`. Can we conclude network traffic was reduced?

**Hint:** No. The projection restricts which Java properties are exposed, yet the query still requests every column. If the goal is shrinking the payload, use explicit column selection in CQL or a verified optimization mechanism, then measure bytes transferred.

**Exercise B.** An API needs the 20 latest orders in a day, but the DTO has only `statusCode` and `totalMinor`. Fetching the next page relies on `created_at, order_id`. What is the DTO missing?

**Hint:** It lacks the clustering key fields needed for a cursor with a deterministic tie-breaker. You may return an opaque cursor token separately, yet the query layer must still retain both keys in its paging logic.

**Exercise C.** V1 data does not have `total_minor`. `RowMapper` calls `row.getLong("total_minor")` and returns a DTO with `long totalMinor`. Is this safe enough for business logic?

**Hint:** No. Check `row.isNull("total_minor")` and use `Long`; handle missing amounts explicitly in the business layer instead of silently turning them into `0`.

**Exercise D.** You read `orders_by_tenant_day` with CQL selecting only `order_id, status_code`, convert it into an `OrderById`, and call `save` to update the status. What is the risk?

**Hint:** Many unloaded fields on the entity will be `null`; saving the full entity can alter or clear fields you did not intend to touch. Use a targeted `UPDATE` on the appropriate table with full keys and verified write semantics.

**Exercise E.** A service returns a cleanly structured DTO, but executes `WHERE status_code = 'PAID'` on a table partitioned by `(tenant_id, order_day)`. Does the projection make the query efficient?

**Hint:** No. First you need a valid access path for querying by status: a dedicated read-model table or a thoroughly evaluated index; a DTO does not alter partition routing.

## Conclusion

**Mapping query results to non-entity types** lets Spring Data Cassandra return data tailored to each use case, reduces API coupling to storage layouts, and creates opportunities to shrink payloads. **Interface projections** are convenient with repositories; **DTOs/records combined with `CqlTemplate` and `RowMapper`** give explicit control over CQL columns, types, and nulls. `CassandraTemplate` remains appropriate when you want entity mapping followed by intentional conversion.

Follow the sequence: **design query and partition key -> select required columns -> map to projection/DTO -> preserve cursor metadata -> verify authorization, nulls, and consistency -> measure bytes and latency**. Projections organize output data; ultimate performance and correctness still rest on schema design, CQL, paging, and Apache Cassandra operations.
