# Access Logging, Audit Trails, and Data Accountability

A customer support representative opens a celebrity customer's profile despite having no work ticket. An administrator modifies an account's privileges and then erases traces of the action. A service reads thousands of records, yet the application logs only a generic error without showing who initiated the request. If an organization cannot record **who accessed which data, what action they performed, when it happened, and what the outcome was**, investigating incidents, detecting abuse, and establishing accountability become extremely difficult.

**Access logging** and **audit logging / audit trails** create evidence of activity on data and systems. They support monitoring, investigation, reconciliation, and demonstrating that controls are operating. However, simply turning on logging does not automatically provide complete traceability: you must decide which events matter, identify actors accurately, protect logs from alteration/deletion, control sensitive data, and maintain an appropriate retention policy.

This lesson belongs to the **Data Security** chapter of the **DATABASE_FUNDAMENTALS** module. Content uses PostgreSQL to illustrate server logging, pgAudit, and triggers capturing row changes; the principles apply more broadly to relational DBMSs and data applications.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the purpose of access logs, audit trails, and accountability.
2. Distinguish application logs, database server logs, audit logs, trigger logs, and transaction logs/WAL.
3. Identify the fields required in an auditable event.
4. Distinguish database login identity from application end-user identity.
5. Design audit tables and triggers to capture data changes in PostgreSQL.
6. Recognize trigger limitations: they do not automatically capture `SELECT`, failed logins, or rolled-back changes.
7. Configure PostgreSQL logging layers and understand the role of pgAudit.
8. Protect the integrity, confidentiality, and availability of logs.
9. Build workflows for monitoring, alerting, retention, investigation, and reconciliation.
10. Avoid logging excessive sensitive data or producing logs that cannot establish accountability.

## 2. Access Logging, Audit Trails, and Accountability

### 2.1. What Is Access Logging?

**Access logging** records activity involving users, services, or processes accessing a system or data. A log entry can show:

- A database connection opened or closed.
- An account login succeeding or failing.
- A query executed.
- An application reading or modifying a dataset.
- A data-export request executed.
- An operation denied due to missing privileges.

The goal is to leave enough trail to observe behavior and detect anomalous activity.

### 2.2. What Is an Audit Trail?

An **audit trail** is a curated, structured collection of events capable of answering audit or investigative questions:

- Who performed the action?
- What action took place?
- Which object or data was affected?
- What were the timestamp and access source?
- Did the action succeed, fail, or get denied?
- Why was the operation performed, if workflows require a reason?
- Which request, transaction, or business workflow is the event tied to?

A log entry stating only "UPDATE succeeded" is insufficient if it fails to identify the table, record, actor, and timestamp.

### 2.3. Accountability

**Accountability** is the ability to tie an action to a responsible actor with sufficient evidence to review that action. It rests on multiple layers:

1. **Identification:** naming the user or service.
2. **Authentication:** verifying who the actor truly is via login mechanisms.
3. **Authorization:** determining what the actor is allowed to do.
4. **Logging:** recording the action and outcome.
5. **Review:** monitoring and examining events.
6. **Response:** acting when violations or anomalies are detected.

Logging is only one piece of accountability. If many users share one database account, logs may identify which service account ran the SQL, yet fail to prove which end user requested the operation.

### 2.4. Example of an Auditable Event

| Field | Illustrative Value | Meaning |
|---|---|---|
| `event_id` | 90821 | Unique event ID |
| `occurred_at` | 2026-12-15T10:20:30Z | Timestamp |
| `db_login` | `app_orders` | Database account |
| `actor_claim` | `employee-1042` | End-user identity declared by the application |
| `action` | `UPDATE` | Action |
| `object` | `public.customer_accounts` | Target object |
| `record_key` | `account_id=501` | Record key |
| `outcome` | `SUCCESS` | Outcome |
| `request_id` | `req-7f2a` | Link to request |
| `source` | `10.0.4.12` | Connection source |

In real systems, `actor_claim` must be understood as **an application-asserted identity** unless backed by an independent verification mechanism. Do not automatically treat it as equivalent to a database-authenticated identity.

## 3. Which Events Should Be Logged?

Not all operations carry the same risk. Audit policy must choose events based on data sensitivity, privileges, business impact, investigative needs, and storage cost.

| Category | Example Events | Purpose |
|---|---|---|
| Authentication | Successful/failed logins, connection close | Detect unauthorized access or password guessing |
| Data access | Reading sensitive tables, bulk queries, data exports | Detect improper viewing or data exfiltration |
| Data changes | `INSERT`, `UPDATE`, `DELETE` on critical data | Trace business changes |
| Data structure | `CREATE`, `ALTER`, `DROP`, `TRUNCATE` | Detect unplanned schema changes |
| Privileges and roles | `GRANT`, `REVOKE`, `CREATE ROLE`, `SET ROLE` | Track privilege changes |
| Administration | Config, extension, or backup-policy changes | Control privileged actions |
| Access denials | Permission denied, policy violations | Detect out-of-bounds access attempts |
| Exports/sharing | File exports, report downloads, creating copies | Trace data leaving the system |
| Business actions | Approving refunds, changing limits, deleting accounts | Link technical ops to business meaning |

