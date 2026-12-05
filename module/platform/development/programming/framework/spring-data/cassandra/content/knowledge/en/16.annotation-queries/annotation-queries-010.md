# Controlling Dynamic Table or Column Names with Allowlists in @Query

In **Spring Data Cassandra**, the `@Query` annotation declares explicit CQL for a repository method. Developers routinely use bind markers `?0`, `?1` to pass values into `WHERE` conditions. Yet when business requirements let users "pick a data table," "choose displayed columns," or "choose sort order," there is a fundamental boundary: **bind markers represent data values only—never table names, column names, keyspaces, or CQL syntax fragments**.

If an application concatenates strings from an HTTP request directly into CQL syntax, it risks hitting the wrong table, leaking unauthorized data, generating invalid statements, or opening **CQL injection**. The right solution is an **allowlist**: restrict choices strictly to tables, columns, and query templates approved in code, while continuing to bind data values such as UUIDs, dates, statuses, and limits through the driver.

This lesson belongs to the **`@Query` Queries** chapter of the `SPRING_DATA_CASSANDRA` module. It covers separating data from identifiers, safely picking among multiple fixed `@Query` methods, using enums and `CqlOperations` when choosing queries at runtime, enforcing authorization boundaries, and preserving query-driven table design, partition keys, clustering keys, consistency, paging, and distributed Cassandra performance.

> **Core Rule:** Allow callers to **select from approved CQL structures**, never grant untrusted input control over table names, column names, or query clauses.

## 1. `@Query` Contains Predeclared CQL

A repository method reading orders by customer and month:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository
        extends CassandraRepository<OrderByCustomerMonth, CustomerMonthOrderKey> {

    @Query("SELECT * FROM orders_by_customer_month " +
           "WHERE customer_id = ?0 AND bucket_month = ?1 LIMIT 20")
    List<OrderByCustomerMonth> recentOrders(
        UUID customerId,
        LocalDate bucketMonth
    );
}
```

In this example:

- `orders_by_customer_month` is a table name **hardcoded by the developer** in CQL.
- `customer_id` and `bucket_month` are **fixed** column names.
- `?0` and `?1` bind **business values** from the two Java parameters positionally.
- `LIMIT 20` caps the total returned rows, not the driver's fetch page size.

Java annotations require compile-time constant strings. While Spring Data supports expression evaluation in certain versions, **never use an expression mechanism to let client input determine identifiers**. For a small set of tables, declare each reviewed query explicitly.

Note that `@Query` does not automatically make a query efficient: Cassandra still requires CQL aligned with primary keys, clustering, and topology. A query can be valid Java syntax yet fail or perform poorly on the database.

## 2. Distinguishing Bind Values from CQL Identifiers

| CQL Element | Example | Can a Bind Marker `?` Replace It? |
|---|---|---|
| Partition key value | UUID for `customer_id` | **Yes** |
| Bucket value | Date for `bucket_month` | **Yes** |
| Comparison value | `state = ?`, `placed_at >= ?` | **Yes** |
| Write value | `SET total_minor = ?` | **Yes** |
| Some limit values | `LIMIT ?` when driver/CQL supports it | **Yes** |
| Table name | `orders_by_customer_month` | **No** |
| Keyspace name | `shop_prod` | **No** |
| Column name | `customer_id`, `state` | **No** |
| `SELECT` column list | `order_id, state` | **No** |
| Sort column | `ORDER BY placed_at` | **No** |
| Keywords and CQL clauses | `DESC`, `ALLOW FILTERING` | **No** |

Two invalid examples:

```sql
-- Cannot bind a table name.
SELECT * FROM ? WHERE customer_id = ?;

