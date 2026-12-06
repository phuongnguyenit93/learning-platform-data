# Compatible Reading When Data or Schemas Have Multiple Versions in Hibernate

In Java systems using Hibernate, changing database structures is rarely as simple as editing a `@Column` annotation and restarting the app. Under continuous deployment, there is almost always a window where **old applications, new applications, and rows written in multiple formats** coexist.

For example, the initial version stores order amounts in an `amount_cents BIGINT` column, and later the system wants `amount_decimal DECIMAL(19,2)` and `currency_code VARCHAR(3)`. During rollout:

- Old rows have only `amount_cents`.
- New rows may have both representations.
- Some older instances still know only the legacy column.
- Some newer instances want to read the new format.
- A background job is gradually converting data.
- Tenant A has upgraded its schema, while tenant B has not.
- Long-lived messages or JSON payloads still hold the old structure.

If new code simply calls `order.getAmountDecimal()`, old rows may return `null`. If new code maps a column that does not yet exist in the database, even a `SELECT` can fail. If old code can no longer read new rows, rolling deployments can break mid-rollout.

**Compatible reading** is the ability to accurately interpret data across valid versions **within a defined transition window**, without silently losing meaning, assuming schemas are uniform everywhere, or breaking transaction consistency for active traffic.

This lesson focuses on:

1. Distinguishing application, schema, data, and entity versions.
2. Designing an **expand → migrate → contract** workflow with safe milestones for both readers and writers.
3. Building **dual-read** with explicit source-selection rules rather than careless `COALESCE`.
4. Applying Hibernate mappings, JPQL/Criteria projections, `AttributeConverter`, and versioned JSON handling.
5. Protecting data during application rollbacks, parallel backfills, L1/L2 caching, and multi-tenancy.
6. Testing the version matrix, observing legacy-read rates, and deciding when compatibility branches can be deleted.

> Scope: this article uses `jakarta.persistence` and modern Hibernate APIs. For Hibernate 5 or `javax.persistence` projects, use corresponding imports and APIs. Migration execution on PostgreSQL, MySQL, Oracle, SQL Server, or other DBMSs must consider engine-specific syntax and transaction/DDL behavior; there is no single SQL migration portable across all systems.

---

## 1. Four Types of Versions Not to Confuse

The word "version" is overloaded across several concepts:

| Type | Example | Question It Answers |
| --- | --- | --- |
| Application version | `order-service 2.8` | Which structures does this binary know how to read/write? |
| Database schema version | Flyway migration `V42` | Which tables, columns, indexes, and constraints exist? |
| Data representation version | `amount_format_version = 1/2` | Which meaning and format does **this row/payload** carry? |
| JPA optimistic locking version | `@Version long version` | Has another transaction modified this row? |

Specifically, Hibernate's `@Version` **is not** a data version for selecting a parser.

```java
@Version
private long version;
```

That property helps detect concurrent updates via optimistic locking. Seeing `version = 9` on a row never tells you it holds JSON schema v9 or amount format v9.

### Three Questions to Ask Before Every Migration

1. **Does the schema have the column to read yet?** If not, HQL/SQL referencing the column will fail regardless of row data.
2. **Has the data converted format yet?** A column existing does not mean every row is backfilled.
3. **Which writers remain active?** If an older binary still writes the old column, the new binary must handle the possibility that new data has gone stale.

Only by separating these three questions can you build a truly sound compatible-reading plan.

## 2. A Running Scenario: Changing How Money Is Stored

Version one stored amounts in cents, fixed to USD:

```sql
CREATE TABLE purchase_orders (
    id             BIGINT PRIMARY KEY,
    amount_cents   BIGINT NOT NULL,
    status         VARCHAR(20) NOT NULL
);
```

Sample data:

| id | amount_cents | v1 Meaning |
| ---: | ---: | --- |
| 1001 | 1299 | USD 12.99 |
| 1002 | 0 | USD 0.00 |
| 1003 | -150 | USD -1.50, if domain allows negatives |

The application used:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "amount_cents", nullable = false)
    private long amountCents;

    // ...
}
```

Later, the product needs decimal amounts and currency codes:

```sql
ALTER TABLE purchase_orders
    ADD COLUMN amount_decimal DECIMAL(19, 2);

ALTER TABLE purchase_orders
    ADD COLUMN currency_code VARCHAR(3);

ALTER TABLE purchase_orders
    ADD COLUMN amount_format_version INTEGER;
```

This DDL illustrates the idea only; syntax, locking, and impact on large tables depend on the DBMS.

Final target:

| id | amount_decimal | currency_code | amount_format_version |
| ---: | ---: | --- | ---: |
| 1001 | 12.99 | USD | 2 |
| 1002 | 0.00 | USD | 2 |
| 1003 | -1.50 | USD | 2 |

During transition, however, the same table can hold both v1 and v2 rows.

## 3. Schema and Data States

Name your rollout states explicitly:

| State | Schema | Data |
| --- | --- | --- |
| S0 — Legacy | Only `amount_cents` | All in v1 format |
| S1 — Expanded | Both old and new columns; new nullable | Possibly un-backfilled |
| S2 — Migrating | Both old/new columns still present | Part v1, part v2; old writers may still exist |
| S3 — Fully migrated | Both old/new columns still present | All rows satisfy v2 invariants; new writers stable |
| S4 — Contracted | Legacy column removed | Only v2 format remains |

Applications also have capability levels:

- **A1:** knows only `amount_cents`.
- **A2:** knows how to read both; follows a compatible write policy.
- **A3:** uses only the new columns; no longer depends on the legacy column.

A simplified matrix:

| Pair | Operable? | Condition |
| --- | --- | --- |
| A1 + S0 | Yes | Initial state |
| A1 + S1/S2/S3 | Conditionally | Old column remains and new writes keep old column semantically accurate |
| A1 + S4 | No | Old queries reference a dropped column |
| A2 + S0 | Usually no | New mappings/queries reference columns that do not yet exist |
| A2 + S1/S2/S3 | Yes | Dual-read and writer compatibility designed properly |
| A2 + S4 | Usually no | Binary still maps/references the old column |
| A3 + S1/S2 | Not necessarily | v1-only rows may still exist |
| A3 + S3/S4 | Yes | Data and constraints satisfy v2 format |

**Important:** A2 does not "magically run on S0" just because Java has `if (newAmount != null)`. If SQL `SELECT`s a nonexistent `amount_decimal` column, JDBC throws an error before Java ever reaches the fallback branch.

## 4. Backward Compatibility and Forward Compatibility

Two concepts easily swapped around.

### Backward-Compatible Reader

A **new** application can read data written by an **old** application.

For example, A2 reads a v1 row with `amount_cents=1299`.

### Forward-Compatible Reader

An **older** application can read data written in a **newer** format that coexists during rollout.

For example, A1 reading only `amount_cents` still needs to see USD 12.99 accurately when A2 writes the new columns.

The hard part: A1 code knows nothing about `currency_code` or higher decimal scales; you cannot expect it to understand EUR or JPY merely because the database has new columns.

Hence you must usually **restrict which values/formats new writers are allowed to emit** while A1 remains active.

### Compatibility Is a Property of a Reader–Data Pair

There is no absolute "backward compatible" stamp for an entire system. Specify:

- Which reader version?
- Which schema?
- Which row/payload format?
- Which writers?
- Which features are permitted?
- Which direction of read, write, or rollback?

A system can be backward-compatible with old rows yet forward-incompatible once new writers begin emitting non-USD currencies.

## 5. Expand → Migrate → Contract

The standard safe deployment pattern is **expand–migrate–contract** (also called expand-and-contract).

```mermaid
flowchart TD
    A["S0 / A1: legacy column"] --> B["EXPAND: add nullable new columns"]
    B --> C["Deploy A2: read old/new; write per compatible policy"]
    C --> D["MIGRATE: backfill, sync writers, and verify"]
    D --> E["Switch read priority / A3: prefer new format"]
    E --> F["CONTRACT: remove legacy code/column after rollback window"]
```

Milestones:

1. **Expand database:** add soft columns/tables/constraints while A1 code still runs.
2. **Deploy compatible reader:** A2 understands v1 and v2 rows.
3. **Stabilize writer policy:** prevent old and new columns from diverging semantically.
4. **Backfill data:** convert legacy rows in batches, idempotently.
5. **Verify:** zero out-of-bounds legacy rows remain; metrics look clean.
6. **Switch to canonical v2:** reads/writes rely on the new format.
7. **Contract:** drop legacy branches and legacy columns once no A1/A2 relies on them.

**Never bundle everything into one release** if using rolling deployments or if multiple DB client groups upgrade separately.

## 6. Expand Must Precede Code Referencing New Columns

Suppose A2 maps:

```java
@Column(name = "amount_decimal")
private BigDecimal amountDecimal;
```

Even if Java contains:

```java
if (amountDecimal != null) {
    return amountDecimal;
}
return legacyAmount();
```

Hibernate may emit SQL:

```sql
SELECT
    id,
    amount_cents,
    amount_decimal,
    currency_code,
    amount_format_version
FROM purchase_orders
WHERE id = ?;
```

On S0, the new columns do not exist yet, so the query fails.

**Conclusion:** Java fallback solves **multiple data versions within an already-expanded schema**; it does not solve **a schema missing mapped columns**.

### Hibernate Schema Validation Also Has Limits

`hibernate.hbm2ddl.auto=validate` can catch mapping-to-schema mismatches, yet it does not confirm all rows are properly backfilled or that all legacy writers have stopped.

In production, schema migrations should be controlled by tools like Flyway/Liquibase and release workflows. Never use `hbm2ddl.auto=update` as a substitute for a deployment plan, data backfill, and verified rollback.

## 7. A Stable Domain `Money` Model

Separating **storage format** from **business meaning** makes compatible reading much cleaner.

```java
package com.example.orders.domain;

import java.math.BigDecimal;
import java.util.Objects;

