# EnumOrdinalTypeHandler and Risks When Reordering Enums

In MYBATIS, the application proactively writes SQL and declares how parameters and results map to Java. For enums, TypeHandler decides which value gets stored and how the enum constant is reconstructed when reading. `EnumOrdinalTypeHandler` uses the enum constant's declaration position, via `ordinal()`, as the stored numeric value.

This creates a critical contract: the declaration order of the enum becomes part of the meaning of stored data. Reordering or inserting a constant in the middle can cause an old integer to be read back as a different status without SQL reporting any error.

This lesson belongs to the **TypeHandler** chapter and focuses on the ordinal mechanism, risky change patterns, Mapper configuration, and how to verify cross-version compatibility. The content also touches on migrations, transactions, and deploying Java or Spring Boot applications with multiple versions running concurrently.

## 1. Objectives

After this lesson, you will be able to:

- Explain how `EnumOrdinalTypeHandler` writes and reads enums.
- Distinguish `ordinal` from name, business code, and display label.
- Configure the handler at a specific mapping or register it for an enum.
- Analyze the consequences of inserting, swapping, removing, and appending enum constants.
- Write checks against legacy data instead of only writing and reading within the same version.
- Plan a migration to a stable representation when needed.

## 2. Ordinal Is a Zero-Based Position

An enum:

```java
package com.example.order;

public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

Has the position table:

| Enum Constant | `ordinal()` |
| --- | --- |
| `CREATED` | 0 |
| `PAID` | 1 |
| `CANCELLED` | 2 |

`ordinal()` is not computed from the name, is not a declared status code, and does not start at 1.

For example:

```java
System.out.println(OrderStatus.PAID.ordinal()); // 1
```

Even if the enum has a constructor and a `code` property, `EnumOrdinalTypeHandler` does not switch to using `code`. It still relies on constant position.

## 3. How the Handler Uses That Number in Both Directions

Overview of the write flow:

```text
OrderStatus.PAID
    → ordinal() = 1
    → pass integer through JDBC
    → column stores value 1
```

Overview of the read flow:

```text
Column has value 1
    → read integer through JDBC
    → pick constant at position 1 in currently loaded enum
    → OrderStatus.PAID in the original version
```

The decisive point lies in the phrase **currently loaded version**. The numeric value `1` carries no information that it was named `PAID` when written.

For a value outside the ordinal range of the enum in use, the handler has no valid constant to return and the read operation can fail with an exception wrapped by MyBatis along the execution path.

Conversely, a number that stays within range yet changed meaning can be read successfully. This is a subtler bug because SQL structure, JDBC types, and numeric constraints can all remain valid.

## 4. Complete Example with Explicit Configuration

### 4.1. Schema

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status_ordinal INTEGER NOT NULL,
    CHECK (status_ordinal IN (0, 1, 2))
);
```

The name `status_ordinal` makes clear the column stores position rather than an arbitrary business code number. The `CHECK` constraint bounds the numeric domain of the illustrative version, yet knows nothing of Java constant names.

### 4.2. JavaBean

```java
package com.example.order;

public class OrderRecord {
    private Long id;
    private String orderNumber;
    private OrderStatus status;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getOrderNumber() { return orderNumber; }
    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
}
```

### 4.3. Mapper interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    int insert(OrderRecord order);

    OrderRecord findById(@Param("id") Long id);
}
```

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderRecordMap"
               type="com.example.order.OrderRecord"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="orderNumber" column="order_number" />
        <result property="status"
                column="status_ordinal"
                javaType="com.example.order.OrderStatus"
                jdbcType="INTEGER"
                typeHandler="org.apache.ibatis.type.EnumOrdinalTypeHandler" />
    </resultMap>

    <insert id="insert">
        INSERT INTO purchase_order (
            id,
            order_number,
            status_ordinal
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{orderNumber,jdbcType=VARCHAR},
            #{status,jdbcType=INTEGER,typeHandler=org.apache.ibatis.type.EnumOrdinalTypeHandler}
        )
    </insert>

    <select id="findById" resultMap="orderRecordMap">
        SELECT
            id,
            order_number,
            status_ordinal
        FROM purchase_order
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

The handler is specified for both writes and reads. `javaType` in the read mapping declares the enum to construct from the integer.

A JavaBean input object with a concretely typed `status` property helps MyBatis determine the enum class. For parameter structures where the type cannot be clearly inferred, such as a `Map` containing a null value, declare the Java type explicitly instead of assuming the handler knows every enum automatically.

IDs are supplied by the caller in the example. Required properties must be validated before calling the Mapper.

### 4.5. Actual stored value

```java
OrderRecord order = new OrderRecord();
order.setId(100L);
order.setOrderNumber("ORD-100");
order.setStatus(OrderStatus.PAID);

