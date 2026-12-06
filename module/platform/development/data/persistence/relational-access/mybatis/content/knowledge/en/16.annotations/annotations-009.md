# Receiving Generated Keys with @SelectKey

After creating a record, an application often needs its identifier to create child records, return an API response, or re-read the data. In annotation-based MyBatis, `@SelectKey` lets you declare a key-retrieval statement and assign its result to a property on the parameter object.

The key point to remember is that there are two separate outputs: the Mapper method can return the affected row count, while the generated key is written into `keyProperty` on the input object. Changing the method's return type to `long` does not turn the row count into the generated key.

This lesson uses two concrete key-generation approaches: fetching a sequence value before `INSERT` on PostgreSQL, and reading `AUTO_INCREMENT` after `INSERT` on MySQL. Key-retrieval SQL is database-dependent; do not copy an identity function across database engines without adapting the implementation.

## 1. What Does @SelectKey Do?

You can picture two flows:

```text
before = true
  Run key-retrieval statement
       -> Assign key to parameter object
       -> Run INSERT using that key

before = false
  Run INSERT so the database generates the key
       -> Run statement to read the generated key
       -> Assign key to parameter object
```

`@SelectKey` does not create sequences, does not add `AUTO_INCREMENT` to a column, and does not pick an identity function per database automatically. Schema and SQL must be designed beforehand; the annotation only coordinates the key query and Java property assignment.

| Attribute | Role |
|---|---|
| `statement` | Key-retrieval SQL; can be a single string or string array |
| `keyProperty` | Property path on the parameter object receiving the key |
| `resultType` | Java type of the key-retrieval statement result |
| `before` | Chooses whether the key statement runs before or after the write statement |
| `keyColumn` | Result column name used in key mapping when needed, especially with multiple properties |
| `statementType` | How the JDBC statement is created, defaulting to `PREPARED` |
| `databaseId` | Selects the database-specific variant when a database ID mechanism is configured |

`statement`, `keyProperty`, `resultType`, and `before` are required attributes. See [MyBatis @SelectKey API](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/SelectKey.html).

This annotation works alongside supported write statements such as `@Insert` or `@InsertProvider`, and can also apply to `@Update`/`@UpdateProvider`. It does not turn a regular `@Select` method into a generated-key mechanism.

## 2. The Parameter Object Needs a Target for the Key

Use a simple JavaBean for the new record:

```java
package com.example.orders;

public class NewOrder {
    private Long id;
    private String note;

    public NewOrder() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getNote() { return note; }
    public void setNote(String note) { this.note = note; }
}
```

`Long` allows representing an unassigned state as `null`. This type also matches a `BIGINT` column whose value range fits Java's signed `long`.

In this example, MyBatis assigns the key via property `id`. The input object must be non-null, `keyProperty` must point to a valid path, and the target property must be writable. A read-only getter does not establish an appropriate key-writing contract.

Do not rely on framework reflection mutating a `final` field of an immutable class. If the business input is immutable, convert to an internal key-receiving object or choose a strategy that generates the identifier before constructing the immutable object.

## 3. Example with before=true: Fetching a Sequence Before INSERT on PostgreSQL

### 3.1. Schema and sequence

The PostgreSQL example uses a separate sequence and passes the key explicitly into `INSERT`:

```sql
CREATE SEQUENCE purchase_order_id_seq AS BIGINT START WITH 1;

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    note VARCHAR(500)
);
```

The table in this example defines no default generator on `id`, because the Mapper fetches the sequence beforehand and sends the value into column `id`. The application database account needs appropriate privileges on both the table and the sequence.

### 3.2. Mapper

```java
package com.example.orders;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.SelectKey;

public interface PostgresOrderMapper {
    @Insert({
        "INSERT INTO purchase_order (id, note)",
        "VALUES (#{id}, #{note,jdbcType=VARCHAR})"
    })
    @SelectKey(
        statement = "SELECT nextval('purchase_order_id_seq')",
        keyProperty = "id",
        resultType = Long.class,
        before = true
    )
    int insert(NewOrder order);
}
```

Call:

```java
NewOrder order = new NewOrder();
order.setNote("Giao trong giờ hành chính");

int affectedRows = mapper.insert(order);
Long generatedId = order.getId();
```

With a normal update executor, the sequence is:

