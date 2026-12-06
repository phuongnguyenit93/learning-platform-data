# Enum by Name or Custom Value and the Risks of Ordinal Ordering in Hibernate

When an attribute may only take a finite set of values—such as order status, payment method, or priority level—a Java `enum` models the data far more clearly than storing arbitrary strings. In Hibernate/JPA, the next decision is **how to represent enum values in the database**.

Three common options are:

1. Store the **enum declaration order** as an integer, i.e., `EnumType.ORDINAL`.
2. Store the **enum constant name** as a string, i.e., `EnumType.STRING`.
3. Store an **application-defined stable business code**, typically via an `AttributeConverter`.

These mappings behave differently as Java code evolves. In particular, using `ORDINAL` for long-lived persisted data can cause the same value in the database to be interpreted as a different state after a developer changes the order of enum constants.

## 1. Java Enums and Persisted Enums in the Database

Consider the enum:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED,
    CANCELLED
}
```

In memory, `OrderStatus.PAID` is an enum object. Java exposes several values with distinct meanings:

```java
OrderStatus status = OrderStatus.PAID;

System.out.println(status.name());    // "PAID"
System.out.println(status.ordinal()); // 1
System.out.println(status.toString()); // "PAID", if not overridden
```

- `name()` is the constant name exactly as declared in source code.
- `ordinal()` is the **zero-based position** of the constant in the declaration list.
- `toString()` defaults to returning the constant name, but can be overridden for display text.

With four constants, their ordinals are `0`, `1`, `2`, and `3` respectively. Ordinal **is not a business identifier** and was never designed as a stable persistence key.

When an entity is written to the database, Hibernate must convert `OrderStatus` into a JDBC value matching the SQL column; when read, Hibernate converts the column value back into `OrderStatus`.

```mermaid
flowchart LR
    E["Java enum<br/>OrderStatus.PAID"] --> M{"Mapping strategy"}
    M --> O["ORDINAL<br/>1"]
    M --> S["STRING<br/>PAID"]
    M --> C["AttributeConverter<br/>P"]
    O --> D[(Database column)]
    S --> D
    C --> D
```

All three approaches can work on initial deployment. Crucial differences emerge when enums change, when the database holds legacy data, or when multiple application versions access the same database concurrently.

## 2. Mapping with `@Enumerated(EnumType.ORDINAL)`

The JPA `@Enumerated` annotation declares how an enum attribute is mapped. With `ORDINAL`, Hibernate stores the constant's position.

```java
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;

@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @Enumerated(EnumType.ORDINAL)
    private OrderStatus status;
}
```

The SQL data might look like:

| `id` | `status` (integer) | Java Value in Current Version |
|---:|---:|---|
| 101 | 0 | `CREATED` |
| 102 | 1 | `PAID` |
| 103 | 2 | `SHIPPED` |
| 104 | 3 | `CANCELLED` |

Hibernate reads `1` and picks the second enum constant. The database does not know `1` means `PAID`; that meaning exists only in **the declaration order of the running Java code**.

### 2.1. The Silent Risk of Inserting a Constant in the Middle

Suppose the application initially stored:

```java
public enum OrderStatus {
    CREATED,   // 0
    PAID,      // 1
    SHIPPED,   // 2
    CANCELLED  // 3
}
```

A new release inserts `CONFIRMED` in the middle:

```java
public enum OrderStatus {
    CREATED,    // 0
    CONFIRMED,  // 1: new constant
    PAID,       // 2: previously 1
    SHIPPED,    // 3: previously 2
    CANCELLED   // 4: previously 3
}
```

No rows in the database change automatically. The value `status = 1` previously meant `PAID`, but the new version decodes it as `CONFIRMED`.

| Stored Value | Old Enum | New Enum After Inserting `CONFIRMED` |
|---:|---|---|
| 0 | `CREATED` | `CREATED` |
| 1 | `PAID` | **`CONFIRMED` — wrong meaning** |
| 2 | `SHIPPED` | **`PAID` — wrong meaning** |
| 3 | `CANCELLED` | **`SHIPPED` — wrong meaning** |

This is dangerous because the application may **throw no exception**. The values still fall within valid ordinal bounds; only their meaning has shifted. Business decisions based on status can fail silently without immediate detection.

### 2.2. Enum Changes That Can Break Ordinal Mapping

- **Reordering** constants: old values can decode into different states.
- **Inserting a new constant at the beginning or middle**: subsequent constants shift ordinals.
- **Deleting a constant**: old data can map to another constant or point to an ordinal that no longer exists.
- **Running multiple versions simultaneously**: the same integer `1` can carry two different meanings across two application versions.
- **Restoring backups after code changes**: historical meaning can be lost if the matching enum version no longer exists.

Appending constants **at the end** preserves old ordinals if nothing else changes, but still relies on maintaining strict ordering discipline forever. Thus, "only append at the end" is not a sustainable strategy for long-lived business data.

### 2.3. What Happens If `@Enumerated` Is Omitted?

In common JPA/Hibernate configurations, an enum without a converter or special mapping is typically mapped by ordinal. Newer Jakarta Persistence versions add enum mapping capabilities where default inference may vary with metadata. Therefore, **never rely on an implicit default**: declare the strategy appropriate for your project explicitly.

```java
// Missing explicit strategy: storage intent is unclear.
private OrderStatus status;