### 3.1. Select Events by Risk

For a public product catalog table, logging changes and administrative ops may suffice. For customer profiles, payment accounts, or HR data, an organization may need to log reads, exports, privilege changes, and denials as well.

Do not turn on logging for every single query without evaluation:

- Log volume can grow huge.
- Query text may contain sensitive data.
- I/O and storage costs can increase.
- Important events get buried in unneeded noise.
- Operators may lack capacity to review logs.

The goal is to **log enough to answer risk questions**, not to generate as many log lines as possible.

## 4. Which Fields Should an Audit Event Contain?

| Group | Fields to Consider | Notes |
|---|---|---|
| Event identity | `event_id`, `event_type` | Unique and classifiable |
| Time | `occurred_at`, `received_at` | Use UTC, synchronize clocks |
| Actor | `db_login`, `actor_id`/`actor_claim`, `service_name` | Distinguish authenticated identity from claimed identity |
| Action | `action`, `outcome`, `reason` | Success, failed, denied |
| Object | `schema`, `table`, `record_key`, `resource` | Avoid logging full rows unnecessarily |
| Source | `client_addr`, `application_name`, `host`, `device` | Source signal only, not sole proof |
| Correlation | `request_id`, `correlation_id`, `transaction_id` | Join logs across components |
| Changes | `old_values`, `new_values` or `changed_fields` | Log only permitted fields |
| Context | `approval_id`, `ticket_id`, `business_reason` | Useful for privileged operations |

### 4.1. Time and Clock Synchronization

Events from applications, databases, proxies, and external services come from different machines. If clocks drift, reconstructing event order becomes difficult.

- Standardize stored timestamps in UTC.
- Synchronize server clocks using a reliable time mechanism.
- Record both when the event occurred and when the logging pipeline received it if asynchronous.
- Do not rely solely on timestamps to deduce causal order; use request IDs, transaction IDs, or event IDs to correlate.

### 4.2. Action Outcome

Distinguish at least:

- `SUCCESS`: the action succeeded within the event's scope.
- `DENIED`: rejected by privileges or policy.
- `FAILED`: an execution error occurred.
- `UNKNOWN`: outcome undetermined, such as connection loss around `COMMIT`.

Do not record an action as `SUCCESS` merely because the application sent the SQL. Evaluate outcome at the right boundary: statement, transaction, or business workflow.

### 4.3. Do Not Over-Log Data

An audit event rarely needs to copy an entire record. Consider:

- Logging the record key and list of changed fields.
- Storing before/after values only for fields truly needed for auditing.
- Masking or stripping passwords, tokens, secret keys, card data, and sensitive identifiers.
- Never logging full request payloads when a request ID and normalized fields suffice.
- Evaluating whether storing old/new values creates an extra copy of personal data.

Logs are also data requiring protection. An audit database holding copies of sensitive info can become an even juicier target than business tables.

## 5. Distinguishing Log Types in a Data System

| Type | What It Records | Used For | Replaces an Audit Trail? |
|---|---|---|---|
| Application log | Requests, business handling, errors, actor context | Debugging and app monitoring | Not automatically |
| Database server log | Connections, errors, configured statements, server events | Operations and investigation | Can serve as one audit source |
| Statement audit (e.g., pgAudit) | Configured SQL statements and activity classes | Tracking queries/DDL/privileges | Not always rich enough in business detail |
| Row-level audit trigger | Rows undergoing `INSERT`/`UPDATE`/`DELETE` | Tracking data changes | Does not log `SELECT` or all failures |
| Business event log | Actions like order approval, refunds, profile exports | Business accountability | Key component of auditing |
| Transaction log / WAL | Recovery info and physical/logical changes per DB engine | Crash recovery, replication | Not a human-readable audit trail |

### 5.1. Application Logs

The application knows end-user context, screens, APIs, request IDs, and business intent. Therefore, application logs can record:

```text
actor_id = employee-1042
action = approve_refund
order_id = 1001
approval_id = APR-882
request_id = req-7f2a
outcome = SUCCESS
```

Yet applications can have bugs, be compromised, or drop logs. Cross-check against database trails for critical actions.

### 5.2. Database Server Logs

Server logs can capture connections, error messages, and SQL statements depending on configuration. They help determine which database account connected, which statements were sent, and which errors occurred.

However, a SQL statement does not always express business reasoning or end-user identity. A shared application account may run on behalf of hundreds of staff members.

