# Distinguishing Immutable Read Models from Models Used for Updates

In a MyBatis application, an object received from `SELECT` and an object passed into `UPDATE` may both contain `id`, `status`, or `version`, yet they serve two different contracts. A read model answers "what shape does current data have to serve this use case?". An update model answers "what change is the caller permitted to request, and under what conditions?".

Immutability is a property of a Java object after creation. It does not mean a database record never changes. An order can be updated many times, while each read creates its own immutable snapshot.

This lesson uses MyBatis to map results into constructors, pass update parameters via commands, and control conflicts with SQL. The goal is to write queries deliberately, keep read and write contracts clear, and avoid turning a display DTO into a full-record overwrite request.

## 1. Two Mapping Directions, Two Responsibilities

```text
Database -- SELECT / resultMap --> Immutable OrderView
                                              |
                                   display, compute, return to API

Domain request --> ChangeOrderNote --> Conditional UPDATE
                                              |
                                   affected row count
                                              |
                               re-SELECT when fresh result is needed
```

MyBatis executes the statement the application invokes. Reading an object and modifying it in Java does not automatically generate an `UPDATE` statement. Conversely, an object without setters can still supply input values to an update statement via getters.

| Aspect | Immutable read model | Model used for updates |
|---|---|---|
| Purpose | Represents query results at a point in time | Represents a requested change |
| Data source | Columns and expressions in `SELECT` | Validated input, domain context |
| Shape | May join, aggregate, rename columns | Carries only data needed for the write operation |
| Display-only fields | May include `customerName`, `totalLabel` | Typically excludes these fields |
| Control fields | May include `version` so callers know the snapshot | May include `expectedVersion` for conflict checks |
| Immutability | Should be preserved when shared or returned externally | Can also be immutable |
| Usage outcome | A snapshot, list, or projection | Updated row count, domain result, or fresh snapshot |

Do not classify by the rule "reads are immutable, writes are mutable". An immutable command preserves update intent from validation through SQL execution. If a JavaBean with setters is needed to serve a particular persistence mechanism, treat that as an internal technical choice rather than a mandatory MyBatis requirement for every `UPDATE`.

## 2. Why Not Pass a Read Snapshot Directly to Update?

Suppose an order detail screen reads the following data:

```text
id = 42
customerName = "Nguyen An"
status = "DRAFT"
note = "Deliver during business hours"
total = 1250000
version = 7
```

The user edits only `note`. While the screen is open, another process changes the total amount and increments `version` to 8.

If the application sends the entire stale snapshot into SQL like this, it can overwrite the new total with the old value:

```sql
UPDATE purchase_order
SET status = :status,
    note = :note,
    total = :total
WHERE id = :id;
```

This is conceptual SQL; an actual MyBatis mapper uses `#{...}` syntax to bind values. There are two independent problems:

1. Overly broad update scope: editing a note does not need authority to overwrite status or total.
2. No condition to detect a stale snapshot: the system cannot tell the data changed since the user read it.

Separating small commands solves the first problem. A version condition or an appropriate concurrency mechanism solves the second. Java object immutability by itself does not prevent lost updates in the database.

A read projection can also contain `customerName` from the customer table or a line count computed via `COUNT`. Those values have no automatic write-back relationship to a single table. `resultMap` describes how to read data, not a write-back policy for the whole object.

## 3. Building an Immutable Read Model with a Constructor

The example places classes in the `com.example.orders` package. Assume the `purchase_order` table has columns `id`, `customer_id`, `status`, `note`, `total`, `version`; the `customer` table has `id`, `name`. Identifier, total, and version columns in the example are non-`NULL`; `note` may be `NULL`.

```java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderView {
    private final Long id;
    private final String customerName;
    private final String status;
    private final String note;
    private final BigDecimal total;
    private final Long version;

    public OrderView(Long id, String customerName, String status,
                     String note, BigDecimal total, Long version) {
        this.id = Objects.requireNonNull(id);
        this.customerName = Objects.requireNonNull(customerName);
        this.status = Objects.requireNonNull(status);
        this.note = note;
        this.total = Objects.requireNonNull(total);
        this.version = Objects.requireNonNull(version);
    }

    public Long getId() { return id; }
    public String getCustomerName() { return customerName; }
    public String getStatus() { return status; }
    public String getNote() { return note; }
    public BigDecimal getTotal() { return total; }
    public Long getVersion() { return version; }
}
```