// If storing names, declare explicitly.
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

Never use `ordinal()` as an independent business ID elsewhere in the system, such as in APIs, cache keys, message queues, or file exports.

## 3. Storing Enums by Name with `@Enumerated(EnumType.STRING)`

`EnumType.STRING` instructs JPA/Hibernate to store the **enum constant name**. This is usually an intuitive choice suited for states with stable names.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status;
}
```

Assuming an appropriate string column, the data looks like:

| `id` | `status` |
|---:|---|
| 101 | `CREATED` |
| 102 | `PAID` |
| 103 | `SHIPPED` |
| 104 | `CANCELLED` |

Reading `PAID` converts to `OrderStatus.PAID`, **regardless of which position that constant occupies** in the Java file.

### 3.1. Advantages

- Anyone inspecting the database can directly read the status column's meaning.
- Changing **declaration order** does not corrupt the meaning of existing data.
- Inserting a new constant anywhere does not change representations of existing constants.
- Administrative SQL, log entries, and reports are easier to read than numeric ordinals.

### 3.2. Important Limitations

`EnumType.STRING` stores the result of **`name()`**, not `toString()` or a display label.

```java
public enum OrderStatus {
    CREATED("Created"),
    PAID("Paid"),
    SHIPPED("Shipped");

    private final String displayName;

    OrderStatus(String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }

    @Override
    public String toString() {
        return displayName;
    }
}
```

With `@Enumerated(EnumType.STRING)`, the database still stores `CREATED`, `PAID`, or `SHIPPED`—not `"Created"` or `"Paid"`. The UI can render `displayName`, while persistence continues using constant names.

**Renaming a constant is a data change.** If `PAID` is renamed to `SETTLED` in Java while the database still contains rows with `PAID`, Hibernate cannot automatically map the old name to the new constant. A migration or compatibility strategy is required.

Additionally, column length, case sensitivity, constraints, and native enum support depend on the DBMS. Do not assume every Hibernate dialect automatically generates the exact same SQL type just because `EnumType.STRING` is used.

## 4. When the Java Constant Name Is Not the Value to Store

Sometimes the database requires a stable status code independent of Java constant names:

| Java Constant | Database Code | Display Label |
|---|---|---|
| `INITIATED` | `I` | Initiated |
| `SETTLED` | `S` | Settled |
| `FAILED` | `F` | Failed |

Storing constant names with `STRING` does not meet this requirement because the column must hold `I`, `S`, or `F`. Nor should you use `ORDINAL` to exploit numbers 0, 1, 2, since those reflect declaration order rather than stable designed codes.

The standard JPA solution is **`AttributeConverter`** to translate back and forth between the enum and the SQL column value type.

## 5. Creating an Enum with Stable Business Codes

Example payment status:

```java
public enum PaymentStatus {
    INITIATED("I"),
    SETTLED("S"),
    FAILED("F");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static PaymentStatus fromCode(String code) {
        for (PaymentStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }

        throw new IllegalArgumentException(
                "Unknown payment status code: " + code);
    }
}
```

Here, `code` is part of the data contract. The code `S` continues meaning "settled" even if the Java constant is renamed from `SETTLED` to `COMPLETED`, provided the application keeps `code = "S"` and handles compatibility.

Crucially, **never derive codes from `ordinal()`, `name()`, or `substring()`**. Declare codes deliberately, ensure uniqueness, and never reuse an old code for a different meaning.

For very large enums or high-throughput decoding paths, you can build an immutable `Map<String, PaymentStatus>` for lookup by code. Whether using a loop or a map, keep the same principle: **unrecognized codes must be detected explicitly**.

## 6. Writing an `AttributeConverter` to Store Custom Codes

JPA provides the `jakarta.persistence.AttributeConverter<X, Y>` interface:

- `X`: the attribute type in the entity, here `PaymentStatus`.
- `Y`: the intermediate Java type compatible with JDBC, here `String`.
- `convertToDatabaseColumn`: converts the enum to the code stored in the column.
- `convertToEntityAttribute`: converts the code read from the database back into the enum.

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class PaymentStatusConverter
        implements AttributeConverter<PaymentStatus, String> {

    @Override
    public String convertToDatabaseColumn(PaymentStatus attribute) {
        return attribute == null ? null : attribute.getCode();
    }

    @Override
    public PaymentStatus convertToEntityAttribute(String dbValue) {
        return dbValue == null ? null : PaymentStatus.fromCode(dbValue);
    }
}
```

Then apply it on the entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "payment")
public class Payment {

    @Id
    private Long id;

    @Convert(converter = PaymentStatusConverter.class)
    @Column(name = "status_code", nullable = false, length = 1)
    private PaymentStatus status;
}
```

A persisted record:

```sql
INSERT INTO payment (id, status_code)
VALUES (1001, 'S');
```

When Hibernate reads `status_code = 'S'`, the converter returns `PaymentStatus.SETTLED`. When writing `PaymentStatus.FAILED`, the converter passes `"F"` to JDBC.

### 6.1. Do Not Combine `@Enumerated` and `@Convert` on the Same Attribute

With an `AttributeConverter` mapping as above, **do not also add `@Enumerated(EnumType.STRING)` or `@Enumerated(EnumType.ORDINAL)` on the same attribute**. The two mechanisms specify two different representations of the same value; JPA does not prescribe overriding `@Enumerated` with a converter when both appear together.

```java
// Correct: choose converter to store a custom code.
@Convert(converter = PaymentStatusConverter.class)
private PaymentStatus status;

// Do not combine when using a converter:
// @Enumerated(EnumType.STRING)
// @Convert(converter = PaymentStatusConverter.class)
// private PaymentStatus status;
```

If an enum class has many columns needing the same mapping, `@Converter(autoApply = true)` can automatically apply the converter to eligible attributes of that type within the persistence unit. However, this has broad scope; prefer `autoApply = false` with explicit `@Convert` when a project has varying mapping cases or wants transparent configuration auditing.

### 6.2. Handling Null Values

The converter above returns `null` when given `null`. That allows mapping a nullable column, while in the entity example `@Column(nullable = false)` expresses the intent to disallow missing status.

Keep these distinct:

- A converter should not be treated as the sole mechanism guaranteeing valid data.
- A database `NOT NULL` constraint is still required if business rules mandate a status.
- Application validation can verify values prior to persistence.
- If the database contains an undefined code, the converter should fail explicitly rather than silently falling back to an unrelated default.

The `fromCode` implementation above throws `IllegalArgumentException` on unknown codes; during entity loading, Hibernate may wrap this cause in another exception. When investigating failures, inspect the underlying `cause`.

### 6.3. Where Does the Converter Execute in the Data Flow?

```mermaid
sequenceDiagram
    participant A as Application
    participant H as Hibernate
    participant C as PaymentStatusConverter
    participant DB as Database
    A->>H: persist(Payment with SETTLED)
    H->>C: convertToDatabaseColumn(SETTLED)
    C-->>H: "S"
    H->>DB: INSERT ... status_code = 'S'
    DB-->>H: Done
    A->>H: find(Payment.class, id)
    H->>DB: SELECT status_code ...
    DB-->>H: "S"
    H->>C: convertToEntityAttribute("S")
    C-->>H: SETTLED
    H-->>A: Payment.status = SETTLED
