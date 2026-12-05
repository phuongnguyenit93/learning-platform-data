# Distinguishing null Values from UNSET Parameters

In **Apache Cassandra**, two operations that look similar at the Java layer carry very different meanings when writing data: **binding `null`** and **leaving a parameter `UNSET`**. With prepared statements, this choice determines whether a column's value is **deleted** or **left untouched**.

This distinction becomes especially critical when a **Spring Data Cassandra** application implements partial update (`PATCH`) APIs, uses `CqlSession` with prepared statements, or combines repositories/`CassandraTemplate` with custom CQL operations. A minor mistake in binding can unexpectedly wipe out existing column data, generate tombstones, or fail to apply the intended update.

This lesson belongs to the **Prepared statement** chapter. We will distinguish the three states (*concrete value, null, and UNSET*), explain their impact in `INSERT`/`UPDATE`, demonstrate the Cassandra Java Driver 4 API, design a `PATCH` request contract, and verify actual behavior on a Cassandra table.

> **Key message:** For a regular data column in a Cassandra mutation, a **concrete value** writes that value, **`null`** typically deletes the value using a tombstone, and **`UNSET`** means *do not apply any write to that column*. `UNSET` is not a value stored in the database.

## 1. Why distinguish all three states?

Suppose an order details table currently holds:

| tenant_id | order_id | status | delivery_note |
| --- | --- | --- | --- |
| `t1` | `o1` | `PENDING` | `Deliver after 18:00` |

The service receives a request to "only update status to `PAID`." There are three possible interpretations for `delivery_note`:

1. **Preserve:** the client did not provide `delivery_note`, so after the update it remains `Deliver after 18:00`.
2. **Clear:** the client explicitly sent `delivery_note: null` intending to remove the note.
3. **Replace value:** the client sent `delivery_note: "Deliver before 20:00"`.

If the code does not distinguish an *absent field* from a *present field with value null*, both of the first two cases collapse into a Java `null`. Binding `null` into a Cassandra prepared statement would **delete the note even when the client only meant to update the status**.

### Semantics table to remember

| Bound value state | Effect on an existing regular column | Example |
| --- | --- | --- |
| **Concrete value** | Writes/overwrites per Cassandra semantics | `"PAID"`, `125000.00` |
| **`null`** | Deletes the column's value at the write timestamp, typically creating a tombstone | Clear `delivery_note` |
| **`UNSET`** | Omits the column from the mutation; leaves the existing value intact | Preserve `delivery_note` |

This table describes **write parameters of prepared statements** in standard cases. `NULL` in read queries, primary key fields, LWT conditions, collections, or special parameters has its own constraints. Never assume `UNSET` can be used in every CQL position.

## 2. Sample CQL schema and initial data

We will use a table designed to read and write by order identifier:

```sql
CREATE TABLE IF NOT EXISTS orders_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    delivery_note text,
    total_amount decimal,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

In this table:

- `(tenant_id, order_id)` is the **composite partition key**; both values must be provided when writing or querying an order.
- `status`, `delivery_note`, `total_amount`, and `updated_at` are **regular columns**.
- This table is for illustration only; `orders_ks` must already exist with a replication strategy and RF suitable for your environment.
- The key-based `UPDATE` statements below do not scan multiple partitions; picking the right key is a separate concern from binding `null` or `UNSET`.

Create test data in a dedicated learning keyspace:

```sql
INSERT INTO orders_ks.orders_by_id (
    tenant_id,
    order_id,
    status,
    delivery_note,
    total_amount,
    updated_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'PENDING',
    'Deliver after 18:00',
    125000.00,
    '2026-11-25T03:00:00Z'
);
```

Read it back:

```sql
SELECT status, delivery_note, total_amount, updated_at
FROM orders_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

In the following sections, assume the initial `delivery_note` is `Deliver after 18:00`. This prerequisite matters: when testing `UNSET`, we need a pre-existing value to prove it **remains unchanged**.

## 3. Where do prepared statements and bound statements fit?

A prepared statement is a **query template with bind markers**. For example:

```sql
UPDATE orders_ks.orders_by_id
SET status = ?, delivery_note = ?
WHERE tenant_id = ? AND order_id = ?;
```

Usage follows two steps:

1. **Prepare:** the driver sends/registers the CQL template and receives metadata for the bind variables.
2. **Bind + execute:** on each execution, the application supplies values or an `UNSET` signal for valid positions, then executes a bound statement.

```mermaid
flowchart TD
    A["CQL with ? placeholders"] --> B["CqlSession.prepare(...)"]
    B --> C["Reusable PreparedStatement"]
    C --> D["BoundStatementBuilder"]
    D --> E{"Value for regular column?"}
    E -->|"Has data"| F["setString / setBigDecimal / ..."]
    E -->|"Clear"| G["setToNull(index)"]
    E -->|"Unchanged"| H["unset(index)"]
    F --> I["BoundStatement"]
    G --> I
    H --> I
    I --> J["session.execute(...)"]
    J --> K["Cassandra applies mutation"]
```

