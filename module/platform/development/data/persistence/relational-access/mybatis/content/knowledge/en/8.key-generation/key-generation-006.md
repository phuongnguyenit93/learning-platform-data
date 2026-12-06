# Execution Order: BEFORE and AFTER in selectKey

In MYBATIS, developers explicitly write SQL and declare how parameters and results map to Java objects. When a primary key is retrieved via a separate SQL statement, MyBatis needs to know whether to run the key-retrieval statement before or after the write statement. The `order` attribute of `<selectKey>` expresses this decision using two values: `BEFORE` and `AFTER`.

This lesson belongs to the **Key Generation** chapter and focuses on `selectKey` execution order, when the Java property receives the key, and the relationship with transactions. Understanding this properly helps you write consistent Mappers, use SqlSession safely with respect to data contracts, and avoid confusion when moving to batching or Spring Boot integration.

## 1. Objectives

After this lesson, you will be able to:

- Accurately describe the `selectKey → INSERT` and `INSERT → selectKey` flows.
- Choose `BEFORE` when the key must be available upfront to pass into the write SQL.
- Choose `AFTER` when the key is only available after the database performs the write operation.
- Distinguish statement completion time from transaction commit time.
- Explain the state of the Java object when a step in the key-generation flow fails.
- Recognize the limitations of a single `selectKey` with multi-row statements and batching.

## 2. selectKey Is an Ordered SQL Step

A general declaration:

```xml
<insert id="insert">
    <selectKey keyProperty="id"
               resultType="java.lang.Long"
               order="BEFORE">
        <!-- Key-retrieval SQL appropriate for the database -->
    </selectKey>

    <!-- Data-writing SQL -->
</insert>
```

Key elements:

| Element | Meaning |
| --- | --- |
| SQL inside `selectKey` | Retrieves the key value according to the database mechanism |
| `keyProperty` | Property on the parameter object that receives the key value |
| `resultType` | Result type returned by the key-retrieval statement |
| `order="BEFORE"` | Runs the key query and assigns the result before the write statement |
| `order="AFTER"` | Runs the key query and assigns the result after the write statement |

`order` only controls the execution sequence of the two steps within the mapped statement. It does not determine the database's key-generation strategy, does not automatically add the `id` column to SQL, and does not open or commit a business transaction.

Where `<selectKey>` visually sits in XML does not override the meaning of `order`. Read this attribute directly to understand execution timing.

### 2.1. Comparing the Two Flows

```text
BEFORE
------
1. Run key-retrieval SQL
2. Assign key onto parameter object
3. Run INSERT, optionally using the newly assigned key
4. Return write operation result to the caller

AFTER
-----
1. Run INSERT
2. Run key-retrieval SQL for the operation just executed
3. Assign key onto parameter object
4. Return write operation result to the caller
```

In both flows, the transaction may still remain open after the final step. None of the steps in the diagram inherently equals a commit.

## 3. Object and Mapper Used in Examples

Suppose we need to insert an account with `id`, `email`, and `displayName` properties:

```java
package com.example.account;

public class UserAccount {
    private Long id;
    private String email;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

```java
package com.example.account;

public interface UserAccountMapper {
    int insert(UserAccount account);
}
```

`Long id` can hold `null` to represent an object that has not been issued a key yet. Having a setter makes the `keyProperty` assignment target clear.

The next two sections present two approaches for two different DBMSs. Choose the appropriate approach for your actual environment; do not put both `insert` statements in the same namespace.

## 4. BEFORE: Fetch Key First, Then Pass Key into INSERT

### 4.1. When It Fits

`BEFORE` fits when the application needs the key before running the write SQL. A classic example is fetching a new value from a sequence, assigning it to the object, and using that exact value as an `INSERT` parameter.

In this case, `selectKey` does not look up "the key of an already-inserted row." It allocates a value for the row about to be inserted to use.

### 4.2. Example with an Oracle Sequence

Illustrative schema for Oracle:

```sql
CREATE SEQUENCE user_account_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE user_account (
    id NUMBER(19) PRIMARY KEY,
    email VARCHAR2(255) NOT NULL,
    display_name VARCHAR2(120) NOT NULL
);
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.UserAccountMapper">

    <insert id="insert">
        <selectKey keyProperty="id"
                   resultType="java.lang.Long"
                   order="BEFORE">
            SELECT user_account_seq.NEXTVAL
            FROM dual
        </selectKey>

        INSERT INTO user_account (
            id,
            email,
            display_name
        )
        VALUES (
            #{id},
            #{email},
            #{displayName}
        )
    </insert>