-- Cannot bind a column name for ORDER BY.
SELECT * FROM orders_by_customer_month
WHERE customer_id = ? AND bucket_month = ?
ORDER BY ? DESC;
```

When `session.prepare(...)` runs, Cassandra parses a **fixed CQL structure**. A bind marker represents a CQL-typed value in supported positions; it is never reparsed into a table, column name, or keyword. Therefore, binding UUIDs in a prepared statement while concatenating an HTTP-supplied table name still **injects untrusted input directly into CQL syntax**.

### Why Regex Alone Is Not Enough

Validating that an identifier contains only letters, digits, and underscores prevents special characters, yet **does not verify permissions or table scope**. A syntactically valid identifier could still name a system table, a sensitive archive table, or another tenant's table. Enforce a **domain-level allowlist**, not just character filtering.

## 3. Sample Schema Illustrating Safe Choices

Suppose an API can read orders from two sources:

- **CURRENT**: the active table `orders_by_customer_month`.
- **ARCHIVE**: the archive table `archived_orders_by_customer_month`.

Both share the same structure for listing orders by customer and month:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY ((customer_id, bucket_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);

CREATE TABLE archived_orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY ((customer_id, bucket_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);
```

In both tables, `(customer_id, bucket_month)` is the **composite partition key**, and `placed_at` and `order_id` are clustering columns. For "the 20 newest orders for customer X in month M," the query provides **both partition key components** and relies on clustering order to return newest rows first.

```sql
SELECT order_id, placed_at, state, total_minor
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Separating current/archive tables is an illustrative design. In real systems, decide how data moves, how cross-table consistency works, retention, permissions, and schema overhead. Never default to creating a new table per tenant or per API request.

## 4. Unsafe Ways of Assembling CQL

Wrong example:

```java
// DO NOT use with direct request input.
String cql =
    "SELECT order_id, placed_at, state, total_minor " +
    "FROM " + tableFromRequest + " " +
    "WHERE customer_id = ? AND bucket_month = ?";
```

Even though `customerId` and `bucketMonth` are bound, `tableFromRequest` has become part of the statement's **syntax**.

Same mistake with a column name:

```java
// requestedColumn is unvalidated.
String cql =
    "SELECT " + requestedColumn + " " +
    "FROM orders_by_customer_month " +
    "WHERE customer_id = ? AND bucket_month = ?";
```

Consequences:

1. Callers can pick tables/columns outside the intended business scope.
2. Malformed strings cause query parse errors.
3. Syntax concatenation opens CQL injection depending on how statements are constructed.
4. Unbounded CQL shapes bloat the prepared-statement cache and complicate monitoring.
5. A column valid in `SELECT` is **not necessarily** valid in `ORDER BY`.
6. Columns of differing CQL types can break a single shared `RowMapper`.

**Do not try to solve this by quoting or generically escaping arbitrary input.** Allowed identifiers must come from values approved in code and also pass authorization checks.

## 5. Preferred Approach: Multiple Fixed `@Query` Methods Selected by a Service

For a small set of tables, declaring separate repositories and fixed CQL is usually the cleanest option.

Repository for current orders:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface CurrentOrderRepository
        extends CassandraRepository<CurrentOrder, CustomerMonthOrderKey> {

    @Query("SELECT * FROM orders_by_customer_month " +
           "WHERE customer_id = ?0 AND bucket_month = ?1 LIMIT 20")
    List<CurrentOrder> recent(UUID customerId, LocalDate month);
}
```

Repository for archived orders:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface ArchivedOrderRepository
        extends CassandraRepository<ArchivedOrder, CustomerMonthOrderKey> {

    @Query("SELECT * FROM archived_orders_by_customer_month " +
           "WHERE customer_id = ?0 AND bucket_month = ?1 LIMIT 20")
    List<ArchivedOrder> recent(UUID customerId, LocalDate month);
}
```

`CurrentOrder` and `ArchivedOrder` are assumed to carry `@Table` mappings for their respective tables, and `CustomerMonthOrderKey` models the partition and clustering keys; define those classes fully in a real application.

Define a selection enum:

```java
public enum OrderDataset {
    CURRENT,
    ARCHIVE
}
```

Orchestrating service:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class OrderReadService {
    private final CurrentOrderRepository current;
    private final ArchivedOrderRepository archived;

    public OrderReadService(
            CurrentOrderRepository current,
            ArchivedOrderRepository archived) {
        this.current = current;
        this.archived = archived;
    }

    public List<OrderSummary> recent(
            OrderDataset source, UUID customerId, LocalDate month) {

        if (source == null || customerId == null || month == null) {
            throw new IllegalArgumentException("Missing query context");
        }

        return switch (source) {
            case CURRENT -> current.recent(customerId, month)
                .stream().map(OrderSummary::fromCurrent).toList();
            case ARCHIVE -> archived.recent(customerId, month)
                .stream().map(OrderSummary::fromArchive).toList();
        };
    }
}
```

