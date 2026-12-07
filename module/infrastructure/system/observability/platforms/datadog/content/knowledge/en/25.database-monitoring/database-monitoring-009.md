# Obfuscating SQL statements, parameters, and scoping query data

Operations teams need to know which query creates load, which service calls it, and how execution time changes. Most of those questions can be answered using SQL structure and performance metrics without retaining raw customer values. Good collection design starts with the question to solve and collects just enough data to answer it.

This lesson guides controlling SQL data in Datadog Database Monitoring (DBM) while checking related paths such as APM and logs. Configuration examples focus on PostgreSQL; all SQL examples and markers use synthetic data. The desired outcome is a clear collection scope with evidence of what is masked and what remains retained.

## 1. Write a data contract before changing configuration

Suppose `orders-api` has many slow requests. You want to find the query group consuming most database time and inspect whether a single execution shows anomalies. An initial contract might read:

```text
Purpose: find load-generating SQL groups and investigate waits/latency.
Source: one pre-identified lab PostgreSQL instance.
Keep: obfuscated query structure, counters, duration, waits, and stable service name.
Do not collect: raw statements with literal values; do not log user inputs.
Optional context: APM correlation from supported tracers.
Verify separately: SQL comments, object names, logs, and error details.
```

"Do not collect raw statements" differs from "no SQL text." Obfuscated SQL still reveals operation type, tables, columns, or join structure. If even that structure is outside permitted outbound scope, restrict the collection source or feature accordingly.

Never define policy as merely "mask everything." Specify each layer explicitly:

| Data layer | Example | Decision needed |
|---|---|---|
| Values inside queries | Numeric IDs, search strings, JSON payloads | Should actual values ever be kept? |
| SQL structure | `SELECT`, joins, predicates, placeholders | How much detail is needed to investigate? |
| Object names | Database, schema, table, column, alias | Could names hold sensitive info? |
| App metadata | Service, environment, SQL comments | Which fields actually need propagation? |
| Execution telemetry | Duration, waits, plans, errors | Which collector produces and holds it? |
| Business results | Rows returned from app tables | Is any custom collector turning rows into telemetry? |

This decision also bounds costs: avoid enabling thousands of relation metrics or per-customer tags when the operational question only needs a query group's trend.

## 2. Trace each data path independently

A single SQL execution can leave traces in multiple places:

```mermaid
flowchart LR
    A[Application and driver] --> D[(Database)]
    A --> T[APM spans and errors]
    A --> L[Application logs]
    D --> S[Statistics and query activity]
    D --> G[Database logs]
    S --> B[DBM Agent]
    B --> DD[Datadog]
    T --> DD
    L --> DD
    G --> DD
```

DBM reads database statistics and activity. APM observes the application side. Logs follow separate logging policies and shipping pipelines. Custom queries can turn SQL outputs into metric values or tags. Each path must be evaluated where it originates and where it is processed.

| Path to check | Data that can hold SQL or values | Where adjustments usually happen |
|---|---|---|
| Query metrics | Normalized statements and metadata | Database integration |
| Query activity, samples | Statements, session context, event attributes | Database integration |
| Explain plans | Expressions, identifiers, related statements | Engine and plan collector |
| Database spans | Resources, tags, error details | APM SDK/Agent |
| Application logs | SQL printed by ORM, logger, or app code | Application and log collector |
| Database logs | Statements, bind values, errors per server config | DBA/cloud logs and collector |
| Custom metrics | Query values and columns turned into tags | Custom query definitions |

A log processing rule does not alter data inside DBM query events. DBM obfuscation settings do not scrub what an ORM prints to stdout either. When discovering an unmasked marker, identify the exact path before making changes.

Never stop checking at a single screen. A statement may be obfuscated in Query Metrics while raw text appears in another intentionally enabled feature. An obfuscated APM resource does not prove custom span tags are free of user inputs either.

## 3. Understand obfuscation, normalization, and binding precisely

### Obfuscation removes values from observability output

Illustrative example:

```sql
SELECT state FROM lab_orders
WHERE account_id = 73129 AND note = 'LAB_VALUE_A17';
```

May be represented in the shape:

```sql
SELECT state FROM lab_orders
WHERE account_id = ? AND note = ?;
```