```

Hibernate still handles dirty checking, SQL generation, transaction management, and JDBC interactions. The converter is responsible solely for converting the representation of **one attribute's value**; it does not create schemas, manage connections, or start transactions.

## 7. Custom Numeric Codes Are Completely Different from `ORDINAL`

Some systems prefer storing numeric codes because a data contract specifies them explicitly:

```java
public enum DeliveryState {
    PREPARING(10),
    IN_TRANSIT(20),
    DELIVERED(30);

    private final int code;

    DeliveryState(int code) {
        this.code = code;
    }

    public int getCode() {
        return code;
    }

    public static DeliveryState fromCode(int code) {
        for (DeliveryState state : values()) {
            if (state.code == code) {
                return state;
            }
        }
        throw new IllegalArgumentException(
                "Unknown delivery state code: " + code);
    }
}
```

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class DeliveryStateConverter
        implements AttributeConverter<DeliveryState, Integer> {

    @Override
    public Integer convertToDatabaseColumn(DeliveryState state) {
        return state == null ? null : state.getCode();
    }

    @Override
    public DeliveryState convertToEntityAttribute(Integer dbValue) {
        return dbValue == null ? null : DeliveryState.fromCode(dbValue);
    }
}
```

Attribute:

```java
@Convert(converter = DeliveryStateConverter.class)
@Column(name = "delivery_state_code", nullable = false)
private DeliveryState deliveryState;
```

If the declaration order of `DeliveryState` is rearranged, the codes **10, 20, 30** remain intact because they are assigned in the constructor. With `ORDINAL`, the column would store **0, 1, 2**, and declaration order would dictate meaning.

| Characteristic | `EnumType.ORDINAL` | Converter with Explicit Numeric Code |
|---|---|---|
| Stored value | Zero-based positional index | Code defined by business contract |
| Reordering enum constants | Can alter meaning of historical data | Unchanged if codes stay fixed |
| Inserting constant mid-list | Shifts ordinals of subsequent constants | Assign a new code; existing codes stay intact |
| Database readability | Numbers are opaque without versioned enum definitions | Can cross-reference stable codes in contract documentation |
| Maintenance cost | Initially simple, yet order-dependent | Requires managing code lists and compatibility rules |

**An integer SQL column does not imply the mapping uses ordinal.** Always check the annotation/converter and the source generating those values.

## 8. Comparing and Choosing a Mapping Strategy

| Criterion | `ORDINAL` | `STRING` | Custom Code + Converter |
|---|---|---|---|
| Data example | `1` | `SETTLED` | `S` or `20` |
| Direct SQL readability | Low | High | Medium; requires knowing the code mapping |
| Safe when reordering enum constants | No | Yes | Yes, if codes remain stable |
| Safe when renaming Java constants | Positional number stays if slot unchanged, still fragile | No; requires migration/compatibility | Yes, if codes remain stable |
| Ease of alignment with external systems | Generally poor | Good if sharing names | Good with explicit code contracts |
| Storage footprint | Typically compact | Can be larger | Can be compact |
| Mapping complexity | Low | Low | Needs converter and unknown-code handling |
| Recommendation for long-lived business states | Avoid | Common, easy to maintain | Suitable when codes must stay fixed or integrate externally |

