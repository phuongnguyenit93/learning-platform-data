# CassandraTemplate for Queries or Updates Requiring Explicit Control

## 1. Why Do We Need CassandraTemplate When CassandraRepository Exists?

In Spring Boot, a repository can be very convenient for basic CRUD operations:

```java
public interface ProductRepository
        extends CassandraRepository<ProductRow, String> {
}
```

However, many business requirements go beyond "fetch or save a whole entity":

- Fetch only **a subset of columns** instead of the entire row.
- Update **one specific attribute** without resending old values of all other attributes.
- Query strictly **one partition and a valid clustering-key range**.
- Distinguish **omitted field**, **null value**, and **value to write**.
- Enforce TTLs, consistency, and query scope per the data contract.
- Perform conditional updates when multiple Java services operate on the same key.
- Verify whether a mutation is allowed to create a new row or **must require the row to already exist**.

`CassandraTemplate` in Spring Data Cassandra is the tool for controlling queries/updates at the **entity mapping** abstraction layer, sitting between repositories and the lower-level CQL driver. Still, remember:

> **CassandraTemplate does not change Cassandra's rules.** Queries must still fit the partition key and storage model; ordinary CQL `INSERT`/`UPDATE` statements still carry upsert semantics, and a successful mutation does not automatically return a MongoDB-style matched count.

This lesson belongs to the **Java and Cassandra** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module surveys Java NoSQL access across document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j) stores, covering decisions on reads/writes, consistency, errors, transactions, and scalability.

Lesson objectives:

1. Choose properly among `CassandraRepository`, `CassandraTemplate`, `CqlTemplate`, and `CqlSession` according to required control.
2. Construct scoped `Query`, `Criteria`, projections, and `Update` instances.
3. Know that Cassandra `INSERT`/`UPDATE` are not automatically create-only or update-existing.
4. Execute LWT `IF NOT EXISTS`, `IF EXISTS`, and `IF version = ?` when atomic conditions are required.
5. Control TTL, null/UNSET, consistency, paging, timeouts, and idempotency.
6. Test thoroughly so code never silently creates rows, deletes cells, scans large partitions, or overwrites newer versions.

## 2. Four Levels of Accessing Cassandra from Java

| API Level | Strengths | Limitations to Watch | When to Choose |
| --- | --- | --- | --- |
| **Spring Data `CassandraRepository`** | CRUD, convention queries, entity mapping | Complex requirements are hard to express explicitly; method names do not alter CQL semantics | Primary-key CRUD with clean access models |
| **`CassandraTemplate`** | `Query`/`Criteria`/`Update`, column selection, entity mapping | No automatic SQL transactions, matched counts, or arbitrary queries | Controlled selective queries and updates |
| **`CqlTemplate` / `CqlOperations`** | Controlled CQL with Spring result mapping | Must manage CQL, table/column names, and bind parameters | Specialized queries while retaining Spring integration |
| **Java Driver `CqlSession`** | Prepared CQL, per-statement consistency, serial consistency, LWT, paging, tracing, execution profiles | More operational boilerplate and manual mappers | When exact CQL/driver control is required |

This is a **spectrum of abstraction levels**, not four different databases. Spring Data Cassandra uses the underlying driver; template choices remain subject to keyspaces, tables, partitions, replicas, and coordinators.

### 2.1. Do Not Drop Down to Raw CQL for Everything

If a `Query` on a primary key and `Update.set(...)` satisfy requirements, `CassandraTemplate` is often easier to read, test, and leverage mapping metadata.

However, when the contract demands:

- `INSERT ... IF NOT EXISTS`.
- `UPDATE ... IF version = ?` and reading `[applied]`.
- Per-statement consistency or serial consistency.
- Custom TTL/`USING TIMESTAMP` rules.
- Paging state or dedicated execution profiles.
- Specialized CQL clauses not clearly expressed by your template version.

then **stepping down to `CqlSession` is a sound engineering choice**, not a design failure.

### 2.2. Mind Version Differences

Examples follow modern Spring Data Cassandra patterns with Cassandra Java Driver 4.x (`com.datastax.oss.driver.api` package). Method overloads and options may vary by Spring Data and driver release. Examples demonstrating consistency and LWT use `CqlSession` to expose exact semantics; verify dependency versions during integration.

## 3. Cassandra Designs Tables Around Queries, Not SQL Relations

Before writing template code, identify real queries:

```text
Q1: Find a product by productId
Q2: View events of an account within a time bucket
Q3: Fetch N latest events ordered by eventId
Q4: Adjust a product's stock if inventory remains
Q5: Create a unique record by operationId
```

In Cassandra, **partition keys** determine data distribution; clustering keys order rows inside a partition. A query that fails to constrain the partition key as Cassandra supports may be rejected or prohibitively expensive.

Diagram:

```mermaid
flowchart TD
    API["Java request"] --> Intent{"What query?"}
    Intent --> PK["Has valid partition key"]
    Intent --> NOTPK["Missing partition key"]
    PK --> C["CassandraTemplate Query"]
    NOTPK --> REDESIGN["Redesign table for query / suitable index"]
    C --> P["Coordinator routes to partition"]
    REDESIGN --> P
```

Do not bring a MongoDB mindset that filters work on any field and write:

```java
// Do not assume this query will be valid or efficient:
Query query = Query.query(
    Criteria.where("description").is("Cotton")
);
```

If `description` is not part of a supported key/query pattern or lacks a suitable index, Cassandra may reject the query or force expensive filtering. **`CassandraTemplate` neither creates indexes automatically nor makes full scans safe.**

## 4. CQL Schema for Examples Throughout

Assume keyspace `nosql_lab` already exists with replication suited to the current datacenter. Never copy dev keyspace configurations directly into production.

Product lookup table by ID:

```sql
CREATE TABLE IF NOT EXISTS nosql_lab.products_by_id (
    product_id text PRIMARY KEY,
    name text,
    price_minor bigint,
    currency text,
    stock int,
    version bigint,
    updated_at timestamp
) WITH default_time_to_live = 0;
```

Event table accessed by account and bucket:

```sql
CREATE TABLE IF NOT EXISTS nosql_lab.events_by_account (
    account_id text,
    bucket text,
    event_id timeuuid,
    event_type text,
    payload text,
    created_at timestamp,
    PRIMARY KEY ((account_id, bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

Design notes:

- `products_by_id`: one partition/row per `product_id`, suited to point reads and conditional updates.
- `events_by_account`: **two-column** partition key `(account_id, bucket)` with clustering key `event_id`, supporting queries by account and time window.
- `price_minor`: integer in minor currency units with explicit `currency`; never use floating point arbitrarily for money.
- `version`: system-managed field for CAS coordination; its mere presence does not enable optimistic locking automatically.
- `default_time_to_live = 0`: table enforces no default TTL; business TTLs, if any, must be specified by writers.

### 4.1. Why Not Add an Index to Every Field?

An index does not turn Cassandra into a relational ad-hoc query engine. Before adding an index or `ALLOW FILTERING`, verify query shape, cardinality, partition sizes, and SLAs. For important new business queries, the standard approach is **adding a denormalized table per access pattern** and syncing via controlled mutations/events.

### 4.2. Illustrative Tables Are Not Production Schema Migrations

Production requires adding partition-size/TTL limits, RF and datacenters, schema evolution, backups, consistency policies, authorization, legacy data handling, migrations, and performance benchmarks.

## 5. Explicit Spring Data Cassandra Entity Mapping

An entity for `products_by_id`:

```java
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Column;

@Table("products_by_id")
public class ProductRow {

    @PrimaryKey("product_id")
    private String productId;

    @Column("name")
    private String name;

    @Column("price_minor")
    private Long priceMinor;

    @Column("currency")
    private String currency;

    @Column("stock")
    private Integer stock;

    @Column("version")
    private Long version;

    @Column("updated_at")
    private java.time.Instant updatedAt;