`OrderSummary` and factories `fromCurrent`/`fromArchive` are application-level DTO conversions, not automatic Spring Data methods. With Java 17+, `switch` expressions and `Stream.toList()` work cleanly; check your project's Java source level.

**Key strength:** user input never becomes a table name anywhere. Code explicitly declares each table's query and entity mapping. Adding a new table requires a reviewed, tested code change.

## 6. Parse Requests into an Enum, Never into a Table Name

Suppose the API accepts `source=current` or `source=archive`. Parse the string into a **finite enum**, then dispatch from the enum:

```java
import java.util.Locale;

public static OrderDataset parseDataset(String input) {
    if (input == null) {
        throw new IllegalArgumentException("source is required");
    }

    return switch (input.toLowerCase(Locale.ROOT)) {
        case "current" -> OrderDataset.CURRENT;
        case "archive" -> OrderDataset.ARCHIVE;
        default -> throw new IllegalArgumentException(
            "Unsupported dataset");
    };
}
```

Any other value is rejected. Never reuse the raw `input` string in CQL after parsing. You may require exact casing if the API contract demands it, but always preserve a **finite set of accepted values**.

| Control Layer | Purpose |
|---|---|
| Enum/allowlist parsing | Stops input from fabricating arbitrary identifiers or query patterns |
| Role-based authorization | Decides who is allowed to query `CURRENT` vs. `ARCHIVE` |
| Tenant/customer check | Ensures the partition key falls within data the caller owns |
| Cassandra account permissions | Restricts service role CQL privileges to limit blast radius |
| Query-driven design | Ensures queries never scan broadly even with valid table names |

**An allowlist is not authorization.** A user authorized only for `CURRENT` must still be denied `ARCHIVE`, even though `ARCHIVE` is a valid enum constant.

## 7. Sharing One DAO: Selecting CQL Constants via `CqlOperations`

One DAO can hold two fixed CQL constants and select between them at runtime, using `CqlOperations`/`CqlTemplate` to bind parameters and map rows to DTOs.

```java
import java.time.Instant;
import java.util.UUID;

public record OrderSummary(
    UUID orderId,
    Instant placedAt,
    String state,
    Long totalMinor
) {}
```

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.stereotype.Repository;

@Repository
public class SafeOrderCqlDao {
    private static final String CURRENT_CQL =
        "SELECT order_id, placed_at, state, total_minor " +
        "FROM orders_by_customer_month " +
        "WHERE customer_id = ? AND bucket_month = ? LIMIT ?";

    private static final String ARCHIVE_CQL =
        "SELECT order_id, placed_at, state, total_minor " +
        "FROM archived_orders_by_customer_month " +
        "WHERE customer_id = ? AND bucket_month = ? LIMIT ?";

    private final CqlOperations cql;

    public SafeOrderCqlDao(CqlOperations cql) {
        this.cql = cql;
    }

