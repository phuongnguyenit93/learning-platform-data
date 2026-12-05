# Mapping, Conversion, and Schema Mismatch Errors in Spring Data Cassandra

## 1. Why Are These Errors Hard to Spot?

In **Spring Data Cassandra**, a Java object is not written directly to Apache Cassandra. Data passes through multiple layers: entity metadata (`@Table`, `@PrimaryKey`, `@Column`), Spring Data converters, Cassandra Java Driver codecs, CQL statements, and finally the actual table in the cluster. Reading occurs in the reverse direction. A mismatch at any layer can cause `repository.save(...)`, `repository.findById(...)`, `CassandraTemplate`, or a CQL query to fail.

```mermaid
flowchart LR
    A[Java Entity] <--> B[Spring Data mapping\nMappingCassandraConverter]
    B <--> C[Conversion service\nCustom converters]
    C <--> D[Cassandra Java Driver\nType codecs]
    D <--> E[CQL + table schema\nApache Cassandra]
```

In relational databases, developers often think of entities and tables first and design queries afterward. Cassandra is characterized by **query-driven table design**: the partition key determines data placement, clustering keys determine ordering within a partition, and CQL types determine how the driver reads/writes data. Consequently, a mapping error sometimes surfaces as a CQL error, while a query or data type error can appear while a repository is converting an entity.

After this lesson, you should be able to distinguish three failure categories:

1. **Mapping:** mismatched table/column names, property names, primary keys, or entity metadata.
2. **Conversion/codec:** incompatible Java types, CQL types, or value conversion rules.
3. **Schema:** the actual table in the keyspace differs from the structure assumed by the application, including discrepancies across environments or deployment versions.

## 2. A Valid Model as a Reference Baseline

Suppose a service needs to list orders by customer, newest first. A Cassandra table suited to that query might be:

```sql
-- Keyspace commerce has already been created and configured.
CREATE TABLE IF NOT EXISTS commerce.orders_by_customer (
    customer_id text,
    created_at  timestamp,
    order_id    timeuuid,
    amount      decimal,
    status      text,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Here, `customer_id` is the **partition key**; `created_at` and `order_id` are **clustering columns**. An order is identified by all three key components. CQL `timestamp` corresponds naturally to `Instant`, `timeuuid` to `UUID`, and `decimal` to `BigDecimal` in Java.

An illustrative mapping:

```java
// OrderKey.java
@PrimaryKeyClass
public class OrderKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private String customerId;

    @PrimaryKeyColumn(name = "created_at", ordinal = 1,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID orderId;

    // Constructor, getters/setters, equals, and hashCode omitted.
}

// OrderByCustomer.java
@Table("orders_by_customer")
public class OrderByCustomer {
    @PrimaryKey
    private OrderKey key;

    @Column("amount")
    private BigDecimal amount;

    @Column("status")
    private String status;

