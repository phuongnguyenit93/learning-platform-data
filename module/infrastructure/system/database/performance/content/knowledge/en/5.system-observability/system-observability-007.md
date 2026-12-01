# Masking Sensitive Data in SQL Statements, Parameters, and Diagnostic Records

Database performance observability requires enough information to pinpoint slow queries, failed transactions, lock contention, and resource bottlenecks. However, SQL statements, parameter values, and error messages sometimes contain emails, phone numbers, addresses, customer IDs, financial data, authentication tokens, or connection secrets. If those values appear in logs, traces, APM tools, or slow query records, the observability pipeline itself can become a data leak vector.

In the **DATABASE_PERFORMANCE** module, masking sensitive data is part of observability design. The goal is to preserve the information needed to analyze performance and reliability while minimizing data that can identify users or grant access. This must be enforced end to end—from the application, database driver, and database server to telemetry collection, storage, and export pipelines.

## 1. Identifying Sensitive Data in Database Access

Sensitive data does not reside solely in obviously named columns like `email` or `phone`. It can appear inside string-concatenated SQL statements, bind parameter values, filter predicates, exception messages, query comments, trace attributes, or connection details.

| Location | Examples of Exposed Data | Risk |
|---|---|---|
| SQL statements with literals | Emails, account numbers, order IDs, usernames | Statement logs may persist raw business values |
| Bind parameters | Passwords, tokens, card numbers, phone numbers, addresses | Debug tools or drivers may log parameter values |
| Error messages | Invalid input values, record contents, full SQL | Exceptions can push data into application logs or error trackers |
| Connection strings | Passwords, tokens, internal hostnames, credentials | Startup/config logs can leak credentials and network topology |
| Traces and APM attributes | User IDs, session IDs, SQL statements, parameters, request bodies | Data may be replicated across multiple observability platforms |
| SQL comments and query tags | User IDs, request IDs that can link identities | Comment contents may appear in server logs or analysis tools |
| Execution plans and diagnostics | Literals, sensitive table/column names, internal schemas | Can disclose data or architectural details beyond what is needed |

Classify data before deciding how to record it. A policy typically distinguishes these categories:

- **Authentication secrets:** passwords, access tokens, refresh tokens, API keys, encryption keys, and connection strings containing credentials. Never write raw values to logs.
- **Personally identifiable data:** full names, emails, phone numbers, addresses, government/personal IDs, or codes linkable to an individual.
- **Restricted financial and business data:** account numbers, payment data, transaction amounts, or contract terms depending on system scope.
- **Domain-sensitive data:** health records, HR records, or other data subject to dedicated protection requirements.
- **Internal operational metadata:** host addresses, schema names, table structures, tenant details, and internal identifiers that could aid system reconnaissance.

Do not rely solely on column names for identification. A column named `value`, `payload`, `metadata`, or `reference` can still hold sensitive data. Understand the semantics of the data and its path across components.

## 2. Distinguishing SQL Statements, Parameters, and Observation Records

A query typically has three parts to examine separately:

1. **SQL pattern:** statement structure and placeholders, such as `WHERE customer_id = ?`.
2. **Parameter values:** actual values bound to placeholders at execution time.
3. **Observation record:** telemetry recorded to track execution, such as query ID, duration, rows returned, error status, and parameter metadata.

Using prepared statements separates SQL structure from input data and reduces SQL injection risk. However, prepared statements **do not automatically guarantee parameters are hidden from logs**. Drivers, data access libraries, proxies, APM agents, or server logging settings can still record bind parameter values.

For example, the following query template contains no specific email:

```sql
SELECT customer_id, status
FROM customer
WHERE email = ?;
```

At runtime, the application might pass `person@example.test` for the parameter. If logs store only the SQL template and query ID, identifying data stays out of logs. If full bind-value logging is enabled, the email can still be recorded even though the SQL uses a placeholder.

Conversely, concatenating values directly into the statement puts data right inside the SQL string:

```java
// Avoid: input value becomes part of the SQL string.
String sql = "SELECT customer_id FROM customer WHERE email = '" + email + "'";
```

Beyond injection risk, this style embeds real data in any logged SQL statement. Use parameterization and enforce a dedicated logging policy for parameters.

## 3. Principles for Designing a Masking Policy

### Purpose-Driven Minimal Collection

Before recording a field, ask which operational question it helps answer. To identify slow queries, you typically need the query ID, SQL pattern, execution duration, rows read or returned, error status, execution count, and timestamp. You rarely need emails, phone numbers, or full record payloads.

Prefer an **allowlist**: permit only fields verified as safe and clearly purposeful. This is easier to govern than a denylist, because new sensitive fields can appear in payloads unknown to a blocklist.