Never choose a strategy solely to save a few bytes in a column. For data that must survive across multiple deployments, preserving meaning across code edits is almost always more important.

### 8.1. When to Choose `STRING`

- Constant names are already clear business codes, e.g., `DRAFT`, `APPROVED`, `REJECTED`.
- No external integration mandates separate codes.
- The team agrees not to rename constants without running migrations.
- Ad-hoc SQL queries should be directly human-readable.

### 8.2. When to Choose a Converter

- The database already uses short codes or legacy codes.
- Java enum names may be refactored while storage codes must remain unchanged.
- APIs, messages, or external systems dictate a specific code set.
- Non-contiguous numeric codes are needed, such as `10`, `20`, `30`.

### 8.3. When Might `ORDINAL` Be Acceptable?

Some purely transient data strictly confined to the lifecycle of a single code version might tolerate ordinals if the team **commits to and enforces enum ordering**. Even then, mapping by name or explicit code makes intent clearer. For long-lived stored data, data exchanged across versions, or business-meaningful states, avoid ordinals.

## 9. Enums in JPQL/HQL and Native SQL Queries

### 9.1. Querying by Enum Value in JPQL

With the `Payment` entity using `PaymentStatusConverter`:

```java
List<Payment> settledPayments = entityManager.createQuery(
    "select p from Payment p where p.status = :status",
    Payment.class
)
.setParameter("status", PaymentStatus.SETTLED)
.getResultList();
```

Here, Java code passes the **enum**, without manually passing `"S"`. Hibernate inspects the attribute's mapping and converts the parameter value accordingly within the query context.

For an entity using `@Enumerated(EnumType.STRING)`, the parameter is also the enum; the column receives `"SETTLED"` by constant name.

### 9.2. Native SQL Operates Directly on the Physical Representation

With a schema using custom codes:

```sql
SELECT id, status_code
FROM payment
WHERE status_code = 'S';
```

This SQL filters on the **stored code**. When writing native queries or raw JDBC not backed by entity attribute mappings, the application must use the column's actual representation.

Never assume a native SQL query taking an enum parameter automatically applies converters just like every JPQL entity query. In native queries, parameter types and mapping application depend on how Hibernate/JPA obtains type metadata.

### 9.3. Database Data Must Follow the Same Convention

If `status_code` stores `S` and the entity is suddenly switched to `@Enumerated(EnumType.STRING)`, Hibernate will look for `SETTLED` and fail to recognize `S` as an enum constant name. Changing mapping annotations must go hand in hand with data conversion or compatibility handling.

## 10. Schema Design for Enums

### 10.1. Using Standard String or Numeric Columns

With `@Enumerated(EnumType.STRING)`, applications usually need a SQL column capable of holding enum names, such as `VARCHAR`. With a converter returning `String` or `Integer`, the column type should match the returned code.

PostgreSQL example for payment codes:

```sql
CREATE TABLE payment (
    id BIGINT PRIMARY KEY,
    status_code VARCHAR(1) NOT NULL,
    CONSTRAINT payment_status_code_check
        CHECK (status_code IN ('I', 'S', 'F'))
);
```

The constraint lets the database reject out-of-list codes even when data is inserted by SQL tools outside Hibernate. Keep the allowed list synchronized when adding new states.

When storing `name()` strings, the constraint can be:

```sql
CHECK (status IN ('CREATED', 'PAID', 'SHIPPED', 'CANCELLED'))
```

Do not treat `CHECK` as an automatic data migrator when modifying enums. When adding or renaming states, migrations must update existing rows and constraints appropriately.

### 10.2. Should You Use a DBMS Native ENUM Type?

Some DBMSs offer dedicated enum types (e.g., PostgreSQL user-defined types; MySQL column-level enum syntax). That is a **database schema decision**, distinct from Java `enum` or JPA `@Enumerated`.

