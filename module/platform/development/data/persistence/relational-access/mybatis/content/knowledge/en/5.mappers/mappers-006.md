# Return Types for Insert, Update, and Delete Operations

## Lesson Objectives

A write Mapper method can return `int`, `long`, `boolean`, or `void`, yet these types do not mean the same thing. In particular, the return value of a standard `INSERT` does not automatically become the primary key of the new record, and an affected row count does not prove that a transaction has committed.

This lesson belongs to the **Mapper** chapter of the **MYBATIS** module and focuses on the return contract of write operations when developers actively write SQL. It connects with parameter mapping, `SqlSession`, auto-generated keys, transactions, batching, testing, and passing data results up to the business layer.

After this lesson, you will be able to:

- Choose appropriate return types for standard `insert`, `update`, and `delete`.
- Distinguish affected row counts, generated keys, and data objects returned from SQL.
- Correctly interpret 0, 1, and multi-row affected counts.
- Use affected row counts to verify conditional updates and optimistic locking.
- Avoid applying normal executor return rules to batch execution.
- Design tests verifying both return values and persisted data state.

## 1. The Basic Result of a Write Operation Is the Affected Row Count

Consider the Mapper:

```java
public interface CustomerMapper {
    int insert(Customer customer);
    int updateEmail(Customer customer);
    int deleteById(long id);
}
```

In the standard DML execution path, MyBatis receives the update count from JDBC and converts it to the supported return type on the Mapper method.

```mermaid
flowchart TD
    A[Invoke Mapper method] --> B[MappedStatement INSERT / UPDATE / DELETE]
    B --> C[Execute via JDBC]
    C --> D[Update count]
    D --> E[int or Integer]
    D --> F[long or Long]
    D --> G[boolean or Boolean: count greater than 0]
    D --> H[void: discard return value]
    C --> K[Generated key retrieval if configured]
    K --> P[Assign key onto parameter object]
```

This diagram applies to normal write operations, such as using `ExecutorType.SIMPLE`. Batching and SQL statements that return a result set are covered separately in later sections.

Three questions must be kept separate:

1. How many rows did the statement affect as reported by JDBC/DBMS?
2. If there is a generated key, how is it retrieved and where is it placed?
3. Has the transaction containing the statement been committed yet?

Do not use a single return value to answer all three questions.

## 2. Supported Return Types for Standard DML

| Method Type | Meaning in Standard DML Return Path | Example |
|---|---|---|
| `int`, `Integer` | Affected row count | 0, 1, 5 |
| `long`, `Long` | Count converted to long | 0L, 1L, 5L |
| `boolean`, `Boolean` | `true` when count > 0; otherwise `false` | At least one row affected |
| `void` | Still executes statement, discards count | Caller receives no count |

For standard DML Mappers, this is the set of types to remember. Do not arbitrarily replace them with `short`, `double`, `String`, `Customer`, `Optional<Customer>`, or `Optional<Integer>` expecting MyBatis to convert the count freely.

### 2.1. `int` and `Integer`

```java
int deleteById(@Param("id") long id);
```

or:

```java
Integer deleteById(@Param("id") long id);
```

On a normal successful execution path, both represent the count. Wrapper `Integer` does not turn "zero rows deleted" into `null`: a count of 0 is boxed into an `Integer` with value 0.

If the driver or DBMS reports an error, the method can throw an exception. Do not treat `null` or 0 as a replacement for all SQL errors.

### 2.2. `long` Is Not a Different Large-Update API

```java
long deleteExpired(@Param("cutoff") java.time.LocalDateTime cutoff);
```

MyBatis supports this return type by converting the count in the Mapper execution path to `long`. Simply changing the signature from `int` to `long` does not mean MyBatis automatically switches to JDBC large-update APIs or guarantees counting beyond the underlying count path's limits.

Choosing `long` may match an application contract, but do not treat it as proof that extreme row counts are handled differently.

### 2.3. `boolean` Loses Information

```java
boolean deleteById(@Param("id") long id);
```

With count 0, the result is `false`; with 1 or more, the result is `true`.

This is convenient when the caller only cares whether any row was affected. It does not distinguish:

```text
1 row deleted
10 rows deleted
10,000 rows deleted
```

If business logic requires exactly one row, return the count and assert `affected == 1`. `boolean` cannot detect when SQL accidentally affects multiple rows that way.

### 2.4. `void` Does Not Mean Ignoring Errors

```java
void insertAudit(AuditEntry entry);
```