**`null` and `UNSET` are not distinguished by Java variable names**. They are two **binding states** that the driver can represent for a prepared statement parameter. The examples below use the **DataStax/Apache Cassandra Java Driver 4** API commonly paired with Spring Boot 3.x / modern Spring Data Cassandra.

### Bind markers are data, not CQL structure

Prepared statements are safer than concatenating user data directly into CQL strings. However, bind markers are intended primarily for **values**: do not expect `?` to replace a table name, column name, or arbitrary `ORDER BY` clause. Structural choices must be validated against an approved list in code.

## 4. Java Driver 4: binding values, null, and UNSET

The code below demonstrates all three behaviors on the exact same statement:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatementBuilder;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderPatchWriter {

    private static final String UPDATE_CQL = """
        UPDATE orders_ks.orders_by_id
        SET status = ?, delivery_note = ?
        WHERE tenant_id = ? AND order_id = ?
        """;

    private final CqlSession session;
    private final PreparedStatement update;

    public OrderPatchWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare(UPDATE_CQL);
    }

    public void changeStatusWithoutTouchingNote(
            UUID tenantId,
            UUID orderId,
            String newStatus) {

        BoundStatementBuilder b = update.boundStatementBuilder();

        b.setString(0, newStatus); // Write new value for status.
        b.unset(1);                // Preserve delivery_note.
        b.setUuid(2, tenantId);    // Partition key: required.
        b.setUuid(3, orderId);     // Partition key: required.

        BoundStatement statement = b.build();
        session.execute(statement);
    }

    public void changeStatusAndClearNote(
            UUID tenantId,
            UUID orderId,
            String newStatus) {

        BoundStatementBuilder b = update.boundStatementBuilder();

        b.setString(0, newStatus);
        b.setToNull(1);            // Clear delivery_note.
        b.setUuid(2, tenantId);
        b.setUuid(3, orderId);

        session.execute(b.build());
    }

    public void changeStatusAndSetNote(
            UUID tenantId,
            UUID orderId,
            String newStatus,
            String newNote) {

        BoundStatementBuilder b = update.boundStatementBuilder();

        b.setString(0, newStatus);
        b.setString(1, newNote);   // Write new value.
        b.setUuid(2, tenantId);
        b.setUuid(3, orderId);

        session.execute(b.build());
    }
}
```

**Positions are 0-indexed**, matching the order of `?` bind markers in the CQL statement:

| Index | Column/position | When binding |
| --- | --- | --- |
| `0` | `status = ?` | New status value |
| `1` | `delivery_note = ?` | `setString`, `setToNull`, or `unset` |
| `2` | `tenant_id = ?` | Required key UUID |
| `3` | `order_id = ?` | Required key UUID |

In real code, prefer named bind markers or a clean abstraction to reduce ordering mistakes in long statements, while verifying prepared statement metadata. Never reorder `?` in CQL without updating the binding code.

### Expected outcomes

Assuming initial data is `PENDING / Deliver after 18:00`:

| Method called | `status` after write | `delivery_note` after write |
| --- | --- | --- |
| `changeStatusWithoutTouchingNote(..., "PAID")` | `PAID` | **Keeps `Deliver after 18:00`** |
| `changeStatusAndClearNote(..., "PAID")` | `PAID` | **No longer has a value** |
| `changeStatusAndSetNote(..., "PAID", "Deliver before 20:00")` | `PAID` | **`Deliver before 20:00`** |

Each row in the table represents an **independent scenario starting from the initial data**. If you run all three commands sequentially, the final state depends on mutation order and timestamps, not three states coexisting simultaneously.

### Why reuse PreparedStatement?

One `PreparedStatement` can be reused to build many bound statements. There is no need to call `session.prepare(UPDATE_CQL)` for every order. The driver typically caches prepared statements and handles certain re-prepare scenarios internally, yet **application code should still centralize management of stable query templates**.

Each call must build and bind fresh state as intended. Avoid sharing a mutable `BoundStatementBuilder` across threads, as one request's binding logic would corrupt another's.

## 5. What does `null` mean when writing a column in Cassandra?

In a standard mutation, updating a column with `null` corresponds to **deleting the column's value**, with deletion metadata tracked by Cassandra. Direct CQL example:

```sql
UPDATE orders_ks.orders_by_id
SET delivery_note = null
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

The equivalent when using a bind marker in CQL is `setToNull(index)`.

### What is a tombstone?

Cassandra replicates data across multiple replicas. When a column is deleted, merely erasing bytes locally on one replica is insufficient: an offline replica might still hold the old value and cause it to resurrect during synchronization.