### 5.3. Row-Level Audit Triggers

Triggers can record changed rows within the same database transaction. They are useful for critical business tables, yet capture only operations firing the trigger and do not replace read-access logging.

### 5.4. WAL Is Not an Audit Log

PostgreSQL's Write-Ahead Log (WAL) serves crash recovery and replication. WAL holds data needed for database recovery per engine design, not to directly answer "which employee read which profile and why."

Do not treat WAL as an easily queryable audit trail, and do not assume retaining WAL long-term satisfies every audit requirement.

## 6. Database Identity vs. End-User Identity

This is one of the most important problems in designing accountability.

### 6.1. One Database Account Shared Across Many People

Suppose every web request connects using role `app_service`. Database logs may record:

```text
db_login = app_service
application_name = customer-portal
action = UPDATE
```

Yet they do not know which of hundreds of employees clicked the button. `application_name` only states the connection-supplied app name, and does not verify personal identity.

### 6.2. Distinguishing session_user and current_user in PostgreSQL

PostgreSQL distinguishes two concepts:

- `session_user`: the initial database identity authenticated when the session was established.
- `current_user`: the effective identity used for privilege checks at execution time; can change via `SET ROLE` or `SECURITY DEFINER` context.

Inside a `SECURITY DEFINER` function, `current_user` is normally the function owner during execution. Thus, to record the initial login inside such a function, `session_user` is usually more accurate. Understand role mechanics before labeling a log column "actor."

### 6.3. Passing Application Context

An application can set actor and request ID in the current transaction:

```sql
BEGIN;

SELECT set_config('app.actor_id', 'employee-1042', true);
SELECT set_config('app.request_id', 'req-7f2a', true);

UPDATE customer_accounts
SET account_status = 'REVIEW'
WHERE account_id = 501;

COMMIT;
```

The trailing `true` makes the setting local to the current transaction only. Triggers can read the values with:

```sql
SELECT current_setting('app.actor_id', true);
SELECT current_setting('app.request_id', true);
```

This links database changes to the application's actor and request.

**Security limit:** a database role permitted to run SQL can usually set this custom setting itself. Therefore, `app.actor_id` is an **application-supplied actor claim**, not independent authentication proof. If the application is compromised or a script sharing the role claims a different actor, the value can be spoofed.

To increase trustworthiness:

- Authenticate users at the application layer and check privileges before acting.
- Allow only trusted backends to connect and set actor context.
- Correlate actor claims with request IDs and application authentication logs.
- Use separate database accounts for services with different trust boundaries.
- Where strong accountability is required, consider per-user DB identities or controlled proxy/delegation mechanisms.

Never rely on a single custom setting as sole proof during an investigation.

## 7. Capturing Row Changes with Audit Tables and Triggers

Triggers can log `INSERT`, `UPDATE`, and `DELETE` events on an important table. The example below uses a mock accounts table and logs only non-secret fields.

### 7.1. Creating the Audit Schema and Owner Role

In a PostgreSQL practice environment, a DBA can create a non-login role to own the audit schema and tables:

```sql
CREATE ROLE audit_owner NOLOGIN;

CREATE SCHEMA audit AUTHORIZATION audit_owner;

REVOKE ALL ON SCHEMA audit FROM PUBLIC;
```

Application roles should not be granted permissions to update or delete audit logs. Creating roles/schemas requires appropriate administrative privileges.

### 7.2. Creating Business and Audit Tables

```sql
CREATE TABLE public.customer_accounts (
    account_id BIGINT PRIMARY KEY,
    account_status TEXT NOT NULL,
    credit_limit NUMERIC(14, 2) NOT NULL
        CHECK (credit_limit >= 0)
);

SET ROLE audit_owner;

CREATE TABLE audit.row_change_log (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    db_login NAME NOT NULL,
    actor_claim TEXT,
    request_id TEXT,
    application_name TEXT,
    client_addr INET,
    schema_name TEXT NOT NULL,
    table_name TEXT NOT NULL,
    operation TEXT NOT NULL
        CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    record_key JSONB NOT NULL,
    old_values JSONB,
    new_values JSONB
);

RESET ROLE;
```

In this model:

- `db_login` records the initial database account.
- `actor_claim` and `request_id` carry application-supplied context.
- `application_name` and `client_addr` assist source investigation.
- `record_key` identifies the row.
- `old_values` and `new_values` store only selected fields.

The audit table should be owned by a dedicated role. Application roles must never receive direct `UPDATE` or `DELETE` on this table.

### 7.3. Writing the Trigger Function

The function below uses `SECURITY DEFINER` to write to the audit table with the function owner's privileges while the application only holds rights to modify the business table. The function pins a controlled `search_path` and schema-qualifies the audit table.

