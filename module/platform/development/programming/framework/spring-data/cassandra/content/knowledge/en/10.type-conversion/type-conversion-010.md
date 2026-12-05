# Verifying Lossless Bidirectional Mapping

In **Spring Data Cassandra**, successfully saving an entity with a repository or `CassandraTemplate` is not enough to prove data was converted accurately. A Java value can pass through **Spring Data mapping**, **custom converters**, the **Cassandra Java Driver**, **CQL data types**, and the reverse read path; at each step, data can be rounded, timezone-shifted, reformatted, lose ordering, or be replaced by defaults.

This lesson belongs to the **Type Conversion** chapter of the **SPRING_DATA_CASSANDRA** module. The goal is to establish and **verify a bidirectional mapping contract** between Java entities and Cassandra data, including:

- Defining what *lossless* means when Java and CQL types are not strictly identical.
- Choosing data types and designing tables around queries, partition keys, and precision invariants.
- Writing `@WritingConverter`, `@ReadingConverter`, and registering `CassandraCustomConversions`.
- Testing across three layers: standalone converters, Spring Data mapping, and raw data via CQL/driver.
- Recognizing subtle lossy scenarios: `decimal` ↔ `double`, nanosecond `Instant` ↔ millisecond `timestamp`, `null`, collections, Unicode, and schema version transitions.

## 1. What does "bidirectional" mean?

Let `f` be the transformation **Java domain value → CQL storage type**, and `g` be **CQL → Java**. For every valid Java value `x`, we expect:

```text
Java domain x
    |
    | f: writing converter + driver codec
    v
CQL value y
    |
    | g: driver codec + reading converter
    v
Java domain x'

Requirement: x' is equivalent to x according to the published business rules.
```

Without normalization, the strict goal is **`g(f(x)) = x`**. If the domain permits multiple input representations—for instance, `12.3` and `12.30` both meaning **12.30** with two decimal places—verification must compare **canonical** forms:

```text
canonical(g(f(x))) = canonical(x)
```

The reverse direction matters too: for every valid CQL value `y` under the data contract, `f(g(y))` should preserve the semantics of `y`. This helps catch historical data that a newer converter can no longer read and write without loss.

### 1.1. Three levels of "lossless"

| Level | Examples | Verification requirement |
|---|---|---|
| **Exact preservation** | `UUID`, `LocalDate`, `BigInteger`, UTF-8 strings | Before and after values are equal under type semantics |
| **Preservation after published canonicalization** | Monetary `12.3 → 12.30`, uppercase product codes | Canonical value is unchanged; normalization must be intentional |
| **Precision-bounded preservation** | Nanosecond `Instant` → millisecond CQL `timestamp` | Accept only data matching supported precision, or explicitly document truncation |

**Never call a conversion lossless if it discards information the business needs.** For instance, `Instant.parse("2026-11-25T09:00:00.123456789Z")` cannot round-trip intact through a CQL `timestamp` column because that type stores timestamps at **millisecond** precision.

## 2. The actual path from entity to Cassandra

```mermaid
flowchart LR
    A[Java Entity] --> B[Spring Data MappingCassandraConverter]
    B --> C[Custom Conversions if any]
    C --> D[Java Driver codec]
    D --> E[CQL columns / Cassandra]
    E --> F[Java Driver codec]
    F --> G[Spring Data reading converters]
    G --> H[Java Entity after reading]
```

| Layer | Responsibility | Potential bugs |
|---|---|---|
| Spring Data mapping | `@Table`, `@Column`, `@PrimaryKey`, converters, object instantiation | Wrong column name mapping, missing property, constructor fails to accept value |
| Custom conversion | Translates value object ↔ Cassandra-supported type | Rounding, dropped fields, altered enum codes, asymmetric read/write |
| Java Driver codec | Encodes/decodes Java ↔ CQL types | Incompatible types, precision limits of `timestamp` and `timeuuid` |
| Cassandra storage | Persists mutation at primary key per schema | Key collision causing upsert, TTL, tombstones, concurrent overwrites |
| Repository/template | Queries, binds parameters, and maps results | Querying wrong partition or mapping differing from actual CQL |