</mapper>
```

The key thing to notice is `#{id}` in the `INSERT` statement. This expression reads the property previously assigned by `selectKey`.

If the sequence issues `427`, the data flow is:

```text
Before calling Mapper:
    account.id = null

After SELECT user_account_seq.NEXTVAL:
    result = 427

After keyProperty assignment step:
    account.id = 427

Parameters sent to INSERT:
    id = 427
    email = value from account.email
    display_name = value from account.displayName
```

### 4.3. Key Column Must Be in the Insert Column List

Because the application fetched the key beforehand, the SQL must write that key into the new row. If `id` is omitted from `INSERT` and the schema has no other mechanism to generate or assign a value for this column, the write operation will lack the intended identifier.

Likewise, do not both fetch a sequence value into Java and let another independent mechanism issue a different value for the `id` column. Otherwise, the Java property may no longer represent the actual key of the persisted row.

The contract must be consistent:

```text
Value returned by selectKey
          =
Value assigned to account.id
          =
Value passed into user_account.id column
```

### 4.4. BEFORE Does Not Guarantee the Insert Will Succeed

After the sequence issues a key, `INSERT` can still fail due to invalid data, unique constraints, foreign keys, or connection errors.

In that situation:

- The Java object may already have an `id`.
- The corresponding row may not have been created.
- The fetched sequence value should not be treated as a number that will automatically be returned upon rollback.

Do not use `account.getId() != null` as proof that the row was inserted successfully. With `BEFORE`, the key can be assigned before the database even attempts to write the row.

## 5. AFTER: Write First, Then Retrieve the Key of That Write

### 5.1. When It Fits

`AFTER` fits when the database generates the key while executing `INSERT`, and then provides a way to retrieve the key of the operation just run.

The key-retrieval query must be chosen to match the exact DBMS and connection context. There is no single "get last id" SQL query that works universally across all databases.

### 5.2. Example with MySQL AUTO_INCREMENT

Illustrative schema for MySQL:

```sql
CREATE TABLE user_account (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120) NOT NULL
);
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.UserAccountMapper">

    <insert id="insert">
        <selectKey keyProperty="id"
                   resultType="java.lang.Long"
                   order="AFTER">
            SELECT LAST_INSERT_ID()
        </selectKey>

        INSERT INTO user_account (
            email,
            display_name
        )
        VALUES (
            #{email},
            #{displayName}
        )
    </insert>

</mapper>
```

The `id` column is omitted from the insert column list because in this approach MySQL assigns the value when `INSERT` runs.

This example is for a single-row standard insert. Do not carry this assumption directly over to `INSERT IGNORE`, upserts, or multi-row insert statements without reviewing how MySQL reports results and supplies keys.

### 5.3. What Same Connection Means

`LAST_INSERT_ID()` in MySQL is scoped to the connection context. Another connection has no obligation to know the key of a write performed on the previous connection.

When `selectKey` sits inside the mapped statement, MyBatis executes the key-retrieval step within that operation's transaction context. Do not manually split the key query into a new SqlSession or a call on an independent connection and expect to receive the right value.

Context-safe flow:

```text
Same connection context for the operation

INSERT user_account ...
          |
          v
SELECT LAST_INSERT_ID()
          |
          v
Assign account.id
```

Do not share a single `SqlSession` across concurrent threads to try reusing the same connection. `SqlSession` must be used according to proper lifecycle and threading rules in the application.

### 5.4. Why Not Run This Query with BEFORE?

If you use:

```xml
<selectKey keyProperty="id"
           resultType="java.lang.Long"
           order="BEFORE">
    SELECT LAST_INSERT_ID()
</selectKey>
```

then the key query runs before the current `INSERT`. The value read may reflect prior state on the connection, not the identifier the about-to-be-inserted row will receive.

Changing `order` alone does not turn a post-write key-retrieval function into a pre-write key-allocation mechanism. SQL and order must be chosen as a matched pair.

## 6. Comparing BEFORE and AFTER Decisions

