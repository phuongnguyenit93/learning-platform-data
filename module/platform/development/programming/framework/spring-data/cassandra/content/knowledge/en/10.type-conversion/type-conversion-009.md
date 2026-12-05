# Null Values, Conversion Errors, and Legacy Data

When using **Spring Data Cassandra**, a value read from Apache Cassandra passes through several layers: CQL data, the Java Driver, the entity mapper, and finally business logic. In a long-running system, not every row shares the exact same data shape as newer rows. Newly added columns may lack values on old rows; status codes from earlier releases may use a different format; or data written by another service may violate conventions expected by the current Java converter.

This lesson belongs to the **Type Conversion** chapter and focuses on answering three questions:

1. **What does a `null` value mean** when reading and writing Cassandra data?
2. **Where do conversion errors occur**, and how should they be detected and handled?
3. **How do you read legacy-version data** while still allowing schema and business logic to evolve?

These decisions directly affect `CassandraRepository`, `CassandraTemplate`, and `CqlTemplate`. They do not replace the requirements for query-driven table design, supplying full partition keys, handling paging, and controlling load in a distributed system.

## 1. Distinguishing four easily confused states

Never treat every "empty/missing" value as the same situation.

| Situation | Meaning | Consequence for the application |
| --- | --- | --- |
| Column **exists in schema**, old row never wrote a value | Cell has no value to read, typically observed as `null` | Can apply fallback or backfill |
| Column **exists in schema**, a `null` write occurred | In CQL, writing `null` usually deletes the cell value, generating a deletion marker (*tombstone*) | Not synonymous with "keep the old value" |
| Writing with **UNSET** on a statement parameter | Skips that column in the current write operation | Appropriate when you want to leave an existing field untouched |
| Column **does not exist in schema** of the queried table | Metadata lacks the column or migration has not run | CQL referencing the column will fail; converters cannot create columns |

A row lacking a value for a new column and a row whose value was explicitly deleted can both produce `null` on the read path. If business logic must distinguish the two states, **design explicit domain metadata** (such as a status flag or version), because `null` alone is not enough.

```mermaid
flowchart TD
    A["CQL row / cell"] --> B["Java Driver: CQL type, codec"]
    B --> C["Spring Data Cassandra: mapping, converter"]
    C --> D["Java Entity"]
    D --> E["Service: validation and legacy rules"]
    E --> F["API / use case"]
    G["Schema migration"] --> A
    H["Repository / CassandraTemplate / CqlTemplate"] --> A
```

**Principle:** the schema governs which columns exist; the driver governs how CQL values are read; converters govern translations between data types; services govern the business meaning of `null` or legacy values. Do not force one layer to take on another layer's responsibility.

## 2. Running example: orders with multiple data versions

Suppose a system stores orders by **tenant and day** to serve an API listing orders for a given day. CQL table:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id      text,
    order_day      date,
    order_id       uuid,
    status_code    text,
    total_minor    bigint,
    data_version   int,
    PRIMARY KEY ((tenant_id, order_day), order_id)
);
```

`(tenant_id, order_day)` is the composite partition key; `order_id` is the clustering column. Repository queries must supply both `tenant_id` and `order_day` to read a specific partition. This example serves to illustrate type conversion; in a system with large tenants, evaluate partition size, bucketing, and actual traffic before using this table in production.

Imagine three generations of records already written:

| Record generation | `status_code` | `total_minor` | `data_version` | Interpretation |
| --- | --- | ---: | ---: | --- |
| V1 | `"paid"` | `null` | `null` | Old row lacking minor-unit amount or version |
| V2 | `"PAID"` | `120000` | `2` | Standardized casing and added monetary amount |
| V3 | `"REFUNDED"` | `120000` | `3` | Introduced a new status code |

These values are **illustrative data** only. You cannot infer that every row with `data_version = null` definitely belongs to V1: missing versions could also stem from a buggy writer or a migration job. Versioning conventions must be defined and reconciled system-wide.

## 3. Null on read: use Java reference types when data may be missing

For CQL columns that may return `null`, Java entities should use types capable of holding `null`:

| CQL | Suitable Java type when nullable | Types requiring caution |
| --- | --- | --- |
| `int` | `Integer` | `int` |
| `bigint` | `Long` | `long` |
| `boolean` | `Boolean` | `boolean` |
| `timestamp` | `Instant` | Synthesized default timestamps |
| `text` | `String` or value object via converter | Enum requiring every value to be valid immediately |

Never let a missing `total_minor` silently turn into `0` simply because the entity declares `long`. In payments, "amount unknown" and "amount equals 0" are two distinct states.

Illustrative entity mapping:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.*;

@PrimaryKeyClass
public class OrderKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "order_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate orderDay;

    @PrimaryKeyColumn(name = "order_id", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private UUID orderId;

    public OrderKey() {}
    // Add constructor, getters/setters, equals(), and hashCode().
}

@Table("orders_by_tenant_day")
public class OrderRecord {
    @PrimaryKey
    private OrderKey key;

    @Column("status_code")
    private StatusCode statusCode;

    @Column("total_minor")
    private Long totalMinor;

    @Column("data_version")
    private Integer dataVersion;

    public OrderRecord() {}
    // Add constructor, getters/setters, and getKey().
}
```