    public List<OrderSummary> recent(
            OrderDataset source, UUID customerId,
            LocalDate month, int requestedLimit) {

        if (source == null || customerId == null || month == null) {
            throw new IllegalArgumentException("Missing query context");
        }
        if (requestedLimit < 1 || requestedLimit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }

        String statement = switch (source) {
            case CURRENT -> CURRENT_CQL;
            case ARCHIVE -> ARCHIVE_CQL;
        };

        return cql.query(
            statement,
            (row, rowNum) -> new OrderSummary(
                row.getUuid("order_id"),
                row.getInstant("placed_at"),
                row.getString("state"),
                row.isNull("total_minor")
                    ? null : row.getLong("total_minor")
            ),
            customerId, month, requestedLimit
        );
    }
}
```

This snippet illustrates the `CqlOperations.query(String, RowMapper<T>, Object... args)` overload in supporting Spring Data Cassandra versions; verify exact signatures against your dependencies. Both `public` types belong in separate Java files. Spring Data Cassandra handles parameter binding while the mapper converts columns into the DTO.

**Safety guarantee:** `statement` can only ever be `CURRENT_CQL` or `ARCHIVE_CQL`—never a string built from a client-supplied table name. `UUID`, `LocalDate`, and `int` values are bound through the driver.

**Operational benefit:** a finite set of CQL shapes lets the driver reuse prepared statements and lets you track latency per query pattern. If a system tries to generate thousands of table names from inputs, revisit the schema and partitioning strategy instead of growing an allowlist indefinitely.

## 8. Column Allowlists: Separating Projections from Data Types

When an API lets callers pick one of a few readable columns, define an enum holding **developer-approved identifier constants**:

```java
public enum OrderColumn {
    STATE("state"),
    TOTAL_MINOR("total_minor");

    private final String cqlName;

    OrderColumn(String cqlName) {
        this.cqlName = cqlName;
    }

    public String cqlName() {
        return cqlName;
    }
}
```

A method building CQL from the enum:

```java
public String selectColumn(OrderColumn column) {
    if (column == null) {
        throw new IllegalArgumentException("column is required");
    }

    return "SELECT " + column.cqlName() + " " +
           "FROM orders_by_customer_month " +
           "WHERE customer_id = ? AND bucket_month = ? LIMIT 20";
}
```

Concatenation here is acceptable solely because `column.cqlName()` **never comes from untrusted input**, only from a fixed set of code literals. Still keep in mind:

- `state text` maps to Java `String`; `total_minor bigint` maps to `Long`. Never assume one `row.getString(...)` works for every column.
- A column allowed in `SELECT` is not necessarily allowed to be exposed to every caller role.
- Test all allowed query shapes against the real schema, especially if using quoted identifiers.
- When choices are few, **two fixed `SELECT` queries and two dedicated mappers** are usually clearer than a dynamic column-selection framework.

A projection allowlist must never be reused blindly as an allowlist for `ORDER BY`, `GROUP BY`, or mutations: **each CQL clause has its own rules**.

## 9. `ORDER BY`: Allow Only Valid Clustering Combinations

For a table with clustering order `placed_at DESC, order_id DESC`, the two valid orderings are typically the natural order and its full inverse:

```java
public enum OrderSort {
    NEWEST("ORDER BY placed_at DESC, order_id DESC"),
    OLDEST("ORDER BY placed_at ASC, order_id ASC");

    private final String clause;

    OrderSort(String clause) {
        this.clause = clause;
    }

    public String clause() {
        return clause;
    }
}
```

Building from the enum:

```java
public String recentQuery(OrderSort sort) {
    if (sort == null) {
        throw new IllegalArgumentException("sort is required");
    }

    return "SELECT order_id, placed_at, state, total_minor " +
           "FROM orders_by_customer_month " +
           "WHERE customer_id = ? AND bucket_month = ? " +
           sort.clause() + " LIMIT ?";
}
```

This is an example of **allowlisting the entire `ORDER BY` clause**, not just a column name. Never concatenate an arbitrary `sortColumn` and `sortDirection` from two strings allowing every combination.

Example that violates CQL modeling even though `state` is valid to read:

```sql
SELECT *
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
ORDER BY state ASC;
```

`state` is a regular column, not a clustering key. Cassandra does not sort arbitrary columns over a result set the way relational SQL does. To sort by total amount or status, model a dedicated table for that query or use a suitable search/analytics engine.

With multi-column clustering and mixed `ASC`/`DESC` directions, allow only the exact orderings accepted by Cassandra and your schema. **A column-name allowlist never relaxes storage-engine constraints.**

## 10. `PreparedStatement`: Pre-Preparing Permitted Variants

When the application needs a fast read path, Java Driver can prepare each approved CQL variant once and bind arguments per request.

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class PreparedOrderReader {
    private final CqlSession session;
    private final PreparedStatement newest;
    private final PreparedStatement oldest;

    public PreparedOrderReader(CqlSession session) {
        this.session = session;

        String base =
            "SELECT order_id, placed_at, state, total_minor " +
            "FROM orders_by_customer_month " +
            "WHERE customer_id = ? AND bucket_month = ? ";

        this.newest = session.prepare(
            base + "ORDER BY placed_at DESC, order_id DESC LIMIT ?");
        this.oldest = session.prepare(
            base + "ORDER BY placed_at ASC, order_id ASC LIMIT ?");
    }

    public ResultSet find(
            OrderSort sort, UUID customerId,
            LocalDate month, int limit) {

        if (sort == null || customerId == null || month == null) {
            throw new IllegalArgumentException("Missing query context");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }

        PreparedStatement query = switch (sort) {
            case NEWEST -> newest;
            case OLDEST -> oldest;
        };

        return session.execute(query.bind(customerId, month, limit));
    }
}
```

