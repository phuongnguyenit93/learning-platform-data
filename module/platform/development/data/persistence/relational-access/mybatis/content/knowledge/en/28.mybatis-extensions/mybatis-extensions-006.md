# Reading `BoundSql` Without Exposing Sensitive Data

`BoundSql` is where MyBatis holds the constructed SQL for a single execution, its list of parameter mappings, and the associated parameter object. It is very useful when writing plugins, diagnosing dynamic SQL, or inspecting a query. Precisely because it sits close to real data, sending an entire `BoundSql` or its attached objects into logs can expose personal data, business secrets, and authentication credentials.

The goal of this lesson is to read the `BoundSql` structure properly, pick the information needed for observation, and construct an output with clear boundaries. Examples preserve SQL, parameters, `TypeHandler`s, and mapper results; the plugin only emits selected metadata.

## 1. What Does `BoundSql` Contain?

A mapped statement may pass through dynamic SQL before MyBatis creates `BoundSql`:

```text
MappedStatement + input parameter
                |
                v
         SqlSource builds SQL
                |
                v
             BoundSql
                |
                +-- Constructed SQL
                +-- Ordered ParameterMappings
                +-- Original parameter object
                +-- Dynamic SQL additional parameters
                |
                v
       ParameterHandler + TypeHandler
                |
                v
       Bind parameters to JDBC statement
```

APIs to distinguish:

| API or component | Content | Risk if placed in logs |
|---|---|---|
| `getSql()` | SQL string after dynamic SQL generation | May contain literals, comments, or directly interpolated data |
| `getParameterMappings()` | Positional parameter descriptors | Property names and types may reveal data structures; do not dump everything |
| `getParameterObject()` | Original parameter object | May hold email, phone number, token, password, or many fields unused in SQL |
| `hasAdditionalParameter(name)` | Checks if an additional parameter is recognized | Existence check only; not a safety check |
| `getAdditionalParameter(name)` | Reads an additional parameter's value | May be the exact sensitive value of dynamic SQL |

`ParameterMapping` describes how a parameter is bound, such as property, `JdbcType`, mode, and `TypeHandler`. It is not a sanitized copy of a processed value. Do not assume that “it is just metadata” means you can freely serialize every attribute.

## 2. Having `?` Does Not Mean SQL Contains No Sensitive Data

With a mapper using `#{email}`:

```xml
<select id="findByEmail" resultType="com.example.user.User">
    SELECT id, display_name
    FROM app_user
    WHERE email = #{email}
</select>
```

SQL in `BoundSql` usually looks like:

```sql
SELECT id, display_name
FROM app_user
WHERE email = ?
```

The email value is bound separately onto the JDBC statement. However, that only describes how `#{...}` works. Other parts of the SQL can still contain data:

```xml
<select id="unsafeSearch" resultType="com.example.user.User">
    SELECT id, display_name
    FROM app_user
    WHERE email = '${email}'
</select>
```

In this second example, `${email}` is direct text substitution. The resulting SQL string can contain the raw email before you ever call `getSql()`. This style also introduces SQL injection risk when input is uncontrolled.

Data can also appear through:

- An SQL provider concatenating literals into the SQL statement.
- A plugin modifying SQL by inserting values directly.
- Comments containing request info, usernames, or customer codes.
- Literals hardcoded in configuration or dynamically constructed in code.

Therefore, the rule “do not log parameter values, only log all of `getSql()`” is insufficient. A safer default for operational environments is **do not emit raw SQL**, emitting only approved observation fields.

## 3. Separating Four Layers of Information

When designing logs, separate four layers clearly:

1. **Operation identifier:** an application-controlled label such as `user_search`.
2. **Query shape:** dynamic SQL branch chosen, mapping count, condition group count.
3. **SQL text:** table names, column names, literals, comments, and actual SQL structure.
4. **Parameter values:** business data passed into the statement.

The need to “know which query is slow” can usually be met with an operation label, duration, and success status. It does not create a need to know email addresses or SQL content.

Even the shape layer requires selection. For instance, the element count in an `IN` clause can reveal the size of a customer cohort. Metadata is generally less sensitive than values, yet not automatically harmless in every system.