| Question | BEFORE | AFTER |
| --- | --- | --- |
| When does the key-retrieval SQL run? | Before write SQL | After write SQL |
| Is the key available for `INSERT` parameters? | Yes, if the key query succeeds | Not from this `selectKey` execution |
| How is the id column usually written in examples? | Passed explicitly as `#{id}` | Left for the database to auto-generate |
| Illustrative mechanism | Oracle sequence `NEXTVAL` | MySQL `LAST_INSERT_ID()` |
| What if the first key-retrieval step fails? | `INSERT` has not executed yet | `INSERT` may have already executed before the key-retrieval error |
| Does it auto-commit? | No | No |
| Can id remain in Java after error/rollback? | Yes | Yes, if already assigned before rollback |

Pragmatic selection rules:

1. Determine who issues the key value: fetched upfront by the application or issued by the database during write.
2. Determine whether the retrieval SQL makes sense before or after the write operation.
3. Choose `order` accordingly.
4. Write the `INSERT` column list and parameters consistently with that decision.
5. Test the relationship between the key in the object and the actual row.

Do not pick `BEFORE` merely to get an ID early if the mechanism in use cannot issue an ID beforehand. Likewise, do not pick `AFTER` merely because the key query was placed at the bottom of the XML.

## 7. keyProperty Must Match Parameter Shape

The earlier examples used a single JavaBean without `@Param`, so `keyProperty="id"` accessed the object's property directly.

If the Mapper is changed to:

```java
import org.apache.ibatis.annotations.Param;

int insert(@Param("account") UserAccount account);
```

then express the named parameter path consistently:

```xml
<insert id="insert">
    <selectKey keyProperty="account.id"
               resultType="java.lang.Long"
               order="BEFORE">
        SELECT user_account_seq.NEXTVAL
        FROM dual
    </selectKey>

    INSERT INTO user_account (
        id,
        email,
        display_name
    )
    VALUES (
        #{account.id},
        #{account.email},
        #{account.displayName}
    )
</insert>
```

This is still the Oracle sequence approach. If choosing the MySQL `AFTER` approach, the target path is also `account.id`, while the write statement continues omitting the identity column as shown earlier.

A correct `order` with a wrong `keyProperty` still breaks the key-retrieval contract. The two attributes solve different problems:

```text
order       → assignment timing
keyProperty → assignment target
```

When there are multiple parameters, explicitly indicate which object receives the key, such as `account.id`, rather than leaving an `id` property without an owner.

## 8. resultType and Result Cardinality

A single-key query should typically return one row and one value of a compatible type:

```xml
<selectKey keyProperty="id"
           resultType="java.lang.Long"
           order="BEFORE">
    SELECT user_account_seq.NEXTVAL
    FROM dual
</selectKey>
```

Do not plug in a query that can return arbitrarily many rows:

```sql
SELECT id FROM user_account;
```

MyBatis expects results suited for key assignment under `selectKey`'s contract; queries returning zero rows or multiple rows do not satisfy the single-key usage in these examples. A query returning exactly one row is also not automatically correct if that row is unrelated to the current operation.

The Java type must fit the key's value range. For large numeric keys, use `Long` instead of choosing `Integer` merely because test data is currently small. When the key is a UUID or another type, `resultType`, the Java property, and SQL must all represent that type consistently.

## 9. Statement Order Differs from Transactions

### 9.1. Key-Retrieval Flow Does Not End the Transaction

In standard execution, the caller regains control after both the write statement and the key-retrieval step finish. The transaction can still continue:

```text
Mapper insert completes
        |
        v
account.id has been assigned
        |
        v
insert address or related data
        |
        +--- success ---> commit
        |
        +--- failure ---> rollback
```

Do not interpret `AFTER` as "after commit." It means after the write SQL statement during mapped statement execution.

### 9.2. What If AFTER Key Retrieval Fails?

A possible scenario:

1. `INSERT` has already been executed by the database.
2. The SQL in `selectKey AFTER` fails, or its result is invalid.
3. The Mapper throws an error back to the caller.

The application must handle errors according to its designed transaction boundary. With an open transaction and a database supporting rollback for that operation, rollback can undo the write. If the operation ran in auto-commit mode, do not assume the row definitely does not exist just because the Mapper threw an error.

Therefore, a key-retrieval error must be treated as a failure of the entire business operation, and data state must be evaluated according to actual transaction mechanics.