Therefore, Cassandra uses **tombstones**—distributed deletion markers. Tombstones participate in replica reconciliation, reads, and compaction; when they are purged from storage depends on system policies and safety conditions.

```text
Before mutation:
  delivery_note = "Deliver after 18:00"

Bind null:
  delivery_note -> deletion marker / tombstone

Application read:
  delivery_note -> no value (typically reads as null)

Storage:
  tombstone may persist until cleanup conditions are satisfied
```

Implications:

- Deleting a column is not "updating the string to empty."
- `SELECT` returning `null` does not prove no physical tombstone exists.
- Generating excessive tombstones—especially by repeatedly writing `null` to columns unnecessarily—can degrade reads and compaction.
- Stale tombstones and converging slow replicas carry specific operational constraints; never blindly shorten tombstone grace periods or alter repair policies without evaluating the cluster.

### Null is different from empty strings and empty collections

| Java value / intent | Desired meaning | Do not equate with |
| --- | --- | --- |
| `""` | Write an empty string, if the CQL type supports it | Not deleting the column |
| `"Deliver before 20:00"` | Write a new value | Not preserving the old value |
| `null` bound to `delivery_note` | Delete the column | Not UNSET |
| `UNSET` bound to `delivery_note` | Do not update the column | Not an empty string |
| `Set.of()` | Empty collection value, if operation/schema permits | Not automatically the same as delete or UNSET |

With collections, UDTs, counters, or special types, exact semantics also depend on statement kind and binding style. Test against your actual schema rather than generalizing from a `text` column example.

## 6. What does UNSET actually mean?

`UNSET` is a **bound variable** state indicating that the application **is not supplying an update value** for that parameter. In a supported mutation, Cassandra skips that assignment.

Returning to the statement:

```sql
UPDATE orders_ks.orders_by_id
SET status = ?, delivery_note = ?
WHERE tenant_id = ? AND order_id = ?;
```

If we bind:

```text
?0 = "PAID"
?1 = UNSET
?2 = tenant UUID
?3 = order UUID
```

then the intended effect is equivalent to **updating only status**, without touching `delivery_note`.

**This is a conceptual representation of bound values, not valid CQL syntax to paste into `cqlsh`.** `UNSET` is a driver-supplied bind state; you should not write `SET delivery_note = UNSET` in regular CQL thinking it is a stored literal.

### UNSET creates no new data for that column

- If the column previously had a value, `UNSET` **preserves** that value.
- If the column previously had no value, `UNSET` **does not create a value**.
- If the column previously had a TTL, `UNSET` does **not** refresh that column's TTL.
- If the column previously had a tombstone, `UNSET` does **not** "restore" the old value.
- Other columns in the same statement that do have bound values are processed normally per CQL.

This is not a "read first and rewrite the old value" operation: Cassandra simply **skips writing a mutation for the UNSET column**. Thus, there is no need to read `delivery_note` just to feed the same string back into `UPDATE` when the client did not change it.

## 7. Three states in a PATCH API: absent, null, value

A JSON request typically takes three forms:

**Field omitted:**

```json
{
  "status": "PAID"
}
```

**Explicitly passing null:**

```json
{
  "status": "PAID",
  "deliveryNote": null
}
```

**Passing a value:**

```json
{
  "status": "PAID",
  "deliveryNote": "Deliver before 20:00"
}
```

For the same `deliveryNote` field, the PATCH contract defined in this lesson maps as follows:

| JSON | Domain state | Driver bind |
| --- | --- | --- |
| `deliveryNote` omitted | Do not touch note | `unset(1)` |
| `"deliveryNote": null` present | Clear note | `setToNull(1)` |
| `"deliveryNote": "..."` present | Replace note | `setString(1, "...")` |

**Important:** This is an **application-chosen PATCH contract**; not all HTTP PATCH endpoints share these semantics. Document your API contract clearly; JSON Merge Patch is one reference model, whereas JSON Patch represents operations differently.

### Why a plain String DTO causes bugs

Example:

```java
public record UpdateOrderRequest(
    String status,
    String deliveryNote
) {}
```

If the JSON deserializer assigns `deliveryNote == null` both when the field is **absent** and when the field is **explicitly null**, the service **loses the information needed** to choose between `unset(1)` and `setToNull(1)`.

You cannot fix this bug by writing:

```java
if (request.deliveryNote() == null) {
    builder.setToNull(1);
}
```

Because that code accidentally interprets *did not send a note* as *delete the note*.

Retain a **presence flag** or design a three-state representation right at the request parsing layer.

## 8. Three-state PATCH implementation pattern in Java

A simple structure for a Java 17 service:

```java
public record PatchField<T>(
    boolean provided,
    T value
) {
    public static <T> PatchField<T> absent() {
        return new PatchField<>(false, null);
    }

    public static <T> PatchField<T> present(T value) {
        return new PatchField<>(true, value);
    }
}
```

Here:

- `PatchField.absent()` corresponds to **field omitted from the request**.
- `PatchField.present(null)` corresponds to **field present with explicit null**.
- `PatchField.present("...")` corresponds to **field present with a value**.

Do not use a plain `Optional<String>` to represent all three states if your serializer/parser collapses both absent and explicit null into `Optional.empty()`.

### JSON parser preserving field presence

Example using Jackson `JsonNode` (authentication/authorization and JSON type checks must still be enforced by the service):

```java
import com.fasterxml.jackson.databind.JsonNode;

public PatchField<String> readDeliveryNote(JsonNode body) {
    if (!body.has("deliveryNote")) {
        return PatchField.absent();
    }

    JsonNode node = body.get("deliveryNote");

    if (node.isNull()) {
        return PatchField.present(null);
    }

    if (!node.isTextual()) {
        throw new IllegalArgumentException(
            "deliveryNote must be string or null"
        );
    }

    return PatchField.present(node.textValue());
}
```

Distinguish **missing field**, **null field**, **valued field**, and **wrong-type field**. Never automatically coerce arbitrary types (numbers, booleans, objects) with `asText()` into strings if the API contract requires a string.

### Binding PATCH with a prepared statement

Suppose `status` is required while `deliveryNote` is partially updated:

```java
public void patchOrder(
        UUID tenantId,
        UUID orderId,
        String status,
        PatchField<String> note) {

    if (tenantId == null || orderId == null) {
        throw new IllegalArgumentException("Missing order identity");
    }
    if (status == null) {
        throw new IllegalArgumentException("Missing status");
    }

    BoundStatementBuilder b = update.boundStatementBuilder();

    b.setString(0, status);

    if (!note.provided()) {
        b.unset(1);
    } else if (note.value() == null) {
        b.setToNull(1);
    } else {
        b.setString(1, note.value());
    }

    b.setUuid(2, tenantId);
    b.setUuid(3, orderId);

    session.execute(b.build());
}
```

This is an **illustrative method inside `OrderPatchWriter`** from the earlier section, where `update` and `session` are already declared. In production code, add proper authorization, validation, timeouts, execution-result checks, and error handling.

### What if every optional field is absent?

A request that modifies no columns should be handled explicitly at the API layer. You can return `204 No Content` / a no-op response per contract, or reject empty requests. Avoid blindly executing an `UPDATE` where every regular column is `UNSET`, as that can produce pointless queries, version-dependent behavior, or unnecessary overhead.

## 9. UNSET and null in INSERT

In Cassandra, `INSERT` generally acts as an **upsert** by primary key. Hence parameter states matter not only in `UPDATE` but also when `INSERT`ing into an existing key.

Prepared CQL example:

```sql
INSERT INTO orders_ks.orders_by_id (
    tenant_id, order_id, status, delivery_note
) VALUES (?, ?, ?, ?);
```

Suppose the key already has `status = 'PENDING'` and `delivery_note = 'Deliver after 18:00'`:

| Bind status | Bind note | Expected effect |
| --- | --- | --- |
| `"PAID"` | `UNSET` | Writes new status, **preserves old note** |
| `"PAID"` | `null` | Writes new status, **clears note** |
| `"PAID"` | `"Deliver before 20:00"` | Writes both new values |

If the key **does not yet exist**, an `UNSET` field is not written as a cell; on read, that column has no value. Binding `null` causes Cassandra to record a deletion at the write timestamp, potentially creating a tombstone—which differs from writing no cell at all.

**Do not rely on default INSERT upsert semantics to enforce "order must not already exist."** If you require insert-only-if-absent, evaluate `IF NOT EXISTS` and LWT per business requirements.

## 10. Positions where UNSET cannot be used to "skip"

`UNSET` is useful for **value parameters in mutations**, not as a trick to make arbitrary query conditions optional.

| Parameter position | Can it be UNSET? | Reason |
| --- | --- | --- |
| Regular column in `UPDATE SET col = ?` | **Yes**, to skip updating the column | Main behavior covered in this lesson |
| Regular column in `INSERT (...col...) VALUES (...?...)` | **Yes**, to omit the column value | Writes no cell for that column |
| `tenant_id = ?` in update `WHERE` | **No** | Required partition key to locate the row |
| `order_id = ?` as partition key component | **No** | Primary key cannot be null/unset |
| Filter condition `SELECT ... WHERE status = ?` | **Do not use UNSET to make filters optional** | Design an appropriate query or separate read model |
| LWT condition `IF ... = ?` | **Do not use to "skip" condition** | Conditional mutations must express valid constraints |
| Table/column name placeholder | **Not applicable** | Table/column names are CQL structure, not bindable data |

Likewise, **neither `null` nor `UNSET` may be used to produce a null primary key** in a Cassandra mutation. Errors like "invalid null/unset value for primary key" cannot be solved by increasing timeouts.