public record Money(
    BigDecimal amount,
    String currencyCode
) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currencyCode, "currencyCode");

        if (currencyCode.length() != 3) {
            throw new IllegalArgumentException(
                "Currency code must be 3 characters"
            );
        }
    }
}
```

Here `Money` is a domain value object, not a JPA entity.

Storage v1: `1299 cents`.

Storage v2: `12.99` + `USD`.

Both normalize to:

```java
new Money(
    new BigDecimal("12.99"),
    "USD"
);
```

### Do Not Guess Legacy Data Meaning

In this example, the old column is **known by contract to be USD cents**. If the legacy column actually holds unclear units or mixed currencies, you cannot arbitrarily assign `"USD"` to every row.

Before writing a converter, confirm the **v1 data contract**: scale, sign, units, timezone, code types, and sentinel values.

## 8. Converting Cents to `BigDecimal` Accurately

When legacy holds `Long amountCents`:

```java
static Money fromLegacyCents(long cents) {
    return new Money(
        BigDecimal.valueOf(cents, 2),
        "USD"
    );
}
```

`BigDecimal.valueOf(cents, 2)` creates a decimal with unscaled value `cents` and scale 2:

```text
1299 -> 12.99
0    -> 0.00
-150 -> -1.50
```

Never use:

```java
new BigDecimal((double) cents / 100);
```

for monetary values, as converting through floating-point introduces representation errors.

### Reverse Conversion to Maintain A1 Compatibility

If v2 must still write the old column:

```java
static long toLegacyCents(Money value) {
    if (!"USD".equals(value.currencyCode())) {
        throw new IllegalArgumentException(
            "Legacy amount_cents only represents USD"
        );
    }

    return value.amount()
        .movePointRight(2)
        .longValueExact();
}
```

`longValueExact()` catches values that cannot be represented exactly, such as `12.345` USD or values overflowing `Long`.

**Do not silently round** unless the business defines a rounding policy. A new value unrepresentable in the old schema signals that **writers have stepped beyond forward compatibility**.

## 9. Dual-Read on the Entity: Two Columns and One Read Rule

An A2 entity can map both old and new representations:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "amount_cents")
    private Long amountCentsLegacy;

    @Column(name = "amount_decimal", precision = 19, scale = 2)
    private BigDecimal amountDecimal;

    @Column(name = "currency_code", length = 3)
    private String currencyCode;

    @Column(name = "amount_format_version")
    private Integer amountFormatVersion;

    @Version
    private long rowVersion;

    protected PurchaseOrder() {}

    public Money readAmount() {
        if (Integer.valueOf(2).equals(amountFormatVersion)) {
            if (amountDecimal == null || currencyCode == null) {
                throw new IllegalStateException(
                    "Row v2 missing amount/currency data"
                );
            }

            return new Money(amountDecimal, currencyCode);
        }

        if (amountFormatVersion == null ||
                Integer.valueOf(1).equals(amountFormatVersion)) {
            if (amountCentsLegacy == null) {
                throw new IllegalStateException(
                    "Legacy row missing amount_cents"
                );
            }

            return new Money(
                BigDecimal.valueOf(amountCentsLegacy, 2),
                "USD"
            );
        }

        throw new IllegalStateException(
            "Unsupported amount format version: " +
            amountFormatVersion
        );
    }
}
```

Here:

- `null` version is treated as a legacy row marker **only if the migration contract specifies so**.
- `version=2` means the new columns are authoritative.
- If a v2 row lacks required columns, code throws rather than silently falling back to the old price.
- Unknown versions raise a controlled error instead of guessing v1.
- `@Version` `rowVersion` is for optimistic locking, independent of `amountFormatVersion`.

### Why Use Nullable Fields During Transition?

In S1/S2, the new column is absent on some rows. Using a Java primitive `long` for a nullable column loses the distinction between **missing data** and **`0`**. Use `Long`/`Integer` when null denotes migration state.

## 10. A Read Getter Does Not Equal a Write Policy

The `readAmount()` method solves one problem: **which data to select when reading**.

It **does not automatically resolve** how A1 and A2 write concurrently.

Separate the policies:

- **Read policy:** for this row version, which source is authoritative?
- **Write policy:** which columns must writers populate?
- **Migration policy:** how does the job convert old columns into new columns?
- **Conflict policy:** if both columns hold different values, fail, auto-repair, or follow version?
- **Rollback policy:** if reverting to A1, does the legacy column still reflect the latest record?

Without defining these, a fallback getter may return right results at first yet silently return stale numbers after another writer updates the row.

## 11. Dual-Write While Old Applications Still Need to Read

While A1 remains active, A2 usually must keep the legacy column semantically valid.

```java
public void changeAmount(Money money) {
    long cents = toLegacyCents(money);

    this.amountCentsLegacy = cents;
    this.amountDecimal = money.amount();
    this.currencyCode = money.currencyCode();
    this.amountFormatVersion = 2;
}
```

This illustrates **dual-write intent within the same entity/transaction**, not a universal strategy for every migration.

Key conditions:

- Currency must stay within what v1 can represent, e.g., USD.
- Scale 2 must be valid per business rules.
- Both representations must be written atomically in one transaction.
- Concurrent updates must be controlled.
- If old writers still write only the legacy column, a bidirectional or authoritative sync mechanism is needed.

### Key Hazard: A1 Updates the Old Column After A2 Wrote v2

Suppose:

```text
T1: A2 saves amount_cents=1200, amount_decimal=12.00, version=2
T2: A1 updates amount_cents=1500, unaware of amount_decimal
T3: A2 reads version=2 and takes amount_decimal=12.00
```

A2 returns **12.00**, even though A1 intended **15.00**.

**This is a stale dual-read bug.** Both columns being non-null does not guarantee they are in sync.

You must decide: while A1 remains a writer, **which column is authoritative** and who keeps the other column updated.

## 12. Strategies When Multiple Writer Generations Coexist

### Strategy A: Old Column Remains Source of Truth

While A1 still writes, A2 reads amounts from `amount_cents`; new columns are shadow/backfill only.

Pros:

- Impossible for A1 to update old and have A2 prefer stale new data.
- Rolling back A2 → A1 is easier while all values remain representable in v1.

Cons:

- Cannot leverage new currencies/scales yet.
- New columns must be synced before full cutover.
- All A2 changes remain bound by v1 constraints.

### Strategy B: Trigger/Database Synchronization

Design triggers syncing old → new when A1 writes, and optionally new → old when A2 writes.

Pros: can cover legacy writers without modifying A1.

Risks:

- Bidirectional triggers easily cause loops, complex update ordering, and hard debugging.
- Currency/rounding logic may be unrepresentable in the old column.
- Bulk backfill, replication, and transaction latency must be measured.
- Each DBMS has distinct trigger semantics.

Establish **one clear precedence direction** rather than naive bidirectional sync triggers.

### Strategy C: Eliminate All Old Writers Before Treating v2 as Canonical

1. Expand schema.
2. Deploy A2 reading legacy while writing old format or dual-writing per authoritative source.
3. Wait for A1 to drain from traffic and worker queues.
4. Backfill and reconcile.
5. Switch A2/A3 to treat v2 as canonical.
6. After the rollback window, drop the old column.

This strategy is easiest to reason about when deployment processes allow it.

### Strategy D: CDC/Outbox

Change data capture or outbox patterns can keep two representations synchronized via event streams, yet require handling ordering, retries, idempotency, and lag. Avoid when business reads require immediate consistency if the async pipeline lacks suitable guarantees.

## 13. Precedence Rules Must Be a Contract, Not Luck

An anti-pattern:

```java
public Money amount() {
    if (amountDecimal != null) {
        return new Money(amountDecimal, currencyCode);
    }

    return fromLegacyCents(amountCentsLegacy);
}
```

It works in some cases, yet suffers issues:

- `amountDecimal` may be stale after an A1 update.
- `currencyCode` may be `NULL` even when amount is non-null.
- A new valid `0` value may exist.
- New formats may change scale/units.
- A buggy new writer might mark v2 with missing fields.

Better precedence:

```text
If row is explicitly v2 and satisfies v2 invariants:
    read v2 columns
If row is explicitly v1:
    convert from legacy column per v1 contract
If row declares an unsupported version:
    detect and handle as data/version error
If two sources conflict:
    apply defined reconciliation policy
```

**Presence checks** (`newColumn != null`) should only serve as version detectors when migrations and write policies guarantee that condition always equates to "row was accurately migrated".

## 14. `NULL`, Zero, and Missing Values

In migrations, `NULL` is often overloaded with too many meanings:

- Not yet backfilled.
- Amount unknown.
- Business value genuinely not applicable.
- Buggy writer omitted it.
- Soft-deleted row.
- Unsupported format/version.

If a column can both legitimately be `NULL` and use `NULL` to mean "unmigrated", readers cannot distinguish the two.

Example:

```text
amount_decimal = NULL
```

could mean:

1. Unmigrated v1 row.
2. v2 row with no value (if domain permits).
3. Broken v2 row missing required data.

Possible solutions:

- `amount_format_version`.
- Separate `migration_status`.
- A clear type tag with explicit semantics.
- Version-conditional `CHECK` constraints.
- Disallowing business `NULL` when truly invalid.

### Zero Is Not Missing

`BigDecimal.ZERO`, `0L`, and `false` are valid values. Never write:

```java
if (amount == 0) {
    // Unmigrated
}
```

if zero is a valid amount. Never use a sentinel like `-1` when negative values may also be valid.

## 15. `COALESCE`: Concise Yet Version-Blind

In SQL:

```sql
SELECT
    COALESCE(amount_decimal, amount_cents / 100.0) AS amount
FROM purchase_orders;
```

This reads the new column if non-NULL, otherwise legacy.

Pros:

- Concise to write.
- Usable in reports/DTO projections.
- Helpful when the new column becomes canonical immediately upon population and never goes stale.

Limits:

- Does not check currency.
- Does not check version.
- Does not detect two columns diverging.
- Does not distinguish legitimate `NULL` from un-backfilled `NULL`.
- May cause wrong integer/decimal division depending on SQL types and dialect.
- Can hinder index usage in predicates/filters.

**`COALESCE` is not a migration protocol.** It merely picks the first non-NULL expression.

### Prefer Versioned `CASE` When Appropriate

```sql
SELECT
    CASE
        WHEN amount_format_version = 2
            THEN amount_decimal
        WHEN amount_format_version IS NULL
          OR amount_format_version = 1
            THEN CAST(amount_cents AS DECIMAL(19,2)) / 100
        ELSE NULL
    END AS readable_amount
FROM purchase_orders;
```