A starting policy might look like:

| Field to emit | Default policy |
|---|---|
| Operation label from allowlist | Allow |
| Duration and success status | Allow |
| Total `ParameterMapping` count | Allow only if it meets an observation need |
| Count of mappings capable of receiving OUT values | Allow only if stored procedure analysis is needed |
| Property name of each mapping | Do not emit by default |
| Full SQL string | Do not emit by default |
| Parameter object or additional parameters | Do not emit |
| Exception message from JDBC or SQL provider | Do not emit by default in this event |

Policy must reflect the data and who is authorized to read the output. Do not add a field to logs merely because it happens to exist on `BoundSql`.

## 4. Example of Dynamic SQL and Additional Parameters

Consider a mapper finding users by tenant, optional email, and a status list:

```xml
<select id="searchUsers" resultType="com.example.user.User">
    SELECT id, display_name
    FROM app_user
    WHERE tenant_id = #{tenantId}

    <if test="email != null">
        AND email = #{email}
    </if>

    <if test="statuses != null and !statuses.isEmpty()">
        AND status IN
        <foreach collection="statuses"
                 item="status"
                 open="("
                 separator=","
                 close=")">
            #{status}
        </foreach>
    </if>
</select>
```

When an email and two statuses are present, the SQL shape may look like:

```sql
SELECT id, display_name
FROM app_user
WHERE tenant_id = ?
  AND email = ?
  AND status IN (?, ?)
```

Mappings are created matching the SQL branches that actually appear. Parameters from `<foreach>` can be managed by MyBatis through additional parameters and internally generated property names. `<bind>` can also create additional values serving dynamic SQL.

This leads to two consequences:

- Reading only `getParameterObject()` may not capture every value source the parameter binder uses.
- Do not rely on internally generated property names to decide “this is definitely non-sensitive data”.

During parameter binding, MyBatis also accounts for additional parameters, cases where an object has a direct `TypeHandler`, and cases reading properties from complex objects. You do not need to simulate that entire process to build observation metadata. Avoid writing a “parameter dumper” hoping to scrub sensitive data at the last step.

## 5. Where Should `BoundSql` Be Read?

Where you read determines which object you observe and whether extra work is triggered.

### 5.1. Reading from `StatementHandler`

`StatementHandler` provides the API:

```java
BoundSql boundSql = statementHandler.getBoundSql();
```

If intercepting `StatementHandler.prepare(Connection, Integer)`, you can obtain the `BoundSql` of the handler about to prepare the JDBC statement without rebuilding the SQL from scratch.

This is a convenient point to observe statement preparation details. It does not represent every mapper call:

- Queries served completely from cache may not reach JDBC statement preparation.
- Reuse or batching mechanisms may reuse statements; the number of `prepare` calls does not necessarily equal parameter binding counts or business operation counts.
- Other plugins may alter `BoundSql` before or after your observation point, depending on the wrapper chain and processing stage.

### 5.2. Receiving from the Six-Parameter `Executor.query` Overload

The following overload receives `BoundSql` directly:

```java
query(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds,
    ResultHandler resultHandler,
    CacheKey cacheKey,
    BoundSql boundSql
)
```

If this call passes through a proxy with the corresponding signature declared, you can read `BoundSql` from the argument. However, internal calls to this overload do not always pass through the plugin's proxy; merely adding the signature does not guarantee you will observe every query here.

### 5.3. Calling `MappedStatement.getBoundSql(parameter)` Directly

This API is useful when actively inspecting or testing a mapped statement. In an observation plugin, calling it additionally can cause dynamic SQL to be re-evaluated. SQL providers, expressions, or SQL construction could carry costs or unwanted behavior if run again.

If the current execution path already has a `BoundSql`, prefer reading that object. Do not construct a new instance just to grab an SQL string for logging.

## 6. Example Plugin Emitting Only Selected Metadata

The example below uses `StatementHandler.prepare`. It only reads the `ParameterMapping` list, counting total mappings and mappings with `OUT` or `INOUT` mode. It does not call `getSql()`, does not read parameter values, and does not emit property names.

