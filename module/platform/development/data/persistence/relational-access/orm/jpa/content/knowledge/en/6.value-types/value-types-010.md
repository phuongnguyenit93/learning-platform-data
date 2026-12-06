# Evaluating Compatibility When Conversion Rules Change

When using JPA, a Java attribute is not necessarily saved to the database in the exact shape seen in source code. A `Money` value may be stored as an integer representing cents; an `OrderState` may be stored as code `"N"`; a `LocalDateTime` may require a timezone convention; a value object may be serialized into JSON or a structured string. Transforming from **the Java model value** to **the database value** and back is called a *conversion rule*.

In JPA, those rules commonly appear via `AttributeConverter<X, Y>`, `@Convert`, enum mapping mechanisms, JDBC types, provider converters, or transformation logic at application boundaries. When a conversion rule changes, we must ask a bigger question than "does the new code compile?":

> **Can data written under the old rule still be read, interpreted, and updated accurately by the new rule? Can old and new application versions run side by side without corrupting data?**

That is the focus of the lesson **"Evaluating Compatibility When Conversion Rules Change"** in the **Value Types** chapter of **Data Persistence, Relational Access, ORM, and JPA**.

## 1. A Conversion Rule Is a Data Contract

Suppose a delivery management system has an enum:

```java
public enum OrderState {
    NEW,
    SHIPPED,
    DELIVERED
}
```

In the first version, the database stores single-character codes:

| Java Value | `state_code` Column Value |
| --- | --- |
| `OrderState.NEW` | `"N"` |
| `OrderState.SHIPPED` | `"S"` |
| `OrderState.DELIVERED` | `"D"` |

A JPA converter can express that contract:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class OrderStateConverter
        implements AttributeConverter<OrderState, String> {

    @Override
    public String convertToDatabaseColumn(OrderState state) {
        if (state == null) return null;

        return switch (state) {
            case NEW       -> "N";
            case SHIPPED   -> "S";
            case DELIVERED -> "D";
        };
    }

    @Override
    public OrderState convertToEntityAttribute(String code) {
        if (code == null) return null;

        return switch (code) {
            case "N" -> OrderState.NEW;
            case "S" -> OrderState.SHIPPED;
            case "D" -> OrderState.DELIVERED;
            default -> throw new IllegalArgumentException(
                "Unknown order state code: " + code
            );
        };
    }
}
```

Entity applying the converter:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Convert(converter = OrderStateConverter.class)
    @Column(name = "state_code", nullable = false, length = 1)
    private OrderState state;

    protected PurchaseOrder() {}

    public PurchaseOrder(OrderState initialState) {
        if (initialState == null) {
            throw new IllegalArgumentException("initialState");
        }
        this.state = initialState;
    }

    public OrderState getState() {
        return state;
    }
}
```

Here, the `state_code` column holds the converted value, e.g., `"S"`. The database has no knowledge of Java's `OrderState` type. When code reads a record, the converter turns `"S"` back into `OrderState.SHIPPED`.

**Key characteristic:** the conversion rule becomes part of the *persisted data format*, just like column names, data types, or JSON schemas. Editing the converter can affect readability across millions of historical records.

In the entity, `protected PurchaseOrder()` serves JPA, while `PurchaseOrder(OrderState)` serves domain creation rules. The `getState()` getter lets subsequent examples read status using the same entity.

## 2. "Compatibility" Spans Multiple Layers

Changing a converter is not merely binary ("compatible" or "incompatible"). We must evaluate multiple dimensions:

| Compatibility Layer | Question |
| --- | --- |
| **Java Types / API** | Do fields, getters, setters, and converter callers still compile and use matching types? |
| **Data Format** | Can the new converter decode values written by the old converter? |
| **Domain Meaning** | Does decoded data preserve original semantics, units, precision, and constraints? |
| **Bidirectional Read/Write** | Can values written by the new converter be read properly by all versions that need to read them? |
| **Schema** | Do column types, lengths, `NOT NULL`, `CHECK`, `UNIQUE`, and indexes support the new format? |
| **Queries** | Do JPQL, native SQL, reports, and jobs still filter/sort/group data accurately? |
| **Concurrent Deployment** | While old and new versions run simultaneously, do they understand each other's writes? |
| **Rollback** | If rolling back to the old version is needed, can the old version read and write the new data? |
| **Integrations** | Are CDC, ETL, event consumers, batch jobs, or external systems relying on the old DB format? |
| **Operations** | Are backfills, caches, metrics, backups, and invalid-data detection in place? |

A change can be **compatible at the Java level yet incompatible at the data level**. For example, `AttributeConverter<OrderState, String>` keeps the exact same signature after switching `"N"` to `"NEW"`, so the project compiles cleanly; yet the database still holds `"N"` while new reader code recognizes only `"NEW"`.

Conversely, sometimes both old and new versions can read the data without errors yet **no longer agree on its meaning**. This is more dangerous than a parse exception because it silently produces wrong business outcomes without throwing.

## 3. Reasoning About Compatibility Using Two Transformations

We can express version `v` of a converter as two functions:

- `encode_v(x)`: turns domain value `x` into stored value.
- `decode_v(y)`: turns stored value `y` into domain value.

In the initial version:

```text
             encode_v1
OrderState.NEW ───────────> "N"
               <──────────
             decode_v1
```

After an upgrade, the team wants to store full names:

```text
             encode_v2
OrderState.NEW ───────────> "NEW"
               <──────────
             decode_v2
```

If the new converter **knows only the new codes**, we get:

```text
decode_v2("N") → error
```

Thus the new converter is incompatible with historical data.

### 3.1. Checking Backward-Read Compatibility