The class has no setters and holds only values that are themselves immutable: `Long`, `String`, `BigDecimal`. With this structure, recipients cannot alter the snapshot through the class's public API.

Read Mapper:

```java
package com.example.orders;

import org.apache.ibatis.annotations.Param;

public interface OrderReadMapper {
    OrderView findById(@Param("id") long id);
}
```

`findById` returns `null` when no matching order exists. The application layer must translate that case into a "not found" result matching its API.

Corresponding XML file:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.orders.OrderReadMapper">

    <resultMap id="orderViewMap"
               type="com.example.orders.OrderView"
               autoMapping="false">
        <constructor>
            <idArg column="order_id" javaType="java.lang.Long"/>
            <arg column="customer_name" javaType="java.lang.String"/>
            <arg column="order_status" javaType="java.lang.String"/>
            <arg column="order_note" javaType="java.lang.String"/>
            <arg column="order_total" javaType="java.math.BigDecimal"/>
            <arg column="order_version" javaType="java.lang.Long"/>
        </constructor>
    </resultMap>

    <select id="findById" resultMap="orderViewMap" useCache="false">
        SELECT o.id AS order_id,
               c.name AS customer_name,
               o.status AS order_status,
               o.note AS order_note,
               o.total AS order_total,
               o.version AS order_version
        FROM purchase_order o
        JOIN customer c ON c.id = o.customer_id
        WHERE o.id = #{id}
    </select>
</mapper>
```

`<constructor>` lets MyBatis pass results into the constructor. The example does not use the `name` attribute, so the order and types of `idArg`/`arg` elements must match the constructor. Using fully qualified class names distinguishes wrapper `Long` from primitive `long`. See the [MyBatis constructor mapping documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

Column aliases are written explicitly to avoid `id` or `name` collisions when joining. `autoMapping="false"` keeps the mapping contract explicit. If constructor parameter order changes, update the mapping accordingly.

The query's assumptions are also part of the read contract: this `JOIN` excludes orders without a corresponding customer. If the domain allows missing customers and requires a `LEFT JOIN`, the constructor must accept a nullable `customerName` or the query must provide an agreed substitute representation.

## 4. Update Commands Express a Single Clear Intent

Editing a note requires only the order identifier, the version the user read, and the new note value:

```java
package com.example.orders;

import java.util.Objects;

public final class ChangeOrderNote {
    private final Long orderId;
    private final Long expectedVersion;
    private final String newNote;

    public ChangeOrderNote(Long orderId, Long expectedVersion,
                           String newNote) {
        this.orderId = Objects.requireNonNull(orderId);
        this.expectedVersion = Objects.requireNonNull(expectedVersion);
        if (orderId <= 0 || expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid orderId or version");
        }
        if (newNote != null && newNote.length() > 500) {
            throw new IllegalArgumentException("Note exceeds 500 characters");
        }
        this.newNote = newNote;
    }

    public Long getOrderId() { return orderId; }
    public Long getExpectedVersion() { return expectedVersion; }
    public String getNewNote() { return newNote; }
}
```

Under this contract, `newNote = null` means intentionally clearing the note. The command does not include `total`, `customerName`, or `status`, because this operation does not need to update those values.

```java
package com.example.orders;

public interface OrderWriteMapper {
    int changeNote(ChangeOrderNote command);
}
```

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.orders.OrderWriteMapper">

    <update id="changeNote">
        UPDATE purchase_order
        SET note = #{newNote,jdbcType=VARCHAR},
            version = version + 1
        WHERE id = #{orderId}
          AND version = #{expectedVersion}
    </update>
</mapper>
```

MyBatis reads the command's getters to bind parameters. The input object does not need to be mutated in the process. `jdbcType=VARCHAR` clarifies the bind type when the caller intentionally passes `null`; `#{...}` creates prepared statement parameters. See the [parameters and update statements documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html).

After the statement succeeds, `command.getExpectedVersion()` still holds the old version. That matches the meaning "the version this request expected". The new version lives in the database; it is not incremented inside the command by MyBatis.

With a standard update executor, check the affected row count:

- `1`: the order had the matching version and was updated.
- `0`: no record matched the condition; the order may not exist, may have been deleted, or may have changed version.
- Greater than `1`: violates the assumption that `id` is a unique key; inspect the schema or SQL.