The mapping count is the number of descriptors in that list, not a count of `?` characters in the SQL string, not the result row count, and not the element count of the entire input object.

```java
package com.example.mybatis;

import java.sql.Connection;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.mapping.ParameterMode;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "prepare",
        args = {Connection.class, Integer.class}
    )
})
public final class SafeBoundSqlObserver implements Interceptor {

    private static final Logger LOG =
        Logger.getLogger(SafeBoundSqlObserver.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        if (!LOG.isLoggable(Level.FINE)) {
            return invocation.proceed();
        }

        StatementHandler handler =
            (StatementHandler) invocation.getTarget();
        String summary = safeSummary(handler.getBoundSql());

        long startedAt = System.nanoTime();
        boolean success = false;

        try {
            Object result = invocation.proceed();
            success = true;
            return result;
        } finally {
            long elapsedMicros = TimeUnit.NANOSECONDS.toMicros(
                System.nanoTime() - startedAt
            );

            LOG.log(
                Level.FINE,
                "event=mybatis_prepare, {0}, elapsedMicros={1}, success={2}",
                new Object[] {summary, elapsedMicros, success}
            );
        }
    }

    static String safeSummary(BoundSql boundSql) {
        List<ParameterMapping> mappings =
            boundSql.getParameterMappings();

        int mappingCount = mappings == null ? 0 : mappings.size();
        int outputMappingCount = 0;

        if (mappings != null) {
            for (ParameterMapping mapping : mappings) {
                ParameterMode mode = mapping.getMode();
                if (mode == ParameterMode.OUT
                        || mode == ParameterMode.INOUT) {
                    outputMappingCount++;
                }
            }
        }

        return "parameterMappingCount=" + mappingCount
            + ", outputMappingCount=" + outputMappingCount;
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Example accepts no configuration properties.
    }
}
```

An event might look like:

```text
event=mybatis_prepare, parameterMappingCount=4, outputMappingCount=0, elapsedMicros=238, success=true
```

This is the time passing through the `prepare` method where the plugin is wrapped. It is not the completion time of the entire query, result set reading, or transaction commit.

The plugin does not pass `Throwable` into this event's log. Exceptions still propagate to the caller from `invocation.proceed()`, while their messages are not automatically attached to the metadata observation record. How the application handles errors at other layers still needs separate review.

## 7. Why Does the Example Not Call `getSql()`?

If the output only needs the mapping count and statement preparation time, reading SQL text provides no needed information. Omitting SQL reading and emission altogether reduces the number of data paths you must protect.

Do not interpret this as saying `getSql()` is a dangerous API that must never be used. It can be used in SQL analyzers, dynamic SQL tests, or plugins that need to process statement structure. The boundary to preserve is:

```text
Read in memory for a defined purpose
                |
                v
Select allowed output attributes
                |
                v
Emit an event containing only those attributes
```

Avoid the opposite boundary:

```text
Serialize full SQL and parameters
                |
                v
Try to find and redact sensitive data with regex
```

A full string that has already entered a message, attribute, or object awaiting serialization can be recorded by loggers, debuggers, telemetry exporters, or error handlers before redaction runs.

## 8. Do Not Reconstruct “Final SQL” for Logging

A common approach is taking SQL with `?` placeholders, reading mapping values, and replacing each `?` with its corresponding value. This approach should not be used for routine observation.

### Data Risk

The result becomes a string directly containing business values. Passwords, tokens, account numbers, or free-form user content can land in logs and log-search systems.

### Correctness Risk

Question marks `?` can appear inside literals, comments, or DBMS-specific syntax. `replaceFirst` or simple string splitting does not understand SQL grammar.

### Type Interpretation Risk

Java values do not necessarily match their JDBC representation. A `TypeHandler` may convert enums, timestamps, JSON, binary data, or custom types under specific rules. Concatenating `value.toString()` does not simulate that process.

With prepared statements, the proper operation is SQL with parameter positions alongside separate parameter binding calls. There is no need to produce a single value-embedded string for JDBC to execute safely.

If you need to reproduce an error in a test environment, use synthetic datasets or data sanitized through an appropriate process and store controlled fixtures. Do not turn reconstructing SQL with real data into a default logging feature.