Placeholders here illustrate intent; exact formatting depends on the engine and normalizer. By default, DBM processes SQL text and plans in the Agent before sending, while offering a separate option to capture actual values on supported integrations. [Query parameter capture](https://docs.datadoghq.com/database_monitoring/guide/parameterized_queries/).

### Normalization enables grouping queries

Two queries with different literal values collapse into one group to compare execution counts and durations. `query_signature` identifies the normalized shape; it is not an ID for a single execution or a single user.

If normalization rules change, review query groups, monitors, or saved filters relying on SQL text. A shape shift does not mean the underlying workload changed.

### Parameter binding ensures safe driver execution

Psycopg example:

```python
cursor.execute(
    "SELECT state FROM lab_orders WHERE account_id = %s",
    (73129,),
)
```

Values are passed separately to the driver API instead of concatenating via f-strings or string operators. The driver still sends necessary data to the database for execution. Binding is not an obfuscation mechanism across all logs and telemetry. [Psycopg parameter binding](https://www.psycopg.org/docs/usage.html#passing-parameters-to-sql-queries).

Distinguish three phenomena: the driver used binding, a database view shows only prepared-statement placeholders, or the Agent received literals and obfuscated them. Merely seeing placeholders in the UI does not prove which of the three happened.

## 4. Object names and comments are separate data

Analyze this synthetic SQL:

```sql
/*workload='orders_lab',phase='baseline'*/
SELECT note AS lab_note
FROM lab_customer_73129
WHERE account_id = 84261;
```

`84261` is a numeric literal; `lab_customer_73129` is an identifier containing digits. Column names and aliases are identifiers as well. The comment is separate from filter predicates.

DBM does not mask database/schema/table/column names the same way it masks bind parameters. Query comments may be collected without undergoing the same literal-masking step; database logs can also record full statements. [DBM sensitive information](https://docs.datadoghq.com/database_monitoring/data_collected/#sensitive-information).

Therefore, per-email table names or token-bearing comments must be addressed in application design. Turning literals into placeholders does not protect those fields. Stable type-based names are easier to operate and keep query shapes bounded.

Do not treat a query hash as anonymizing everything. Hashes identify or group records per tool design; other event fields may still hold SQL or metadata. Inspect the entire record rather than one hash field.

## 5. An intentional PostgreSQL configuration

The example below configures a DBM instance with raw statement capture disabled via the corresponding option. It still preserves obfuscated data for investigation and retains comments to support APM correlation when used appropriately.

```yaml
init_config:
instances:
  - host: "<DATABASE_INSTANCE_HOST>"
    port: 5432
    dbname: postgres
    username: datadog
    password: "ENC[lab_database_monitor_password]"
    dbm: true
    collect_raw_query_statement:
      enabled: false
    obfuscator_options:
      obfuscation_mode: obfuscate_and_normalize
      collect_metadata: true
      collect_comments: true
    tags:
      - env:lab
      - service:orders-db
```

This illustrates data policy only and omits full TLS, SQL privilege, extension, or secret-backend settings. Consult guidance matching your engine/check version. `ENC[...]` works only once the Agent has the corresponding secret backend configured.

Options under `obfuscator_options` control SQL processing. For instance, `replace_digits` targets digits inside identifiers and `collect_comments` governs comment metadata; they are not comprehensive classifiers of all sensitive data. Postgres's sample config also notes comment collection is needed for correlating DBM samples with APM traces. [Postgres integration configuration](https://github.com/DataDog/integrations-core/blob/master/postgres/datadog_checks/postgres/data/conf.yaml.example).

If policy forbids collecting comment metadata, test disabling it in your exact version and accept losing comment-based correlation. Re-verify both statement text and metadata after changing; never interpret a metadata toggle as guaranteeing comments are stripped from every SQL path.

## 6. Raw query capture and viewing rights are two distinct decisions

When enabling actual value capture, statements or plans with values may be ingested alongside other observability data. Before considering this, document:

1. Which performance question cannot be answered with obfuscated queries?
2. Which engines, drivers, execution paths, and versions support the needed capture?
3. What is the instance/workload scope and collection duration?
4. Who needs to view the data, and under which role?
5. Afterward, what settings must revert and where does retained data live?

For example, parameter skew can affect plan choice. You can test locally using synthetic data with a representative distribution before considering raw capture on live workloads. If concrete values are unnecessary, leave raw capture off.

In PostgreSQL and SQL Server, `collect_raw_query_statement.enabled` carries integration-specific semantics. SQL Server also uses Extended Events sources; never turn them on across all sessions just to hunt one parameter. Collecting completions/errors requires matching engine and collector settings. [SQL Server Extended Events collection](https://docs.datadoghq.com/database_monitoring/guide/sql_extended_events/).

### Read-only roles might still expose actual values

In Datadog, permission to view parameterized queries is `dbm_parameterized_queries_read`, separate from general DBM viewing access. Inspect effective roles rather than assuming from a role named "Read Only." [Datadog DBM permissions](https://docs.datadoghq.com/account_management/rbac/permissions/#database-monitoring).

Someone unable to see raw values might simply lack viewing permission rather than the Agent not collecting them. Conversely, granting viewing permission will not materialize data the collector never sent. Collection verification and display-permission verification require separate evidence.

If a user only needs latency, query groups, or waits, do not grant raw-query read permissions for UI convenience. Assign access by responsibility and verify with a test account representing the target user group.

## 7. Query data limits span multiple axes

Content obfuscation is one axis; source count and volume are others.

| Limiting axis | Example decision | Impact to watch |
|---|---|---|
| Source | Which instances/databases are in scope? | Accidental collection of wrong env or tenant? |
| Data type | Query metrics, activity, explain plans, schemas | Still enough evidence for operational questions? |
| Metadata | Comments, identifiers, service context | Lost correlation or grouping capability? |
| Event volume | Intervals, sampling, row limits | Do outliers or rare queries still surface? |
| Length | Max SQL length retained by source | Does truncation lose key query structure? |
| Access/retention | Viewer roles and data lifecycle | Aligned with authorized usage? |

Never use UI search filters as a collection control. Putting `env:lab` in a search bar only filters what you view; it does not stop another collector from ingesting production.

If opting to keep only query metrics, verify disabling activity and plan collection separately per integration. In the Postgres check, `query_samples` relates to explain plans while `query_activity` relates to in-flight samples. Turning off one does not turn off the other. Maintain an explicit list of active features instead of guessing from the generic word "samples."

With multiple logical databases, inspect per-collector filters. `dbname` is the connection database, not an automatic fence hiding the rest of the server's workload. Autodiscovery, schema collection, and statistics each have their own scope. SQL permissions, collection filters, and UI filters are three separate layers.

### Sampling and top queries are not masking policies

Query Metrics focus on top normalized query groups by workload; Query Samples are selective snapshots. A sampled event can still carry out-of-scope fields if content-processing config is wrong. An absent marker may simply mean that event was never sampled. [DBM data collection and sampling](https://docs.datadoghq.com/database_monitoring/data_collected/#which-queries-are-tracked).

Use sampling to manage volume and observation probability, not as a substitute for content controls. When assessing rare-error visibility, document the blind spots introduced by sampling.

### SQL truncation does not replace obfuscation

In PostgreSQL, `track_activity_query_size` limits SQL text retained in activity views; unitless numbers are interpreted in bytes and applied at server startup. Raising it requires evaluating memory and rollout steps. [PostgreSQL runtime statistics](https://www.postgresql.org/docs/18/runtime-config-statistics.html).

A secret near the start of a query remains intact even if the tail is truncated. Conversely, cutting off a `WHERE` clause can make queries hard to classify. Pick a length sufficient for observability goals, then verify obfuscation on what the source retains; never use truncated SQL as proof data is safe.

## 8. Keep APM correlation without putting business data into comments

APM–DBM correlation can pass tracer metadata via SQL comments or engine-appropriate mechanisms. These fields link services or executions and never need business payloads. Propagation methods and supported modes depend on runtime/driver. [Correlate DBM and traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Use stable identities like `orders-api` and `lab`, never a user's email as a service name. Do not inject `password`, `customer_name`, or full request JSON into comments for searchability.

For custom comments, stick to bounded value sets such as job type `batch_reconcile`. Distinguish an approved workload tag from a unique per-request ID. Injecting a tag does not mean the system authenticated its origin.

If policy requires disabling comment collection, re-check sample–trace links and document the accepted limit. If correlation is mandatory, fix whatever emits improper comments instead of re-enabling all comments unverified.

APM also carries resource names, error details, and custom tags. APM Agent obfuscation rules apply specifically to SQL resources; they will not automatically mask an arbitrary custom tag populated with raw queries by code. [APM data security](https://docs.datadoghq.com/tracing/configure_data_security/).

## 9. Logs require their own policy at source and collector

First decide whether application or database logs even need statements or parameters. For routine operational logging, logging a stable operation name, outcome, duration, and error code—then pivoting via trace ID—often suffices.

Example lab log needing no query values:

```json
{
  "stage": "database_operation_completed",
  "operation": "lookup_order",
  "outcome": "success",
  "duration_ms": 18
}
```

Avoid printing DSNs, rendered queries, cursor debug output, or uninspected exceptions containing inputs. Properly bound SQL can still be logged alongside parameters by an ORM when debug logging is turned on.

If a scrubbing layer is needed at the Agent log collector, `mask_sequences` can target a known pattern. The example below tests one synthetic marker, not a universal SQL scrubber:

```yaml
logs:
  - type: file
    path: "<LAB_LOG_FILE>"
    service: sql-privacy-lab
    source: postgresql
    log_processing_rules:
      - type: mask_sequences
        name: mask_lab_marker
        pattern: 'LAB_LOG_SECRET_[A-Z0-9]+'
        replace_placeholder: '[LAB_REDACTED]'
```

This rule replaces matching strings in logs collected from that source. It uses Agent-supported regex syntax, and escaping must match the YAML, JSON label, or annotation format used. [Agent log scrubbing](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#scrub-sensitive-data-from-your-logs).

It does not rewrite existing log files on the database host, affect collectors taking another path, or modify DBM events. With multiple processing rules, verify ordering and actual effect. Hastily written regexes aiming at arbitrary SQL can miss escaped quotes, multiline queries, JSON, or scrub away critical error codes.

A sound control tests both redaction and retention: `LAB_LOG_SECRET_A17` must vanish while `stage=probe_completed` remains intact to prove the collector did not simply drop the log line.

## 10. Lab: verify with synthetic markers

Prepare a lab PostgreSQL instance with DBM running. If APM or database logs are in test scope, each must also have a positive control proving its pipeline is alive. Do not enable raw capture just to test default obfuscation.

Place three distinct markers:

| Synthetic marker | Location | Verification question |
|---|---|---|
| `LAB_LITERAL_A17` | Value inside SQL expression | Is the value stripped from obfuscated views? |
| `LAB_COMMENT_B17` | Deliberately injected lab SQL comment | Where do comments or propagated metadata remain visible? |
| `lab_identifier_c17` | Column alias | Is the identifier treated like a literal? |

All three are harmless strings for the exercise. Never swap in real secrets or customer data to "test for real."

### Create a bounded workload

This example uses Psycopg 2 with the DSN injected via the lab's secret mechanism. The query adds only a short sleep and synthetic value without creating or modifying tables.

```python
# lab_sql_data.py
import json
import os
import time

import psycopg2

SQL = """
/*workload='LAB_COMMENT_B17'*/
SELECT pg_sleep(%s), %s::text AS lab_identifier_c17
"""


def main():
    conn = psycopg2.connect(
        os.environ["LAB_PG_DSN"],
        application_name="sql-data-lab",
        connect_timeout=5,
        options="-c statement_timeout=2000",
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cursor:
            for attempt in range(30):
                cursor.execute(SQL, (0.6, "LAB_LITERAL_A17"))
                cursor.fetchone()
                print(json.dumps({
                    "stage": "lab_query_completed",
                    "attempt": attempt,
                }))
                time.sleep(0.2)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

Package dependencies per your lab environment, supply `LAB_PG_DSN` without committing it to source control, and run your entry point. If testing APM too, run through supported instrumentation such as `ddtrace-run python lab_sql_data.py` with a matching SDK.

Do not print `SQL`, DSN, query output, or raw exception parameters to logs. Completion markers only act as an application-side positive control; DBM still needs separate evidence of collected events.

The sleep gives activity sampling a chance to observe the query, yet a single loop does not guarantee every run yields a sample. Run only in the lab, keep iterations finite, and confirm the collector before adding another small batch.

### Confirm the source before searching for markers

Record runtime timestamps, instance, logical database, workload user, application name, and Agent/check version. In Query Samples, locate an event from the exact source and timestamp using available fields. Only then inspect the event's text and metadata.

If the database view or wire protocol exposes only placeholders from the start, record the test limitation: you have not yet proven the Agent received and obfuscated a literal. To verify a specific obfuscation layer, you must know that layer's input in the lab actually held the test value rather than guessing from the final UI.

### Verify against the data-path matrix

| Where to check | Expected result per sample contract | Evidence to retain |
|---|---|---|
| Query Metrics | Matching query structure, literal not split into separate groups | Query signature/shape and scope |
| DBM sample/activity | Obfuscated representation omits literal marker | Sample with right source, time, and checked fields |
| Raw view if present | No new raw statements since capture is disabled | Effective config and viewing-permission check |
| Comments/propagated tags | Only permitted metadata appears | Exact field holding comment marker or post-limit outcome |
| APM database span | Resource fits policy; inspect tags/errors too | Trace/span and inspected fields |
| Logs | No unintended SQL/parameters | Completion log marker and checked log source |

The alias may remain visible under identifier-retention policy. That is not a literal-masking bug; it demonstrates why object names must be classified separately. Any remaining comment marker must also be judged against your chosen metadata policy rather than automatically called a leak or assumed harmless.

Do not treat query rows printed to the console as proof DBM collected row data. Separate application output, observed SQL statements, and what custom collectors actually transmit.

## 11. Prove absence of data rigorously

"Searching did not find the marker" is an observation needing explanation, not a complete conclusion. First rule out:

- The event was never sampled or has not reached the backend yet.
- You filtered the wrong instance, database, environment, or time range.
- Query text was truncated before the marker's position.
- The viewing account lacks permission to read that data type.
- The marker sits in a field not searched by your query syntax.
- The driver or database source never exposed the literal to the collector.

Use a positive control on the exact same path: confirm a lab workload event exists and inspect the fields permitted to appear. Then check the position where the marker should have been masked. If no sample exists, report "insufficient sample evidence" rather than "successfully masked."

A sufficiently specific conclusion looks like:

```text
During test batch T, sample S on instance I is present.
Obfuscated statement does not contain LAB_LITERAL_A17.
Alias lab_identifier_c17 remains visible per identifier configuration.
Workload comment is retained only within chosen metadata scope.
Database logs unverified because log collection pipeline is disabled in lab.
```

This conclusion holds only for the tested path, versions, and configuration. When upgrading the Agent/check, swapping drivers, enabling Extended Events, or adding collectors, re-run the corresponding probes.

### Compare before and after without enabling real data

If testing a comments policy, change one lab setting, apply/restart per deployment process, and run the workload in a fresh time window. Compare fresh data rather than reusing pre-change samples as proof of post-change policy.

If raw capture must be demonstrated, use a dedicated lab instance and harmless markers. Document which setting was enabled temporarily, its support limits, and the reversion steps. Never degrade database/driver execution modes just to force the UI to display raw values.

## 12. Limit data while preserving diagnostic power

Even with literals obfuscated, you can still investigate using:

- Query signatures and SQL structure.
- Execution counts, total time, latency, and waits.
- Scoped instance, database, and workload user.
- Supported service/version and trace context.
- Bounded job types or outcome tags.

For parameter skew, you can emit meaningful coarse buckets like batch size tier or processing path inside application telemetry. Add dimensions only when needed for operational questions; never swap in individual user IDs as replacement tags.

A query signature identifies a normalized query, not one run. Sample counts do not equal total SQL executions. Use Query Metrics for trends with proper source scoping; when filtering a query group, prefer signature over long or truncated SQL text. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Reduce volume purposefully: pick target instances, scope relations/schemas appropriately, and evaluate extra collectors before enabling. Monitor connections, collection times, and volume after changes. Never infer workload vanished from sampling gaps.

## 13. When out-of-scope data is discovered

First identify the affected field, source, and time window. Never paste raw values into tickets, screenshots, or reports to describe the incident; refer to data class and a representative placeholder.

Depending on the path, remediation may mean stopping raw parameter logging in the app, disabling raw capture on the instance, fixing log scrubbers, dropping input-bearing custom tags, or stopping unauthorized collectors. Apply control as close to origin as possible and re-check remaining paths.

After changing config, run a synthetic probe to verify new data complies. Updating config does not erase already-ingested data or existing exports; handle historical data through your organization's data procedures. If exposed values are real credentials, follow credential lifecycle rotation for the confirmed exposure scope rather than only masking display.

Preserve diagnostic capability while fixing leaks. For instance, dropping a parameters field while keeping error codes, duration, and trace IDs is far more useful than disabling all logging with no replacement. If disabling a collector leaves a blind spot, clearly document the gap so on-call teams do not mistake silence for zero errors.

## 14. Hand off the SQL collection policy

A handoff must explain how data is collected rather than pasting a lone YAML block:

```text
Operational purpose:
Engine / hosting / version:
Agent / database check / SDK / driver:
Instances and logical databases in scope:
Enabled query metrics / activity / plans / schemas:
Raw capture: status and configuration location:
Obfuscation/normalization: effective configuration:
Comments and identifiers: what is kept vs. restricted:
APM and logs: owner configuring each path:
Parameterized query viewing permissions:
Positive controls passed:
Markers to mask and per-path results:
Unverified paths:
Impact on correlation or diagnostics:
Temporary changes reverted:
Owner and conditions requiring re-verification:
```

Wrap up the lab by stopping the workload, reverting temporary options, and keeping only synthetic evidence. You meet the objective when you can explain what data is masked where, what remains retained for investigation, and what evidence proves that scope. A placeholder on screen is then one link in a verification chain rather than the sole basis for a conclusion.