You cannot rely on `0` alone to conclude with certainty that a version conflict occurred. If the product needs to distinguish "does not exist" from "already modified", design an additional lookup and response policy; data can still change between statements.

This example uses application-written version checks in SQL. Merely adding a `version` field to a Java class does not cause MyBatis to apply optimistic locking automatically.

## 5. An Old Snapshot Remains an Old Snapshot After Writing

The application layer can return a fresh snapshot by updating and then re-reading within the same transaction. In Spring Boot configured with MyBatis-Spring and an appropriate transaction manager, the service class can be written as follows:

```java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderNoteService {
    private final OrderReadMapper readMapper;
    private final OrderWriteMapper writeMapper;

    public OrderNoteService(OrderReadMapper readMapper,
                            OrderWriteMapper writeMapper) {
        this.readMapper = readMapper;
        this.writeMapper = writeMapper;
    }

    @Transactional
    public OrderView changeNote(ChangeOrderNote command) {
        // Check authorization to access the order before writing.
        int changed = writeMapper.changeNote(command);
        if (changed != 1) {
            throw new IllegalStateException(
                    "Unable to update: order no longer matches the request");
        }

        OrderView current = readMapper.findById(command.getOrderId());
        if (current == null) {
            throw new IllegalStateException("Unable to read order after update");
        }
        return current;
    }
}
```

The example focuses on the read/write boundary. Authorization checks, data limits, and translating failures into domain responses should be implemented per the real application. `@Transactional` must be invoked through Spring's proxy mechanism to take effect; the mappers must participate in the right transaction and the expected data source.

A previously retrieved `OrderView` continues to hold the old `note` and `version`. The service returns a new object; it does not mutate the old object to simulate current state. If a screen continues holding an old snapshot, it must replace it with the new result or reload the data.