A minimal event record might look like:

```json
{
  "event": "db.query.completed",
  "query_id": "customer.lookup",
  "duration_ms": 84,
  "rows_returned": 1,
  "parameter_count": 1,
  "parameter_types": ["STRING"],
  "outcome": "success"
}
```

This record gives operations teams the data needed to identify query patterns and evaluate execution time without logging the supplied email value.

### Mask Before Writing and Exporting Data

Filtering should happen at the log source—before data is serialized, written to disk, or sent over the network. Masking only in the dashboard UI leaves raw values sitting in source logs, backups, queues, or APM backends.

The processing flow should follow this order:

1. Define event schemas and classify data fields.
2. Strip or transform sensitive fields inside the application, driver, or log-emitting component.
3. Validate the transformed record against allowlist rules.
4. Write or ship the sanitized record to the observability system.
5. Enforce access controls, retention periods, and export governance.

If a field's safety cannot be determined, the policy should drop the field or replace it with generic metadata. Never fall back to logging raw data when a filter encounters an error.

### Do Not Confuse Masking with Encryption

Disk encryption or transport encryption protects data at rest and in transit, yet anyone authorized to read logs can still see contents once decrypted. Data masking reduces sensitive data written in the first place. Both controls complement each other and are not substitutes.

## 4. Choosing How to Handle Sensitive Values

No single technique fits every data type. Choose based on analytical purpose and sensitivity level.

| Technique | How It Works | When Appropriate | Limitations to Note |
|---|---|---|---|
| Omit | Do not record the field or value | Secrets, tokens, passwords, contents unnecessary for diagnosis | Cannot query back by the omitted value |
| Partial mask | Replace part of the value with mask characters | Support UIs needing limited format recognition | Unmasked portion may still allow identification or guessing |
| Fixed placeholder | Record `REDACTED` or data type instead of value | Logs need to show a parameter existed without its content | Cannot correlate the same entity across multiple events |
| HMAC pseudonymization | Generate stable token using a separate secret key | Need to correlate events for the same entity within controlled scope | Still linkable data; key must be protected and purpose restricted |
| Aggregate or bucket | Record counts, types, length buckets, or value ranges | Analyzing load, parameter sizes, and query behavior | Does not preserve per-record detail |

For passwords, tokens, and secret keys, the safe choice is never logging the value. Partial masking or hashing is unnecessary for diagnostics and can create a false sense of security.

For identifiers that must be correlated across events, you can use HMAC with a separately managed key. Do not use plain SHA-256 on emails, phone numbers, or low-entropy values: anyone holding the hash can run dictionary attacks to recover inputs. HMAC hinders offline guessing while the key stays secret, yet outputs remain linkable across activities and must be protected as pseudonymized data.

When only load analysis is needed, replacing concrete values with data types, parameter counts, nullability, or size buckets is usually sufficient. For example, record `STRING`, `length_bucket=16-32`, or `is_null=false` instead of the actual string.

## 5. Safe Query Logging in Java Applications

### Using Prepared Statements and Logging Metadata

The following example uses JDBC to pass parameters separately from the SQL statement. The log records only the query ID, duration, and parameter types—never the email:

```java
String queryId = "customer.lookup";
String sql = "SELECT customer_id, status "
        + "FROM customer WHERE email = ?";

long startedAt = System.nanoTime();
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);

    try (ResultSet resultSet = statement.executeQuery()) {
        // Process business results.
    }

    long durationMs = (System.nanoTime() - startedAt) / 1_000_000;
    logger.debug(
            "db.query.completed queryId={} durationMs={} parameterTypes={}",
            queryId, durationMs, "[STRING]");
} catch (SQLException exception) {
    long durationMs = (System.nanoTime() - startedAt) / 1_000_000;
    logger.warn(
            "db.query.failed queryId={} durationMs={} sqlState={} errorType={}",
            queryId, durationMs, exception.getSQLState(),
            exception.getClass().getSimpleName());
    throw exception;
}
```

This example only illustrates metadata logging. In real applications, ensure loggers, JDBC interceptors, and APM libraries do not automatically record bind parameter values or full exception messages elsewhere.

### Avoid Logging Parameter Objects Directly

Logging patterns like these can expose data:

```java
// Avoid: parameter array may contain personal data or secrets.
logger.debug("SQL parameters: {}", parameters);

// Avoid: error message may contain SQL or input values.
logger.error("Database query failed: {}", exception.getMessage());

// Avoid: connection string may contain username and password.
logger.info("Connecting with URL: {}", jdbcUrl);
```