Therefore, a **converter unit test** proves only the converter's own logic. To verify data is stored **properly in Cassandra**, you also need tests against a real schema, reading back via Spring Data, and independent verification via `CqlSession`/CQL.

### 2.1. Fundamental types to know

| CQL | Appropriate Java type in Java Driver 4 / Spring Data Cassandra | Round-trip notes |
|---|---|---|
| `uuid` | `UUID` | Do not regenerate IDs during retries; do not extract timestamps from UUID v4 |
| `timeuuid` | Version-1 `UUID` | UUID v4 is not a valid substitute for `timeuuid` |
| `text` | `String` | Do not silently Unicode-normalize, trim, or change case when exact bytes/semantics matter |
| `boolean` | `Boolean` | Use wrapper if missing values must be distinguished from `false` |
| `int`, `bigint` | `Integer`, `Long` | Check numeric bounds; never silently narrow `long` to `int` |
| `varint` | `BigInteger` | Arbitrary-precision integers within resource limits |
| `decimal` | `BigDecimal` | Never route through `double` when exact decimals are required |
| `float`, `double` | `Float`, `Double` | Binary approximations; never use by default for monetary amounts |
| `date` | `LocalDate` | Calendar date only, **no timezone** |
| `time` | `LocalTime` | Time of day, not an instant |
| `timestamp` | `Instant` | Stores milliseconds since epoch; preserves neither zone ID nor nanoseconds |
| `blob` | `ByteBuffer` | Compare byte contents, inspect `position`/`limit`, never compare object identity |
| `list/set/map` | `List/Set/Map` | Choose semantic comparisons; mind ordering and duplicate elements |
| `duration` | `CqlDuration` | Carries months/days/nanoseconds; do not arbitrarily equate with `java.time.Duration` |

Exact supported types and default converters also depend on library versions. Verify mappings against your project's dependencies instead of guessing type names solely from the entity.

## 3. Designing the test table and data contract

Suppose an application records a receipt with an amount fixed to **two decimal places**, an occurrence timestamp, a business date, and some labels. The primary query path is **reading a single record by ID**:

```sql
CREATE TABLE IF NOT EXISTS conversion_probe_by_id (
    probe_id uuid PRIMARY KEY,
    amount decimal,
    occurred_at timestamp,
    business_date date,
    reference_code text,
    labels set<text>,
    revision bigint
);
```

`probe_id` is the partition key and the entire primary key. This example deliberately selects **one row by ID** so test results isolate conversion accuracy without interference from multi-partition queries or paging. The table must exist in the **configured keyspace** and be created via migration or test fixtures before running.

Proposed data contract:

| Field | Java domain | CQL | Invariants to preserve |
|---|---|---|---|
| `probeId` | `UUID` | `uuid` | Immutable ID, non-`null` |
| `amount` | `MoneyAmount` | `decimal` | Exact to 2 decimal places, no silent rounding |
| `occurredAt` | `Instant` | `timestamp` | Exact instant at millisecond precision |
| `businessDate` | `LocalDate` | `date` | Preserves business calendar date |
| `referenceCode` | `String` | `text` | Preserves Unicode and casing as agreed |
| `labels` | `Set<String>` | `set<text>` | Preserves elements without requiring insertion order |
| `revision` | `Long` | `bigint` | Value unchanged and within range |

For `MoneyAmount`, we will use custom converters to enforce unit and precision invariants. The other fields map via built-in rules.

## 4. Building a value object and converters that preserve monetary amounts

A common mistake is creating monetary amounts via `double` and converting to `BigDecimal`:

```java
// Do not use this for monetary amounts requiring exact precision:
BigDecimal unsafe = new BigDecimal(0.1d);

// Use strings or integer minor-unit representations:
BigDecimal exact = new BigDecimal("0.10");
```

In our example, the domain accepts **two decimal places** and forbids implicit rounding:

```java
package example.conversion;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public record MoneyAmount(BigDecimal value) {
    public MoneyAmount {
        Objects.requireNonNull(value, "amount must not be null");
        value = value.setScale(2, RoundingMode.UNNECESSARY);
    }
}
```