mapper.insert(order);
```

Stored row:

```text
id = 100
order_number = ORD-100
status_ordinal = 1
```

Looking directly at the database requires the contract table to know that 1 means `PAID`. The enum name is not stored alongside the number in this column.

## 5. Registration Methods and Impact Scope

Instead of local declarations at every point, you can register for one enum in the MyBatis configuration:

```xml
<typeHandlers>
    <typeHandler
        javaType="com.example.order.OrderStatus"
        handler="org.apache.ibatis.type.EnumOrdinalTypeHandler" />
</typeHandlers>
```

When relying on registration, suitable mappings can pick the handler by Java type. Still inspect how each statement is configured, especially if local overrides exist or other read/write paths use different types.

A global configuration can also set the default handler for enums:

```xml
<settings>
    <setting name="defaultEnumTypeHandler"
             value="org.apache.ibatis.type.EnumOrdinalTypeHandler" />
</settings>
```

The two snippets above are configuration options with different scopes, not mandatory steps to enable together.

Changing the global default handler can affect many enums and columns storing names or codes under different contracts. Do not use a global change just to fix a single property without evaluating all other Mappers.

In standard MyBatis configuration, `EnumTypeHandler` is the name-based enum handler. `EnumOrdinalTypeHandler` is a separate choice; merely typing a Java property as an enum does not switch the database to storing ordinals.

## 6. Inserting a Constant in the Middle: Errors Can Be Silent

Original version:

```java
public enum OrderStatus {
    CREATED,     // 0
    PAID,        // 1
    CANCELLED    // 2
}
```

A new version adds a review step:

```java
public enum OrderStatus {
    CREATED,     // 0
    REVIEWING,   // 1
    PAID,        // 2
    CANCELLED    // 3
}
```

Reconciliation table for previously stored data:

| Old DB Value | Meaning When Written | New Version Reads As |
| --- | --- | --- |
| 0 | `CREATED` | `CREATED` |
| 1 | `PAID` | `REVIEWING` |
| 2 | `CANCELLED` | `PAID` |

Values 0, 1, and 2 remain valid ordinals of the new enum. The handler reads them cleanly, yet cancelled orders are interpreted as paid.

The old schema's `CHECK (status_ordinal IN (0, 1, 2))` does not detect the semantic corruption when reading these rows. If new code writes `CANCELLED` with ordinal 3, the old schema may reject it; relaxing `CHECK` to permit 3 still leaves the old numbers' meanings broken.

A seemingly minor enum edit has become a data-format change.

## 7. Swapping, Deleting, and Appending Have Different Consequences

| Change | What Can Happen to Data |
| --- | --- |
| Swap two constants | Affected numbers swap meaning while staying in valid range |
| Insert constant at start/middle | Positions after the insertion point shift |
| Delete constant in middle | Some values shift meaning; some may fall out of range |
| Delete last constant | Rows holding the final ordinal lose any constant to map to |
| Append constant at end | Old values keep positions, yet new values may be unreadable by older versions |
| Rename constant, keep position | Ordinal stays unchanged; still evaluate semantics and other contracts |

### 7.1. Deleting in the middle can both corrupt meaning and throw errors

Initially `CREATED, PAID, CANCELLED`, then removing `PAID` leaves `CREATED, CANCELLED`:

```text
DB 1 previously PAID → now becomes CANCELLED.
DB 2 previously CANCELLED → position 2 no longer exists.
```

There is not even a single uniform failure mode across rows after the change.

### 7.2. Appending at the end does not guarantee bidirectional compatibility

Adding `SHIPPED` at the end preserves old ordinals 0, 1, and 2. New code reading old data matches by position.

However, if new code writes ordinal 3, an older instance with only three constants has no way to read that position. Rolling deployments, background jobs, consumers, or rolled-back versions can still fail.

Thus, "appending at the end does not alter old data" does not equal "the entire system is compatible across all versions."

### 7.3. Renaming leaves ordinal unchanged yet may alter meaning

An unchanged ordinal does not prove the business state stayed the same. Renaming `PAID` to another name while also changing how the status is handled can be a semantic migration even though the number did not change.

In addition, JSON, messages, logs, or APIs may use the enum name. A change safe for an ordinal column is not necessarily safe for those contracts.

## 8. Risks When Multiple Versions Run Concurrently

Suppose version A uses the old position table and version B uses the table with `REVIEWING` in the middle.

```text
Version A writes PAID = 1.
Version B reads 1 as REVIEWING.