Depending on the Hibernate version and dialect, native enum mapping behaves differently; some cases require additional JDBC type configuration and migrations creating the type beforehand. Do not assume `@Enumerated(EnumType.STRING)` always produces `VARCHAR` or automatically creates native types.

Native enums can provide direct database-level type enforcement, at the expense of DBMS-specific procedures and dedicated migrations when adding or renaming values. For multi-database portability, `VARCHAR` with check constraints or lookup tables is often easier to manage.

### 10.3. When an Enum Is No Longer a Fixed Value Set

If statuses/codes can be configured by operators, added/removed frequently, carry multilingual descriptions, or hold their own business attributes, consider a **lookup table** with stable keys, foreign key constraints, and separate metadata.

Java enums fit best when the value set is defined in source code and deployed in a controlled manner.

## 11. Safely Migrating from `ORDINAL` to `STRING`

This is a common scenario when a project initially stored numeric statuses and later recognized the risk of enum changes.

Suppose the legacy version had:

```java
public enum ShipmentStatus {
    READY,      // 0
    SHIPPED,    // 1
    CANCELLED   // 2
}
```

The PostgreSQL table currently stores integer `shipment.status`:

| `id` | `status` |
|---:|---:|
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |

**Do not switch the mapping to `@Enumerated(EnumType.STRING)` and deploy immediately.** The column still contains integers while the new application expects enum name strings; reads and writes can fail. Moreover, if the enum order ever changed previously, you cannot rely on the current order to infer historical data.

### 11.1. Step 1: Lock Down Historical Ordinal Meanings

First, determine the exact mapping at the time records were created:

```text
0 -> READY
1 -> SHIPPED
2 -> CANCELLED
```

If records were written by multiple versions with different enum orders, the same ordinal may have had multiple meanings. In that case, reconcile using logs, business data, or version metadata; a single generic `CASE` statement cannot solve it.

### 11.2. Step 2: Add a New Column Instead of Overwriting the Old One Immediately

Illustrative PostgreSQL migration:

```sql
ALTER TABLE shipment
ADD COLUMN status_name VARCHAR(16);

UPDATE shipment
SET status_name = CASE status
    WHEN 0 THEN 'READY'
    WHEN 1 THEN 'SHIPPED'
    WHEN 2 THEN 'CANCELLED'
    ELSE NULL
END;
```

Then find any rows that could not be converted:

```sql
SELECT id, status, status_name
FROM shipment
WHERE status_name IS NULL;
```

Proceed only after verifying no anomalous rows remain and checking state counts and distributions. For large tables, design batched updates and account for table locks and performance.

### 11.3. Step 3: Update Mapping to the New Column

In a controlled rollout, the new application can use:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status_name", nullable = false, length = 16)
private ShipmentStatus status;
```

Before applying `NOT NULL` in the database, backfill any missing rows and verify all write paths populate the column.

For systems running old and new application versions simultaneously, merely adding a column **does not guarantee compatibility**: old code may only write `status` while new code only writes `status_name`. You will need dual-write/sync mechanisms or a maintenance window, depending on architecture, before both versions process data concurrently.

### 11.4. Step 4: Clean Up the Schema After Cutover

Once all applications and reports use the string column, plan to drop the old ordinal column, rename the new column, or add constraints. Example in a separate cleanup phase:

```sql
ALTER TABLE shipment
ALTER COLUMN status_name SET NOT NULL;

-- Execute only after verifying no dependencies remain on the old column.
ALTER TABLE shipment
DROP COLUMN status;