`setScale(2, UNNECESSARY)` canonicalizes `12.3` to `12.30`, yet **throws an error** if the value has non-zero digits beyond two decimal places, such as `12.345`. Thus, precision loss is caught **before writing**, rather than masked by rounding.

**Writing** converter from Java → `BigDecimal` for CQL `decimal`:

```java
package example.conversion;

import java.math.BigDecimal;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class MoneyAmountWriteConverter
        implements Converter<MoneyAmount, BigDecimal> {

    @Override
    public BigDecimal convert(MoneyAmount source) {
        return source.value();
    }
}
```

**Reading** converter from `BigDecimal` → value object:

```java
package example.conversion;

import java.math.BigDecimal;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class MoneyAmountReadConverter
        implements Converter<BigDecimal, MoneyAmount> {

    @Override
    public MoneyAmount convert(BigDecimal source) {
        return new MoneyAmount(source);
    }
}
```

Reading a legacy amount with extra fractional digits (such as `12.345`) will **fail intentionally**. If historical data follows a different convention, design a migration/versioning plan rather than silently rounding on read.

### 4.1. Registering both directions

One way to declare converters in a Spring Boot application using Spring Data Cassandra:

```java
package example.conversion;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration(proxyBeanMethods = false)
public class CassandraConversionConfiguration {

    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
                new MoneyAmountWriteConverter(),
                new MoneyAmountReadConverter()
        ));
    }
}
```

Spring Data does not automatically treat every `Converter` on the classpath as a Cassandra converter. You must **register them explicitly** with `CassandraCustomConversions` and ensure the configured `MappingCassandraConverter` uses them. In manual Java configurations extending `AbstractCassandraConfiguration`, override `customConversions()` rather than adding a competing bean; choose **one integration path** matching your infrastructure.

`@WritingConverter`/`@ReadingConverter` annotations describe conversion direction clearly, especially when both sides are simple types where the framework might not infer read/write direction on its own.

**Scope note:** a `MoneyAmount` ↔ `BigDecimal` type converter applies to **every matching property** in the mapping context, not just the `amount` column. Never write a converter that transforms every `String` in ways that unintentionally alter other fields; when only one property needs special rules, consider property-specific conversion mechanisms supported by your Spring Data version.

## 5. Entity mapping with custom converters

Spring Data Cassandra entity:

```java
package example.conversion;

import java.time.Instant;
import java.time.LocalDate;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("conversion_probe_by_id")
public class ConversionProbe {

    @PrimaryKey("probe_id")
    private UUID probeId;

    @Column("amount")
    private MoneyAmount amount;

    @Column("occurred_at")
    private Instant occurredAt;

    @Column("business_date")
    private LocalDate businessDate;

    @Column("reference_code")
    private String referenceCode;

    @Column("labels")
    private Set<String> labels;

    @Column("revision")
    private Long revision;

    public ConversionProbe() {}

    public ConversionProbe(UUID probeId, MoneyAmount amount,
                           Instant occurredAt, LocalDate businessDate,
                           String referenceCode, Set<String> labels,
                           Long revision) {
        this.probeId = probeId;
        this.amount = amount;
        this.occurredAt = occurredAt;
        this.businessDate = businessDate;
        this.referenceCode = referenceCode;
        this.labels = labels;
        this.revision = revision;
    }

    public UUID getProbeId() { return probeId; }
    public void setProbeId(UUID value) { this.probeId = value; }
    public MoneyAmount getAmount() { return amount; }
    public void setAmount(MoneyAmount value) { this.amount = value; }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { this.occurredAt = value; }
    public LocalDate getBusinessDate() { return businessDate; }
    public void setBusinessDate(LocalDate value) { this.businessDate = value; }
    public String getReferenceCode() { return referenceCode; }
    public void setReferenceCode(String value) { this.referenceCode = value; }
    public Set<String> getLabels() { return labels; }
    public void setLabels(Set<String> value) { this.labels = value; }
    public Long getRevision() { return revision; }
    public void setRevision(Long value) { this.revision = value; }
}
```

`MoneyAmount` is the **domain type**, while the physical column `amount` has type **CQL `decimal`**. Changing converter declarations in Java code does not alter the CQL schema automatically; mapping and actual tables must be verified together. In production, manage schemas via migrations rather than relying on `schema-action` to alter existing column types.