Version B writes PAID = 2.
Version A reads 2 as CANCELLED.
```

Both can run SQL successfully. A transaction only ensures its operations according to DB mechanics; it does not reconcile two Java processes operating with mismatched ordinal tables.

Nor can this be fixed by simply clearing a cache. Caching may be an aspect to manage after data changes, yet the write–read contract mismatch persists even when reading straight from the DB.

Before changing formats, identify all readers and writers:

- Application instances still running the old version.
- Batch jobs, crons, and operational tools.
- Other services or consumers sharing the data.
- Reporting scripts, import/export, and backup restoration data.
- Ability to roll back the application after new data has been written.

Ordinal is part of a shared storage contract, not just a private detail inside one enum file.

## 9. Out-of-Range Values and Null

### 9.1. Numbers without a matching constant

If the current enum has three constants, numbers such as -1 or 99 have no valid position. The handler should not be expected to find a closest status.

A clear read error is usually far easier to diagnose than silently converting an unrecognized code into a status with strong business consequences like `PAID`.

However, do not rely on out-of-range errors as full protection: number 1 may stay within range while having changed meaning after reordering.

### 9.2. Null is not ordinal 0

For nullable columns, SQL NULL must be distinguished from 0 representing the first constant. When reading integers over JDBC, checking null state is a vital part of the handler; never write a converter that calls `getInt()` and blindly takes index 0 for a null value.

When writing null, `jdbcType=INTEGER` helps tell the driver the column's null type. `NOT NULL` columns in the example still require validation/constraints; the handler does not bypass the schema.

Do not use `CREATED` as a fallback for every null or invalid code if business logic must distinguish an unset status from a real status.

## 10. Why Can a Same-Version Write–Read Test Miss the Bug?

After inserting `REVIEWING`, the new code can:

```text
Write PAID → 2.
Read back 2 → PAID.
```

The round-trip test passes because both write and read sides use the new ordinal table. Yet legacy data with `2 = CANCELLED` is still misread as `PAID`.

Therefore, two test groups are needed:

| Group | What Does It Protect? |
| --- | --- |
| Write–read in current version | Both handler directions and JDBC/schema work together |
| Reading fixed numeric fixtures per old contract | Data meaning over time does not shift unexpectedly |

A fixture independent of the current enum:

```sql
INSERT INTO purchase_order (id, order_number, status_ordinal)
VALUES (100, 'ORD-100', 0);

INSERT INTO purchase_order (id, order_number, status_ordinal)
VALUES (101, 'ORD-101', 1);

INSERT INTO purchase_order (id, order_number, status_ordinal)
VALUES (102, 'ORD-102', 2);
```

Expectations per old contract:

```java
assertEquals(OrderStatus.CREATED, mapper.findById(100L).getStatus());
assertEquals(OrderStatus.PAID, mapper.findById(101L).getStatus());
assertEquals(OrderStatus.CANCELLED, mapper.findById(102L).getStatus());
```

Assertions come from the test framework, assuming Mapper and fixtures are prepared. If the fixture itself calls `.ordinal()` on the new enum to generate numbers, it shifts along with the code and hides the exact bug it needs to catch.

When ordinal is a contract that must be preserved, position assertions such as `PAID.ordinal() == 1` can also serve as an early guard against format drift. Here the number has external storage meaning beyond Java code, rather than testing an accidental implementation detail.

## 11. Alternative Representations and Trade-offs

### 11.1. Storing names with EnumTypeHandler

A string column can store:

```text
CREATED
PAID
CANCELLED
```

Reordering declarations does not change the stored name. Operators can also read the meaning more easily than 0, 1, 2.

However, renaming or removing old constants still changes the data contract when names are the representation. No handler automatically makes every enum change compatible.

### 11.2. Using business-published stable codes

Another enum can decouple codes from positions:

```java
public enum StableOrderStatus {
    CREATED(10),
    PAID(20),
    CANCELLED(90);

