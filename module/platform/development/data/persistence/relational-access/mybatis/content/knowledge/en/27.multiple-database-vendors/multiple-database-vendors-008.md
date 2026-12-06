# Calling Stored Procedures with statementType CALLABLE

MyBatis can invoke stored procedures through JDBC `CallableStatement`. In mapper XML, declare `statementType="CALLABLE"`, use call syntax compatible with the JDBC driver, and explicitly describe `IN`, `OUT`, and `INOUT` parameters.

Unlike a query that only returns a list, a procedure can simultaneously modify data, populate outputs onto parameter objects, and return one or more result sets. Therefore, clarify the result contract, transaction boundaries, and database engine differences before writing the mapper.

## 1. CALLABLE Changes Statement Type, Not Implicit Contracts

MyBatis supports statement types including `PREPARED`, `STATEMENT`, and `CALLABLE`. With `CALLABLE`, the infrastructure uses the corresponding JDBC API to register outputs and execute the call.

```text
Mapper method
      |
      v
Mapped statement with statementType=CALLABLE
      |
      v
CallableStatement
      |
      +-- bind IN
      +-- register OUT/INOUT
      +-- execute appropriate procedure/function
      +-- read result sets and outputs
```

`CALLABLE` does not automatically do the following:

- Create the procedure in the database.
- Discover all parameters by the procedure's name.
- Turn outputs into an arbitrary Java return value.
- Guarantee one call syntax runs identically across all vendors.
- Treat every business result code as an exception automatically.

The application must still declare the exact order, mode, and JDBC type.

## 2. Distinguishing Result Channels

| Channel | Example | How to Think About It |
|---|---|---|
| OUT parameter | `remaining_quantity` | Value is populated onto a property of the parameter object |
| INOUT parameter | Input sequence number then updated | Both supplies input value and receives post-execution value |
| Result set | List of orders | Needs result mapping like other queries |
| JDBC update count | Row count reported by driver for an operation | Do not assume it is a business success code |
| Routine return value/status | Vendor-specific function value or status | Needs appropriate return-parameter syntax/registration |

A procedure returning code `0` via OUT does not mean the mapper method should return `int` and automatically receive that 0. A mapped method's return value and OUT properties are two separate channels.

## 3. Parameter Modes

| Mode | Meaning | Main Requirement |
|---|---|---|
| `IN` | Passes data into the procedure | Value or null bound with the right JDBC type |
| `OUT` | Receives data from the procedure | Appropriate JDBC type and property to receive output |
| `INOUT` | Passed in and received back | Ability to read input value and write output value |

Example binding:

```text
#{resultCode, mode=OUT, jdbcType=INTEGER, javaType=java.lang.Integer}
```

`resultCode` is a property path in the MyBatis parameter object, not syntax referencing a local variable name inside the procedure.

For OUT/INOUT, declaring `jdbcType` explicitly is required by MyBatis's output-registration mechanism. `javaType` can be helpful or required when type inference is ambiguous, especially with maps or custom types.

Use wrappers such as `Integer` or `Long` for nullable outputs. A primitive type cannot clearly express SQL null or an "output not yet populated" state.

## 4. Concrete SQL Server Example

To avoid assuming all vendors share the same DDL/call syntax, the main example uses SQL Server. The procedure accepts an SKU and requested reserve quantity, then returns:

- `result_code = 0`: available quantity was decremented.
- `result_code = 10`: not applied, because SKU does not exist or quantity is insufficient.
- `remaining`: remaining quantity on success; null when not applied.

Table:

```sql
CREATE TABLE dbo.inventory (
    sku_id BIGINT PRIMARY KEY,
    available_quantity BIGINT NOT NULL,
    CHECK (available_quantity >= 0)
);
```

Procedure, created via an appropriate batch/migration:

```sql
CREATE PROCEDURE dbo.reserve_stock
    @sku_id BIGINT,
    @quantity BIGINT,
    @result_code INT OUTPUT,
    @remaining BIGINT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    IF @quantity <= 0
    BEGIN
        THROW 50001, 'quantity must be positive', 1;
    END;

    SET @result_code = 10;
    SET @remaining = NULL;

    DECLARE @changed INT;

    UPDATE dbo.inventory
    SET available_quantity = available_quantity - @quantity
    WHERE sku_id = @sku_id
      AND available_quantity >= @quantity;

    SET @changed = @@ROWCOUNT;

    IF @changed = 1
    BEGIN
        SET @result_code = 0;
        SELECT @remaining = available_quantity
        FROM dbo.inventory
        WHERE sku_id = @sku_id;
    END;
END;
```