The repository uses `UUID` as its key because `probe_id` is the entire primary key:

```java
package example.conversion;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ConversionProbeRepository
        extends CassandraRepository<ConversionProbe, UUID> {
}
```

Equivalent at the `CassandraTemplate` level:

```java
// Inside a service where CassandraOperations operations is injected.
operations.insert(entity);
ConversionProbe reloaded =
        operations.selectOneById(entity.getProbeId(), ConversionProbe.class);
```

Both access paths still require the right keyspace and `conversion_probe_by_id` table; **converters cannot fix queries with wrong partition keys**.

## 6. Testing layer 1: bidirectional converter unit tests

Testing converters before connecting to a database separates algorithmic bugs from environment issues:

```java
package example.conversion;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class MoneyAmountConversionTest {

    private final MoneyAmountWriteConverter writer =
            new MoneyAmountWriteConverter();
    private final MoneyAmountReadConverter reader =
            new MoneyAmountReadConverter();

    @Test
    void javaToCqlToJavaPreservesCanonicalValue() {
        MoneyAmount input = new MoneyAmount(new BigDecimal("12.30"));

        BigDecimal stored = writer.convert(input);
        MoneyAmount output = reader.convert(stored);

        assertEquals(new BigDecimal("12.30"), stored);
        assertEquals(input, output);
        assertEquals(2, output.value().scale());
    }

    @Test
    void acceptsExactCanonicalizationButNeverSilentRounding() {
        assertEquals(
                new MoneyAmount(new BigDecimal("12.30")),
                new MoneyAmount(new BigDecimal("12.3")));
        assertThrows(ArithmeticException.class, () ->
                new MoneyAmount(new BigDecimal("12.345")));
    }

    @Test
    void readsOnlyValuesInTheSupportedDomain() {
        assertEquals(
                new BigDecimal("-9.50"),
                writer.convert(reader.convert(new BigDecimal("-9.50"))));
        assertThrows(ArithmeticException.class, () ->
                reader.convert(new BigDecimal("10.001")));
    }
}
```

This test verifies:

- The **Java → CQL → Java** path with valid values.
- The **CQL → Java → CQL** path within the defined domain.
- **Intentional** canonicalization rules and rejection of values that cannot be represented accurately.

Extend it with cases like `0`, `-0.00`, negative values, large values within business limits, `1.00`, `1.01`, and randomly generated valid-domain inputs. When asserting `BigDecimal`, distinguish `equals()` (which checks `scale`) from `compareTo()` (which compares numeric value).

## 7. Testing layer 2: Spring Data ↔ real Cassandra

Direct unit tests of the two converters do not prove **Spring Data actually registered and used** them. You need an **integration test** against a dedicated test Cassandra instance, such as one provisioned via Testcontainers or an isolated CI environment.

**Test preconditions:** the keyspace and `conversion_probe_by_id` table must be created beforehand by CQL fixtures/migrations; never run tests against production; `CassandraOperations`, `CqlSession`, and the converter beans must live in the test's application context.

