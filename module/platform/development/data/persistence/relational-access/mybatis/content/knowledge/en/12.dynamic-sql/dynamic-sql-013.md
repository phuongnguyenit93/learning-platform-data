# Preventing Dynamic SQL from Generating Unconditional UPDATE or DELETE Statements

A dynamic SQL statement can be syntactically valid yet affect a much broader scope than intended. In MyBatis, this commonly happens when all conditions inside `<where>` reside within `<if>` branches. When none of the branches are selected, `<where>` omits the `WHERE` keyword while the `UPDATE` or `DELETE` statement still executes.

For example, an operation intended to delete orders for a specific customer can turn into:

```sql
DELETE FROM orders
```

The goal in the **Dynamic SQL** chapter of the **MYBATIS** module is to design so that missing or invalid input causes the operation to be rejected or match zero rows, rather than silently widening the affected dataset.

What must be guaranteed is not merely "the SQL contains the word WHERE". It is that **every write operation affects only the scope permitted by the business contract**.

## 1. How a Statement Loses Its Conditions

Consider this mapper:

```xml
<delete id="deleteOrders">
    DELETE FROM orders
    <where>
        <if test="customerId != null">
            AND customer_id = #{customerId}
        </if>
        <if test="status != null">
            AND status = #{status}
        </if>
    </where>
</delete>
```

If at least one parameter is present, the mapper generates a `WHERE` clause. If both parameters are `null`, no branch generates SQL:

```sql
DELETE FROM orders
```

`<where>` is doing its job accurately: not emitting an empty `WHERE` clause. It does not know this is a delete command that should have been blocked.

The same issue occurs with updates:

```xml
<update id="changeStatus">
    UPDATE orders
    SET status = #{newStatus}
    <where>
        <if test="id != null">
            AND id = #{id}
        </if>
    </where>
</update>
```

When `id=null`:

```sql
UPDATE orders
SET status = ?
```

Adding another optional condition does not address the root cause. You must define explicitly which conditions are mandatory.

## 2. Define the Row-Selection Contract Before Writing the Mapper

Different operations require different conditions:

| Operation | Scope to Preserve |
| --- | --- |
| Edit a single order | ID or unique key, plus tenant scope if applicable. |
| Delete a set of orders | Non-empty ID set, plus permitted scope. |
| Update with concurrency control | Row-identifying key and expected version. |
| Close expired records | Business scope plus mandatory timestamp cutoff. |
| Multi-row admin operation | Separate contract, separate permissions, and explicit limits. |

Do not reuse a single `deleteByOptionalFilters` method for deleting one row, deleting a group, and cleaning up system-wide data.

Method names should reflect scope, such as:

```java
deleteById(...)
deleteByIds(...)
updateStatusByIdAndVersion(...)
deleteExpiredTemporaryOrders(...)
```

From that contract, determine which inputs must be rejected before calling the Mapper and which conditions must always appear in the SQL.

## 3. Keep Mandatory Conditions as Static Parts of the SQL

If an operation is only allowed to delete a single order, the ID is not an optional filter.

```java
public interface OrderMapper {
    int deleteById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

```xml
<delete id="deleteById">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</delete>
```

Even if the application changes other filters, the two scope-defining predicates remain present.

This is easier to reason about than:

```xml
<where>
    <if test="tenantId != null">
        AND tenant_id = #{tenantId}
    </if>
    <if test="id != null">
        AND id = #{id}
    </if>
</where>
```

If a parameter is mandatory, do not represent it in the mapper as an optional choice that can be omitted.

### Tenant Scope Does Not Substitute for ID

The following statement can still delete a large number of rows:

```sql
DELETE FROM orders
WHERE tenant_id = ?
```

It has a `WHERE` clause, yet fails the "delete one order" contract.

Likewise, `WHERE deleted = FALSE` or `WHERE status = 'DRAFT'` can match most of the table. Keep predicates that identify the target row or row set, not just any arbitrary condition.

### Scope Parameters Must Come from a Trusted Source

`tenantId` must be obtained from an authenticated access context. Do not treat a client-supplied tenant ID as sufficient authorization to act within that tenant.

Using primitive `long` avoids `null` at the signature level, but does not prove the value is valid for business rules or permissions. Domain and authorization constraints must still be enforced at the application layer.

## 4. Validate Input Before Building SQL

A status-change command might hold:

```java
public class ChangeStatusCommand {
    private Long orderId;
    private Long expectedVersion;
    private String newStatus;

