# Masking Sensitive Information in SQL Logs and Error Messages

SQL logs help explain which statement MyBatis invoked and how long it took. JDBC error messages help diagnose syntax, constraint, or connection issues. Yet those same mechanisms can leak passwords, tokens, personal data, record contents, or connection details into logs and API responses.

The goal is not to erase all diagnostic traces. Keep operational context such as statement IDs, timings, normalized error codes, and correlation IDs while preventing restricted data from leaving business flows. In MyBatis, inspect SQL logs, parameters, results, exception chains, and external observability tools alike.

## 1. Data can surface in multiple places

A query using proper binding can still produce logs like:

```text
Preparing: SELECT id FROM customer WHERE email = ?
Parameters: demo.person@example.test(String)
```

The SQL statement did not concatenate values directly, yet the parameter line still contains data. Binding and log protection are two separate problems.

| Source | Data that can be exposed |
|---|---|
| SQL text | Literals, comments, table/schema names, content inserted via `${...}` |
| Parameter log | Emails, phone numbers, tokens, search terms, JSON |
| Result log | Row contents, contact info, unpermitted return payloads |
| Exception message | SQL, constraint-violating values, column/table names, connection details |
| Stack trace and cause | Wrapper and driver messages across multiple layers |
| Request/DTO `toString()` | Entire objects, nested fields, or collections |
| JDBC proxy/APM | Interpolated SQL, span attributes, query parameters |
| stdout/stderr | Output bypassing logger config and collected by container platforms |

A correct MyBatis config alone cannot mask data logged by P6Spy, datasource proxies, drivers, or other appenders.

## 2. Define which data is allowed to be logged

A more controllable approach is listing allowed metadata rather than logging everything and trying to strip a few sensitive field names.

Example operational event:

```json
{
  "event": "db_operation_failed",
  "mapper": "OrderMapper.create",
  "operation": "insert",
  "elapsedMs": 18,
  "sqlState": "23505",
  "incidentId": "example-incident-id"
}
```

This is illustrative data. The event contains no request body, bound values, or driver messages.

| Data | Usually appropriate handling |
|---|---|
| Passwords, access tokens, refresh tokens, private keys | Never log; do not retain even partial fragments by default |
| Emails, phone numbers, addresses, personal content | Do not log by default; only approved representations when clearly needed |
| Account numbers, payment data | Follow classification policy; do not assume last few digits are always allowed |
| Code-defined statement IDs | Usually helpful for locating SQL without logging parameters |
| Duration, operation type, success/failure | Usually suitable for logs or metrics |
| Validated `SQLSTATE` | Can provide error classification without exposing raw messages |
| User/tenant IDs | Weigh need and policy; do not assume all IDs are harmless |
| Incident/trace IDs | Used for correlation; source and format must be controlled |

Classification depends on the system and data category. A non-password value can still be protected data or combine with other fields to identify an individual.

## 3. Configure MyBatis logging via the actual logger

When using a logging backend such as SLF4J, MyBatis can log SQL and parameters at `DEBUG`; `TRACE` can log even more detail, including individual result rows. Never enable broad `TRACE` logging across mappers on live data merely to debug one feature.

Example Spring Boot configuration with SLF4J:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.slf4j.Slf4jImpl

logging:
  level:
    com.example.shop.order.persistence.mybatis: INFO
    com.example.shop.customer.persistence.mybatis: INFO
    com.example.shop.persistence.generated.mapper: INFO
    org.apache.ibatis: WARN
```

Namespaces/packages in the example must be replaced with your mappers' actual namespaces. Mapped statements typically use categories tied to the namespace or statement ID, so setting only `org.apache.ibatis` to `WARN` does not necessarily disable SQL logs under mapper categories.

If your setup uses a log prefix or different category conventions, inspect the exact logger names emitted. Never inspect only the config file and assume parameters are off.

### Avoid confusing `StdOutImpl` with managed loggers

`org.apache.ibatis.logging.stdout.StdOutImpl` writes directly to stdout via its own mechanism. SLF4J level configurations do not control a source writing straight to stdout.

Another option, when disabling MyBatis-emitted logs entirely, is selecting:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.nologging.NoLoggingImpl
```

This is an alternative to `Slf4jImpl`, not something enabled alongside it. It does not turn off logs from JDBC proxies, application code, drivers, APMs, or the database server.

After restricting SQL logs, performance can still be monitored via metrics and dedicated metadata logging.

## 4. Do not mask only the `Parameters` line

Even if parameter lines are suppressed, SQL text itself may contain data:

```xml
WHERE email = '${email}'
```

This both breaks SQL construction and places the email directly into statement text. Fix the flow to use proper binding:

```xml
WHERE email = #{email}
```

and control parameter logging separately.

Data can also appear inside comments added for tracing:

```text
/* customerEmail=... */ SELECT ...
```

