# Configuring Loggers for SDN, Driver, and Cypher Queries

When operating a Spring Data Neo4j (SDN) application, logs must help answer three questions: which Cypher statement did the application send, what issue did the Neo4j Java Driver encounter during connection or Bolt communication, and how did the server execute the query? These three types of information come from different layers, so you cannot enable a single logger and expect to see the entire flow.

Spring Boot manages application logging; SDN has dedicated loggers for statements and Cypher notifications; the Neo4j Java Driver uses `System.Logger`; and Neo4j query logs are configured on the database server side. Enable only the necessary scope when diagnosing, keep log levels low in production, and avoid logging parameters containing sensitive data.

## 1. Distinguishing the Logging Layers

| Layer | Log Source | Used to Investigate |
|---|---|---|
| Spring Boot / Application | Service, repository, controller, and framework loggers | Business flow, requests, correlation IDs, exceptions, and processing time |
| Spring Data Neo4j | `org.springframework.data.neo4j` and `org.springframework.data.neo4j.cypher` | Mapping activity, statements issued by SDN, and Cypher notifications from the server |
| Neo4j Java Driver | `org.neo4j.driver`, `org.neo4j.bolt.connection` | Driver creation, pooling, connections, routing, handshakes, and Bolt communication |
| Neo4j Server | `neo4j.log`, `debug.log`, `query.log`, `security.log`, and `gc.log` | Executed queries, execution time, security events, server errors, and GC |

SDN logs show which statements the application sent and which notifications the server returned. Driver logs are useful when queries fail to reach the server, the connection pool is exhausted, the routing table fails, or Bolt connections drop. Server query logs help analyze planning time, waiting time, page hits, and execution details. Target the right layer to avoid flooding system-wide logs without revealing the root cause.

## 2. Configuring Spring Boot Log Levels

Spring Boot uses Logback by default when using standard starters. You can set logger levels in `application.yml` without writing a separate Logback configuration:

```yaml
logging:
  level:
    root: INFO
    org.springframework.data.neo4j: INFO
    org.springframework.data.neo4j.cypher: DEBUG
```

`root: INFO` keeps general logs at a moderate level. `org.springframework.data.neo4j: INFO` lets you observe routine SDN information; the Cypher logger is elevated separately to `DEBUG` to track statements and notifications.

If you prefer configuring in `application.properties`:

```properties
logging.level.root=INFO
logging.level.org.springframework.data.neo4j=INFO
logging.level.org.springframework.data.neo4j.cypher=DEBUG
```

Spring Boot supports the levels `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL`, and `OFF`. You can use environment variables for package loggers:

```text
LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_DATA_NEO4J_CYPHER=DEBUG
```

Environment variables work well for per-environment deployment configuration. For specific class loggers with uppercase letters in their names, relaxed binding can convert names to lowercase; use `SPRING_APPLICATION_JSON` or a logging configuration file if you need to target an exact class logger name.

## 3. Enabling Spring Data Neo4j's Cypher Logger

Since Spring Data Neo4j 7.1.5, the `org.springframework.data.neo4j.cypher` logger covers statements executed by SDN and notifications received from the server. Notifications have dedicated categories:

| Logger Category | Meaning |
|---|---|
| `org.springframework.data.neo4j.cypher.performance` | Performance-related notifications |
| `org.springframework.data.neo4j.cypher.hint` | Hints or suggestions for the query planner |
| `org.springframework.data.neo4j.cypher.unrecognized` | Unrecognized notifications |
| `org.springframework.data.neo4j.cypher.unsupported` | Unsupported features or behaviors |
| `org.springframework.data.neo4j.cypher.deprecation` | Deprecated API or syntax warnings |
| `org.springframework.data.neo4j.cypher.generic` | Generic notifications |
| `org.springframework.data.neo4j.cypher.security` | Security-related notifications |
| `org.springframework.data.neo4j.cypher.topology` | Topology-related notifications |

You can tune each category individually without raising the entire Cypher logger:

```yaml
logging:
  level:
    org.springframework.data.neo4j.cypher: DEBUG
    org.springframework.data.neo4j.cypher.deprecation: INFO
    org.springframework.data.neo4j.cypher.performance: WARN
```

