# Reading the Cause Chain of MyBatis and JDBC Errors

A data access error often passes through multiple layers before appearing in the logs: the JDBC driver, MyBatis, the Spring integration layer, and finally the service or controller. The first line usually indicates which operation failed; the root cause may lie deeper in the exception chain or in the JDBC additional exception list.

In the **Error Diagnostics** chapter of the **MYBATIS** module, this lesson establishes how to read the cause chain to determine whether an error occurred before sending SQL, during database execution, or while mapping results back to Java objects. This reading approach applies to XML mappers, annotations, dynamic SQL, TypeHandlers, transactions, and batching, and is also useful when integrating with Spring Boot.

## 1. Why does a single error have multiple exception layers?

An illustrative example of a query rejected by the database:

```text
Application or Spring layer:
  exception representing the failed data access operation
    Caused by: related MyBatis or JDBC exception
      Caused by: SQLException from the JDBC driver
```

This is a conceptual diagram, not a mandatory structure across all versions. When using MyBatis directly, `org.apache.ibatis.exceptions.PersistenceException` is commonly encountered. When using MyBatis-Spring, certain errors are translated into the `org.springframework.dao.DataAccessException` hierarchy, such as data integrity violation errors or SQL errors. After translation, the observed chain may differ from calling `SqlSession` directly.

Each layer provides a different kind of information:

| Layer | Commonly useful information |
| --- | --- |
| Application | Use case, correlation ID, business transaction in progress |
| Spring | Data access error category that the application can handle uniformly |
| MyBatis | Statement, mapper resource, processing stage, and SQL context |
| JDBC driver | `SQLState`, vendor error code, database message |
| Database | Specific object, constraint, or operation rejected |

No single layer answers every question on its own. Reading only the outermost message easily misses details; reading only the deepest cause can lose the mapper name and business context.

## 2. Distinguishing relationships between exceptions

### 2.1. Cause: wrapped cause

Java represents causes via `Throwable.getCause()`. Stack traces typically display this relationship with `Caused by:`.

```java
Throwable cause = failure.getCause();
```

A wrapper can add context while preserving the original exception:

```java
throw new IllegalStateException("Unable to load order", failure);
```

If you only construct a new exception from the message string, this relationship is lost:

```java
// Loses the cause object and the associated stack trace.
throw new IllegalStateException(failure.getMessage());
```

When designing application layers, preserving `cause` helps operators read the real chain.

### 2.2. Next exception: JDBC additional chain

`SQLException` also has `getNextException()`. This is a separate relationship, not identical to `getCause()`.

```java
SQLException next = sqlException.getNextException();
```

Some drivers place detailed database errors in the next exception, especially during batch execution. Following `getCause()` alone to the end may leave important information unread.

Nor should you assume the next exception is always more important than the first exception. Read them in the context of the operation, `SQLState`, error code, and corresponding message.

### 2.3. Suppressed: exceptions raised while handling another error

`Throwable.getSuppressed()` typically appears when an error occurs while closing a resource inside `try-with-resources`:

```text
SQLException: query execution failed
  Suppressed: SQLException: closing statement failed
```

In this example, the execution error remains the primary error. The resource-closing error is supplementary information. Do not pick the last exception printed in the log as the "root cause" based solely on position.

### 2.4. A small graph rather than just a list

When combining cause, next exception, and suppressed exceptions, the relationships form a graph. Error-collection utilities should limit the number of nodes and avoid revisiting the same exception object. This matters more than counting how many `Caused by` lines appear.

## 3. Reading a stack trace in two directions

An effective workflow consists of two passes.

**Outside-in pass:** gather context. Identify which feature failed, which mapper was called, which statement, in which environment the error occurred, and whether it ran inside a batch or transaction.

**Inside-out pass:** identify the failure mechanism. Find the exception with the most specific information, then walk back up to connect it with the operation that triggered the error.

The deepest exception is not necessarily the cause that needs to be fixed. For example, a `SocketTimeoutException` explains the timeout mechanism but does not by itself conclude why the query was slow: it could be due to locks, system load, query plan, or network. Operational evidence is needed.

When the log contains:

```text
... 42 common frames omitted
```

those frames are abbreviated because they match the portion already printed in the outer exception. It does not mean Java lost 42 causes.

With asynchronous stack traces or executor calls, additional wrappers such as `CompletionException` or `ExecutionException` may appear. Continue reading the cause and retain the task information; do not treat these wrappers as evidence that the bug is in MyBatis.