```java
package example.conversion;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Set;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.CassandraOperations;

@SpringBootTest
class ConversionRoundTripIntegrationTest {

    @Autowired CassandraOperations operations;
    @Autowired CqlSession session;
    @Autowired ConversionProbeRepository repository;

    @Test
    void roundTripsViaTemplateAndRepositoryAndMatchesRawCql() {
        UUID id = UUID.randomUUID();
        Instant instant = Instant.parse("2026-11-25T09:10:11.123Z");

        ConversionProbe before = new ConversionProbe(
                id,
                new MoneyAmount(new BigDecimal("12.30")),
                instant,
                LocalDate.of(2026, 11, 25),
                "ĐƠN-HÀNG-東京-🙂",
                Set.of("new", "priority"),
                7L
        );

        operations.insert(before);

        ConversionProbe viaTemplate =
                operations.selectOneById(id, ConversionProbe.class);
        ConversionProbe viaRepository =
                repository.findById(id).orElseThrow();

        assertNotNull(viaTemplate);
        assertEquals(before.getProbeId(), viaTemplate.getProbeId());
        assertEquals(before.getAmount(), viaTemplate.getAmount());
        assertEquals(before.getOccurredAt(), viaTemplate.getOccurredAt());
        assertEquals(before.getBusinessDate(), viaTemplate.getBusinessDate());
        assertEquals(before.getReferenceCode(), viaTemplate.getReferenceCode());
        assertEquals(before.getLabels(), viaTemplate.getLabels());
        assertEquals(before.getRevision(), viaTemplate.getRevision());
        assertEquals(before.getAmount(), viaRepository.getAmount());

        // Read CQL directly, bypassing entity mapping.
        Row raw = session.execute(SimpleStatement.newInstance(
                "SELECT amount, occurred_at, reference_code " +
                "FROM conversion_probe_by_id WHERE probe_id = ?",
                id)).one();

        assertNotNull(raw);
        assertEquals(new BigDecimal("12.30"), raw.getBigDecimal("amount"));
        assertEquals(instant, raw.getInstant("occurred_at"));
        assertEquals(
                before.getReferenceCode(), raw.getString("reference_code"));
    }
}
```

In this test:

1. `operations.insert` verifies the **Spring Data write path**.
2. `selectOneById` verifies the **Spring Data read path**.
3. `repository.findById` verifies another commonly used read path.
4. `CqlSession` and `Row.getBigDecimal/getInstant/getString` inspect **CQL values independently of entity converters**.

Step (4) catches cases where **both write and read converters are buggy yet cancel each other out**. For example, if the writer secretly multiplies amounts by 100 and the reader divides by 100: `g(f(x)) = x` still passes in unit tests, yet the CQL column stores data violating the contract. Reading raw CQL exposes that `amount` is not the defined decimal value.

**Note:** this is sample code ready to implement once Spring Boot Test, Cassandra, and schema fixtures are in place. While authoring this lesson, we did **not execute** the test suite; actual execution and QA belong to a dedicated verification step.

## 8. Testing layer 3: independent verification with CQL

Inspect the schema first, then verify rows:

```sql
SELECT column_name, kind, type
FROM system_schema.columns
WHERE keyspace_name = 'learning_data'
  AND table_name = 'conversion_probe_by_id';
```

Replace `learning_data` with your actual test keyspace. Confirm `amount` is `decimal`, `occurred_at` is `timestamp`, `business_date` is `date`, and `probe_id` is a `uuid` partition key.

```sql
-- Replace the UUID with the value written by the test.
SELECT probe_id, amount, occurred_at, business_date,
       reference_code, labels, revision
FROM conversion_probe_by_id
WHERE probe_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
```

To test the **CQL → Java → CQL** direction independently of the Spring Data writer:

1. Insert a row using `CqlSession` or `cqlsh` with valid CQL data.
2. Read via repository/template and verify Java fields.
3. Write to a **new primary key** or separate test keyspace to avoid interference from upserts or TTLs on the source row.
4. Read both CQL values with the driver and compare per contract (e.g., decimal with canonical scale, set with identical elements).

Using a new key matters: rewriting to the exact same key causes Cassandra to upsert, which can mask bugs because old values remain in untouched columns.

## 9. Common sources of information loss

### 9.1. Nanosecond `Instant` vs. millisecond CQL `timestamp`

CQL `timestamp` represents **milliseconds since epoch**, preserving neither nanosecond precision nor `ZoneId`:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant highPrecision =
        Instant.parse("2026-11-25T09:00:00.123456789Z");

Instant millisecondPrecision =
        highPrecision.truncatedTo(ChronoUnit.MILLIS);