`OrderKey` is the entity ID and requires value-based equality semantics. `StatusCode` is the value object defined in a later section. These classes are **mapping skeletons**; complete the noted methods before using them in a real project.

A repository using the full partition key:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository
        extends CassandraRepository<OrderRecord, OrderKey> {

    @Query("SELECT * FROM orders_by_tenant_day " +
           "WHERE tenant_id = ?0 AND order_day = ?1 LIMIT 50")
    List<OrderRecord> findInDay(String tenantId, LocalDate orderDay);
}
```

`findInDay` can return rows with `statusCode = null`, `totalMinor = null`, or `dataVersion = null`. The repository does not invent business defaults for these cases. Using `LIMIT` does not replace paging for large datasets, nor does it permit arbitrary filtering on `status_code` unless the table supports that access pattern.

## 4. Null on write: difference between `null` and UNSET

In CQL, assigning a regular column to `null` deletes the column's value, for example:

```sql
-- Clear the status_code value on a specific row.
UPDATE orders_by_tenant_day
SET status_code = null
WHERE tenant_id = ?
  AND order_day = ?
  AND order_id = ?;
```

Deletions are tracked by Cassandra using **tombstones**, which are necessary for replicas to converge properly in a distributed system. Excessive writes/deletes like this on a hot read path can increase scan and compaction overhead.

In the Java Driver, a **bound statement** can distinguish between a parameter bound to a value, bound to `null`, or left **UNSET**. In an `UPDATE` where a column is left UNSET, Cassandra does not touch that cell. For your specific insert/update statement and driver version, verify exact parameter binding behavior and actual semantics before relying on it.

Business example: a PATCH request modifies only `total_minor` and **omits** `status_code`. If code constructs an object with `statusCode = null` and calls a full-entity write, it risks accidentally deleting the old status depending on how Spring Data builds the statement and write configuration. Therefore:

- Distinguish a field that was **omitted** from a field sent to be **explicitly cleared**.
- Use queries that update only the intended columns, or a null-skipping/UNSET mechanism verified for your library version.
- Do not treat `save(entity)` as a field-by-field merge with HTTP PATCH semantics.
- For primary keys, never use `null` to represent a missing key component; validation must verify all partition and clustering key parts are present.

If you need to represent three states ("omitted / explicit null / value present"), the API DTO must carry **field presence metadata**, not merely a nullable Java property. `Optional` or an API-defined wrapper can help, provided serialization/deserialization and mapping are clearly designed.

## 5. Which layers can produce conversion errors?

A record may fail before an entity is even constructed, or only when a service interprets the data.

| Layer | Situation | How to handle |
| --- | --- | --- |
| **Schema/CQL** | Querying a non-existent column, wrong CQL type, or missing partition key | Check migrations, column names, CQL query, and actual schema |
| **Java Driver/codec** | Application reads column with wrong-type getter or incompatible custom codec | Use getter matching the CQL type; inspect codec and raw data |
| **Spring Data mapping** | Entity constructor missing parameter, unregistered converter, unable to convert property type | Check `@Table`, `@Column`, constructor mapping, and custom conversions |
| **Custom converter** | Unknown status string, malformed amount, out-of-range value | Choose strict or tolerant rules; record offending data |
| **Business validation** | Null in required business field, retired status code, negative amount | Return appropriate domain error, quarantine, and remediate data |

Specific exception class names vary across Spring Data and driver versions; you may see codec, mapping, or conversion errors wrapped inside a higher-level Spring Data exception. **Diagnosis should rely on the root cause, CQL type, column, and row key**, rather than just the outermost exception class name.

### Do not conflate corrupt data with legitimately missing data

- `status_code = null` on a V1 record may be a **documented missing-data state** needing fallback.
- `status_code = "REFUNDED"` on a newer record may be a **valid code from a newer version** that an older service does not yet recognize.
- `status_code = "P@!D"` may be **corrupted data**, needing handling as invalid data.

If you convert all of them into `PAID` or `UNKNOWN` and write them back, the application loses information and masks incidents. Separate the **original raw value**, the **interpreted state**, and the **allowed business actions**.

## 6. Custom converter capable of reading legacy status codes

A practical approach is mapping `text` from Cassandra into a **value object that preserves the original string**. The service interprets legacy values, while unrecognized data remains intact.

```java
public record StatusCode(String raw) {
    public StatusCode {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(
                    "Status code must not be blank");
        }
    }
}
```

Corresponding converters:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@ReadingConverter
public final class StringToStatusCode
        implements Converter<String, StatusCode> {

    @Override
    public StatusCode convert(String source) {
        return new StatusCode(source);
    }
}

@WritingConverter
public final class StatusCodeToString
        implements Converter<StatusCode, String> {

    @Override
    public String convert(StatusCode source) {
        return source.raw();
    }
}
```

