# Choosing a Logging Framework and Log Levels by Environment

MyBatis logging helps observe prepared SQL statements, bound parameters, and read results. However, enabling detailed logging for every query can generate large amounts of data, increase latency, and introduce sensitive information into the logging system. A sound operational configuration must clearly choose the log pipeline, logger scope, and level of detail for each environment.

This lesson belongs to the **Operations** chapter of the **MYBATIS** module. The goal is to integrate logging consistently with a Java/Spring Boot application, enable the right loggers when diagnosing Mappers and `SqlSession`, and keep logs useful for dynamic SQL, mapping, and transactions without relying on printing all data.

## 1. Distinguishing the Log API, Adapter, and Backend

A common pipeline:

```text
MyBatis
  -> MyBatis logging adapter
  -> SLF4J
  -> backend such as Logback or Log4j2
  -> console/file/log collection system
```

The components have different responsibilities:

| Component | Responsibility |
| --- | --- |
| MyBatis logging adapter | Forwards MyBatis events to the chosen logging API |
| SLF4J | Intermediate API that code can call |
| Logback/Log4j2 or equivalent backend | Decides levels, formatting, appenders, and event processing |
| Collection system | Centralizes, searches, retains, and manages access to logs |

Choosing `SLF4J` as the adapter does not mean MyBatis automatically configures the backend, rotation, or log destination. Nor is it necessary to put multiple backends on the classpath as a "fallback"; there must be a provider/binding configuration consistent with the application's library versions.

If the application already uses a standard logging system, prioritize routing MyBatis through that same path to manage levels, correlation IDs, and retention uniformly.

## 2. Common logImpl Options

MyBatis has an auto-detection mechanism for logging when not explicitly configured. The result depends on the libraries present on the classpath, so changing dependencies or the container environment can make the actual path differ from expectations.

Commonly used options include:

| Option | When Useful | What to Know |
| --- | --- | --- |
| `SLF4J` | The application logs via SLF4J | Requires a matching backend/provider |
| `LOG4J2` | The project actively uses the Log4j2 adapter | Requires corresponding dependencies and configuration |
| `JDK_LOGGING` | The system uses Java Util Logging | Levels and handlers belong to the JUL mechanism |
| `COMMONS_LOGGING` | The environment is standardized on this mechanism | Check bridging and actual detection behavior |
| `STDOUT_LOGGING` | Very short local experiments | Prints directly; not managed like standard application loggers |
| `NO_LOGGING` | Intentionally disables events through this adapter | Does not disable logs from the application, driver, or other JDBC wrappers |

Do not choose an adapter just because an online example uses it. Base the choice on the project's logging system and how the artifact is deployed.

### Avoid Confusing STDOUT_LOGGING with SLF4J Console Output

Logback sending events to the console can still apply the backend's levels, formats, and filters. `STDOUT_LOGGING` is MyBatis's direct printing adapter; changing Spring's `logging.level...` does not have the same controlling effect as when using a logger via SLF4J.

If you want to manage logs by environment, use an adapter tied to the application's logging framework. `STDOUT_LOGGING` is better suited for demonstrations or brief tests on controlled data.

## 3. Pure MyBatis Configuration

In the MyBatis XML configuration file:

```xml
<configuration>
  <settings>
    <setting name="logImpl" value="SLF4J"/>
  </settings>
</configuration>
```

This snippet selects the adapter. Log levels and appenders are still set in the corresponding backend.

If configuring via Java, select the adapter before the relevant components are initialized and used. Do not change the adapter late and assume all previously created loggers will automatically replace themselves in the same way.

There is no need to both configure XML and call the API to select an implementation in multiple places without a specific reason. A single clear source of configuration makes it easy to verify what the real environment is using.

## 4. Spring Boot Configuration via SLF4J

Example of an application using the MyBatis starter and Spring Boot's logging system:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.slf4j.Slf4jImpl

logging:
  level:
    root: INFO
    com.example.user.UserMapper: DEBUG
```

The configuration path above assumes the project uses the corresponding configuration binding mechanism of the MyBatis Spring Boot starter. With custom-built factories/datasources or multiple factories, verify that the configuration is applied to the exact `Configuration` used by the mapper.

This is the properties-based configuration approach; if the project manages MyBatis via a separate XML configuration file, follow the project's configuration mechanism instead of declaring duplicates across two sources that may conflict.

In the illustrative configuration:

- MyBatis emits events through SLF4J.
- The `UserMapper` logger is allowed at the DEBUG level.
- Other loggers still follow their configured or inherited levels.

If the backend has a different filter/appender threshold, an event permitted by the logger may still not appear where you are looking. Check the entire path to the appender as well.

## 5. SQL Loggers Bound to Namespace and Statement

With XML:

```xml
<mapper namespace="com.example.user.UserMapper">
  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{id}
  </select>
</mapper>
```

The statement logger is typically bound to an identifier such as:

```text
com.example.user.UserMapper.findById
```

In a dot-hierarchical logger system, setting a level on the namespace can cover the statements underneath:

```yaml
logging:
  level:
    com.example.user.UserMapper: DEBUG