This SQL still requires checking v2 rows missing `amount` and handling unknown versions in the application. A `CASE` returning `NULL` for unknown versions can mask errors unless callers separate it from legitimate business `NULL`s.

For monetary data, verify `DECIMAL` types, division, overflow/rounding, and scale on the actual DBMS.

## 16. Distinguishing Schema Compatibility from Data Compatibility

Some teams say "our reader is v1/v2 compatible" after checking only row formats, forgetting that schema v1 lacks v2 columns.

### Data Compatibility

On schema S1 where both columns exist:

```java
if (version == 2) { readNew(); }
else { readLegacy(); }
```

can work.

### Schema Compatibility

On schema S0 lacking `amount_decimal`:

```sql
SELECT amount_decimal FROM purchase_orders;
```

fails before data mapping even begins.

If a single binary truly must run against both S0 and S1, a different architecture is needed, such as:

- Deploying only after S1 exists on every target DB/tenant.
- Having two query/repository implementations chosen by schema capability at startup or routing time.
- Using compatibility views created uniformly before rollout.
- Avoiding mapping new entities onto columns absent on old schemas.
- Partitioning rollout explicitly by tenant/schema version.

Never use `try/catch(SQLException)` around every query as a primary strategy to "guess the schema": it adds round trips, produces murky behavior, and easily masks permission or other migration errors.

## 17. Static Hibernate Mapping: A Practical Constraint

Hibernate builds mapping metadata when initializing `SessionFactory`. An entity with:

```java
@Column(name = "amount_decimal")
private BigDecimal amountDecimal;
```

binds to that column for that persistence unit's mapping. It does not dynamically change column names per row.

With multi-tenancy where tenants sit on different schema versions, a single `SessionFactory` sharing one mapping may fail for un-expanded tenants.

This is why you should:

- Expand the schema across all served tenants before deploying A2; or
- Use dedicated routing/schema-version selection with compatible queries/mappings per group; or
- Run separate application versions for tenant cohorts during transition.

**Both row-level versions and mapping-level schemas must be managed.** A row-level `amount_format_version` cannot rescue a `SELECT` referencing a nonexistent column.

## 18. Compatible Reading via JPQL/HQL Projections

When the application only needs to display a list, materializing full entities may be unnecessary. In schemas S1/S2, use a projection to fetch raw fields and normalize in the service layer.

Temporary read DTO:

```java
package com.example.orders.query;

import java.math.BigDecimal;

public record PriceReadRow(
    Long id,
    Integer formatVersion,
    Long legacyCents,
    BigDecimal decimalAmount,
    String currencyCode
) {}
```

Query:

```java
List<PriceReadRow> rows = em.createQuery(
    """
    select new com.example.orders.query.PriceReadRow(
        o.id,
        o.amountFormatVersion,
        o.amountCentsLegacy,
        o.amountDecimal,
        o.currencyCode
    )
    from PurchaseOrder o
    where o.status = :status
    order by o.id
    """,
    PriceReadRow.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

Then:

```java
public Money normalize(PriceReadRow row) {
    if (Integer.valueOf(2).equals(row.formatVersion())) {
        if (row.decimalAmount() == null
                || row.currencyCode() == null) {
            throw new IllegalStateException(
                "Invalid v2 row " + row.id()
            );
        }

        return new Money(
            row.decimalAmount(),
            row.currencyCode()
        );
    }

    if (row.formatVersion() == null
            || Integer.valueOf(1).equals(row.formatVersion())) {
        if (row.legacyCents() == null) {
            throw new IllegalStateException(
                "Invalid v1 row " + row.id()
            );
        }

        return fromLegacyCents(row.legacyCents());
    }

    throw new IllegalArgumentException(
        "Unsupported data version: " + row.formatVersion()
    );
}
```

Pros:

- Reader policy sits in a single unit-testable function.
- Resulting DTOs hold no lazy proxies.
- SQL fetches only the fields needed to normalize.
- Policy changes happen in one dedicated class.

Cons: the query still references all S1/S2 columns so it cannot run on S0; pagination is needed for large datasets.

## 19. Do Not Scatter Version Parsing Across Every Controller

An anti-pattern:

```java
@GetMapping("/{id}")
public OrderResponse get(@PathVariable Long id) {
    PurchaseOrder o = repo.findById(id).orElseThrow();

    BigDecimal amount = o.getAmountDecimal() != null
        ? o.getAmountDecimal()
        : BigDecimal.valueOf(o.getAmountCentsLegacy(), 2);

    return new OrderResponse(...);
}
```

If 15 endpoints duplicate similar logic, you end up with 15 format interpretations and 15 places to clean up post-migration.

Extract a **compatibility reader** or domain normalization layer:

```text
Controller
   -> Application query service
      -> Repository (row/entity/raw projection)
      -> VersionedAmountReader
      -> Normalized DTO / domain Money
   -> Response DTO
```

The controller layer only receives stabilized business values.

## 20. When to Use `AttributeConverter`?

JPA provides:

```java
@Converter
public class MoneyConverter
        implements AttributeConverter<Money, String> {
    // ...
}
```

`AttributeConverter` fits well when **a single database column** stores multiple historical representations, e.g.:

```text
v1: "1299"                  (USD cents)
v2: "v2|USD|12.99"          (tag|currency|decimal)
```

It converts between the Java domain value and the JDBC type.

### What `AttributeConverter` Cannot Do on Its Own

A standard `AttributeConverter<X,Y>` receives **one column value** of type `Y`. It does not know the row ID, adjacent column values, or the database schema version.

Thus a converter on `amount_decimal` cannot automatically read `amount_cents` when v2 is `NULL`. Converting **across two columns** usually needs entity getters, projection/service mappings, or stronger Hibernate-specific custom mappings/converters.

## 21. Example Converter Reading Multiple Formats in One Column

Suppose column `amount_value VARCHAR(...)` used to store integer cents, while the new format stores a tagged string.

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;
import java.math.BigDecimal;

@Converter
public class MoneyTextConverter
        implements AttributeConverter<Money, String> {

    @Override
    public Money convertToEntityAttribute(String raw) {
        if (raw == null) {
            return null; // Only when null is domain-valid.
        }

        if (raw.startsWith("v2|")) {
            String[] parts = raw.split("\\|", 3);

            if (parts.length != 3) {
                throw new IllegalArgumentException(
                    "Invalid v2 money format"
                );
            }

            return new Money(
                new BigDecimal(parts[2]),
                parts[1]
            );
        }

        long cents = Long.parseLong(raw);
        return new Money(
            BigDecimal.valueOf(cents, 2),
            "USD"
        );
    }

    @Override
    public String convertToDatabaseColumn(Money value) {
        if (value == null) {
            return null;
        }

        return "v2|" + value.currencyCode()
            + "|" + value.amount().toPlainString();
    }
}
```

Mapping:

```java
@Convert(converter = MoneyTextConverter.class)
@Column(name = "amount_value")
private Money amount;
```

This code **reads both v1 and v2**, yet always writes v2. That is a **writer policy** that must be enabled at the right time.

If A1 still runs and understands only integer strings, rows written by A2 as `"v2|USD|12.99"` will break A1. A2's read compatibility does not automatically give A1 forward compatibility.

### Do Not "Fall Back" Every Parse Error to v1

Code like:

```java
try {
    return parseV2(raw);
} catch (Exception ignored) {
    return parseV1(raw);
}
```

is very dangerous. A corrupted v2 payload can be misinterpreted as v1 or mask bad data.

Detect the format explicitly (prefix/version) and validate strictly with its corresponding parser.

## 22. Multi-Version JSON

Versioned data can reside inside JSON/JSONB, not just relational columns.

Example v1:

```json
{
  "priceCents": 1299
}
```

Example v2:

```json
{
  "version": 2,
  "money": {
    "amount": "12.99",
    "currency": "USD"
  }
}
```

A reader can normalize both to `Money`.

### Versioned Java Decoder

Conceptual example with Jackson `JsonNode`:

```java
public Money decode(JsonNode node) {
    JsonNode versionNode = node.get("version");

    if (versionNode == null || versionNode.isNull()) {
        JsonNode centsNode = node.get("priceCents");

        if (centsNode == null || !centsNode.canConvertToLong()) {
            throw new IllegalArgumentException(
                "Invalid legacy priceCents"
            );
        }

        return fromLegacyCents(centsNode.longValue());
    }

    int version = versionNode.intValue();

    if (version == 2) {
        JsonNode money = node.get("money");

        if (money == null || !money.isObject()
                || !money.hasNonNull("amount")
                || !money.hasNonNull("currency")) {
            throw new IllegalArgumentException(
                "Invalid v2 money payload"
            );
        }

        return new Money(
            new BigDecimal(money.get("amount").asText()),
            money.get("currency").asText()
        );
    }

    throw new UnsupportedOperationException(
        "Unsupported payload version: " + version
    );
}
```

This example highlights the core idea. Production parsers must thoroughly validate types/versions, lengths, currency codes, decimal precision, scale, negative values, JSON sizes, and untrusted inputs.

### Why Should v2 `amount` Be a String in This Example?

JSON numbers may be pushed through binary floating-point by parsers or clients. When money needs exact decimals, representing `"12.99"` and parsing into `BigDecimal` avoids unintended `double` conversion.

Systems can still use JSON numbers if all parties agree on exact decimal parsers; what matters is **the contract**, not forcing every API to encode money as strings.

## 23. Hibernate JSON Mapping Does Not Handle Versioning for You

Hibernate 6 supports JSON mapping per dialect and appropriate type mechanisms, e.g.:

```java
@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "details_json")
private OrderDetails details;
```

Imports such as `org.hibernate.annotations.JdbcTypeCode` and `org.hibernate.type.SqlTypes` are Hibernate-specific.

JSON mapping does not automatically know how `OrderDetails` v1/v2 differ. Jackson/custom deserializers, converters, or application decoders must still interpret versioned payloads.

Defining a Java class that knows only v2 and hitting a v1 JSON payload missing fields can lead to:

- Parsing failure.
- Objects produced with null/default fields.
- Data loss on write-back.
- Incorrect v2 re-serialization.