The example does not commit inside the procedure; the caller manages the transaction. When the caller holds an active transaction, the update and post-update read occur within that scope.

`SET NOCOUNT ON` suppresses intermediate SQL Server update-count messages, but does not replace the OUT `result_code` and does not invalidate `@@ROWCOUNT` as used in this procedure.

## 5. Mutable Parameter Object to Receive OUT

```java
package example.inventory;

public class ReserveStockCall {
    private long skuId;
    private long quantity;
    private Integer resultCode;
    private Long remaining;

    public long getSkuId() {
        return skuId;
    }

    public void setSkuId(long skuId) {
        this.skuId = skuId;
    }

    public long getQuantity() {
        return quantity;
    }

    public void setQuantity(long quantity) {
        this.quantity = quantity;
    }

    public Integer getResultCode() {
        return resultCode;
    }

    public void setResultCode(Integer resultCode) {
        this.resultCode = resultCode;
    }

    public Long getRemaining() {
        return remaining;
    }

    public void setRemaining(Long remaining) {
        this.remaining = remaining;
    }
}
```

The object provides setters for outputs so MyBatis can populate values after the call. Do not use an immutable record and expect MyBatis to mutate OUT components like this mutable JavaBean.

Each call should have its own parameter object. Do not share one `ReserveStockCall` instance across multiple requests or threads because outputs will overwrite each other.

## 6. Mapper XML Calling the Procedure

Interface:

```java
package example.inventory;

public interface StockProcedureMapper {
    void reserveStock(ReserveStockCall call);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.StockProcedureMapper">
    <update id="reserveStock"
            parameterType="example.inventory.ReserveStockCall"
            statementType="CALLABLE">
        {call dbo.reserve_stock(
            #{skuId, mode=IN, jdbcType=BIGINT},
            #{quantity, mode=IN, jdbcType=BIGINT},
            #{resultCode, mode=OUT, jdbcType=INTEGER, javaType=java.lang.Integer},
            #{remaining, mode=OUT, jdbcType=BIGINT, javaType=java.lang.Long}
        )}
    </update>
</mapper>
```

Placeholders bind positionally in the order they appear in the call. Java property names do not automatically reorder procedure parameters. If two outputs of the same type are swapped, the SQL may run while the application reads the wrong meaning.

The mapper passes a parameter bean directly, so XML accesses `skuId`, `quantity`, `resultCode`, `remaining`. If `@Param("call")` is added to the interface parameter, paths must match such as `call.skuId` rather than leaving XML unchanged and expecting the wrapper name to have no effect.

The method returns `void` to make the output contract clear: after the call, read the populated properties on `call`. Do not rely on the procedure's update count as a business result code.

## 7. Service Handling Output Inside a Spring Transaction

```java
package example.inventory;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockProcedureService {
    private final StockProcedureMapper stockProcedureMapper;

    public StockProcedureService(StockProcedureMapper stockProcedureMapper) {
        this.stockProcedureMapper = stockProcedureMapper;
    }

    @Transactional
    public long reserve(long skuId, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        ReserveStockCall call = new ReserveStockCall();
        call.setSkuId(skuId);
        call.setQuantity(quantity);

        stockProcedureMapper.reserveStock(call);

        if (call.getResultCode() == null) {
            throw new IllegalStateException("Procedure did not return resultCode");
        }
        if (call.getResultCode() != 0) {
            throw new IllegalStateException("Unable to reserve requested quantity");
        }
        if (call.getRemaining() == null) {
            throw new IllegalStateException("Procedure did not return remaining quantity");
        }

        return call.getRemaining();
    }
}
```

The service must be invoked through the appropriate Spring transaction infrastructure, with the mapper and transaction manager using the same data source. A successful output does not prove the outermost transaction has committed; a subsequent step can still trigger a rollback.

A procedure returning a failure code does not automatically cause Spring to roll back. In the example, the service converts an unsuccessful outcome into a runtime exception. With other procedures, a failure code may follow provisional changes; code must understand the contract to end the transaction properly.

Conversely, an SQL error thrown by the procedure can be translated by the driver and MyBatis-Spring into an appropriate data-access exception. Do not catch and ignore it just to keep using a potentially failed transaction.

## 8. INOUT Requires Both Input Value and Output Target

Example binding for a value adjusted by a procedure:

```text
#{adjustedQuantity, mode=INOUT, jdbcType=BIGINT, javaType=java.lang.Long}
```

Before the call:

```java
call.setAdjustedQuantity(12L);
```

After the call, the getter can return the adjusted value per the routine's contract.

This is an example of an INOUT property for a bean/procedure with a matching declaration, not an existing property on `ReserveStockCall` above. To apply it, add the property and update the procedure signature and call accordingly.

Do not declare `OUT` for a parameter whose initial value the procedure needs to read. Nor declare `IN` expecting MyBatis to write back a value modified by the procedure.

## 9. Procedures Returning a Result Set

For a read-only procedure returning a single result set, you can use `<select>`:

```xml
<select id="findRecentOrders"
        statementType="CALLABLE"
        resultMap="orderRowResult"
        useCache="false">
    {call dbo.find_recent_orders(
        #{customerId, mode=IN, jdbcType=BIGINT}
    )}
</select>
```

The corresponding interface can return `List<OrderRow>`, with `orderRowResult` mapping the actual columns returned by the procedure. Class/result map names in this snippet illustrate a separate routine and must be defined in the application.

If the procedure both modifies data and returns a result set, do not declare it as a plain read query and ignore its write effects. With MyBatis versions supporting `affectData`, use the appropriate configuration:

```xml
<select id="changeAndReturnOrders"
        statementType="CALLABLE"
        resultMap="orderRowResult"
        affectData="true"
        flushCache="true"
        useCache="false">
    {call dbo.change_and_return_orders(
        #{batchId, mode=IN, jdbcType=BIGINT}
    )}
</select>
```

Verify support in the version in use, how the procedure returns results, and transaction management. The output-only `<update>` in the main example does not need to be changed to `<select>` just to receive OUT parameters.

## 10. Multiple Result Sets and REF CURSOR

A procedure can return multiple result sets or return a cursor via OUT depending on the vendor mechanism.

With multiple result sets, declare result maps, result set names, and corresponding relationships if building an object graph. The `resultSets` attribute and related association/collection mappings do not infer the contract from the order of SELECTs inside the procedure.

Check:

- In what order the result sets appear.
- Whether intermediate update counts exist.
- Which result sets link on which keys.
- When outputs become available according to the driver's mechanism.

For Oracle REF CURSOR, an OUT binding may need `jdbcType=CURSOR` and a corresponding `resultMap`, such as:

```text
#{orders, mode=OUT, jdbcType=CURSOR, resultMap=orderRowResult}
```

This is not a scalar output like `Long`. The receiving property type, result map, and procedure signature must align with MyBatis/Oracle driver support.

Do not treat REF CURSOR, multiple JDBC result sets, and Java `Cursor<T>` as three interchangeable names for the same contract. They have different declarations and lifecycles.

## 11. Return Value Differs from Regular OUT

JDBC also has an escape form returning a value:

```text
{? = call routine_name(...)}
```

In MyBatis, the return placeholder can be expressed with a corresponding OUT placeholder. However, the meaning of that value depends on whether the routine is a function or a vendor procedure/status and driver capabilities.

Do not convert every procedure into `? = call` just to try getting a success code. If the existing contract uses an OUT parameter, keep the OUT parameter in its proper position.

If the routine inserts and returns a new key, expose the key through an OUT parameter, result set, or return value supported by the routine. Do not assume adding `useGeneratedKeys` is enough to retrieve keys generated deep inside a procedure.

## 12. Caching Must Reflect the Call's Effects

A procedure that writes data should not be replaced by a stale cached result. For write mapped statements like `<update>`, MyBatis has default cache-flushing rules matching the command type, though related namespaces still must be considered.

With `<select statementType="CALLABLE">`:

- `useCache=false` disables second-level cache for the call.
- OUT/INOUT are incompatible with standard second-level caching; MyBatis checks restrictions on such parameter modes when caching is enabled.
- Disabling second-level cache does not disable all local-cache effects along the query path.
- If the routine has write effects, configure dirty/flush/transaction settings properly rather than just naming the Java method "update."

A procedure can modify multiple tables that MyBatis cannot parse from `{call ...}`. Caches in other namespaces or other instances still require appropriate invalidation strategies.

## 13. Transactions: Who Owns Commit?

Establish one clear transaction owner. In the main example, Spring opens the transaction, the procedure runs SQL without committing itself, and Spring decides commit/rollback.