    // Constructors, getters/setters per mapping convention
}
```

Explicit field names help when Java uses camelCase while CQL uses snake_case. Spring Data mapping translates property paths in `Query`/`Update` to actual column names via mapping metadata. With raw driver CQL, use exact CQL column names like `price_minor`.

### 5.1. Never Pass Entities Directly from Clients into Mutations

An HTTP PATCH containing:

```json
{"name":"Áo navy"}
```

must not be deserialized into a fresh `ProductRow` and passed straight to `template.update(entity)` or repository `save`/`insert` without accounting for omitted fields. The DTO lacks `stock`, `priceMinor`, and `version`; if the mapper sends nulls, it can create **tombstones for cells never meant to be deleted**.

Separate boundaries:

```text
HTTP DTO
   -> validate / authorize / preserve field presence
Application command
   -> choose insert vs partial update vs LWT
Spring Data Cassandra adapter
   -> Query / Update / CqlSession
Cassandra coordinator and replicas
```

### 5.2. Entity Mapping Does Not Replace Data Validation

`@Column` and `@PrimaryKey` do not verify:

- Non-negative stock.
- Valid `priceMinor` range and units.
- Allowed currency codes.
- Monotonically increasing versions.
- Caller belonging to the right tenant.
- Legacy records with mismatched types.

Adapters/domain logic must validate before issuing mutations; server constraints differ from SQL and do not enforce full business invariants.

## 6. Injecting CassandraTemplate and Session Lifecycle

In a Spring Boot app configured with Spring Data Cassandra, `CassandraTemplate` can be injected into services:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final CassandraTemplate template;

    public ProductQueryService(CassandraTemplate template) {
        this.template = template;
    }

    // Example methods shown in later sections.
}
```

Infrastructure typically owns an application-scoped `CqlSession` configured with contact points, local datacenter, authentication, TLS, pools, and timeouts.

**Never** create a new `CqlSession` per HTTP request: connection setup, metadata initialization, and resource overhead are expensive and can exhaust pools or overload Cassandra.

### 6.1. Template Is Not a Database Transaction Context

A sequence:

```java
template.select(...);
template.update(...);
template.insert(...);
```

executes **three separate operations** under Cassandra semantics, never automatically atomic or serializable merely by sitting in the same service method.

Spring's `@Transactional` annotation familiar from RDBMSs does not turn ordinary Cassandra commands into SQL/ACID transactions. Check your actual transaction manager and store capabilities; when single-row conditional atomicity is needed, use LWT and scoped data modeling.

## 7. Querying One Product with `Query` and `Criteria`

`CassandraTemplate` supports entity-mapped queries:

```java
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Criteria;

public Optional<ProductRow> findProduct(String productId) {
    if (productId == null || productId.isBlank()) {
        throw new IllegalArgumentException("productId required");
    }

    Query query = Query.query(
        Criteria.where("productId").is(productId)
    );

    ProductRow row = template.selectOne(
        query, ProductRow.class
    );

    return Optional.ofNullable(row);
}
```

Here `productId` is the Java property mapped via `@PrimaryKey("product_id")`. When working with entity-mapped Spring Data APIs, query paths follow the **entity property model**; raw CQL uses column name `product_id`.

### 7.1. `selectOne` vs. `select`

- `selectOne(query, entityClass)` expresses an expectation of one result, typically fitting unique-key lookups.
- `select(query, entityClass)` returns a collection of results, fitting bounded multi-row queries.

Never call `selectOne` on a query that can match millions of rows just to "grab some row". When one specific row is needed, keys/ordering must make the intent explicit.

### 7.2. `Optional.empty()` Is Not How to Handle Connection Errors

`selectOne` returns `null` when the query finds no row; services may map that to `Optional`. However, if Cassandra throws timeout, unavailable, auth failure, or deserialization errors, **never catch all exceptions and return `Optional.empty()`**.

Not found and unknown read outcome are two distinct states.

### 7.3. Verify Consistency on Reads Requiring Business Guarantees

A successful read may run at the default consistency level of the driver/session/statement. If a service requires `LOCAL_QUORUM` instead of `LOCAL_ONE`, **configure or specify it explicitly** via execution profiles or supported statement options; never infer from `CassandraTemplate.selectOne` that every read defaults to quorum.

## 8. Querying Collections and Bounding Pagination

```java
Query query = Query.query(
    Criteria.where("productId").is("P-101")
);

List<ProductRow> rows = template.select(
    query, ProductRow.class
);
```

`select` is convenient for small result sets, not a memory-safe streaming API for all workloads. If a query can return tens of thousands of events, materializing everything into a `List` is risky.

For `events_by_account`, query with **the full partition key** and sort by the designed clustering order. Depending on embedded primary-key mapping, Criteria syntax can vary; where exact CQL control is critical, use a prepared statement via `CqlSession` to eliminate ambiguity over key names or query plans.

### 8.1. `LIMIT` Caps Returned Rows, Not Server Cost

A CQL statement:

```sql
SELECT event_id, event_type
FROM nosql_lab.events_by_account
WHERE account_id = ?
  AND bucket = ?
LIMIT 50;
```

caps only live rows returned, without promising the server touches only 50 cells when tombstones or multiple SSTables are present. Nor does `LIMIT` produce a stable cursor under concurrent writes.

### 8.2. SQL-Style Offset Paging Does Not Fit

The Cassandra driver uses **paging state/tokens** rather than having the database scan and discard `OFFSET N` rows by page number. Never simulate "page 100" by fetching and discarding 99 pages unless data is tiny and the cost is accepted.

When APIs need cursors, pass a validated token tied to query parameters; never confuse paging tokens with authorization tokens. Expirations, query changes, or topology/driver upgrades can affect token reusability per driver policy.

## 9. Projection: Fetch Only Columns the Application Truly Needs

If a UI needs only `productId`, `name`, and `stock`, avoid reading `priceMinor/currency/metadata` only to discard them during serialization.

Query projection concept:

```sql
SELECT product_id, name, stock
FROM nosql_lab.products_by_id
WHERE product_id = ?;
```

Spring Data Cassandra supports column/projection selection via version-appropriate APIs/mappings. When exact CQL and DTO control are desired, an explicit prepared statement + mapper is worth considering:

```java
public record ProductSummary(
    String id,
    String name,
    int stock
) {}

PreparedStatement ps = session.prepare(
    "SELECT product_id, name, stock " +
    "FROM nosql_lab.products_by_id " +
    "WHERE product_id = ?"
);

Row row = session.execute(ps.bind("P-101")).one();

ProductSummary summary = null;
if (row != null) {
    summary = new ProductSummary(
        row.getString("product_id"),
        row.getString("name"),
        row.getInt("stock")
    );
}
```

`session` here is an injected/configured `com.datastax.oss.driver.api.core.CqlSession`. If the schema permits null `stock`, check `row.isNull("stock")` before `getInt` and align your DTO contract.

### 9.1. Never Map a Partial Projection into a Full Entity and Save It

An entity hydrated only with `productId/name/stock` from a projection is not a complete snapshot. Feeding it into a full-entity write can wipe unread columns or emit unintended tombstones.

Return dedicated DTOs for read models; use **targeted commands** for updates.

## 10. `Update` with CassandraTemplate: Modify Only Intended Fields

A use case renaming a product:

```java
import org.springframework.data.cassandra.core.query.Update;

public void renameProduct(
    String productId,
    String newName
) {
    if (newName == null || newName.isBlank()) {
        throw new IllegalArgumentException(
            "name must not be blank"
        );
    }

    Query query = Query.query(
        Criteria.where("productId").is(productId)
    );

    Update update = Update.empty()
        .set("name", newName);

    template.update(query, update, ProductRow.class);
}
```

This path emits **a CQL update targeting the `name` column**, rather than rewriting the whole entity from old state. It avoids dragging `stock`, `priceMinor`, or `currency` into mutations when the request never meant to modify them.

### 10.1. Yet Default UPDATE Can Create a New Row!

In Cassandra, ordinary CQL `UPDATE` has **upsert** semantics by primary key. If `P-101` does not exist yet:

```sql
UPDATE nosql_lab.products_by_id
SET name = 'Áo navy'
WHERE product_id = 'P-101';
```

it can create data for that key containing only `name`. Other columns like `stock`/`currency` read back as missing/null.

Therefore, "rename only an existing product" **is not guaranteed** merely by calling `update` or filtering by primary key!

If the business requires:

> Update only if the record exists; never auto-create a new record.

then use **conditional update `IF EXISTS`** checking `[applied]`, or guard the command via an appropriate authoritative source. The template tier generally does not return MongoDB-style `matchedCount` as proof of existence.

### 10.2. Per-Field Updates Reduce Lost Updates Yet Do Not Guard All Conflicts

Two requests updating:

```text
A: SET name = "Áo navy"
B: SET stock = 11
```

target distinct columns without copying stale values of the other column, avoiding whole-row overwrites caused by entity mappers.

However:

```text
A: SET name = "Áo navy"
B: SET name = "Áo đen"
```

still races by write timestamp. If the business must stop B from overwriting changes made since B read, use **LWT/CAS** or an explicit conflict model. Partial updates are not automatic optimistic locking.

## 11. Do Not Mistake `insert` for MongoDB-Style Create-Only

In MongoDB, `insertOne` normally rejects duplicate `_id`s. In Cassandra, **unconditional CQL INSERT** is an upsert mutation:

```sql
INSERT INTO nosql_lab.products_by_id (
    product_id, name, stock
) VALUES ('P-101', 'Áo xanh', 10);
```

Sending another:

```sql
INSERT INTO nosql_lab.products_by_id (
    product_id, name, stock
) VALUES ('P-101', 'Áo đen', 12);
```

does not automatically throw a duplicate-key error. Cells are overwritten per timestamp reconciliation. **Never** port a create-only use case from MongoDB directly to:

```java
template.insert(product);
```

assuming unique-create semantics.

### 11.1. When "Create Only If Absent" Is Required

Use conditional CQL:

```sql
INSERT INTO nosql_lab.products_by_id (
    product_id, name, stock, version
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

This is a **lightweight transaction (LWT)** using consensus (Paxos-family depending on Cassandra version) to evaluate the condition and prevent two concurrent creates from both winning on one key under supported conditions.

LWT incurs more round trips/coordination than ordinary mutations; avoid using it for high-volume ingest unless create-only contention actually demands it.

### 11.2. Never Replace LWT with Exists-Then-Insert

```java
if (!template.exists(
    Query.query(Criteria.where("productId").is(id)),
    ProductRow.class
)) {
    template.insert(product);
}
```

Two requests can both observe absence and then both insert; since unconditional CQL `INSERT` upserts, cells resolve by timestamp race. **Read-then-write is not atomic check-and-insert.**

### 11.3. Why Partial Inserts Can Corrupt Aggregates

If a create request writes only `productId/name`, domain-required columns like `stock/currency` are not enforced as `NOT NULL` by Cassandra as in SQL schemas. Validate commands before writing and enforce explicit row contracts.

## 12. LWT `IF NOT EXISTS` via Java Driver: Reading `[applied]`

For create-only behavior, an adapter can use `CqlSession`:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.consistency.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public boolean createOnly(
    CqlSession session,
    String id,
    String name,
    int stock
) {
    PreparedStatement ps = session.prepare(
        "INSERT INTO nosql_lab.products_by_id " +
        "(product_id, name, stock, version) " +
        "VALUES (?, ?, ?, ?) IF NOT EXISTS"
    );

    BoundStatement statement = ps.bind(
        id, name, stock, 1L
    ).setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    ).setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL
    );

    Row row = session.execute(statement).one();
    if (row == null) {
        throw new IllegalStateException("Missing LWT result");
    }
    return row.getBoolean("[applied]");
}
```

`createOnly` is an illustrative adapter method; real code should retain and reuse the `PreparedStatement` instead of calling `prepare` per request. Ensure `local datacenter` and replication satisfy `LOCAL_QUORUM/LOCAL_SERIAL`.

### 12.1. Interpreting the Result

- `[applied] = true`: create-only condition applied per response/consistency.
- `[applied] = false`: a matching row already existed per LWT condition; this statement created nothing.
- Timeout/unavailable: **never** treat as `false`. The outcome may be unknown.
- A duplicate payload with the same `id` does not prove identical business intent; use an operation ID if retrying after timeouts.

### 12.2. Do Not Use LWT for All Reads/Writes

LWT adds latency and contention. If an app records immutable events with source-guaranteed unique event IDs and separate idempotency, ordinary writes often fit better. Reserve LWT for **atomic conditions** that genuinely require guarding.

## 13. Conditional Update `IF EXISTS` to Avoid Creating New Rows

When an update must apply only if the product already exists:

```sql
UPDATE nosql_lab.products_by_id
SET name = ?
WHERE product_id = ?
IF EXISTS;
```

In Java:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "SET name = ? WHERE product_id = ? IF EXISTS"
);

BoundStatement bound = ps.bind(
    "Áo navy", "P-101"
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
).setSerialConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_SERIAL
);

Row row = session.execute(bound).one();
boolean applied = row != null
    && row.getBoolean("[applied]");
```

If `applied=false`, the conditional mutation was not applied. If the request times out after dispatch, however, the outcome remains `UNKNOWN` rather than proving "nonexistent".

### 13.1. `IF EXISTS` Does Not Prevent Same-Column Lost Updates

Two requests can both see the row exists and both overwrite `name`; **`IF EXISTS`** does not check the caller's expected version. To stop overwrites, add version/value conditions in the LWT.

### 13.2. Conditions Are Evaluated at Cassandra, Not in Java

Checking `exists` in Java followed by an unconditional update still races. **A single statement with `IF EXISTS`** places the existence check and update inside one conditional write per CQL semantics.

## 14. Versioned CAS: Controlling Concurrent Client Edits

Suppose a row contains:

```text
product_id=P-101
name="Áo xanh"
stock=12
version=7
```

Two clients read version 7 and both attempt updates. Statement:

```sql
UPDATE nosql_lab.products_by_id
SET name = ?,
    version = ?
WHERE product_id = ?
IF version = ?;
```

In the Java Driver:

```java
PreparedStatement cas = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "SET name = ?, version = ? " +
    "WHERE product_id = ? IF version = ?"
);

long expectedVersion = 7L;
long nextVersion = Math.addExact(expectedVersion, 1L);

BoundStatement bound = cas.bind(
    "Áo navy",
    nextVersion,
    "P-101",
    expectedVersion
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
).setSerialConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_SERIAL
);

Row resultRow = session.execute(bound).one();
if (resultRow == null) {
    throw new IllegalStateException("Missing LWT result");
}