```sql
SET ROLE audit_owner;

CREATE OR REPLACE FUNCTION audit.capture_customer_account_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit.row_change_log (
            db_login, actor_claim, request_id, application_name,
            client_addr, schema_name, table_name, operation,
            record_key, old_values, new_values
        )
        VALUES (
            session_user,
            current_setting('app.actor_id', true),
            current_setting('app.request_id', true),
            current_setting('application_name', true),
            inet_client_addr(),
            TG_TABLE_SCHEMA,
            TG_TABLE_NAME,
            TG_OP,
            jsonb_build_object('account_id', NEW.account_id),
            NULL,
            jsonb_build_object(
                'account_status', NEW.account_status,
                'credit_limit', NEW.credit_limit
            )
        );

        RETURN NEW;

    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO audit.row_change_log (
            db_login, actor_claim, request_id, application_name,
            client_addr, schema_name, table_name, operation,
            record_key, old_values, new_values
        )
        VALUES (
            session_user,
            current_setting('app.actor_id', true),
            current_setting('app.request_id', true),
            current_setting('application_name', true),
            inet_client_addr(),
            TG_TABLE_SCHEMA,
            TG_TABLE_NAME,
            TG_OP,
            jsonb_build_object('account_id', NEW.account_id),
            jsonb_build_object(
                'account_status', OLD.account_status,
                'credit_limit', OLD.credit_limit
            ),
            jsonb_build_object(
                'account_status', NEW.account_status,
                'credit_limit', NEW.credit_limit
            )
        );

        RETURN NEW;

    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit.row_change_log (
            db_login, actor_claim, request_id, application_name,
            client_addr, schema_name, table_name, operation,
            record_key, old_values, new_values
        )
        VALUES (
            session_user,
            current_setting('app.actor_id', true),
            current_setting('app.request_id', true),
            current_setting('application_name', true),
            inet_client_addr(),
            TG_TABLE_SCHEMA,
            TG_TABLE_NAME,
            TG_OP,
            jsonb_build_object('account_id', OLD.account_id),
            jsonb_build_object(
                'account_status', OLD.account_status,
                'credit_limit', OLD.credit_limit
            ),
            NULL
        );

        RETURN OLD;
    END IF;

    RETURN NULL;
END;
$$;

RESET ROLE;
```

Key points to note:

- The function logs `session_user` to retain the initial database login identity.
- `actor_claim` is an application-supplied value, not automatically verified identity.
- The function logs only the listed fields, avoiding copying every column in the row.
- `SECURITY DEFINER` must be protected: the owning role should be non-login; schemas in `search_path` must be trusted; untrusted roles must not create objects in those schemas; object references should be schema-qualified.
- The trigger function executes with the function owner's privileges; whoever installs the trigger needs appropriate privileges on both the table and the function.

### 7.4. Attaching the Trigger to the Business Table

```sql
CREATE TRIGGER customer_accounts_audit_trg
AFTER INSERT OR UPDATE OR DELETE
ON public.customer_accounts
FOR EACH ROW
EXECUTE FUNCTION audit.capture_customer_account_change();
```

Once installed, DML operations on the table are recorded:

```sql
BEGIN;

SELECT set_config('app.actor_id', 'employee-1042', true);
SELECT set_config('app.request_id', 'req-7f2a', true);

INSERT INTO public.customer_accounts (
    account_id, account_status, credit_limit
)
VALUES (501, 'ACTIVE', 500000.00);

UPDATE public.customer_accounts
SET account_status = 'REVIEW'
WHERE account_id = 501;

COMMIT;
```

Check the log:

```sql
SELECT
    event_id, occurred_at, db_login, actor_claim, request_id,
    operation, record_key, old_values, new_values
FROM audit.row_change_log
WHERE record_key @> '{"account_id": 501}'::jsonb
ORDER BY event_id;
```

Expected output contains one `INSERT` event and one `UPDATE` event. The `UPDATE` holds old and new values of the two selected fields.

### 7.5. Important Limitations of Audit Triggers

The trigger above captures only row changes passing through the table it is attached to:

- Does not log `SELECT` queries.
- Does not log logins or failed logins.
- Does not log DDL such as `CREATE TABLE` or `ALTER ROLE` without a separate DDL audit mechanism.
- Does not log an `UPDATE` rejected before the trigger fires.
- Does not fully capture permission-denied access attempts.
- If a transaction rolls back, audit rows inserted by the trigger inside the same transaction also roll back.

The last point is crucial: triggers guarantee that committed business changes and their audit records commit atomically in one transaction. Yet they cannot preserve traces of failed attempts that rolled back. To log **failed or denied attempts**, use server logs, pgAudit, or the application layer.

## 8. Logging Queries and Events in PostgreSQL

PostgreSQL provides server logging parameters to record connection and statement info. Specific settings depend on version, admin rights, load, and data policy.