ALTER TABLE shipment
RENAME COLUMN status_name TO status;
```

After renaming, point the mapping back to the `status` column. The DDL steps above are illustrative; real deployments must account for active queries, replication, rollback, backups, and migration tools such as Flyway/Liquibase.

### 11.5. If Switching to Custom Codes

Replace `'READY'`, `'SHIPPED'`, `'CANCELLED'` with business-defined codes and attach the corresponding `AttributeConverter`. For example:

```text
0 -> "R"
1 -> "S"
2 -> "C"
```

Then establish the rule that codes `R`, `S`, `C` will never change meaning as Java enum constants are added or reordered.

## 12. Compatibility Policy When Enums Change

An enum persisted in a database is part of a **data contract**, not merely an internal Java file.

| Source Code Change | `ORDINAL` Mapping | `STRING` Mapping | Custom Code Mapping |
|---|---|---|---|
| Append constant at end | Old ordinals usually stay intact | Old names stay intact | Old codes stay intact |
| Insert constant in middle | **Risk of changing old ordinal meanings** | Old names stay intact | Old codes stay intact |
| Reorder constants | **Risk of corrupting data meaning** | No impact on stored names | No impact if codes stay fixed |
| Rename constant | If slot kept, old number stays yet fragile | **Requires migration or legacy name handling** | Safe if old code stays fixed |
| Delete constant | Can shift numbers or fail decoding | Stored rows with old name can no longer map | Needs legacy code handling policy |
| Change custom code | Not applicable | Not applicable | **Requires migration/compatibility** |
| Change display label | Does not alter ordinal | Does not alter `name()` | Does not alter code if separated from label |

Specifically, **a previously stored code should never be reused for a different meaning**. If a state is retired, retain the ability to read historical records or design a migration to a replacement state before deleting the constant.

### 12.1. Two Application Versions Running Side by Side

Suppose the old version knows only `INITIATED` and `SETTLED`; the new version adds `REFUNDED`. If the new version writes `REFUNDED` to the database while the old version must still read that row, the old version cannot understand the new value whether using `STRING` or a converter.

Thus, safety under **reordering** is not the same as compatibility when **adding new meanings**. During rolling deployments, determine whether older instances might encounter new values and apply phased rollouts, feature flags, or backward-compatible reading mechanisms where business rules allow.

### 12.2. Do Not Arbitrarily Return a Default Enum for Unknown Codes

A converter like this looks "fault-tolerant" but can silently mask corrupted data:

```java
// Not recommended for critical business states.
public static PaymentStatus fromCode(String code) {
    for (PaymentStatus status : values()) {
        if (status.getCode().equals(code)) {
            return status;
        }
    }
    return PaymentStatus.INITIATED; // Masks invalid code.
}
```

If the database holds `"X"` and the application silently treats it as `INITIATED`, business logic can make wrong decisions without warning. If the system genuinely needs to tolerate future codes, design an explicit policy—such as modeling `known value` separately from `raw code`—instead of coercing unknown values into a meaningful state.

## 13. Common Errors and Root-Cause Diagnosis

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Old orders show wrong status after new release | Constants inserted/reordered/deleted with `ORDINAL` column | Recover historical mapping, reconcile data, migrate to stable representation |
| Error like `No enum constant ...` | String column holds a constant name missing from current Java enum | Inspect DB values, constant names, and rename history |
| Error converting value `"X"` | Converter does not recognize database code | Audit data; add valid code policy or migrate data |
| SQL/JDBC type error writing enum | Column type mismatches representation, e.g., integer vs. `VARCHAR` | Check DDL, annotations, converter, and dialect |
| Native SQL filtering by `'PAID'` finds nothing | Column actually stores `'P'` or ordinal `1` | Check real stored representation; align query |
| Old app cannot read status written by new app | New value missing from old version's enum | Manage compatibility during concurrent deployments |
| Database constraint rejects new value | `CHECK` constraint or native enum not updated | Migrate schema before new code begins writing |
| Changing `toString()` does not change SQL | `EnumType.STRING` uses `name()` | Use a converter if a custom representation is needed |

When diagnosing an enum mapping issue, inspect in sequence:

1. Is the attribute using `@Enumerated(ORDINAL)`, `@Enumerated(STRING)`, a converter, or custom config?
2. What is the physical SQL column type? What **concrete values** are in the database?
3. Did the enum's history involve reordering, renaming constants, changing codes, or changing states?
4. Are old and new versions reading/writing concurrently?
5. Do constraints, native enum types, migration data, and native SQL queries all share the same contract?

Enabling Hibernate SQL logging when appropriate can reveal columns and bound parameters, though sensitive data must be protected and you should not rely solely on log formatting since parameter printing differs across versions.

## 14. Applied Practice Scenarios

### Scenario A — Adding a New Status

A system currently has:

```java
public enum ApprovalStatus {
    PENDING,
    APPROVED,
    REJECTED
}
```

The database stores ordinals. A developer changes it to:

```java
public enum ApprovalStatus {
    PENDING,
    IN_REVIEW,
    APPROVED,
    REJECTED
}
```

**Question:** How will an existing row with `status = 1` be interpreted after deployment?

**Solution:** Previously it was `APPROVED`; after the change, `1` becomes `IN_REVIEW`. This is a silent data-meaning corruption bug. To prevent further bugs, stop using ordinals for persisted states, reconstruct historical mappings, and migrate to constant names or fixed codes before modifying constant order or adding constants.

### Scenario B — Java Name May Change, Database Code Must Stay Fixed

Requirement:

```text
P -> PENDING
A -> ACCEPTED
R -> REJECTED
```

A developer wants to rename `ACCEPTED` to `APPROVED` without migrating database rows.

**Question:** Should you choose `STRING` or a converter?

**Solution:** Choose a converter with explicit code `"A"`. When renaming the Java constant, keep binding `"A"` to the corresponding constant. With `EnumType.STRING`, existing rows storing `"ACCEPTED"` will not automatically become `"APPROVED"`.

### Scenario C — Column Is Numeric, Yet Numbers Are Not Ordinals

A table has a `priority_code` column storing `10`, `20`, and `30`. The Java enum is declared:

```java
public enum Priority {
    HIGH(30),
    LOW(10),
    NORMAL(20);