### Do not use UNSET to bypass query-driven table design

An API allowing `customer_id` to be omitted does not mean you can write:

```sql
SELECT *
FROM orders_ks.orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_month = ?;
```

and bind `UNSET` for `customer_id`. Cassandra queries require an access path matching the partition key and CQL rules. If different filters correspond to different read patterns, design dedicated read models or **separate valid queries** for each access pattern.

## 11. Impact on TTL and write timestamps

A Cassandra write carries a timestamp and may apply a TTL to written values. `null` and `UNSET` do not have the same impact on existing data.

Suppose `delivery_note` was previously written with a 24-hour TTL:

- Binding **`UNSET`** for `delivery_note` in another `UPDATE` does not refresh the note column's TTL or timestamp.
- Binding a **new value** creates a new mutation for the column; TTL applies according to the statement/write options.
- Binding **`null`** deletes the column; this is not "letting the old TTL keep counting down" in the way `UNSET` does.

CQL example with TTL:

```sql
UPDATE orders_ks.orders_by_id
USING TTL 3600
SET status = ?, delivery_note = ?
WHERE tenant_id = ? AND order_id = ?;
```

When `delivery_note = UNSET` is bound, the note column is not refreshed just because the statement carries a TTL. `status`, being written, receives the TTL according to the request's syntax and rules.

**Note:** TTL, timestamps, batches, counters, and collection types each have version-specific nuances in Cassandra. Do not assume from a `text` column example that all types behave identically. Avoid setting explicit write timestamps arbitrarily without understanding timestamp-based conflict resolution.

### Why shouldn't you "read and rewrite" an unchanged column?

An inefficient way to implement `PATCH` is:

1. Read the current `delivery_note`.
2. If the client omitted the note, copy the read value into `UPDATE`.
3. Write both `status` and `delivery_note`.

This approach has several flaws:

- Adds an unnecessary read round-trip.
- Increases write amplification.
- Can accidentally **refresh the TTL** of the note column if the statement uses a new TTL.
- Can overwrite a concurrent update made by another request between the read and the write.

Using `UNSET` for unchanged columns avoids mutating that column. However, it does not resolve conflicts when **two requests modify the same column concurrently**.

## 12. Issues when using Spring Data Cassandra repositories and CassandraTemplate

The `UNSET` mechanism described above is a **Java Driver bound-statement signal**. APIs like `repository.save(...)`, `CassandraTemplate.insert(...)`, and `CassandraTemplate.update(...)` have their own mapping and statement-building layers.

Java entity example:

```java
@Table("orders_by_id")
public class OrderById {

    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("delivery_note")
    private String deliveryNote;

    // Constructors and accessors omitted.
}
```

If a service constructs a new object setting only `status` and calls:

```java
repository.save(partialEntity);
```

**Do not assume `null` properties on the entity automatically behave like `UNSET`**. Actual behavior depends on the operation type, metadata, Spring Data Cassandra version, null-writing settings, and how the statement is generated.

Different cases to distinguish:

- The framework might **ignore a null property** in certain write paths or configurations.
- The framework might bind **null** in other write paths, deleting the column.
- A partial entity missing fields also risks unintended handling of other properties.
- Repository `save` is not an out-of-the-box three-state PATCH API.

Therefore, to implement a PATCH endpoint with strict "absent = preserve, null = delete" semantics, **verify the actual CQL/bindings generated** or use a prepared statement/operation capable of expressing all three states. Never blindly assume switching from a repository to `CassandraTemplate` gives you the null semantics you expect.

### CassandraTemplate and selective column updates

`CassandraTemplate` provides higher-level query/update APIs than the raw driver. For selective updates, a service can construct an `Update` containing **only the columns that actually changed**, instead of creating a partial entity and saving the whole object.

Idea:

```text
Request omits deliveryNote:
  Build update with only SET status = ...

Request has deliveryNote = null:
  Build update with note deletion per supported API/CQL

Request has deliveryNote = "abc":
  Build update with SET delivery_note = "abc"
```

Verify the **null-update semantics** of `Update` in your specific Spring Data Cassandra version; never assume `set("delivery_note", null)` covers every case without testing.

When you need full control over driver binding, using `CqlSession` and prepared statements directly can be easier to reason about. Still, keep consistent session, timeout, consistency level, auth, and monitoring management with the rest of your Spring application.

## 13. UNSET, LWT/CAS, and concurrent updates

Suppose two requests modify the same order concurrently:

- Request A: `status = PAID`, `delivery_note = UNSET`.
- Request B: `status = CANCELLED`, `delivery_note = UNSET`.

Both only write the `status` column. `UNSET` ensures **the note stays untouched**, yet it **does not resolve contention on `status`**. Cassandra resolves mutations using timestamps and conflict resolution rules; client execution order does not imply a business transaction.

If the requirement is "transition from PENDING to PAID only if currently PENDING," consider a conditional update:

```sql
UPDATE orders_ks.orders_by_id
SET status = ?
WHERE tenant_id = ? AND order_id = ?
IF status = 'PENDING';
```

This is an **LWT/CAS** example: the `[applied]` result must be checked, and conditional operations carry their own latency costs and constraints. `UNSET` does not replace `IF status = ...`.

### When do you need LWT?

| Requirement | Approach |
| --- | --- |
| Add a new note without touching status | `UNSET` status, write note |
| Clear note while preserving status | `setToNull` note, `UNSET` status |
| Change status only if old value matches a condition | Conditional update / LWT |
| Multiple requests concurrently updating status | Design conflict policy, CAS, or event-sourced model |
| Update multiple read models for one business event | Reconciliation / idempotency; do not assume SQL transactions |
| Skip writing when client omits a field | PATCH model tracking presence + `UNSET` / omitted assignment |

LWT can enforce stronger preconditions on eligible mutations, but it does not give multi-partition or multi-table operations relational rollback and snapshot isolation.

## 14. UNSET and NULL inside a CQL BATCH

A CQL batch can hold multiple bound statements. For a mutation inside a batch:

- A regular column bound as `UNSET` still means skipping that column.
- Binding `null` still produces the corresponding deletion.
- Batch type (logged vs. unlogged) does not make these two states synonymous.

However, **batches are not a universal fix for atomicity or performance**. Logged batches use a batchlog with specific guarantees around applying mutations; batches do not provide multi-partition SQL transaction isolation. Unlogged batches spanning multiple partitions carry different risks and costs.

When writing multiple entities, never build a giant batch just to "bundle PATCH fields." Evaluate partition keys, partition count, consistency targets, payload size, and retry/idempotency strategies.

## 15. Observing data after an update: why SELECT returning null isn't the whole story

Suppose after binding `null` we run:

```sql
SELECT delivery_note
FROM orders_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

The read typically shows **`null` / no value**. Yet the same read output can occur if the column was never written or its TTL expired.

Therefore:

- `SELECT delivery_note` **alone is not enough** to prove a physical tombstone exists.
- To prove `UNSET` preserves a column, **seed an initial value**, execute the update, read back, and compare.
- To inspect effects on TTL/write time of a live column, you can inspect `TTL(delivery_note)` and `WRITETIME(delivery_note)` where query and column type allow. They are not a universal tool to distinguish every absent/tombstone state across all versions.
- To evaluate tombstones operationally, rely on metrics, tracing, and administrative tooling. Never interpret an absent read value as "storage was immediately freed."

A proper test plan verifies **before/after effects**, not merely that `execute` completed without error.

## 16. Integration testing: three scenarios you cannot skip

Run the following tests on a **dedicated test keyspace** with the `orders_by_id` table and explicit test data. Never test note deletion against production orders.

### Test A — UNSET preserves the old value

1. Seed row: `status=PENDING`, `delivery_note=Deliver after 18:00`.
2. Prepare statement updating `status` and `delivery_note`.
3. Bind `status=PAID`, `delivery_note=UNSET`.
4. Bind full `tenant_id`, `order_id`; execute.
5. Read back using the CL configured for the test.

**Expected:** `status=PAID`; `delivery_note=Deliver after 18:00`.

### Test B — null deletes the value

1. Re-seed row with initial note.
2. Bind `status=PAID`, `delivery_note=null` via `setToNull(1)`.
3. Execute and read back.

**Expected:** `status=PAID`; `delivery_note` has no value on read. Do not assert "the tombstone vanished from disk," as that misrepresents Cassandra's deletion lifecycle.

### Test C — a new value overwrites

1. Re-seed row with initial note.
2. Bind `status=PAID`, `delivery_note="Deliver before 20:00"` via `setString(1, ...)`.
3. Execute and read back.

**Expected:** both columns reflect the new values.

### Abbreviated Java test example

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;

import org.junit.jupiter.api.Test;

class OrderPatchWriterIntegrationTest {

    // Assumes session, writer, seed/read helpers, and test keyspace exist.

    @Test
    void unsetShouldPreserveExistingNote() {
        UUID tenantId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        seedOrder(tenantId, orderId, "PENDING", "Deliver after 18:00");

        writer.changeStatusWithoutTouchingNote(
            tenantId, orderId, "PAID"
        );

        OrderSnapshot after = readOrder(tenantId, orderId);

        assertEquals("PAID", after.status());
        assertEquals("Deliver after 18:00", after.deliveryNote());
    }
}
```

`seedOrder`, `readOrder`, `OrderSnapshot`, and fixture fields are helpers **defined by the test project**; this is not a standalone runnable JUnit class without setup. In production-like tests, use a CL matching your RF and account for sequential requests, timestamps, TTLs, and replica convergence to avoid false conclusions from weak tests.

### A useful test matrix