    private final int databaseCode;

    StableOrderStatus(int databaseCode) {
        this.databaseCode = databaseCode;
    }

    public int getDatabaseCode() {
        return databaseCode;
    }

    public static StableOrderStatus fromDatabaseCode(int code) {
        switch (code) {
            case 10: return CREATED;
            case 20: return PAID;
            case 90: return CANCELLED;
            default:
                throw new IllegalArgumentException(
                    "Unrecognized status code: " + code
                );
        }
    }
}
```

A TypeHandler for this strategy must write `getDatabaseCode()` and read via the corresponding lookup table. Using `EnumOrdinalTypeHandler` on an enum with a `databaseCode` field still stores ordinals 0, 1, 2; it does not automatically know about the code getter.

Stable codes allow reordering source code without changing stored numbers. Still, published codes must be governed: never reuse old numbers for new meanings, forbid duplicates, and define a policy for unrecognized/null codes.

### 11.3. Status tables and foreign keys

If statuses carry metadata or must be managed as data, a lookup table with stable keys may fit. The Java model should reflect real requirements; not every data-driven status set belongs hard-coded as an enum.

| Representation | Independent of Source Order? | What Still Must Be Managed |
| --- | --- | --- |
| Ordinal | No | Fixed position, version compatibility |
| Enum name | Yes | Renaming/deleting names, old strings |
| Stable code | Yes | Code table and preventing improper reuse |
| Key to status table | Yes if keys are stable | Schema, metadata, and business rules |

## 12. Migrating Ordinal Data to Stable Codes

Do not merely swap the TypeHandler and deploy. The old column has `1` meaning `PAID`; the new code handler may expect `20` for `PAID`. Changing only one side breaks the contract.

A plan must start with a verified mapping table:

```text
Old format, by the version that wrote the data:
    0 → CREATED
    1 → PAID
    2 → CANCELLED

New format:
    CREATED   → 10
    PAID      → 20
    CANCELLED → 90
```

### 12.1. Inventory before migrating

```sql
SELECT status_ordinal, COUNT(*)
FROM purchase_order
GROUP BY status_ordinal
ORDER BY status_ordinal;
```

Check whether nulls/out-of-range values exist, whether multiple versions wrote with different ordinal tables, and whether sufficient evidence exists to interpret the current numbers.

If two versions previously wrote the same number with different meanings, a numeric `CASE` alone may not recover the data. Look for version tags, event history, logs, or business records to classify rows; do not guess from current enum order.

### 12.2. Illustration of migrating through a new column

SQL example in PostgreSQL, strictly for cases where the old mapping table is confirmed:

```sql
ALTER TABLE purchase_order
ADD COLUMN status_code_v2 INTEGER;

UPDATE purchase_order
SET status_code_v2 = CASE status_ordinal
    WHEN 0 THEN 10
    WHEN 1 THEN 20
    WHEN 2 THEN 90
    ELSE NULL