Log error codes, `SQLState`, exception types, query IDs, and processing duration. If extra details are required, pull from controlled fields or use sanitized error messages. Never pass entire request objects, entities, or parameter maps generically into a logger.

### Controlling Dynamic SQL

Prepared statements parameterize values, but not every SQL element can become a placeholder. Table names, column names, `ORDER BY` clauses, or sort directions generally must be chosen from an allowlist. Never concatenate arbitrary user-supplied strings directly into a statement.

```java
// Only select identifiers from a fixed allowlist in code.
String orderColumn = switch (requestedSort) {
    case "created" -> "created_at";
    case "status" -> "status";
    default -> "created_at";
};

String sql = "SELECT id, status FROM orders ORDER BY " + orderColumn;
```

Controlled choices keep SQL shapes predictable and prevent arbitrary input from entering structural clauses. Do not log the raw invalid input value in error logs when a selection is rejected.

## 6. Protecting Slow Query Logs, Audit Logs, and Execution Plans

Masking in the application logger is not enough. The DBMS may provide slow query logs, general query logs, audit logs, query history, statement statistics, or diagnostic utilities. Each source may capture SQL text, literals, bind parameters, or session metadata.

When configuring these sources, verify:

- Enable only the log types needed for diagnostics and for an appropriate duration.
- Inspect bind parameter logging options; disable raw parameter capture unless explicitly approved.
- Prefer normalized SQL templates or fingerprints rather than storing statements containing literals.
- Review error logs, audit logs, and slow query logs separately; each can follow different recording rules.
- Restrict log read access based on operational role and incident response need.
- Set retention limits and purge workflows for copies, exports, and analytics stores.

Execution plans are valuable for inspecting access paths, join orders, chosen indexes, estimated rows, and costs. However, plans can still contain literals or internal object names depending on the DBMS and capture method. Inspect actual contents before sending plans to external services. During performance analysis, you can usually replace literals with placeholders while keeping the needed plan structure.

Avoid leaving debug modes that log all SQL statements and parameters enabled in production long-term. When investigating a specific incident, bound the scope, duration, access permissions, and collected fields; once finished, revert the temporary configuration and handle captured records per retention policy.

## 7. Protecting Traces, Metrics, and Correlation Metadata

### Traces and Spans

Traces often carry attributes like operation name, SQL statement, database name, user ID, session ID, and request ID. Do not attach full requests or query parameters to span attributes. Prefer:

- Stable operation names or query IDs, such as `customer.lookup`.
- Database type, success/error status, and execution duration.
- Rows returned or rows affected where appropriate.
- Normalized SQL fingerprints, when query grouping is needed.
- Random correlation IDs that contain no emails, phone numbers, or guessable identifiers.

A random trace ID links events within a request without recording user identity. However, if a mapping table linking trace IDs to users is stored elsewhere, access to that mapping table must still be tightly controlled.

### Metrics and High-Cardinality Labels

Metrics should use bounded-value labels such as `operation`, `database_role`, `outcome`, or `query_group`. Never use emails, user IDs, order IDs, session IDs, or SQL text as metric labels. Per-request unique values both risk leaking data and cause cardinality explosions, wasting memory and degrading monitoring systems.

For example, this metric uses stable labels:

```text
db_query_duration_seconds{operation="customer.lookup",outcome="success"}
```

Avoid creating metrics like:

```text
db_query_duration_seconds{email="person@example.test"}
```

### Comments Inside SQL Statements

Some systems embed comments in SQL to attach service names, job names, or trace IDs. This helps correlate application logs with database server activity, yet comments can be persisted in query logs. Include only approved, length-bounded metadata containing no user data or secrets. Never embed full URLs, request headers, or payloads in comments.

## 8. Controlling Errors, Exceptions, and Diagnostic Configurations

Exception messages from drivers or DBMSs can contain SQL statements, table names, input values, or connection details. Never assume `getMessage()` is always safe to log. Separate operational telemetry from user-facing responses:

| Audience | Appropriate Information |
|---|---|
| Operational logs | Query ID, `SQLState`, error type, duration, trace ID, and sanitized context |
| User-facing responses | Generic message and lookup error code, with no SQL or internal details |
| Restricted investigation channel | Controlled extra details, only when necessary and with proper authorization |

Never return SQL statements, stack traces, or raw error messages to clients. Never log raw connection configurations at application startup. If startup configuration confirmation is needed, log only environment name, connection type, success status, and non-sensitive config identifiers.

Also audit indirect logging paths: ORM interceptors, JDBC proxies, retry libraries, telemetry collectors, error-tracking tools, crash reports, and support dumps. Masking in one layer does not guarantee other layers mask as well.