## 4. Extracting the context MyBatis provides

A MyBatis message may contain sections like:

```text
### Error querying database. Cause: java.sql.SQLException: ...
### The error may exist in .../OrderMapper.xml
### The error may involve com.example.order.OrderMapper.findById
### The error occurred while executing a query
### SQL: SELECT id, total FROM purchase_order WHERE id = ?
```

How to read it:

- `Error querying database` indicates the general operation that failed.
- The mapper path helps locate the relevant resource.
- The statement name links the error to the method or `SqlSession` call.
- The processing stage helps narrow down the error.
- The SQL shows the actual query shape after dynamic SQL is generated.

The phrases `may exist` and `may involve` express diagnostic context. They should not be taken as proof that the XML line itself has a syntax error. For instance, the mapper may be valid while the deployed schema is missing a column.

The `?` in the SQL is a JDBC placeholder. It does not by itself prove what value a parameter holds, nor does it prove the driver sent the SQL successfully. To know the parameters, correlate the parameter mappings with controlled recorded diagnostic data.

In particular, dynamic SQL can produce different SQL statements depending on the input. When investigating, retain the generated SQL structure and relevant conditions rather than only reading the static XML template.

## 5. Identifying which stage the error occurred in

### 5.1. Before sending SQL: binding and SQL generation

Example:

```text
BindingException: Parameter 'userId' not found.
Available parameters are [id, param1]
```

Mapper:

```java
User findById(@Param("id") long id);
```

Incorrect XML:

```xml
<select id="findById" resultType="com.example.user.User">
  SELECT id, name FROM app_user WHERE id = #{userId}
</select>
```

What needs fixing is the parameter name: use `#{id}` or rename `@Param` and update consistently. This is not a reason to swap JDBC drivers or retry the query. With a binding error like this, the operation may not even have reached the step of sending a query to the database.

Dynamic SQL expression errors, nonexistent properties, or missing mapped statements should also be classified at the MyBatis layer before concluding there is a database outage.

### 5.2. When setting parameters on PreparedStatement

An error chain may contain a `TypeException`, property information, `jdbcType`, and an `SQLException` from setting parameters.

Examples of questions to answer:

- Does the Java property have the right data type?
- Can the value be `null`?
- Does the driver require a specific JDBC type when binding `null`?
- Which TypeHandler is handling that value?
- Is the mapping pointing to the wrong property?

If evidence shows that binding `null` is incompatible with the column and driver, an explicit mapping may be appropriate:

```xml
#{email,jdbcType=VARCHAR}
```

Do not add `jdbcType=VARCHAR` to every parameter as a blanket fix. The JDBC type must match the column and how the driver handles the data.

### 5.3. During database execution

If there is an `SQLException` reflecting a syntax error, constraint violation, permission error, or transaction contention, inspect all three together:

```java
sqlException.getSQLState();
sqlException.getErrorCode();
sqlException.getMessage();
```

These three fields serve different roles. `SQLState` helps classify the error, the vendor-specific error code helps look up the exact error, and the message typically identifies the specific table, column, constraint, or operation.

### 5.4. When reading and mapping ResultSet

A query may execute successfully yet fail when MyBatis converts data into Java objects:

```text
ResultMapException: Error attempting to get column ...
  Caused by: SQLException or type conversion error ...
```

Check:

- Do column names and aliases match the result map?
- Can the actual value be converted to the target Java type?
- Does the TypeHandler properly handle `null` and the data format?
- Do constructors, setters, or nested mappings match the contract?

A numeric conversion message is not enough to claim the SQL syntax is wrong. A string column might contain data that cannot be converted to a number, or the result map might be mapping the wrong column.

## 6. Using SQLState and error codes appropriately

`SQLState` is typically a five-character string; the first two characters denote the error class under the convention supported by the driver. Some common groups:

| SQLState class | General meaning | What to investigate |
| --- | --- | --- |
| `08` | Connection-related error | Network, server, closed connection, connection configuration |
| `22` | Data exception | Conversion, length, value domain, or incompatible data |
| `23` | Integrity constraint violation | Unique, foreign key, NOT NULL, or other constraint |
| `28` | Invalid connection authentication/authorization | Account and authentication configuration |
| `40` | Transaction rolled back | Contention, serialization, or transaction error needing detailed inspection |
| `42` | Syntax or access rule | SQL, object names, privileges, or dialect differences |