System.out.println(millisecondPrecision);
// 2026-11-25T09:00:00.123Z
```

If the contract requires **preserving nanoseconds**, do not silently write to `timestamp`: choose a different storage model (such as separate seconds and nanos per an agreed design) or revise the data contract. If the business only needs milliseconds, **validate and normalize at the boundary** before constructing the entity:

```java
static Instant requireMillisecondPrecision(Instant value) {
    if (!value.equals(value.truncatedTo(ChronoUnit.MILLIS))) {
        throw new IllegalArgumentException(
                "occurredAt must have millisecond precision");
    }
    return value;
}
```

Never convert `LocalDateTime` → `Instant` using the system default timezone without specifying a zone. `LocalDateTime` holds only local calendar date/time and **does not determine an instant on its own**. Tests should cover UTC, product timezones, daylight saving transitions (if applicable), and pre-epoch timestamps when handling historical data.

### 9.2. `decimal` vs. `float/double`

`BigDecimal` is a decimal representation, whereas `double` is usually a **binary approximation**. A `BigDecimal → double → BigDecimal` round trip can alter both value and scale. For currencies or exact quantities, use CQL `decimal` with `BigDecimal` or integer minor units (such as cents) if the domain fits.

Add tests with very small numbers, very large numbers, `0.1`, `-0.01`, negative numbers, and boundary values defined by business rules. If only numeric equality matters, `compareTo() == 0` may be appropriate; if **scale** is meaningful, verify both `scale()` and canonicalization.

### 9.3. `null`, missing columns, and empty collections

Do not equate:

- `null`: absence of value, which may relate to column deletion/tombstones or an unpopulated mapper property.
- `Set.of()`: an intentionally empty set.
- `String ""`: an empty string, distinct from `null`.
- Driver **UNSET**: a value marked *do not update* in supported statements, distinct from binding `NULL`.

In Cassandra, `INSERT/UPDATE` with `NULL`, omitted columns, and `UNSET` bindings can behave differently, especially when updating existing rows. Never generalize that `repository.save(entity)` has identical `null` semantics across all versions and configurations. Test **fresh inserts**, **updates to existing rows**, **field deletions**, and **readbacks** separately, while observing tombstones and TTLs where relevant.

If the application genuinely needs to distinguish *never provided* from *user intentionally chose empty*, store an explicit status flag or use a separate data model instead of relying on fragile differences between `null` and empty collections.

### 9.4. Sets, lists, and maps do not share the same "equality"

| CQL collection | Java | Verification method |
|---|---|---|
| `list<text>` | `List<String>` | Preserves order, count, and duplicate elements |
| `set<text>` | `Set<String>` | Same set of elements; **never assert iteration order** |
| `map<text, boolean>` | `Map<String, Boolean>` | Same key/value pairs; do not rely on insertion order |

Do not convert a `List` into a `Set` inside a converter if the domain allows duplicate elements. Do not use `List<String>` to store large event histories because collections lack per-element paging like CQL rows and list appends can be non-idempotent under retries.

### 9.5. Enums, Unicode, and identifier strings

If a Java enum is stored by constant name, renaming `PAID` to `SETTLED` makes old data unreadable. For data that must survive across versions, consider **stable storage codes** (such as `"P"`) with explicit read/write converters. Unrecognized codes should **fail intentionally** rather than silently turning into `UNKNOWN` unless specified by the business contract.

Unicode strings can have different representations that look identical in UIs (such as decomposed combining characters vs. precomposed characters). If domain keys follow a normalization policy (NFC/trim/case-fold), apply it **before writing** and test reading as well; if exact original text must be preserved, **never silently normalize** inside a converter. Notably, changing normalization for a partition key value can prevent the application from finding rows under old keys.

### 9.6. `blob`, `timeuuid`, and `duration`

- For `blob`, compare actual bytes. `ByteBuffer` carries `position` and `limit` and may share backing memory; avoid identity checks or reads that advance buffer position before uncontrolled reuse.
- For `timeuuid`, Java still uses `UUID`, yet the CQL column accepts only **UUID version 1**. Swapping interchangeably with UUID v4 violates the contract.
- For `duration`, Cassandra supports months, days, and nanoseconds; `java.time.Duration` does not carry *calendar months*. Keep `CqlDuration` or restrict converters to a **bounded domain** and reject unrepresentable values.

## 10. Checklist of round-trip test cases to include

| Category | Test data | Expectation |
|---|---|---|
| Exact decimal | `0.00`, `12.30`, `-9.50`, large valid numbers | Round-trip preserves both value and canonical scale |
| Invalid decimal | `12.345` under a 2-decimal-place domain | Fails explicitly, no silent rounding |
| Timestamp | `.123Z` and `.123456789Z` | Milliseconds pass; nanoseconds rejected/handled explicitly |
| Date/timezone | Month-end, leap day, non-UTC zones | Preserves `LocalDate` and instant without unexpected day shifts |
| Unicode | Vietnamese diacritics, emoji, Japanese, trailing spaces | Zero lost characters; transparent normalization policy |
| UUID | UUID v4; UUID v1 for `timeuuid` | Preserves ID; catches column type incompatibilities |
| Collections | Lists with duplicates, unordered sets, multi-key maps | Compared according to collection semantics |
| Missing/null/empty | `null`, `""`, `Set.of()`, unwritten columns | Matches insert/update policy and contract |
| Compatibility | Data written by older app versions | New converter reads it or has an explicit migration |
| Concurrency | Two writers, retry after timeout | Neither alters identity nor silently loses updates |
| Raw CQL | Reading column via driver bypassing entity | Physical data matches contract |

When tests cover many variations, use **parameterized tests** or property-based testing to generate hundreds of valid-domain inputs. Always keep a few fixed **known vectors** to catch regressions and aid debugging specific results.

## 11. Verifying across schema evolution and legacy data

In production, changing a converter is not like refactoring a utility function. Written data often outlives the currently deployed application version.

Suppose amounts were originally stored in `amount_text text` and you want to transition to `amount decimal`. A controlled migration plan:

1. **Define the old contract:** currency symbols, decimal separators, whitespace, invalid values, locale, and display rules.
2. **Add the new column via CQL migration** (when schema permits); never try to alter physical column types via Java annotations alone.
3. **Write a converter/migration job** reading old strings, validating, and converting to decimal; log rows that fail conversion.
4. **Rate-limited backfill**, querying by keys with proper paging instead of uncontrolled full scans.
5. **Dual read/write or phased cutover** if multiple application versions operate concurrently.
6. **Reconcile** old and new data using both Spring Data and raw CQL, tallying unrepresentable records.
7. **Remove the old column/read path only** after accuracy, latency, and rollback readiness are confirmed.

Example migration command (only when the column does not exist yet, approved against the real schema):

```sql
ALTER TABLE conversion_probe_by_id
ADD legacy_amount_text text;
```

This example illustrates adding a column to preserve old data during transition; in a system that already has `amount_text`, the migration would instead **add a new `amount decimal`** column to that table. Never run commands from examples without inspecting the actual schema.

Operational reminders:

- **Consistency level** (`LOCAL_ONE`, `LOCAL_QUORUM`, etc.) governs replica acknowledgment requirements for an operation; it does not fix converter bugs.
- **Paging state** depends on the query and its parameters; reading across partitions for reconciliation requires tracking cursors and limiting fan-out appropriately.
- **Retries** must reuse the same primary key and confirmed domain payload; if each attempt generates a new UUID, tests can create duplicate rows even when converters are completely right.
- **TTL/tombstones** can cause a field to disappear over time or after deletion; comparison tests must distinguish data-lifecycle changes from conversion bugs.
- **Performance:** heavy converters (JSON parsing, regexes, encryption) execute per row; measure p95/p99 latency, allocations, GC, and rows mapped under realistic load.

## 12. Common design mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Testing only `read(write(x))` with two converters | Two opposite bugs can cancel out | Query raw CQL and verify physical values |
| Using `double` as an intermediate for money | Subtle decimal rounding errors | `BigDecimal` or integer minor units |
| Putting nanosecond `Instant` into `timestamp` | Sub-millisecond fraction lost | Enforce precision or change storage model |
| Converting `LocalDateTime` to instant using JVM default zone | Results diverge across environments | Specify `ZoneId` per contract |
| Storing enum by name then renaming constants | Legacy data becomes unreadable | Use stable codes and migrations |
| Writing converters but forgetting to register them | Mapping skips expected converters | Test inside a real Spring context |
| Defaulting `null` to `""` | Loses distinction between missing and empty | Lock down data policy, test insert/update |
| Asserting set iteration order | Tests flake despite valid data | Compare as unordered sets |
| Changing converter assuming schema updates automatically | Type mismatch with existing columns | Run migrations and dual-read/backfill |
| Normalizing ID/partition key differently | Rows become unfindable | Verify canonicalization before writing |
| Testing only one tiny record | Misses overflow, paging, hot partitions | Test boundaries + benchmark realistic payloads |

## 13. Practice exercise

A payment service stores:

```sql
CREATE TABLE payments_by_id (
    payment_id uuid PRIMARY KEY,
    amount decimal,
    settled_at timestamp,
    currency text,
    tags set<text>
);
```

Requirements:

1. Monetary amounts have **three** decimal places because products have sub-units down to 0.001; any rounding must be rejected.
2. `settled_at` must preserve exact **millisecond** precision, rejecting excess nanoseconds.
3. `currency` is a canonicalized uppercase ISO code, and the API must reject invalid codes.
4. `tags` are unordered yet must not lose elements when read back.
5. Verify both records written by the repository and records written directly via CQL.

**Implementation approach:**

- Create `Amount3` holding `BigDecimal` using `setScale(3, RoundingMode.UNNECESSARY)`; register a `@WritingConverter`/`@ReadingConverter` pair.
- For `settled_at`, validate `instant.equals(instant.truncatedTo(MILLIS))` before inserting; test that `.123Z` passes and `.123456Z` is rejected.
- Validate currency codes at the API boundary and construct canonical values deliberately; if original raw input must be retained, store it in a separate field.
- Write converter unit tests, repository/template integration tests, and verify `Row.getBigDecimal("amount")`/`Row.getInstant("settled_at")`.
- For invalid data, tests must **fail explicitly**, never rounding or substituting default values.

### Self-check questions

1. Why does a unit test checking `read(write(x)) == x` alone fail to prove CQL data is stored properly?
2. How do `BigDecimal("12.30")` and `BigDecimal("12.3")` differ under `equals` vs. `compareTo`?
3. Does CQL `timestamp` preserve nanoseconds or the original `ZoneId`?
4. Why can an auto-trimming `String → String` converter make rows unfindable?
5. For `Set<String>`, should you assert identical iteration order after reading back?
6. Does updating a converter in a new release automatically migrate legacy data and the Cassandra schema?
7. If a retried event generates a new ID, is that a conversion bug or an idempotency bug?

**Suggested answers:** (1) two converters can have compensating bugs in opposite directions; (2) `equals` checks scale as well, while `compareTo` compares numeric value; (3) no; (4) partition keys change; (5) no, compare as sets of elements; (6) no, migration/backfill is required; (7) idempotency and primary key design.

## 14. Checklist before accepting a converter

- [ ] Documented valid value domain and the definition of *lossless* or canonicalization.
- [ ] Appropriate Java/CQL types; never route `decimal` through `double` when precision matters.
- [ ] For temporal types, specified `Instant` vs. local date/time and required precision.
- [ ] `@WritingConverter` and `@ReadingConverter` properly registered in the mapping context.
- [ ] Converters fail on unrepresentable values rather than silently truncating or rounding.
- [ ] Unit tested both `g(f(x))` and `f(g(y))` over the published data domain.
- [ ] Integration tests through both repository and `CassandraTemplate` against real Cassandra.
- [ ] Raw CQL/driver readback to catch symmetric bugs across both converters.
- [ ] Tested `null`, empty values, Unicode, legacy enums, collections, and boundary values.
- [ ] Verified schema independently; never mistake changing a converter for a migration.
- [ ] Defined retry/idempotency, consistency, and TTL/tombstone policies.
- [ ] When processing many rows, ensured proper partition keys/paging and measured conversion latency under load.

## References

- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html).
- [Spring Data Cassandra — Custom Conversions](https://docs.spring.io/spring-data/cassandra/reference/cassandra/converters.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Apache Cassandra — CQL Data Types](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/types.html).
- [Apache Cassandra Java Driver — Temporal Types](https://docs.datastax.com/en/developer/java-driver/4.14/manual/core/temporal_types/).
- [Apache Cassandra Java Driver — Custom Codecs](https://docs.datastax.com/en/developer/java-driver/4.13/manual/core/custom_codecs/).