The condition required for a non-destructive upgrade is:

```text
decode_v2(encode_v1(x)) = x
```

for **every value `x` ever stored under the old version**.

This is a **meaning-preservation** condition, not merely "the converter does not throw." A new converter that falls back to `OrderState.NEW` for any unknown code does not throw, yet still misinterprets `SHIPPED` and `DELIVERED`.

### 3.2. Checking Multi-Version Write Compatibility

If two application versions run concurrently, check the reverse direction as well:

```text
decode_v1(encode_v2(x)) = x
```

If v2 starts writing `"NEW"` while v1 reads only `"N"`, this condition fails. That means v1 instances can fail when loading rows recently updated by v2.

Compatibility for **reading old data** is required for upgrading; compatibility for **old code reading newly written data** is a separate requirement for rolling deployments and rollbacks.

### 3.3. Checking Round-Trip Preservation

Regardless of version, a lossless transformation generally requires:

```text
decode_v(encode_v(x)) = x
```

across all supported domain values.

Not every conversion is fully reversible. For instance, rounding monetary amounts, truncating strings, dropping timezones, or converting second-precision timestamps to date-only drops information. If a new change rounds more aggressively or merges previously distinct values, assess whether that information loss is acceptable to the business.

## 4. Incompatible Example: Changing Stored Status Codes

In v1:

| Status | v1 Code |
| --- | --- |
| `NEW` | `N` |
| `SHIPPED` | `S` |
| `DELIVERED` | `D` |

Version v2 decides to store full names:

| Status | v2 Code |
| --- | --- |
| `NEW` | `NEW` |
| `SHIPPED` | `SHIPPED` |
| `DELIVERED` | `DELIVERED` |

If you edit the converter directly:

```java
@Override
public String convertToDatabaseColumn(OrderState state) {
    return state == null ? null : state.name();
}

@Override
public OrderState convertToEntityAttribute(String code) {
    return code == null ? null : OrderState.valueOf(code);
}
```

then rows currently holding `state_code = 'S'` will make `OrderState.valueOf("S")` fail. If the column was previously `VARCHAR(1)`, writing `"SHIPPED"` will also fail due to length limits.

A brief converter edit can simultaneously trigger:

1. **Errors reading historical records**.
2. **Write failures due to incompatible schema**.
3. **Errors on old application instances** if they encounter new codes.
4. **Broken direct queries** that still filter `WHERE state_code = 'S'`.
5. **Failures in external systems** consuming `state_code` under the single-character contract.

Therefore, before modifying a converter, determine **everywhere the stored format is used**, not just the converter class itself.

## 5. Classifying Changes by Risk Level

Not every change requires a migration. Evaluate changes using the following categories:

| Change | Example | Primary Risk |
| --- | --- | --- |
| Internal code refactor, unchanged representation | Refactor converter while keeping `N/S/D` | Regressions, `null`, invalid inputs |
| Widen read set, keep write set unchanged | Read both `N` and `NEW`; still write `N` | Usually appropriate as a transition preparation step |
| Change write representation | `N` to `NEW` | Old versions cannot read; schema and queries must change |
| Narrow read set | Stop recognizing `D` | Historical records may become unreadable |
| Change meaning of a value | `S` changed from "shipped" to "suspended" | Silent domain corruption even though parsing succeeds |
| Merge multiple values into one | `PENDING` and `QUEUED` both become `WAITING` | Loss of ability to distinguish original records |
| Change precision | `DECIMAL(19,4)` to integer cents | Rounding, overflow, altered comparisons |
| Change units | Milliseconds to seconds | Values remain numbers yet are off by a factor of 1000 |
| Change date/time convention | Local time to UTC | Wrong instants when old timezone is unknown |
| Change serialization | JSON schema v1 to v2 | Old data and external consumers fail to parse |
| Change encryption key/algorithm | Ciphertext format v1 to v2 | Historical records unrecoverable if key/metadata lost |
| Change broad mapping via `autoApply` | Converter applies automatically across many fields | Unintended impact on unrelated attributes |

Actual risk depends on existing data and deployment topology. Never call a change "small" simply because few lines of Java changed.

## 6. Readable Does Not Guarantee Semantic Compatibility

Imagine a monetary converter storing `BigDecimal` in **VND (dong)**:

```text
Database amount = 150000
Domain Money = 150000 VND
```

A new version decides stored numbers mean **thousands of VND** to save space:

```text
Database amount = 150000
Domain Money = 150000000 VND  ← wrong without migration
```

The column type is still numeric and Java conversion runs without errors. Yet the meaning shifted by a factor of 1000.

Another example is normalizing customer codes:

```text
v1: "ab01" and "AB01" were kept as two distinct values
v2: normalize(value) = uppercase(value)
```

If after the change both become `"AB01"`, the new converter **collapses two distinct values**. This can break `UNIQUE` constraints, lookup keys, data joins, and business rules.

Thus, compatibility evaluation must examine:

- Does data preserve **units**?
- Is precision or information lost?
- Are two previously distinct values collapsed into one?
- Are different values misinterpreted as the same state?
- Are there rules around letter casing, whitespace, accents, collation, locale, or timezone?
- How are `null`, empty strings, and "unknown value" distinguished?

**Parsing successfully** is only a technical prerequisite. **Preserving meaning** is the real goal of persistence.

## 7. Profiling Existing Datasets Before Changing Rules

Before migrating, determine which representations exist in the data, how many rows use each, and what anomalies exist.

For `state_code`:

```sql
SELECT state_code, COUNT(*) AS total
FROM orders
GROUP BY state_code
ORDER BY state_code;
```

Hypothetical output:

| `state_code` | `total` |
| --- | ---: |
| `N` | 12540 |
| `S` | 4860 |
| `D` | 7620 |
| `NULL` | 3 |
| `X` | 12 |

In this case, you cannot map only `N/S/D` and declare full compatibility. Three `NULL` rows and twelve `X` rows need investigation. They could be corrupted data, values from a very old version, direct SQL edits, or an undocumented extension.

Querying values outside the expected set:

```sql
SELECT id, state_code
FROM orders
WHERE state_code IS NULL
   OR state_code NOT IN ('N', 'S', 'D');
```

When matching exact values, also watch out for database collation or trailing-space handling. For instance, `"s"` and `"S"` may compare equal or unequal depending on column collation and query settings.

For changes to money, dates/times, or complex formats, profiling may include:

- `MIN`, `MAX`, negative values, zeros, huge values, decimal digit counts.
- Distribution over time across periods when different app versions ran.
- Count of unparseable records or timestamps lacking timezone context.
- Values colliding after normalization.
- Rows stored under mixed formats within the same column.

Perform data profiling only with authorized access and proper protection of sensitive fields. Examples in this lesson use synthetic values to focus on conversion rules.

## 8. Evaluating Schema and Constraint Compatibility

Converters run in Java code, while the database enforces **column types, lengths, keys, constraints, and indexes**.

### 8.1. Column Length and Type

Before changing `"S"` to `"SHIPPED"`, the schema may be:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    state_code VARCHAR(1) NOT NULL
);
```

You must widen the column **before** any instance writes longer codes. For example, in PostgreSQL:

```sql
ALTER TABLE orders
ALTER COLUMN state_code TYPE VARCHAR(16);
```

This DDL syntax is PostgreSQL-specific; MySQL, Oracle, or SQL Server require their respective syntax. Beyond length, check whether any constraint restricts the column to single-character codes.

### 8.2. `CHECK` and Foreign Keys

If the schema has:

```sql
CHECK (state_code IN ('N', 'S', 'D'))
```

every write of `"SHIPPED"` will fail until the constraint is expanded or updated. Do not blindly drop all constraints just "to let the app run." Instead, plan a transition phase accepting both **old codes** and **new codes**, then tighten again once data is fully migrated.

If values map to **codes in a reference table**, update reference rows and foreign keys in proper order. In some scenarios, designing a stable lookup table avoids needing frequent converter changes.

### 8.3. `UNIQUE` and Indexes

Changing letter casing or normalization can introduce collisions:

```text
Old DB: "ab01", "AB01" (two distinct strings under old rules)
After normalization: "AB01", "AB01" (duplicate)
```

Creating a unique index on the new representation may fail, or new code may merge two accounts that the legacy system treated as separate. Check for collisions **before** changing read/write rules.

Indexes serving `WHERE` or `ORDER BY` must also be re-evaluated when changing `VARCHAR` to `INTEGER`, adding query-time conversions, or changing collation. A converter that is "logically right" yet prevents queries from using indexes still creates operational risk.

## 9. Using a Transition Converter to Read Both Old and New Formats

To move from `N/S/D` to full names without breaking reads of legacy rows, first expand the **read side**.

For example:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class CompatibleOrderStateConverter
        implements AttributeConverter<OrderState, String> {

    @Override
    public String convertToDatabaseColumn(OrderState state) {
        if (state == null) return null;

        // Initially continue writing the old format.
        return switch (state) {
            case NEW       -> "N";
            case SHIPPED   -> "S";
            case DELIVERED -> "D";
        };
    }

    @Override
    public OrderState convertToEntityAttribute(String code) {
        if (code == null) return null;

        return switch (code) {
            case "N", "NEW"             -> OrderState.NEW;
            case "S", "SHIPPED"         -> OrderState.SHIPPED;
            case "D", "DELIVERED"       -> OrderState.DELIVERED;
            default -> throw new IllegalArgumentException(
                "Unknown order state code: " + code
            );
        };
    }
}
```

This converter has two key properties:

1. **Reads both formats:** `"N"` and `"NEW"` both decode to `OrderState.NEW`.
2. **Still writes the old code:** `OrderState.NEW` persists as `"N"`.

This allows deploying read compatibility first. Still, bidirectional transition converters may run alongside multiple app versions; decide explicitly when switching the write side becomes safe.

### Why Not Switch the Write Side on the Very First Deploy?

Suppose two instances are running:

```text
Instance A: v1 — reads only "N", "S", "D"
Instance B: v2 — reads "N"/"NEW", yet already writes "NEW"
```

If B updates a row to `"NEW"`, A can fail to read it. During a rolling deployment, **v2 should widen reads first while continuing to write the format v1 can read** until no v1 instances or old-code consumers remain.

This condition applies equally to batch jobs, background consumers, and other services that may not upgrade simultaneously with the web application.

## 10. Phased Rollout Strategy: Expand → Migrate → Contract

For systems that must stay online during upgrades, a standard approach is **expand–migrate–contract**.

```text
Initial state
    Data: N/S/D
    App: reads/writes only N/S/D
                 │
                 ▼
Step 1 — Expand schema
    Column/constraint accepts N/S/D and NEW/SHIPPED/DELIVERED
                 │
                 ▼
Step 2 — Expand reader
    All apps read both formats
    Still write N/S/D
                 │
                 ▼
Step 3 — Switch writer
    Only when no old readers remain:
    start writing NEW/SHIPPED/DELIVERED
                 │
                 ▼
Step 4 — Migrate history
    Backfill N/S/D rows to new codes
    Monitor for stray old writers and incoming rows
                 │
                 ▼
Step 5 — Contract
    Only new data remains and all consumers upgraded
    Narrow converter/constraints, remove legacy code
```