## 9. Field-Name Masking Alone Is Not Enough

A blocklist like the following can help, yet provides no coverage guarantee:

```text
password, token, email, phone, secret
```

It easily misses cases when:

- Sensitive values are placed in `param1`, `value`, a map, or a list.
- Dynamic SQL generates internal mapping names.
- The input object has nested fields such as `customer.contact.primary`.
- A literal was already embedded in SQL before `BoundSql` was created.
- A getter, `toString()`, or `TypeHandler` produces another representation.

An allowlist policy permitting a small, explicit set of output fields is usually easier to audit than dumping everything and blocking known names. The plugin example above only outputs counts, duration, and a boolean; other values have no path into the message.

Do not use general-purpose serializers to turn `BoundSql`, `MappedStatement`, or parameter objects into JSON for logging. Those objects hold far more information than a single event needs to observe.

## 10. Does Hashing SQL or Values Solve the Problem?

Hashing can hide the raw string from direct readers, but it does not make all data non-sensitive:

- Identical inputs produce identical hashes, allowing events to be correlated.
- Data from small value domains can be guessed and compared by hash.
- Hashing raw SQL can change with literals or dynamic SQL shapes, creating many metric buckets.
- Hashing identifier values can still allow tracking an individual across many events.

If the goal is merely grouping queries, prefer an operation label from an allowlist. When an SQL structural fingerprint is needed, explicitly define the normalization algorithm, dialect support, storage location, readers, and event-linking purpose. Do not call a hashed string “anonymized” simply because plaintext is unreadable.

Similarly, stripping literals with a single regex is not a reliable SQL normalizer across dialects. Escaped strings, comments, and specialized syntax can break replacements or let data slip through.

## 11. Labeling Mappers Without Reading Parameters

`StatementHandler` does not provide a direct public getter for `MappedStatement` on its interface. Avoid using internal reflection paths just to add a log field when the need can be met more stably.

If observing at the `Executor` layer, you can take `MappedStatement` from arguments of the relevant methods and map `getId()` to a fixed label:

```java
private static String operationLabel(String statementId) {
    if ("com.example.user.UserMapper.searchUsers".equals(statementId)) {
        return "user_search";
    }
    if ("com.example.order.OrderMapper.findById".equals(statementId)) {
        return "order_lookup";
    }
    return "other";
}
```

This snippet only illustrates label selection; it does not require connecting an executor plugin and a handler plugin with global state. If a design needs to pass context across layers, nested execution, context cleanup, and thread boundaries must be evaluated before implementation.

Output labels should be application-controlled. Do not concatenate usernames, tenants, emails, or request values into labels. Those fields both risk exposing data and create huge cardinality in metric systems.

## 12. Testing Output Boundaries with Canary Data

A useful test places distinct canary strings in three places: an SQL literal, the original parameter, and an additional parameter. Then verify the summary only emits allowed fields.

JUnit 5 example placed in the same package as the interceptor to access `safeSummary`:

```java
package com.example.mybatis;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Collections;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.type.JdbcType;
import org.junit.jupiter.api.Test;

class SafeBoundSqlObserverTest {

    @Test
    void summaryMustExcludeSqlAndAllParameterValues() {
        Configuration configuration = new Configuration();

        ParameterMapping mapping = new ParameterMapping.Builder(
            configuration,
            "email",
            String.class
        )
            .jdbcType(JdbcType.VARCHAR)
            .build();

        BoundSql boundSql = new BoundSql(
            configuration,
            "SELECT id FROM app_user "
                + "WHERE email = ? AND note = 'SQL_LITERAL_CANARY'",
            Collections.singletonList(mapping),
            Collections.singletonMap("email", "VALUE_CANARY")
        );
        boundSql.setAdditionalParameter(
            "generatedEmail",
            "ADDITIONAL_CANARY"
        );

        String summary = SafeBoundSqlObserver.safeSummary(boundSql);

        assertEquals(
            "parameterMappingCount=1, outputMappingCount=0",
            summary
        );
        assertFalse(summary.contains("SQL_LITERAL_CANARY"));
        assertFalse(summary.contains("VALUE_CANARY"));
        assertFalse(summary.contains("ADDITIONAL_CANARY"));
        assertFalse(summary.contains("email"));
    }
}
```

