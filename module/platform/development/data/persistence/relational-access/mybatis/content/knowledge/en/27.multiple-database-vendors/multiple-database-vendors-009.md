# IN, OUT, and INOUT Parameters in Procedure Calls

When calling a stored procedure with MyBatis, a parameter can be passed in, received out, or participate in both directions. MyBatis expresses parameter direction with `mode=IN`, `mode=OUT`, and `mode=INOUT`, combined with `statementType="CALLABLE"` to execute via JDBC `CallableStatement`.

Keep in mind that an output parameter is normally written back onto the parameter object after the call completes. It does not automatically become the mapper method's return value. An `int` returned from a mapper update also does not default to the procedure's OUT code or RETURN value.

## 1. Three Parameter Directions

| Mode | Input Sent to Procedure? | Value Received Back? |
|---|---|---|
| `IN` | Yes | Not via output parameter mechanism |
| `OUT` | Not used as a normal input value | Yes |
| `INOUT` | Yes | Yes, written back to the matching property |

`IN` is the default mode in MyBatis parameter mapping, though writing it explicitly can make procedure calls easier to read.

Example contract:

```text
requested: IN       - quantity requested for allocation
budget:    INOUT    - initial budget, then remaining budget
status:    OUT      - outcome ACCEPTED, REJECTED, or INVALID
```

With `requested=3` and `budget=10`, the procedure can return `budget=7` and `status=ACCEPTED`. The initial budget and post-call budget are two states of the same INOUT parameter.

## 2. Parameter Direction Differs from Data Type

A complete declaration can include:

```xml
#{budget,
  mode=INOUT,
  javaType=java.lang.Integer,
  jdbcType=INTEGER}
```

| Part | Role |
|---|---|
| `budget` | Property path on the parameter object |
| `mode` | Transfer direction |
| `javaType` | Java type for mapping/TypeHandler when disambiguation is needed |
| `jdbcType` | JDBC type to bind or register an output parameter |

For OUT/INOUT, `jdbcType` is essential information for `CallableStatement` to register the outgoing parameter. Do not omit it assuming MyBatis can always infer it from the database's procedure declaration.

`javaType` is even more important when the parameter is a `Map` or lacks concrete property metadata. It does not replace `jdbcType`, and `mode=OUT` does not by itself specify whether output is numeric, string, or cursor.

## 3. Concrete MySQL Procedure Example

The example below only computes budget without writing to a table or self-committing:

```sql
DELIMITER //
CREATE PROCEDURE calculate_allocation(
    IN p_requested INT,
    INOUT p_budget INT,
    OUT p_status VARCHAR(20)
)
BEGIN
    IF p_requested IS NULL OR p_requested < 0
       OR p_budget IS NULL OR p_budget < 0 THEN
        SET p_budget = 0;
        SET p_status = 'INVALID';
    ELSEIF p_requested <= p_budget THEN
        SET p_budget = p_budget - p_requested;
        SET p_status = 'ACCEPTED';
    ELSE
        SET p_status = 'REJECTED';
    END IF;
END//
DELIMITER ;
```

`DELIMITER` is a command for client tools supporting that syntax, not part of the SQL to send verbatim inside a JDBC mapper. When creating the procedure with a migration tool, use the statement delimiter that tool requires.

This is illustrative MySQL DDL. Oracle, SQL Server, and PostgreSQL define procedures/functions differently; MyBatis does not translate procedure bodies across database engines.

## 4. Using a DTO Capable of Receiving Output

```java
package com.example.procedure;

public class AllocationCall {
    private Integer requested;
    private Integer budget;
    private String status;

    public Integer getRequested() { return requested; }
    public void setRequested(Integer requested) {
        this.requested = requested;
    }
    public Integer getBudget() { return budget; }
    public void setBudget(Integer budget) { this.budget = budget; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

The DTO has setters for OUT/INOUT properties. Use wrappers like `Integer` if null is a valid value or if missing input must be recognizable.

An immutable record is not a convenient direct choice for a MyBatis contract that writes outputs back into properties after execution. You can use a mutable call object in the persistence layer and convert the result into an immutable DTO for the service/API layer.

Do not share one `AllocationCall` across threads or requests; each call needs its own input/output state.

## 5. CALLABLE Mapper with IN, OUT, and INOUT

Interface:

```java
package com.example.procedure;

public interface AllocationMapper {
    void calculate(AllocationCall call);
}
```

XML:

```xml
<mapper namespace="com.example.procedure.AllocationMapper">
    <update id="calculate" statementType="CALLABLE" flushCache="true">
        {call calculate_allocation(
            #{requested,mode=IN,jdbcType=INTEGER},
            #{budget,mode=INOUT,javaType=java.lang.Integer,jdbcType=INTEGER},
            #{status,mode=OUT,javaType=java.lang.String,jdbcType=VARCHAR}
        )}
    </update>
