# Enabling Logs by Mapper or Statement for Diagnostics

When a MyBatis query has an issue, enabling DEBUG for the entire application usually generates too much data to read and may expose unrelated parameters. A clearer diagnostic approach is to enable logging only for the specific mapper or statement under observation, within a defined scope and timeframe.

The key point is that MyBatis SQL logs typically use the **statement name**, rather than just loggers under the `org.apache.ibatis` package. Therefore, selecting the exact logger name is the first requirement for useful logs.

This lesson belongs to the **Operations** chapter of **MYBATIS**, guiding how to identify loggers, configure DEBUG or TRACE in Spring Boot, read information in the proper context, and restore log levels after completing diagnostics.

## 1. Where Does the SQL Logger Name Come From?

With a mapper:

```java
package example.persistence;

public interface UserMapper {
    User findById(Long id);
    User findByEmail(String email);
}
```

And XML:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findById" resultType="example.domain.User">
        SELECT id, display_name
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

The Statement ID is:

```text
example.persistence.UserMapper.findById
```

If there is no `logPrefix`, this is also the logger name that MyBatis uses for the corresponding statement.

The logger name tree can be visualized as:

```text
example
└── persistence
    └── UserMapper
        ├── findById
        └── findByEmail
```

A log level set on the mapper applies to the statement loggers beneath it. A log level set on a statement targets only that specific name, following the logger hierarchy mechanism of the backend in use.

### 1.1 Namespace Is the Evidence to Use

With XML, the logger name is based on the registered statement ID. Do not use the XML file path or the mapper's short name to guess the logger.

With annotation-based mappers, statements normally also use the fully qualified name of the mapper interface and method. With direct `SqlSession` calls, identify the exact namespace and statement ID that the code actually passes in.

If there are multiple factories or multiple XML copies, identify the statement in the exact running configuration.

### 1.2 Enabling org.apache.ibatis Does Not Guarantee Desired SQL

The configuration:

```yaml
logging:
  level:
    org.apache.ibatis: DEBUG
```

may enable MyBatis internal logs, but does not automatically set the logger `example.persistence.UserMapper.findById` to DEBUG. The two names sit in different logger branches.

Internal logs are useful when investigating initialization, transactions, or MyBatis components. Statement-level logs are useful when observing the SQL and bindings of a specific query.

## 2. Enabling DEBUG for One Mapper in Spring Boot

Example `application.yml`:

```yaml
logging:
  level:
    root: INFO
    "example.persistence.UserMapper": DEBUG
```

This configuration keeps the application default at INFO and enables DEBUG for statements belonging to the selected mapper.

In `application.properties`, the equivalent is:

```properties
logging.level.root=INFO
logging.level.example.persistence.UserMapper=DEBUG
```

The logger name must match the namespace exactly, including uppercase and lowercase letters. Do not use a path like `example/persistence/UserMapper.xml`.

If placing configuration in a dedicated diagnostic profile, verify that the profile is actually applied to the instance under investigation. A correct configuration file that is not loaded will not change the effective log level.

## 3. Enabling DEBUG for Only One Statement

If a mapper has many statements, narrow it down further:

```yaml
logging:
  level:
    root: INFO
    "example.persistence.UserMapper.findById": DEBUG
```

Or:

```properties
logging.level.example.persistence.UserMapper.findById=DEBUG
```

Only the selected statement and its corresponding child loggers receive this level, according to hierarchical configuration. Other statements continue using inherited levels unless configured separately.

Example:

| Logger | Declared Level | Expected Result |
|---|---|---|
| `root` | INFO | Application default does not log DEBUG |
| `example.persistence.UserMapper.findById` | DEBUG | SQL DEBUG logs produced for this statement |
| `example.persistence.UserMapper.findByEmail` | Not declared | Inherits level from parent; if parent has not enabled DEBUG, no SQL DEBUG |

If parent `example.persistence.UserMapper` was already set to DEBUG elsewhere, statement `findByEmail` can still emit DEBUG logs. Check the effective level, not just an isolated configuration file.

## 4. Choosing a Log Backend So Configuration Takes Effect

MyBatis uses a logging abstraction layer and can integrate with multiple backends. In a Spring Boot application using SLF4J, you can declare it explicitly:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.slf4j.Slf4jImpl
```

With MyBatis XML configuration:

```xml
<settings>
    <setting name="logImpl" value="SLF4J"/>