Raising the parent logger to `DEBUG` makes statements issued by SDN easier to inspect. If more detail is needed, enable `TRACE` only briefly in a controlled development or staging environment. Depending on the version and execution path, high verbosity may expose parameters or graph data; inspect actual log output before sharing it.

SDN loggers do not replace logs for statements executed directly through a standalone Driver outside SDN. For those statements, use the Driver logger or server-side query logs.

## 4. Configuring the Neo4j Java Driver

Neo4j Java Driver 6 uses Java's `System.Logger` by default. The Driver documentation describes adjusting two main loggers via `$JAVA_HOME/conf/logging.properties`:

```properties
# Driver lifecycle, pool and routing
org.neo4j.driver.level = FINE

# Bolt connection and protocol diagnostics
org.neo4j.bolt.connection.level = FINE

# ConsoleHandler must also accept FINE records
java.util.logging.ConsoleHandler.level = FINE
```

This is a Java Util Logging (JUL) configuration for the JDK running the application. Edit the `logging.properties` file used by your JVM, keep existing handlers intact, and add or adjust only the needed lines. To point to a different file, pass a system property at JVM startup:

```bash
java -Djava.util.logging.config.file=/etc/myapp/driver-logging.properties -jar app.jar
```

The `FINE` level helps diagnose events such as driver creation, connection pooling, routing, and Bolt exchange. If Spring Boot or the application already bridges `System.Logger`/JUL to another logging backend, verify the log routing path so logs are neither missing nor duplicated.

Do not use the legacy `Config.builder().withLogging(Logging.slf4j())` API from older examples to configure Driver 6: the `org.neo4j.driver.Logging` abstraction is deprecated and the Driver uses `System.Logger` by default. Configure loggers according to the documentation for your exact running Driver version.

### Distinguishing `FINE`, `FINER`, and `TRACE`

The Driver uses `System.Logger`/JUL levels rather than identical SLF4J level names:

| JUL Level | Common Equivalent | Purpose |
|---|---|---|
| `INFO` | INFO | Driver lifecycle and general information |
| `WARNING` | WARN | Connection or operational warnings |
| `FINE` | DEBUG | Pool, routing, and Bolt messages at debug level |
| `FINER` | More detailed than DEBUG | Sensitive information may appear |
| `FINEST` | TRACE | Very detailed protocol data, high log volume |

Neo4j warns that `FINER` logs may contain sensitive information such as database credentials. Do not enable `FINER` or `FINEST` in production. If diagnostics are needed in an isolated environment, restrict the duration, accessor permissions, and log storage location; once sufficient evidence is collected, revert the level to its original state.

## 5. Distinguishing Application Logs from Neo4j Server Query Logs

Application logs show statements sent from the client; query logs record statements executed by the server. Query logging is configured in `neo4j.conf` and written to `query.log`. It is a server-side component independent of Spring Boot's `application.yml`.

Neo4j has the following primary log files:

| File | Contents |
|---|---|
| `neo4j.log` | General database server information |
| `debug.log` | Information for investigating server errors; keep the default format |
| `query.log` | Executed queries and execution metrics |
| `security.log` | Authentication and security events |
| `gc.log` | JVM garbage collection information |

Query logging is an Enterprise Edition feature. In current Neo4j versions, `db.logs.query.enabled` offers these options:

- `OFF`: disables query logging.
- `INFO`: logs when a query completes and exceeds the `db.logs.query.threshold` threshold.
- `VERBOSE`: logs the start and end of every query regardless of threshold.

Current Neo4j documentation notes `VERBOSE` as the default value for query logging. Therefore, if you do not want to log every query, explicitly set `INFO` or `OFF` in server configuration instead of relying on the default.

Example configuration in `neo4j.conf` to monitor slow queries:

```properties
db.logs.query.enabled=INFO
db.logs.query.threshold=250ms
```

The `250ms` threshold is only a starting example. Choose a threshold based on your latency SLO and workload characteristics. With `INFO`, queries are logged only after completion when they exceed the threshold; if you need to observe all queries in a test environment, you can temporarily use `VERBOSE`.