    // Getters and setters.
}
```

The service validates mandatory values before calling the Mapper:

```java
@Transactional
public void changeStatus(ChangeStatusCommand command) {
    if (command == null) {
        throw new IllegalArgumentException("command is required");
    }

    if (command.getOrderId() == null
            || command.getOrderId() <= 0) {
        throw new IllegalArgumentException("orderId is invalid");
    }

    if (command.getExpectedVersion() == null
            || command.getExpectedVersion() < 0) {
        throw new IllegalArgumentException(
            "expectedVersion is invalid"
        );
    }

    if (command.getNewStatus() == null
            || command.getNewStatus().isBlank()) {
        throw new IllegalArgumentException(
            "newStatus is required"
        );
    }

    long tenantId = tenantContext.requiredTenantId();

    int affected = orderMapper.updateStatus(
        tenantId,
        command.getOrderId(),
        command.getExpectedVersion(),
        command.getNewStatus()
    );

    if (affected != 1) {
        throw new IllegalStateException(
            "Order update did not match the expected row"
        );
    }
}
```

The example assumes valid IDs are positive, versions start at 0, and `tenantContext` supplies the authenticated current tenant. These domain rules must be adapted to the actual application.

Besides being non-blank, `newStatus` must belong to allowed statuses and follow business state-transition rules.

### Mapper Updating with Version

```java
int updateStatus(
    @Param("tenantId") long tenantId,
    @Param("id") long id,
    @Param("expectedVersion") long expectedVersion,
    @Param("newStatus") String newStatus
);
```

```xml
<update id="updateStatus">
    UPDATE orders
    SET status = #{newStatus},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</update>
```

The conditions are not removed from SQL when input is missing. The `version` column supports optimistic concurrency control; it does not replace ID or tenant conditions.

The schema must have keys or unique constraints ensuring the target ID scope matches at most one row.

If no rows match, the cause could be that the record does not exist within the access scope or that the version has changed. External responses must follow business and authorization policy rather than leaking information about other tenants' records by default.

## 5. Dynamic SQL Can Live in SET While WHERE Scope Remains Fixed

A patch operation often needs to pick which columns are updated:

```xml
<update id="patchById">
    UPDATE orders
    <set>
        <if test="patch.status != null">
            status = #{patch.status},
        </if>
        <if test="patch.customerNotePresent">
            customer_note =
                #{patch.customerNote,jdbcType=VARCHAR},
        </if>
        version = version + 1
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</update>
```

The Mapper has named parameters `tenantId`, `id`, `expectedVersion`, and `patch`. The service must ensure `patch` is non-`null` and valid.

The two sections have distinct responsibilities:

- `<set>` assembles selected columns and manages commas.
- Static `WHERE` preserves the scope of rows updated.

Here `customerNotePresent` is a flag indicating the client requested editing the note. `customerNote=null` can mean a request to clear the note, so checking `customerNote != null` alone is insufficient to represent the patch.

The service must also reject patches with zero business changes. Always incrementing version ensures the `SET` clause exists, but is no reason to accept an out-of-contract empty request.

If there are no static columns in `<set>` and all branches are skipped, the UPDATE statement can be syntactically invalid. That is a different failure from missing `WHERE`; both the updated column set and affected row set must be controlled separately.

## 6. Empty ID Sets Must Result in Affecting Zero Rows

A delete-by-ID-list mapper is easily broken as follows:

```xml
<delete id="deleteByIds">
    DELETE FROM orders
    <where>
        tenant_id = #{tenantId}

        <if test="ids != null and !ids.isEmpty()">
            AND id IN
            <foreach collection="ids"
                     item="id"
                     open="("
                     separator=","
                     close=")">
                #{id}
            </foreach>
        </if>
    </where>
</delete>
```

When `ids` is empty, the `IN` clause disappears:

```sql
DELETE FROM orders
WHERE tenant_id = ?
```

It avoids an `IN ()` syntax error, yet turns "delete these IDs" into "delete all orders of the tenant".

### Approach 1: Handle Empty Sets in the Service

```java
@Transactional
public int deleteOrders(List<Long> ids) {
    if (ids == null) {
        throw new IllegalArgumentException("ids is required");
    }

    if (ids.isEmpty()) {
        return 0;
    }

    if (ids.stream().anyMatch(id -> id == null || id <= 0)) {
        throw new IllegalArgumentException("ids contains invalid value");
    }

    long tenantId = tenantContext.requiredTenantId();

    return orderMapper.deleteByIds(tenantId, ids);
}
```

The example treats `null` as an error and an empty set as a no-op. You may choose to reject empty sets too if business rules require it, but never let it widen the scope.

Add limits on ID count and authorization checks per contract. If input data might be mutated concurrently, prepare a stable copy before validating and executing.

### Approach 2: Keep a Non-Matching Branch in the Mapper

A mapper can add defense using `<choose>`:

```java
int deleteByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