### 9.3. Example of Explicit Transaction Management with SqlSession

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public Long createAccount(
    SqlSessionFactory sessionFactory,
    String email,
    String displayName
) {
    UserAccount account = new UserAccount();
    account.setEmail(email);
    account.setDisplayName(displayName);

    try (SqlSession session = sessionFactory.openSession(false)) {
        try {
            UserAccountMapper mapper =
                session.getMapper(UserAccountMapper.class);

            int affectedRows = mapper.insert(account);

            if (affectedRows != 1 || account.getId() == null) {
                throw new IllegalStateException(
                    "Failed to write account or retrieve key"
                );
            }

            session.commit();
            return account.getId();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

The example uses the standard executor and single-row inserts; Mapper XML chooses the approach matching the database. When integrating with Spring Boot and Spring-managed transactions, define transaction boundaries with Spring's corresponding mechanism rather than manually committing or rolling back a managed SqlSession.

### 9.4. Java Objects Do Not Automatically Revert on Rollback

Suppose `id` was assigned `427`, then inserting related data fails and the transaction rolls back. The Java property may still remain `427`.

That is the object's in-memory state, not proof that the row was durably saved. If reusing the object for a retry, review the ID strategy and operation contract; do not reuse the object directly as if it definitely represents an existing row.

## 10. Flawed Key-Retrieval Queries Are Not Fixed by order

### 10.1. SELECT MAX(id)

```xml
<selectKey keyProperty="id"
           resultType="java.lang.Long"
           order="AFTER">
    SELECT MAX(id)
    FROM user_account
</selectKey>
```

`MAX(id)` finds the largest value visible to the query, not uniquely identifying the row inserted by the current statement. Another transaction may insert a row concurrently; isolation levels or key-allocation rules may also differ from the author's assumptions.

Do not use this to replace database-provided key-retrieval mechanisms. Writing `AFTER` only ensures the query runs afterward; it does not establish a valid link between the result and the write.

### 10.2. Getting the Next Key with MAX(id) + 1

Two concurrent requests can compute the same "next" value. This is not a safe key-allocation mechanism merely by placing it in `BEFORE`.

Sequences, identity columns, or application identifier strategies must have an allocation contract suited for concurrency.

### 10.3. Changing order While Keeping the Wrong INSERT Shape

For example, fetching a sequence with `BEFORE`, setting `account.id`, yet letting an identity column generate a separate key in the write statement. The value in Java and the column value may diverge.

Conversely, choosing `AFTER` while the write statement still requires `#{id}` to be populated beforehand can cause SQL to receive `NULL` before the key-retrieval step runs.

Inspect the entire unit together: `selectKey`, `keyProperty`, column list, and write parameters.

### 10.4. Expecting the Return Value to Be the id

For the method:

```java
int insert(UserAccount account);
```

the return value is the affected row count in standard execution mode. The key is assigned to `account.id`. `order` does not turn the return value into the identifier.

## 11. Multi-Row Statements and Batching

### 11.1. A Single selectKey Does Not Loop Per Element

If an `INSERT` statement uses `<foreach>` to insert multiple rows, do not assume a single `<selectKey>` will issue or return one key for each element in the list.

A single sequence query only fetches a value according to its SQL. Nor does a "key of the insert" function automatically produce an ordered list of keys mapped across all objects.

For multiple rows, pick an explicit strategy, such as pre-assigning keys per object, using an environment-supported generated-keys mechanism, or executing individual operations in a way that meets requirements. Do not deduce remaining keys by adding offsets to a single first key.

### 11.2. Batch Executor Changes When Statements Actually Run

In `ExecutorType.BATCH`, write statements may be queued rather than sent immediately on each Mapper call. Therefore:

- With `BEFORE`, the pre-write key step may already run as MyBatis prepares the operation, while the write statement still waits for batch execution.
- With `AFTER`, post-write key processing is tied to when the batch executes, so keys cannot be assumed ready right after the queueing call.
- Inspect data after `flushStatements()` according to the execution mode used.

In particular, a connection-scoped "last key" query like `LAST_INSERT_ID()` does not distinguish individual elements of an executed batch. Do not treat the single-row MySQL `AFTER` example above as a general solution for retrieving keys across all batch items.

If business logic needs the parent row's key to create child rows, choose a key strategy and execution order that satisfy that requirement. With a pre-fetched sequence, you may have an ID before flushing while the parent row is not in the database yet; with write-time generated keys, you must wait for the necessary execution step.

## 12. Comparison with useGeneratedKeys

`selectKey` is not the only way to retrieve keys in MyBatis. When the JDBC driver supports generated keys appropriately, you can use:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO user_account (
        email,
        display_name
    )
    VALUES (
        #{email},
        #{displayName}
    )
</insert>
```

This is an alternative to the MySQL `selectKey AFTER` strategy in the example, depending on driver capabilities and database configuration. Do not add `selectKey` alongside it hoping both mechanisms compensate for each other's errors.

Core difference:

| Key-Retrieval Approach | Where the Retrieval Method Is Declared |
| --- | --- |
| `selectKey` | Mapper author provides the key-retrieval SQL and `order` |
| `useGeneratedKeys` | MyBatis uses JDBC's generated-keys capability |

Both still require an accurate key assignment target, such as `keyProperty="id"` or `keyProperty="account.id"`. Pick one clear mechanism based on schema and environment instead of combining settings arbitrarily.

## 13. How to Inspect a Mapper Using selectKey

When reading a Mapper, follow this sequence:

1. Identify the DBMS and the table's key-allocation mechanism.
2. Read the SQL inside `selectKey` and ask whether that value makes sense before or after the current write.
3. Read `order` to confirm the sequence.
4. Verify `keyProperty` points to the right object with a writable property.
5. Verify `resultType` matches the property and key value range.
6. Cross-check whether the `id` column is present or omitted in `INSERT`.
7. Identify the executor in use and commit/rollback boundaries.

A state table helps isolate bugs faster than inspecting the final `id` alone:

| Situation | Is id Present in Java? | Can You Conclude the Row Committed? |
| --- | --- | --- |
| BEFORE key query succeeds, INSERT has not run | Possibly yes | No |
| BEFORE key query succeeds, INSERT fails | Possibly still present | No |
| AFTER INSERT succeeds, key query not finished | Possibly not yet | No |
| AFTER key assigned, transaction uncommitted | Yes | No |
| Key assigned, then transaction rolls back | Possibly still present | No |
| Entire transaction commits successfully | Per mapping result | Must rely on transaction success, not just the id value |

These are states for reasoning, not a mechanism that automatically syncs Java objects back with the database.

## 14. Practice Exercises

### Exercise 1: Choosing the Right Order

For each mechanism below, choose `BEFORE` or `AFTER` and explain:

1. An Oracle sequence issues a `NEXTVAL`, and the application must pass it into the `id` column.
2. MySQL generates `AUTO_INCREMENT` during `INSERT`, then reads it via `LAST_INSERT_ID()`.
3. The application generated a UUID before calling the Mapper and already populated it on the object.

For the third case, examine whether `selectKey` is needed at all; not every ID known before writing needs to go through a key-retrieval SQL statement.

### Exercise 2: Spotting the Bug

```xml
<insert id="insert">
    <selectKey keyProperty="id"
               resultType="java.lang.Long"
               order="AFTER">
        SELECT user_account_seq.NEXTVAL
        FROM dual
    </selectKey>

    INSERT INTO user_account (id, email, display_name)
    VALUES (#{id}, #{email}, #{displayName})
</insert>
```

Assume the input object has `id = null`, and the Oracle schema requires the application to pass `id` with no trigger/default issuing it. Explain why this order violates the contract, then fix it into an appropriate solution.

### Exercise 3: Separating Keys from Transactions

A `BEFORE` operation issues id `900`, inserts the account successfully, but inserting the address fails and the transaction rolls back. Answer:

1. Must `account.getId()` revert to `null`?
2. Can you return success to the user just because id is non-`null`?
3. Should you expect the next creation to be re-issued `900`?

### Exercise 4: Testing the Contract Against a Real Database

In your practice environment:

1. Choose one key-generation mechanism and its matching Mapper.
2. Insert an object with an easily identifiable email.
3. Read back the row by its assigned id and verify the email.
4. Trigger a constraint error to observe object state and transaction state.
5. If using batching, observe before and after flush rather than applying standard-executor assumptions.

A test that only checks `id != null` is not enough: a value read from stale connection state can also be non-`null`. You must verify that the id points to the exact data of the current operation.

## 15. Key Takeaways

`BEFORE` retrieves and assigns the key before the write statement; `AFTER` retrieves and assigns the key after the write statement. The order must align with the semantics of the key-retrieval SQL and how the `id` column is written to the table.

Read `order`, `keyProperty`, the key query, and `INSERT` as a unified contract. The key in the object indicates the assignment result at a point in time; business success still depends on execution and transaction outcomes.