</settings>
```

The two examples represent configuration approaches in their respective integration mechanisms. There is no need to add both if the application already has a single clear configuration source.

### 4.1 Why Is STDOUT_LOGGING Hard to Control by Logger?

`STDOUT_LOGGING` writes through that implementation's stdout mechanism and does not share the same level and appender controls as SLF4J/Logback.

If the application is using stdout logging, changing `logging.level.example.persistence.UserMapper` may not produce the desired toggle behavior. When operational control by logger and log level is needed, choose a backend aligned with the application's logging system.

Do not use `STDOUT_LOGGING` as the default way to observe production while expecting all classification, filtering, and routing policies of the logging backend to apply automatically.

### 4.2 logPrefix Changes the Logger Name

If MyBatis configures:

```xml
<settings>
    <setting name="logPrefix" value="sql."/>
</settings>
```

the statement logger becomes:

```text
sql.example.persistence.UserMapper.findById
```

In that case, the corresponding Spring Boot configuration is:

```yaml
logging:
  level:
    "sql.example.persistence.UserMapper.findById": DEBUG
```

The prefix is prepended to the name, so the dot in `sql.` is part of the chosen value. Do not keep configuring the unprefixed name and conclude the statement is not running.

`logPrefix` is a logger-naming configuration applied when building statements, not a runtime log level to toggle per request.

## 5. What Information Do DEBUG and TRACE Provide?

An illustrative log at DEBUG:

```text
==>  Preparing: SELECT id, display_name FROM app_user WHERE id = ?
==> Parameters: 42(Long)
<==      Total: 1
```

The exact format also depends on the backend, driver wrapper, and operation type, but these lines typically correspond to:

- Prepared SQL using placeholders.
- Bound parameters, usually accompanied by Java types represented in the log.
- Information on total rows read or rows affected on the corresponding execution paths.

At TRACE, MyBatis can also log column names and individual result row values:

```text
<==    Columns: id, display_name
<==        Row: 42, Linh
```

### 5.1 Start with DEBUG

DEBUG is usually sufficient to investigate:

- Whether dynamic SQL conditions appear.
- How many placeholders an `IN` list expands into.
- Whether parameters are null or out of order.
- Which statements actually reach JDBC.
- Whether a query or update returns or affects data according to log markers.

Only enable TRACE when you need to read result data to diagnose mapping and have controlled the scope. TRACE on a large result set can generate substantially more log volume than DEBUG.

### 5.2 The Parameters Line Does Not Replace Full JDBC Metadata

A value may be logged as `null` without showing the full `jdbcType` used in `setNull`. When investigating type errors, cross-check placeholders, `ParameterMapping`, `TypeHandler`, and JDBC exceptions.

Similarly, the Java type in the log does not automatically describe every database column attribute, precision, scale, or timezone policy.

## 6. Reading Logs Alongside the Execution Lifecycle

### 6.1 Preparing Does Not Mean the Transaction Committed

SQL and parameter logs indicate that a prepare or bind step occurred along the execution path. They do not prove the transaction ultimately succeeded.

An operation might:

```text
Prepare SQL -> bind -> execute -> service logic fails -> rollback
```

If you need to determine whether data was durably written, inspect execution outcomes, transaction boundaries, and post-commit state as designed.

### 6.2 Batch Can Log Parameters Before executeBatch

In batch mode, parameters can be logged when a command is added to the batch. Having `Parameters` logs does not prove the batch was flushed or committed.

Additionally, multiple mapper calls may reuse a single JDBC statement, so the number of `Preparing` lines does not necessarily equal the number of input records.

When investigating batches, record additional application milestones such as commands queued, flush time, and job completion time, rather than counting SQL log lines alone.

### 6.3 Cache Hits May Produce No JDBC SQL Logs

A mapper call served from the local cache or second-level cache may not prepare a new JDBC statement. Therefore, the absence of `Preparing` is not enough to conclude the mapper method was not called.

To verify a logger, choose a test with a clear database execution path in a test environment. Do not arbitrarily disable caching application-wide just to make logs appear.

### 6.4 Cursors and Early-Stop Processing Have Different Log Lifecycles

Results may be read after the method returns, or reading may stop before exhausting the result set. Do not interpret every `Total` line or its absence as a complete independent count across all result-consumption patterns.

Cross-check against the return type, cursor, result handler, and actual session lifecycle.

## 7. Configuring Directly via Logback When Needed

If the application manages logs via a Logback file, a specific logger can be set in `logback-spring.xml`:

```xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} %-5level [%thread] %logger{100} trace=%X{traceId} - %msg%n</pattern>
        </encoder>
    </appender>

    <logger name="example.persistence.UserMapper.findById"
            level="DEBUG"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