| Initial data | Bind status | Bind note | After write: status | After write: note |
| --- | --- | --- | --- | --- |
| `PENDING / "A"` | `PAID` | `UNSET` | `PAID` | `"A"` |
| `PENDING / "A"` | `PAID` | `null` | `PAID` | No value |
| `PENDING / "A"` | `PAID` | `"B"` | `PAID` | `"B"` |
| `PENDING / null` | `PAID` | `UNSET` | `PAID` | Still no value |
| `PENDING / "A"` | `UNSET` | `"B"` | `PENDING` | `"B"` |
| `PENDING / "A"` | `UNSET` | `UNSET` | Should not send no-op | Should not send no-op |

Rows are independent and re-seeded before each run. The all-UNSET case is noted as an **API design warning**, not an assertion that every Cassandra version handles an all-UNSET update identically.

## 17. Testing missing states in JSON

Test not only the driver, but also request decoding:

| JSON request | `body.has("deliveryNote")` | Domain value | Action |
| --- | --- | --- | --- |
| `{"status":"PAID"}` | `false` | `PatchField.absent()` | UNSET |
| `{"status":"PAID","deliveryNote":null}` | `true` | `PatchField.present(null)` | setToNull |
| `{"status":"PAID","deliveryNote":"B"}` | `true` | `PatchField.present("B")` | setString |
| `{"status":"PAID","deliveryNote":12}` | `true` | Invalid | Reject before sending CQL |

Without these tests, your repository/driver code could be completely correct while the API still deletes data erroneously because the DTO discarded field-presence information.

## 18. Common errors and diagnostics

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Updating `status` wipes out `delivery_note` | Binding `null` for an omitted field | Track field presence and use `unset` |
| Updating note leaves old value unchanged | Accidentally binding `UNSET` instead of the value | Check marker index and PATCH branch |
| Driver throws null/unset primary key error | Key marker was never set | Validate and bind all primary key components |
| `SELECT` fails when a filter has no value | Using `UNSET` in `WHERE` | Choose a different query matching schema and read pattern |
| Data still appears after binding `null` | Reading from unconverged replica/DC or timestamp tie/race | Check CL, timestamps, and cluster health |
| Tombstones grow rapidly | Writing `null` to columns routinely even when deletion wasn't intended | Delete only when explicit; use `UNSET` for absent fields |
| A column's TTL keeps resetting | Rewriting the old value instead of `UNSET` | Avoid writing unchanged columns |
| `repository.save` mutates unexpected columns | Unclear partial/null entity semantics | Inspect mapping and generated statements; use selective updates/driver |
| Concurrent updates lose newer state | `UNSET` does not resolve contention on the same column | Concurrency policy, conditional update / LWT |
| Wrong bind order after editing CQL | `?` positions shifted | Use named binding/metadata and test every branch |
| Test runs `SELECT`, sees null, and concludes "no tombstone" | Confusing return value with storage state | Seed and verify before/after; use proper metrics |
| Increasing timeout still fails CQL | Invalid schema/key or mismatched bind type | Fix query/binding rather than masking with timeouts |

### Logging notes

Do not log full prepared statement parameters if they contain sensitive data, customer IDs, or delivery notes. For debugging, log **operation name, table name, branch state** (`VALUE`/`NULL`/`UNSET`), outcome, and latency; avoid exposing raw values. Test with synthetic data and bounded logging.

## 19. Scope of guarantees and performance

| Choice | What problem does it solve? | What does it NOT solve? |
| --- | --- | --- |
| Prepared statement | Reuses CQL structure, binds data safely and consistently | Does not fix partition key design |
| `UNSET` | Leaves columns untouched when client does not update them | Does not prevent concurrent overwrites on other columns |
| Binding `null` | Intentionally deletes a column value | Does not immediately purge data physically from all replicas |
| Consistency level | Replica/DC acknowledgment requirements | Does not turn multi-row updates into transactions |
| LWT/CAS | Conditional updates within supported scope | Does not replace full SQL transactions |
| `CassandraTemplate` | Query building and entity mapping API | Does not infer absent vs. null for arbitrary PATCH DTOs |
| Proper partition/clustering keys | Targets the right partition and ordering within it | Does not handle PATCH business rules automatically |
| Paging | Reads data incrementally | Does not alter null/UNSET behavior |

In PATCH requests, proper use of `UNSET` also avoids unnecessary mutations: skipping unchanged columns, preventing unintended TTL refreshes, and curbing tombstones caused by accidental `null` writes. Still, a table whose partition key creates a hot spot must be fixed at the query-design level; optimizing binding does not change data distribution.

## 20. Applied exercises

### Exercise 1 — preserving the note

The table has `status = 'PENDING'` and `delivery_note = 'A'`. The client sends:

```json
{"status":"PAID"}
```

**Question:** What should be bound for the two markers in `SET status = ?, delivery_note = ?`?