`@ReadingConverter` and `@WritingConverter` clarify conversion direction. `StatusCode` does not mutate the original data, so an unrecognized `"refunded_v2"` code can still be read into a value object without being coerced into a different status. For null properties, Spring Data typically handles null at the mapping layer; the converter above only receives **non-null strings**, so do not expect it to be invoked to synthesize a default object for absent cells.

Register custom conversions in Spring Data Cassandra configuration, for instance in an application with compatible auto-configuration:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
public class CassandraConversionConfig {

    @Bean
    public CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
                new StringToStatusCode(),
                new StatusCodeToString()));
    }
}
```

This is an example of **converter registration**, not a full connection/session configuration. Depending on your Spring Boot/Spring Data Cassandra version and whether the project manually configures `CassandraMappingContext`/`CassandraConverter`, ensure this custom conversions bean is actually used by the mapping converter and does not inadvertently override other needed conversions. Verify with a round-trip test against Cassandra.

### 6.1. Interpreting legacy data at the business layer

For example, a service accepts `"paid"` from V1 and `"PAID"` from V2 as the same state, without guessing that unknown new values mean `PAID`:

```java
import java.util.Locale;

public enum PaymentState {
    NEW, PAID, REFUNDED, MISSING, UNRECOGNIZED
}

public final class PaymentStateReader {
    private PaymentStateReader() {}

    public static PaymentState interpret(StatusCode code) {
        if (code == null) {
            return PaymentState.MISSING;
        }

        return switch (code.raw().trim()
                .toUpperCase(Locale.ROOT)) {
            case "NEW", "CREATED" -> PaymentState.NEW;
            case "PAID" -> PaymentState.PAID;
            case "REFUNDED" -> PaymentState.REFUNDED;
            default -> PaymentState.UNRECOGNIZED;
        };
    }
}
```

`MISSING` and `UNRECOGNIZED` serve different purposes: absent value vs. unfamiliar value. Upon seeing `UNRECOGNIZED`, the system should preserve `code.raw()` for investigation, reject sensitive actions whose semantics are unknown, and allow state transitions only after the data is understood.

**Avoid losing data on read-modify-save.** If an older instance reads `"REFUNDED_V2"` and overwrites it with `"UNKNOWN"` before calling `save`, the original data is destroyed. Retaining the raw value in the model or avoiding rewriting unrecognized fields reduces that risk.

### 6.2. When should conversion be strict?

Not every converter should be tolerant. For monetary fields or transaction IDs, misreading data can lead to wrong financial decisions. When data violates structure, **failing fast with enough context to investigate** is usually better than substituting 0 or a random ID.

Example principle:

```java
public long requireTotalMinor(OrderRecord record) {
    Long amount = record.getTotalMinor();
    if (amount == null) {
        throw new IllegalStateException(
                "Missing total_minor for order " +
                record.getKey().getOrderId());
    }
    if (amount < 0) {
        throw new IllegalStateException(
                "Invalid total_minor");
    }
    return amount;
}
```

This method illustrates domain validation and assumes getters on `OrderRecord`/`OrderKey` are implemented. In production, logging must comply with security policies; include only necessary IDs and never dump sensitive payloads into error logs.

## 7. Inspect raw data before blaming the converter

When an error occurs on a specific record, you can use Java Driver 4's `CqlSession` to inspect raw CQL values directly, isolated from entity mapping:

```java
import java.time.LocalDate;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.*;