### 8.1. Connection and Context Logging

Example settings in `postgresql.conf`:

```ini
log_connections = on
log_disconnections = on
log_line_prefix = '%m [%p] user=%u db=%d app=%a client=%h '
```

Placeholders in `log_line_prefix` give each log line timestamp, process ID, user, database, application name, and client address when available.

These logs help identify connections and context. Consult the documentation of your running PostgreSQL version to see exactly which authentication events are logged and how authentication failures are recorded.

### 8.2. Statement Logging

PostgreSQL provides `log_statement` with levels such as:

- `none`: does not log statements via this mechanism.
- `ddl`: logs data-definition statements.
- `mod`: logs data-modifying statements and related commands.
- `all`: logs all statements.

Example:

```ini
log_statement = 'ddl'
```

This configuration helps track structural changes. If detailed `SELECT` or DML logging is needed, pick an appropriate policy, noting that `all` can produce massive log volumes and expose sensitive literals in SQL text.

`log_min_duration_statement` logs statements exceeding a duration threshold, mainly for performance analysis. It is not a complete audit policy because fast queries or queries below the threshold are omitted.

### 8.3. pgAudit

**pgAudit** is an extension providing SQL activity-class audit logging for PostgreSQL. It can log classes such as `READ`, `WRITE`, `DDL`, and `ROLE` depending on configuration.

High-level setup flow:

```ini
# postgresql.conf - configuration example
shared_preload_libraries = 'pgaudit'
```

After installing the matching package and configuring preload per version requirements, restart PostgreSQL if required. In the database to audit, a DBA installs the extension:

```sql
CREATE EXTENSION pgaudit;
```

Then configure audit classes, for example:

```ini
pgaudit.log = 'read, write, ddl, role'
```

Parameter names, classes, extension versions, and installation steps must be verified against the pgAudit documentation for your PostgreSQL version. Do not assume running `CREATE EXTENSION` alone enables all auditing.

### 8.4. Choose Audit Classes Intentionally

- `READ`: tracks read commands in configured scope.
- `WRITE`: tracks data-modification commands.
- `DDL`: tracks structure definitions and alterations.
- `ROLE`: tracks role- and privilege-related operations.

Logging `SELECT` on every table can be very expensive. Typically prioritize sensitive data, elevated privileges, export operations, and high-risk query classes.

### 8.5. Be Careful with Statement Text and Parameters

SQL text or parameters can contain:

- Emails, phone numbers, or personal data.
- Tokens, access codes, or application secrets.
- Account values, monetary amounts, or sensitive fields.
- User-entered content.

Before enabling detailed logging, define masking policies, log read permissions, retention, and storage locations. Do not log every parameter blindly just for extra context without assessing secret exposure risks.

## 9. Audit Scope: SELECT, DML, DDL, and Privileges

Each activity type needs an appropriate mechanism:

| Activity | Possible Mechanisms | Points to Note |
|---|---|---|
| `INSERT`/`UPDATE`/`DELETE` on sensitive rows | Triggers or application-layer auditing | Triggers can capture chosen old/new fields; rollback rolls back the audit row |
| `SELECT` on sensitive data | pgAudit/server statement log or business access log | SQL logs do not necessarily reveal every row a user actually viewed |
| `CREATE`/`ALTER`/`DROP` | pgAudit or server DDL log | Must log both the actor and the modified object |
| `GRANT`/`REVOKE`/`SET ROLE` | pgAudit or appropriate server log | Privileges may be modified to widen access |
| Failed logins | Auth/connection logs and identity systems | Table triggers cannot capture this event |
| Exports/reports/downloads | Application audit events and query logs | Log row counts, scope, request, and outcome if needed |
| Access denials | Server logs and application security events | Not every privilege error fires a row-level trigger |

### 9.1. SQL Logs Do Not Always Prove Which Rows a User Read

A `SELECT` query might return 0 rows or millions of rows. Logging the SQL confirms the query was sent/executed per logging mechanics, yet does not automatically store the exact list of rows the user received.

If audit requirements demand knowing which reports a user downloaded or which profiles they viewed, you may need:

- Business-layer audit events for view/download actions.
- Recording object IDs or returned data scopes when appropriate.
- Recording result counts or export IDs.
- Linking to request IDs and authenticated identities.
- Limiting log detail so you do not create a duplicate copy of sensitive data.

### 9.2. Access via Views or Stored Procedures

If the application accesses data only through views or authorized functions, auditing must understand which underlying objects were actually touched. For instance, a stored procedure might read several internal tables; logging only the outer procedure name may be insufficient for investigation.

Design logs to connect business actions to critical data objects while avoiding unnecessary full-query logging.

## 10. Protecting Audit Log Integrity