if (!resultRow.getBoolean("[applied]")) {
    // Version no longer matches, or row lacks
    // the checked version condition.
    throw new ProductConflictException("Stale version");
}
```

`ProductConflictException` is a project-defined business exception. Validate non-negative input versions and plan migrations if legacy rows lack versions.

### 14.1. Never Assume a `version` Field Makes Template Auto-Use CAS

Merely having a `version` property or Spring Data annotations does not mean **every** `template.update(query, update, ...)` automatically injects `IF version = ?`.

Optimistic locking via `@Version`/entity lifecycle depends on Spring Data Cassandra capabilities and the exact API path in your release; when correctness hinges on CAS, verify **the emitted CQL and `[applied]` result**, never assumptions.

### 14.2. CAS Is Conditional Consensus, Not a Multi-Table Transaction

LWT protects one statement/partition condition under Cassandra semantics; it does not build a general transaction across:

```text
CAS products_by_id
INSERT audit_by_user
PUBLISH to Kafka
UPDATE Redis
```

When cross-system all-or-nothing semantics are required, adjust data boundaries or design workflows/events with idempotency and reconciliation.

### 14.3. Failed CAS and Timeouts Must Map to Different Error Codes

- LWT response `[applied]=false` → **CONFLICT/NOT_APPLIED**.
- LWT response `[applied]=true` → applied at the acknowledged consistency level.
- Timeout/connection loss after dispatch → potentially **UNKNOWN**; reconcile via operation ID or conclusive state.
- Never infinitely retry CAS with old `expectedVersion`, nor bump version just to force a write through.

## 15. Cassandra Updates Have No MongoDB `matchedCount`

A MongoDB snippet:

```java
UpdateResult r = mongoCollection.updateOne(filter, update);
long matched = r.getMatchedCount();
```

cannot be translated literally to `CassandraTemplate`. Unconditional CQL `UPDATE` performs an upsert mutation and does not return a MongoDB-style **matched row count**.

Example:

```sql
UPDATE nosql_lab.products_by_id
SET stock = 8
WHERE product_id = 'P-404';
```

If `P-404` never existed, the mutation can create a partial row with `stock=8` instead of returning 0 matched.

### 15.1. Questions to Answer Before Updating

1. Is **upsert** allowed when the row is missing?
2. If not, is `IF EXISTS` needed?
3. Under concurrent column edits, is `IF version = ?` needed?
4. When absent, should the service report `NOT_FOUND` or conflict?
5. On timeouts, how do we tell whether the statement applied?
6. Is post-update data needed, or only acknowledgment?

A "update profile" API must never silently become "create a two-column partial profile" simply from using `template.update`.

### 15.2. `SELECT` After `UPDATE` Does Not Prove Your Request Committed

If a client reads back `name="Áo navy"`, another writer might have written that same value. When confirming intent after a timeout, persist an operation ID/generation or use a verifiable conditional workflow.

## 16. PATCH: Distinguishing Missing Fields, Nulls, and New Values

A PATCH API expresses three intents:

```json
{}
```

Means leave `name` unchanged.

```json
{"name": null}
```

Depending on the API contract, may mean **clear `name`**, writing a tombstone in Cassandra.

```json
{"name": "Áo navy"}
```

Means set a new value.

In Cassandra, binding CQL `NULL` to a regular column can **delete the value via a tombstone**, unlike BSON Null present inside a MongoDB document. When a field is omitted from a request, the adapter must never default it to null.

### 16.1. Build `Update` Only for Fields to Mutate

A three-state command model:

```java
public sealed interface FieldChange<T>
        permits Keep, Clear, SetValue {}

public record Keep<T>() implements FieldChange<T> {}

public record Clear<T>() implements FieldChange<T> {}

public record SetValue<T>(T value) implements FieldChange<T> {
    public SetValue {
        java.util.Objects.requireNonNull(value);
    }
}
```

Mapping to `Update`:

```java
static Update nameUpdate(FieldChange<String> change) {
    Update update = Update.empty();

    if (change instanceof Keep<?>) {
        return update;
    }
    if (change instanceof Clear<?>) {
        update.set("name", null);
        return update;
    }
    if (change instanceof SetValue<?> set) {
        String value = (String) set.value();
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank name");
        }
        return update.set("name", value);
    }

    throw new IllegalArgumentException("Unsupported patch");
}
```

This models **intent**; exact serialization of `Update.set(..., null)` must be tested on your running Spring Data release. When exact CQL `NULL`/`UNSET` control is required, use driver prepared statements and explicit bindings.

If zero fields changed, **never send an empty `UPDATE`**.

### 16.2. `BoundStatementBuilder` Separates `NULL` and `UNSET`

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "SET name = ?, currency = ? WHERE product_id = ?"
);

BoundStatementBuilder b = ps.boundStatementBuilder();
b.setString(0, "Áo navy");
b.unset(1);       // Do not modify currency.
b.setString(2, "P-101");

session.execute(b.build());
```

Calling `b.setToNull(1)` can delete `currency` and write a tombstone. If the API explicitly defines `null` as "clear", that is intentional; if an omitted field means "keep", use `UNSET` or omit the field from the statement.

**Cross-store difference:** Cassandra Driver `unset(index)` means leave the column untouched; MongoDB `$unset` is an active update deleting the field. Never carry operator names blindly across adapters.

### 16.3. Tombstone Storms from Bad Mappers

A DTO has 20 nullable fields and the client sends only 1; the mapper binds `NULL` to the other 19. Every request generates deletion markers and erases data. As traffic grows, tombstone scanning on reads and compaction suffer.

Solution: preserve **field presence**, allowlist PATCHable fields, test emitted CQL, and watch tombstone metrics.

## 17. TTL: Updating One Column Can Shift Its Expiration

Cassandra TTL is a per-written-value duration in seconds. Illustrative CQL:

```sql
UPDATE nosql_lab.products_by_id
USING TTL 3600
SET name = 'Tên khuyến mãi'
WHERE product_id = 'P-101';
```

This writes `name` with a one-hour TTL. Other columns may have no TTL or different TTLs, so the row does not automatically vanish uniformly under a single "entity TTL".

A simple selective update can use template:

```java
template.update(
    Query.query(Criteria.where("productId").is("P-101")),
    Update.empty().set("name", "Áo navy"),
    ProductRow.class
);
```

When a use case requires exact `USING TTL`, use Spring Data options supported by your release or prepared CQL to avoid ambiguity:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "USING TTL ? SET name = ? WHERE product_id = ?"
);

BoundStatement bound = ps.bind(
    3600, "Áo navy", "P-101"
);

session.execute(bound);
```

### 17.1. Short TTLs Vanish Data Yet Do Not Reclaim Disk Immediately

When TTL expires, values cease to be live; expired cells/tombstones may remain in SSTables. `gc_grace_seconds`, repair, and compaction govern when space is safely reclaimed. Never treat TTL as a guarantee that bytes are erased immediately from disk or backups.

### 17.2. Retrying a Relative TTL Can Unintentionally Extend Expiration

A token must expire at 12:00. An attempt at 11:00 writes `TTL 3600` yet loses its ACK. A retry at 11:30 with `TTL 3600` keeps the token alive until 12:30.

The domain should store an **absolute `expiresAt`**; the adapter computes remaining seconds per attempt, checks expiration, and uses operation ID/version to reconcile if the first attempt could have committed.

### 17.3. TTL Does Not Work on Counter Columns Like Regular Values

Counters follow separate rules; never assume `USING TTL` works on counters. For time-windowed counters, design appropriate data models or buckets.

## 18. Inventory, Counters, and Read-Modify-Write Races

An anti-pattern:

```java
ProductRow p = template.selectOne(
    Query.query(Criteria.where("productId").is("P-101")),
    ProductRow.class
);

// Two requests both read stock=12, both compute next=11.
int next = p.getStock() - 1;
// Unconditional SET stock = next loses one decrement.
```

A regular `int stock` column is not an atomic increment/decrement like MongoDB `$inc` or Redis `DECR`. Cassandra counter columns have specialized update paths, yet still do not enforce `stock >= 0` invariants or exactly-once behavior on client timeouts.

To decrement only when version matches:

```sql
UPDATE nosql_lab.products_by_id
SET stock = ?, version = ?
WHERE product_id = ?
IF version = ?;
```

Java reads `stock=12, version=7`, computes `nextStock=11, nextVersion=8`, and runs LWT. Another client holding `expectedVersion=7` cannot simultaneously win once the version changes.

### 18.1. LWT Does Not Solve Full-Workflow Idempotency

If the stock update succeeded yet the ACK dropped, retrying with version 7 hits a conflict. That does not prove the first attempt failed; **that very intent** may have deducted stock. You need a `reservationId`/`operationId` and evidence store to return the original result on retries.

### 18.2. Hot Partitions from LWT Contention

One SKU receiving thousands of LWT requests/second on a single partition suffers contention, rising latency, and timeouts. Larger pools or more retries will not fix the root cause. Consider coordinating queues, bucketed inventory reservations, suitable transaction ledgers, or relaxed business consistency where permitted.

## 19. Consistency Level: Template Queries Do Not Always Default to Your SLO

Cassandra lets you specify consistency per statement. Common levels:

| CL | Meaning | Notes |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in local DC | May observe stale values under replica lag |
| `LOCAL_QUORUM` | Quorum of replicas in local DC | Higher cost than `LOCAL_ONE` |
| `ONE`/`QUORUM` | Across replication topology | Does not fix bad schemas or clocks |
| `ALL` | Requires all matching replicas | Poor availability when any replica fails |
| `SERIAL`/`LOCAL_SERIAL` | Serial consistency for LWT | Not a magic mode for ordinary reads/writes |

With local RF=3, quorum is 2 replicas; generally \(\lfloor RF/2 \rfloor+1\) within the applicable scope.

### 19.1. Per-Statement Control via the Driver

```java
PreparedStatement read = session.prepare(
    "SELECT name, stock FROM nosql_lab.products_by_id " +
    "WHERE product_id = ?"
);