### Step 1: Prepare the Schema

Widen `VARCHAR(1)` to fit `DELIVERED`; adjust constraints so during transition both are allowed:

```text
N, S, D, NEW, SHIPPED, DELIVERED
```

Prepare DDL for the target database with an appropriate rollout and rollback plan. Do not alter column types on large tables during peak traffic without estimating lock impact and migration duration.

### Step 2: Deploy Compatible Readers

Deploy the converter that reads both old and new codes while still writing old codes. As long as any v1 instance understanding only old codes remains, do not flip the writer.

This step must also update **other readers** such as services, jobs, reports, and data pipelines. Checking only HTTP server instances is insufficient if a nightly job still expects the old format.

### Step 3: Switch the Write Side to New Codes

After confirming all necessary readers understand the new format, update:

```java
@Override
public String convertToDatabaseColumn(OrderState state) {
    return state == null ? null : state.name();
}
```

while keeping the decoder capable of reading both old and new codes. At this stage the database may hold both formats simultaneously because historical rows still have old codes.

Depending on architecture, enabling the new writer can happen in a subsequent release or via a tightly controlled feature flag. If using a feature flag, ensure no node or worker starts writing new codes while an un-upgraded consumer remains.

### Step 4: Backfill Legacy Data

Illustrative SQL:

```sql
UPDATE orders
SET state_code = CASE state_code
    WHEN 'N' THEN 'NEW'
    WHEN 'S' THEN 'SHIPPED'
    WHEN 'D' THEN 'DELIVERED'
    ELSE state_code
END
WHERE state_code IN ('N', 'S', 'D');
```

On large tables, backfill in controlled batches to avoid huge transactions, long locks, and replication lag. If old app instances still write concurrently, backfill progress can be "undone" by newly inserted rows still using old codes. That is why writer-switch timing and write-source monitoring are essential.

### Step 5: Contract Support

Once legacy data is gone, all writers emit new codes, and rolling back to a version unaware of new codes is no longer needed, you can:

- Remove legacy `N/S/D` read branches if the new contract permits.
- Tighten `CHECK` constraints to accept only new codes.
- Clean up transition code or retired feature flags.
- Update schema documentation and integration contracts.

**Do not contract too early.** Keeping backward-read support for a period can be sensible if backups, recovery jobs, or historical event replays still exist.

## 11. Evaluating Rollback Before Switching Writers

Application rollback is often treated as "redeploying the previous binary." With converters, that is only safe if the previous binary understands the format written while the newer version ran.

For example:

```text
10:00  Deploy v2, starts writing "SHIPPED"
10:10  Several rows already contain "SHIPPED"
10:15  Bug discovered, rollback to v1 which understands only "S"
10:16  v1 reads newly updated rows → fails
```

A deployment rollback succeeding at the binary level **is not a data rollback**.

Viable strategies depend on requirements:

1. **Defer switching the writer** until the window for rolling back to the old version has passed.
2. **Maintain a bridge release** understanding both old and new formats as a safe rollback target.
3. **Prepare a data rollback** if reverse conversion is lossless and writes can be controlled.
4. **Place the new representation in a new column** if in-place changes cannot support both versions simultaneously.
5. **Accept a roll-forward policy** past the point of no return, fixing forward rather than reverting to binaries that cannot read new data.

Before deciding, ask explicitly: **"When we hit rollback, who will decode the rows already written by the new version?"**

## 12. When to Add a New Column Instead of Converting In Place?

Changing a column in place works well when:

- New and old formats can coexist inside the same column.
- There is an exact one-to-one mapping between formats.
- Readers and writers can be upgraded in controlled stages.
- Migrations do not cause unacceptable locking, conflicts, or operational impact.

Conversely, consider **adding a new column** when the representation changes fundamentally:

```text
amount_text      -> amount_minor_units
local_time_text  -> occurred_at_utc
payload_v1       -> payload_v2
encrypted_v1     -> encrypted_v2
```

Example migrating monetary values to minor units:

```sql
ALTER TABLE invoices
ADD COLUMN amount_minor_units BIGINT;
```

You then define the conversion from the old column to the new column, backfill, dual-write if necessary, switch readers, verify accuracy, and finally drop the old column.

For currencies, **not every currency has the same number of fractional digits**. Using minor units requires explicit per-currency rules, precision, scale, and rounding. Never blindly multiply every `BigDecimal` by `100`.

Adding a column lets you verify both representations side by side and gives a cleaner rollback path, at the cost of extra operational work, synchronization, and transition time. It is a design trade-off rather than a universal rule.

## 13. Changing Monetary Converters: Evaluating Precision

Consider a value object:

```java
public record Money(java.math.BigDecimal amount) {
    public Money {
        if (amount == null) {
            throw new IllegalArgumentException("amount");
        }
    }
}
```

Suppose the old version stored exact decimals:

```text
Domain:  12.3456
DB:      DECIMAL(19, 4) = 12.3456
```

A new version wants to store integer minor units with two fractional digits:

```text
Domain:  12.3456
New DB:  1235 (if rounded HALF_UP)
Loaded:  12.35
```

The new conversion does not preserve `12.3456`. If the system uses four decimal places for exchange rates or taxes, this change can distort calculations.

Evaluation must distinguish:

- **Storage precision:** scale and precision of the old `DECIMAL` vs. the new integer.
- **Rounding policy:** `HALF_UP`, `HALF_EVEN`, or another domain rule.
- **Large values:** whether values can overflow `long` after scaling.
- **Negative values:** whether they are permitted and how rounding handles negatives.
- **Currency:** whether `currency` must be stored to interpret the minor-unit exponent.
- **Queries:** whether `SUM`, `AVG`, `ORDER BY`, and reports change behavior.
- **Historical data:** whether values convert losslessly or require sign-off on rounding tolerances.