```

To narrow the scope further:

```yaml
logging:
  level:
    com.example.user.UserMapper.findById: DEBUG
```

Do not just enable `org.apache.ibatis` and assume all SQL from application mappers will appear. The library's internal loggers and statement loggers may reside under different names.

If the project uses `logPrefix`, the statement logger name includes the configured prefix. When logs do not appear, cross-check the actual logger name before turning on DEBUG for the entire application.

Annotation-based mappers also create mapped statements with namespaces bound to the corresponding mapper. The principle of scoping by mapper/statement remains useful even though the SQL is not in XML.

## 6. What Can DEBUG and TRACE Contain?

In standard JDBC logging provided by MyBatis, lines like these are commonly seen:

```text
Preparing: SELECT id, name FROM app_user WHERE id = ?
Parameters: 42(Long)
Total: 1
```

At a more detailed level, column names and individual result rows may appear. The exact structure, prefixes, and content also depend on the adapter, backend, and execution path.

Key points to remember:

- DEBUG can already contain parameter values.
- TRACE can expose row-by-row data and drastically increase log volume.
- `?` placeholders in the SQL line do not make the adjacent parameter lines harmless.
- Disabling TRACE does not mean there is no sensitive data in DEBUG.
- Errors logged at WARN/ERROR can still contain SQL or database messages with data values.

Therefore, level selection and data protection must be designed together. No single level guarantees on its own that every message is masked.

## 7. Log Levels by Environment

A starting policy could be:

| Environment | Default Level | SQL Detail When Needed |
| --- | --- | --- |
| Local with dummy data | INFO for application | DEBUG on one mapper; brief TRACE when checking mapping |
| Automated tests | INFO/WARN per test suite needs | Enable individually for the test/mapper under investigation |
| Staging | Close to production to reflect true cost | DEBUG with clear scope and duration |
| Production | INFO for necessary operational events | Scope one statement/task group per diagnostic procedure |

This is a reference policy; the system's data and needs determine the final configuration.

### Local

Enabling DEBUG on a single mapper helps verify dynamic SQL and parameter binding. TRACE is useful when inspecting mapped columns/values, but should use dummy data and small result sets.

Do not turn on TRACE for the entire project just to verify a single comma in SQL. `BoundSql` or a test with specific inputs sometimes provides clearer evidence with less noise.

### Automated Tests

Logs should assist when tests fail without causing CI to emit millions of lines on every run. You can keep the default configuration compact and re-run selected tests with a higher level of detail.

Do not let a test pass solely by asserting "there is a Preparing line." Verify the actual data and transaction behavior; logs are supporting diagnostic evidence.

### Production

Do not use logging every SQL statement as the sole performance measurement system. Use metrics for trends, traces for execution paths, and structured logs for important events/errors. When detailed SQL is needed, limit the mapper, duration, request subset, and permitted data.

An illustrative compact configuration:

```yaml
logging:
  level:
    root: INFO
    com.example: INFO
    com.example.user.UserMapper: WARN
