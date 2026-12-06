# The Role of MyBatis When Applications Actively Manage SQL

## 1. When Does Java Need a SQL Mapping Tool Instead of a Full ORM?

A Java application may need to query PostgreSQL to display order lists, deduct inventory, or generate reports. Developers can use JDBC directly, use an ORM like JPA/Hibernate, or choose **MyBatis** to retain control over SQL query design while cutting down the work of converting between query results and Java objects.

With MyBatis, the application explicitly defines **which SQL runs**, **which parameters are passed**, and **which Java types receive the mapped results**. The framework manages mappers, parameter binding, result mapping, and transaction integration; it does not attempt to hide SQL behind an entity model with automatic state tracking.

This lesson belongs to the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. When designing a persistence boundary, learners must understand how MyBatis connects Java code with data schemas, queries/indexes, transactions, security, connection resources, concurrency control, schema migrations, and performance.

> **Key takeaway:** MyBatis is a **SQL mapper**. SQL remains designed and owned by developers; MyBatis provides mapping and execution infrastructure that is more convenient than hand-writing all JDBC boilerplate.

## 2. Where Does MyBatis Sit in the Request Flow?

In a layered system, the use case coordinates business logic and transactions; the mapper executes declared SQL; and the database protects final data integrity.

```mermaid
flowchart LR
    C["REST Controller"] --> U["Application use case"]
    U --> P["Repository/Mapper interface"]
    P --> M["MyBatis Mapper Proxy"]
    M --> S["SQL XML or annotation"]
    S --> J["JDBC / DataSource"]
    J --> D[("Relational Database")]
    D --> J
    J --> R["ResultMap / TypeHandler"]
    R --> U
    U --> O["Response DTO"]
```

A practical example is an endpoint reserving 2 items:

1. The controller receives a request DTO `{quantity: 2}` and extracts `tenantId` from the authentication context.
2. The use case starts a transaction, validates the request, and invokes the mapper.
3. The mapper runs `UPDATE inventory SET available = available - ? WHERE ... AND available >= ?`.
4. The database locks/coordinates the row update per its engine rules, enforces constraints, and returns the updated row count.
5. The use case inserts the reservation record and commits the **same transaction**, or rolls back on error.
6. The mapper may re-read inventory and map it into a Java object for the response.

MyBatis should not be called a tool that "automatically guarantees business correctness". It executes the SQL you supply; setting constraints, wrapping in transactions, choosing isolation levels, and handling retries properly remain the responsibility of application and storage design.

## 3. Comparing Plain JDBC, MyBatis, and JPA/Hibernate

| Criterion | Direct JDBC | MyBatis | JPA/Hibernate |
| --- | --- | --- | --- |
| Who writes the SQL? | Developer | **Developer**; XML, annotations, or SQL builder | ORM can generate SQL; also supports native SQL and JPQL |
| Parameter binding | Manual `PreparedStatement` | `#{...}` turned into prepared statement parameters | Query parameters or entity operations |
| Result mapping | Read `ResultSet` and build objects manually | `resultType`, `resultMap`, `TypeHandler` | Entity mapping and persistence context |
| Tracking entity mutations | None | **No automatic JPA-style dirty checking** | Dirty checking for managed entities |
| Associations and lazy loading | Manual | Nested mapping/selects and optional lazy loading; requires query control | Rich relationship mapping, fetching, and cascades |
| Tuning specific SQL | Direct | **Direct**, well suited for complex SQL | Depends on ORM/native queries and fetch plans |
| Maintenance cost | Heavy repetitive JDBC code | Requires maintaining SQL and mappings | Requires understanding ORM model, generated SQL, and entity lifecycles |
| Schema migration | Separate tool | **Separate tool**; MyBatis is not a migration tool | Production schemas should also use explicit migrations |

The choice is not merely "which framework is faster". For complex reporting, dialect-specific SQL, multi-table queries, or databases with well-established schemas, MyBatis keeps queries visible and measurable. For rich aggregate graphs needing entity lifecycle management, JPA can reduce manual SQL work. Plain JDBC remains sensible for small adapters with few queries or when low-level control is required.