Query logs can provide planning time, waiting time, CPU time, allocated bytes, page hits, page faults, database, user, transaction ID, and the query plan if enabled. These metrics help distinguish slow queries caused by planning, lock contention, or excessive page reads.

## 6. Protecting Parameters and Literals in Query Logs

A query typically passes data via parameters like `$email`, `$customerId`, or `$token`. Parameterization enables query plan reuse and avoids concatenating values directly into Cypher strings, but it does not automatically guarantee parameter values will stay out of logs.

In Neo4j, query logging has the `db.logs.query.parameter_logging_enabled` setting. In current versions, this setting defaults to `true`. Therefore, when enabling query logs, explicitly decide whether parameters should be logged.

Example configuration prioritizing data protection:

```properties
db.logs.query.enabled=INFO
db.logs.query.threshold=250ms
db.logs.query.parameter_logging_enabled=false
db.logs.query.obfuscate_literals=true
db.logs.query.plan_description_enabled=false
```

Understand these two protective settings separately:

- `db.logs.query.obfuscate_literals=true` masks literals inside the query text. It does not mask parameter values.
- `db.logs.query.parameter_logging_enabled=false` prevents the query log from recording parameter values.

From Neo4j 2026.01 onward, `db.logs.query.obfuscate_errors=true` is also available to mask sensitive information that might appear in error messages. Check your version before adding this setting to older configurations:

```properties
db.logs.query.obfuscate_errors=true
```

Do not enable `db.logs.query.early_raw_logging_enabled` in environments with real data without assessing the risk: this setting logs the query text and parameters early, before password obfuscation is applied. Additionally, if a query has a syntax error and fails to parse, the server cannot obfuscate literals based on query structure.

### Do Not Log Parameter Maps with Application Loggers

Avoid logging like this:

```java
log.debug("Executing Cypher: {} with params {}", cypher, parameters);
```

`parameters` may contain emails, phone numbers, payment information, access tokens, or personal data. When logging at the application layer, record only non-sensitive metadata:

```java
log.info(
        "neo4j operation={} database={} correlationId={} durationMs={} records={}",
        "findCustomerSummary",
        databaseAlias,
        correlationId,
        durationMs,
        recordCount);
```

If a database alias or correlation ID could identify a tenant or user, use a controlled internal identifier or truncate it before logging. Never log credentials, bearer tokens, request body contents, or entire node property maps.

## 7. Controlled Query Plan Logging

Neo4j provides `db.logs.query.plan_description_enabled` to include query plans in the query log. Plans are helpful when determining whether a query uses an index seek, label scan, or expands many relationships. However, collecting and writing plans carries overhead; do not leave it permanently enabled across all production workloads.

Enable it only during a targeted investigation window:

```properties
db.logs.query.enabled=INFO
db.logs.query.threshold=500ms
db.logs.query.plan_description_enabled=true
```

Once enough data has been collected, disable it again:

```properties
db.logs.query.plan_description_enabled=false
```

To analyze a specific query, run `EXPLAIN` to inspect the plan without executing the query; use `PROFILE` in test environments or on queries whose side effects are understood because `PROFILE` actually executes the query. Query log plans are an operational observability tool, not a replacement for deliberate query plan analysis.

## 8. Using Categories to Isolate Issues

When a query is slow or emits notifications, you do not need to enable `TRACE` application-wide. Select the appropriate category:

| Symptom | Where to Start Investigating |
|---|---|
| SDN generates unexpected queries | `org.springframework.data.neo4j.cypher` at `DEBUG` |
| Query emits performance warnings | `org.springframework.data.neo4j.cypher.performance` |
| Planner ignores or warns on hints | `org.springframework.data.neo4j.cypher.hint` |
| Unsupported syntax or feature warning | `org.springframework.data.neo4j.cypher.unsupported` and `.unrecognized` |
| Deprecated syntax or API usage | `org.springframework.data.neo4j.cypher.deprecation` |
| Connection, routing, or pool errors | Driver `org.neo4j.driver` at `FINE` |
| Bolt protocol exchange errors | `org.neo4j.bolt.connection` at `FINE` |
| Slow query execution on server | `query.log` with `INFO` and an appropriate threshold |
| Login or authorization failures | Server-side `security.log` and application-side exceptions |