    // Constructor and getters/setters omitted.
}
```

These annotations belong to Spring Data Cassandra (`org.springframework.data.cassandra.core.mapping`). To run the example in a real project, add imports, constructors, accessors, and consistent `equals`/`hashCode` for the key class. The `commerce` keyspace must be configured on the connection or explicitly specified in queries; `@Table("orders_by_customer")` only provides the table name and does not guarantee the application connects to the right keyspace.

Compare both sides before troubleshooting:

| Component | CQL Declaration | Java Declaration | What Must Match |
| --- | --- | --- | --- |
| Table | `commerce.orders_by_customer` | `@Table("orders_by_customer")` | Table name and active keyspace |
| Partition key | `customer_id text` | `String customerId` | Column name, type, `PARTITIONED` role |
| Clustering key | `created_at timestamp` | `Instant createdAt` | Key position, type, and clustering order |
| Clustering key | `order_id timeuuid` | `UUID orderId` | Key position, compatible UUID type |
| Value | `amount decimal` | `BigDecimal amount` | Numeric type with appropriate precision |
| Value | `status text` | `String status` | Value encoding and conversion rules |

`@PrimaryKeyColumn(ordinal = ...)` describes the key component's position on the mapping side; `DESC`/`ASC` data ordering is a **CQL schema** property and must be verified separately. Do not assume that merely changing a Java annotation alters Cassandra's primary key or clustering order.

## 3. Distinguishing Errors by Originating Layer

| Group | Common Symptoms | Check First |
| --- | --- | --- |
| Metadata/mapping | `MappingException`, property-not-found or invalid key mapping messages | `@Table`, `@Column`, `@PrimaryKeyClass`, field/getter/constructor names |
| Spring conversion | `ConverterNotFoundException`, `ConversionFailedException`, errors inside custom converters | Property types, `@ReadingConverter`, `@WritingConverter`, input data |
| Driver codec | `CodecNotFoundException` or messages stating a CQL value cannot be encoded/decoded | CQL type, Java type received from driver, registered codecs |
| CQL/schema | `InvalidQueryException`, `unconfigured table`, `Undefined column name`, bind marker type errors | Actual keyspace, `system_schema`, generated CQL statement |

**The exception name is only a clue, not a conclusion.** Spring may translate certain driver query errors into `DataAccessException` or specialized exceptions; exceptions from mapping, converters, or the driver may also sit inside the `cause` chain. Exact class names and wrapping depend on Spring Data Cassandra, Spring, and Cassandra Java Driver versions. Always inspect the **root cause** and related CQL before choosing a fix.

### 3.1. Table, Column, and Property Name Errors

For example, an entity declares `@Column("order_status")` while the table only has `status text`. When the application writes or generates a query using `order_status`, Cassandra may return an undefined column error. If a read query does not select an expected column, a property might become `null` or raise an error depending on the read path and configuration; missing values do **not always** trigger an immediate exception.

Common causes:

- Renaming a Java field without updating `@Column`, or assuming `camelCase`-to-`snake_case` conversion works automatically in every configuration.
- Using the wrong table name, wrong keyspace, or running the application against a cluster from another environment.
- Entity missing a usable constructor/accessor, improper immutable object configuration, or incomplete primary key metadata.
- Renaming a column in code before the schema migration has been deployed.

**How to handle:** compare actual column names against annotations, verify the session's keyspace, and use explicit `@Column("cql_column_name")` where ambiguity is likely. If a column must be renamed in a live system, design a backward-compatible migration rather than changing one side abruptly.

### 3.2. Primary Key and Key-Based Query Errors

In Cassandra, the primary key defines storage layout, not merely record identity. If you map a clustering column as a partition column or omit a key component, statements generated by a repository or `CassandraTemplate` may become invalid or fail to target the right data.

For instance, with the table in section 2, the following query is **incompatible** with the designed key:

```sql
-- Wrong expectation: status is neither a partition key nor a clustering key of the table.
SELECT * FROM commerce.orders_by_customer WHERE status = 'PAID';
```

Do not add `ALLOW FILTERING` just to make the query pass validation: Cassandra may have to scan many partitions, causing high latency and load. If querying by status is a primary requirement, evaluate a dedicated table model for that access pattern (e.g., a table keyed by status and time bucket) along with its write update strategy; index choices must be evaluated against Cassandra version, data distribution, and real load.

For `findById`, you must supply **the exact key object containing all components**. An `OrderKey` missing `customerId`, `createdAt`, or `orderId` does not fully identify a row. Changing the primary key or clustering order cannot be solved by editing Java annotations alone; it normally requires a new table and data migration.

### 3.3. Java ↔ CQL Type and Codec Errors

Do not treat similarly named types as interchangeable:

| CQL Type | Common Matching Java Type | Incompatibility Example |
| --- | --- | --- |
| `text`/`varchar` | `String` | Entity uses `BigDecimal` while data stores formatted currency strings |
| `decimal` | `BigDecimal` | Writing string `"1.250,00"` to a numeric column; parsing mismatch |
| `timestamp` | `Instant` | Using `LocalDate` as if timestamp holds only a date |
| `date` | `LocalDate` | Assigning `Instant` to a date-only column without time |
| `uuid`/`timeuuid` | `UUID` | Using a non-UUID string or wrong UUID version for `timeuuid` |
| `list<text>` | `List<String>` | Entity uses `List<Integer>` while CQL requires `text` elements |

Driver codecs handle supported **Java ↔ CQL** representations; Spring Data converters additionally handle **domain type ↔ storage type**. For example, if an application's `OrderStatus` enum is stored as code strings `N`/`P`, it should have an explicit converter rather than expecting the driver to infer the enum's business meaning.

#### Example: Reading/Writing Legacy Status Codes with Custom Converters

Suppose the `status text` column stores `N` for new orders and `P` for paid orders:

```java
enum OrderStatus { NEW, PAID }