## 9. Testing Your Masking Policy

A policy is only trustworthy when tested with clearly identifiable synthetic data. Build a test dataset containing synthetic canary strings such as `TEST_EMAIL_7F3A`, `TEST_TOKEN_9C2D`, or fake account numbers. Exercise read, write, error, timeout, and retry paths; then search for those canary strings across every observability output.

A testing workflow can follow these steps:

1. Inventory all log and telemetry sources: application, driver, ORM, database server, proxy, APM, tracing, metrics, and error trackers.
2. Specify allowed, omitted, and transformed fields per event type.
3. Run successful queries with synthetic sensitive parameters.
4. Trigger syntax errors, constraint violations, timeouts, rollbacks, and connection failures to inspect exception outputs.
5. Inspect slow query logs, audit logs, trace spans, metric labels, application logs, and exported datasets.
6. Search for canary strings and verify no raw values appear in any destination.
7. Test filter error cases or unrecognized payloads; the system must drop unsafe fields or refuse to emit the event.
8. Repeat whenever upgrading drivers, ORMs, APM agents, database configurations, or schemas.

An automated test example can assert that a log record does not contain a canary string:

```java
String canary = "TEST_TOKEN_9C2D";
String logEvent = captureDatabaseLogEvent(canary);

if (logEvent.contains(canary)) {
    throw new AssertionError("Sensitive test value leaked into log");
}
```

This is an illustrative test. A thorough test suite should inspect every sink and event type, including driver-level and server-level logs rather than just the application logger.

## 10. Access Control, Retention, and Data Leak Incident Handling

Even sanitized logs can contain internal metadata and pseudonymized IDs. Protect the observability system with operational controls:

- Grant log read access based on roles and least privilege.
- Separate pipeline administration, log viewing, and data export permissions.
- Encrypt logs in transit and at rest; manage encryption keys separately from data.
- Audit searches, downloads, shares, and logging configuration changes.
- Enforce purpose-bound retention windows; purge expired data from replicas and secondary stores per procedure.
- Govern dev and test environments so production logs are never copied into them inadvertently.

If sensitive data is discovered in logs, identify the data type, timeframe, receiving systems, and authorized viewers. Pause the leaking log source or deploy masking rules, restrict access to affected records, assess copies and exports, and purge or retain per organizational incident response procedures. If credentials were exposed, evaluate revoking or rotating them. Do not merely edit a dashboard and consider the incident closed.

## 11. Common Mistakes

1. **Assuming prepared statements mask parameters automatically:** drivers or APMs can still log bind values.
2. **Masking only in the UI:** raw data remains in source logs, queues, or backups.
3. **Logging whole objects for debugging:** entities, requests, or parameter maps may hold unexpected sensitive fields.
4. **Logging raw exception messages:** error text can contain SQL, literals, or input data.
5. **Using unkeyed hashes on predictable data:** emails and phone numbers can be recovered via dictionary attacks.
6. **Putting identifiers in metric labels:** both inflates cardinality and creates another store of identifying data.
7. **Leaving verbose logging on indefinitely:** debug modes increase cost, disk usage, and exposure risk.
8. **Ignoring server-side log sources:** safe app configuration does not guarantee safe slow query logs or audit logs.
9. **Failing to test error paths:** data may leak only on timeouts, rollbacks, or exceptions.
10. **Treating pseudonymized data as anonymous:** stable tokens still link events together and require protection.

## 12. Pre-Deployment Checklist

- [ ] Classified sensitive data that could appear in SQL, parameters, errors, and metadata.
- [ ] Defined safe-field allowlists for every log and trace type.
- [ ] Used prepared statements for input values and allowlists for dynamic SQL clauses.
- [ ] Prevented loggers from printing parameter objects, requests, entities, or raw error messages.
- [ ] Audited bind parameter settings, slow query logs, audit logs, and APM tools.
- [ ] Excluded personal identifiers and SQL text from metric labels.
- [ ] Applied masking at the source before writing or shipping telemetry.
- [ ] Configured access controls, encryption, auditing, and log retention limits.
- [ ] Tested with synthetic canaries across both success and error paths.
- [ ] Re-verified logs after upgrading drivers, ORMs, agents, or database settings.

Masking sensitive data in SQL statements, parameters, and diagnostic records lets operations teams maintain observability without over-collecting user data. Log query patterns and measurement metadata, omit or transform sensitive values right at the source, govern every telemetry destination, and test both success and error paths. When applied consistently, logs still support finding slow queries, analyzing errors, and monitoring load while sharply reducing data exposure risks through the monitoring pipeline.