For example, if SDN dispatches a query yet the request still times out, first confirm the statement in the SDN logger. If logs show the statement was sent while the Driver repeatedly acquires connections or reconnects, inspect the Driver logger. If the query reaches the server but takes a long time, use the query log and query plan to inspect planning, lock wait, and page hits.

## 9. Separating Configuration by Profile

Do not enable the same log levels for every environment. Keep conservative defaults in `application.yml` and enable detailed loggers in `application-local.yml`:

```yaml
# application.yml
logging:
  level:
    root: INFO
    org.springframework.data.neo4j: INFO
```

```yaml
# application-local.yml
logging:
  level:
    org.springframework.data.neo4j.cypher: DEBUG
```

When running locally:

```bash
java -jar app.jar --spring.profiles.active=local
```

For staging, enable only the loggers required for a specific test run or bug reproduction. Production should keep structured business logs at `INFO`, exceptions at `WARN`/`ERROR`, and elevate a specific category only during an active investigation ticket.

Spring Boot initializes logging before the `ApplicationContext` is created. Therefore, do not use `@PropertySource` on a `@Configuration` class to change the logging system or configure early loggers. If you need custom appenders, rolling policies, or JSON layouts, use `logback-spring.xml`/`log4j2-spring.xml` or specify `logging.config`.

## 10. Attaching Correlation IDs and Metadata to Application Logs

As a request passes through controllers, services, and repositories, a correlation ID ties together all logs belonging to that request. Use tracing/MDC configured by the application to attach the ID to the log pattern or structured logs. Do not generate a new ID at each layer, as that breaks traceability.

A business log entry can contain:

- `correlationId` or `traceId`.
- Operation name, e.g., `loadCustomerGraph`.
- Controlled database alias.
- Processing duration and returned record count.
- Success/failure status and error code.

Do not place raw query parameters into MDC or structured key-values. MDC is copied into log output and may be shipped to a centralized logging system; include only values permitted for storage.

When using Spring Boot structured logging, you can choose a JSON format for console or file output:

```yaml
logging:
  structured:
    format:
      console: ecs
      file: ecs
  file:
    name: logs/spring-data-neo4j.json
```

Structured logging helps log systems search by `traceId`, logger, level, or operation. If you already have a custom Logback configuration, configure the corresponding encoder/layout to use Spring Boot's structured format properties.

## 11. Verifying That Logging Works

After changing logger levels, run a small use case with a known query and confirm:

1. Application logs contain the correlation ID and operation name.
2. The SDN logger shows statements executed by SDN if your version supports the Cypher logger.
3. Cypher notifications appear under their corresponding category if the server emits notifications.
4. The Driver logger shows driver lifecycle or connection events when needed.
5. The server-side query log records entries matching the chosen threshold and configuration.
6. Sensitive parameters do not appear in the logs.
7. After investigation, all loggers are returned to normal operational levels.

If logs do not appear:

- Check the exact logger name and effective level.
- Check whether the active backend is Logback, Log4j2, or JUL.
- For Driver 6, confirm `System.Logger`/JUL is routed to the log destination.
- Check that the console handler or file appender has a threshold lower than or equal to the desired level.
- Confirm server query logging is supported by your edition and that settings have been applied.
- Verify whether the query actually exceeded the threshold when `db.logs.query.enabled=INFO`.

## 12. Managing Log Files, Retention, and Access Permissions

Spring Boot logs to the console by default. You can set `logging.file.name` to also write to a file and configure Logback rotation:

```yaml
logging:
  file:
    name: logs/application.log
  logback:
    rollingpolicy:
      max-file-size: 50MB
      max-history: 14
      total-size-cap: 2GB
```

The Neo4j server uses Log4j 2 configured separately under its `conf` directory, typically via `user-logs.xml` and `server-logs.xml`. Do not edit Neo4j's Log4j configuration expecting it to alter the Spring Boot application's Logback loggers.

Log operations should define:

- Who has read access to application logs and database logs.
- How long logs are retained and when they are purged.
- Whether logs are encrypted in transit and at rest.
- Rotation and maximum storage capacity.
- A redaction procedure if logs accidentally capture sensitive data.
- How temporary access is granted to investigators and revoked afterward.