Thus you need explicit per-version parsers and read–write round-trip tests.

## 24. Unknown Fields and Unknown Versions

A compatible reader typically applies two different policies:

### Unknown Field

For example, a v2 payload adds `"displayHint"` that an older parser does not need. If this field does not alter semantics, ignoring it may be allowed by contract.

### Unknown Major Version

For example, a v3 payload changes `amount` from USD decimal to a currency-conversion expression or different unit. A v2 reader **should not guess** that v3 can be processed like v2.

Options:

- Controlled rejection, recording metrics and routing the record to an error queue.
- Preserving the raw payload to be processed by a newer reader version.
- Accepting unknown versions only when an explicit forward-compatibility contract exists.
- Never losing original data on parse failure.

**A tolerant reader does not mean silent semantic corruption.**

## 25. Enums Evolving Over Time

This is a frequently overlooked form of "multi-version data".

V1:

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

V2 renames `NEW` to `DRAFT`. If the DB still contains `"NEW"` and the entity uses:

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

a V2 enum lacking `NEW` can fail to read old rows.

### Option 1: Keep an Alias in the Enum Temporarily

Keep both `NEW` and `DRAFT` during transition, normalizing in the domain/query layer.

Con: both constants can leak across business logic.

### Option 2: Converter with Explicit Aliases

```java
@Converter
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public OrderStatus convertToEntityAttribute(String db) {
        if (db == null) {
            return null;
        }

        return switch (db) {
            case "NEW", "DRAFT" -> OrderStatus.DRAFT;
            case "PAID" -> OrderStatus.PAID;
            case "CANCELLED" -> OrderStatus.CANCELLED;
            default -> throw new IllegalArgumentException(
                "Unknown status: " + db
            );
        };
    }

    @Override
    public String convertToDatabaseColumn(OrderStatus value) {
        return value == null ? null : value.name();
    }
}
```

When using a converter, do not combine `@Convert` and `@Enumerated` on the same attribute as two incompatible mechanisms. Choose one clear mapping.

### Ordinal Enums Are Hazardous During Migrations

`@Enumerated(EnumType.ORDINAL)` stores constant positions. Inserting or reordering enum constants can cause old data to map to different states **without raising an error**. For long-lived data, stable explicit string/code mappings are usually much safer than ordinals.

## 26. Changing Timestamp, Timezone, and Boolean Types

Versioning pitfalls are not limited to `Money`.

| Conversion | v1 Data | v2 Data | Mandatory Questions |
| --- | --- | --- | --- |
| Time | Epoch milliseconds | ISO-8601 UTC | Same timezone and precision? |
| Date | `yyyy-MM-dd` | Timestamp with timezone | Business calendar date or exact instant? |
| Boolean | `0/1`, `Y/N` | SQL `BOOLEAN` | What does `NULL` mean? |
| Identifier | Numeric ID | UUID string | Bidirectional mapping and collision policy? |
| Enum | `NEW` | `DRAFT` | Does alias share identical business meaning? |
| Address | Combined text | Structured columns | Is reverse parsing lossy? |
| Money | Cents `Long` | Decimal + currency | What are scale/currency/rounding? |
| Phone | Free text | E.164 | Do old numbers include country codes? |

Never force **lossy** conversions into automatic functions without a way to mark `"unknown/unresolved"`.

### Seconds vs. Milliseconds Timestamps

A v1 field stores `1700000000` in seconds, while v2 uses milliseconds. Without a version tag, some parsers guess by digit count. That heuristic fails on older dates or boundary values.

It is best to record explicit format versions or normalize data before enabling canonical v2.

## 27. Column Renames: A Deceptively Simple Migration

For example, from `customer_name` to `display_name`.

**Wrong during rolling deployment:**

```sql
ALTER TABLE customers
RENAME COLUMN customer_name TO display_name;
```

if A1 still `SELECT`s `customer_name`, it breaks immediately after the migration.

**Safe approach:**

1. Add nullable `display_name`.
2. Deploy A2 understanding both.
3. Have a synchronized write policy.
4. Backfill `display_name`.
5. Switch readers to `display_name`.
6. Drop `customer_name` only once neither A1 nor A2 needs it.

If the DBMS supports compatibility views or SQL-level aliases, that is another option, though view updatability and transaction semantics must be understood.

## 28. Splitting One Table into Two Tables

Suppose v1:

```text
orders
  id, customer_name, customer_email, total_amount
```

V2:

```text
orders
  id, customer_id, total_amount

customers
  id, name, email
```

During transition, you may encounter:

- Orders lacking `customer_id`.
- `customers` rows populated for only a portion of orders.
- A1 still updating `customer_name` inline.
- A2 reading the `Customer` association.

### Dual-Read Must Avoid Dropping Rows

If A2 writes:

```hql
select o
from PurchaseOrder o
join o.customer c
```

orders without `customer_id` disappear due to the `INNER JOIN`.

You may need `LEFT JOIN` and fallback from legacy columns once the schema is expanded:

```sql
SELECT
    o.id,
    CASE
      WHEN o.customer_id IS NOT NULL THEN c.name
      ELSE o.customer_name
    END AS customer_name
FROM orders o
LEFT JOIN customers c ON c.id = o.customer_id;
```

This also requires a conflict policy: if A1 updates `customer_name` after `customer_id` was assigned, which name wins?

**Splitting tables is a relationship and ownership migration**, not just moving columns.

## 29. Changing Cardinality and Hibernate Associations

Suppose v1 stored one shipping address directly on `Order`; v2 supports multiple shipping contacts/addresses.

An entity mapping:

```java
@OneToMany(mappedBy = "order")
private List<ShippingAddress> addresses;
```

does not automatically know about old addresses in `legacy_shipping_address`.

Reader A2 can:

1. Query v2 addresses from the new table when a migrated marker is set.
2. For v1 rows, convert the legacy address into a normalized address DTO.
3. Avoid returning fake managed entities with no backing row in the addresses table.
4. Separate read-model DTOs from entity associations if unmigrated data must be displayed.

A conversion helper can build `ShippingAddressDto` without needing to create `ShippingAddress` entities. Avoid calling `entityManager.persist` just to "read" legacy addresses.

## 30. `@Formula` Can Create Read Expressions, Yet Has Limits

Hibernate `@Formula` allows a read-only property computed from an SQL expression:

```java
@Formula(
    "coalesce(amount_decimal, amount_cents / 100.0)"
)
private BigDecimal readableAmount;
```

It can simplify read models on an already-expanded schema.

However:

- It is Hibernate-specific.
- Expressions depend on SQL dialect/data types.
- Still references **both columns**: fails on S0 if the new column does not exist yet.
- Does not handle currency or version automatically.
- Does not define writer policies.
- Can affect indexes/query plans.
- DDL/schema changes still require migrations.

**`@Formula` is not a magic cross-schema compatibility tool.**

## 31. `@ColumnTransformer` Does Not Manage Version Migrations Either

`@ColumnTransformer` specifies SQL read/write transformations for a property:

```java
@ColumnTransformer(
    read = "amount_cents / 100.0",
    write = "? * 100"
)
private BigDecimal amount;
```

The idea fits a fixed database representation with a deterministic transformation. When migrating between two different columns/formats, it does not replace source selection, writer synchronization, and data backfills.

Furthermore, SQL transformations can differ by dialect and may not preserve exact scale/rounding. When multi-version semantics are required, use explicit mappings/read models instead of cramming policies into one annotation.

## 32. Do Not Confuse Lazy-Loading with Compatible Reading

An entity with an uninitialized lazy association and an entity holding legacy data are two separate issues.

- **Lazy loading:** data has not been fetched into the Persistence Context per fetch plan.
- **Versioned data:** data is loaded, yet its format/columns belong to an earlier version.

`Hibernate.initialize(...)` does not turn cents into decimal. `JOIN FETCH` does not fix legacy rows having nulls in v2 columns. And dual-read does not fix N+1 queries.

If a DTO aggregates versioned data from associations:

1. Fetch the right dataset within a transaction.
2. Normalize each row by version.
3. Return materialized DTOs.
4. Measure `SELECT` counts and compatibility/backfill costs.

## 33. Designing Idempotent Backfills

Once compatible readers and stable writer policies are in place, a migration job converts old rows to v2.

Illustrative SQL:

```sql
UPDATE purchase_orders
SET
    amount_decimal = CAST(amount_cents AS DECIMAL(19, 2)) / 100,
    currency_code = 'USD',
    amount_format_version = 2
WHERE amount_format_version IS NULL
   OR amount_format_version = 1;
```

This is only a **single-`UPDATE` illustration**, not a recommendation for huge production tables. Before using, verify:

- Decimal precision/scale and division semantics.
- Old writers cannot alter the legacy column after a row is marked v2 without sync.
- Reruns do not overwrite valid v2 values.
- Null/unknown values needing special handling are preserved.
- Lock impact and transaction log size.

### Idempotency

An idempotent job can re-run without transforming an already-migrated row into a different value or overwriting newer updates.

Version-state predicates and transactional updates form the base, yet **are insufficient** if concurrent writers can modify source data after the job reads it.

## 34. Batched Backfills Instead of One Giant Transaction

With millions of rows, a single `UPDATE` can hold locks for a long time, produce massive WAL/redo, and stall the system.

Batched loop:

```text
repeat:
    fetch a batch of legacy IDs via keyset
    lock/claim batch per DBMS strategy
    convert within a short transaction
    record metrics and checkpoint
until no eligible rows remain to convert
```

Pseudo-SQL:

```sql
SELECT id
FROM purchase_orders
WHERE amount_format_version IS NULL
   OR amount_format_version = 1
ORDER BY id
FETCH FIRST 500 ROWS ONLY;
```

`FETCH FIRST` support varies by dialect. Then `UPDATE` those exact batch IDs, commit, and continue.

### Why Checkpoints Matter

If the job crashes after batch 20, it can resume from a stable state instead of starting over or re-processing carelessly. Checkpoints must reflect committed transactions, not rows merely read into the JVM.

### Do Not Change 500 Rows to 500,000 Just to "Run Faster"