This table is a starting point, not a complete automated handling ruleset. A driver may not provide `SQLState`, may use proprietary conventions, or may return useful details only in the vendor error code.

For example, class `23` does not by itself state whether it is a unique key duplicate or a missing foreign-key parent record. To fix properly, read the full code, message, and related constraint.

Similarly, class `40` does not mean "retry every statement". Retrying must account for transaction boundaries, idempotency, retry count, and the outcome of the previous attempt. For a connection error during commit, the application may not know whether the server already committed the transaction; blind retries can cause duplicate side effects.

Do not hard-code handling based on an English message substring when a more stable error code is available. Messages can change across driver versions or server locales.

## 7. Example: analyzing a constraint violation error

Suppose the `createUser` operation fails and the logs show:

```text
DataIntegrityViolationException: ...
  Cause: SQLException ...
  SQLState: in class 23
  Message: violation of a unique constraint on email
```

This is illustrative data; actual exception names and messages depend on the technology stack.

Analysis sequence:

1. From the outer context, identify the mapper `UserMapper.insert` and the request correlation ID.
2. From JDBC, confirm this is a constraint violation, not a timeout.
3. Read the constraint name to see which column or group of columns is actually protected.
4. Cross-check the masked input and database state.
5. Determine whether this is a valid business conflict or a data-generation bug in the application.

A valid SQL statement can still fail because data violates uniqueness. Changing `resultMap`, increasing timeouts, or retrying with the same data will not resolve that underlying conflict.

If the application needs to return a message such as "email already exists", the error-handling layer should only translate the case where the exact constraint has been identified. Do not convert every `DataIntegrityViolationException` into the same message, because foreign key and `NOT NULL` errors require different handling.

## 8. Batch: reading the JDBC chain and per-command results

With batching, errors may not appear immediately on each mapper call. MyBatis can send the batch during `flushStatements()` or at a flush point prior to another operation, including commit according to the associated execution flow.

Therefore, a frame at `commit()` does not by itself prove the commit statement is faulty SQL. It may simply be the point where pending statements are forced to execute.

Exceptions to watch for:

- `org.apache.ibatis.executor.BatchExecutorException` carries information about the failing statement group and the associated batch exception.
- `java.sql.BatchUpdateException` has `getUpdateCounts()` along with subsequent JDBC exceptions.

Special values in the update count array include:

```java
Statement.SUCCESS_NO_INFO
Statement.EXECUTE_FAILED
```

Do not treat all negative values as having the same meaning. Do not assume the result array has one element for every input element: whether execution continues or stops on error and the array length depend on the driver.

In MyBatis, statements may be grouped into multiple batch groups. When identifying the failing record, match the statement group, the parameter order of that group, and the result returned by the driver. Do not take an index from one array and apply it directly across the entire business list without confirming how grouping works.

After a batch error, transaction state must be handled according to the transaction manager and application contract. "Some statements executed" does not mean "some statements committed".

## 9. Utility to traverse the exception structure without printing input data

The Java 17 example below collects exception class names, node relationships, and JDBC codes. It intentionally omits `getMessage()` because messages can contain SQL or sensitive values.

```java
import java.sql.SQLException;
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.Objects;
import java.util.Set;

public final class FailureSummary {
    private static final int MAX_NODES = 64;

    private FailureSummary() {
    }

    private record Entry(Throwable error, String path) {
    }

    public static String summarize(Throwable failure) {
        Objects.requireNonNull(failure, "failure");

        Set<Throwable> seen = Collections.newSetFromMap(
            new IdentityHashMap<Throwable, Boolean>()
        );
        Deque<Entry> pending = new ArrayDeque<>();
        pending.addLast(new Entry(failure, "root"));
        StringBuilder output = new StringBuilder();

        while (!pending.isEmpty() && seen.size() < MAX_NODES) {
            Entry entry = pending.removeFirst();
            Throwable current = entry.error();
            if (!seen.add(current)) {
                continue;
            }

            output.append(entry.path())
                .append(": ")
                .append(current.getClass().getName());

            if (current instanceof SQLException sql) {
                output.append(" [SQLState=")
                    .append(sql.getSQLState())
                    .append(", vendorCode=")
                    .append(sql.getErrorCode())
                    .append(']');

                SQLException next = sql.getNextException();
                if (next != null) {
                    pending.addLast(new Entry(
                        next, entry.path() + ".next"
                    ));
                }
            }
            output.append('\n');

            Throwable cause = current.getCause();
            if (cause != null) {
                pending.addLast(new Entry(
                    cause, entry.path() + ".cause"
                ));
            }

            Throwable[] suppressed = current.getSuppressed();
            for (int i = 0; i < suppressed.length; i++) {
                pending.addLast(new Entry(
                    suppressed[i], entry.path() + ".suppressed[" + i + "]"
                ));
            }
        }

        if (!pending.isEmpty()) {
            output.append("[stopped traversal at node limit]\n");
        }
        return output.toString();
    }
}
```