BoundStatement stmt = read.bind("P-101")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    );

Row row = session.execute(stmt).one();
```

With `CassandraTemplate`, consistency can come from session/driver execution profiles or Spring Data options supported by your release. If CL is a **verifiable contract requirement**, never infer it from the name `selectOne`; verify real statement settings and drop to the driver when needed.

### 19.2. Quorum Does Not Fix Bad Timestamps or Zombie Tombstones

A value written with a future timestamp or an unsafely purged tombstone cannot be cured merely by `LOCAL_QUORUM`. Consistency level, repair, write timestamps, and failure models must be evaluated together.

### 19.3. Serial Consistency Has Its Own Scope

`LOCAL_SERIAL` scopes LWT consensus to the local DC, distinct from ordinary consistency levels. Choose `SERIAL` or `LOCAL_SERIAL` based on multi-DC topology and requirements; never slap serial onto every query assuming strong cross-shard transactions.

## 20. Paging: `select` Lists and `setPageSize` Serve Different Purposes

`CassandraTemplate.select(...)` works well for small result sets. For millions of account events, use paging and backpressure.

Partitioned CQL:

```sql
SELECT event_id, event_type, payload
FROM nosql_lab.events_by_account
WHERE account_id = ?
  AND bucket = ?;
```

Driver API:

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

SimpleStatement st = SimpleStatement.builder(
    "SELECT event_id, event_type, payload " +
    "FROM nosql_lab.events_by_account " +
    "WHERE account_id = ? AND bucket = ?"
).addPositionalValues(
    "A-101", "2026-11"
).setPageSize(100).build();

ResultSet result = session.execute(st);

for (Row event : result) {
    // Sync iterator may fetch next pages as needed.
    consumeEvent(event);
}
```

`consumeEvent` is an application method. `setPageSize(100)` bounds rows per **single fetch**, without stopping the loop from reading through all pages.

### 20.1. Cursors and Query Identity

If an API returns 100 events per call, stop after the appropriate page and manage driver-supported paging state. Bind cursors to the exact query, account/tenant, bucket, and access policy; never treat cursors as authentication tokens or immutable snapshots across concurrent writes.

Never emulate `OFFSET 100000` by scanning and discarding 1,000 pages.

### 20.2. `LIMIT` Does Not Bound Tombstone Scans

`LIMIT 50` caps live rows returned, without guaranteeing the server inspects only 50 cells if a partition holds many expired/deleted values. Monitor partition sizes, tombstone scans, and P99; avoid `ALLOW FILTERING` as a "fix" for keyless queries.

## 21. When Do You Need `CqlTemplate` or `CqlSession`?

`CassandraTemplate` shines for entity mapping and selective queries/updates. `CqlTemplate`/`CqlOperations` fits explicit CQL with Spring row mapping; driver `CqlSession` fits when you require:

- `IF EXISTS`/`IF NOT EXISTS` or `IF version=?` and reading `[applied]`.
- Per-statement CL and serial CL.
- Reused prepared statements and execution profiles.
- Paging state, tracing, and custom idempotence policies.
- TTLs or complex CQL options poorly expressed in your template release.

All three share the same Cassandra data model and require **bind parameters**. Never concatenate HTTP `id` or filter names directly into CQL strings.

### 21.1. `CqlSession` Should Live for the Application Lifecycle

Never call `CqlSession.builder().build()` per request. Use a singleton/session bean configured with contact points, local datacenter, auth/TLS, and connection pools, closed on shutdown.

Reuse `PreparedStatement`s per CQL/schema; on schema changes, plan re-prepare and metadata compatibility.

### 21.2. An Explicit LWT Adapter

```java
@Service
public final class ProductCasAdapter {
    private final CqlSession session;
    private final PreparedStatement renameCas;

    public ProductCasAdapter(CqlSession session) {
        this.session = session;
        this.renameCas = session.prepare(
            "UPDATE nosql_lab.products_by_id " +
            "SET name = ?, version = ? " +
            "WHERE product_id = ? IF version = ?"
        );
    }

    public boolean rename(
        String id, String name, long expectedVersion
    ) {
        long next = Math.addExact(expectedVersion, 1L);

        BoundStatement stmt = renameCas.bind(
            name, next, id, expectedVersion
        ).setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM
        ).setSerialConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_SERIAL
        );

        Row result = session.execute(stmt).one();
        if (result == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return result.getBoolean("[applied]");
    }
}
```

This snippet illustrates CAS mechanics; production also needs validation, owner/tenant checks, timeout classification, and idempotency. `[applied]` is a special **conditional statement** result field, not a column to add to your CQL table.

## 22. Async/Reactive Does Not Replace Load Control

The Java Driver supports `executeAsync` and Spring Data Cassandra provides reactive APIs in suitable stacks.

```java
CompletionStage<AsyncResultSet> task =
    session.executeAsync(bound);

task.whenComplete((result, error) -> {
    if (error != null) {
        // Timeout, unavailable, invalid query... per exception.
        return;
    }
    // Process page and fetchNextPage per driver API.
});
```

Import `CompletionStage` and `AsyncResultSet` from their respective libraries. This only demonstrates callbacks, not a complete async ingestion pipeline.

### 22.1. Never Launch 100,000 Unbounded Concurrent Requests

Async avoids blocking threads, yet request queues, coordinator limits, connection pools, in-flight memory, and hot partitions still exist. Enforce:

- Concurrency and in-flight caps.
- Overall deadlines and backpressure.
- Well-distributed partition keys.
- Retry budgets, backoff, and jitter.
- Operation-ID tracking.
- Metrics for P95/P99 latency, request queues, and overload.

A reactive `flatMap` chain does not grant transactions/rollback across mutations. When per-key sequentiality or business ordering is needed, enforce explicit constraints.

## 23. Retry Policies, Idempotency, and Post-Send Timeouts

| Mutation | What Retries Can Cause | How to Reason |
| --- | --- | --- |
| `UPDATE SET name="X"` | Usually converges if no competing writer; late retries can overwrite backward | Needs versioning under concurrency |
| Plain `INSERT` | Upserts cells; not create-only | Check ID + expected schema/intent |
| `INSERT IF NOT EXISTS` | Retry may return not-applied | Does not prove initial attempt failed |
| `UPDATE IF version=7` | Retry may conflict | May be because your own first attempt bumped version |
| `USING TTL 3600` | Retry can extend TTL | Store absolute `expiresAt` |
| `DELETE` | Can delete a recreated record with same ID | Generation/version/operation ID |
| Counter increment | Can double-count on repeated attempts | Never blindly retry |

### 23.1. `setIdempotent(true)` Is an Application Declaration

Driver 4 can use statement idempotence to trigger retries or speculative execution per config:

```java
BoundStatement statement = ps.bind(
    "Áo navy", "P-101"
).setIdempotent(true);
```

Set `true` only when **business semantics genuinely permit replay** under concurrency and timeouts. Even a seemingly idempotent CQL `SET` can regress state if an old request replays after a newer one.

### 23.2. Never Stack Retries Across Driver, Spring, and Gateway

If each layer retries 3 times, attempts hitting Cassandra multiply far beyond expectations. Assign one retry owner at the use case, cap attempts/deadlines, keep operation IDs invariant, and avoid retrying conflict/validation errors like network glitches.