An audit log is valuable only if events can be trusted not to have been tampered with or deleted without authorization.

### 10.1. Separate Write, Read, and Administrative Privileges

Separate roles:

- `audit_owner`: non-login role owning the audit schema/tables/functions.
- Application: writes business tables via granted privileges, with no `UPDATE`/`DELETE` on audit tables.
- `audit_reader`: reads logs within assigned scope.
- `security_auditor`: reviews and exports reports.
- DBA: administers the database, though should not use privileged accounts for routine daily work.

Example restricted read grant:

```sql
CREATE ROLE audit_reader NOLOGIN;

GRANT USAGE ON SCHEMA audit TO audit_reader;
GRANT SELECT ON audit.row_change_log TO audit_reader;

REVOKE INSERT, UPDATE, DELETE
ON audit.row_change_log
FROM PUBLIC;
```

Effective privileges must be checked including inherited rights via role membership. Never inspect a single `GRANT` statement in isolation and conclude the application cannot modify logs.

### 10.2. Audit Tables in the Same Database Cannot Defend Against All Administrators

Triggers and SQL privileges stop ordinary application accounts from altering logs. Yet a superuser or highly privileged administrator can:

- Alter or drop triggers.
- Modify audit functions.
- Edit or delete log tables.
- Change logging parameters.
- Disable audit mechanisms if holding OS/system privileges.

Therefore, if tamper-evident proof against database administrators is required, ship log copies to an **independent system** that source DBAs cannot arbitrarily modify.

### 10.3. Shipping Logs to an Independent Store

```mermaid
flowchart LR
    A["Application / PostgreSQL"] --> B["Log collector"]
    B --> C["Normalize and attach correlation ID"]
    C --> D["Centralized log store / SIEM"]
    D --> E["Alerting and investigation"]
    D --> F["Immutable retention per policy"]
```

Measures to consider:

- Stream logs in near real-time to a separate server or service.
- Use a dedicated log-writer account with append-only permissions if supported.
- Use immutable/WORM storage or retention locks.
- Verify checksums/signatures or tamper-detection mechanisms.
- Restrict permissions to delete, alter, or change retention policies.
- Back up logs independently and test recoverability.

Hash chains or digital signatures can help detect tampering, yet are only trustworthy if signing keys, checkpoints, and operational workflows are protected independently.

## 11. Protecting Privacy and Data Inside Logs

Audit logs can contain personal information, financial records, or sensitive operational details. Therefore, **logs must also follow data security principles**.

### 11.1. Data Minimization

Log only fields necessary for audit goals. For example:

- Log internal account IDs instead of copying names, addresses, and ID numbers.
- Log `changed_fields` instead of the entire row JSON.
- Mask emails or phone numbers if only data-group identification is needed.
- Never log passwords, access tokens, private keys, session secrets, or authentication credentials.
- Avoid storing query text containing secrets when safer metadata suffices.

### 11.2. Log Access Permissions

Not every employee needs to view logs. Anyone permitted to read audit logs can see employee activity and customer data. Therefore:

- Grant access strictly by role and duty.
- Audit read/export actions on audit logs themselves.
- Restrict exporting and sharing log files.
- Protect copies, reports, and downloads.
- Encrypt in transit and at rest per platform capabilities.

### 11.3. Retention and Deletion Policy

Retention depends on purpose, risk, contractual requirements, and applicable regulations. Define:

- Which event types need longer retention.
- Minimum/maximum retention periods.
- Handling legal holds or active investigations.
- Secure deletion workflows upon expiration.
- Cold archival and retrievability testing.
- How to fulfill personal-data deletion requests without destroying legally required evidence.

Do not assume "longer is always better." Retaining logs too long increases breach risk, cost, and the scope of data requiring protection.

## 12. Monitoring, Alerting, and Anomaly Detection

Logs create value only when people or systems review them. Signals to feed into alert rules include:

| Signal | Alert Example | Review Action |
|---|---|---|
| Spike in failed logins | Multiple failures from one source or across many accounts | Check for brute force or credential stuffing |
| Unusual off-hours access | Sensitive account accessing at odd hours | Verify on-call schedule and work ticket |
| Bulk reads | Large `SELECT`/export on sensitive tables | Verify purpose, scope, and approval |
| Privilege changes | Elevated `GRANT` or admin role assignment | Check change ticket and approver |
| Mass deletions | Unusual `DELETE`/`TRUNCATE` | Check batch jobs, backups, and change plan |
| Audit disabled or reconfigured | Changes to log parameters, triggers, extensions | High-priority alert |
| Actor-service mismatch | `actor_claim` outside the application's expected scope | Check context or potential spoofing |
| Audit pipeline silent | No logs received from database for an abnormal window | Check collector, network, and disk capacity |

### 12.1. An Alert Is Not Proof of a Violation