The statement still executes. Connection failures, syntax errors, or constraint violations still propagate as exceptions. `void` only discards the count; it does not auto-commit, auto-rollback, or make the operation asynchronous.

When verifying "exactly one audit record was written," `int` usually expresses the contract more clearly than `void`.

## 3. Java Signature Must Match the Actual Statement Type

Method names do not decide the operation type. With XML:

```xml
<update id="changeEmail">
    UPDATE customers
    SET email = #{email}
    WHERE id = #{id}
</update>
```

MyBatis recognizes this as an UPDATE statement from configuration, not because the name contains `update` or `change`.

Valid example:

```java
int changeEmail(Customer customer);
```

Unsuitable for standard DML contract:

```java
Customer changeEmail(Customer customer);
```

Do not add `resultType="example.Customer"` to `<update>` or `<insert>` trying to turn an update count into an object. Standard write elements are not used like a `<select>` mapping a result set in that manner.

To obtain an object after writing, the application can:

- Re-read the data with a separate query.
- Return the object managed by the service layer, with clear data scope.
- Use a write SQL statement that returns a result set with appropriate configuration, if supported by the DBMS and MyBatis version.

These three approaches have different contracts and numbers of database round trips.

## 4. Interpreting Counts of 0, 1, and Many Rows

### 4.1. Value 1

For a single-row `INSERT` or primary-key `UPDATE`, a count of 1 is usually what the caller expects.

```java
int affected = mapper.updateEmail(customer);
if (affected != 1) {
    throw new IllegalStateException("Failed to update exactly one customer");
}
```

However, 1 only describes the statement's count. It does not by itself prove:

- The right customer was updated under user authorization rules.
- Every field was saved properly.
- Other operations in the same business workflow succeeded.
- The commit completed.

An SQL statement missing a tenant condition can still affect exactly one row while violating authorization requirements.

### 4.2. Value 0

A count of 0 can occur because:

- No record matched the condition.
- The record was already deleted earlier.
- The current status does not satisfy the update condition.
- The optimistic locking version changed.
- The DBMS/driver's update-count reporting distinguishes matched rows from actually modified rows.

Hence, "0 always means the record does not exist" is too strong a conclusion.

Example:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = ?
  AND status = 'NEW'
```

Count 0 does not distinguish a non-existent order from an order whose status already changed. The business layer must decide whether distinguishing them is genuinely needed or simply reporting "cannot cancel in current status."

### 4.3. Value Greater Than 1

For a set-based operation, multiple rows can be completely valid:

```sql
DELETE FROM login_tokens
WHERE expires_at < ?
```

For an operation meant to modify only one entity, a count greater than 1 is a signal to inspect SQL conditions, keys, and schema design.

In a non-auto-commit transaction, the application can detect an invalid count and roll back the entire unit of work. If statements auto-commit individually, checking the count afterward does not undo already-committed changes.

## 5. End-to-End Example: Creating and Updating a Customer

This example uses PostgreSQL, plain MyBatis, and the standard executor. Assume `SqlSessionFactory` is configured, the Mapper is registered, and a compatible driver is on the runtime classpath.

### 5.1. Data Table

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    version INTEGER NOT NULL DEFAULT 0
);
```

This is PostgreSQL SQL for the example. For other DBMSs, key-generation syntax and key-return capabilities must be configured accordingly.

### 5.2. JavaBean

```java
package example;

public class Customer {
    private Long id;
    private String email;
    private int version;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public int getVersion() { return version; }
    public void setVersion(int version) { this.version = version; }
}
```

### 5.3. Mapper Interface

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insert(Customer customer);

    int updateEmail(
        @Param("id") long id,
        @Param("expectedVersion") int expectedVersion,
        @Param("email") String email
    );

    int deleteById(@Param("id") long id);

    Customer findById(@Param("id") long id);
}
```

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerResultMap" type="example.Customer">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
        <result property="version" column="version"/>
    </resultMap>

    <insert id="insert"
            useGeneratedKeys="true"
            keyProperty="id"
            keyColumn="id">
        INSERT INTO customers (email)
        VALUES (#{email})
    </insert>

    <update id="updateEmail">
        UPDATE customers
        SET email = #{email},
            version = version + 1
        WHERE id = #{id}
          AND version = #{expectedVersion}
    </update>

    <delete id="deleteById">
        DELETE FROM customers
        WHERE id = #{id}
    </delete>

    <select id="findById" resultMap="customerResultMap">
        SELECT id, email, version
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

In this example:

- `insert` returns the count while populating the generated key into `customer.id`.
- `updateEmail` returns the count so the caller can check the version condition.
- `deleteById` returns the count to distinguish whether a row matched.
- `findById` is a SELECT, so it returns a mapped object, having a different contract from the three write operations.

## 6. Auto-Generated Keys Are Not the Count Value

### 6.1. Two Separate Result Channels

```java
Customer customer = new Customer();
customer.setEmail("demo@example.test");