In the read XML, `useCache="false"` bypasses the second-level cache for this query. The two mappers in the example have different namespaces; when second-level cache is enabled, design cross-namespace invalidation appropriately, such as sharing a cache via `cache-ref`. Immutability only prevents accidental mutation of cached objects; it does not guarantee a cache is fresh. See the [MyBatis cache documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#cache).

If choosing `ExecutorType.BATCH`, do not directly apply `changed == 1` checks right after each mapper call as in this example. You must inspect batch results after flushing and check driver behavior. Update cases requiring immediate conflict detection are usually easier to implement with a non-batch executor.

## 6. Do Not Confuse Null Values with Skipping an Update

A read model only needs to describe the current value. A partial update model must also express the presence of a request.

| Input state | Domain meaning | Desired action |
|---|---|---|
| `note` field not sent | No request to edit note | Do not include `note` column in the update |
| Sent `note = null` | Intentionally clear note | Write SQL `NULL` to `note` column |
| Sent `note = "Call before delivery"` | Replace note | Write new value |

A single Java `String note` field is usually insufficient to distinguish all three states if the request-parsing layer drops whether the field was sent.

With `ChangeOrderNote`, invoking the operation itself expresses "edit the note", so `newNote` only needs two states: a value or `null`. If building a PATCH command with many optional fields, use an explicit presence flag, a tri-state wrapper type, or a controlled list of updated fields.

The XML snippet below illustrates another command that has getters `isNoteSpecified()`, `getNewNote()`, `getOrderId()`, and `getExpectedVersion()`:

```xml
<update id="patchOrder">
    UPDATE purchase_order
    <set>
        <if test="noteSpecified">
            note = #{newNote,jdbcType=VARCHAR},
        </if>
        version = version + 1
    </set>
    WHERE id = #{orderId}
      AND version = #{expectedVersion}
</update>
```

Reject empty PATCH requests with no changes at the application layer if the contract disallows no-op updates. Without that check, the SQL above still increments the version even when the note did not change.

`<set>` helps assemble the column list and strip trailing commas; it does not decide the meaning of absent or `null` fields on the application's behalf. See the [Dynamic SQL documentation](https://mybatis.org/mybatis-3/dynamic-sql.html#trim-where-set).

Do not use `newNote != null` as the condition when `null` is a valid update value, because clearing the note would be skipped. Never accept arbitrary column names from requests and interpolate them with `${...}` to implement PATCH; the set of writable fields must be explicitly controlled in code and SQL.

## 7. Update Models Do Not Replace Domain Rules

Separating classes is a contract design step, not yet a complete authorization control.

- `orderId` identifies the record; it does not prove the caller has permission to edit that record.
- `expectedVersion` guards against concurrent modifications under the version protocol; it does not confirm the state transition is valid.
- Having only getters does not guarantee input values are valid; constructors, validators, and services must still check data.
- Small commands reduce the surface for accidental writes, yet SQL must still update only permitted columns.

If a note can only be edited while the order is `DRAFT`, the domain condition can be added right inside the statement:

```sql
UPDATE purchase_order
SET note = ?, version = version + 1
WHERE id = ?
  AND version = ?
  AND status = 'DRAFT';
```

This SQL condition is evaluated atomically with the write operation, avoiding a gap between a status check and a subsequent update. With an extra condition, a count of `0` can also mean the status no longer permits the operation. The service must choose an appropriate error policy rather than assuming every failure is a version conflict.

Every related write path must follow the version protocol. If a background job modifies an order without incrementing `version`, requests relying on old snapshots may fail to detect that change.

## 8. When Are Multiple Separate Classes Needed, and When Can It Be Simpler?

There is no need to split into a CQRS system with two databases just to have separate read models and commands. Both classes can share the same table, the same datasource, the same transaction, and the same application module.

Separate them clearly when:

- Read queries involve joins, aggregates, or display-only fields.
- Each write operation has its own column set and permissions, such as editing notes, changing shipping address, or canceling an order.
- Version control, state transition conditions, or PATCH with `null` values are needed.
- Read APIs and write APIs evolve on different lifecycles.

A small admin CRUD screen can share a class if the contracts truly overlap and write SQL is tightly controlled. Base that decision on data semantics rather than merely matching field names. Once you start adding flags like "this field is read-only" or "that field must not be updated", separating classes usually reduces confusion.

Do not use a single DTO with dozens of nullable fields to represent all write operations. Names like `ChangeOrderNote`, `CancelOrder`, or `ChangeShippingAddress` reveal intent much more clearly than a generic `save` method.

## 9. Deep Immutability and Easy-to-Miss Points

A class with `final` fields containing `List<MutableLine>` is not necessarily deeply immutable. External code can mutate the list or individual elements if the class exposes them. When extending `OrderView` with a list of line items, defensively copy the list and use immutable elements, or convert data into an immutable structure at the read boundary.

Likewise, creating a copy from a snapshot only produces another Java value. Code like `oldView.withNote("New")` does not write to the database unless the application invokes the corresponding update statement. Nor does such a copy automatically carry a valid `version` for post-commit state.

For insert operations with database-generated keys, separate consideration is needed: `useGeneratedKeys`/`keyProperty` aims to assign the generated key back onto the parameter object. Do not assume MyBatis can mutate every immutable command. You can generate identifiers upfront in the application, use an internal object with room to receive the key, or use a key-returning mechanism supported by your database and MyBatis version. That design does not diminish the value of immutable read models.

## 10. Important Verification Scenarios

These scenarios should be implemented as integration tests against your project's database and mapper configuration:

| Scenario | Outcome to observe |
|---|---|
| Read order with a note | Constructor receives right aliases, types, and parameter order |
| Read order with `note = NULL` | Snapshot created successfully with `getNote() == null` |
| Update with current version | Only `note` changes, `version` increments by one |
| Send command with same version a second time | No further update; service handles mismatch result |
| Two users both read version 7 | After one writes successfully, the other's request does not silently overwrite |
| Send `newNote = null` | `note` column becomes SQL `NULL` |
| Order does not exist | Not treated as a successful update |
| Re-read after update | Fresh snapshot holds new data, old snapshot retains old values |
| PATCH with no fields sent | Rejected or handled per documented empty-update policy |
| Caller lacks edit permission | Unauthorized write is prevented even if `id` and `version` are known |

When testing concurrency, use independent connections or transactions to simulate two users. Simply calling two mappers sequentially inside one transaction does not fully reproduce real contention.

The core distinction to keep throughout is between **a value describing read data** and **a conditional request for change**. In MyBatis, constructor mapping builds snapshots; commands supply parameters; SQL defines write scope; transactions and concurrency checks determine whether a change is accepted.