Batch size should be tuned against lock times, replication lag, transaction logs, DB load, connection pools, and SLAs. The goal is letting the migration coexist peacefully with normal traffic.

## 35. Race Conditions Between Backfill and Writers

Scenario:

```text
T1: Backfill reads amount_cents = 1200.
T2: Writer A1 updates amount_cents = 1500.
T3: Backfill writes amount_decimal = 12.00, version=2.
```

Without proper locking/synchronization, the v2 row fails to reflect the latest write.

Management approaches:

- Backfill only after retiring A1 writers.
- Use row locks/transaction isolation/optimistic predicates to prevent interleaved writes.
- Use clear unidirectional sync triggers.
- Use CDC with ordering, replay, and reconciliation before cutover.
- Run multiple backfill passes, then reconcile/mark batches only when invariants hold.
- Design meaningful versions/canonical timestamps and conflict handling.

**Never "solve" races by "taking whichever column is non-NULL".** A stale value is still non-NULL.

## 36. Optimistic Locking and Migrations

In the entity:

```java
@Version
private long rowVersion;
```

Hibernate can emit `UPDATE`s with version predicates to prevent lost updates:

```sql
UPDATE purchase_orders
SET amount_decimal = ?, row_version = ?
WHERE id = ? AND row_version = ?;
```

However, a raw SQL backfill:

```sql
UPDATE purchase_orders SET amount_decimal = ? WHERE id = ?;
```

does not automatically follow `@Version`.

If database migrations or native SQL jobs touch the same rows as Hibernate writers, design:

- Updating the version column appropriately if semantics require.
- Using `WHERE` predicates or locks to avoid overwriting changed data.
- Knowing when Hibernate managed entities become stale.
- Avoiding migration jobs silently mutating rows while other `Session`s believe entities are unchanged.

**`@Version` does not automatically protect against non-ORM SQL writers** that ignore the optimistic locking protocol.

## 37. Migration Constraints Must Follow Order

Do not add `NOT NULL` to `amount_decimal` during expand while existing rows are still `NULL`.

A usually sound order:

1. Add new **nullable** columns.
2. Deploy compatible reader/write policies.
3. Backfill.
4. Validate un-migrated row count equals `0` within scope.
5. Ensure all active writers populate the right columns.
6. Add `CHECK`/`NOT NULL`/foreign key constraints when DBMS and traffic permit.
7. Drop the old column only after cutover/rollback windows.

### Version-Conditional `CHECK` Constraints

Conceptual example:

```sql
CHECK (
  amount_format_version <> 2
  OR (
    amount_decimal IS NOT NULL
    AND currency_code IS NOT NULL
  )
)
```

Handle SQL three-valued `NULL` logic carefully: a `CHECK` evaluating to `UNKNOWN` may be treated as satisfied by the DBMS, so real constraints must account for `NULL`/legacy cases explicitly and may pair with `NOT NULL` on version.

Techniques like PostgreSQL `NOT VALID` / `VALIDATE CONSTRAINT` help roll out constraints on large tables, though they are DB-specific and not portable across all DBMSs.

## 38. When to Switch Read Source from Old to New?

Do not switch to new-preferred just because backfill is "almost done".

Reference cutover prerequisites:

- All A1 writers have stopped or are reliably synced.
- Legacy rows in cutover scope equal `0`.
- Old/new data discrepancy checks meet thresholds or are resolved.
- All relevant tenants/partitions meet schema and data invariants.
- New queries and APIs pass integration/contract tests.
- Legacy fallback metrics have stabilized.
- Rollback plan accounts for writer compatibility.
- Caches have been refreshed/evicted as needed.
- No lingering async jobs can write v1 format.

Only then enable the feature flag or deploy the new-only binary.

### Feature Flags Do Not Replace DDL

A `readNewAmount=true` flag can choose Java read policy once **both columns already exist**. It cannot materialize a nonexistent column in Hibernate SQL mappings.

## 39. Application Rollback Is a Writer Compatibility Problem

Suppose A3 wrote EUR 10.50 into the new columns, while A1 understands only USD cents.

Rolling back code A3 → A1 cannot preserve meaning if no compatible v1 representation exists.

Options:

- Keep multi-currency features disabled until the rollback window closes.
- Maintain the old column with valid values while new data remains v1-representable.
- Prohibit rolling back to A1 past an approved "point of no return".
- Establish roll-forward fix workflows instead of schema/data rollbacks for irreversible migrations.
- Keep backups and recovery plans if strictly mandated by business rules.

**Database migrations do not always have lossless inverses.** `"DROP COLUMN"` can be inverted by `"ADD COLUMN"`, yet lost column data does not return on its own.

## 40. Compatible Reading with Multi-Tenancy

In multi-tenant systems:

- Tenant A is on schema S2.
- Tenant B is still on S1.
- Tenant C has v2 data yet still has a v1 worker.
- Some tenants use separate databases/schemas.

If sharing a single static `SessionFactory` mapping, ensure served schemas contain every mapped column.

### Cohort Rollout

You may choose:

```text
Cohort 1: migrate schema -> deploy reader A2 -> backfill -> enable new
Cohort 2: migrate schema -> deploy reader A2 -> backfill -> enable new
Cohort 3: ...
```

Never route requests for an un-expanded tenant to a binary that knows only the new schema.

### Per-Tenant Format Version Differs from Per-Tenant Schema Version

A tenant having the new columns does not guarantee every row is migrated. Metrics and gates must track both conditions.

### Never Omit Tenant Predicates in Migrations/Jobs

Tenant-scoped backfills must filter by a trusted `tenant_id` from job context. Never run a global cross-tenant update unless policy, schema, and data explicitly permit it.

## 41. Pagination When Reading Multi-Version Data

A list of 1 million orders must never do:

```java
List<PurchaseOrder> all = repository.findAll();
return all.stream()
    .map(this::normalizeLegacy)
    .toList();
```

and paginate afterward. That loads far too many entities, invites N+1 queries, and bloats the Persistence Context.

### Use Projection + Pagination

```java
List<PriceReadRow> rows = em.createQuery(
    """
    select new com.example.orders.query.PriceReadRow(
        o.id, o.amountFormatVersion, o.amountCentsLegacy,
        o.amountDecimal, o.currencyCode
    )
    from PurchaseOrder o
    where o.status = :status
    order by o.id
    """,
    PriceReadRow.class
)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(0)
.setMaxResults(100)
.getResultList();
```

Map each row to a DTO/domain `Money` inside an appropriate transaction.

### Query Filters Must Target Normalized Values

If the UI filters `"amount >= 20.00"` while the query checks only `amount_decimal >= 20`, un-backfilled v1 rows with `amount_decimal=NULL` are dropped.

A temporary option is a versioned SQL expression:

```sql
WHERE
  CASE
    WHEN amount_format_version = 2
      THEN amount_decimal
    ELSE CAST(amount_cents AS DECIMAL(19,2)) / 100
  END >= 20.00
```

However, this may prevent using regular indexes on the amount column.

**Compatible reading must cover `WHERE`, `ORDER BY`, `GROUP BY`, and pagination**, not merely formatting display values after `SELECT`.

## 42. Dynamic Sorting Across Old and New Values

Suppose code reads both columns and normalizes in Java, yet SQL runs:

```sql
ORDER BY amount_decimal DESC
```

Legacy rows with `amount_decimal=NULL` sort into wrong positions, causing pagination to skip or duplicate items when users sort by actual price.

To sort by business price, queries must sort on a normalized expression such as a valid `CASE`, or ensure backfill completes before enabling sorting on the new field.

Never do:

```text
SQL paginates 20 rows by new column
  -> Java converts legacy cents
  -> Java re-sorts the 20 DTOs
```

thinking the full dataset is sorted properly. That only sorts 20 results **after the page was already picked in the wrong order**.

### Indexes and Performance

`CASE`/`COALESCE` in predicates/ordering can stop the optimizer from using indexes on base columns. For large tables, consider:

- Completing backfill before enabling new sort/filter features.
- Using computed/indexed expressions if supported by the DB.
- Using a materialized read-model table or canonical physical column.
- Monitoring query plans before/after migration.
- Temporarily restricting features during the transition window if needed to protect SLAs.

## 43. Aggregations and Reporting Across Two Versions

Revenue example:

```sql
SELECT
    SUM(
      CASE
        WHEN amount_format_version = 2
          THEN amount_decimal
        ELSE CAST(amount_cents AS DECIMAL(19, 2)) / 100
      END
    )
FROM purchase_orders
WHERE status = 'PAID';
```

This aggregates in SQL using a normalized expression.

However:

- If v2 rows contain EUR while v1 defaults to USD, **never `SUM` them together as one unit**.
- `GROUP BY currency` or convert using defined business exchange rates.
- If v2 rows lack values, `SUM` ignores `NULL`s and under-reports revenue silently.
- Add dedicated data-quality checks to catch invalid rows.

Likewise, conditional `COUNT`s must use normalized semantics rather than counting only backfilled rows.

### HQL and Criteria

On an expanded schema, HQL/Criteria can express `CASE`, `COALESCE`, and arithmetic. Do not paste PostgreSQL/MySQL-specific syntax into JPQL expecting portability. Verify the SQL Hibernate generates against the real dialect.

## 44. L1 Cache Making Backfill Results Look Unchanged

Hibernate's Persistence Context caches managed entities within a `Session`.

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class, orderId
);

// Another JDBC job backfills amount_decimal.

Money amount = order.readAmount();
```

If `order` was loaded before the job updated the row, the managed object retains stale state. Hibernate does not automatically listen to external JDBC `UPDATE`s outside the `Session`.

Establish a policy:

- Use `EntityManager.refresh(entity)` when an entity must be reloaded.
- Use `clear()` or a new `Session` after raw SQL/bulk updates per unit of work.
- Do not call `refresh` recklessly if the entity holds pending changes to preserve.
- End transactions and read in a fresh Persistence Context when testing true DB state.

### `flush` Differs from `refresh`

`flush` pushes ORM pending changes down to the database; it does not reload rows modified by an external job. `refresh` reloads state from the database according to transaction/cache semantics.

## 45. L2 and Query Caches During Backfill

Backfills often run via JDBC/native SQL/batch tools, which may **bypass ORM invalidation/lifecycle callbacks**.

If Hibernate L2 cache holds stale `PurchaseOrder` entries:

- Entity-ID lookups may serve stale state from L2.
- Query cache may hold stale results needing invalidation.
- A request reading v2 data may see un-updated versions/columns.

Depending on API/Hibernate version, evict entity regions, collection regions, or query regions after batches/cutover where appropriate:

```java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);