1. MyBatis executes `SELECT nextval('purchase_order_id_seq')`.
2. Suppose it receives `41`; MyBatis assigns `order.id = 41`.
3. MyBatis binds `#{id}` to `41` and executes `INSERT`.
4. `affectedRows` is normally `1` when one row inserts successfully; `generatedId` is `41`.

`nextval` issues sequence values safely under concurrent sessions. However, issued values are not reclaimed when a PostgreSQL transaction rolls back, so sequences can have gaps. See [PostgreSQL sequence documentation](https://www.postgresql.org/docs/current/functions-sequence.html).

Do not rely on sequences assuming "a later order always has a consecutive number" or "a larger id means committed later". Identifier allocation and transaction commit order are separate concerns.

### 3.3. Why must INSERT reuse the fetched key?

In the `before=true` flow, the key statement has already produced the value to use. If `INSERT` calls `nextval` a second time instead of binding `#{id}`, the Java object and the stored row can end up with two different identifiers:

```text
SELECT nextval(...) -> 41 -> order.id = 41
INSERT calls nextval(...) again -> row gets id = 42
```

The sample Mapper avoids this by sending `#{id}` directly into the `INSERT`.

Similarly, if the caller already populated `id` before invoking the method, `@SelectKey(before=true)` can still overwrite that property with a new value. Creation contracts must agree on who owns identifier generation; never simultaneously assume "caller-chosen id" and "id always fetched from sequence".

## 4. Example with before=false: Reading AUTO_INCREMENT After INSERT on MySQL

### 4.1. MySQL schema

This is an alternative schema for the MySQL example, not a follow-up script run on the PostgreSQL table above:

```sql
CREATE TABLE purchase_order (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    note VARCHAR(500)
) ENGINE=InnoDB;
```

### 4.2. Mapper

```java
package com.example.orders;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.SelectKey;

public interface MysqlOrderMapper {
    @Insert({
        "INSERT INTO purchase_order (note)",
        "VALUES (#{note,jdbcType=VARCHAR})"
    })
    @SelectKey(
        statement = "SELECT LAST_INSERT_ID()",
        keyProperty = "id",
        resultType = Long.class,
        before = false
    )
    int insert(NewOrder order);
}
```

Here `INSERT` omits `id`. MySQL generates the value for the `AUTO_INCREMENT` column, and then the key statement reads that generated value back.

Normal execution flow:

```text
order.id unset
   -> INSERT ...
   -> Database assigns id
   -> SELECT LAST_INSERT_ID()
   -> Assigned to order.id
```

`LAST_INSERT_ID()` maintains per-connection state. Activity on other connections does not alter the value read by the current connection. For a multi-row insert statement, this function returns only the first row's generated key, not a list of keys. See [MySQL documentation on LAST_INSERT_ID](https://dev.mysql.com/doc/refman/8.4/en/information-functions.html#function_last-insert-id).

Accordingly, this example is only for single-row `INSERT` under normal execution. Do not assume that changing the parameter to `List<NewOrder>` allows MyBatis to assign every key automatically from a single scalar returned by `LAST_INSERT_ID()`.

## 5. Same Connection Is Required for Session-Scoped Key Retrieval

A common design mistake is splitting this into two independent operations:

```text
Mapper A inserts record
Mapper B calls LAST_INSERT_ID()
```

If the two operations execute over different connections due to distinct session or transaction scopes, the read key no longer corresponds to the intended insert. Adding `ORDER BY` or calling `MAX(id)` will not fix this.

`@SelectKey` attaches the key-retrieval statement to the write statement's execution lifecycle. MyBatis runs the key step within the parent executor's transaction. This satisfies the requirement of keeping the same connection context for functions like `LAST_INSERT_ID()`. See [how SelectKeyGenerator executes key queries](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/keygen/SelectKeyGenerator.html).

Do not share one `SqlSession` across multiple threads to "keep the same connection". Each task needs its own proper session/transaction lifecycle. When using MyBatis-Spring in Spring Boot, let the Mapper participate in the service's configured transaction; do not open a separate session just to read the key.

Never use the following to find a newly created key:

```sql
SELECT MAX(id) FROM purchase_order;
```

`MAX(id)` returns the highest visible value in the table, not the identity of the caller's insert. Another transaction may have inserted another row, or key allocation may not follow the write order the application expects.

## 6. Distinguishing Row Count, Key, and Commit Status

The snippet below shows both result channels cleanly:

```java
NewOrder order = new NewOrder();
order.setNote("Gọi trước khi giao");

int rows = mapper.insert(order); // Affected row count.
Long id = order.getId();        // Assigned key.
```

Declaring `long insert(NewOrder order)` instead of `int` still does not make the method return the key. The update count is simply converted to the supported return type; key retrieval remains on the parameter object.

A service can return the key after checking the outcome:

```java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final PostgresOrderMapper mapper;

    public OrderService(PostgresOrderMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public Long create(String note) {
        NewOrder order = new NewOrder();
        order.setNote(note);

        int rows = mapper.insert(order);
        if (rows != 1 || order.getId() == null) {
            throw new IllegalStateException("Không tạo được đơn hàng hợp lệ");
        }
        return order.getId();
    }
}
```

This example assumes MyBatis-Spring and a transaction manager are properly configured, the Mapper is registered, and the service is invoked through Spring's proxy. Business input validation should be added per application requirements.

Having `order.id` populated does not prove the record committed:

- With `before=true`, the key may be assigned before `INSERT` fails.
- With `before=false`, the key may be assigned before a later operation in the transaction fails.
- A database rollback does not automatically reset the Java object's `id` field back to `null`.
- When a service participates in an outer transaction, that transaction may only commit after the service returns.

If you need to emit events or notifications only after data is durable, tie them to an appropriate commit boundary. Do not treat `id` assignment as a transaction-completion signal.

## 7. With @Param, keyProperty Must Follow the Full Path

Named parameters change the access structure:

```java
import org.apache.ibatis.annotations.Param;

@Insert({
    "INSERT INTO purchase_order (id, note)",
    "VALUES (#{order.id}, #{order.note,jdbcType=VARCHAR})"
})
@SelectKey(
    statement = "SELECT nextval('purchase_order_id_seq')",
    keyProperty = "order.id",
    resultType = Long.class,
    before = true
)
int insertNamed(@Param("order") NewOrder order);
```

Two paths must stay aligned:

```text
@Param("order")
     |
     +-- keyProperty = "order.id"  -> where the key is assigned
     |
     +-- #{order.id}               -> where the key is read for INSERT
```

`keyProperty` is a Java property path inside the parameter object, not a SQL column name. If the database column is `order_id` while the JavaBean has `getId()`/`setId()`, the target name remains `id` or `order.id`, depending on parameter wrapping.

| Input Declaration | Typical keyProperty |
|---|---|
| `insert(NewOrder order)` | `id` |
| `insert(@Param("order") NewOrder order)` | `order.id` |
| `insert(@Param("order") NewOrder order, @Param("tenantId") Long tenantId)` | `order.id` |

With multiple parameters, use explicit names and accurate prefixes. Assigning to a nonexistent or non-writable path fails during key retrieval/assignment rather than silently becoming a valid business identifier.

## 8. resultType, keyColumn, and Key-Result Constraints

For a single `BIGINT` key, the example uses:

```java
resultType = Long.class
```

This is the result type of the key-retrieval statement, not the return type of `insert` and not the type of `NewOrder`.

The key statement must return a single appropriate row. MyBatis raises an error when zero rows or multiple rows return. A row containing null is also not a valid primary key; schema and application code must ensure the retrieved value is meaningful.

Do not replace the statement with a query selecting all IDs:

```sql
SELECT id FROM purchase_order;
```

Even if the table happens to have only one row in testing, that contract breaks as soon as more rows exist.

For multiple key properties or multiple returned values, `keyProperty` and `keyColumn` accept comma-separated names. When multiple `keyColumn` values are given, their count must match the target properties and the result must expose matching column/property names. That case requires a result type capable of holding multiple values, not `Long.class`.

Do not complicate single-key examples with multi-key configuration just for "completeness". Keeping the key-retrieval contract simple makes errors such as wrong types, wrong aliases, or assigning to the wrong object easier to spot.

## 9. Choosing Between @SelectKey and JDBC Generated Keys

MyBatis also supports receiving keys via JDBC using `@Options`:

```java
import org.apache.ibatis.annotations.Options;

@Insert({
    "INSERT INTO purchase_order (note)",
    "VALUES (#{note,jdbcType=VARCHAR})"
})
@Options(useGeneratedKeys = true, keyProperty = "id")
int insertUsingJdbcKeys(NewOrder order);
```

This is an **alternative** to the MySQL example using `@SelectKey`, provided the database and driver support it as needed.

| Situation | Approach to Consider |
|---|---|
| Need to fetch sequence before writing | `@SelectKey(before=true)` |
| Have dedicated identity query needing explicit control | `@SelectKey(before=false)` |
| Driver supports JDBC generated keys cleanly | `@Options(useGeneratedKeys=true, ...)` |
| App generates UUID/ID beforehand | Bind existing ID; neither may be needed |
| Write statement returns data directly via `RETURNING`/`OUTPUT` | Design result mapping matching database and MyBatis version |

When `@SelectKey` is present on a statement, MyBatis uses that mechanism and ignores corresponding generated-key settings from `@Options` or global configuration. Do not declare both expecting them to cooperate to fetch two kinds of keys. See [Java API documentation on @SelectKey](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

`@Options` also has unrelated settings such as timeout or cache; choosing a key mechanism does not disable unrelated options. What to avoid is configuring two competing mechanisms for the same key-retrieval job.

If multiple databases must be supported, `databaseId` helps only when `DatabaseIdProvider` or an equivalent database ID mechanism is configured. Annotations do not guess sequence/identity syntax from an arbitrary JDBC URL string. Each variant must still be verified on the target database.

## 10. Batching, Multi-Row Inserts, and Retries Need Separate Design

The main examples assume inserting one object via a regular executor. When switching to `ExecutorType.BATCH`, statement execution and key handling can shift to flush time. Do not assume that immediately after each Mapper call the database holds the new row and all post-insert keys are ready.

In particular, "connection's latest identity" queries do not automatically build a one-to-one mapping between many batched objects and many generated keys. Verify the exact combination of database, driver, batch mode, and key generator before relying on it.

Nor should you deduce subsequent rows' keys by adding `1` to the first row's key. Gaps, allocation mechanisms, triggers, and insert options can invalidate that assumption.

When retrying after a transaction error:

- The old Java object may still retain a previously assigned key.
- A sequence may issue a different key on the new attempt.
- A connection error may leave the application uncertain whether the prior transaction committed.

Retry policies and duplicate prevention must rely on business contracts, such as a unique request key backed by an appropriate constraint. Receiving a key does not replace idempotency.

## 11. Diagnosis and Verification

| Symptom | What to Check |
|---|---|
| `id` stays null | Does Mapper have `@SelectKey`, is parameter present, is target path right? |
| Non-writable property error | Target setter/field, `@Param` prefix, parameter object type |
| Key query returned no data | Does the statement return one row in the right database context? |
| Key query returned multiple values | Do query conditions guarantee strictly one row? |
| Java key differs from row key | Does INSERT invoke key generation a second time or ignore the fetched key? |
| Wrong keys under high load | Using `MAX(id)`, wrong connection, or invalid batch assumptions? |
| Still seeing `id` in Java after rollback | Distinguish in-memory state from database transaction state |
| SQL works on one DB, fails on another | Sequence/identity syntax, privileges, schema, and driver |

Meaningful integration test cases:

1. Create a record, assert expected row count and `id` assignment.
2. Re-read by `id`, confirming it matches the newly created record with expected data.
3. Create two records in independent transactions, confirming each object receives its own key.
4. Make `INSERT` fail after sequence retrieval, confirming the application does not treat the assigned ID as proof of creation.
5. Roll back after key assignment, confirming no committed record exists even though the in-memory object still holds an ID.
6. Test methods using `@Param` separately, especially `keyProperty="order.id"`.
7. If using batching or multi-row inserts, test that exact configuration instead of extrapolating from single-row insert tests.

Run these cases against a real database and driver or equivalent environment. An in-memory database with different identity functions or a mocked Mapper cannot verify `nextval`, `LAST_INSERT_ID()`, and connection semantics.

The core contract of `@SelectKey` comprises the key-issuing/reading statement, execution timing, and target assignment path. When all three align with the schema and transaction lifecycle, the application receives identifiers reliably while keeping SQL control in MyBatis.