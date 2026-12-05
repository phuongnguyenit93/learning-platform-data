# Observing Sessions in Tables Without Exposing Access Information

Spring Session JDBC stores session state in database tables, typically `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. These tables are useful when investigating session counts, expiration times, cleanup activity, or storage errors. However, the data inside can contain session IDs, principal names, authentication details, and application attributes. A session ID usually acts as a bearer credential: anyone holding that value can impersonate the client until the session is revoked or expires.

Operational observability must therefore follow data minimization: collect enough information to know whether the system is healthy or experiencing an incident, without exposing cookies, session IDs, `SecurityContext`, tokens, or personal data in dashboards, logs, support tickets, or reports. This lesson covers how to observe Spring Session JDBC safely, from aggregate queries to database permissions and support workflows.

## 1. Sensitive Data in the Two JDBC Tables

Spring Session's standard schema separates session metadata from session attributes:

| Table/column | Contents | Protection level needed |
|---|---|---|
| SPRING_SESSION.SESSION_ID | Identifier sent by client via cookie or header | Highly sensitive; treat as a credential |
| SPRING_SESSION.PRIMARY_ID | Internal key linking metadata to attributes | Do not expose; use only in internal queries |
| SPRING_SESSION.PRINCIPAL_NAME | Username or principal | Personally identifiable data |
| SPRING_SESSION.CREATION_TIME | Session creation timestamp | Metadata potentially linked to user behavior |
| SPRING_SESSION.LAST_ACCESS_TIME | Most recent access timestamp | Activity metadata; restrict access |
| SPRING_SESSION.EXPIRY_TIME | Expiration timestamp | Operational metadata; display only as needed |
| SPRING_SESSION_ATTRIBUTES.ATTRIBUTE_NAME | Attribute name, which may reveal data types | Limit visibility |
| SPRING_SESSION_ATTRIBUTES.ATTRIBUTE_BYTES | Serialized value, potentially containing `SecurityContext` or personal data | Never display in dashboards |

Not every attribute is secret, yet the attributes table does not pre-classify which fields are safe to disclose. An attribute may hold authentication objects, user details, cart IDs, workflow states, or application-defined data. Therefore, do not query or export the entire table just to see what a session contains.

### 1.1. A Session ID Is a Credential

A session cookie typically carries an identifier value. When the server receives a valid value, it can restore the session and the authentication state attached to that session. Accordingly:

- Do not capture screenshots of cookies/session IDs to attach to tickets.
- Do not log `Cookie` or `Set-Cookie` headers in access logs.
- Do not place session IDs in URLs, query strings, trace attributes, or metric labels.
- Do not send session IDs over unprotected chat or email.
- Do not display full ID values in administrative tools.

The fact that an ID is not a password does not make it public. If it can be used to continue an authenticated session, protect it as an access credential.

## 2. Operational Observability Differs from Reading Session Contents

Most operational questions can be answered using aggregate metadata:

- How many sessions have not expired?
- How many rows have expired but await cleanup?
- Are session counts spiking or dropping abnormally?
- Is cleanup running and removing data?
- Are attribute row counts and storage usage growing abnormally?
- Are repository queries slow or encountering connection errors?

These questions do not require knowing session IDs, principal names, or attribute contents. A good dashboard shows counts by environment, application, time window, or status bucket; it does not display individual users or individual sessions.

| Need | Data to display | Data to omit |
|---|---|---|
| Track total sessions | Session count | Session ID |
| Track timeouts | Session counts by expiration bucket | Cookies or tokens |
| Track cleanup | Expired row count, cleaned row count | Principal of each session |
| Track size | Total attributes, table storage size | `ATTRIBUTE_BYTES` |
| Investigate a support ticket | Existence/expiration status and relative timestamps if permitted | Raw ID value or full `SecurityContext` |

Never run `SELECT *` queries against the session table or attributes table in observability tools. Such statements can pull sensitive data into terminal histories, query logs, clipboards, screenshots, or APM systems.

## 3. Understand Metadata Before Writing Queries

Spring Session JDBC timestamp columns are typically stored as epoch milliseconds:

- `CREATION_TIME`: session creation timestamp.
- `LAST_ACCESS_TIME`: most recent access timestamp.
- `MAX_INACTIVE_INTERVAL`: maximum inactivity duration, in seconds.
- `EXPIRY_TIME`: expiration timestamp in epoch milliseconds.

For positive timeouts, `EXPIRY_TIME` is typically calculated from the last access time plus the maximum inactivity interval. Use matching units when comparing. Never compare epoch milliseconds directly against `CURRENT_TIMESTAMP` or epoch seconds values.

A row still existing in the table does not necessarily mean the session is still accepted. The session may already be expired while the cleanup job has not yet physically deleted it. The repository must enforce expiration logic when looking up sessions; cleanup is responsible for purging old data on schedule.

Therefore, the row count in `SPRING_SESSION` is a storage metric, not an exact count of currently logged-in or actively interacting users at the moment of inspection.

## 4. Aggregate Session Count Queries

The following query returns only an aggregate count, without returning session IDs or principals:

~~~sql
SELECT COUNT(*) AS SESSION_ROWS
FROM SPRING_SESSION;
~~~

This is the total physical rows currently present. It may include expired sessions awaiting cleanup. Do not interpret this figure as active logged-in users.

To count rows whose expiration timestamp is still in the future, pass the current time in epoch milliseconds:

~~~sql
SELECT COUNT(*) AS NOT_EXPIRED_ROWS
FROM SPRING_SESSION
WHERE EXPIRY_TIME > ?;
~~~

The parameter is `nowEpochMillis`. The name `NOT_EXPIRED_ROWS` is intentional: this is the count of rows not yet past their expiration timestamp in metadata, which does not prove users are actively interacting or still hold valid permissions.

Separately count rows that have expired yet remain in the table:

~~~sql
SELECT COUNT(*) AS EXPIRED_ROWS_PENDING_CLEANUP
FROM SPRING_SESSION
WHERE EXPIRY_TIME <= ?;
~~~

The parameter is also epoch milliseconds. If this count grows continuously, check the cleanup schedule, database errors, job runtime, and the index on `EXPIRY_TIME`. Never manually delete all matching rows in production solely based on a dashboard reading.

### 4.1. Grouping by Expiration Status

You can build a bucketed report to see how many sessions are expired, expiring soon, and remaining active:

~~~sql
SELECT
    CASE
        WHEN EXPIRY_TIME <= ? THEN 'EXPIRED'
        WHEN EXPIRY_TIME <= ? THEN 'EXPIRING_SOON'
        ELSE 'NOT_EXPIRING_SOON'
    END AS EXPIRY_BUCKET,
    COUNT(*) AS SESSION_COUNT
FROM SPRING_SESSION
GROUP BY
    CASE
        WHEN EXPIRY_TIME <= ? THEN 'EXPIRED'
        WHEN EXPIRY_TIME <= ? THEN 'EXPIRING_SOON'
        ELSE 'NOT_EXPIRING_SOON'
    END;
~~~

Parameters are bound in order of appearance: `nowEpochMillis`, `soonEpochMillis`, then repeating those two values for the `GROUP BY` expression. `soonEpochMillis` is the current timestamp plus an operational warning window.

Bucket names describe metadata only. Do not display per-session details in summary tables. If small bucket counts could reveal activity of a single individual or tiny group, merge buckets or suppress counts below an internal disclosure threshold.

## 5. Monitoring the Attributes Table Without Reading Payloads

To detect rapid growth in the attributes table, counting rows is enough:

~~~sql
SELECT COUNT(*) AS ATTRIBUTE_ROWS
FROM SPRING_SESSION_ATTRIBUTES;
~~~

Trends over time can be compared using metrics or periodic snapshots. Avoid selecting `ATTRIBUTE_BYTES` to compute sizes or export contents. When storage size measurements are needed, use table/index storage statistics from the DBMS or database admin tools; do not pull full byte payloads to a workstation.

There is no need to group by `ATTRIBUTE_NAME` in public dashboards. Attribute names can sometimes reveal business workflows—for instance, an attribute might indicate a user is in a checkout or authentication flow. If detecting unusual attributes is needed, match against an approved list of names and return only totals across broad groups.

## 6. Checking a Single Session Without Exposing Its ID

During a specific incident, support staff may need to confirm whether a session still exists or has expired. If procedures allow ID-based lookup, use that value strictly as a bound parameter and return only minimal output:

~~~sql
SELECT CASE
    WHEN COUNT(*) > 0 THEN 1
    ELSE 0
END AS SESSION_IS_NOT_EXPIRED
FROM SPRING_SESSION
WHERE SESSION_ID = ?
  AND EXPIRY_TIME > ?;
~~~

The two parameters are the session ID obtained via a protected support channel and the current epoch milliseconds. The output is strictly `0` or `1`; never return the ID, principal, cookie, or attributes.

This query must still be tightly controlled:

- Do not record bound values in application logs or SQL bind-value logs.
- Do not save queries with embedded parameters in tickets.
- Restrict execution strictly to authorized personnel.
- Never allow end users to query arbitrary IDs via a public endpoint.
- Clear temporary data from clipboards, shell histories, and export files once done.

A result of `1` only means a session row exists with a future expiration timestamp. It does not prove the current holder of the ID is the rightful owner, nor that all business permissions remain valid.

## 7. Creating a Read-Only Observability Layer

Do not grant read access on the full underlying tables to everyone viewing dashboards. A safer pattern is creating views that return only aggregate data and granting view read access to the monitoring account.

Example summary row-count view:

~~~sql
CREATE VIEW SESSION_OBSERVABILITY_SUMMARY AS
SELECT COUNT(*) AS SESSION_ROW_COUNT
FROM SPRING_SESSION;
~~~

Then a DBA grants `SELECT` on the view to the monitoring role without granting `SELECT` on the base tables. `GRANT` syntax and permission revocation differ across PostgreSQL, MySQL, SQL Server, and Oracle; apply the syntax appropriate for your DBMS.

For dynamic time-window reports, use a stored procedure or an internal service running only approved aggregate queries, accepting timestamps as parameters and returning filtered numbers. Do not create a view containing one row per session and assume hiding the ID column is safe enough: combinations of timestamps and metadata can still identify an individual.

### 7.1. Separating Application and Monitoring Accounts

Maintain at least two permission tiers:

| Account/role | Required permissions |
|---|---|
| Spring Session application role | `SELECT`/`INSERT`/`UPDATE`/`DELETE` operations needed by repository and cleanup |
| Monitoring role | Read-only access to views or procedures returning aggregate metrics |
| DBA/break-glass role | Controlled administrative access, used strictly with approval and audit |

Never use application database credentials inside dashboards or BI tools. The application account may need to read `ATTRIBUTE_BYTES`; a routine monitoring account does not need that privilege.

## 8. Keeping Session Information Out of Logs, Traces, and Metrics

Leaks often happen outside the database. Sources to audit:

- Reverse proxy and web server access logs.
- Request/response logs when debug logging is enabled.
- APM agents capturing HTTP headers.
- Distributed tracing and baggage.
- Error reports serializing requests or sessions.
- Dashboards with labels by username or session ID.
- Support tickets containing cookies copied from browsers.

Never log `Cookie`, `Set-Cookie`, `Authorization` headers, session IDs, or full `SecurityContext` objects. When correlating events belonging to the same session during investigation, use a controlled pseudonymous fingerprint instead of the raw ID.

### 8.1. Using HMAC When Event Correlation Is Needed

If you need to know whether two log entries belong to the same session without exposing the session ID, compute a fingerprint with HMAC-SHA-256 using a secret accessible only to the observability system:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
byte[] digest = mac.doFinal(sessionId.getBytes(StandardCharsets.UTF_8));
String fingerprint = HexFormat.of().formatHex(digest);
~~~

This example illustrates the computation only. `hmacKey` must be retrieved from a secret manager/KMS, never hardcoded or logged. A fingerprint remains pseudonymous data capable of linking activity over time; limit access permissions, retention, and scope of use.

Avoid unkeyed hashes such as `SHA-256(sessionId)` if preventing unauthorized cross-referencing is important. HMAC with a secret prevents parties without the key from building lookup tables. When rotating keys, account for old and new fingerprints no longer matching.

## 9. Safe Metrics and Dashboards

Operational metrics can be collected using low-cardinality labels:

| Suggested metric | Meaning | Safe labels |
|---|---|---|
| Unexpired session count | Session store scale trend | environment, application |
| Expired sessions awaiting cleanup | Cleanup backlog tracking | environment, store |
| Attribute row count | Data growth tracking | environment, application |
| Repository query duration | Detect database slowness | operation, database |
| Repository error rate | Detect connection/SQL failures | normalized error class |
| Deserialization failure count | Detect incompatible data or versions | serializer version, app version |
| Cleanup duration | Track background job performance | environment, store |

Never use session ID, username, email, full IP, or principal name as metric labels. Those values create high cardinality and can expose individual behavior. If investigating a specific account is necessary, use a controlled support workflow instead of general dashboards.

Collect metrics at appropriate intervals rather than running full-table count queries on every request. On large tables, aggregate queries still consume I/O and CPU. Use proper indexes, database statistics, periodic snapshots, or views/materialized views when freshness requirements allow.

## 10. Support Workflow When Users Report Lost Sessions

When handling an incident, do not ask users to send cookies or session IDs over ordinary channels. Collect non-sensitive details first:

1. Support ticket ID and timestamp of the incident.
2. Environment, application, and deployment region.
3. Type of action the user performed before losing the session.
4. System-generated correlation ID, if available.
5. Application version and handling node, if safely logged.

Operations teams check repository error trends, Redis/JDBC connectivity, expiration, cleanup, and deployments. If a specific session must be checked, use an authorized internal tool that hides the ID and returns only minimal status such as exists, expired, or not found.

If a user accidentally sends a cookie or session ID, treat that value as compromised: do not quote it back into the ticket, redact it from support records per policy, and consider revoking the corresponding session. Never reuse an ID sent over an unprotected channel to test login.

## 11. Auditing Access and Protecting Observability Data

Read access on session tables is a privilege that can reach authentication data. Audit:

- Who queried base tables or invoked session lookup tools?
- What was the timestamp and business justification?
- Which query ran and how many rows were returned?
- Was any data exported, downloaded, or copied?
- Were any sessions modified or deleted?

Audit logs must also avoid storing session IDs, cookies, sensitive principals, or payloads. Log normalized query names, database account, ticket ID, returned row counts, and execution duration.

Separate read permissions from write permissions. Monitoring roles must not `UPDATE` or `DELETE`. Observability tools should not include a delete-session button unless it is a dedicated administrative tool with confirmation, auditing, and bounded revocation scope.

## 12. Protecting Queries and Output Data

All query parameters such as session IDs or timestamps must be bound via `PreparedStatement` or Spring JDBC. Never concatenate input strings into SQL:

~~~java
String sql = """
    SELECT COUNT(*)
    FROM SPRING_SESSION
    WHERE SESSION_ID = ?
      AND EXPIRY_TIME > ?
    """;

Integer active = jdbcTemplate.queryForObject(
    sql,
    Integer.class,
    suppliedSessionId,
    nowEpochMillis
);
~~~

This example returns a count, not the session ID. `suppliedSessionId` must come from an authenticated internal workflow and must not be logged. When using `NamedParameterJdbcTemplate`, bind parameters as well; named parameters do not replace access control checks.

Never return raw SQL errors to end users or dashboards. Database messages can reveal schema names, table names, statements, or parameter values. Log normalized errors with correlation IDs; keep details restricted to authorized operations personnel.

## 13. Monitoring Cleanup Without Reading Session Contents

Spring Session JDBC can clean up expired sessions on a schedule. To evaluate cleanup:

- Monitor expired row counts before and after each cycle.
- Monitor runtime duration and job failure counts.
- Verify the index on `EXPIRY_TIME` and its execution plan.
- Monitor lock waits, deadlocks, connection pools, and transaction duration.
- Compare attribute row counts and session counts to detect abnormal growth.

Example comparing two snapshots:

| Time | Session rows | Expired rows pending cleanup |
|---|---:|---:|
| Before cleanup | 120,000 | 8,500 |
| After cleanup | 111,700 | 120 |

These figures are examples only. If backlog does not decrease after several cycles, check the scheduler and delete privileges of the application account. Never query or export attribute contents to figure out which users still hold sessions.

## 14. Retaining and Deleting Observability Data

Aggregate data is generally less sensitive than session data, yet can still reveal activity scale or service usage windows. Set appropriate retention periods:

- Detailed metrics can be retained shorter than daily summaries.
- Support logs should be retained strictly per organizational operational and legal policy.
- HMAC fingerprints need explicit expiration, purpose, and access restrictions.
- Temporary export files must be deleted after investigation.
- Never replicate session payloads into data warehouses for general analytics.

When a session is invalidated or expires, the repository and cleanup must remove data as designed. Copies in logs, traces, backups, exports, or tickets do not vanish automatically with Redis/JDBC TTLs; they require their own retention policies.

## 15. Testing Safe Observability

Before releasing dashboards or support tools to production, test both returned data and database permissions:

| Scenario | How to test | Expected result |
|---|---|---|
| Total sessions dashboard | Run aggregate query | Only counts and buckets |
| Monitoring account | Attempt to read summary view | Succeeds |
| Monitoring account reads base table | Attempt `SELECT SESSION_ID` or `ATTRIBUTE_BYTES` | Denied |
| HTTP logs | Send request with cookie | Cookie does not appear in logs |
| APM/tracing | Inspect captured headers and attributes | No session ID or `Authorization` |
| Support session check | Query via internal tool | Returns minimal status only |
| Bind parameters | Submit input with special SQL characters | Value is bound, SQL structure unaltered |
| Metric cardinality | Create multiple sessions/principals | No labels generated per session or user |
| Cleanup | Create expired sessions in test environment | Backlog shrinks after cleanup |
| Data export | Download report | No cookies, principals, or payloads |

Use the same DBMS engine as production to test views, roles, grants, query plans, and audit behavior. H2 can support unit tests, yet does not verify permissions and SQL syntax on PostgreSQL, MySQL, SQL Server, or Oracle.

## 16. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Dashboard displays cookies or session IDs | Used `SELECT *` or logged full HTTP headers | Query aggregates only; redact sensitive headers |
| Operators see usernames in reports | Grouped by `PRINCIPAL_NAME` | Use aggregate figures; pseudonymize only with approved need |
| BI account can read `ATTRIBUTE_BYTES` | Granted `SELECT` on base tables | Revoke privileges and grant on summary views |
| Session count exceeds logged-in users | Counting physical rows, including expired rows awaiting cleanup | Name metrics accurately and distinguish logical/physical state |
| Monitoring queries slow down database | Full-table scans run too often | Use indexes, snapshots, sampling schedules, and execution plans |
| Tickets contain session IDs | Asking users to send cookies for support | Replace with correlation IDs; handle/revoke exposed values |
| HMAC fingerprints correlate for too long | Key never rotated or no retention limit | Cap duration, scope, and access; manage keys via KMS |
| Query logs record bind values | Parameter logging enabled in live environment | Disable/redact bind-value logging and inspect APM |
| Monitoring role can modify data | Overly broad permissions granted | Separate read-only roles from application/DBA roles |

## 17. Deployment Principles

- Treat `SESSION_ID` as a bearer credential; never expose, log, or display it in dashboards.
- Never use `SELECT *` on session and attribute tables in observability workflows.
- Use aggregate queries returning only counts, buckets, or minimal status.
- Distinguish physical row counts, sessions not yet past `EXPIRY_TIME`, and active users.
- Never read or export `ATTRIBUTE_BYTES`; this data may contain `SecurityContext` and personal details.
- Restrict monitoring permissions to read-only views/procedures; do not grant base table access unnecessarily.
- Bind all parameters via JDBC; never record session ID values in SQL logs or tickets.
- Redact `Cookie`, `Set-Cookie`, `Authorization`, and sensitive headers in proxies, application logs, and APM.
- If event correlation is needed, use keyed HMAC fingerprints with bounded retention and access control.
- Monitor cleanup, query latency, connection errors, and deserialization failures using low-cardinality metrics.
- Audit lookup and export actions; separate observation permissions from session deletion or modification permissions.
- Test database permissions, log redaction, dashboards, and support workflows before deployment.

Safe observability for Spring Session JDBC starts with collecting only the data you actually need. Aggregate metadata suffices to track scale, timeouts, and cleanup; attribute contents and session IDs must be protected like access credentials. By combining aggregate queries, read-only database roles, log redaction, and audited support workflows, operations teams can diagnose session issues without turning observability tools into an authentication leak channel.