**Only two fixed `PreparedStatement`s exist in code.** `customerId`, `month`, and `limit` are bound safely; table names, columns, and sort directions never vary with raw input. In Spring Boot, inject the managed `CqlSession` rather than creating a new session per request. Statement options like consistency, page size, or timeout never replace authorization or partition-key validation.

## 11. Handling Multi-Tenancy and Dynamic Keyspaces

A multi-tenant system sometimes uses schemas like:

```text
tenant_a.orders_by_customer_month
tenant_b.orders_by_customer_month
```

Here, `tenant_a` and `tenant_b` are keyspaces. A keyspace is also an **identifier** and cannot be replaced with a bind marker.

Never do this:

```java
// DO NOT do this: tenant keyspace supplied by client.
String cql = "SELECT * FROM " + requestTenant +
             ".orders_by_customer_month " +
             "WHERE customer_id = ?";
```

Even if a keyspace name is in a valid allowlist, a user from `tenant_a` must never be allowed to pick `tenant_b`. The principled flow is:

1. **Authenticate** the actor from a trusted token/session.
2. Determine the **authorized tenant** server-side rather than trusting an arbitrary request field.
3. Check authorization for the target table/dataset (current vs. archive) and sensitive columns.
4. Select an application-managed keyspace/session/query configuration without concatenating raw tenant strings.
5. Bind `customer_id`, `bucket_month`, and business values.
6. Apply **least-privilege** Cassandra account permissions where feasible.
7. Emit audit logs recording query type, actor, and tenant without exposing sensitive payloads.

If the application partitions by `tenant_id` instead of separate keyspaces, ensure the authenticated tenant ID is placed directly in the partition key and cannot be overridden by clients. Cassandra's fault tolerance, RF, and consistency **do not replace data access control**.

## 12. Quoted Identifiers and Escaping Do Not Replace Allowlists

Cassandra distinguishes unquoted identifiers from quoted identifiers. For example:

```sql
-- Standard names, following lowercase naming convention.
SELECT state FROM orders_by_customer_month;

-- Quoted identifiers must match the created schema case exactly.
SELECT "DisplayName" FROM "CaseSensitiveTable";
```

Wrapping an arbitrary table name in double quotes does not make it authorized. Improper quoting can also break parsing or target a different case-sensitive name. Best practices:

- Stick to lowercase table/column names with underscores and a consistent naming convention.
- If a quoted identifier is unavoidable, keep exact spelling and quotes inside **reviewed CQL constants**.
- Never use a string-value escaping function as an identifier escaping mechanism.
- Never treat "valid identifier characters" as proof that the user is authorized to read that object.

CQL identifiers and bound literals are fundamentally different syntax elements; never try to emulate one by string-manipulating the other.

## 13. Allowlists Must Accompany Query-Driven Design

A query can reference approved tables and columns and still lack an efficient access path:

```sql
SELECT *
FROM orders_by_customer_month
WHERE state = 'PAID'
ALLOW FILTERING;
```