Some routines or vendor mechanisms can self-commit, use autonomous transactions, or produce side effects outside the caller's transaction scope. In those cases, a Spring rollback does not automatically undo every effect.

Check specifically:

- Does the procedure contain internal commit/rollback statements?
- Does the database allow those statements in the caller's context?
- Are internal tables/operations properly transactional?
- Does the routine send notifications or call external services?
- Does catching errors inside the procedure turn failures into OUT codes?

Do not treat a procedure call as an "automatically atomic black box." It needs a tested transaction contract just like mapper SQL.

A JDBC rollback also does not revert OUT properties already populated on the Java bean. The `call` object may still hold values even if the transaction later rolls back; that state is not evidence that data was persisted.

## 14. Vendor Differences

| Vendor | Points to Verify |
|---|---|
| SQL Server | Procedure schema, OUTPUT parameters, return status, result sets, and update-count notices |
| Oracle | Schema/package/routine names, NUMBER/DATE types, OUT cursors, and result mapping |
| PostgreSQL | Function vs. procedure distinction and how the driver handles JDBC escapes, including `escapeSyntaxCallMode` when relevant |
| MySQL | Routine signature, IN/OUT/INOUT, and how the JDBC driver supports metadata/results |

`{call ...}` syntax is a JDBC starting point, not a guarantee that routines across vendors share DDL and semantics.

You can use statements by `databaseId` to separate vendor calls:

```xml
<update id="reserveStock"
        databaseId="sqlserver"
        statementType="CALLABLE">
    {call dbo.reserve_stock(...)}
</update>

<update id="reserveStock"
        databaseId="oracle"
        statementType="CALLABLE">
    {call warehouse_pkg.reserve_stock(...)}
</update>
```

`...` here abbreviates bindings defined per the real signature, not runnable code as written. Each variant needs the right JDBC types, modes, and output contract for its vendor.

Sharing the same ID only keeps the Java invocation stable; it does not make two procedures share business semantics.

## 15. Testing the Procedure Contract

For the `reserve_stock` example, cover at least:

| Case | Expectation |
|---|---|
| Sufficient stock | OUT resultCode 0, accurate remaining, data decremented upon commit |
| Insufficient stock | Non-success code, remaining per contract, no over-allocation |
| Nonexistent SKU | Does not report successful reservation |
| Invalid quantity | Rejected per application/database contract |
| Internal SQL error | Exception or error code handled properly, never proceeds as success |
| Subsequent write fails after procedure | Procedure effects roll back if designed in the same transaction |
| Null OUT | Bean can represent it and service checks per contract |
| Two concurrent calls | Business invariants still hold |
| Accompanying result set | Mapping and row ordering are right |
| Packaged artifact / runtime driver | Signature/call syntax works in deployment environment |

After rollback, read back using an independent context to verify real data. Do not inspect only the output bean.

Use a representative database/driver. Mocking the mapper does not confirm parameters are registered in the right positions, JDBC types, or procedure behavior.

## 16. Common Pitfalls

| Symptom | Where to Check |
|---|---|
| Error binding OUT or missing JDBC type | Are `mode` and `jdbcType` declared properly? |
| OUT not populated | Are property/setter, parameter path, and binding order accurate? |
| Procedure runs but wrong code is read | Were parameters swapped or was update count confused with OUT? |
| Routine not found | Schema/package, signature, execute permissions, and function vs. procedure kind |
| Empty or misstructured result set | Result map and intermediate results emitted by the routine |
| Cache error with OUT/INOUT | Check `useCache` and cache behavior of the CALLABLE statement |
| Spring rolls back yet data remains | Does the routine self-commit or act outside the transaction? |
| Fails only on one vendor | JDBC escape syntax, JDBC types, and driver capabilities differ |
| Output is accurate but business response is wrong | Service did not translate result codes into appropriate business decisions |

When diagnosing, keep a minimal procedure-call reproduction with the same JDBC driver and verify signature, parameter order, and mapping step by step. Do not tweak `javaType` or `mode` at random just to get past startup errors.

## 17. Implementation Principles

Declare `CALLABLE` with exact call syntax and parameter list; use a dedicated bean for outputs; clearly separate OUT codes, result sets, return values, and update counts. Keep transaction ownership clear and test both commit and rollback on the target database.

When supporting multiple vendors, separate calls using `databaseId` if needed while keeping an equivalent Java contract. Stored procedures remain part of the MyBatis data-access path: they require explicit mapping, resource management, caching rules, and error handling just like other statements.