Example usage at an error-handling boundary:

```java
catch (RuntimeException failure) {
    log.error("Database operation failed; traceId={}; graph={}",
        traceId, FailureSummary.summarize(failure));
    throw failure;
}
```

This is summary information and does not replace full stack traces in a secured diagnostic channel. When detailed messages or full stack traces are required, the system's data masking and log access policies must be applied.

The traverser uses object identity rather than message content to detect cycles. It also does not mechanically pick a single node as the root cause; the investigator still needs to connect error codes with mapper and transaction context.

## 10. Logging enough to investigate without losing the cause

A useful log entry typically includes:

- Correlation ID or trace ID.
- Business operation name and statement if reliably identified.
- Environment, datasource, or database role needed to distinguish execution paths.
- Exception class, `SQLState`, vendor error code.
- SQL shape and masked parameter details, when policy permits.
- Batch/transaction context, configured timeout, and observed duration.

You do not need to log every parameter to diagnose every error. For data type errors, information such as "parameter `amount`, Java type `BigDecimal`, expected JDBC type `DECIMAL`, null or not" can be more useful than printing the entire customer record.

Avoid the following practices:

```java
// Leaves only a short string, without stack trace or cause object.
log.error(failure.getMessage());
```

```java
// Loses the cause relationship when converting the exception.
throw new RuntimeException("Database failed: " + failure.getMessage());
```

When wrapping an error at an application boundary is genuinely needed:

```java
throw new OrderPersistenceException("Unable to save order", failure);
```

This example assumes `OrderPersistenceException` has a constructor accepting `String` and `Throwable`. End-user messages should be translated from identified error categories; internal details belong in the appropriate diagnostic channel.

Do not log the exact same stack trace repeatedly at every layer while rethrowing without adding information. A single clear log point with a trace ID usually tracks better than multiple duplicate records.

## 11. Hasty conclusions to avoid

| Hasty conclusion | Why it lacks sufficient basis | What to check next |
| --- | --- | --- |
| "There is a PersistenceException so MyBatis has a bug" | It may wrap a driver or data error | Read the cause and JDBC details |
| "The last line of the log is the main cause" | The last line may belong to a suppressed exception | Read exception relationships and stack trace order |
| "Timeout means the SQL is written wrong" | Could be locks, network, load, or pool | Correlate timings, DB activity, and configuration |
| "SQLState class 23 means duplicate key" | This class covers multiple constraints | Read the full code and constraint |
| "Error at commit means the insert ran fine" | A batch may have been flushed there | Check batch exception and update counts |
| "No SQLException so no need to check the mapper" | Binding, dynamic SQL, and Java mapping can fail in MyBatis | Identify the processing stage |
| "Retry will fix database errors" | Many errors are not transient and risk duplicate side effects | Classify the error and consider transactions |

## 12. Checklist when receiving a new error

1. Preserve the full log of a single failure with its correlation ID.
2. Identify the environment, datasource, business operation, and mapper involved.
3. Read the outermost exception for context.
4. Follow the cause while also checking JDBC next exceptions and suppressed exceptions.
5. Identify the stage: binding, parameter setting, execution, result reading, or batch flush.
6. If JDBC is involved, extract `SQLState`, vendor code, and appropriately sanitized message.
7. Form a fix hypothesis based on concrete evidence.
8. Reproduce with representative data in an appropriate test environment.
9. After fixing, re-run the exact operation and verify both data and transaction behavior.

Reading the cause chain well means keeping both parts: MyBatis context shows what the application was doing, while JDBC details and exception relationships explain the failure mechanism. Putting them together gives a solid basis for fixing SQL, mappings, TypeHandlers, or transaction configuration.