public void inspectDay(
        CqlSession session, String tenantId, LocalDate day) {

    PreparedStatement ps = session.prepare(
            "SELECT order_id, status_code, total_minor, data_version " +
            "FROM orders_by_tenant_day " +
            "WHERE tenant_id = ? AND order_day = ? LIMIT 50");

    BoundStatement statement = ps.bind(tenantId, day);
    ResultSet result = session.execute(statement);

    for (Row row : result) {
        String rawStatus = row.getString("status_code");
        Long amount = row.isNull("total_minor")
                ? null : row.getLong("total_minor");
        Integer version = row.isNull("data_version")
                ? null : row.getInt("data_version");

        // Perform controlled inspection/recording of rawStatus, amount, version.
        // Do not log sensitive data to production logs.
    }
}
```

With the driver's `Row`, check `isNull` **before** calling getters that return primitives so missing data is not accidentally interpreted as a default value. The query selects within a single partition; if the partition key is unknown, plan an offline reconciliation job rather than scanning the entire cluster inside a user request.

`CqlTemplate` also lets you query with a `RowMapper` to inspect or transform data at the CQL level, whereas `CassandraTemplate` and repositories use entity mapping metadata. Raw reading is a **diagnostic step**, not a reason to push all application data access down to the driver layer.

**Distinguish schema from null values:** this example assumes the columns already exist in the table. If `data_version` has not yet been added via `ALTER TABLE`, `SELECT data_version` will fail; `row.isNull("data_version")` cannot fix that.

## 8. Legacy data: evolving without breaking running applications

When adding `source_channel` to orders, an **expand → migrate → contract** rollout is far safer operationally than deploying everything at once.

### Phase 1: expand the schema

```sql
ALTER TABLE orders_by_tenant_day
ADD source_channel text;
```

After the migration, old rows reading `source_channel` typically return `null`. Older writers continue omitting the new column; new readers must tolerate missing values during the transition window. Before deploying code referencing the column, verify schema agreement and metadata across the cluster.

### Phase 2: compatible readers and writers

```java
@Column("source_channel")
private String sourceChannel;
```

If old APIs do not know `source_channel`, new readers can display `"Unspecified"` **without writing that default back into Cassandra**. If the business needs to distinguish "no information" from "customer actively selected Unknown", add distinguishing rules or fields rather than collapsing both states into one string.

New writers start populating `source_channel` canonically; for legacy event formats or protocols, an edge translation layer may be needed. During rolling deployments, old and new instances can write concurrently, so evaluate bidirectional compatibility.

### Phase 3: backfill and verification

Backfilling historical data should have:

- **A deterministic source of partitions to read**, such as a tenant/day list or event log; never assume a full-table `SELECT *` is a safe read path.
- **Checkpointing and rate limiting**, so you can pause/resume without degrading p95/p99 latency for production queries.
- **Rules favoring newer values**, preventing a slow backfill from overwriting newer values written by updated writers.
- **TTL/timestamp policies**, avoiding accidentally extending the lifetime of nearly expired records or resurrecting deleted data.
- **Partition/bucket reconciliation**, targeted sampling, and tracking rates of null/unknown and conversion errors.

Once the data meets criteria, readers can transition to stricter logic requiring the new field. Remove legacy handling only in a separate step after all old data sources and older application versions have been retired.

```mermaid
flowchart LR
    A["Old: no source_channel"] --> B["ALTER TABLE ADD"]
    B --> C["Reader tolerates null"]
    C --> D["New writer writes canonical value"]
    D --> E["Rate-limited backfill"]
    E --> F["Reconcile and switch reader"]
    F --> G["Remove legacy handling when safe"]