```

Setting WARN on the mapper suppresses most SQL DEBUG/TRACE logs from that mapper. It does not turn off error logs recorded by services, Spring, drivers, or other observability tools.

## 8. Do Not Log Sensitive Data Hoping Filters Will Catch Every Case

Built-in parameter logging usually lacks enough semantic context to know which values are passwords, tokens, emails, or free-form user content. A generic regex over SQL strings is also unlikely to mask all data formats accurately without destroying needed information.

Options to consider:

- Do not enable parameter logging for flows containing data not permitted to be logged.
- Log parameter names/types, null status, and collection sizes instead of values.
- Use pre-designed application events with sanitized fields.
- Apply context-aware redaction mechanisms if more detail is needed.
- Set access controls and retention periods appropriate for the types of data in the logs.

Example of a structured diagnostic event:

```json
{
  "event": "database.operation.failed",
  "traceId": "trace-example",
  "statementId": "com.example.user.UserMapper.search",
  "operation": "SELECT",
  "sqlState": "example-state",
  "parameterShape": {
    "statusPresent": true,
    "idCount": 20
  }
}
```

The values above illustrate the structure, not actual output from a driver. The event does not need to contain the entire list of IDs to show that the IN branch has 20 elements.

Do not log connection URLs containing credentials, authentication tokens, or entire request objects just to link a MyBatis error to a user. A correlation ID is usually a more appropriate approach.

## 9. Correlation IDs Link SQL Logs to a Request

When multiple requests run concurrently, SQL logs without a trace ID can interleave and mislead about execution order.

You can use the logging system's MDC to include a correlation ID in the format. Example of a synchronous processing scope:

```java
MDC.put("traceId", traceId);
try {
    orderService.handle(command);
} finally {
    MDC.remove("traceId");
}
```

`MDC` here is the SLF4J API. If the thread might already have a `traceId` value beforehand, save and restore the previous value or use an appropriate infrastructure scoping mechanism, rather than always removing it unconditionally.

The backend configuration must include the MDC field in its output for it to appear. Calling `MDC.put` alone does not automatically change the log format.

With executors, callbacks, or asynchronous tasks, MDC is not automatically guaranteed to propagate and clean up as required across all frameworks. Use the system's context propagation mechanism and verify that information from one request does not leak into another.

MDC helps correlate events; it does not turn a statement log into proof that all lazy queries remain within the same transaction. During investigation, observe both begin/end markers and the actual execution thread.

## 10. Logging Costs Must Be Measured

Enabling SQL details can incur costs in several places:

- Formatting SQL and parameters into strings.
- Iterating collections or calling `toString()` on objects.
- Synchronization or waiting on appenders.
- Writing to console/files and shipping to a collection system.
- Storing, indexing, and searching large log volumes.

An asynchronous appender does not make the cost disappear. When the queue is full, behavior may be blocking, dropping events, or another mechanism depending on backend configuration. Choose explicitly according to log type and operational goals.

Do not treat MyBatis DEBUG logs as an accurate database timer. The "Preparing" and "Total" lines reflect logging checkpoints, and do not automatically separate pool wait, execute, fetch, and mapping. To measure performance, use timers/traces with well-defined boundaries.

When benchmarking mappers or executors, keep logging configurations equivalent across options. One option printing every row while another does not will skew the comparison.

## 11. Enabling Detailed Logs to Investigate an Incident

A repeatable procedure:

1. Clarify the question: wrong dynamic SQL, wrong parameters, N+1, or mapping error?
2. Select one relevant namespace or statement.
3. Determine which data is permitted to be logged and the request scope to observe.
4. Choose DEBUG first; only use TRACE when result data is genuinely needed and permitted.
5. Set a clear time limit or end condition for the detailed configuration.
6. Collect logs along with trace IDs, JDBC causes, and necessary transaction context.
7. Restore the original log level and confirm detailed emission has stopped.

The ability to change levels dynamically depends on the backend and operational mechanisms the application provides. Do not assume every project has an administrative endpoint or that such an endpoint is permitted to be exposed publicly.

If enabling log levels via deployment configuration, understand the scope: one instance or all replicas, whether a restart is required, and whether the configuration persists after the next deploy.

Do not leave broad DEBUG on as a permanent state just because it helped spot a bug during one investigation. Findings should be turned into a fix or targeted observability.

## 12. When SQL Does Not Appear or Duplicate Logs Appear

| Symptom | Check |
| --- | --- |
| No SQL despite DEBUG enabled | Actual adapter, statement logger, prefix, backend filters, and config on the right factory |
| Only internal MyBatis logs appear | The application mapper namespace might not be enabled |
| Logs appear even after lowering mapper logger level | `STDOUT_LOGGING`, another JDBC tool, or another logger emitting |
| Same SQL appears twice | Both MyBatis and a JDBC proxy logging, appender/additivity, or overlapping bridges |
| Preparing appears without full results | TRACE level, unconsumed cursor, or mid-execution error |
| Fewer SQL statements than mapper calls | Caching or an execution path that did not reach JDBC |
| Differences between local and server | Classpath, provider, configuration files, and environment configuration |

When resolving logging dependencies, avoid creating bridge loops between two systems. Inspect the dependency tree and the forwarding direction chosen by the project instead of adding multiple bridges until logs appear.

Duplicate logs are not merely annoying; they also distort log-based query counters. Before concluding there is an N+1 issue, verify that each line actually represents a distinct execution.

## 13. Logging Errors While Preserving the Cause Chain

A MyBatis error may be wrapped through Spring and services. Logging only `getMessage()` can lose the stack trace and JDBC cause:

```java
// Missing information to trace the root cause.
log.error(failure.getMessage());
```

When logging policy permits exception content and data has been handled appropriately, the logger can accept the `Throwable` directly to preserve the cause chain. If the message contains data that must be masked, use an appropriate mechanism to build a diagnostic record instead of printing verbatim.

Fields commonly useful for data-access errors include:

- Trace ID and business operation.
- Reliably identified statement ID.
- Exception type, `SQLState`, and vendor error code if present.
- Phase: bind, execute, map result, flush batch, or commit.

Do not log the same stack trace at every layer and then rethrow without adding information. Choose a boundary responsible for logging errors, and when wrapping exceptions is necessary, preserve `cause` so the chain is not broken.

## 14. Operational Configuration Checklist

1. Choose a logging pipeline consistent with the existing Java system.
2. Verify the actual adapter and backend/provider in the running artifact.
3. Set default levels by environment and scope SQL by namespace/statement.
4. Remember that DEBUG can already contain parameters and TRACE can contain individual rows.
5. Design trace ID/context together with output formatting and asynchronous tasks.
6. Use metrics/traces for measurements and structured logs for events and errors.
7. When enabling details, define clear scope, duration, and rollback steps.
8. Check data exposure, log cost, retention, and duplicate emission paths.

Choosing a logging framework is only the starting point. Operational effectiveness comes from MyBatis emitting the right events into the shared logging system at the right detail level and scope, so that an SQL or mapping error can be investigated without turning every query into an unmanageable stream of data.