Unusual activity may be legitimate administration, a scheduled job, or an approved investigation. Alerts need context such as change tickets, maintenance windows, approval IDs, and service owners.

### 12.2. Detecting Missing Logs

Monitor for the absence of logs too:

- Database stopped emitting logs.
- Collector lost connection.
- Disk full preventing log writes.
- Trigger disabled or function altered.
- Clock skew.
- Pipeline lag or dropped events.
- Retention job deleting logs prematurely.

No logs does not mean no activity. The health of the audit pipeline itself must be monitored.

## 13. Investigating a Data Access Event

When suspicious access is detected, follow these steps:

1. **Identify the event:** request ID, event ID, account, timestamp, and data object.
2. **Verify identity:** cross-reference DB login with the identity provider and application actor claims.
3. **Reconstruct the timeline:** correlate application logs, database logs, pgAudit, trigger audits, and external service logs.
4. **Determine scope:** tables, records, counts, read/modify/delete/export actions, and related systems.
5. **Check privileges:** role memberships, `GRANT`/`REVOKE`, `SET ROLE`, and effective privileges at the event time.
6. **Verify log integrity:** check collectors, checksums/signatures, timestamps, and signs of missing logs.
7. **Assess impact:** determine what data may have been viewed, altered, or exfiltrated.
8. **Preserve evidence:** restrict access, store copies per procedure, and maintain chain of custody if needed.
9. **Remediate:** revoke privileges/tokens, block sessions or accounts, restore data per approved procedure.
10. **Lessons learned:** update policies, alerts, privileges, and tests.

Never edit audit logs directly during an investigation. To add notes or record findings, create a separate investigation event with actor, timestamp, and rationale.

## 14. Limitations and Risks in Audit Design

### 14.1. SQL Logs Do Not Automatically Identify the End User

If all users share a single DB role, database logs only prove that role executed the statement. Correlate with application identity logs and request IDs; never infer an employee's name from IP or `application_name`.

### 14.2. Triggers Cannot Capture Read Access

Table triggers record DML. Auditing `SELECT` requires statement auditing or appropriate business access events. For sensitive tables, explicitly decide whether you must know **who read data** or only **who modified data**.

### 14.3. In-Transaction Audit Triggers Can Roll Back

If a data-modifying transaction rolls back, trigger audit rows in the same transaction roll back too. This is right for avoiding false records of uncommitted changes, yet it leaves failed attempts unrecorded. Use out-of-transaction logs for failed attempts and denied access.

### 14.4. Administrators Can Alter Audit Mechanisms

Audit tables and triggers in the same database cannot stop a superuser. To increase assurance, ship copies to an independent store and monitor configuration/trigger changes.

### 14.5. Logs Can Be Spoofed or Lose Correlation

Actor claims can be spoofed if an application role can set them itself. Request IDs can be improperly reused. Clocks can drift. Therefore, combine multiple evidence sources, identity logs, unique correlation IDs, access controls, and clock synchronization.

### 14.6. Excessive Logging Reduces Detection Effectiveness

Logging every `SELECT` and all parameters without classification drives up storage and review costs, burying important events. Define audit goals, detail levels, and retention before enabling broad logging.

## 15. Database System Audit Design Checklist

- [ ] Identify high-risk tables, data types, and actions.
- [ ] Define events to log: logins, reads, writes, DDL, privileges, exports, and access denials.
- [ ] Distinguish DB login from end-user identity.
- [ ] Attach request IDs/correlation IDs and UTC timestamps.
- [ ] Record actor claims with clear provenance and do not treat custom settings as independent auth proof.
- [ ] Choose the right mechanisms: application logs, server logs, pgAudit, triggers, or business events.
- [ ] Verify triggers log old/new values within scope and do not store secrets.
- [ ] Record failed attempts via mechanisms that do not roll back with business transactions.
- [ ] Separate log ownership, write, read, and admin privileges.
- [ ] Ship log copies to an independent system if protection against source-DBA tampering is needed.
- [ ] Encrypt, restrict access, and audit reading/exporting of logs.
- [ ] Establish retention, backups, immutable storage, and deletion workflows.
- [ ] Alert when log delivery stops, lags, or audit configuration changes.
- [ ] Test end-to-end investigation from request to database and external services.

## 16. Self-Check Exercises

### Exercise 1. Distinguishing Access Logs and Audit Trails

A log file records only "connection opened" and "connection closed."

**Question:** Is it sufficient to answer which employee changed which field in a customer profile?

**Answer:** No. It provides connection info, yet records no target object, DML action, or changed values. Statement/row auditing or appropriate business events are needed.

### Exercise 2. Shared DB Account

A web application has 500 employees, yet every request connects using role `app_service`.

**Question:** Can database logs alone identify which specific employee ran an `UPDATE`?