int affected = mapper.insert(customer);
Long generatedId = customer.getId();
```

You might observe:

```text
affected = 1
generatedId = 847
```

There is no contradiction: one record was inserted and its key is 847.

If the signature is changed to:

```java
Long insert(Customer customer);
```

then in the standard DML path, the result is still the count converted to `Long`, such as `1L`; it does not become `847L`.

`keyProperty` tells MyBatis where to assign the key on the parameter object. `useGeneratedKeys` requests JDBC key-retrieval capability, while actual key generation belongs to the schema and DBMS.

### 6.2. When the Parameter Is Named with @Param

If the signature changes to:

```java
int insert(@Param("customer") Customer customer);
```

then XML must reference it according to that parameter structure:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customers (email)
    VALUES (#{customer.email})
</insert>
```

This is an alternative replacing the original `insert(Customer customer)` method. Do not declare two overloaded methods with the same name just to support both styles.

### 6.3. selectKey Is Also a Key-Assignment Mechanism

`selectKey` can be used to fetch or prepare a key in a DBMS-appropriate way. It does not change the count return semantics of a standard DML method.

If the key is assigned before the INSERT runs, the object may already carry an ID even if the INSERT subsequently fails. If the key is returned after execution, the object can also retain the ID even if the transaction later rolls back.

Therefore:

```text
customer.id is not null
```

does not prove:

```text
the record exists durably after commit
```

A database rollback does not automatically clear an ID value already assigned to a Java object.

## 7. To Let the Service Return the ID, the Mapper Can Still Return Count

The service layer can expose a different contract suited to the application:

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory factory;

    public CustomerService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public long create(String email) {
        if (email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Email cannot be empty");
        }

        Customer customer = new Customer();
        customer.setEmail(email.trim());

        try (SqlSession session = factory.openSession(false)) {
            try {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                int affected = mapper.insert(customer);
                if (affected != 1) {
                    throw new IllegalStateException("Failed to insert exactly one row");
                }
                if (customer.getId() == null) {
                    throw new IllegalStateException("Did not receive generated key");
                }
                session.commit();
                return customer.getId();
            } catch (RuntimeException ex) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
                throw ex;
            }
        }
    }
}
```

The service returns the ID after a successful commit; the Mapper still returns the count. Two contracts exist at two different layers.

The example checks only required input. Real applications must add access control, email validation rules, and constraint-violation handling. If the email is duplicated, do not assume the Mapper returns 0; the DBMS normally reports a constraint violation and MyBatis propagates the error via an appropriate exception.

If commit fails due to a lost connection, the server-side outcome may be indeterminate to the application. Calling rollback afterward is not sufficient to guarantee the write was not committed. Retry policies must account for business idempotency.

When integrating with Spring, a transaction manager usually coordinates commit/rollback per configuration. Do not copy-paste this manual session-opening and commit pattern into a method using Spring-managed Mappers without knowing who owns the transaction.

## 8. Optimistic Locking: Count Reflects the Update Condition

The SQL in the example:

```sql
UPDATE customers
SET email = ?, version = version + 1
WHERE id = ? AND version = ?
```

The goal is to update only when the current version still equals the version the caller read.

```java
int affected = mapper.updateEmail(customerId, expectedVersion, newEmail);
if (affected == 0) {
    throw new IllegalStateException("Data is no longer at the expected version");
}
if (affected != 1) {
    throw new IllegalStateException("Unexpected updated row count");
}
```

Suppose two requests both read `version = 3`:

```text
Request A: UPDATE ... WHERE version = 3 → count 1, version becomes 4
Request B: UPDATE ... WHERE version = 3 → count 0
```

B must handle the conflict, such as asking to reload data or applying an appropriate business policy. Do not automatically retry by dropping the version condition, as that removes concurrent-modification detection.

Count 0 can also mean the record no longer exists. If business logic must tell them apart, re-reading with appropriate access conditions may be necessary, while recognizing data can still change between operations.

Incrementing `version` in the same UPDATE statement makes it explicit that a matching record must be modified. Do not rely on assigning the same email value again to assume uniform update-count semantics across every driver and DBMS.

## 9. DELETE, Idempotency, and Business Results

```java
int affected = mapper.deleteById(id);
```

The first call may return 1, and a subsequent call returns 0 because the record is gone. A business API might still treat both calls as achieving "the record no longer exists," depending on the contract.

| Business Contract | How Count Can Be Interpreted |
|---|---|
| Must delete an existing record | Require count equal to 1 |
| Ensure record no longer exists | Count 0 or 1 may both be acceptable |
| Delete a group by condition | Return or log total rows for reporting |
| Conditional delete by status | Count 0 indicates condition unmet; handle per business rules |

Do not let the Mapper dictate HTTP semantics or business messages based solely on a `boolean` return type. The service/API layer must maintain clear contracts, including authorization and repeated-call handling.

A DELETE statement's count should also not be treated as the sum of all indirect changes from triggers or cascades across all DBMSs. Update-count reporting scope must be understood per the JDBC driver and database in use.

## 10. Batch: Immediate Return Values Are Not Final Counts

When opening a session with `ExecutorType.BATCH`, write statements can be queued into a batch and sent/executed only at appropriate flush points. MyBatis uses a sentinel value on the immediate return path of batch operations.

Therefore, the following check is no longer valid:

```java
int affected = mapper.insert(customer);
if (affected != 1) {
    throw new IllegalStateException("INSERT failed");
}
```

It works as expected under a normal executor, yet draws the wrong conclusion when the Mapper runs in batch mode.

### 10.1. Reading Results After Flush

```java
import java.sql.Statement;
import java.util.List;