    private final int code;

    Priority(int code) {
        this.code = code;
    }
}
```

**Question:** Can `@Enumerated(EnumType.ORDINAL)` be used?

**Solution:** No. The ordinal of `HIGH` is `0`, `LOW` is `1`, and `NORMAL` is `2`, completely different from database codes `30`, `10`, `20`. You need an `AttributeConverter<Priority, Integer>` returning `code` and decoding by `code`.

### Scenario D — Changing Display Label

An entity stores `@Enumerated(EnumType.STRING)` for `DeliveryStatus.DELIVERED`. The application changes the display label from "Delivered" to "Successfully Delivered" via a `displayName` field without renaming `DELIVERED`.

**Question:** Is a data migration needed?

**Solution:** No, if only the UI display label changed. Hibernate continues storing `"DELIVERED"` via `name()`; changing labels does not affect database values.

## 15. Principles to Remember When Designing Enum Persistence

1. **Never use declaration order as a stable business code.** `ordinal()` only reflects the Java constant's current position.
2. **Prefer `@Enumerated(EnumType.STRING)`** when constant names are already stable, clear data codes.
3. **Use `AttributeConverter`** when the schema needs custom string/numeric codes; keep codes stable across enum refactors.
4. **Never combine `@Enumerated` and a converter on the same attribute.** Choose one explicit representation mechanism.
5. **Separate constant names, storage codes, and display labels.** These three concepts have different change lifecycles.
6. **Adding or renaming states requires considering data compatibility.** Do not treat enum edits as purely local Java changes.
7. **Migrations must be based on historical data meaning.** Never infer old ordinals from an edited enum.
8. **Align mappings with DDL and related systems.** Constraints, queries, reports, APIs, and multi-version deployments must honor a consistent contract.

For long-lived Hibernate data, choose storage values with **stable meaning**, independent of Java constant order. This design makes source code evolution safer, keeps data readable, and reduces the risk of silent state misinterpretation.