If a conversion is lossy, document that **an exact rollback via inverse conversion is impossible**. Losing original precision is a business and storage decision, not a JPA syntax detail.

## 14. Changing Dates, Times, and Timezones: Same Timestamp Shape, Different Meaning

A legacy system stores timestamps in local time:

```text
DB: 2026-11-15 09:00:00
Old meaning: 09:00 in Asia/Ho_Chi_Minh
```

A new version wants all timestamps interpreted as UTC:

```text
DB: 2026-11-15 09:00:00
New meaning: 09:00 UTC
```

Both string and SQL column type may look identical, yet the two instants are seven hours apart. Switching the converter or JDBC timezone configuration without migrating data corrupts schedules, event ordering, and SLAs.

When evaluating, establish:

1. Does historical data represent an **instant** or a **local date-time**?
2. Was the original timezone stored explicitly or only implied by server configuration?
3. Did historical records span timezone-rule changes or daylight-saving time transitions?
4. How are ambiguous/nonexistent local times around DST boundaries handled?
5. Do results align with `Instant`, `OffsetDateTime`, `LocalDateTime`, and the column type in use?
6. Do other apps or jobs infer a timezone from this column on their own?

Do not "fix" data by adding or subtracting a fixed hour offset across all regions and years if records depend on timezones with historical rule changes.

## 15. Changing JSON or Serialized String Formats

A value object can be serialized to JSON and stored in a text or native JSON column:

```json
{
  "street": "12 Main St",
  "city": "Hanoi"
}
```

Later schema v2 renames fields:

```json
{
  "line1": "12 Main St",
  "city": "Hanoi",
  "countryCode": "VN"
}
```

The problem goes beyond updating the Java mapper. Verify:

- Does the v2 parser read the legacy `street` field?
- If `countryCode` was never saved, what default accurately reflects historical data?
- Can the v1 parser handle the new `line1` and `countryCode` fields?
- Do ETL jobs or dashboards extract the JSON path `$.street`?
- Should a `formatVersion` field be added inside the payload to distinguish formats long term?

Example versioned strategy:

```json
{
  "formatVersion": 2,
  "line1": "12 Main St",
  "city": "Hanoi",
  "countryCode": "VN"
}
```

If legacy payloads lack `formatVersion`, the converter needs an explicit detection rule—such as treating missing version as v1 **only when that assumption truly holds across all historical rows**.

A useful practice is **reading multiple versions while writing one canonical format** once compatibility with legacy consumers is clear. Still, supporting old versions forever has maintenance cost; establish a policy for retiring legacy formats.

## 16. Encryption, Masking, and Compression Are Metadata-Sensitive Conversions

A converter may turn plaintext into ciphertext or compress payloads for storage. When rotating algorithms or keys, do not assume old ciphertext will automatically decrypt under the new converter.

Conceptual metadata format example:

```text
v1:<key-id>:<ciphertext>
v2:<key-id>:<nonce>:<ciphertext-and-auth-tag>
```

Evaluate the ability to identify **version, key-id, and decryption metadata** along with a recovery path for historical records. Format changes must preserve readability for records created prior to the cutover for as long as required.

Architectural precautions:

- Never return the same fallback value for decryption failures and genuinely empty data.
- Never log sensitive plaintext simply to debug a converter.
- Keep key management and key lifecycles separate from domain logic.
- Define criteria for handling unconvertible rows before retiring old keys.
- Ensure backup/restore workflows retain metadata and keys matching the backup's data era.

For critical data, a converter compatibility failure can render **persisted records permanently unreadable**, rather than merely slowing down queries.

## 17. Impact on JPQL, Criteria API, Native SQL, and Reporting

An `AttributeConverter` is normally applied by the provider to mapped attribute values when reading, writing, and binding query parameters per standard semantics. Consequently, JPQL queries using domain types are easier to maintain than hardcoded DB codes.

For example:

```java
List<PurchaseOrder> shipped = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.state = :state",
    PurchaseOrder.class
).setParameter("state", OrderState.SHIPPED)
 .getResultList();
```

The parameter has type `OrderState`, and the provider converts it to the storage code via the converter.

However, a transition pitfall exists: **if the same status is stored as both `"S"` and `"SHIPPED"`**, the write-side converter produces only one representation, e.g., `"SHIPPED"`. The generated SQL predicate may be:

```sql
WHERE state_code = 'SHIPPED'
```

This query **will not automatically find legacy rows containing `"S"`** just because the read side of the converter understands both forms.

This point is easy to miss:

> **Being able to decode multiple formats does not mean a single column equality comparison will match all of them.**

During mixed-format periods, plan explicitly:

- Keep writing only one format and avoid mixing stored formats until query strategy is settled.
- Backfill data in a controlled way before relying on queries targeting the new code.
- Use temporary queries matching both old and new codes where appropriate, removing them after migration completes.
- Use an additional canonical/normalized column in architectures with strict lookup requirements.

Specifically audit:

| Usage Site | Potential Impact |
| --- | --- |
| JPQL `WHERE property = :value` | Parameter encodes to one format, missing rows stored in the other |
| JPQL/Criteria `ORDER BY` | String/numeric sort order of the new representation may differ |
| Native SQL | DB code literals are often hardcoded in queries |
| SQL views and materialized views | Predicates, groupings, or refresh logic may need updating |
| Reports and BI | Dashboards may group `"S"` and `"SHIPPED"` as two distinct states |
| Direct batch SQL updates | Bypass JPA converters and may keep writing old codes |
| Indexes and constraints | May need changes to match new types/formats |
| Caches and search indexes | May retain old values or drift out of sync with transactions |