END;
```

Using a new column preserves the old representation during reconciliation. The `ELSE NULL` branch is not a final policy for unrecognized data; it surfaces rows requiring resolution before enforcing the new contract.

Verify correlation:

```sql
SELECT status_ordinal, status_code_v2, COUNT(*)
FROM purchase_order
GROUP BY status_ordinal, status_code_v2
ORDER BY status_ordinal, status_code_v2;
```

Only after reconciling and resolving invalid data should you add `NOT NULL`/`CHECK` constraints for the new format according to the migration procedure.

### 12.3. Coordinating application and data

Strategies can include a write-freeze maintenance window or expand–migrate–contract with a new column. Choices must consider data volume, locking/transactions, and multi-version operation.

Clearly define:

- Which version reads which column at each phase.
- Whether dual writes occur and how both columns stay consistent.
- When backfill completes and is reconciled.
- When writing new statuses not understood by old versions begins.
- Whether rolling back app code can still read migrated data.
- When the old column/handler can be dropped.

Do not rerun an ordinal migration on a column already converted to codes as if the data were still ordinals. Each step needs an explicit state and applicability condition.

## 13. When a System Must Continue Using Ordinals

An existing system may not migrate immediately. In that case, treat the position table as a storage contract:

- Publish and test the stored ordinals.
- Never reorder or insert constants in the middle arbitrarily.
- Never delete an old constant while data still uses its position; deprecate writing it through a clear process if needed.
- If appending at the end, evaluate how older versions read the new data.
- Never reuse an old position for a new meaning.
- Maintain historical data fixtures and check all other readers/writers.

These measures manage the contract intentionally; they do not remove the coupling between source order and stored data.

You do not have to migrate every system to another representation during a small fix. However, any edit to an ordinal-stored enum must be reviewed as a data change, not merely code presentation tidying.

## 14. Recommended Test Matrix

The cases below are application testing guidelines, not commands already executed in this lesson.

| Case | What to Confirm |
| --- | --- |
| Write each valid constant | DB receives the exact number per contract |
| Read fixed numeric fixtures | Preserves historical data meaning |
| Null when permitted | Not turned into constant at position 0 |
| Negative or out-of-range numbers | Error/reaction matches policy |
| Insertion/reordering in a test branch | Compatibility checks catch semantic drift |
| Appending at end | New-reads-old and old-reads-new evaluated separately |
| Changing handler for one enum | Write/read paths apply the right strategy consistently |
| Changing global default | Other enums do not change format unexpectedly |
| Migration | Full row counts, exact old–new pairs, zero unresolved rows |
| Rollback/rolling deployment | No two conflicting ordinal tables writing to one column |

A `CHECK` constraint can block out-of-range values, yet does not prove `1` still means `PAID`. Tests must state semantic expectations independently of the current enum's ordinal table.

A round-trip test does not cover migration either. Verify data existing before new code runs, and new values that old code might still encounter.

## 15. Diagnosis Workflow for Misread Statuses

1. Identify whether the column stores ordinal, enum name, or custom code.
2. Inspect the actual handler on both write placeholders and read `resultMap`/registrations.
3. List enum orderings across past and currently running versions.
4. Inspect raw numbers in the DB, not just JSON produced after the enum is constructed.
5. Reconcile that data with the contract table at the time of writing.
6. Separate out-of-range numbers from in-range numbers whose meaning shifted.
7. Assess blast radius across caches, messages, reports, and business actions.
8. Pick data/code remediation based on evidence of the write source.

Do not fix by shuffling the enum until a few rows "look right" without inventorying the whole dataset and other writers. An order that makes one group of rows right can break another group.

## 16. Practice Exercises

### Exercise 1: compute the ordinal table

Given enum `NEW, APPROVED, REJECTED`, write the stored value for each constant. Then insert `REVIEWING` at the second position and trace how new code reads old numbers 0, 1, 2.

### Exercise 2: round-trip still passes

Design a case where write–read within the new enum succeeds, yet an old numeric fixture is misread. Explain why the two cases verify different contracts.

### Exercise 3: multi-version compatibility

A new version only appends a constant at the end. Analyze separately old data read by new code, new data read by old code, and rollback capability. List conditions to satisfy before starting to write the new ordinal.

### Exercise 4: independent numeric codes

Create an enum with codes 10, 20, 90. Describe the write/read directions of a TypeHandler for those codes and explain why `EnumOrdinalTypeHandler` does not use the code getter.

### Exercise 5: evidence-based migration

Build a conversion table from old ordinals to new codes, ways to find unrecognized data, and reconciliation checks before switching the application to read the new column. Identify extra information needed if multiple enum orders previously wrote data.

## 17. Key Takeaways

`EnumOrdinalTypeHandler` stores the zero-based declaration position and reads by position in the running enum. Changing declaration order can alter the meaning of existing data without causing SQL type or syntax errors.

Manage ordinals as a data contract, test with fixed numeric fixtures, and evaluate both old-reads-new and new-reads-old. When independence from source order is needed, choose a stable representation and migrate data and configuration under a coordinated plan.