```

### Having `data_version` is not a silver bullet

A `data_version` field helps identify row formats, provided a **consistent writing convention** is enforced. When reading rows lacking a version, do not arbitrarily conclude they belong to V1 without evidence. Use controlled structural indicators, migration milestones, writer versions, or reconciliation tables to determine provenance.

Systems must distinguish the **schema version** of a Cassandra table from the **data format version** of individual rows. Schema V3 does not mean every row in the table has been backfilled to format V3.

## 9. Classifying conversion strategies for production

| Strategy | How it works | Best suited when | Primary risk |
| --- | --- | --- | --- |
| **Strict** | Fails on unfamiliar values or missing required data | Money, authorization, sensitive transaction states | Can break APIs if legacy data has not been remediated |
| **Tolerant + preserve raw** | Accepts unknown codes, keeps raw value, and marks unrecognized | Status codes evolving across multiple service versions | Easy to misbehave if business logic makes automated decisions on UNKNOWN |
| **Read-time fallback** | Displays a default value without writing it back | Newly added optional display columns | Can mask missing-data rates if not measured |
| **Backfill** | Transforms historical data to the new format | Normalization is needed for queries or analytics | Adds cluster load, alters TTL/timestamps, or overwrites newer data |
| **Phased dual-read / dual-write** | Temporarily supports both old and new formats/tables | Major access-pattern or schema migrations | Operational complexity and partial failure handling |

Genuine format errors must be recorded rather than turned into "safe default values". Classify each field clearly: **validly nullable**, **legacy-nullable**, **invalid**, or **unsupported future value**.

## 10. Testing uncommon data paths

An integration test suite with Cassandra/Testcontainers (or an equivalent test cluster) should verify real-risk scenarios:

1. **Current record:** write/read a row with all columns populated; round-trip converter preserves `status_code`.
2. **Legacy row:** insert via CQL omitting `data_version`/`total_minor`, then read via repository and verify `null` is preserved properly.
3. **Unknown value:** store `"REFUNDED_V2"`, read into `StatusCode` keeping raw value; service returns `UNRECOGNIZED` without altering raw data.
4. **Empty strings and malformed data:** verify conversion or validation fails explicitly instead of silently substituting another value.
5. **Null vs. UNSET:** on a row with an existing `status_code`, test an update passing null and an operation omitting/unsetting the field; verify actual behavior under your driver and CQL statement.
6. **Old schema:** test new application code before the column exists; confirm failure surfaces during migration/deploy checks rather than being misread as null.
7. **Backfill and retries:** re-run update operations on the same key and verify newer data is not lost and TTLs are not unexpectedly altered.
8. **Key-based queries:** repository supplies full partition keys and bounds results; do not abuse `ALLOW FILTERING` to compensate for table design.

Testing only `Converter.convert("PAID")` is insufficient to prove mappings and codecs are actually wired through Spring Data Cassandra. You need at least one test **writing/reading entities against Cassandra** to verify the complete conversion chain.

## 11. Observability and real-world incident handling

During data version transitions, monitor separately:

- Counts and rates of missing, unrecognized, or malformed `status_code` values.
- Conversion/codec/mapping error counts grouped by table, column, application version, and operation (without logging sensitive payloads).
- Counts of legacy rows backfilled, remaining, failed, and retried.
- Tombstone counts or slow-read symptoms following bulk deletes or null writes.
- p95/p99 latency, timeouts, fan-out, paging, and partition load while migrations run.

When mass errors occur, **isolate the offending release and data format**, inspect sample rows at the CQL layer to confirm root cause, and disable the feature or switch readers back to the compatible legacy path if prepared. Never run mass updates to "fix all nulls" without understanding their semantics, as doing so can overwrite states that should be preserved or create massive tombstones.

## 12. Scenario exercises

**Scenario A.** A V1 row lacks `total_minor`. The current entity uses `long totalMinor`; the API displays `0` and treats the order as free. What should change?

**Hint:** Use `Long` to preserve missing-data information, check in the service, and define how V1 records are calculated/reconciled. Never infer `0` when Cassandra holds no value.

**Scenario B.** A user sends a PATCH updating only `total_minor`, yet the service constructs an `OrderRecord` with `statusCode = null` and saves the full entity. What is the risk?

**Hint:** Depending on the statement and write configuration, the old status may be deleted / create a tombstone. Distinguish omitted fields from fields meant to be cleared, then update only the targeted column or use a verified UNSET mechanism.

**Scenario C.** An old service only knows `"NEW"` and `"PAID"`. A new service starts writing `"REFUNDED"`. Should the old service's converter automatically turn any unrecognized value into `"NEW"`?

**Hint:** No. Preserve the raw value, distinguish `UNRECOGNIZED`, block unsafe actions, or upgrade readers before writers emit new codes. Writing `"NEW"` back destroys the real state.

**Scenario D.** `source_channel` was just added in Java code, but production has not run `ALTER TABLE` yet. The API errors on queries. Is this a case of the column returning null?

**Hint:** No. A column absent from the schema is a schema/CQL error. Run the migration through a controlled process, verify schema agreement, and only then reference the new column; converters cannot fix this condition.

## Conclusion

In Spring Data Cassandra, **`null` is more than just a Java value**: it must be understood in relation to absent cells, delete/null writes, UNSET, schemas, and coexisting data versions. Converters should perform clear transformations, preserve original data when necessary, and fail in a controlled way on bad data; services own business interpretation decisions.

When upgrading systems, roll out in order: **expand schema → compatible readers → new writers → backfill and reconcile → remove legacy paths when safe**. Thoroughly testing nulls, unknown values, codec errors, retries, TTLs, and access patterns keeps data accurate across versions while maintaining predictable query performance on distributed Apache Cassandra.