<details>
<summary>Suggested answer</summary>

Bind `status = "PAID"` and `delivery_note = UNSET`. Do not use `null` because the client did not ask to remove the note. All partition key markers must still be bound completely.

</details>

### Exercise 2 — explicitly deleting the note

The client sends:

```json
{"status":"PAID","deliveryNote":null}
```

**Question:** Do binding `null` and `UNSET` produce the same result?

<details>
<summary>Suggested answer</summary>

No. Binding `setToNull` for `delivery_note` performs a column deletion mutation. Binding `UNSET` preserves the existing value. Under the lesson's PATCH contract, explicit JSON `null` must map to deletion.

</details>

### Exercise 3 — missing primary key

Code prepares the statement:

```sql
UPDATE orders_ks.orders_by_id
SET status = ?
WHERE tenant_id = ? AND order_id = ?;
```

Then it binds `status = "PAID"`, full `tenant_id`, and `order_id = UNSET`.

**Question:** Can this be interpreted as "update all orders belonging to the tenant"?

<details>
<summary>Suggested answer</summary>

No. `order_id` is a required partition key component; `UNSET` does not make a `WHERE` predicate disappear. The statement is invalid for that purpose. To update multiple orders for a tenant, design an appropriate query/workflow instead of trying to use `UNSET` for keyless bulk updates.

</details>

### Exercise 4 — using repository.save with a partial entity

A service creates an entity with `status="PAID"` and `deliveryNote=null` and calls `repository.save(...)`. A developer claims "Java null will always mean UNSET."

**Question:** Is that claim safe?

<details>
<summary>Suggested answer</summary>

No. Behavior depends on the Spring Data Cassandra version, write API, mapping, and statement generation. Verify the actual CQL and bound values or use a PATCH mechanism that explicitly models all three states. Never rely on partial entities as full update payloads without verifying null-handling.

</details>

### Exercise 5 — should TTL change?

`delivery_note` was written with a TTL and has not expired. The client only wants to change `status`.

**Question:** Why might reading `delivery_note` and writing it back be suboptimal?

<details>
<summary>Suggested answer</summary>

Reading and rewriting adds extra I/O, risks overwriting a newer value written by a concurrent request, and—if the statement carries a TTL—can alter the note's expiration time. Using `UNSET` avoids creating any mutation on `delivery_note` when no change is intended.

</details>

### Exercise 6 — does UNSET prevent race conditions?

Two requests concurrently update `status` on the same order while both leave `delivery_note` as `UNSET`.

**Question:** The note is preserved, but is the order status guaranteed to follow business transition order?

<details>
<summary>Suggested answer</summary>

No. `UNSET` only avoids modifying the note column. Both `status` writes still race under Cassandra's timestamp and conflict-resolution rules. If you need "transition only from current state X," evaluate conditional updates/LWT and inspect the applied result.

</details>

## 21. Checklist for binding null and UNSET in production

- [ ] Clearly distinguish **VALUE**, **NULL**, and **UNSET** at the business layer.
- [ ] Document in the PATCH contract that **absent** differs from **explicit null**.
- [ ] Preserve field-presence info in DTOs/parsers; do not rely solely on nullable Strings.
- [ ] Reuse prepared statements, while rebinding parameters properly on every execution.
- [ ] Verify bind marker order or use appropriate named markers.
- [ ] Ensure primary key components are never null, never UNSET, and always validated.
- [ ] Use UNSET only in valid mutation positions, never to "omit" query predicates.
- [ ] Never bind null to columns the client did not intend to clear.
- [ ] Understand that null mutations can create tombstones and affect compaction/repair.
- [ ] Never rewrite unchanged column values just to fill bind markers.
- [ ] Test the difference between UNSET and null when the record **already exists**.
- [ ] Test missing-key inserts/upserts and no-op requests.
- [ ] Verify TTL/write timestamps and concurrent write conditions if relevant.
- [ ] For `repository.save`/`CassandraTemplate.update`, verify actual null-handling on your project's version.
- [ ] Do not treat UNSET as optimistic locking; consider LWT when state preconditions are required.
- [ ] Choose CL/timeouts and retries suited to RF, DC layout, and business needs.
- [ ] Write integration tests for JSON absent/null/value, invalid types, missing keys, and before/after state.
- [ ] Monitor tombstones, timeouts, and errors without logging sensitive data.
- [ ] Never run deletion tests against production records.

**Conclusion:** **`null` requests deleting the column's value**, whereas **`UNSET` requests writing nothing to that column** in supported mutations. This distinction is more than a Cassandra Java Driver API detail: it determines PATCH correctness, TTL/tombstone behavior, and your ability to preserve fields a client did not touch. With Spring Data Cassandra, design a three-state contract from request to prepared statement, verify the actual write path of repositories or `CassandraTemplate`, and validate with real data in a test environment before deploying.