sf.getCache().evictEntityData(PurchaseOrder.class);
sf.getCache().evictQueryRegions();
```

These methods illustrate modern Hibernate cache management APIs; verify against your version. Evicting entire regions can trigger cache stampedes and spike DB load.

### Do Not Rely on TTL to Fix All Stale Reads

Long TTLs extend stale windows; short TTLs increase DB load. Explicitly design invalidation, transaction boundaries, and cache rollouts—especially when out-of-band jobs modify tables.

### Rollouts with L2/Query Cache Shared Between Two Binaries

When changing query shapes, entity mappings, or cache serialization, verify shared cache/region compatibility and consider changing namespaces or clearing regions. Never assume internal cached entries are binary-compatible across Hibernate versions.

## 46. Read Replicas and Replication Lag

If the app reads from a replica while backfill writes to the primary:

```text
Primary: row migrated to v2
Replica: row still v1 due to replication lag
```

Compatible readers should handle both during the replication lag window. However, `"100% migrated"` metrics queried on the primary do not guarantee replicas already see all new data.

Before enabling a new-only reader:

- Confirm replication lag is within thresholds.
- Gate rollout by replica/region.
- Do not remove fallback while any replica serves v1 data.
- Check consistent-read needs for high-accuracy workflows.

Read-after-write guarantees may require primary reads or session consistency, not just swapping a getter.

## 47. Tracking Legacy Read Counts to Monitor Progress

A compatibility reader should emit metrics with controlled cardinality:

```text
order_amount_read_total{format="v1"}
order_amount_read_total{format="v2"}
order_amount_read_invalid_total{reason="missing_v2_field"}
order_amount_read_invalid_total{reason="unknown_version"}
order_amount_mismatch_total
order_amount_backfill_rows_total
order_amount_backfill_retry_total
```

Never attach unbounded labels like `orderId`, email, or customer ID to metrics, as cardinality explodes and leaks data.

### Two Metrics to Separate

- **Database coverage:** how many rows are migrated?
- **Traffic coverage:** how many reads still hit the legacy path?

99.9% of rows might be migrated while the remaining 0.1% are the hottest records read most often. Conversely, legacy read metrics near zero do not prove zero legacy rows remain in the database.

Before contraction, verify both full-data coverage stats and live traffic telemetry.

## 48. Logging Data Errors Without Exposing Sensitive Info

If a reader hits a v2 row missing currency:

```java
throw new InvalidVersionedDataException(
    "Invalid v2 amount for orderId=" + orderId
);
```

Internal IDs can be logged in appropriately secured environments, while avoiding logging full payloads holding PII, card numbers, emails, addresses, or tokens.

Useful diagnostics:

- Data format version.
- Missing or mistyped field name.
- Conversion type.
- Tenant/partition at permitted granularity.
- Correlation ID.
- Migration batch ID, if applicable.

Never leak internal stack traces/payloads directly in HTTP responses to users. Classify version errors as internal data errors, not a default `"Order not found"`.

## 49. Separating Incompatibility Errors from Corrupted Data Errors

There are at least three failure categories:

| Case | Example | Action |
| --- | --- | --- |
| Insufficient schema | A2 `SELECT`s nonexistent column on S0 | Block deploy/routing, run expand |
| Unsupported version | Reader v2 sees row v3 | Block writer v3 or deploy newer reader |
| Bad payload/row | `formatVersion=2` yet `currencyCode=NULL` | Flag corruption, quarantine/reconcile |

Never write a catch-all:

```java
catch (RuntimeException ex) {
    return Money.ZERO_USD;
}
```

as it blurs valid v1 data, unmigrated schemas, and corrupted v2 data while corrupting financial totals.

### When Is Fallback Permitted?

Only when fallback has **defined semantics**. For example, reader v2 seeing `formatVersion=1` and computing from cents per contract is valid fallback. Conversely, `formatVersion=2` missing `amount` and silently falling back to cents can turn a stale-writer bug into an incorrect response.

## 50. Feature Flag Governance for Read Paths

A workflow can use flags:

```text
legacy_authoritative = true
read_v2_enabled = false
write_v2_enabled = false
new_currency_enabled = false
```

Step by step:

1. Expand schema.
2. Deploy A2 supporting dual-read.
3. Enable dual-write within compatible bounds.
4. Backfill/reconcile.
5. Flip `legacy_authoritative` to false once no A1 writers remain.
6. After the rollback window, enable `new_currency_enabled`.
7. Remove flags/legacy code after contraction.

Prevent contradictory flag combinations, such as enabling new-only writes while legacy-only readers are still active. Use a state machine or explicit rollout gates instead of four independent booleans toggled arbitrarily.

### Cohort Flag Rollout

With multi-tenancy, flags can be enabled per tenant once that tenant satisfies schema/data prerequisites. Ensure the backend instance serving that tenant supports the matching schema.

## 51. Database Compatibility Views

Some systems create views to expose a stable schema:

```sql
CREATE VIEW order_amount_read_model AS
SELECT
    id,
    CASE
      WHEN amount_format_version = 2
        THEN amount_decimal
      ELSE CAST(amount_cents AS DECIMAL(19,2)) / 100
    END AS amount,
    CASE
      WHEN amount_format_version = 2
        THEN currency_code
      ELSE 'USD'
    END AS currency_code
FROM purchase_orders;
```

Then a read-only repository queries the view instead of duplicating fallback expressions across many queries.

Pros:

- Centralizes read normalization in one place.
- Simplifies reporting/SQL consumer support.
- Preserves SQL API stability during app transitions.

Limits:

- The view still references columns present only in the expanded schema.
- Views do not resolve writer conflicts.
- Mapping a view to a Hibernate entity requires a synthetic ID, immutability, and read-only semantics.
- Databases may not push predicates optimally through views in all cases.
- Altering views can affect query plans and dependent objects.

Do not mistake a **compatibility view** for a full-featured transaction/validation layer.

## 52. "Upcaster"-Style Migration for Events and Long-Lived Payloads

A helpful technique when events/payloads have multiple versions is **upcasting**: converting old representations up to an intermediate or canonical new model.

Example:

```text
OrderEvent v1
    { orderId, amountCents }
          |
        upcast
          v
OrderEvent v2
    { orderId, money: { amount, currency } }
          |
        decode
          v
Current domain event
```

An upcaster should be:

- Deterministic: same input always gives same output.
- Explicitly version-contracted.
- Free of flaky service/network dependencies where possible.
- Non-destructive to raw events when parsing is unsupported.
- Tested on realistic data from every stored historical version.
- Free of domain-unauthorized "default values".

### Upcaster Chains

With v1 → v2 → v3, you can chain sequential conversions and expose only the v3 model to business handlers. Each step must make its semantic changes explicit; avoid dozens of conflicting converters or guessing versions from shared field names.

## 53. Event Consumers and Rolling Deployments

Beyond database rows, queues may hold old events that a new consumer must read hours or days later.

Example:

- Producer A1 writes event v1.
- Consumer A2 reads both v1/v2.
- Producer A2 switches to writing v2.
- Consumer A1 still exists briefly.

If consumer A1 cannot read v2, producer A2 cannot emit v2 onto the same topic/route without a compatibility strategy.

Possible solutions:

- Deploy all compatible consumers before the new producer.
- Use a schema registry with an appropriate compatibility mode (Avro/Protobuf/JSON Schema).
- Emit two event types/topics during transition if contracts require it.
- Route by version.
- Have consumers tolerate unknown fields while rejecting unknown semantics rather than swallowing errors.

**Upgrading readers before writers** is a fundamental principle for both databases and message schemas.

## 54. When Can the Legacy Read Branch Be Removed?

Do not keep compatibility code forever once old formats disappear; it adds complexity and bug surface area.

Prerequisites before removal:

- Zero v1 rows/payloads remain in active readable scope.
- Zero v1 producers/writers remain.
- Replicas, backup restores, dead-letter queues, and archive imports cannot reintroduce v1 data unmigrated.
- The rollback window allowing A1 deployment has closed.
- Reconciliation confirms v2 columns are complete/accurate, including zeros, nulls, and negatives.
- Legacy-read observability shows zero unexpected hits.
- Caches and DB replicas have been verified.
- Queries/search/sorting/reports all use v2 semantics.
- A recovery plan exists for long-term archived data if required by audit policies.

### Often Forgotten: Restoring from Old Backups

After deleting the v1 converter, if you ever restore a 6-month-old v1-only snapshot, the current application may fail to read it. Recovery plans must run migrations against restored backups before serving traffic, or retain an upcaster/migration tool outside the app runtime.

## 55. Testing the Application × Schema × Data Version Matrix

Integration tests should exercise the exact intended compatibility window.

| Scenario | Expectation |
| --- | --- |
| A1 + S0 + v1 | Reads/writes per old contract |
| A1 + S1 + v1 | Still reads/writes legacy accurately |
| A2 + S1 + v1 | Reads legacy accurately |
| A2 + S2 + v1/v2 | Both versions normalize identically |
| A2 + v2 missing currency | Reports data error/metric |
| A2 + v3 unknown | Does not silently treat as v1 |
| A2 + S0 | Fails clearly at bootstrap/query or blocked from routing |
| A3 + S3 + v2 | Reads/writes v2 accurately |
| A1 + S4 | Unsupported; rollback must be blocked |
| A3 + restored v1 backup | Requires migration/upcaster beforehand |

For rolling deploys, also test **A1 writer running concurrently alongside A2 reader**, not just static post-migration states.

## 56. Unit Testing Money Conversion

Boundary cases to test:

```java
@Test
void legacyCentsPreserveExactDecimal() {
    Money m = fromLegacyCents(1299L);

    assertEquals(
        new BigDecimal("12.99"),
        m.amount()
    );
    assertEquals("USD", m.currencyCode());
}