Some providers offer specialized query extensions; when using them, document the version dependency rather than assuming standard JPA rewrites every filter across both representations automatically.

## 18. Cache and Persistence Context Compatibility

The persistence context holds managed entities for the lifetime of an `EntityManager`. Second-level caches, if enabled, can also retain entity state across contexts and transactions depending on provider mechanics.

When a converter changes, examine:

- Does the cache store **converted Java values** or another internal representation?
- Are cache entries written by an older version still valid for new code?
- Do multiple nodes share a cache while running two different converter versions?
- When backfilling directly via SQL, does the cache become stale?
- Should caches be evicted or switched to a new cache region/namespace to avoid serving incompatible entries?

Do not assume SQL migration `UPDATE`s automatically refresh cached entities. Caches outside the database and persistence contexts have their own lifecycles.

At the standard API level, `EntityManagerFactory.getCache()` allows eviction in environments supporting shared caches. Still, invalidation mechanics, cache regions, and synchronization guarantees must be verified against your actual provider and cache implementation.

## 19. Changing `autoApply` and Converter Scope

A JPA converter can be declared as:

```java
@Converter(autoApply = true)
public class SomeValueConverter
        implements AttributeConverter<SomeValue, String> {
    // ...
}
```

`autoApply = true` instructs the provider to automatically apply the converter to type-compatible attributes per JPA rules within supported scope. This is convenient, yet it also means **a single converter change can affect many entities at once**.

For example, `CurrencyCode` is used in:

```text
Invoice.currency
Payment.currency
Refund.currency
ReportSnapshot.baseCurrency
```

If one converter applies broadly and changes representation from `"VND"` to `"704"`, all related tables and columns are affected. Never modify the converter and test only `Invoice`.

With explicitly applied converters:

```java
@Convert(converter = CurrencyCodeConverter.class)
private CurrencyCode currency;
```

scope is easier to see, yet you must still check every place referencing that converter. Take extra care when attributes use `@Enumerated`, as enum mapping and `AttributeConverter` are separate mechanisms; do not combine both on the same attribute expecting them to cooperate automatically.

Blast radius is a key input to compatibility evaluation: **one converter class can define the storage contract for many columns**.

## 20. Strategies for Handling Unexpected Values During Conversion

During migrations, a converter may encounter unrecognized codes:

```java
@Override
public OrderState convertToEntityAttribute(String code) {
    if (code == null) return null;

    return switch (code) {
        case "N", "NEW" -> OrderState.NEW;
        case "S", "SHIPPED" -> OrderState.SHIPPED;
        case "D", "DELIVERED" -> OrderState.DELIVERED;
        default -> throw new IllegalArgumentException(
            "Unsupported state code: " + code
        );
    };
}
```

Throwing an exception surfaces anomalous rows loudly instead of misreading them into a valid state. However, error handling policy must suit the use case:

- **Core transactional data:** usually requires fail-fast detection to prevent misinterpretation.
- **External imports:** may require quarantining bad rows for separate remediation.
- **Optional UI display values:** may tolerate showing "unknown" if permitted by the domain.
- **Models with an explicit `UNKNOWN` state:** use only when its domain meaning is well defined, never as a blanket mask for conversion bugs.

Distinguish `null` meaning "absent per domain" from a data integrity violation. Having a converter return `null` for any unknown code destroys information and triggers errors downstream where the root cause is harder to trace.

If the design must preserve unknown codes and round-trip them faithfully, consider a **value type wrapping the raw code** instead of a closed enum. That retains original codes without data loss, though domain models and usage rules must adapt accordingly.

## 21. Determinism, Stability, and Converter Side Effects

A converter used in persistence should behave as **deterministically** as possible: given the same input value and configuration version, it produces the same stored representation.

Dangerous example:

```java
@Override
public String convertToDatabaseColumn(Code code) {
    return java.time.Instant.now() + ":" + code.value();
}
```

Each write of the exact same `Code` produces a different stored string. Equality checks, indexes, uniqueness constraints, and query matching stop working as expected.

Exercise caution if a converter:

- Depends on the server's default timezone.
- Depends on default locale or charset.
- Reads configuration that varies across nodes without an explicit version.
- Triggers side effects like API calls, events, or audit logs.
- Uses randomness when stored data must be compared by value.
- Mutates domain values during encode/decode.

For problems like authenticated encryption with random nonces, **non-determinism is an intentional security property**. In those cases, redesign querying/searching and data contracts accordingly; never compare ciphertexts directly expecting equal plaintexts to match.

If a converter behaves differently across environments, rolling deployments become even harder to reason about because two nodes running identical code can write different representations.

## 22. Required Tests Before Changing Conversion Rules

During feature development, the essential challenge is verifying **historical compatibility** against real data formats from earlier versions. Testing only newly written and newly read values with the new converter is not enough.

### 22.1. Read/Write Matrix Across Versions

Suppose there are three versions:

- **v1:** reads/writes old codes `N/S/D`.
- **v2:** reads both old and new, still writes old codes.
- **v3:** reads both old and new, starts writing new codes.

Conceptual matrix:

| Reader | Data written by v1 | Data written by v2 | Data written by v3 |
| --- | --- | --- | --- |
| v1 | Readable | Readable | **Not guaranteed** |
| v2 | Readable | Readable | Readable |
| v3 | Readable | Readable | Readable |