import org.apache.ibatis.executor.BatchResult;

List<BatchResult> results = session.flushStatements();
for (BatchResult result : results) {
    for (int count : result.getUpdateCounts()) {
        if (count == Statement.SUCCESS_NO_INFO) {
            System.out.println("Succeeded, no specific count available");
        } else if (count == Statement.EXECUTE_FAILED) {
            System.out.println("Driver reported item execution failed");
        } else {
            System.out.println("Update count: " + count);
        }
    }
}
```

This snippet illustrates interpreting JDBC values in batch results when counts are returned. Batching can also throw exceptions during flush; do not assume every failure surfaces as an `EXECUTE_FAILED` entry in a normal loop.

`SUCCESS_NO_INFO` is a negative sentinel, not a negative count to add directly into a row total. Not every driver provides exact per-statement counts in all batch modes.

### 10.2. Flush Is Not Commit

`flushStatements()` executes pending statements per the batch mechanism, but does not automatically mean the transaction is committed. The application must still commit or roll back per the chosen transaction management mechanism.

Generated keys in batch mode may be assigned only after statements actually execute, depending on driver support and configuration. Do not assume each `insert` call inside a loop immediately populates an ID as in the normal executor.

### 10.3. Boolean Does Not Solve Batch Either

Changing the Mapper return type from `int` to `boolean` does not turn batch sentinel values into final database results. Likewise, `void` merely hides the return value and does not prove each record was written successfully.

When designing a batch-enabled API, the contract must specify whether results are confirmed after flush or after commit, and at what granularity errors are handled.

## 11. Write SQL Returning a Result Set: Different from DML Counts

Some DBMSs support write statements that return data, such as PostgreSQL's `RETURNING`.

If the goal is to receive a `Customer` from an INSERT's result set, use configuration designed for statements returning data rather than expecting `<insert>` to map a count into an object.

Example with MyBatis supporting the `affectData` attribute on SELECT:

```java
Customer insertReturning(Customer customer);
```

```xml
<select id="insertReturning"
        resultMap="customerResultMap"
        affectData="true"
        flushCache="true"
        useCache="false">
    INSERT INTO customers (email)
    VALUES (#{email})
    RETURNING id, email, version
</select>
```

Place this statement in the `example.CustomerMapper` namespace from the example, and add the matching method to the interface. `customerResultMap` was defined in section 5.

Here:

- SQL performs a write and returns a result set.
- The statement is declared on the result-processing path to map into `Customer`.
- `affectData="true"` notifies the appropriate transaction tracking mechanism that this statement modifies data.
- Cache settings indicate this is a write operation, not an ordinary read query.

Verify that your MyBatis version supports this configuration syntax and test against your target driver/DBMS. Do not copy `RETURNING` blindly to every database.

The `insertReturning` method returns the object read from the result set; do not extrapolate that "`Customer` is a valid return type for every `@Insert`." Nor does it auto-commit merely because it returned data.

Similarly, some DBMSs have other mechanisms to return results from write operations. Design Mappers according to actual result types and integration capabilities, not just the SQL verb name.

## 12. Cases Requiring DBMS-Specific Semantics Inspection

Not every write statement follows a universal rule like "each input object always equals one row."

| Case | What Must Be Determined |
|---|---|
| UPDATE assigning the same value | Does driver/server report matched rows or actually changed rows? |
| Multi-row INSERT | Statement count differs from Mapper call count; generated keys require separate verification |
| Upsert | Insert, update, or no-change branches may have specific count rules |
| Ignore conflict on insert | Count 0 may be a valid syntax result, not a connection error |
| Trigger or cascade | Direct count does not automatically include all indirect changes |
| Stored procedure | Update counts, result sets, and OUT parameters may be separate result channels |
| Batch | Final results come from flush and JDBC batch rules, possibly without exact counts |

For example, do not build a report saying "successfully created N new customers" by summing counts of an upsert without knowing what the count reports in your DBMS.

With stored procedures, do not assume an integer returned from a DML Mapper is automatically the procedure's business code. Business codes may come via OUT parameters or result sets that must be configured separately.

## 13. Errors Must Not All Be Converted to 0 or false

Certain situations cause the method to throw an exception:

- Violations of primary key, foreign key, NOT NULL, or UNIQUE constraints.
- Invalid SQL or wrong column names.
- Missing Mapper statement or parameter.
- Connection failure, lock wait, or timeout.
- Unsupported return type for the execution path.

Do not catch every exception and return `false` if doing so discards information needed to handle transactions or distinguish operational failures from valid business outcomes.

Example:

```text
No record matched condition → count 0 may be a valid outcome

Cannot connect to database → operation has no reliable count result
```

These two cases require different responses and monitoring.

If the service layer translates exceptions into business outcomes, ensure the transaction is rolled back per the chosen policy and avoid exposing sensitive database details.

## 14. Testing Return Contracts

Tests should verify both counts and persisted data, using the right executor, driver, and target DBMS.

| Scenario | What to Verify |
|---|---|
| Single-row INSERT | Expected count, data saved after commit |
| INSERT with generated keys | Count and ID property checked separately |
| Matching UPDATE | New value and appropriate count |
| Non-matching UPDATE | Count 0, no unintended changes |
| Optimistic locking | Two attempts with the same expected version do not both succeed |
| Repeated DELETE | Subsequent call has appropriate count and correct service contract |
| SQL meant to affect one row | Verify other rows were untouched, not just boolean true |
| Rollback | No unintended changes remain when reading from a fresh session |
| Batch | Check after flush, handle special counts and exceptions |
| DML returning result set | Object mapped accurately and transaction still completes properly |

When verifying commit or rollback, read back using a new session after the write transaction ends. Do not treat data visible inside the same session as sole proof of committed state.

Mocking a Mapper can verify service branches for 0 or 1, but it does not prove the driver reports counts as expected, generated keys are populated properly, or an optimistic-locking UPDATE condition is correct.

## 15. Self-Check

1. A Mapper declares `Long insert(Customer customer)` and the table generates ID 900. Why might the return value still be `1L`?
2. Does `boolean update(...)` returning true prove only one row was updated?
3. Does an UPDATE returning 0 always prove the record does not exist?
4. An object received an ID, then the transaction rolled back. Does the ID in Java automatically become null?
5. Why should you not assert `insert(...) == 1` inside each loop iteration when using the BATCH executor?
6. Does `flushStatements()` succeeding mean commit succeeded?
7. When returning an object from PostgreSQL `INSERT ... RETURNING`, why must the Mapper be designed differently from standard DML counts?

### Suggested Answers

1. `Long` on the standard DML path is the converted count; generated IDs are populated via a separate key mechanism.
2. No. True only indicates a count greater than 0 on the standard return path.
3. No. Status/version conditions may not match, or count semantics may depend on the driver/DBMS.
4. No. Database rollback does not automatically revert values already assigned on Java objects.
5. Batch calls may return sentinel values; actual JDBC outcomes must be checked at flush and may lack per-row counts.
6. No. Flush and commit are two distinct steps.
7. A statement returning a result set requires a result-mapping path and appropriate data-affecting configuration; counts do not turn into entities automatically.

When choosing return types for write Mappers, first determine whether you need the affected row count, a generated key, or data from a result set. Then verify the executor, transaction, and driver/DBMS semantics so the Java contract reflects what the application actually knows after the operation.