Never insert personal data or tokens into SQL comments. Comments can traverse application logs, drivers, APMs, and database slow-query logs.

Hand-written SQL can also contain sensitive literals inside code or templates. Hence, simply replacing `Parameters:` with another string is not a complete solution.

## 5. Masking at the observability layer must not alter execution data

An interceptor wanting to log safely can construct a separate diagnostic representation. Never mutate the original parameter object to `***` before calling `invocation.proceed()`.

Doing so can cause:

- The database to receive masked values instead of real values.
- Cache keys and execution values to become inconsistent.
- An object reused later in business logic to be unexpectedly altered.
- Concurrent requests to break if shared objects or structures are mutated.

Separate clearly:

```text
Real parameters → MyBatis/JDBC execution.

Allowed metadata or representation → logging system.
```

If operations do not need parameter values logged, do not resolve them solely to feed a masking function. Recording statement ID and elapsed time is simpler and carries lower risk.

### Masking by field name is rarely complete

MyBatis can receive DTOs, scalars, `@Param` maps, collections, dynamic SQL additional parameters, or values handled by `TypeHandler`s. A blocklist checking only `password`, `token`, and `email` keys can miss aliases, nested attributes, and `toString()` outputs.

That is why a metadata allowlist is usually easier to verify than serializing arbitrary objects and trying to scrub a few keys.

## 6. Do not rely on regex as a general SQL parser

Regex can help mask a known format, yet real SQL and logs vary widely:

- Dialect-dependent literals and escapes.
- JSON containing quotes and nested values.
- Multiline SQL or comments.
- Date, binary, or array values.
- Driver-specific error message formats.
- Data already interpolated into SQL by a proxy.

"Replacing every quoted string with `***`" can miss data or strip diagnostic syntax while still remaining unsafe.

If using a dedicated redaction pipeline, test it against the exact log sources and supported formats. Calling a helper named `sanitize()` does not prove contents were completely scrubbed.

Partial masking also does not anonymize data. Directly hashing emails or phone numbers can be reversed against predictable value sets. When stable correlation identifiers are needed, design the mechanism, access controls, and lifecycle carefully rather than assuming hashing suffices.

## 7. Exceptions often hold more data than authors expect

A unique constraint error can include the duplicated key value. A SQL error can contain the statement. A connection error can contain hosts or URLs. Wrappers like MyBatis exceptions or Spring `DataAccessException` can pull cause details into messages.

Patterns like these can leak content:

```java
log.error("Database failed: {}", exception.getMessage());
```

```java
log.error("Database failed", exception);
```

The second pattern helps diagnostics yet typically logs both messages and cause chains. It is not automatically safe just because string concatenation with `+` was avoided.

Similarly, returning directly:

```java
return exception.getMessage();
```

to clients can push SQL, constraint names, and bound values outside the system.

Keep two separate contracts:

- Public responses containing error codes and user-appropriate messages.
- Internal diagnostics containing allowed metadata and correlation IDs for investigation.

If the organization must retain finer diagnostics, that channel needs explicit data classification, redaction, access controls, and retention policies. "It is only internal logs" is not a reason to skip data classification.

## 8. Example error response with an incident ID

The following example targets Spring Framework 6 / Spring Boot 3+ on Java 17. It handles uncategorized data errors by returning a generic response and logging only bounded metadata.

```java
package com.example.web;

import java.sql.SQLException;
import java.util.UUID;

import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DatabaseErrorHandler {
    private static final System.Logger LOG =
        System.getLogger(DatabaseErrorHandler.class.getName());

    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ProblemDetail> handle(DataAccessException error) {
        String incidentId = UUID.randomUUID().toString();
        String sqlState = safeSqlState(error);

        LOG.log(
            System.Logger.Level.ERROR,
            "event=db_failure"
                + " incidentId=" + incidentId
                + " exceptionType=" + error.getClass().getSimpleName()
                + " sqlState=" + sqlState
        );

        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "Unable to complete the request. Use the incident ID when contacting support."
        );
        body.setTitle("Unable to process request");
        body.setProperty("incidentId", incidentId);

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(body);
    }

    private static String safeSqlState(Throwable error) {
        Throwable current = error;
        for (int depth = 0; current != null && depth < 12; depth++) {
            if (current instanceof SQLException sqlError) {
                String state = sqlError.getSQLState();
                if (state != null && state.matches("[0-9A-Z]{5}")) {
                    return state;
                }
            }
            current = current.getCause();
        }
        return "unknown";
    }
}
```

Notable choices:

- Incident ID is server-generated, never taken verbatim from an arbitrary request string.
- Never calls `getMessage()` to populate logs or responses.
- Does not pass the exception as a throwable argument to the logger in this example.
- Keeps `SQLSTATE` only when matching the chosen format; avoids turning arbitrary strings into log fields.
- Does not catch errors in the service and return success, avoiding hiding failures behind fake results.