</mapper>
```

Main sequence:

1. MyBatis creates a `CallableStatement` from the mapped statement's SQL.
2. Registers outputs for OUT/INOUT per JDBC type.
3. Binds input values for IN/INOUT.
4. Executes the call.
5. Reads outputs and writes them back to the `budget` and `status` properties on `call`.

The example uses `<update>` because it does not ask to return a query row set. The mapper returns `void`, so JDBC's update count is not interpreted as a business outcome.

Invocation:

```java
AllocationCall call = new AllocationCall();
call.setRequested(3);
call.setBudget(10);

mapper.calculate(call);

System.out.println(call.getBudget()); // 7
System.out.println(call.getStatus()); // ACCEPTED
```

The example assumes an executor that executes calls immediately, such as SIMPLE. Do not treat a BATCH executor as an equivalent drop-in for procedures with outputs; drivers and batching impose constraints that must be verified separately.

## 6. Parameter Positions in the Call Must Match DB Declaration

Java property names do not automatically turn the call into a DB named-parameter invocation. MyBatis/JDBC still binds `?` positions in the order they appear in the call string.

In the example:

```text
Position 1 -> requested -> IN
Position 2 -> budget    -> INOUT
Position 3 -> status    -> OUT
```

Swapping two placeholders without changing the procedure signature can cause data-type errors or assign values to the wrong meanings.

The name `requested` does not have to match `p_requested` inside the procedure, yet direction, position, and type must be compatible. Also check the procedure's schema/package when duplicate names or overloads exist in the DB.

Do not take an arbitrary procedure name from a request and interpolate it into SQL. Define supported calls in mappers and bind business data with `#{...}`.

## 7. When Using @Param or Map

If the interface changes to:

```java
void calculate(
    @org.apache.ibatis.annotations.Param("call") AllocationCall call
);
```

XML needs matching paths:

```xml
#{call.requested,mode=IN,jdbcType=INTEGER}
#{call.budget,mode=INOUT,javaType=java.lang.Integer,jdbcType=INTEGER}
#{call.status,mode=OUT,javaType=java.lang.String,jdbcType=VARCHAR}
```

Do not add `@Param("call")` while leaving every property as if the object were still the direct root.

You can use a mutable map:

```java
Map<String, Object> args = new java.util.HashMap<>();
args.put("requested", 3);
args.put("budget", 10);
// status can be written by MyBatis after execute.
```

With a map, declaring `javaType` explicitly for outputs avoids ambiguity when no initial value exists or it is null. A DTO is usually easier to maintain when a procedure has many parameters because names and types are expressed in a Java contract.

Do not use an immutable map if MyBatis needs to write outputs into it.

## 8. Null Must Have Clear Meaning Across All Three Layers

A null IN, an unassigned OUT, and a null INOUT are distinct cases:

- A null IN is bound as input under the specified JDBC type.
- An OUT needs no meaningful initial value in Java, only a target to receive the result.
- A null INOUT acts both as a null input and as a slot to receive post-processing output.

The procedure must define how nulls are handled. Java wrappers preserve that state, but do not by themselves decide whether null is valid.

If numeric results can be null, do not convert straight to primitives skipping checks. The driver/handler must also distinguish null from 0 according to the type.

For strings, also verify empty strings, null, Unicode, and actual output length limits. How one DB or driver handles these values does not necessarily match another vendor.

## 9. OUT Parameters Differ from Result Sets and RETURN Values

A procedure call can produce several kinds of outputs:

| Kind | How to Understand It |
|---|---|
| OUT/INOUT parameter | Value at an output-registered parameter position |
| Result set | One or more row sets needing corresponding result mapping |
| Update count | Affected row count or update-count status per JDBC/driver |
| Function return / procedure return code | Value returned at a DB- and JDBC-specific position/syntax |

Making a mapper return `int` does not automatically pick an integer OUT parameter as the return value. On the update path, `int` is normally the update count returned by the executor, not `status` or `returnCode` inside the DTO.

A JDBC function call can use an escape form like:

```text
{? = call function_name(?) }
```

The first position is the return slot, shifting the indices of remaining parameters. How functions, procedures, and return codes are called must be determined per vendor/driver; do not switch `{call ...}` to that form merely because you want the mapper to return a number.

If a procedure returns data tables, configure appropriate result maps/result sets. An OUT cursor in some DBs also has its own JDBC type, result mapping, and lifecycle requirements; it is not equivalent to an OUT large VARCHAR.

## 10. Numeric Types and numericScale for Outputs

Decimal output example:

```xml
#{total,
  mode=OUT,
  javaType=java.math.BigDecimal,
  jdbcType=DECIMAL,
  numericScale=2}
```

`numericScale` can participate in registering numeric parameters through JDBC. It does not replace the procedure's precision/scale definition, DB column types, or business rounding rules.