Keep Neo4j's `debug.log` at the recommended defaults and do not change its format without a specific operational reason. If another format is needed, add an additional appender rather than altering the format expected by support tooling.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Setting only `root=DEBUG` | Application-wide logs spike and become hard to read | Elevate only the specific SDN or Driver logger being investigated |
| Confusing SDN loggers with Driver loggers | Missing pool/routing errors or missing SDN statements | Separate `org.springframework.data.neo4j.cypher` and Driver loggers |
| Using old `withLogging(Logging.slf4j())` config with Driver 6 | Relies on a deprecated API | Use `System.Logger` and configure JUL per Driver documentation |
| Setting `org.neo4j.driver.level=FINE` while console handler stays INFO | Driver FINE records do not appear | Lower `ConsoleHandler` level or configure an appropriate appender |
| Enabling `FINER`/`FINEST` in production | May expose credentials and protocol payloads; huge log volume | Use time-bounded FINE; never leave deep tracing on permanently |
| Leaving query log at VERBOSE for heavy workloads | Logs every query at start and end, generating massive output | Use INFO with a suitable threshold |
| Leaving parameter logging enabled with real data | Emails, tokens, or PII can enter `query.log` | Disable `db.logs.query.parameter_logging_enabled` |
| Enabling only obfuscate literals | Parameter values can still appear | Disable parameter logging separately |
| Logging the entire parameter map in a service | Business data leakage | Log only operation, duration, count, and correlation ID |
| Leaving query plan logging on continuously | Extra collection and I/O overhead | Enable only during brief investigations |
| Using `@PropertySource` to alter logging early | Logging is initialized before `ApplicationContext` | Use application config or native logging config |
| Forgetting to lower levels after debugging | Increased storage usage and data exposure risk | Use a time-boxed investigation and a level-restoration checklist |

## 14. Hands-On Exercise

Build a logging configuration for a Spring Data Neo4j application:

1. Set the root logger to `INFO` and `org.springframework.data.neo4j` to `INFO`.
2. Enable `org.springframework.data.neo4j.cypher` at `DEBUG` in the local profile.
3. Run a repository query and confirm the statement appears in SDN logs.
4. Trigger a query with a notification or deprecated syntax in a test environment and confirm the matching category.
5. Configure Driver `org.neo4j.driver` and `org.neo4j.bolt.connection` at JUL `FINE`; confirm pool/routing logs appear.
6. Configure the Neo4j Enterprise server query log with `INFO` and an appropriate threshold.
7. Disable parameter logging, enable literal obfuscation, and confirm email/token values do not appear in logs.
8. Temporarily enable query plan logging, inspect a plan, and then disable it again.
9. Add correlation IDs and operation metadata to application logs.
10. Execute a request and correlate application, SDN, Driver, and server logs by timestamp and correlation ID.
11. Restore all loggers to production levels and verify no sensitive parameters appear in new log entries.

After the exercise, explain the difference between SDN loggers, Driver loggers, and server query logs; how to choose log levels; why `FINE` differs from `FINER`; and why literal obfuscation does not replace disabling parameter logging.

## Conclusion

Effective logging configuration separates four layers: Spring Boot/application, Spring Data Neo4j, Neo4j Java Driver, and the Neo4j server. Use `org.springframework.data.neo4j.cypher` to track statements and notifications, configure Driver 6 via `System.Logger`/JUL, and use server query logs to analyze query execution. In production, prefer targeted log levels, set query thresholds, disable parameter logging, and obfuscate sensitive data. Enable verbose or query-plan logging only during active investigations, restrict access, and return configurations to normal levels once done.

## References

- [Spring Data Neo4j – Logging](https://docs.spring.io/spring-data/neo4j/reference/appendix/logging.html)
- [Spring Boot – Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [Neo4j Java Driver – Advanced connection information and Logging](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Operations Manual – Logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/)
- [Neo4j Operations Manual – Configuration settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/)
- [Neo4j Operations Manual – Update dynamic settings](https://neo4j.com/docs/operations-manual/current/configuration/dynamic-settings/)