Sometimes an application uses MyBatis for complex read models and another tool for write paths. In that case, **datasource, transaction, and data ownership boundaries must be designed consistently**, never assuming two technologies join the same transaction simply by running in the same process.

## 4. Core Components of MyBatis

| Component | Role | Design Notes |
| --- | --- | --- |
| `SqlSessionFactory` | Creates `SqlSession`, holds built configuration | Typically initialized once and shared per data configuration |
| `SqlSession` | Execution and transaction boundary in core MyBatis | Not thread-safe across threads; must be closed after use |
| Mapper interface | Declares Java methods for each query/command | Method names match statement IDs; namespace must match |
| Mapper XML / annotations | Defines `SELECT`, `INSERT`, `UPDATE`, `DELETE`, and dynamic SQL | Development team owns the SQL |
| `#{parameter}` | Binds a **value** as a JDBC parameter | Default safer alternative to string concatenation for untrusted input |
| `resultMap` / `resultType` | Maps results to Java objects | Prefer explicit mapping when column names differ from field names |
| `TypeHandler` | Converts between JDBC values and Java types | Needed for custom types such as enums, JSON, or UUID depending on driver |
| Executor, cache, interceptors | Execution, caching, or extension mechanisms | Must understand cache scope and transaction interactions |

When using **MyBatis-Spring**, mapper beans are normally backed by `SqlSessionTemplate` and synchronized with Spring transactions. The application does not open/close `SqlSession` on every mapper call; that is an important difference from standalone core MyBatis.

## 5. End-to-End Problem: Keeping Inventory Non-Negative

We need an operation that creates a stock reservation. Business constraints:

- `quantity` must be positive.
- An item is identified by `(tenant_id, sku)`.
- Available stock `available` must never go negative, even under concurrent requests.
- Deducting inventory and inserting the reservation must **commit or roll back together**.

Example **PostgreSQL** schema used in the code below:

```sql
CREATE TABLE inventory (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_inventory_tenant_sku UNIQUE (tenant_id, sku)
);

CREATE TABLE stock_reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory(tenant_id, sku)
);
```

`UNIQUE (tenant_id, sku)` uniquely identifies an item and serves as the target for the reservation foreign key. `CHECK (available >= 0)` protects data even if another write path bypasses Java checks. The `version` column provides **one option** for optimistic locking; MyBatis does not apply JPA-style `@Version` automatically — update SQL must check and increment version explicitly if you want that mechanism.

Both writes in the same transaction run in order: **conditional inventory update**, then **insert reservation**. If the insert fails due to a duplicate `reservation_id` or constraint error, the transaction must roll back the inventory deduction as well.

## 6. Java Classes for Receiving Results from MyBatis

In this example, a **storage-mapping POJO** and a **result DTO** have separate roles. The POJO holds row data read from the table; the DTO shapes the output published by the use case.

```java
package com.example.persistence;

import java.util.UUID;

public class InventoryRow {
    private UUID id;
    private UUID tenantId;
    private String sku;
    private int available;
    private long version;

    public InventoryRow() {}

    public UUID getId() { return id; }
    public void setId(UUID id) { this.id = id; }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID tenantId) { this.tenantId = tenantId; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public int getAvailable() { return available; }
    public void setAvailable(int available) { this.available = available; }

    public long getVersion() { return version; }
    public void setVersion(long version) { this.version = version; }
}
```

A domain model like `StockItem` might expose a `reserve(quantity)` method enforcing invariants. For decrementing a stock counter, **placing the predicate directly inside the UPDATE statement** is often a cleaner atomic write point than reading state and writing an absolute value. That choice does not erase the domain/use-case layer's responsibilities: it still decides quantity semantics, rejection reasons, and return payloads.

Use-case DTO:

```java
package com.example.application;

import java.util.UUID;

public record ReserveReceipt(
        UUID reservationId,
        String sku,
        int remainingAvailable) {}
```

Never let clients pass an arbitrary `tenantId` and trust it blindly. Here, `tenantId` comes from a trusted authentication context at the application layer.

## 7. Mapper Interface: Java API for SQL Statements

A mapper interface declares the operations the application needs:

```java
package com.example.persistence;

import java.util.List;
import java.util.UUID;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface InventoryMapper {
    InventoryRow findBySku(
            @Param("tenantId") UUID tenantId,
            @Param("sku") String sku);

    int decreaseAvailable(
            @Param("tenantId") UUID tenantId,
            @Param("sku") String sku,
            @Param("quantity") int quantity);

    int insertReservation(
            @Param("reservationId") UUID reservationId,
            @Param("tenantId") UUID tenantId,
            @Param("sku") String sku,
            @Param("quantity") int quantity);

    List<InventoryRow> findPage(
            @Param("tenantId") UUID tenantId,
            @Param("skuPrefix") String skuPrefix,
            @Param("limit") int limit);
}
```

`@Mapper` marks the interface for scanning/registration with MyBatis-Spring. `@Param` assigns explicit parameter names so XML references `#{tenantId}`, `#{sku}`, and `#{quantity}` without relying on compiler parameter-name retention.

A mapper **is not** a JPA repository deriving SQL from method names: every method maps to its corresponding statement ID in XML (or a query annotation). For example, `decreaseAvailable` executes the exact `UPDATE` we wrote, never SQL auto-generated from the method name.

## 8. Mapper XML: Where Applications Actively Manage SQL

Create the XML resource and configure MyBatis to load mappers; `namespace` must match the **fully qualified Java interface name**. In Spring applications, XML locations are typically set via `mapper-locations` or the starter's equivalent setting.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.InventoryMapper">

  <resultMap id="inventoryMap"
             type="com.example.persistence.InventoryRow">
    <id property="id" column="id"/>
    <result property="tenantId" column="tenant_id"/>
    <result property="sku" column="sku"/>
    <result property="available" column="available"/>
    <result property="version" column="version"/>
  </resultMap>

  <select id="findBySku" resultMap="inventoryMap">
    SELECT id, tenant_id, sku, available, version
    FROM inventory
    WHERE tenant_id = #{tenantId}
      AND sku = #{sku}
  </select>

  <update id="decreaseAvailable">
    UPDATE inventory
    SET available = available - #{quantity},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND sku = #{sku}
      AND available >= #{quantity}
  </update>

  <insert id="insertReservation">
    INSERT INTO stock_reservations
        (reservation_id, tenant_id, sku, quantity)
    VALUES (#{reservationId}, #{tenantId}, #{sku}, #{quantity})
  </insert>

  <select id="findPage" resultMap="inventoryMap">
    SELECT id, tenant_id, sku, available, version
    FROM inventory
    <where>
      tenant_id = #{tenantId}
      <if test="skuPrefix != null and skuPrefix != ''">
        AND sku LIKE CONCAT(#{skuPrefix}, '%')
      </if>
    </where>
    ORDER BY sku
    LIMIT #{limit}
  </select>

</mapper>
```

Each `id` must match an interface method name. `resultMap` explicitly maps column `tenant_id` to property `tenantId`, avoiding reliance on automatic underscore-to-camelCase rules. When drivers or data types require it, configure `jdbcType`/`javaType` or a `TypeHandler` instead of ad-hoc casting in business code.

### Why Does Conditional UPDATE Matter?

Suppose two requests concurrently reserve 1 unit when `available = 1`. If the application reads 1 and both write `available = 0`, it may record two reservations while only deducting stock once in effect.

Here, the command:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
```

lets the database decide at the **point of update** whether enough stock remains. Executed within a proper transaction, only updates meeting the predicate alter the quantity. The mapper method returns the **updated row count**:

- `1`: the matching inventory row was decremented in the current transaction.
- `0`: no matching row existed or sufficient stock was no longer available.
- Unexpected count: inspect the schema, predicates, or system error.

An updated row count is the **result of the statement**, not a guarantee that the transaction ultimately commits. If a later step fails and rolls back, the inventory deduction is undone too.

## 9. Dynamic SQL: Flexible Yet Must Remain Controlled

MyBatis supports tags like `<if>`, `<choose>`, `<where>`, `<set>`, and `<foreach>` to assemble SQL conditionally. This is **query-structure generation**, not a license to pass raw client text into SQL strings.

In `findPage`, `skuPrefix` may be empty; when non-empty, MyBatis adds `LIKE CONCAT(#{skuPrefix}, '%')`. Here `#{skuPrefix}` is bound as a prepared statement parameter. However, to match a **literal prefix**, user-entered `%` or `_` characters must be escaped per `LIKE` rules; parameter binding prevents SQL syntax injection but does not change wildcard semantics.

Example querying multiple IDs with `<foreach>`:

```xml
<select id="findByIds" resultMap="inventoryMap">
  SELECT id, tenant_id, sku, available, version
  FROM inventory
  WHERE tenant_id = #{tenantId}
    AND id IN
    <foreach collection="ids"
             item="id"
             open="(" separator="," close=")">
      #{id}
    </foreach>
</select>
```

This XML snippet is an **additional fragment**, not part of the complete mapper above. In real use, declare `findByIds` on the interface and **verify `ids` is non-empty** before generating `IN (...)`, since an empty `IN` list can be invalid SQL or behave differently across versions/configs.

For very large lists, avoid generating `IN` clauses with tens of thousands of parameters; consider batching, temporary tables, table-valued parameters, or DBMS-specific techniques. Optimization depends on execution plans and driver/database limits.

### How Do `#{...}` and `${...}` Differ?

| Syntax | Meaning | Safe for User Input? |
| --- | --- | --- |
| `#{value}` | Emits a JDBC `?` placeholder and binds a **value** | Yes for values such as IDs, quantities, and strings |
| `${expression}` | Substitutes a **raw SQL text fragment** directly into the statement | **No** for untrusted input; risks SQL injection |

Unsafe example:

```xml
<!-- DO NOT do this: sortColumn comes directly from request -->
<select id="findAllUnsafe" resultMap="inventoryMap">
  SELECT id, tenant_id, sku, available, version
  FROM inventory
  ORDER BY ${sortColumn}
</select>
```

Column names, table names, and `ORDER BY` directions cannot be bound as data values via `#{...}`. To select a sort column, use a **fixed allowlist** such as a Java enum, or MyBatis `<choose>` with fixed SQL branches:

```xml
<choose>
  <when test="sortBy == 'AVAILABLE'">
    ORDER BY available
  </when>
  <otherwise>
    ORDER BY sku
  </otherwise>
</choose>
```

These tags are illustrative fragments for insertion into an actual statement. The client may request a logical key like `AVAILABLE`, while the server dictates the allowed SQL syntax. Never pass client-supplied table or column names straight into `${...}` expecting MyBatis to "protect itself".

## 10. Transactions with MyBatis-Spring: Boundaries Belong at the Use Case

With Spring, mappers are typically injected as beans while the transaction manager handles commits and rollbacks. Example use case:

```java
package com.example.application;

import com.example.persistence.InventoryMapper;
import com.example.persistence.InventoryRow;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ReserveStockService {
    private final InventoryMapper mapper;

    public ReserveStockService(InventoryMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public ReserveReceipt reserve(
            UUID authenticatedTenantId,
            String sku,
            int quantity,
            UUID reservationId) {
        if (authenticatedTenantId == null || reservationId == null
                || sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        int updated = mapper.decreaseAvailable(
                authenticatedTenantId, sku, quantity);
        if (updated != 1) {
            throw new ReservationRejected("Unknown SKU or insufficient stock");
        }

        int inserted = mapper.insertReservation(
                reservationId, authenticatedTenantId, sku, quantity);
        if (inserted != 1) {
            throw new IllegalStateException("Reservation insert did not succeed");
        }

        InventoryRow row = mapper.findBySku(authenticatedTenantId, sku);
        return new ReserveReceipt(
                reservationId, row.getSku(), row.getAvailable());
    }

    public static final class ReservationRejected extends RuntimeException {
        public ReservationRejected(String message) {
            super(message);
        }
    }
}
```

With **a properly configured DataSource and transaction manager**, `decreaseAvailable`, `insertReservation`, and `findBySku` join the same transaction. If `insertReservation` violates a unique constraint or throws another runtime error, Spring rolls back the transaction by default for unchecked exceptions.

Conditions required for this to be a single transaction:

1. MyBatis-Spring uses a `SqlSessionFactory` and mapper beans bound to the **same datasource** managed by the transaction manager.
2. The service call passes through Spring's transaction interception. Under standard proxy setups, **self-invocation** does not trigger `@Transactional` as expected.
3. Code does not manually open an out-of-band `SqlSession` with `openSession()` expecting it to join Spring's managed transaction.
4. All writes target the **same database** or a dedicated transaction protocol. An annotation does not turn writes across two independent datasources into a distributed transaction.

**Note on commit timing:** inside `reserve(...)`, Java constructs `ReserveReceipt` before the Spring transaction interceptor commits. Callers normally receive the result only after the interceptor finishes; if the DB rejects the commit, the call throws an exception instead of returning a success response.

### Using Core MyBatis Without Spring

With standalone MyBatis, code manages `SqlSession` and transaction boundaries directly:

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public void reserveWithCoreMyBatis(
        SqlSessionFactory factory, java.util.UUID tenantId,
        String sku, int quantity, java.util.UUID reservationId) {
    try (SqlSession session = factory.openSession()) {
        try {
            InventoryMapper mapper = session.getMapper(InventoryMapper.class);
            if (mapper.decreaseAvailable(tenantId, sku, quantity) != 1) {
                throw new IllegalStateException("Not enough stock");
            }
            mapper.insertReservation(reservationId, tenantId, sku, quantity);
            session.commit();
        } catch (RuntimeException failure) {
            session.rollback();
            throw failure;
        }
    }
}
```

This uses default `openSession()` (auto-commit disabled). `SqlSession` is **not thread-safe** and must be closed; never store it as a singleton or share across requests. In applications already using MyBatis-Spring, stick to the transaction manager and mapper beans — **never mix two transaction management styles carelessly**.

## 11. Isolation and Concurrency Control Are Not Created Automatically by MyBatis

MyBatis can execute SQL under various isolation levels; actual isolation comes from the driver, datasource/transaction manager, and DBMS. Problems to design for explicitly:

**Lost updates:** two requests read a value and write an absolute value computed from a stale snapshot. MyBatis does not detect that conflict automatically without conditional SQL.

**Optimistic locking:** when needed, add a version predicate:

```sql
UPDATE inventory
SET available = :new_available,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND version = :version_read;
```

The mapper returns 0 if the row is no longer at the read version. The use case must reload state and re-evaluate; never blindly repeat the `UPDATE` with old values. A `version` column does nothing merely by existing on the table.

**Write skew:** two transactions updating distinct rows based on a combined condition can still violate invariants under certain isolation levels. When invariants span multiple rows, consider constraints, locking, conditional updates, or `SERIALIZABLE` with full-transaction retries.

**Idempotency:** two calls with the same intent can create two reservations if given two different `reservationId`s, even if each transaction updates stock properly. To prevent retries from duplicating effects, require a stable operation identifier, business key/unique constraint, and stored outcome. A duplicate `reservationId` in the example rolls back the later transaction, which **does not** by itself return the prior response.

**Ambiguous commits:** if the connection drops after sending `COMMIT`, the caller does not always know whether the transaction committed. Retrying with a fresh business key can create duplicate data. MyBatis does not solve distributed retries; the application must design operation IDs and lookup/reconciliation flows.

## 12. Result Mapping, Associations, and TypeHandlers

### `resultType` or `resultMap`?

When column names match property names and mapping is simple, `resultType` may suffice. With `tenant_id`/`tenantId`, complex joins, multiple sources, or strict control, explicit `resultMap` keeps mappings stable as schemas evolve.

MyBatis maps joined results using `<association>` and `<collection>`. Combining rows into objects requires identifying each entity with an appropriate `<id>`; misconfiguration can produce duplicate objects, missing items, or excessive memory use.

Using nested `select`s per association easily leads to **N+1 queries**:

```text
SELECT * FROM orders WHERE tenant_id = ?;      -- 1 query
SELECT * FROM order_lines WHERE order_id = ?;   -- N queries
...                                            -- total 1 + N
```

MyBatis does not automatically infer the optimal fetch plan for every use case. Consider a single join with a proper `resultMap`, query projections, batch fetching, or batched ID-based queries. Measure actual SQL counts before deciding.

### When Is a TypeHandler Needed?

JDBC drivers do not always expose DB types in the exact domain type you want. A `TypeHandler` can bridge conversions such as:

- Java enums ↔ string codes/numeric columns, with clear handling for unknown values.
- `UUID` ↔ DBMS UUID type or string, depending on the driver.
- JSON/JSONB ↔ appropriate Java types with controlled serialization/deserialization.
- Temporal and timezone types, avoiding implicit mismatches among `Instant`, `LocalDateTime`, and distinct SQL types.

Never abuse TypeHandlers to hide complex business rules. Handlers suit **data conversion** at the boundary; validation and business decisions belong in the domain/use case.

## 13. Caching, Sessions, and Connection Resources

MyBatis includes caching features, so you must understand their scope and interactions with recent writes:

| Mechanism | Characteristics | Warnings |
| --- | --- | --- |
| `SqlSession`-level local cache | MyBatis caches certain query results within a session | Not an app-wide cache; repeated reads in one session may return cached data per config |
| Namespace/mapper-level cache | Second-level cache configurable via e.g. `<cache/>` | Needs invalidation policies; data can go stale relative to external writers |
| External cache like Redis | Separate from MyBatis or custom-integrated | Must define TTL/invalidation and commit/rollback coordination |

A reporting query may benefit from caching, whereas balances or access permissions just updated may **not tolerate stale reads**. Across multiple app instances, in-process caches do not sync automatically. Verify cache behavior against transactions and non-MyBatis write paths.

For safe operations:

- `SqlSessionFactory` can be shared; a single `SqlSession` must not be shared concurrently across threads.
- Use an appropriate pooled DataSource and monitor active/idle/pending connections, acquire timeouts, hold durations, and leaks.
- Never return a streaming `Cursor` or lazy results past the boundary where `SqlSession`/transaction has closed; underlying JDBC resources may already be released.
- Configure `fetchSize`, pagination, batching, and timeouts per driver/DBMS, avoiding loading millions of rows into memory.
- Never hold transactions open across HTTP calls or long tasks; doing so prolongs connection/lock holds and increases contention risk.

## 14. Security: Seeing the SQL Does Not Mean the SQL Is Safe

MyBatis makes SQL clearer than an ORM, yet also places security responsibility on the development team.

**Parameter binding:** use `#{...}` for user-supplied values. Never concatenate untrusted input into SQL syntax, especially table names, column names, `ORDER BY`, or filter expressions.

**Tenant scoping:** every tenant-scoped read/write SQL statement must include proper scope filters. Filtering tenant only at the API while forgetting it in another mapper leaks cross-tenant data. Tenant identity must come from authenticated context; add DB Row-Level Security or permissions where appropriate.

**DB privileges:** application accounts should hold only necessary permissions; never run normal services under roles able to alter schemas. MyBatis does not enforce end-user authorization.

**Logging:** SQL statements and bound parameters may contain PII, tokens, or secrets. Define log levels, redaction, retention, and access controls; never log full parameters in production without review.

**Validation:** bound `skuPrefix` length, `limit`, ID list sizes, payload sizes, and `quantity` values; SQL injection is not the only risk for client-driven queries.

## 15. Schema Migrations and Compatibility Testing

Because mappers bind closely to SQL and column names, schema changes can break queries immediately at runtime:

- Renaming `available` to `available_to_sell` without updating XML triggers "undefined column" errors from the DB.
- Changing the type of `tenant_id` or `sku` can affect binding, TypeHandlers, or indexes.
- Adding a new `NOT NULL` column without a default breaks existing `INSERT`s.
- Altering indexes or partitioning can shift execution plans and latency even when SQL still runs.

MyBatis **is not a schema migration tool**. Use versioned migrations (such as Flyway or Liquibase) and a compatible rollout workflow:

1. **Expand:** add new columns/tables/indexes without removing old structures.
2. **Backfill:** migrate and verify existing data.
3. **Switch:** deploy compatible new mapper SQL, observing queries and errors.
4. **Contract:** drop old structures only once no running application version depends on them.

Testing should not rely solely on an in-memory mock DB with "similar" syntax. For dialect features like `RETURNING`, JSONB, locking, `ON CONFLICT`, or transaction semantics, run integration tests against the **target DBMS**. Isolated test databases or Testcontainers in CI work well when lifecycle and seed data are managed cleanly.

## 16. Performance: Active SQL Ownership Means Active Measurement

MyBatis cuts JDBC boilerplate, yet performance still depends primarily on **queries and data access patterns**, never automatically improving just from choosing the framework:

| Symptom | Likely Cause | Diagnostic Step |
| --- | --- | --- |
| Queries filtering by `tenant_id`/`sku` are slow | Missing or unused index | `EXPLAIN (ANALYZE, BUFFERS)` on PostgreSQL with realistic test data |
| Order lists run many small SQLs | N+1 from nested selects | Log query counts; consider batching or projections |
| Returning hundreds of thousands of rows spikes memory | Over-fetching, mapping everything into a `List` | Paginate, or stream with explicit session lifecycle |
| Transactions hold connections long | Slow non-DB steps in use case, lock contention | Measure transaction duration, lock waits, pool pending |
| Batch writes are slow | Per-statement network round trips, frequent flushes | Batch executor or multi-row inserts per rules and DBMS |
| One report query degrades after deploy | SQL plan shifted with schema/indexes/stats | Compare query plans, estimated vs. actual rows |

### How Do Indexes Connect to Queries?

In the sample schema, `UNIQUE(tenant_id, sku)` creates an index supporting lookups on that pair. `WHERE tenant_id = ? AND sku = ?` matches that key order. Adding filters on status, timestamps, or sorting may warrant different indexes depending on workload. **Never create indexes merely because columns appear in a DTO**; base them on real queries and write/storage costs.

### Batching Is More Than Flipping a Flag

MyBatis supports a batch executor when properly configured. However, batched statements may only be flushed or completed later, meaning constraint errors can surface late as well. Manage transaction boundaries, statements per batch, memory holding parameters, and error mapping. Never assume "batch succeeded" merely because individual mapper calls haven't thrown yet.

## 17. A Meaningful Testing Strategy

**Mapper integration tests:** run `findBySku` against seeded data, asserting `tenant_id` → `tenantId`, `UUID`, and numeric types map accurately; test not-found, same SKU across multiple tenants, and `findPage` limits.

**SQL update tests:** starting with `available = 1`, call `decreaseAvailable(..., quantity=2)` → 0 rows; data unchanged. Call with `quantity=1` → 1 row; stock decreases by exactly one.

**Transaction rollback tests:** force a duplicate `reservation_id` insert after `decreaseAvailable` runs, verifying the transaction rolls back **both steps** and inventory returns to its pre-request state.

**Concurrency tests:** run two transactions on separate connections concurrently reserving an item with 1 unit left; at most **one new reservation commits**, and inventory stays non-negative. Test against the real DBMS because locking and isolation vary across engines.

**Dynamic SQL/security tests:** pass `skuPrefix` with special/sensitive characters verifying SQL structure cannot be altered; test wildcard contract, sort allowlist, tenant scoping, and pagination.

**Schema compatibility tests:** apply migrations and run new mappers in a production-like environment; verify columns, type handlers, constraints, and query plans. For rolling deploys, test both old and new app versions against the intermediate schema.

**Timeout/commit tests:** simulate pool acquisition failures, deadlocks/serialization failures, and failures during commit; distinguish when the entire transaction may retry with a **stable operation ID** versus when prior commit status must be reconciled first.

### Mapper Review Checklist

- Does any query omit `tenant_id` or access scoping?
- Is `${...}` used with untrusted input anywhere?
- Are column names and Java properties mapped accurately?
- Are `UPDATE` returning 0 rows and unique/foreign-key errors handled?
- Do related writes actually share the same transaction?
- Are queries aligned with indexes, pagination, and memory bounds?
- Can schemas evolve without breaking running older versions?
- Are there integration tests on a real DBMS, especially for dialect-specific SQL?

## 18. Common Misconceptions

1. **"MyBatis is just JPA with different syntax."** No. MyBatis is a SQL mapper without JPA-style persistence contexts and automatic dirty checking.
2. **"Mapper interfaces generate SQL automatically."** No. SQL must be defined explicitly via XML, annotations, providers, or builders.
3. **"`${...}` works just like `#{...}`."** No. `${...}` performs raw text substitution and opens SQL injection if fed untrusted input.
4. **"A pre-check `SELECT` on inventory is enough."** No. Two transactions can both see available stock and race on writes; enforce conditions at the UPDATE or equivalent lock.
5. **"A `version` column prevents lost updates on its own."** No. MyBatis SQL must include the version predicate or use an appropriate locking strategy.
6. **"Putting `@Transactional` anywhere covers all connections."** No. Effectiveness depends on transaction manager, datasource, and invocation path.
7. **"Mapper execution succeeding means commit is done."** No. A statement succeeded, yet the transaction may still roll back or commit confirmation may be lost.
8. **"MyBatis optimizes SQL for the developer."** No. Query plans, indexes, N+1, and batching still require measurement and design.
9. **"Enabling caching always makes results faster and right."** No. Caches can go stale, especially with multiple writers.
10. **"You don't need migrations because you have mapper XML."** No. A SQL mapper does not evolve database schemas.

## 19. Self-Check Exercises

**Scenario 1.** A team chooses MyBatis to optimize reporting SQL with multiple joins, CTEs, and dynamic filters. Must they abandon repository interfaces and domain models?

**Scenario 2.** An endpoint accepts a sort column name from clients. A developer writes `ORDER BY ${sortColumn}`. What risk arises and how should it be fixed?

**Scenario 3.** Two requests concurrently read stock = 1, then both write `available = 0` and insert reservations. Does switching to MyBatis solve this automatically? What SQL is better?

**Scenario 4.** A use case invokes two mappers writing two tables. The second mapper fails, yet the first mapper's changes persist. Which settings should you inspect?

**Scenario 5.** A table has a `version` column; the mapper reads it and then runs `UPDATE inventory SET available = ? WHERE id = ?`. Does that enforce optimistic locking?

**Scenario 6.** A mapper uses nested selects to load 500 orders and their line items, emitting over 500 SQL queries. What problem occurred and what are the optimization paths?

**Scenario 7.** After a migration renames a column, a mapper throws "column does not exist" while the Java service still builds cleanly. Why didn't compilation catch it, and what test type should be added?

**Scenario 8.** JDBC/MyBatis throws a connection error right after sending `COMMIT`. Can you generate a new `reservationId` and retry immediately?

**Suggested Answers:**

1. No. MyBatis is a SQL adapter; application use cases, domain models, and repository ports can remain cleanly separated.
2. `${...}` injects raw text into SQL, creating an injection vulnerability. Use a column/direction allowlist or `<choose>` with fixed branches.
3. No. Use `UPDATE ... SET available = available - ? WHERE ... AND available >= ?` in a transaction alongside the reservation insert and DB constraints.
4. Verify `@Transactional` is actually active, mappers share the same `SqlSessionFactory`/DataSource/transaction manager, and no code manually opens/commits sessions outside the transaction.
5. Not yet. The SQL must include `WHERE version = :expectedVersion`, increment version, and handle 0 updated rows.
6. N+1 queries. Consider joins with a proper `resultMap`, batch fetching, projections, or querying line items in bulk by a list of IDs.
7. XML SQL is typically checked by the database at execution time, not by the Java compiler. Add integration/contract tests against migrated schemas, including rolling upgrade scenarios.
8. Never retry blindly because the commit may have succeeded. Use a stable operation ID, query authoritative state, and retry idempotently once the failure contract is resolved.

## Conclusion

**MyBatis fits when an application wants active ownership of SQL** without rewriting every parameter binding and result mapping by hand in JDBC. Mapper interfaces/XML, `resultMap`, `TypeHandler`, dynamic SQL, and MyBatis-Spring integration build a clean persistence adapter that keeps critical queries and updates transparent.

In return, the development team actively owns **SQL security, locks and constraints, transactions, concurrency control, schema migrations, caching, connection resources, and query performance**. When paired with conditional SQL, proper transaction boundaries, and real-DBMS testing, MyBatis becomes a pragmatic choice for Java persistence without trading data correctness for framework convenience.