Verify large values, fractional digits, nulls, and read-back behavior on each driver. Do not switch to `double` just to avoid declaring exact output types, as that can lose decimal precision.

For vendor-specific types such as arrays, objects, or cursors, writing `javaType` alone is not enough. Appropriate JDBC types/TypeHandlers and driver support contracts are required.

## 11. Caching and Procedure Calls with Outputs or Write Effects

Caching SELECT results does not share the same contract as executing a procedure with outputs. In MyBatis, second-level cache does not support caching stored procedure calls with OUT parameters like ordinary cached queries; set `useCache=false` on the corresponding SELECT CALLABLE path.

If using `<select statementType="CALLABLE">` for a procedure that writes data or must run every time, also consider local cache. `useCache=false` does not turn off local cache. An appropriate flush setting prevents replacing an actual call with a stale result inside the session.

The main example uses `<update>`, so it goes through the executor's write path: local cache is cleared, and `flushCache=true` requests invalidation of related caches per configuration. This still does not make MyBatis automatically detect every table the procedure touches.

If a procedure modifies tables cached in other namespaces, an explicit invalidation policy is needed. Internal DB logic does not supply a cache dependency map to MyBatis.

## 12. Spring Transactions and Output Are Not the Same Milestone

In Spring, CALLABLE mappers should share the same template/factory/data source as the use case's transaction manager:

```java
@Transactional(transactionManager = "appTransactionManager")
public AllocationResult calculate(int requested, int budget) {
    AllocationCall call = new AllocationCall();
    call.setRequested(requested);
    call.setBudget(budget);

    mapper.calculate(call);

    return new AllocationResult(call.getBudget(), call.getStatus());
}
```

`AllocationResult` here is the service's result DTO. The example procedure only computes, whereas for write procedures distinguish:

```text
Receiving OUT status
    does not mean
The business transaction committed successfully
```

Errors can still happen in later steps or when the transaction completes. Java properties already populated with outputs also do not revert to old values if JDBC rolls back.

If the procedure returns a business error code via OUT instead of throwing a DB error, Spring does not automatically interpret that code as requiring rollback. The service must interpret the result and throw an exception or mark rollback per contract.

Do not manually call commit/rollback on `SqlSessionTemplate`. Also know whether the procedure self-commits, uses autonomous transactions, or touches external resources; those semantics can fall outside the rollback scope managed externally by Spring.

## 13. Vendor Differences to Verify

| Aspect | What to Check |
|---|---|
| Procedure vs. function | How the DB distinguishes them and what syntax JDBC requires |
| Escape call syntax | How the driver handles `{call ...}` for the target object |
| Signature | Position, mode, overloads, schema/package |
| Data types | Booleans, numbers, date/time, strings, and vendor-specific types |
| Outputs | Returned via OUT, return code, result set, or combination |
| Update counts | Whether multiple update counts/result sets precede outputs |
| Transactions | Whether internal commits or special transaction requirements exist |
| Driver options | Whether options affect how procedure vs. function calls are distinguished |

A call working on MySQL does not prove it works identically on Oracle or PostgreSQL. Split statements by vendor when needed, while keeping the service contract clear and verifying both values and data effects.

## 14. Do Not Reuse Stale Outputs After an Error

If reusing the same DTO after a failure, some properties may still hold previous outputs or only be partially populated before the error occurred.

Therefore:

- Create a fresh call object for each independent operation whenever possible.
- Do not read outputs after an exception as if they were a complete successful result.
- Do not share mutable DTOs across threads.
- When retrying a transaction, re-initialize inputs/INOUTs to original intent rather than accidentally feeding partial outputs back as new inputs.

In the budget example, retrying with a budget already decremented by a prior call would repeat the math erroneously even if the DB rolled back. Java object state and transaction state have two separate lifecycles.

## 15. Testing Two-Way Calls

An integration test suite should cover:

| Case | What to Verify |
|---|---|
| Normal IN | Procedure receives exact values by position |
| Uninitialized OUT | Property is populated accurately after execute |
| INOUT | Input is consumed and output written back accurately |
| Null | Null is not confused with 0/false/empty contrary to contract |
| Boundary strings/numbers | No unexpected truncation or rounding |
| Business failure code | Service interprets accurately and makes the right transaction decision |
| JDBC/procedure error | Stale outputs are not used and false success is not reported |
| Repeated calls in same session | Not unexpectedly served from cache instead of executing |
| Multiple vendors/drivers | Syntax, types, and transactions are right in every supported environment |

For write procedures, verify data using a fresh transaction/session after the service call completes. Unit tests that merely assign outputs on a mocked DTO cannot prove `CallableStatement` registered the right types or that the driver reads outputs properly.

IN, OUT, and INOUT form a two-way data-transfer contract. To use them properly with MyBatis, declare CALLABLE, align positions and JDBC types, provide writable targets for outputs, and keep output parameters clearly separated from result sets, update counts, and transaction commit outcomes.