@ReadingConverter
public class OrderStatusReadConverter implements Converter<String, OrderStatus> {
    @Override
    public OrderStatus convert(String value) {
        return switch (value) {
            case "N" -> OrderStatus.NEW;
            case "P" -> OrderStatus.PAID;
            default -> throw new IllegalArgumentException(
                    "Unknown order status code: " + value);
        };
    }
}

@WritingConverter
public class OrderStatusWriteConverter implements Converter<OrderStatus, String> {
    @Override
    public String convert(OrderStatus value) {
        return switch (value) {
            case NEW -> "N";
            case PAID -> "P";
        };
    }
}

@Configuration
public class CassandraConversionsConfig {
    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
                new OrderStatusReadConverter(),
                new OrderStatusWriteConverter()));
    }
}
```

In the entity, the corresponding property becomes `@Column("status") private OrderStatus status;`. These converters use `org.springframework.core.convert.converter.Converter`, Spring Data's `@ReadingConverter`/`@WritingConverter`, and Spring Data Cassandra's `CassandraCustomConversions`. The example uses Java 17+ switch syntax; classes are shown together for illustration—in production, place them in proper files with imports and verify how custom conversions are configured in your project version.

**Reading** an unsupported code `X` intentionally throws an error. This signals that actual stored data no longer conforms to the convention the service expects, instead of silently falling back to a default value and corrupting business logic. Before introducing a new code, evaluate compatibility with older application versions that may share the table.

### 3.4. Schema Mismatches Across Deployments

A notoriously hard-to-reproduce bug is code that works locally but fails on staging/production. For example:

- Local has `amount decimal`; production still has `amount text` from an older release.
- A new application version writes `source`, but the migration adding `source text` has not finished yet.
- The service reads the right table name, yet the session connects to a different keyspace.
- Overlapping deployment instances read/write data using two different encoding conventions.

In Cassandra, **editing a Java class does not alter the cluster schema**. New tables/columns and data backfill processes must be managed via controlled migrations. Notably, you cannot arbitrarily change an existing table's primary key structure with `ALTER TABLE`; the standard approach is creating a new query-oriented table, migrating/backfilling data, switching read/write traffic, and retiring the old table.

## 4. A Practical Diagnostic Workflow

### Step 1 — Identify the Operation and Root Error

Record the operation (`save`, `findById`, custom repository query, or `CassandraTemplate`), application version, table/keyspace, entity, and timestamp. Find the deepest exception in the `cause` chain along with the associated CQL or prepared statement. Do not log full bind parameters, personal data, or credentials.

Ways to interpret common messages:

| Symptom | Primary Hypothesis | Verification Action |
| --- | --- | --- |
| `unconfigured table ...` | Wrong table or keyspace, migration not run | Check session and `system_schema.tables` |
| `Undefined column name ...` | Property/`@Column` name diverges from schema | Compare columns in actual CQL and query |
| `CodecNotFoundException` | Driver lacks a compatible type conversion path | Compare runtime Java type with CQL type and driver codecs |
| `ConverterNotFoundException` | Missing or misregistered Spring converter | Check converter input/output types and bean config |
| `ConversionFailedException` | Converter or read data does not match expected format | Inspect the specific value and root cause |
| PRIMARY KEY constraint error | Query incompatible with partition/clustering key | Compare `PRIMARY KEY` and `WHERE` predicates |
| Fails in only one environment | Schema or data differs across environments | Compare migration versions, keyspaces, column metadata |

### Step 2 — Verify the Cluster's Actual Schema

In `cqlsh`, you can describe the table:

```text
DESCRIBE TABLE commerce.orders_by_customer;
```

`DESCRIBE` is a `cqlsh` shell command (not a CQL statement executed directly via the driver). To query metadata using CQL, use:

```sql
SELECT column_name, type, kind, position, clustering_order
FROM system_schema.columns
WHERE keyspace_name = 'commerce'
  AND table_name = 'orders_by_customer';