```

The pattern keeps the logger name clear enough to distinguish statements and adds `traceId` if the application's logging context already provides that MDC field.

`%X{traceId}` only reads the value in MDC; it does not generate trace IDs or automatically propagate context across all threads. If the system already has tracing, follow the existing convention so SQL lines can be correlated with requests.

### 7.1 Check Appenders and Filters

Even with the logger at DEBUG, if an appender has a filter dropping events below INFO, SQL DEBUG logs still may not appear at the output you are viewing.

Cases to check:

- Which file or stream is the appender writing to?
- Is a threshold filter blocking DEBUG?
- Does the logger have `additivity=false` without an appender to receive events?
- Is the log collection system dropping, sampling, or delaying events?
- Is the UI truncating logger names, causing statements to be misread?

There is no need to add a new appender just to enable one statement if the current system already receives DEBUG properly. First trace the event path from logger to observation destination.

## 8. Changing Log Levels at Runtime If Supported

If the application includes Spring Boot Actuator with the `loggers` endpoint exposed in an appropriate administrative scope, you can inspect and change log levels without modifying SQL or mappers.

Illustrative requests, using the default Actuator base path:

```http
GET /actuator/loggers/example.persistence.UserMapper.findById
```

The response may show `configuredLevel` and `effectiveLevel`. The directly configured value may be empty while the effective level is inherited from the parent.

Enable DEBUG:

```http
POST /actuator/loggers/example.persistence.UserMapper.findById
Content-Type: application/json

{"configuredLevel":"DEBUG"}
```

If the logger previously had no dedicated declared level, you can clear the direct configuration to revert to inheritance:

```http
POST /actuator/loggers/example.persistence.UserMapper.findById
Content-Type: application/json