```xml
<delete id="deleteByIds">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}

    <choose>
        <when test="ids != null and !ids.isEmpty()">
            AND id IN
            <foreach collection="ids"
                     item="id"
                     open="("
                     separator=","
                     close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
</delete>
```

When the list is missing or empty:

```sql
DELETE FROM orders
WHERE tenant_id = ?
  AND 1 = 0
```

Zero rows are matched. The service can still distinguish input errors from empty no-op calls rather than always succeeding silently.

`nullable="true"` on `<foreach>` only relates to handling a `null` collection in supported versions. It does not emit an always-false predicate and does not guarantee deletion scope.

## 7. Patterns That Have WHERE Yet Remain Dangerous

### WHERE 1 = 1

```xml
DELETE FROM orders
WHERE 1 = 1
<if test="id != null">
    AND id = #{id}
</if>
```

When ID is missing, the baseline condition is always true. The `WHERE` keyword is present, yet every row can still be deleted.

`WHERE 1 = 1` can be convenient for chaining conditions in some queries, but it is not a safeguard for write operations.

### Null Parameters Turning a Condition Optional

```sql
DELETE FROM orders
WHERE (? IS NULL OR id = ?)
```

If both placeholders receive a `NULL` ID, the `? IS NULL` branch is true. The predicate no longer restricts by ID.

This can be an intentional pattern for a search filter, but is inappropriate when ID is a mandatory condition for a delete operation.

### OR Escaping Tenant Scope

```sql
UPDATE orders
SET status = ?
WHERE tenant_id = ?
  AND id = ?
   OR status = 'DRAFT'
```

Due to `AND` and `OR` precedence, the `status = 'DRAFT'` branch can match records outside the tenant.

If business logic genuinely requires an alternative branch, group explicitly:

```sql
WHERE tenant_id = ?
  AND (id = ? OR external_reference = ?)
```

Parentheses preserve logical structure. Each branch inside the group must still comply with the row-selection contract.

### Condition Exists at the Wrong Query Level

A statement may contain a `WHERE` keyword inside a subquery while the outer `UPDATE` or `DELETE` still lacks the intended restriction.

Therefore, simply checking for the substring `"WHERE"` is not enough to prove a statement is safe.

## 8. Checking Row Count Is a Detection Layer, Not a Pre-SQL Blocker

Standard update or delete mappers can return the affected row count:

```java
int affected = mapper.deleteById(tenantId, id);

if (affected != 1) {
    throw new IllegalStateException("Unexpected affected row count");
}
```

This check is useful, yet runs **after the SQL has already executed**.

If a broken statement affected 10,000 rows, detecting the count does not undo the change by itself. An active transaction is needed, and the error must trigger an appropriate rollback.

Understand how your JDBC driver and database report row counts for UPDATE: some environments distinguish matched rows from actually modified rows. An update assigning the same value may not yield the same count across all configurations.

The example has `version = version + 1`, giving every matched row a clear change, though you still need to check actual driver, trigger, and database behavior.

With a `BATCH` executor, the immediate return value of each call is not necessarily the final row count. Results must be checked after flushing the batch. Do not mechanically apply `affected == 1` immediately after each call in that mode.

## 9. Transactions Must Cover Both Execution and Verification

With MyBatis integrated into Spring:

```java
@Transactional
public void deleteOne(long id) {
    long tenantId = tenantContext.requiredTenantId();

    int affected = orderMapper.deleteById(tenantId, id);

    if (affected != 1) {
        throw new IllegalStateException(
            "Delete did not affect exactly one row"
        );
    }
}
```

The example assumes:

- The call goes through Spring's transaction mechanism.
- MyBatis uses the proper `DataSource` and integrated transaction configuration.
- The exception is not caught and swallowed before the transaction mechanism handles it.
- The schema ensures the target key identifies at most one row.

With standard Spring behavior, runtime exceptions trigger rollback by default; if the application uses checked exceptions or different rollback rules, configure them accordingly.

When using `SqlSession` directly, manage the transaction explicitly:

```java
try (SqlSession session =
         sqlSessionFactory.openSession(false)) {
    try {
        OrderMapper mapper =
            session.getMapper(OrderMapper.class);

        int affected = mapper.deleteById(tenantId, id);

        if (affected != 1) {
            throw new IllegalStateException(
                "Unexpected affected row count"
            );
        }

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

Do not commit before verifying the outcome. In autocommit mode, a Java exception thrown after the call arrives too late to roll back an already committed statement.

Transactions remain the final layer preserving atomicity, not an excuse to tolerate a mapper that can arbitrarily lose its scope.

## 10. A Pre-Count SELECT Does Not Eliminate All Risk

A possible strategy is:

1. Run `SELECT COUNT(*)` with the conditions.
2. If the count is within limits, run `UPDATE` or `DELETE`.

A preview step helps for certain admin tasks, yet has two limitations:

- The `SELECT` and write statement may use different predicates due to implementation bugs.
- Data may change between the two executions.

Do not treat a small preview count as proof that the subsequent write statement is guaranteed to affect that exact number of rows.

If you need to select a specific set and act on it, determine the key set and use that exact key set in the write statement alongside mandatory access-scope predicates. Consistency between selection and write still depends on transactions, isolation levels, locking, and concurrency control.

For single-ID operations, keeping the ID in `WHERE` and verifying the count within the same transaction is usually simpler.

## 11. Additional Blocking at the SQL and Database Layers

MyBatis does not turn every `UPDATE` or `DELETE` lacking `WHERE` into an error by default. If a project wants a shared guard layer, rules can be added before statement execution.

A helpful interceptor should:

- Inspect the final SQL after dynamic branches have been resolved.
- Distinguish statement types and impact scope.
- Understand SQL structure rather than just searching strings.
- Have a dedicated policy for authorized multi-row admin operations.
- Be verified against the real dialect and syntaxes used by the project.

Regular expressions or `contains("WHERE")` are easily fooled by comments, string literals, subqueries, or CTEs. If using an SQL parser, ensure it supports the dialect and does not silently skip statements it cannot parse.

A generic interceptor is only a supplementary defense. It does not know full business contracts such as "permitted to edit one order belonging to the current tenant".

At the database level, least-privilege accounts or row-limit mechanisms can be applied when supported by the database engine and designed into project policy. Granting `UPDATE` or `DELETE` privilege on a table by itself generally does not restrict a statement to affecting a single row.

Do not rely solely on a "safe updates" option in a personal client tool, because the application's JDBC session may have different settings.

## 12. Separate Deliberate Multi-Row Operations

Some jobs need to update or delete multiple rows, such as cleaning up expired temporary orders. Do not force them through a "delete by ID" mapper using flags to bypass checks.

Create a separate contract with clear scope:

```java
int deleteExpiredTemporaryOrders(
    @Param("tenantId") long tenantId,
    @Param("cutoff") Instant cutoff
);
```

```xml
<delete id="deleteExpiredTemporaryOrders">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}
      AND temporary = TRUE
      AND expires_at &lt; #{cutoff}
</delete>
```

The example requires `cutoff` to be mandatory, and the time column type and `Instant` mapping must match MyBatis and database configuration.

Execution permissions, cutoff bounds, chunk sizes, and transactions must be designed for that job. The method name and static conditions make clear this is an intentional multi-row operation, not a side effect of missing optional parameters.

## 13. Verifying Cases Prone to Scope Expansion

A write mapper must be verified for both SQL shape and post-execution data.

| Scenario | Expectation |
| --- | --- |
| Missing mandatory ID | Rejected before Mapper or cannot turn into broad operation. |
| Empty ID set | Not executed or affects 0 rows per contract. |
| ID set with `null` or invalid value | Handled explicitly, never silently widens scope. |
| Missing tenant | Rejected; tenant predicate is not dropped. |
| ID from another tenant | Neither modified nor deleted. |
| Wrong version | Does not update row and responds per contract. |
| Empty patch | Rejected if disallowed. |
| All optional branches false | Mandatory conditions remain in SQL. |
| Contains `OR` group | Does not escape mandatory scope. |
| Row count differs from expectation | Detected and rolled back in appropriate transaction. |

Test data should include:

- Target rows.
- Non-target rows with similar statuses.
- Data from at least one other tenant when the system is multi-tenant.
- Rows sitting right on time boundaries if operating by cutoff.

After the statement runs, do not check only that the target row changed. Confirm that rows outside the permitted scope remain untouched.

You can inspect `BoundSql` to see dynamic SQL generated when parameters are missing or empty. However, checking SQL strings does not replace integration tests against a real database and transaction boundaries.

## 14. Principles to Preserve in Design

A reliable update or delete flow should exhibit a clear chain of responsibility:

```text
Determine scope and permissions
          |
          v
Validate mandatory parameters
          |
          v
Build SQL preserving mandatory predicates
          |
          v
Execute inside appropriate transaction
          |
          v
Verify outcome before commit
```

In the mapper:

- Keep ID, tenant, version, or mandatory business conditions outside branches that can be omitted.
- Define empty inputs to fail or affect nothing, never to target a larger set.
- Bind values with `#{...}`; never inject client-supplied predicates with `${...}`.
- Do not use the presence of the `WHERE` keyword as the sole safety criterion.
- Separate single-row operations, key-set operations, and multi-row maintenance operations into explicit contracts.

Dynamic SQL can remain flexible for secondary columns or auxiliary filters. The writable scope must be preserved as an invariant of the operation so missing input data can never silently become permission to edit or delete more data.