@Test
void zeroIsAValidAmount() {
    Money m = fromLegacyCents(0L);

    assertEquals(
        0,
        m.amount().compareTo(BigDecimal.ZERO)
    );
}

@Test
void negativeValueIsPreservedWhenDomainAllowsIt() {
    Money m = fromLegacyCents(-150L);

    assertEquals(
        new BigDecimal("-1.50"),
        m.amount()
    );
}

@Test
void currencyOutsideLegacyDomainIsRejected() {
    assertThrows(
        IllegalArgumentException.class,
        () -> toLegacyCents(
            new Money(
                new BigDecimal("10.00"),
                "EUR"
            )
        )
    );
}
```

These examples assume JUnit Jupiter and matching static imports.

Also test:

- Decimals with more than two fractional digits.
- Values overflowing `Long`.
- `null`/v1/v2/v3 versions.
- New amount `NULL` on a v2 row.
- Blank/invalid currency codes.
- Corrupted legacy data failing to parse.
- Negative/positive domain boundaries.
- Semantic equivalence between the two formats.
- Old writer updating after backfill.

## 57. Integration Testing with a Real Database

Tests on H2 do not guarantee production PostgreSQL/MySQL/Oracle semantics, especially for:

- DDL transactions/locking.
- `CAST` and integer/decimal division.
- `CHECK` constraints with `NULL`.
- Expression indexes.
- Enum/JSON types.
- Trigger ordering and concurrency.
- Transaction isolation.
- Generated columns.
- Identifiers/collations.

For important migrations, use Testcontainers or an environment matching the target DB engine/version.

### An Integrated Migration Scenario

```text
1. Build S0 from old migrations.
2. Insert legacy rows, including 0/negatives/boundaries.
3. Apply expand migration -> S1.
4. Boot A2 mappings.
5. Read legacy rows and verify normalized Money.
6. Run batched backfill.
7. Re-read from a fresh EntityManager.
8. Write v2 row and test A1 readability within rollback window.
9. Run reconciliation.
10. Switch read priority once old writers stop.
11. Apply constraints/contract in test environment.
12. Verify A3 and block A1 rollback after S4.
```

Never run schema-destructive tests directly on a production database.

## 58. Testing Concurrency During Backfill

An effective test uses two coordinated transactions:

```text
Transaction A: claim/read legacy row
Transaction B: update amount_cents
Transaction A: write amount_decimal/version
Vary commit ordering per scenario
```

Key assertions:

- No silent lost updates.
- Readers never see stale amounts when version says v2.
- Versioning/locking protocols detect conflicts where applied.
- Backfill retries remain idempotent.
- If needed, conflicting rows route to a reconciliation queue.

Do not declare a migration "tested" with only single-threaded sequential tests.

## 59. Testing Filtering, Sorting, and Aggregation on Mixed Data

Create a fixture:

| ID | Version | Legacy cents | V2 amount | Expected |
| ---: | ---: | ---: | ---: | ---: |
| 1 | v1 | 2500 | `NULL` | 25.00 |
| 2 | v2 | 1200 | 12.00 | 12.00 |
| 3 | v1 | 500 | `NULL` | 5.00 |
| 4 | v2 | 0 | 0.00 | 0.00 |

Test:

- `WHERE normalizedAmount >= 10` → IDs 1, 2.
- `ORDER BY normalizedAmount DESC` → 1, 2, 3, 4.
- `SUM(normalizedAmount)` → 42.00 within the same currency.
- Pagination page size 2 → first page holds 1, 2.
- Count query → exact 4 rows, not counting v2 only.
- Unknown version row → error/metric per policy, never silently dropped from reports.

This test catches bugs invisible to single-converter unit tests.

## 60. Impact on Query Plans and Indexes

A pre-migration query:

```sql
SELECT *
FROM purchase_orders
WHERE amount_cents >= 1000
ORDER BY amount_cents DESC;
```

can use an index on `amount_cents`.

A compatibility query:

```sql
SELECT *
FROM purchase_orders
WHERE COALESCE(
    amount_decimal,
    CAST(amount_cents AS DECIMAL(19,2)) / 100
) >= 10.00;
```

may fail to use regular indexes due to the expression. Even if semantically correct, it can be slow on large tables.

Optimization options:

- Finish backfill early so queries return to simple predicates on the canonical column.
- Consider expression indexes/generated columns per DBMS if mixed-format phases last long.
- Split queries by data version if cost/semantics allow.
- Use a normalized reporting read model.
- Do not keep complex compatibility queries indefinitely without a contraction plan.

**Correctness first, then measured performance**—while projecting performance impact ahead of major rollouts.

## 61. When to Use Bulk SQL vs. ORM for Migrations?

### Bulk SQL/JDBC

Suitable when:

- Deterministic transformation from columns on the same table.
- Very large datasets.
- No need to run per-row entity callbacks.
- Clear policies for caches, optimistic locking, and backfill concurrency.
- Easily verifiable in SQL.

### Hibernate Entity-by-Entity

Suitable when:

- Conversion requires complex domain logic awkward to express in SQL.
- Validation/mapping across multiple associations is needed.
- Relatively small data volumes.
- Intentional reliance on entity lifecycle hooks.

Entity-by-entity drawbacks:

- High memory and dirty-checking overhead unless batched/cleared.
- Risk of N+1 queries.
- Long transactions if sharing one `Session` for the whole table.
- Needs per-chunk error handling and resumability.

### Avoid Mixing Both Without Clear Boundaries

If a job loads managed entities while bulk-`UPDATE`ing the same rows via JDBC, manage L1/L2 stale state and flush ordering explicitly. Never assume the entity manager automatically reflects raw SQL changes.

## 62. Compatible Reader Design Checklist

Before writing code:

1. List every schema/data format that actually still exists.
2. Define v1 and v2 meanings: scale, units, nulls, timezones, enums.
3. Specify the canonical domain representation.
4. Pick a version tag or row invariant for detection.
5. Define invalid and unknown-version handling.
6. Ensure schema deploys before application deploys.
7. Identify everyone writing each format, including old jobs/consumers.
8. Design dual-read with a source of truth and conflict policy.
9. Design dual-write if rollback to A1 is needed.
10. Ensure new v2 values stay within v1 bounds while A1 still reads.
11. Isolate conversion in a testable, observable layer.
12. Never reference nonexistent columns in Hibernate mappings.
13. Normalize `SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, and count queries.
14. Anticipate index/query plan costs.
15. Backfill idempotently in batches with checkpoints.
16. Handle races between backfill and writers.
17. Account for optimistic locking and raw SQL.
18. Design cache eviction/refresh and replica lag handling.
19. Check all relevant tenants/partitions.
20. Test application × schema × data versions and race conditions.
21. Monitor legacy reads and row coverage.
22. Define the milestone to switch read priority.
23. Define the milestone where rollback to A1 is disabled.
24. Plan restores from old backups/archives.
25. Delete compatibility logic once the committed window ends.

A checklist does not replace testing and business reviews; it turns "supporting both formats" from a quick `if/else` into an explicit migration plan.

## 63. Common Mistakes

### Mistake 1: Deploying New Mapping Before `ADD COLUMN`

Hibernate `SELECT`s a nonexistent column.

**Fix:** expand schema first; use deployment gates.

### Mistake 2: Writing Java Fallback Thinking It Runs on Old Schemas

Fallback runs only after JDBC returns a row; SQL already failed on the missing column.

**Fix:** distinguish schema compatibility from data compatibility.

### Mistake 3: Using `@Version` as Data Format Version

Confusing the optimistic locking counter with schema/payload version.

**Fix:** use a dedicated field/tag like `amountFormatVersion`.

### Mistake 4: Assuming `NULL` Always Means Legacy

`NULL` can be a valid domain value or corruption.

**Fix:** explicit version markers and invariants.

### Mistake 5: Treating Zero as Unmigrated

Zero can be a valid monetary amount.

**Fix:** use nullable wrappers/version tags, never domain-overlapping sentinels.

### Mistake 6: Preferring the New Column While Old Writers Update the Legacy Column

The new column can go stale.

**Fix:** define canonical source, sync writers, or stop old writers before cutover.

### Mistake 7: Dual-Writing Without Guarding Values Unrepresentable in v1

EUR or `12.345` cannot be preserved in USD cents.

**Fix:** gate features/validate until the rollback window closes.

### Mistake 8: Treating `COALESCE` as a Complete Migration Strategy

Blind to version, conflicts, null semantics, and currency.

**Fix:** versioned reader contracts with precedence and error handling.

### Mistake 9: Converters Swallowing All Parse Errors

Corrupted data gets misread as another format.

**Fix:** detect version first, parse strictly per version.

### Mistake 10: Reordering `ORDINAL` Enums

Old data silently maps to wrong states without throwing exceptions.

**Fix:** use stable explicit code/string mappings.

### Mistake 11: Updating Only Display DTOs Without Changing `WHERE`/`ORDER BY`

Lists/filters/pagination stay broken for legacy rows.

**Fix:** normalized semantics must apply inside SQL result selection.

### Mistake 12: Re-Sorting in Java After SQL Pagination

Only sorts the subset, not the global dataset.

**Fix:** normalize `ORDER BY` in the DB or finish migration before enabling sort.

### Mistake 13: `SUM`ming Multiple Currencies Together

Adding EUR and USD directly corrupts business totals.

**Fix:** group by currency or convert via contracted exchange rates.

### Mistake 14: One Giant `UPDATE` Backfill

Locks, WAL/redo, replication lag, and transaction times can breach SLAs.

**Fix:** run chunked batches with checkpoints/metrics.

### Mistake 15: Idempotent Backfill Ignoring Concurrent Writers

A live writer updates the legacy source after the job reads it.

**Fix:** source-of-truth rules, locks/versions/CDC, and reconciliation.

### Mistake 16: Bulk SQL Skipping ORM `@Version` Checks/Increments

Hibernate writers may miss concurrent edits.

**Fix:** design optimistic locking and update predicates intentionally.

### Mistake 17: Adding `NOT NULL` Too Early

Un-backfilled legacy rows violate the constraint.

**Fix:** add constraints after migration/validation.

### Mistake 18: Enabling New-Reader Flag Before Replicas/Tenants Are Ready

Some requests still hit S0 or v1.

