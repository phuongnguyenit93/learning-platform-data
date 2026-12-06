# Using Unique Constraints to Protect Data

A `UNIQUE` constraint enables the database to enforce a rule such as "each tenant may have only one product with the same code." Because the rule is checked when data is written, it remains effective when multiple requests, multiple MyBatis sessions, or multiple processes operate concurrently.

In an application using MyBatis, a pre-insert query check can provide early feedback, but it does not replace a unique constraint. SQL and schema must express the data invariant together; Java code receives the contention outcome and translates it into appropriate business behavior.

## 1. The check-then-write race

A common implementation:

```java
if (productMapper.countByCode(tenantId, code) == 0) {
    productMapper.insert(tenantId, code, name);
}
```

Two transactions can interleave as follows:

```text
A: checks code P-100 --> does not exist
B: checks code P-100 --> does not exist
A: inserts code P-100
B: inserts code P-100
```

If the schema lacks an appropriate constraint, both writes can create duplicate data. Having `@Transactional` on the method does not turn two "read then write" statements into a single system-wide uniqueness check.

A `synchronized` lock on a Java object also does not protect against another application process or a SQL tool writing directly. The database is where all write paths converge and where constraints can be enforced consistently.

## 2. Choosing the right unique key for the business rule

Before adding a constraint, define precisely what "duplicate" means:

| Requirement | Potentially suitable unique key |
|---|---|
| Product code unique system-wide | `code` |
| Product code unique per tenant | `(tenant_id, code)` |
| A user can participate in an event only once | `(event_id, user_id)` |
| A source system may import only one external record per ID | `(source_system, external_id)` |
| A request key may be used only once per client | `(client_id, request_key)` |

Choosing the wrong scope can block valid data or still allow duplicates in ways the business rejects. For example, `UNIQUE(code)` is too strict if two tenants are allowed to use the same code.

An auto-incrementing surrogate primary key does not replace a business key. Two rows with IDs 101 and 102 can still carry the same product code `P-100` if the constraint exists only on the ID.

## 3. Example schema with a composite UNIQUE constraint

Example using PostgreSQL syntax:

```sql
CREATE TABLE product (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    code VARCHAR(64) NOT NULL,
    name VARCHAR(255) NOT NULL,
    CONSTRAINT uq_product_tenant_code UNIQUE (tenant_id, code)
);
```

The constraint allows:

```text
tenant 10, code P-100 --> one row
tenant 20, code P-100 --> another row, still valid
```

But it forbids two rows with the same `(tenant_id=10, code='P-100')`.

Giving the constraint a clear name helps with reading the schema, migrations, and error diagnosis. However, constraint details exposed by drivers can vary; do not scatter error message string parsing across every service.

The example uses `NOT NULL` to make required business keys explicit. How `UNIQUE` treats nulls differs across database engines and configurations; do not rely on a general assumption that nullable columns are protected in the same way.

## 4. The database arbitrates competing writes

With the constraint in place, two transactions trying to create the same business key cannot both commit two rows violating that rule.

```text
A and B both try to create (tenant 10, P-100)
    |
    +-- database checks unique key
    |
    +-- one write succeeds depending on transaction progression
    |
    +-- conflicting write is handled via error or chosen conflict mechanism
```

The later transaction may have to wait on the transaction holding the lock or related state. If the earlier transaction rolls back, the contention outcome can differ from when it commits. Do not design tests assuming errors always appear instantaneously at a specific millisecond.

The guarantee to care about is that committed data state never violates the constraint, rather than which request always wins.

## 5. Insert mapper and duplicate key errors

```java
package example.catalog.mapper;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    int insert(@Param("tenantId") long tenantId,
               @Param("code") String code,
               @Param("name") String name);

    long countByCode(@Param("tenantId") long tenantId,
                      @Param("code") String code);
}
```

```xml
<mapper namespace="example.catalog.mapper.ProductMapper">

    <insert id="insert">
        INSERT INTO product (tenant_id, code, name)
        VALUES (#{tenantId}, #{code}, #{name})
    </insert>

    <select id="countByCode" resultType="long">
        SELECT COUNT(*)
        FROM product
        WHERE tenant_id = #{tenantId}
          AND code = #{code}
    </select>

</mapper>
```

Parameters are bound with `#{...}`. With a standard Executor, a successful insert returns the affected row count; when a constraint is violated, the database raises an error rather than MyBatis returning 0 as a duplicate check result.