### 23.3. `UNKNOWN` Does Not Mean `NOT_APPLIED`

```text
Java sends conditional UPDATE
Cassandra applies successfully
Connection drops before response
Java sees timeout
```

The client cannot assume the mutation did not run. If a retry with the same `expectedVersion` receives `[applied]=false`, it is not necessarily a conflict from someone else. Maintain an operation ledger or intent-verification path when exact API responses are required.

### 23.4. Intent-Based Status

A domain response should distinguish:

```java
public enum WriteOutcome {
    APPLIED,
    NOT_APPLIED,
    NOT_FOUND,
    VERSION_CONFLICT,
    REJECTED,
    UNKNOWN
}
```

Never collapse all exceptions to boolean `false`. Unapplied LWT differs from timeouts; invalid CQL differs from overload/unavailable.

## 24. Classifying Cassandra Errors in the Adapter

A solid adapter does not just catch exceptions, log, and return `false`. It separates **business outcomes** from **indeterminate storage states**.

| Situation | Evidence | Return / Behavior |
| --- | --- | --- |
| `SELECT` returns no rows validly | Query returned empty per CL | `NOT_FOUND` at read time |
| LWT `[applied]=false` | Condition unmet | `CONFLICT`/`ALREADY_EXISTS` per command |
| LWT `[applied]=true` | Statement ACKed per CL | `APPLIED` per configured guarantee |
| Invalid CQL/binding/type | Server or driver rejected request | `REJECTED`/programming bug; no blind retries |
| Unauthorized/authentication | Insufficient privileges | Security/config error; never fake `NOT_FOUND` |
| Request timeout on `SELECT` | Client lacks trustworthy read result | `UNKNOWN_READ`/temporary unavailable |
| Write timeout / transport loss | Mutation may have been processed | `UNKNOWN_WRITE` and reconcile |
| Replica unavailable | Requested CL/availability unmet | Temporary unavailable; fail safely |
| Overload/backpressure | Store overloaded or client queue full | Throttle/pause retries within deadline |
| Codec mapping failure | Cannot decode stored schema types | Data integrity error; never substitute defaults |

### 24.1. Why Exception Type Alone Cannot Prove Commit Status

A coordinator timeout after forwarding mutations to replicas can occur after partial or full writes applied. Errors thrown before dispatching CQL certainly never committed, yet separating the two requires **driver/transport evidence**, not guessing from the word "timeout".

LWTs can also finish before responses drop. Never map all timeouts to `NOT_APPLIED`.

### 24.2. HTTP API Mapping Rules

Reference policy:

- `NOT_FOUND` from a valid read → HTTP 404 if authorized.
- Proven `ALREADY_EXISTS` or `VERSION_CONFLICT` → HTTP 409 or HTTP 412 with `If-Match`.
- Validation errors → HTTP 400 or 422 per API.
- Cassandra temporarily unavailable → HTTP 503/clear timeout.
- Write `UNKNOWN` → return unconfirmed status or operation ID for reconciliation; never claim guaranteed rollback.

HTTP statuses are a product contract; no single mapping fits every application.

### 24.3. Never Swallow Errors into `Optional.empty()`

```java
// Anti-pattern:
try {
    return Optional.ofNullable(
        template.selectOne(query, ProductRow.class)
    );
} catch (RuntimeException ex) {
    return Optional.empty(); // Wrong: timeouts become NOT_FOUND.
}
```

Propagate concrete errors to the error boundary and classify them. If stored data is corrupt, never mask it by returning null/0, turning corruption into seemingly valid business data.

## 25. BATCH: Grouping CQL Mutations Does Not Create SQL Transactions

Cassandra supports CQL `BEGIN BATCH ... APPLY BATCH` and driver `BatchStatement`. Two goals often get confused:

- Slightly reducing coordination overhead for **related mutations**.
- Trying to execute multi-row/multi-table writes as a relational transaction.

The second goal is dangerous: **Cassandra batches have no SQL transaction isolation**. Logged batches ensure mutations eventually execute per batchlog semantics, yet readers can observe intermediate states, and batches never turn workflows into ACID transactions with arbitrary rollback.

### 25.1. Same-Partition Batches vs. Multi-Partition Batches

| Type | Reality to Know |
| --- | --- |
| Multiple mutations in the same partition | Can be sensible for one aggregate/partition within supported bounds |
| Batch across independent partitions | Causes coordination/batchlog overhead and hot coordinators |
| Logged batch | Adds batchlog atomicity guarantees within Cassandra; provides no SQL isolation |
| Unlogged batch | Lacks batchlog guarantees; never treat as multi-partition atomic |
| Counter batch | Dedicated semantics; cannot arbitrarily mix counter and non-counter ops |

Never use logged batches as a high-throughput bulk insert replacement across 100,000 independent partitions; **prepared async writes with bounded concurrency** usually fit better unless batch correctness specifically requires it.

### 25.2. Illustrative CQL Syntax

```sql
BEGIN BATCH
    UPDATE nosql_lab.products_by_id
    SET name = 'Áo navy'
    WHERE product_id = 'P-101';

    UPDATE nosql_lab.products_by_id
    SET stock = 12
    WHERE product_id = 'P-102';
APPLY BATCH;
```

Two mutations across two partitions do not isolate reads from partial visibility. In production, parameterize via the driver and evaluate batch sizes. This snippet illustrates syntax only, **not a recommendation for cross-partition batching** to boost throughput.

### 25.3. Calling Multiple `template.update` Calls in One Method Is Not a Batch

```java
template.update(queryA, updateA, ProductRow.class);
template.update(queryB, updateB, ProductRow.class);
```

These are two separate calls, neither grouped into a CQL batch nor wrapped in a transaction envelope merely because the method has an annotation or is named `updateTwoProducts`.

## 26. MongoDB, Redis, Cassandra, Neo4j: Pick One Source of Truth

The module covers four NoSQL models. A workflow might do:

```text
1. Cassandra: UPDATE products_by_id stock
2. MongoDB: INSERT order
3. Redis: DELETE cache:product:P-101
4. Neo4j: CREATE relationship Customer-BOUGHT-Product
```

There is no automatic shared transaction across all four stores. If Cassandra updates yet MongoDB insert fails, inventory and orders diverge.

### 26.1. Define Clear Authoritative Boundaries

Three practical patterns:

1. **Co-locate coupled invariants inside one store with suitable transactions** when intermediate states are unacceptable.
2. **Workflows/sagas** with operation IDs, per-step state, compensation, and idempotent retries when eventual completion is acceptable.
3. **Durable events/outboxes** updating Redis/Neo4j projections after source commits, using versions and event IDs to block duplicates or backward overwrites.

If Cassandra holds activity history while MongoDB owns orders, avoid forcing Cassandra into an "order transaction coordinator" simply because Cassandra supports single-row LWTs.

### 26.2. LWT Does Not Cover Redis Cache Invalidation

Even when `UPDATE ... IF version=7` wins, the subsequent `DEL` in Redis can time out. Design cache invalidation/refresh and versioning policies; never claim both stores update atomically.

### 26.3. Cassandra Event Tables as Projection Sources Need Sufficient Retention

Using Cassandra for event history involves partitions/buckets, TTL, and compaction. If events serve as the **source for rebuilds**, never set a TTL shorter than the replay/recovery window. Message TTL is not just disk optimization; it determines whether state can be reconstructed from history.

## 27. Security: Tenant Controls and Mutation Scoping

A syntactically valid CQL query can still violate access controls.

Suppose `product_id` is a global string key. If multiple tenants share IDs or differ in permissions, an API querying solely by request ID can mutate another tenant's data.

### 27.1. Tenant-Aware Primary Keys

One design:

```sql
CREATE TABLE nosql_lab.products_by_tenant (
    tenant_id text,
    product_id text,
    name text,
    version bigint,
    PRIMARY KEY ((tenant_id), product_id)
);
```

Query/update by full key:

```sql
SELECT name, version
FROM nosql_lab.products_by_tenant
WHERE tenant_id = ?
  AND product_id = ?;
```

`tenant_id` must come from a **trusted authentication context**, never blindly from a client-supplied JSON body.

A single partition for an entire tenant can grow too wide for large tenants. Select composite partition keys/bucketing based on volume and access patterns rather than mechanically making `tenant_id` the sole partition key everywhere.

### 27.2. Never Concatenate User Field/Table Names into CQL

```java
// Anti-pattern: injection / unsafe query construction risk.
String cql = "SELECT * FROM " + request.tableName()
    + " WHERE " + request.fieldName() + " = '"
    + request.value() + "'";
```

Values must bind via prepared statements. If table/column names can be selected dynamically, enforce a **fixed allowlist** and role checks, as CQL identifiers cannot bind like values everywhere.

### 27.3. Restrict Cassandra Account Privileges

- Read-only services need no `MODIFY` permissions.
- Import jobs may need `WRITE` without `ALTER`/`DROP` keyspace.
- Backups/admin use separate accounts following least privilege.
- Enforce transport TLS, secrets management, log masking, and datacenter access controls.
- Never leak another tenant's sensitive data in exception logs or tracing labels.

A `DELETE`/update hitting the right partition for the wrong tenant is still a security vulnerability, not merely a code bug.

## 28. Performance and Observability: Know What CQL Actually Runs

Whether using repositories, templates, or the driver, essential metrics are:

| Metric | What to Monitor |
| --- | --- |
| Query latency P50/P95/P99 | SLOs for point reads, LWTs, and pagination |
| Query timeouts/unavailable | Overload or replica/CL failures |
| LWT latency and contention | Hot partitions, conflict rates, Paxos round trips |
| Retry attempts | Is retrying amplifying load while Cassandra degrades? |
| In-flight requests / queues | Backpressure in the Java driver |
| Tombstones scanned | TTL/null/deletes causing read amplification |
| Partition size distribution | Wide/hot partitions |
| SSTable counts, compaction backlog | Many cell versions, I/O pressure |
| Pool waits, coordinator errors | Network or driver bottlenecks |
| Schema/mapping errors | Data drift, wrong property paths |
| Business outcomes | `APPLIED`, `NOT_FOUND`, `CONFLICT`, `UNKNOWN` |
| Cross-store projection lag | Have Redis/Neo4j caught up to source versions? |

### 28.1. Use Query Tracing Only Under Control

Cassandra supports tracing to diagnose queries. Tracing adds overhead and can capture sensitive data; never enable it broadly in production. Sample carefully and protect logs per policy.

### 28.2. Prepared Statements Do Not Fix Bad Query Plans

Preparing `SELECT ... WHERE non_key_column = ?` does not make the query valid or fast. Efficiency comes mainly from **proper partition/clustering keys**, bounded partition sizes, and suitable indexes.

### 28.3. Never Confuse Returned Row Count with Scan Cost

A query returning 10 rows may scan many tombstones across multiple SSTables and replicas. When tail latency rises, inspect workloads and storage metrics rather than simply bumping read timeouts in Spring.

### 28.4. Clocks and Timestamps Affect Lost Updates

Cassandra reconciles writes using timestamps. If writer/host clocks drift heavily or apps inject future timestamps, newer business mutations can lose to older writes carrying larger timestamps. Query/update templates cannot fix clock skew. Monitor clock sync and avoid custom write timestamps.

## 29. Integration Testing Matrix

A unit test asserting `template.update` was called cannot prove whether Cassandra created rows, generated tombstones, or resolved LWTs. Run integration tests against real Cassandra with matching Spring Data mappings, schemas, and topology.

| Scenario | What to Assert |
| --- | --- |
| `selectOne` by primary key | Exact entity and mapped property/column names |
| `selectOne` missing | Empty result, no mutation issued |
| Query missing partition key | Rejected or flagged in review; never slips into production as cheap |
| Template single-field update | Other columns remain intact |
| Template update on missing ID | Proves upsert/partial-row behavior |
| Plain CQL `INSERT` on existing ID | Does not throw MongoDB-style duplicate-key error |
| First `INSERT IF NOT EXISTS` | `[applied]=true` |
| Subsequent `INSERT IF NOT EXISTS` | `[applied]=false` |
| `UPDATE IF EXISTS` on missing row | Does not create a new row |
| CAS matching version | Updates and advances version |
| CAS stale version | Not-applied; data untouched |
| Two concurrent CAS on same version | Both cannot apply under the condition |
| HTTP PATCH omitted field | Does not clear column |
| HTTP PATCH null field | Clears/tombstones per contract when requested |
| Prepared binding `UNSET` | Preserves column untouched |
| Write TTL and read remaining TTL | Accurate seconds/range; unrelated columns do not refresh |
| Retry TTL after lost ACK | Does not extend absolute expiration |
| Counter retry | Does not double-apply intent |
| Read with `LOCAL_ONE` vs `LOCAL_QUORUM` | Behavior understood under topology and lag |
| Paging | Does not load unbounded data into memory |
| Driver timeout after commit | Returns `UNKNOWN`/reconciles; never reports rollback |
| Failed batch mutation | Not treated as SQL transaction |
| Combined Redis/Neo4j projections | Events/versions/idempotency block backward overwrites |
| Multiple tenants | Cannot query or mutate another tenant's data |
| Bad codec or legacy data types | Classified error instead of fake `NOT_FOUND` |

### 29.1. Unit Testing Three-State Logic

```java
@Test
void keepDoesNotSetOrDeleteName() {
    FieldChange<String> change = new Keep<>();

    Update update = nameUpdate(change);

    // Verify command mapping by inspecting actual CQL
    // in integration tests; do not only mock updates.
    assertNotNull(update);
}

@Test
void setValueRequiresNonNullName() {
    assertThrows(
        NullPointerException.class,
        () -> new SetValue<String>(null)
    );
}
```

Unit tests check local logic only; **integration tests** reading back from Cassandra are needed to prove field preservation and tombstone semantics.

### 29.2. Integration Test: Unconditional Update Can Create a Row

```java
@Test
void ordinaryUpdateCanCreatePartialRow() {
    String id = "P-NEW-01";

    // Test setup ensures id does not exist yet.
    session.execute(
        session.prepare(
            "UPDATE nosql_lab.products_by_id " +
            "SET name = ? WHERE product_id = ?"
        ).bind("Tên mới", id)
    );

    Row row = session.execute(
        session.prepare(
            "SELECT name, stock FROM nosql_lab.products_by_id " +
            "WHERE product_id = ?"
        ).bind(id)
    ).one();

    assertNotNull(row);
    assertEquals("Tên mới", row.getString("name"));
    assertTrue(row.isNull("stock"));
}
```

Tests must run in an isolated keyspace with cleanup and never touch production data. This demonstrates **CQL semantics** directly without needing a template; follow-up tests via `template.update` confirm the mapper emits the expected mutation.

### 29.3. Integration Test: LWT Rejects Stale Version

```java
@Test
void conditionalUpdateRejectsStaleVersion() {
    session.execute(
        session.prepare(
            "INSERT INTO nosql_lab.products_by_id " +
            "(product_id, name, version) VALUES (?, ?, ?)"
        ).bind("P-CAS-01", "Gốc", 7L)
    );

    PreparedStatement cas = session.prepare(
        "UPDATE nosql_lab.products_by_id " +
        "SET name = ?, version = ? " +
        "WHERE product_id = ? IF version = ?"
    );

    Row first = session.execute(
        cas.bind("A", 8L, "P-CAS-01", 7L)
    ).one();

    Row second = session.execute(
        cas.bind("B", 8L, "P-CAS-01", 7L)
    ).one();

    assertNotNull(first);
    assertNotNull(second);
    assertTrue(first.getBoolean("[applied]"));
    assertFalse(second.getBoolean("[applied]"));
}
```

This tests **sequential stale versions**. To test real concurrency, run two concurrent clients with the same `expectedVersion` on a test cluster and assert only one applies and final state is consistent.