This test protects the contract of the summary helper. It does not prove the entire application avoids logging data, because another JDBC logger or telemetry agent might still emit SQL and parameters along a different path.

Add integration tests capturing output from the real logger or exporter, and verify canary data appears in neither messages nor attributes. Scenarios to include:

| Scenario | Leak path to catch |
|---|---|
| `#{...}` with canary value | Parameter object serialized |
| SQL literal containing canary | `getSql()` emitted verbatim |
| `<foreach>` or `<bind>` | Additional parameters overlooked in policy |
| Error from driver or provider | Exception message attached to the event |
| Data containing newlines | User input enters message and forges log lines |
| Concurrent executions | State from one call attached to another call |

Never use real data to test anti-leak mechanisms. Synthetic strings with distinct markers help verify both success and failure paths without creating extra copies of sensitive data.

## 13. Auditing the Entire Logging Pipeline

A safe plugin does not automatically disable other log sources. In a MyBatis application, examine simultaneously:

- SQL and parameter logs emitted by MyBatis at the active log levels.
- JDBC proxies, datasource wrappers, or query-recording tools.
- APMs, tracing agents, and attributes attached to spans.
- Exception handlers, error responses, and logs in services or controllers.
- Log shippers exporting to search stores that may retain data longer than the application expects.

In particular, verbose MyBatis logging levels can expose SQL and parameters even if your plugin emits only metadata. When diagnosing an incident, changing log levels must be paired with knowing exactly what those loggers will write.

Access permissions and retention periods should also align with observation goals. However, restricting read permissions does not replace minimizing data at the source; a value never written out will not continue being copied across log systems.

## 14. Practices to Change

| Practice | Problem | Alternative |
|---|---|---|
| `log.debug("sql={}", boundSql.getSql())` for every query | SQL may contain sensitive literals | Emit labels and selected metadata |
| Logging `getParameterObject()` | Exposes even fields unused in SQL | Do not serialize parameter objects |
| Splicing values into `?` placeholders | Exposes data and risks syntax errors | Keep SQL, mappings, and binding separate |
| Calling `toString()` on all values | Does not accurately reflect `TypeHandler`, easily leaks data | Do not read values when only shape observation is needed |
| Masking only property named `password` | Misses aliases, maps, nested objects, and additional parameters | Use an allowlist of permitted output fields |
| Treating hashes as anonymized | Can still be guessed or correlated | Evaluate goals and use fixed labels when sufficient |
| Counting `?` characters to infer binding count | Fails to understand literals and dialects | Use appropriate metadata and name the count accurately |
| Logging full exceptions with SQL events | Drivers may put SQL or data inside messages | Separate error-handling policies from SQL metadata |

## 15. Self-Check Questions

**Can we log `BoundSql.getSql()` because MyBatis turns every value into `?`?**

No. `#{...}` creates parameter placeholders, but `${...}`, providers, plugins, and literals can cause the SQL string to contain data directly.

**Are additional parameters guaranteed to hold only technical metadata?**

No. They can hold values produced by dynamic SQL and loop iteration data. Do not log values merely because they live in additional parameters.

**Why use `getParameterMappings().size()` instead of counting `?` characters?**

Because the mapping list is the metadata MyBatis uses for parameters, whereas `?` inside strings may belong to literals or other syntax. Even so, the mapping count must be named accurately and not assumed to equal query count or business input parameter count.

**Does a plugin at `StatementHandler.prepare` measure every mapper call?**

No. Caching, reuse, batching, and specific execution paths affect how often statements are prepared. Metrics from this point describe prepare activity.

**Is a safe summary function enough to guarantee the application leaks no data?**

Not yet. You must check loggers, exporters, and other SQL log sources, especially on error paths. The summary's guarantee covers only the output it produces itself.

When working with `BoundSql`, start from the observation question, select the minimal data needed to answer it, and build output containing only those fields. Never treat full execution data as default raw material for logs.