In MyBatis-Spring, JDBC errors pass through the exception translation mechanism and may be categorized as `DuplicateKeyException` or the broader `DataIntegrityViolationException` hierarchy depending on the driver and translation strategy.

## 6. Translating conflicts into business errors

Suppose the example's insert statement only expects product-code conflicts within the business scope being classified:

```java
public class ProductCodeAlreadyExistsException extends RuntimeException {
    public ProductCodeAlreadyExistsException(long tenantId,
                                              String code,
                                              Throwable cause) {
        super("Product code already exists in tenant " + tenantId + ": " + code,
                cause);
    }
}
```

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional
    public void create(long tenantId, String code, String name) {
        try {
            productMapper.insert(tenantId, code, name);
        } catch (DuplicateKeyException ex) {
            throw new ProductCodeAlreadyExistsException(tenantId, code, ex);
        }
    }
}
```

`DuplicateKeyException` belongs to `org.springframework.dao`. The service assumes the Mapper and transaction manager use the right data source, the method is called through the transaction proxy, and a standard write execution path is used.

If the table has multiple distinct unique constraints, do not automatically treat every duplicate key error as a duplicate `code` error. Identify the specific constraint involved in a persistence-handling layer with a clear contract.

Preserve the root cause for diagnostics. The business exception is a runtime exception in this example, so when propagated across the transaction boundary it still conforms to Spring's default rollback rules.

### 6.1. Pre-checks can still be used, but only as an aid

You can check whether a code exists to provide early notifications or serve the UI. However, after the check, you must still perform the insert under `UNIQUE` protection and handle remaining contention.

Do not write logic assuming "we already checked, so a duplicate error cannot happen." The window between SELECT and INSERT always matters when multiple transactions run concurrently.

## 7. When you want a conflict to become a normal result branch

Some business flows do not treat "key already exists" as an operation error. PostgreSQL can use `ON CONFLICT` with an explicit rule:

```xml
<insert id="insertIfAbsent">
    INSERT INTO product (tenant_id, code, name)
    VALUES (#{tenantId}, #{code}, #{name})
    ON CONFLICT (tenant_id, code) DO NOTHING
</insert>
```

On a standard execution path, the affected row count can indicate whether a row was added or the operation was skipped due to conflict:

```java
int affected = productMapper.insertIfAbsent(tenantId, code, name);
if (affected == 0) {
    // Key already exists according to this statement's conflict mechanism.
}
```

The Mapper must declare an additional method with matching parameters. The syntax and affected-row conventions of other database engines must be verified separately.

`DO NOTHING` does not mean the existing data matches the new data. If the name or attributes differ, business rules must decide whether that is a valid replay or a conflict that needs to be reported.

Similarly, an upsert with `DO UPDATE` is a decision to modify the existing row, not merely a way to suppress errors. An unconditional update can overwrite data from an earlier winning request.

## 8. Transaction notes after a constraint error

After a statement violates a constraint, whether the transaction can continue depends on the database engine and how transactions are coordinated. Some environments prevent the transaction from continuing normally until it is rolled back.

Do not catch a duplicate error and arbitrarily run additional statements in the same transaction assuming all state remains valid.

If the "already exists" branch should be a normal flow, a properly designed conflict statement can be easier to coordinate than throwing an error and trying to continue on a failed transaction. If you need to re-read after an error, define an appropriate rollback boundary and read transaction.

### 8.1. Batches and deferred constraints shift when errors surface

With `ExecutorType.BATCH`, errors may surface during flush or commit rather than immediately at each Mapper call. Do not use the immediate return value as the actual row count of an insert confirmed by the database.

If the schema allows deferring a constraint check, the error may also arrive at transaction completion time. A `try/catch` wrapping only the Mapper call inside the service may not catch an error that occurs when the Spring proxy commits after the method returns.

The error-handling example above suits standard insert paths and immediate constraint checks. When changing the Executor or constraint characteristics, re-verify where errors are caught.

## 9. Normalization, collation, and the meaning of "equal"

Constraints compare according to the data type, collation, and expressions applied by the database. Business rules must clarify cases such as:

- Are `P-100` and `p-100` considered the same code?
- Is leading/trailing whitespace significant?
- Are different Unicode representations of a character considered equivalent?

If Java code normalizes one way while the database permits other write paths that do not follow suit, a constraint on the raw column may fail to enforce the business's actual notion of uniqueness.

You may need to store normalized values, use an appropriate collation, or use an expression/functional index depending on the DBMS's capabilities. Rules must be consistent across all writers and the constraint's comparison semantics.

Do not simply lowercase every string in the service and treat it as a universal solution for all data. Normalization should follow the specific contract for the code, language, and business domain.

## 10. Soft delete requires a dedicated design

If codes only need to be unique among non-soft-deleted records, a table-wide `UNIQUE(tenant_id, code)` can be too strict because deleted rows still occupy the key.

With PostgreSQL, an alternative design can use a partial unique index:

```sql
CREATE UNIQUE INDEX uq_active_product_tenant_code
ON product (tenant_id, code)
WHERE deleted_at IS NULL;
```

The example assumes the table has a `deleted_at` column and serves as a replacement for a whole-table unique policy, not an extra requirement added while keeping a stricter conflicting constraint.

Do not arbitrarily create `UNIQUE(tenant_id, code, deleted_at)` and claim it limits active rows to one when `deleted_at=NULL`. Null handling in unique constraints and partial index support vary by database engine.

You also need to define restore behavior for deleted rows: if a new row has reused the code, restoring the old row may hit a conflict and requires a clear business policy.

## 11. UNIQUE supports idempotency but is not the whole contract

A unique key on `(client_id, request_key)` can prevent two concurrent requests from creating two records for the same replay key.

However, the application also needs to know:

- Does the same request key carry the same input payload?
- Is the previous request still processing, succeeded, or failed?
- What result should be returned for the repeated call?
- Are external side effects safe to replay?

If the same key arrives with different content, silently returning success can mask an API usage bug. If an event is emitted before the insert commits, a constraint on the table does not automatically undo the emitted event.

Treat the unique key as a tool to protect an operation's identity, then design completion states and related side effects as required. It does not automatically create an exactly-once processing guarantee across multiple systems.

## 12. Adding constraints to tables that already have data

Before migrating, you can find duplicate groups:

```sql
SELECT tenant_id, code, COUNT(*) AS duplicate_count
FROM product
GROUP BY tenant_id, code
HAVING COUNT(*) > 1;
```

If business logic uses different normalization rules, the check query must apply those same rules. Also check for nulls or invalid values before applying `NOT NULL` requirements.

Do not randomly delete duplicate rows just so DDL can run. You must decide whether to merge, archive history, or fix foreign-key references according to business rules.

When adding a constraint to a table actively receiving writes, use a migration plan suited to the database's capabilities. Checking data beforehand does not guarantee new duplicates will not appear before the constraint takes effect.

## 13. Verifying with two real transactions

A meaningful concurrency test needs two independent sessions or transactions trying to write the same business key:

1. Set up the tenant and ensure the test key does not yet exist.
2. Bring both tasks close to the same starting point before inserting.
3. Have each task call the real service/Mapper path and complete its own transaction.
4. Collect success, conflict, and any other error outcomes.
5. Re-read after both transactions finish and verify only one valid row exists for that key.

Do not place a wait point forcing both to get past the insert before allowing commits: one insert may be waiting on the other transaction, causing the test to create an artificial hang that does not reflect its goal.

Additional cases to verify:

| Case | Expectation per example contract |
|---|---|
| Same tenant, same code | No two rows violate uniqueness after completion |
| Different tenants, same code | Permitted by the composite unique constraint |
| One transaction rolls back | Competing outcome aligns with final state, without assuming immediate failure |
| Different casing or whitespace | Matches designed comparison rules |
| Duplicate error handler | Preserves root cause and maps to the right business error |

Mocking a Mapper to throw a pre-baked `DuplicateKeyException` only tests Java error-handling logic. It does not prove the real schema has the constraint or that the database properly arbitrates two competing writes.

## 14. Protection scope of constraints

`UNIQUE` enforces uniqueness according to the declared key and comparison rules. It does not prevent negative balances, lost updates, invalid state transitions, or cross-table conflicts.

If data is partitioned across multiple independent databases, a local constraint does not automatically guarantee global uniqueness across all sources. Identifier scoping and appropriate coordination mechanisms are required.

Within a single database, place uniqueness invariants in the schema, bind SQL explicitly, and handle conflicts at the proper transaction boundary. That combination allows MyBatis to execute SQL cleanly while keeping a shared data safeguard across concurrent write paths.