Filtering solely by `state` on a table partitioned by `(customer_id, bucket_month)` gives Cassandra no target partition. The query can scan broadly, and `LIMIT 20` does not mean only 20 rows are read from disk. A solid allowlist must vet **both validity and CQL cost**.

| Question | Significance |
|---|---|
| Is the full partition key provided? | Reads one target partition vs. fan-out? |
| Does it follow the clustering prefix? | Are range/sort conditions schema-supported? |
| Is a separate read table needed? | Avoid `ALLOW FILTERING` on primary read paths |
| What are partition sizes? | Avoid hot/wide partitions |
| How many datasets and query patterns exist? | Prevent unbounded prepared-statement cache/schema growth |
| Is paging needed? | Avoid materializing huge sets into one `List` |
| Are consistency and RF aligned? | Meet desired availability/consistency SLAs |
| Are tombstones/TTLs heavy? | A small `LIMIT` does not guarantee low scan cost |

If the business needs all `PAID` orders system-wide, design a read projection keyed by status + bucket + shard, or use an appropriate search/analytics store. Adding `state` to a `SELECT` allowlist **does not** make `WHERE state = ?` efficient.

## 14. `LIMIT`, Paging, and Other Options

When callers choose a dataset or sort order, they often want to choose a result limit too. Distinguish carefully:

| Mechanism | Meaning |
|---|---|
| `LIMIT n` | Caps **total rows returned** by the `SELECT` |
| `PER PARTITION LIMIT n` | Caps rows **per partition** when supported by CQL |
| `QueryOptions.pageSize(n)` | Driver fetch **page size** |
| `Pageable` and `Slice` | Spring Data paging API following Cassandra mechanics |
| Driver paging state | Opaque cursor token to resume the same query and context |

The `1..100` cap in the DAO is simply an API policy example. Some CQL versions allow bind markers on `LIMIT`; if running a version or syntax variant that does not, verify with your driver/server rather than concatenating unchecked input. Never build a "jump to page 1000" API assuming Cassandra has cheap SQL `OFFSET`.

`QueryOptions`, consistency, and routing metadata tune **execution**—they do not sanitize identifiers or fix missing partition keys. Even a token-aware routed query still violates security if it selects an unauthorized dataset.

## 15. Testing Unexpected Inputs, Authorization, and Query Structure