This handler does not cover every error in every stack. Projects using plain MyBatis, different exceptions, or different HTTP pipelines need equivalent handling. For classified business errors like data conflicts, return appropriate HTTP and business codes via dedicated handlers.

Never expose raw driver constraint text as public messages. When identifying a constraint is required, map narrowly to defined business codes while keeping returned data controlled.

## 9. Default error response settings

A Spring Boot configuration can suppress default error fields:

```yaml
server:
  error:
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
    include-exception: false
```

These settings do not override an `@ExceptionHandler` returning `exception.getMessage()`, a filter writing responses directly, or a controller returning raw request/exception objects.

Verify as well:

- Errors from regular endpoints.
- Errors occurring before reaching controllers.
- Validation errors containing sensitive rejected values.
- Custom authentication/authorization handlers.
- Async tasks or exports with separate error-reporting mechanisms.

An error page without a stack trace can still leak sensitive data if `detail` is pulled straight from the driver.

## 10. Design sufficient observability without logging payloads

A performance-measuring interceptor often only needs:

```text
MappedStatement ID
Operation type
Elapsed duration
Success/failure
Exception class or normalized error code
Contract-defined incident/trace ID
```

The statement ID lets operators locate SQL in source code. Metrics by operation type or statement ID identify slow queries without needing bound values.

Never use emails, tokens, raw SQL, or per-request incident IDs as metric labels. Besides data exposure, label cardinality can grow unboundedly.

To investigate a specific bug, use synthetic data, dummy fixtures, or an authorized, time-bounded investigation channel. Never leave parameter logging turned on system-wide for long periods just because one use case had a bug.

When accepting correlation IDs from clients, validate format and length per contract or replace them with server-generated IDs. Uncontrolled strings can inject multiline log entries, hinder search, or overload logging pipelines.

## 11. Trace the entire log pipeline

```mermaid
flowchart LR
    A[MyBatis and application] --> C[stdout or appender]
    B[JDBC proxy / APM] --> C
    C --> D[Collector]
    D --> E[Log / trace store]
    E --> F[Dashboards / exports / alerting]
```

Masking data after it has already traversed multiple systems can be too late. Prioritize reducing sensitive content at the source, then add downstream pipeline controls if needed.

Places to audit include:

- Logging configuration across every profile.
- Datasource proxy or driver SQL loggers.
- SQL/parameter attributes on trace spans.
- Database slow-query logs and audit logs.
- Support tools with log-export privileges.
- Archived log files, backups, and staging environments.

Development environments do not automatically make data safe. A database snapshot copied from production can still contain real user data, and container stdout may be shipped to centralized log stores.

## 12. Access control and lifecycle for log data

Even after data minimization, operational logs require control:

- Role-based read access tied to job duties.
- Controlled export and sharing permissions.
- Retention periods aligned with purpose.
- Transport and storage protection per infrastructure standards.
- Change tracking when logging configs are altered for operations.

Never paste a log holding real data into tickets, screenshots, or broader chats merely because the original log sits in an internal system. For support examples, use synthetic data or records processed under policy.

Any debug switch requires explicit scope, owner, and expiration. This control prevents temporary verbose logging from becoming permanent configuration.

## 13. Test with synthetic canary data

Use recognizable dummy values, such as a synthetic test token or an email under an example domain, and intentionally trigger scenarios:

- Successful queries with synthetic sensitive parameters.
- Unique constraint violations.
- Mapping or `TypeHandler` failures.
- Dynamic SQL with collections/JSON.
- Connection failures in test configs.
- Validation errors.

Collect all relevant channels and assert the canary strings never appear in forbidden sinks:

```text
Application logs
stdout/stderr
HTTP response bodies
Trace attributes in test environment
Proxy/driver logs if present
```

At the same time, verify required metadata remains intact: matching incident ID between response and event, searchable statement ID or operation type per design, and stable public error codes.

### Testing pitfalls easy to miss

- Checking only config levels instead of actual emitted output.
- Checking parameters while overlooking `TRACE` result logs.
- Checking only the outermost exception while ignoring cause chains.
- Masking emails while missing JSON payloads or parameter aliases.
- Testing handlers directly without real driver exceptions.
- Disabling MyBatis logs while forgetting a proxy still logs interpolated SQL.

Never use real secrets to test secret masking. Synthetic canary data uncovers leaks without creating another real exposure.

## 14. Boundaries to maintain

SQL logs and error messages are system outputs and require data contracts just like any other output. Record only allowed metadata, keep real data inside binding flows, and separate public responses from internal diagnostics.

In MyBatis, that means controlling namespace loggers, parameter/result logging, exception chains, and external JDBC observation layers. An incident ID paired with proper metadata generally enables incident investigation without pushing raw SQL, parameters, and driver messages into logs or user-facing responses.