Because v2 still writes old codes, v1 can read v2's writes. Once v3 starts writing new codes, v1 may fail to read them. Therefore, v3 should only enable writing new codes after v1 readers no longer access that data.

### 22.2. Scenarios That Should Be Covered

| Scenario | Expectation |
| --- | --- |
| Legacy row with valid old code | New converter restores exact domain value |
| New row with valid new code | New converter restores exact domain value |
| `null` and empty strings | Conforms to contract without silent conflation |
| Unrecognized code | Errors or follows intentional handling policy |
| Boundary values | No overflow, precision loss, or column truncation |
| Varying letter case | Matches case-sensitivity/collation rules |
| Concurrent app versions | Does not write codes that break required readers |
| Filtered queries on attribute | Matches both old and new rows or relies on guaranteed migration |
| Native SQL, reports, batch jobs | No stale hardcoded legacy code conditions |
| Re-running backfill | Does not corrupt already migrated rows |
| Planned rollback | Rollback target can read newly created rows |
| Cache holding pre-migration entries | Does not serve incorrect or stale state |

### 22.3. Reading Legacy Data Fixtures

A valuable test seeds rows directly in the v1 format, then loads them using v2/v3 application code:

```sql
INSERT INTO orders(id, state_code)
VALUES (101, 'N'), (102, 'S'), (103, 'D');
```

In an integration test configured with a matching schema:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 102L);

assertEquals(OrderState.SHIPPED, order.getState());
```

This illustrates a historical compatibility test; the entity needs `getState()` and the corresponding mapping. This differs from a unit round-trip test that merely invokes `convertToDatabaseColumn` and `convertToEntityAttribute` on the same converter.

### 22.4. Query Testing During Mixed-Format Phases

When the database holds both `"S"` and `"SHIPPED"`, verify that business queries return **all** matching rows. If a query encodes `OrderState.SHIPPED` solely as `"SHIPPED"`, it can miss `"S"`. This test catches bugs that pure converter unit tests cannot see.

### 22.5. Migration Testing

Migration tests should cover:

- Running against a snapshot/schema containing legacy data shapes.
- Comparing row counts before and after, plus null/invalid counts.
- Spot-checking semantic equivalence on representative samples before and after.
- Verifying constraints and indexes after conversion.
- Re-running if the migration is designed to be idempotent.
- Testing rollback or recovery plans.
- On large tables, measuring locks, transaction logs, replication lag, and batch durations.

These checks belong to the application change verification process, distinct from merely authoring a Markdown lesson successfully.

## 23. Using a Decision Table to Choose a Strategy

| Situation | Typically Appropriate Approach |
| --- | --- |
| Logic refactor only, representation unchanged | Preserve contract; test edge cases and regressions |
| Adding read support for a new format without writing it yet | Expand reader first; keep old writer |
| Bijective representation change | Compatible reader, migration, and coordinated writer switch |
| Lossy representation change | Business sign-off, retain raw copy or irreversible cutover plan |
| Major column-type change or formats cannot coexist in one column | Consider adding a new column, dual-write/backfill |
| Multi-instance rolling deployment | Evaluate reader/writer compatibility matrix and rollback |
| External consumers outside Java | Treat storage format as an integration contract; coordinate upgrades |
| Legacy data of unclear origin/version | Profile distributions; add version/metadata if needed |
| Converter uses `autoApply` | Inventory every affected field/table |
| Queries depend on physical stored values | Temporary dual-format queries, backfill, and result verification |
| Changing encryption or serialization | Retain version metadata, historical decoding, and recovery plan |

Do not choose an in-place migration simply because the SQL looks short, and do not maintain prolonged dual-writes unnecessarily. Base the decision on data correctness, deployment model, and actual observability.

## 24. A Change Plan You Can Present to the Engineering Team

Suppose the goal is migrating `state_code` from single-character codes to full names. A reviewer-ready plan should contain the following sections.

### 24.1. Old and New Contracts

```text
OLD:
  NEW       <-> "N"
  SHIPPED   <-> "S"
  DELIVERED <-> "D"

NEW:
  NEW       <-> "NEW"
  SHIPPED   <-> "SHIPPED"
  DELIVERED <-> "DELIVERED"