```

Read the output to verify column names, types, partition/clustering columns, and positions. Also check which keyspace `CqlSession` and the Spring repository are using; do not infer the target environment solely from the application's profile name. Check the schema on the actual cluster/keyspace the instance connects to.

### Step 3 — Isolate Mapper vs. Driver/CQL

If you suspect conversion issues, you can temporarily run a minimal CQL query with `CqlSession` in a diagnostic environment:

```java
Row row = cqlSession.execute(SimpleStatement.newInstance(
        "SELECT amount, status FROM commerce.orders_by_customer " +
        "WHERE customer_id = ? LIMIT 1",
        customerId)).one();

if (row != null) {
    BigDecimal amount = row.getBigDecimal("amount");
    String statusCode = row.getString("status");
    // Inspect types/values before passing through the entity converter.
}
```

This example uses Cassandra Java Driver 4 APIs (`CqlSession`, `SimpleStatement`, `Row`). Run only against test data or controlled diagnostic tools, and avoid putting dynamic ad-hoc queries into high-throughput paths where prepared statements/repositories belong.

If the CQL query and CQL-typed getters succeed while entity reading fails, focus on mapping/converters. If even the CQL query fails, prioritize verifying schema, keyspace, bind values, or query bounds. This check **isolates the layer**, and does not replace reading the root cause or checking connectivity.

### Step 4 — Verify Data Validity and Presence

Do not assume every `null` field is a mapping bug. The row may not exist, the column may never have been written, TTL may have expired, or an older version may not have populated that field. Conversely, if Java uses primitives like `int`, a missing value can default to `0` on some mapping paths, causing silent business errors without a clear exception. Consider wrappers like `Integer`/`Long` for optional attributes and enforce null conventions at the business layer.

When a distributed system writes and reads concurrently, missing read results can also relate to **consistency level**, replica sync delay, or querying the wrong partition. Do not tweak converters when the real issue is a different lookup key, TTL, or read/write consistency. Similarly, overly broad scans and uncontrolled paging typically manifest as timeouts or poor performance rather than data conversion errors.

### Step 5 — Reproduce with Integration Tests

Tests using only mock objects cannot reliably catch schema/codec errors. Maintain integration tests against real Cassandra (for example via Testcontainers or a test environment), executing the service's **exact CQL migrations** and verifying at minimum:

1. Writing an entity with keys and all data types; reading it back via `findById` or `CassandraTemplate`.
2. Reading legacy data (such as `N`/`P` codes) and rows with `null` optional columns.
3. Testing bidirectional converters and handling of invalid codes.
4. Testing queries by partition/clustering keys, and pagination via paging state/`Slice` following Cassandra mechanics rather than assuming SQL offsets.
5. Confirming both old and new application versions can read the schema during compatible migration phases.

## 5. Fixing Errors Without Side Effects

### 5.1. Choosing the Fix at the Right Layer

| Confirmed Cause | Handling Approach | What Not to Do |
| --- | --- | --- |
| Wrong annotation/column name | Update `@Table`/`@Column`/primary key metadata to match canonical schema | Arbitrarily renaming columns on a live cluster |
| Incompatible Java type | Use the Java type matching CQL (`BigDecimal`, `Instant`, `UUID`, ...) | Stringifying values and writing to arbitrary columns |
| Domain format with custom codes | Define bidirectional converters, test legacy data | Swallowing exceptions and returning misleading defaults |
| Missing actual column | Deploy migration to add column and compatibility plan before use | Expecting annotations to auto-generate production migrations |
| Wrong primary key/query pattern | Design a query-oriented table and migrate data safely | Adding `ALLOW FILTERING` to mask design flaws |
| Environment divergence | Reconcile migration/schema versions on each keyspace | Manually patching production without tracking changes |

### 5.2. Deploying Backward-Compatible Schema Changes

For **columns outside the primary key**, a safe rollout path typically looks like:

1. Add a nullable column via migration, e.g. `ALTER TABLE commerce.orders_by_customer ADD source text;`.
2. Deploy an application version able to read both old rows without `source` and new rows with `source`.
3. Begin writing the new field; backfill if needed based on load and data policies.
4. Only after older instances are replaced should mandatory business logic rely on the new field.

For changes to **column types, partition keys, or clustering keys**, evaluate creating a new table and migrating traffic; whether Cassandra permits or rejects an `ALTER` operation does not guarantee data semantics are preserved. Additionally, during dual-write phases, handle per-branch failures, idempotency, and data reconciliation strategies.

### 5.3. Classifying Errors for Service/API Handling

- **Deterministic config/mapping/conversion/schema errors:** fix code, converters, migrations, or data. Retrying the same input will usually fail identically; do not retry infinitely.
- **Transient cluster or connectivity errors:** consider bounded retries with backoff and appropriate **idempotency** conditions. Retrying Cassandra writes requires understanding consistency, timeouts, and the possibility that the statement was already applied on some replicas.
- **Invalid input data:** validate at the API/domain boundary before persistence and return clear client messages; avoid letting codec/schema exceptions serve as input validation.

Do not turn mapping or conversion failures into `Optional.empty()` or "not found". For read endpoints, internal failures should be logged with a correlation ID and return a controlled system error; do not expose raw stack traces, CQL with bound values, or cluster topology externally. Metrics segmented by error type, table, and deployment version help detect schema drift.

## 6. Practice Scenario: A Small Change Causing a Big Failure

**Context.** The `orders_by_customer` table has `amount decimal`, and the legacy entity declared `BigDecimal amount`. After a UI update, a developer changes the field to `String amount` to hold display strings like `"1.250,00"`, without changing Cassandra's column type. The order-writing API begins failing during query binding or type conversion.

**Analysis.** Display strings depend on locale, whereas `decimal` represents exact decimal numbers. This change mixes two responsibilities: persisting monetary values and formatting for UI display. Exceptions may arise in Spring conversion or driver codecs depending on the access path and registered converters. The root cause and `amount decimal` metadata show a type mismatch; adding retries or auto-creating tables will not resolve it.

**Fix.** Restore `BigDecimal amount` in the entity; parse `"1.250,00"` into a number at the API boundary using explicit locale rules, validate, and store `BigDecimal`; format to a string only when building UI DTOs. Add integration tests for writing/reading decimals and API tests for valid/invalid input formats.

**Schema variation.** If a very old version created `amount text` in one environment, you cannot simply edit the entity and call it done. Verify each schema, choose a compatible migration or new table, and migrate data cleanly before rolling out across all instances.

## 7. Checklist Before Closing an Incident

- [ ] Confirmed application version, Cassandra Java Driver/Spring Data versions, cluster, keyspace, and actual table.
- [ ] Read the root cause and determined whether the failure comes from mapping, conversion, codec, or CQL/schema.
- [ ] Compared `@Table`, `@Column`, and `@PrimaryKeyClass` against `system_schema`, including partition/clustering key order.
- [ ] Verified Java/CQL types, `null` handling, legacy formats, and bidirectional converter registration.
- [ ] Verified queries align with partition keys, avoided arbitrary scans, and checked paging/performance.
- [ ] Put a migration/compatibility strategy in place if the schema or data encoding changed.
- [ ] Added integration tests writing/reading against a real schema with old, new, and edge-case data.
- [ ] Ensured logs/metrics suffice for reconciliation without leaking sensitive data; avoided infinite retries on deterministic errors.

In Spring Data Cassandra, the reliable approach is to **trace the exact error layer** and cross-check the entity, converters, CQL, and live schema together. Understanding partition keys, data types, and read/write paths lets you fix incidents at the root, preserve data consistency, and prevent a mapping mistake from escalating into a system-wide performance or correctness issue.