**Answer:** No. The database sees login `app_service`. You must correlate with application-authenticated identity via actor context and request IDs, recognizing that actor claims can be spoofed without trusted enforcement.

### Exercise 3. session_user and current_user

A PostgreSQL function runs with `SECURITY DEFINER`.

**Question:** To record the original database login, which field should be used?

**Answer:** `session_user` is the initial login. `current_user` inside a `SECURITY DEFINER` function is normally the function owner, so it should not be logged as the original client identity.

### Exercise 4. Triggers and Rollback

A transaction updates an account, a trigger writes an audit row, and then the application issues `ROLLBACK`.

**Question:** Does the trigger-created audit row remain?

**Answer:** No. The trigger runs in the same transaction, so the audit row rolls back too. Server logs or out-of-transaction mechanisms are needed to record failed attempts.

### Exercise 5. Auditing SELECT

An organization needs to know who queried sensitive profile data.

**Question:** Is attaching an `AFTER UPDATE` trigger to the table enough?

**Answer:** No. DML triggers do not record `SELECT`. pgAudit/server statement logging and/or business access events are needed.

### Exercise 6. Is WAL an Audit Trail?

A DBA proposes using WAL as the sole source to track which employee read data.

**Answer:** Unsuitable. WAL serves recovery and replication, not a comprehensive audit trail of identity and read behavior.

### Exercise 7. Protecting Audit Logs

An application role holds `SELECT`, `INSERT`, `UPDATE`, and `DELETE` on the audit table.

**Question:** What is the main risk?

**Answer:** The application can alter or erase trails, undermining integrity and investigations. Separate the audit-owning role, allow application writes only via controlled mechanisms, and restrict read/delete privileges.

### Exercise 8. Actor Claim

An application runs `set_config('app.actor_id', 'employee-1042', true)` before an `UPDATE`.

**Question:** Can this value be treated as independent proof that `employee-1042` logged in?

**Answer:** No. It is an application-passed value; any role allowed to run SQL can set custom settings itself. Correlate with trusted identity logs and protect the actor-context channel.

### Exercise 9. Logging All SQL

A DBA enables `log_statement = 'all'` on a system whose queries contain tokens and personal info.

**Question:** What risks must be assessed?

**Answer:** Logs may contain secrets or personal data, high volume, storage costs, and log-read access becomes a risk. Apply data minimization, masking, targeted audit classes, and restricted access.

### Exercise 10. Auditing DDL and Privilege Changes

An administrator runs `GRANT` to give read access to a sensitive table.

**Question:** Can a row-level trigger on the data table capture the `GRANT` action?

**Answer:** No. That is a privilege/DDL operation requiring statement auditing or appropriate server auditing, correlating the actor, granted role, and object.

### Exercise 11. Missing Logs

A SIEM system receives no logs from a database for 30 minutes, yet no SQL error alerts appear.

**Question:** Can you conclude no access took place?

**Answer:** No. The pipeline may be broken, logs dropped, or config altered. Monitor heartbeats, collectors, disk space, audit config, and reconcile sources.

### Exercise 12. Multiple Choice

Which statement is most accurate?

A. Audit tables in the same database cannot be modified by a superuser.

B. An `AFTER UPDATE` trigger captures all `SELECT`s and failed logins.

C. WAL is a complete audit source for all data reads.

D. Trustworthy auditing requires actor identification, logging relevant events, protecting logs, access control, and monitoring for missing logs.

**Answer:** **D**. A ignores superuser privileges; B confuses trigger scope; C confuses WAL with an audit trail.

## 17. Summary

Access logging and audit trails let an organization know **who did what, to which data, when, from where, and with what outcome**. They form the foundation for investigating incidents, detecting abuse, tracking privileged actions, and establishing data accountability.

Remember these principles:

1. **Accountability starts with accurate identity.** DB logins, service accounts, and end users may be three distinct actors; link them explicitly.
2. **Choose mechanisms by event type.** Triggers record row changes; pgAudit/server logs cover statements, reads, DDL, and privileges; application logs capture business context.
3. **Know each source's limits.** In-transaction triggers roll back; SQL logs do not always show exact rows viewed; WAL is not an audit trail.
4. **Protect logs like sensitive data.** Separate privileges, minimize logged data, encrypt, restrict access, and enforce retention.
5. **Increase tamper resistance.** Ship copies to an independent system, use immutable storage, and monitor audit-configuration changes.
6. **Monitor for missing logs too.** Collectors stopping, delayed logs, or disabled triggers can all signal risk.
7. **Investigate using correlated sources.** Request IDs, actor identities, DB logins, event IDs, and provider references reconstruct the chain of actions.

A well-audited system does not merely generate high log volume. It creates **contextual, trustworthy, protected, and retrievable evidence when needed**, while respecting privacy and limiting collected data.