A simple unit test for the parser:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderDatasetParserTest {

    @Test
    void acceptsAllowedValues() {
        assertEquals(OrderDataset.CURRENT, parseDataset("current"));
        assertEquals(OrderDataset.ARCHIVE, parseDataset("archive"));
    }

    @Test
    void rejectsUnexpectedValues() {
        assertThrows(IllegalArgumentException.class,
            () -> parseDataset("unapproved_table"));
        assertThrows(IllegalArgumentException.class,
            () -> parseDataset("current extra"));
        assertThrows(IllegalArgumentException.class,
            () -> parseDataset(null));
    }
}
```

This test assumes `parseDataset` lives in the actual parser class; import or reference that class when adapting. Integration tests require a test Cassandra instance, entities/repositories, and proper fixtures.

Required test cases:

| Case | Expected Result |
|---|---|
| `CURRENT` with valid customer/month | Hits only the current table and target partition |
| `ARCHIVE` with authorized role | Permitted to read archive table |
| `ARCHIVE` without authorized role | Rejected **even though the enum value is valid** |
| Unrecognized dataset | Rejected **before constructing CQL** |
| Unrecognized column or sort | Never passed verbatim into query strings |
| Query missing `bucket_month` | Never replaced with a scan or `ALLOW FILTERING` |
| Negative, zero, or oversized `limit` | Rejected per contract |
| `NEWEST` / `OLDEST` sort | Returns rows in clustering order / reversed order |
| Query reading columns of differing types | Mapper handles `text` and `bigint` cleanly |
| Schema/keyspace change | All query templates, permissions, and converters re-tested |

Tests should verify **selected CQL patterns**, bound values, and authorization—not just compare a couple of mapped Java objects. If enabling tracing, do so selectively in labs or tiny diagnostic slices to avoid overhead and data exposure.

## 16. Monitoring and Cost Control at Scale

A well-designed allowlist system has a **bounded number of query shapes**, making query-level dashboards straightforward:

```text
query_type=ORDERS_BY_CUSTOMER_MONTH
source=CURRENT
sort=NEWEST
consistency=LOCAL_QUORUM
page_size=50
result_rows=20
```

These values are illustrative only, not real measurements. Monitor:

1. Count of prepared and reused query patterns.
2. p50/p95/p99 latency broken down by dataset and query type.
3. Timeouts/retries, live replica counts, and CL.
4. Partitions touched, fan-out, and concurrency.
5. Row payload size, page size, and pages fetched.
6. Hot partitions, tombstones, compaction, and disk I/O.
7. Rejected unknown-input counts and authorization failures.

Never log full CQL with sensitive data just to debug allowlists. Even an allowlisted identifier query can overload the cluster if partition keys or concurrency limits are missing.

## 17. Common Mistakes

| Mistake | Consequence | Right Practice |
|---|---|---|
| `FROM ` + raw input | Client controls table identifier | Enum → query constant |
| `ORDER BY ` + raw field | Injection or invalid sort | Allowlist complete sort clauses |
| Using `?` for table names | CQL cannot bind identifiers | Select from predeclared queries |
| Relying on regex alone | Valid syntax may still be unauthorized | Semantic allowlist + authorization |
| One shared role for every dataset | Risks exposing archive/tenant data | Authorize before picking query |
| Allowing every `SELECT` column in `ORDER BY` | Cassandra does not sort arbitrarily | Separate allowlist matching clustering keys |
| Reusing one `RowMapper` across differing column types | Conversion errors or wrong values | Dedicated mapper per projection |
| Adding `LIMIT 10` to fix a scanning query | Read cost can still be huge | Design tables for the query |
| Preparing arbitrary dynamic table strings | Statement explosion and cache pressure | Keep CQL patterns finite |
| Taking tenant keyspace straight from request | Cross-tenant data leak | Resolve tenant server-side |
| Testing only valid inputs | Misses security and operational bugs | Write negative and integration tests |

## 18. Checklist When Exposing a New Table or Column Choice

1. Which inputs come from the client? Are any identifiers, sources, sorts, or keyspaces?
2. Do all business data values use proper bind markers?
3. Do all identifiers originate from **trusted enums/query constants** rather than raw input?
4. Are role/tenant permissions checked for each dataset and column?
5. Does the query path include the full partition key and follow a clustering prefix?
6. Is `ORDER BY` restricted to combinations actually supported by CQL and the schema?
7. Are `RowMapper`s and entities compatible with the projection's CQL types?
8. Are row limits, paging, and partition fan-out bounded?
9. Is the set of `PreparedStatement`s finite and reused?
10. Are `CqlSession`/`CqlTemplate` lifecycles and settings managed properly by Spring?
11. Does the Cassandra account follow least privilege for the deployment model?
12. Are there unit tests for unexpected inputs, integration tests for queries, and authorization tests?
13. Are metrics and logs emitted by query ID without sensitive payloads?
14. Whenever schemas change, are allowlists, mappings, and tests updated together?

**Conclusion:** `@Query` works best with **fixed CQL and bound data values**. When requirements call for "dynamic table or column names," **translate client choices into a finite set of approved queries/identifiers**, then dispatch to the corresponding repository, `CqlOperations`, or prepared statement. That eliminates CQL injection and wrong-table access, while still requiring **authorization, query-driven table design, partition keys, clustering keys, consistency, paging, and real performance measurement**.

## References

- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Query`, bind parameters, and repository query methods.
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): `CqlOperations`, `CqlTemplate`, `RowMapper`.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): entities, primary keys, and property/column conversions.
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/): `SELECT` syntax, identifiers, `ORDER BY`, and partition key rules.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): allowlisting principles for dynamic identifiers, directly applicable to controlling CQL structure.