```

Document `null` semantics, unknown codes, integrity rules, and every table/column affected.

### 24.2. Data Profile

Example inspection output:

```text
N: 12,540 rows
S:  4,860 rows
D:  7,620 rows
other: 15 rows
```

Resolve the `other` group before declaring migration readiness. If needed, establish business classification rules instead of blindly rewriting them to `NEW`.

### 24.3. Rollout Sequence

1. **Schema:** widen the column and update required constraints.
2. **Read path:** deploy decoder accepting both old and new; keep writer old.
3. **Consumers:** upgrade all nodes, jobs, and integrations reading the new codes.
4. **Write path:** switch writer to full names after confirming zero old readers remain.
5. **Backfill:** update legacy rows per approved mapping and monitor for stray old writes.
6. **Verification:** compare row counts, queries, business outcomes, and metrics.
7. **Contract:** tighten constraints/decoder and remove transition code once safe.

### 24.4. Acceptance Criteria

For example:

- Every pre-migration row decodes to the right `OrderState`, or anomalous codes are quarantined.
- Zero writers emit `N/S/D` after the confirmed writer cutover.
- Business queries miss zero rows due to dual representations.
- Tables and workload indexes stay within performance budgets.
- Rollback or incident-response plan aligns with the moment new-format writes begin.
- Backup/restore and background jobs read data across all supported versions.

### 24.5. Observability Metrics

During transition, track:

- Count of rows still holding old codes.
- Decode / unknown-code error rates.
- Count of old-code writes occurring after writer switch.
- Query result discrepancies between old and new logic.
- Constraint violations and transaction rollbacks.
- Duration, locks, replication lag, and query latency during backfill.

Without observability signals, it is hard to tell when the transition is genuinely safe to retire the old format.

## 25. Reasoning Exercises

### Exercise 1: Is Changing Enum Codes Still Compatible?

Converter v1:

```text
ACTIVE  -> "A"
BLOCKED -> "B"
```

Converter v2:

```text
ACTIVE  -> "ACTIVE"
BLOCKED -> "BLOCKED"
```

**Question:** If v2 deploys directly onto a database still holding `"A"` and `"B"`, what are the risks?

**Hint:** Code compiles, yet the reader fails to recognize old codes; the column may be too short; v1 cannot read v2 data; SQL and reports may still rely on old codes.

### Exercise 2: Converter Reads Both Yet Queries Miss Rows

Database contains:

| id | state_code |
| ---: | --- |
| 1 | S |
| 2 | SHIPPED |

The converter decodes both `"S"` and `"SHIPPED"` to `OrderState.SHIPPED`, yet `convertToDatabaseColumn(SHIPPED)` returns only `"SHIPPED"`.

**Question:** Will a JPQL query `WHERE o.state = :state` with parameter `SHIPPED` necessarily return both rows?

**Answer:** No. The parameter is normally encoded into a single SQL representation. Plan mixed-format querying or backfill to standardize rows.

### Exercise 3: Changing Storage Units

The old database stores milliseconds since epoch; the new converter interprets the same column as seconds since epoch. Both still use `BIGINT`.

**Question:** Why do schema checks and compilation fail to catch this bug?

**Answer:** The data type did not change, yet **units and semantics** changed. A migration or versioned interpretation is required; otherwise timestamps will be misread by a factor of a thousand.

### Exercise 4: Rolling Deployment

Three v1 instances remain, reading only `N/S/D`. One v2 instance has been deployed reading both old and new.

**Question:** Should the v2 instance immediately enable writing `NEW/SHIPPED/DELIVERED`?

**Answer:** Not yet, if v1 instances can still read rows updated by v2. First upgrade all relevant readers and establish a safe rollback strategy.

### Exercise 5: Lossy Converter

A new converter normalizes all customer codes to uppercase. Legacy rows have `"ab-01"` and `"AB-01"` as two distinct customers.

**Question:** Is this a parsing, schema, or domain problem?

**Answer:** All three can be involved, yet the biggest risk is **losing domain identity distinction**. Two distinct values collide; unique keys and lookup logic can conflict. It cannot be fixed safely just by editing a Java method.

## 26. Common Pitfalls

**"The new converter works on new data, so we're good."** Insufficient: test historical rows written by prior versions.

**"Keeping the generic signature `AttributeConverter<X, Y>` means it's compatible."** Types can stay identical while codes, units, precision, or meaning change.

**"If the converter reads both formats, queries will match both."** Not guaranteed: equality predicates usually encode parameters into a single physical representation.

**"Rolling deployments only require new servers to read old data."** Old servers may also need to read data written by new servers.

**"Rolling back code equals a full rollback."** Rows already written in the new format remain in the database after reverting binaries.

**"Having schema constraints prevents every error."** Constraints check format/value sets, not whether `"S"` still means the same thing after redefining codes.

**"Native SQL doesn't matter if entities use converters."** Native SQL, direct jobs, CDC, and reports bypass JPA converters completely.

**"Just return null for unknown codes."** That hides corrupted data and destroys diagnostic trails.

**"Migration finished, so delete the old decoder immediately."** Confirm no old writers, backups, or historical payloads still require that decoder.

**"Row counts before and after match, so migration succeeded."** Data can change units, merge values, or misdecode semantics without losing a single row.

## 27. Checklist When Reviewing Converter Changes

When reviewing a pull request modifying an `AttributeConverter` or value-type mapping rule, check in this order:

1. **Input/output diff:** explicitly write `Java → DB` and `DB → Java` examples before and after.
2. **Identify historical data:** under which rules and versions/metadata were existing rows written?
3. **Assess meaning preservation:** does round-tripping lose info, change units, or merge values?
4. **Assess bidirectional compatibility:** can new readers decode old formats; will old readers see new writes during rollout?
5. **Check schema:** type, length, nullability, indexes, unique, CHECK, foreign keys.
6. **Check queries and downstream consumers:** JPQL, native SQL, reports, jobs, data pipelines, caches.
7. **Design transition:** widen readers/schema before switching writers; ensure observable migrations.
8. **Define rollback:** when is rollback safe, and when must we roll forward?
9. **Define exit criteria:** when is it truly safe to drop legacy compatibility code?
10. **Document the new contract:** so future upgrades do not repeat the same mistakes.

This connects **value types** to broader JPA topics such as attribute mapping, schema management, querying, transactions, and application lifecycles.

## Conclusion

A conversion rule in ORM/JPA is **a contract between domain values and long-lived persisted data in the database**. When changing rules, evaluate backward readability, meaning preservation, forward writes, compatibility with concurrently running app versions, impact on schemas/queries/caches, and rollback safety.

The hard part is not writing extra `switch` branches inside `AttributeConverter`, but handling periods when **multiple data formats and multiple application versions coexist**. A converter that reads both formats can still leave queries missing rows; a change preserving both Java and SQL types can still corrupt units or business meaning.

Whenever modifying a converter, start with the question: **"What values already live in the database, who reads and writes them, and how will each version interpret those values throughout the transition?"** Answering that question, then designing matching migrations and tests, lets value types evolve without sacrificing data integrity.