## 30. Case-Study Exercises

### Exercise A: Rename Update Creates a New Product

A service calls `template.update(queryById, Update.set("name","Áo navy"), ProductRow.class)` for an ID that never existed.

**Question:** can this be treated as a not-found error? If business rules require update-existing, how do you fix it?

**Hint:** ordinary CQL `UPDATE` has upsert semantics and can create partial rows. Use conditional `IF EXISTS` via the appropriate API, inspect `[applied]`, and avoid separate exists-then-update checks.

### Exercise B: Porting a Create API from MongoDB to Cassandra

A team replaces `MongoCollection.insertOne` with `CassandraTemplate.insert`, expecting duplicate IDs to be rejected.

**Question:** which assumption is wrong, and what is the create-only alternative?

**Hint:** CQL `INSERT` normally upserts; use `INSERT ... IF NOT EXISTS` and handle LWT outcomes by operation ID.

### Exercise C: PATCH Wipes `currency`

A DTO carries only `name`, yet the mapper binds `currency=null` in the update.

**Question:** why is this both a data bug and a performance bug?

**Hint:** CQL null can clear cells and create tombstones; omitted fields must use `UNSET`/be omitted from the mutation, clearing only when explicitly requested and authorized.

### Exercise D: Two Requests Decrement Stock Concurrently

Both read `stock=12, version=7` and try to subtract one. Both unconditionally `SET stock=11`.

**Question:** what is wrong, and write the condition to prevent lost updates.

**Hint:** use `UPDATE ... SET stock=11, version=8 WHERE product_id=? IF version=7`. One CAS succeeds while the other conflicts; use an operation ID to resolve timeouts/retries.

### Exercise E: LWT Times Out After Commit

The first attempt with `IF version=7` actually applied, yet the ACK dropped. The retry gets `[applied]=false`.

**Question:** can we be sure another request won?

**Hint:** no; your own first attempt may have committed. Use operation ID/ledger evidence rather than blindly replaying with a newer version.

### Exercise F: TTL Shifts Deadline

A token must expire at 12:00; the app sends `USING TTL 3600` at 11:00 and retries at 11:30.

**Question:** what is the risk, and how should it be designed?

**Hint:** retrying shifts the deadline to 12:30; persist absolute `expiresAt`, compute remaining TTL, check business expiration on reads, and enforce idempotency.

### Exercise G: `SELECT` 100 Rows Yet High Latency

`events_by_account` has a very wide partition with many tombstones. The query has `LIMIT 100`.

**Question:** why is it still slow?

**Hint:** the server may scan through many deleted/expired rows; apply bucketing, TTL/compaction/repair policies, and monitor tombstone metrics.

### Exercise H: Two Datastores Need Simultaneous Updates

Cassandra deducts inventory, then MongoDB times out creating the order; Redis cache has not been invalidated yet.

**Question:** do Cassandra batches or LWTs roll back MongoDB/Redis?

**Hint:** no; choose an authoritative transaction source or use sagas/outboxes, operation IDs, and reconciliation.

## 31. CassandraTemplate Code Review Checklist

1. **Does the query have a complete/appropriate partition key?** Is the code treating Cassandra like ad-hoc SQL/MongoDB?
2. **Do entity mappings match CQL column names?** Are Java properties and raw CQL names kept distinct?
3. **How many rows does `SELECT` return?** Are paging, memory, and backpressure bounded?
4. **Are projections kept separate from write entities?** Is there any risk of writing back missing fields?
5. **Does template update target only requested fields?**
6. **Is it clear default `UPDATE` can upsert?** If update-existing is required, is `IF EXISTS` used?
7. **Is it clear plain `INSERT` is not create-only?** If unique-create is required, is `IF NOT EXISTS` used?
8. **When CAS is needed, does the query use `IF version=?` and read `[applied]`?**
9. **Are `[applied]=false` and timeout/`UNKNOWN` kept distinct?**
10. **Does PATCH separate absent/null/value?** Could binding `NULL` generate unintended tombstones?
11. **Does TTL use seconds with a fixed deadline across retries?**
12. **Are counters/mutations idempotent by intent?**
13. **Do CL and serial CL fit datacenter/RF and SLAs?**
14. **Have hot partitions or LWT contention been measured?**
15. **Is `ALLOW FILTERING` avoided as a default fix?**
16. **Is unnecessary cross-partition batching avoided?**
17. **Is it clear logged batches are not SQL ACID transactions?**
18. **Are operation IDs, deadlines, and retry budgets in place for network timeouts?**
19. **Are Spring Retry, gateway, and driver retries prevented from stacking?**
20. **Are fields allowlisted, tenants enforced, and parameters bound?**
21. **Are `APPLIED`/`CONFLICT`/`UNKNOWN` outcomes, latency, and replica errors logged?**
22. **Do real-Cassandra tests cover mapping, upserts, LWTs, TTLs, tombstones, and paging?**
23. **Are repair, compaction, TTL, and backups planned when deleting data?**
24. **When syncing Redis/MongoDB/Neo4j, are source of truth and reconciliation clear?**

## 32. Summary

- **`CassandraTemplate` fits when explicit query/update control is needed alongside Spring Data entity mapping**, rather than relying solely on derived repository methods.
- **Cassandra does not support arbitrary queries on any field**: start from partition/clustering keys and access patterns.
- **`Query`/`Criteria` build predicates and `Update` targets written fields**, without automatically turning updates into fully guarded PATCHes or transactions.
- **Ordinary CQL `INSERT` and `UPDATE` can upsert**; for create-only or update-existing semantics, use `IF NOT EXISTS`/`IF EXISTS` and check `[applied]`.
- **Preventing lost updates requires conditional versions/LWT**, not just a field named `version` or a pre-update read.
- **CQL `NULL` differs from `UNSET`**; binding `NULL` can create tombstones and delete columns, whereas `UNSET`/omitting mutations leaves columns intact.
- **TTL is per value and in seconds**; retries can shift relative expiration, requiring absolute business deadlines when strict.
- **CL, `SERIAL`/`LOCAL_SERIAL`, write timestamps, and repair each have narrow scopes**, never providing system-wide transactions or eliminating all stale reads.
- **Paging state and page size differ from `LIMIT` and offset pagination**; watch tombstone scans, hot partitions, and heap usage.
- **Post-send timeouts can be `UNKNOWN`**, never proof the mutation did not commit. Safe retries require operation IDs, idempotency policies, and reconciliation.
- **`CqlSession` is an intentional escape hatch** when templates cannot express LWTs or driver options clearly; pick the right abstraction layer instead of hiding vital semantics.
- **Cassandra, MongoDB, Redis, and Neo4j do not share a common transaction**; design sources of truth, outboxes/sagas, and projection versioning where needed.

## 33. References to Verify During Implementation

Because APIs and operational behavior can evolve across versions, consult the docs matching your project before copying code:

- **Spring Data Apache Cassandra — Reference Documentation:** entity mapping, `CassandraTemplate`, `CassandraRepository`, query and write options.
- **Apache Cassandra — CQL Data Manipulation:** `INSERT`, `UPDATE`, `DELETE`, `IF EXISTS`, `IF NOT EXISTS`, TTL, TIMESTAMP.
- **Apache Cassandra — Data Modeling:** partition keys, clustering keys, denormalization, query-driven schemas.
- **Apache Cassandra — Lightweight Transactions:** Paxos scope, serial consistency, costs, and failure semantics.
- **Apache Cassandra — Tombstones/Repair/Compaction:** TTL, `gc_grace_seconds`, zombie data, and read amplification.
- **DataStax/Apache Cassandra Java Driver 4.x API:** `CqlSession`, `PreparedStatement`, `BoundStatement`, `ResultSet`, paging, idempotence, and CL.

This is study material authored at the Knowledge stage. Actual behavior of Spring Data Cassandra, drivers, mappers, LWTs, and operational parameters must be verified with **integration tests on the exact Cassandra version and topology you will deploy**.