**Fix:** cohort rollout and verify DB/replica readiness.

### Mistake 19: Migration Completes Yet L2 Cache Serves Stale Rows

Readers see stale state.

**Fix:** cache invalidation/eviction/refresh plans.

### Mistake 20: Testing Within a Single Persistence Context

L1 masks JDBC updates and cache bugs.

**Fix:** test across fresh transactions/`EntityManager`s.

### Mistake 21: Testing Only One Application Version

Misses A1 writing after A2 backfill or rollback incompatibilities.

**Fix:** test the A1/A2/A3 × S0/S1/S2/S3/S4 matrix.

### Mistake 22: Missing Legacy-Reader Telemetry

Impossible to tell when removing fallback is safe.

**Fix:** track legacy/new/invalid/mismatch metrics alongside SQL row coverage.

### Mistake 23: Dropping Legacy Columns Before the Rollback Window Ends

A1 rollback fails due to missing columns.

**Fix:** contract only after A1 is gone and the point of no return is accepted.

### Mistake 24: Forgetting Backup Restores and Old Dead-Letter Events

v1 data can reappear after fallback code is deleted.

**Fix:** maintain migrations/upcasters for recovery and archive paths.

### Mistake 25: Using `hbm2ddl.auto=update` Instead of a Migration Process

Fails to solve ordering, backfill, rollback, and correctness.

**Fix:** versioned schema migrations + tested rollouts.

### Mistake 26: Mistaking Multi-Version Data Issues for Lazy-Loading Bugs

`JOIN FETCH` does not transform v1 format into v2.

**Fix:** separate fetch plans from format normalization.

## 64. Guided Practice Exercises

### Exercise 1 — Write a Reader for v1/v2

Given:

```text
v1: amount_cents=1299
v2: amount_decimal=12.99, currency_code=USD
```

write a function returning `Money` and rejecting unsupported versions with clear exceptions.

### Exercise 2 — Check Zero/Negative

Prove `0 cents` becomes `0.00 USD`, not `"unmigrated"`. Add tests if the domain allows negative refunds.

### Exercise 3 — Catch Stale Dual-Read

Simulate A2 writing both columns followed by A1 updating only `amount_cents`. Show why a new-preferred getter returns stale data.

### Exercise 4 — Build the Deployment Matrix

Draw the A1/A2/A3 × S0/S1/S2/S3/S4 table. Mark pairs failing due to missing columns, incomplete backfills, or writer incompatibilities.

### Exercise 5 — Single-Column Converter

Write `AttributeConverter<Money,String>` reading `"1299"` and `"v2|USD|12.99"`. Verify v2 is not emitted before all readers handle it.

### Exercise 6 — Compatible SQL `CASE`

Write a `SELECT` returning normalized amounts by `amount_format_version`. Compare with `COALESCE` and describe the stale-column case.

### Exercise 7 — Search and `ORDER BY`

Create four mixed v1/v2 rows, filter by minimum price, and sort descending. Prove Java sorting after `LIMIT` produces globally wrong ordering.

### Exercise 8 — Re-Runnable Backfill

Write a batched job updating only v1 rows with checkpoints and without overwriting valid v2 rows. Add a concurrent-writer test.

### Exercise 9 — Constraints

Design a constraint ensuring v2 rows have amount/currency while v1 rows in S1/S2 may still leave new columns `NULL`.

### Exercise 10 — JSON Migration

V1 `{"priceCents":1299}`; v2 `{"version":2,"money":...}`. Write a decoder with explicit version branches rejecting unknown versions.

### Exercise 11 — Enum Alias

Rename `NEW` to `DRAFT` via converter/alias so old rows remain readable. Do not use ordinals.

### Exercise 12 — Stale Cache

Load an entity in a `Session`, then backfill the row via JDBC. Observe stale state; test refresh/new `Session` and L2 eviction in a test environment.

### Exercise 13 — Multi-Tenant Rollout

Tenant A is on S2, tenant B is still on S0. Explain why an A2 mapping referencing new columns cannot run on S0 via Java fallback alone.

### Exercise 14 — Rollback

A2 begins writing EUR. Explain why A1 knowing only USD cents cannot read the new data accurately; define an explicit rollback cutoff point.

### Exercise 15 — Telemetry

Propose metrics for legacy reads, invalid versions, mismatches, and backfilled row counts without using customer IDs as labels.

## 65. Self-Check Questions

**1. What does "compatible reading" mean in migrations?**

Readers accurately interpret supported data versions within the rollout window without losing meaning or depending on nonexistent columns.

**2. How do schema version and data version differ?**

Schema version identifies table/column structure; data version identifies how to interpret a specific row/payload.

**3. Can Hibernate's `@Version` be used as a data format version?**

No. It is primarily an optimistic locking counter.

**4. Why can't Java fallback save a schema missing a column?**

Hibernate SQL `SELECT`ing a nonexistent column fails before Java processes any rows.

**5. Expand first or deploy A2 first?**

Normally expand the schema before deploying A2 code mapping the new columns.

**6. Why should new columns start nullable?**

So un-backfilled legacy rows remain valid in the expanded schema.

**7. Should `COALESCE` be used to pick the right column in every case?**

No. It checks only `NULL`, ignoring stale data, versions, and conflicts.

**8. Why is an A1 writer risky after A2 backfills?**

A1 can update the old column without updating the new one, causing new-preferred readers to return stale values.

**9. When should the old column remain canonical?**

While A1 writers remain active without reliable old-to-new synchronization.

**10. Does dual-write automatically guarantee rollback?**

No if v2 holds values unrepresentable in v1 or writers fall out of sync.

**11. Why is `BigDecimal.valueOf(cents,2)` appropriate?**

It constructs an exact decimal from integer cents at scale 2 without floating-point arithmetic.

**12. Why can't a converter automatically read two columns at once?**

A standard `AttributeConverter<X,Y>` receives a single JDBC value for one mapped attribute.

**13. Should unknown major JSON versions be ignored?**

Not by default; doing so corrupts semantics. Readers need explicit forward-compatibility contracts or reject/quarantine behavior.

**14. Why can renaming an enum break data?**

The DB may hold old codes while the new enum lacks the matching constant.

**15. Why are ordinal enums especially dangerous?**

Changing constant order can cause stored numeric values to map silently to different states without throwing exceptions.

**16. Can `@Formula` run if the new column does not exist yet?**

No if its SQL expression references that column.

**17. Does an idempotent backfill guarantee safety under concurrent writers?**

No. Additional race/conflict protocols are needed.

**18. How do `flush` and `refresh` differ in Hibernate?**

`flush` pushes ORM pending changes to the DB; `refresh` reloads entity state from the DB.

**19. Do bulk JDBC updates automatically trigger entity callbacks and full L2 invalidation?**

Never assume so. Design cache/ORM lifecycle handling explicitly.

**20. Why can `ORDER BY amount_decimal` fail on mixed data?**

v1 rows lacking `amount_decimal` sort by `NULL` instead of normalized price.

**21. Should USD and EUR be `SUM`med as the same currency?**

No. Apply currency conversion rules or group by currency.

**22. Why must pagination use normalized sorting in SQL?**

Sorting in Java after selecting a page cannot fix global dataset ordering.

**23. When can `NOT NULL` be added to the new column?**

Once backfills, writers, and invariants are satisfied, following a DBMS-appropriate migration plan.

**24. When may the legacy column be dropped?**

Once no applications/workers need it, the rollback window has closed, and the data contract has fully switched.

**25. If only 0.1% of rows are legacy, can fallback be removed?**

No if those rows are still read or can reappear from archives/replicas/backups. Verify scope and policies first.

**26. Why track both traffic metrics and SQL coverage?**

A tiny subset of rows might receive heavy traffic, or zero legacy traffic might hide lingering v1 data. Both metrics answer different questions.

**27. What does a multi-tenant schema rollout require checking?**

Served mappings must match every tenant's schema; data migration completion must also be tracked per tenant.

**28. Why might application rollback not equal data rollback?**

v2 data may hold information unrepresentable in v1; converting backward can lose meaning.

**29. Why do integration tests need the same DB engine as production?**

DDL, `CAST`, `CHECK`, locks, isolation, and SQL functions differ across DBMSs.

**30. Should legacy reader branches be kept forever?**

No once compatibility windows end and recovery paths are addressed; remove them to cut complexity and risk.

## 66. Summary of Design Principles

- **Specify which version you mean:** application, schema, data representation, and optimistic-lock versions are independent concepts.
- **Follow expand → migrate → contract**, never renaming/dropping columns still accessed by older binaries.
- **Run schema expansion before Hibernate code mapping new columns**; Java fallbacks cannot rescue SQL referencing nonexistent columns.
- **Normalize data into a stable domain value** before returning DTOs or executing business logic.
- **Dual-read requires a source of truth and conflict policy**; `NULL` checks are insufficient when old writers exist.
- **Dual-write does not guarantee sync when older binaries write concurrently**; enforce rollout ordering, triggers, or synchronization protocols.
- **Treat rollback as a writer-compatibility requirement**, especially when new formats store data unrepresentable in old formats.
- **Distinguish `NULL` from `0` and `"unknown"`**, using version tags/constraints where needed.
- **`AttributeConverter` fits multiple encodings within one column**; migrating across multiple columns requires appropriate mappings/read models.
- **JSON/enums/dates/times all require versioned semantics**, not just SQL columns.
- **Compatible reading must cover filtering, sorting, aggregation, and pagination**, not just display.
- **Backfill in idempotent batches capable of handling concurrent writes.**
- **Hibernate L1/L2/query caches and read replicas can hold stale state** during migrations; plan refresh/invalidation policies.
- **Use legacy/new/invalid metrics, coverage, and reconciliation** to decide cutover milestones.
- **Test the app–schema–data matrix and race conditions** on the right database engine.
- **Remove legacy readers/columns only after rollback windows, backups/archives, and old consumers are addressed.**

Successful compatible reading is not a two-branch `if/else` getter, but **a contract uniting readers, writers, schemas, and data across every deployment milestone**. When each version is permitted to emit only formats understood by still-active consumers, and new applications normalize old data under explicit rules, Hibernate can support incremental migrations without taking the system down or silently returning wrong data.