{"configuredLevel":null}
```

If the logger previously had another level set, restore that exact level instead of always sending null.

The examples assume the endpoint is enabled and the operator has permission to use it. Do not expose administrative endpoints publicly just to diagnose SQL; use the system's already-deployed administrative mechanism.

### 8.1 Changing One Instance May Not Change the Whole Cluster

Runtime log levels typically affect the process receiving the change. With multiple replicas, identify which instance handles the request and which instance had its log level changed.

If the platform has a cluster-wide mechanism, still verify the actual scope. A request going through a load balancer may hit a different instance than the one where logging was just enabled.

Also determine what happens to the configuration after a restart or rollout: runtime levels and startup configuration do not necessarily share the same lifecycle.

## 9. Scope Is Limited by Logger Name, Not by a Single Request

Enabling:

```text
example.persistence.UserMapper.findById = DEBUG
```

normally applies to every call to that logger on the corresponding instance during the enabled window. It does not automatically select only the diagnosing user's request.

If the statement has high traffic, even a single logger name can generate many events. Ways to narrow it down may include:

- Selecting a single instance serving a controlled test under the existing architecture.
- Enabling for a defined short window.
- Using a trace ID or diagnostic ID to find relevant lines.
- Using MDC-based filters or tested sampling mechanisms if supported by the system.

Adding a trace ID to the pattern helps search logs, but does not reduce the number of lines written. Filtering by request is a different capability from printing an extra correlation field.

Do not inject arbitrary request values into logger names or modify SQL just to carry trace IDs without evaluating the impact. Stable statement names and separate correlation fields are usually easier to manage.

## 10. Controlling Data Appearing in SQL Logs

DEBUG can contain parameter values; TRACE can contain result values. Those values may include emails, tokens, free-form content, or business data not intended for logs.

Know what data the selected statement accepts and returns before enabling logging. The fact that the application masks data in responses does not automatically mask JDBC parameters in MyBatis logs.

Standard MyBatis logging is not a system that automatically understands and masks all sensitive fields according to a domain model. If the requirement is only to observe statement ID, duration, and counts, use appropriate instrumentation that records that metadata instead of enabling all parameters.

### Do Not Reconstruct SQL Using Simple String Substitution

Logs usually separate SQL containing `?` from the parameter list. Combining them via character replacement can break on:

- Strings containing quotes or question marks.
- Null values.
- Binary types.
- Dates, times, and timezones.
- Database-specific types.

When reproducing, preserve the prepared statement model and bind the right types in an appropriate environment. Do not treat an SQL string stitched together from logs as an exact copy of the JDBC operation.

## 11. SQL Logs Aid Diagnostics, Not Standardized Timing

Default logs of a statement do not automatically provide every timing component of a query. Timestamp differences between lines can include result reading, logging, thread processing, and interleaved work.

When latency or slow queries need measurement, use metrics or instrumentation at the right layer:

| Measurement Point | Interpretation Scope |
|---|---|
| Mapper or Executor | May include cache, JDBC, and mapping depending on the call path |
| JDBC execute | Focuses on the JDBC call, but still depends on how the driver reads data |
| Full read and result mapping | Also reflects loading and Java model creation costs |
| Endpoint | Includes work outside MyBatis |

Enabling DEBUG for a logger only selects events by name and level; it does not automatically act as a filter for "only queries slower than 200 ms." Filtering by duration requires a corresponding measurement and event-emission mechanism.

Also measure overhead when log volume is high. Appenders, async queues, file writes, and collection systems can all bear load; diagnostics itself should not skew measurements unnoticed.

## 12. Workflow for Enabling Logs to Investigate a Statement

### Step 1: Define a Specific Goal

For example: need to know which `if` branch was generated, which parameter is null, or which query returns many rows. Select the statement ID and the information actually needed.

### Step 2: Check Backend, Prefix, and Current Level

Determine whether MyBatis uses SLF4J or another implementation, whether the logger has a prefix, and what the declared and effective levels are. Record the state to restore.

### Step 3: Enable DEBUG at the Narrowest Useful Scope

Choose the statement first if the name is known. Choose the mapper if comparing a group of related queries. Increase to TRACE only when row-by-row result data is needed.

### Step 4: Reproduce and Keep Correlation

Record the instance, trace or diagnostic ID, and necessary inputs according to data policy. Ensure the call actually reaches the observed statement and understand the effects of caching or batching.

### Step 5: Cross-Check with Other Evidence

Correlate SQL and bindings with exceptions, transactions, update counts, execution plans, or metrics. Do not use a single `Preparing` line to conclude all downstream layers succeeded.

### Step 6: Restore and Verify

Restore the recorded level, check the effective level, and confirm SQL logs are no longer emitted beyond the intended scope. If diagnostic configuration was added to files, remove it or return it to an operationally accepted state per project workflow.

## 13. Verifying Configuration Before Using on Live Traffic

In a test environment, you can verify:

1. The target statement emits SQL DEBUG logs when actually executing JDBC.
2. Other statements do not emit unintended SQL DEBUG logs.
3. TRACE appears only when enabled and result data matches the test scope.
4. Logger names appear accurately with namespace and prefix.
5. SQL lines can be correlated to a request or job using existing context.
6. Log levels restore properly, even when originally inherited.

If caching is enabled, prepare a test call whose JDBC path is not hidden by the cache, such as appropriate data or an appropriately managed session. Do not treat the absence of SQL logs during a cache hit as a failure of logger configuration.

## 14. When Logs Are Missing or Too Noisy

| Symptom | Causes to Check |
|---|---|
| Mapper enabled but no SQL | Wrong namespace, wrong instance, wrong backend, `logPrefix` present, or statement does not reach JDBC |
| `org.apache.ibatis` enabled but no queries visible | SQL loggers are named by statement ID outside that package |
| SQL still appears after lowering selected logger | Parent still at DEBUG, another log source, or stdout logging |
| Logger at DEBUG but output has no lines | Appender/filter/collection system dropping events, or viewing the wrong destination |
| Entire mapper emits DEBUG | Enabled at parent mapper/package or broader inherited configuration |
| SQL appears without individual result rows | Running at DEBUG; row data typically requires TRACE |
| Parameters logged but data not written | Batch not flushed, transaction not committed, or rolled back afterward |
| No Preparing on subsequent calls | May be a cache hit or statement reuse along the execution path |
| Duplicate logs | Duplicate additivity/appenders or multiple sources logging JDBC operations |
| DEBUG disabled yet heavy logging remains | TRACE/DEBUG on another logger, driver, datasource wrapper, or database source |

Enabling logs is useful when logger name, log level, and diagnostic question align. With MyBatis, start from the statement ID, observe the right execution path, and return the system to its defined log level once sufficient evidence is gathered.