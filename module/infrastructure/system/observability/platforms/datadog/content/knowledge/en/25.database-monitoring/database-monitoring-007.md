# Correlating APM with SQL queries in DBM

When an API slows down, APM pinpoints which database call consumed the time. Database Monitoring shows workload, state, and query behavior from the database side. Linking both sides lets you move from user impact to database evidence, then back to the exact calling service and execution path.

In this lesson, you will configure and verify correlation between database spans in APM and SQL collected in DBM. Primary examples use Python and PostgreSQL. The goal is evidence-based investigation, distinguishing a single execution from aggregate statistics and understanding why SQL or traces can exist without being linked yet.

## 1. Two perspectives with different units of measurement

Consider the `orders-api` flow reading order details:

```mermaid
flowchart LR
    R[User request] --> A[orders-api]
    A -->|Database client call| P[(PostgreSQL instance)]
    A -->|Trace and database span| AP[APM]
    AG[Agent with Postgres check] -->|Reads statistics and activity| P
    AG -->|Query metrics and samples| DM[DBM]
    AP <-->|Correlation context| DM
```

In APM, a database span belongs to a single application trace. In DBM, a normalized query can represent many executions across multiple services and users. A query sample is a point-in-time observation; it is not a record of every SQL execution.

| Data | Appropriate question | Limit to remember |
|---|---|---|
| Application trace | Which operations did this request traverse? | Does not represent total database workload |
| Database client span | How long did the database operation take from the app's view? | Does not contain internal database causes by itself |
| Query metrics | How is this SQL group's performance changing? | Aggregated over scope and time range |
| Query sample | At collection time, what were the SQL's attributes? | Does not cover every run |
| Explain plan | How did the database intend or record execution per plan type? | Not synonymous with full user wait time |

Both sides showing the same SQL shape does not prove they describe the same execution. To answer "which trace did this query sample come from," execution-level correlation is needed and the trace must be retrievable.

## 2. Prerequisites before enabling correlation

Datadog requires both APM and DBM to be set up; correlation support depends on engine, SDK, driver, propagation mode, and Agent version. For Python/PostgreSQL, documentation lists supported drivers such as `psycopg2`, `psycopg`, and `asyncpg` in corresponding versions. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Prepare a brief record before making changes:

```text
Application / environment / version:
Runtime and Datadog SDK version:
Actual ORM and database driver:
Database engine / version:
Database endpoint called by the application:
Instance monitored by DBM:
Agent collecting APM / Agent running database check:
Planned propagation mode:
Whether proxies or poolers are in the path:
```

The ORM is the application's abstraction layer; the underlying driver is often where instrumentation intercepts SQL calls. "The app uses a supported ORM" is not enough if the actual driver, version, or initialization falls outside correlation support.

Verify the two foundations independently first:

1. APM sees a lab trace and the application's database span.
2. DBM sees query metrics or samples from the exact instance.

If APM lacks database spans, fix instrumentation first. If DBM lacks SQL from the target instance, fix permissions/prerequisites and the database check. Turning on propagation does not replace either foundation.

PostgreSQL DBM requires statistics setup, Agent permissions, and the corresponding check; the Agent queries SQL stats directly with the monitoring user. For self-hosted sources, collection connections should bind directly to the target host, avoiding poolers/load balancers that switch statistics sources between collections. [Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

## 3. Service identity and execution identity are two correlation levels

In Python, `DD_DBM_PROPAGATION_MODE` has these basic options:

| Mode | Verification target |
|---|---|
| `disabled` | No DBM context propagated from the application |
| `service` | Correlate database workload with the calling service |
| `full` | Correlate database spans with specific query events when data exists |

Default values and support must be checked against your running SDK. [Python SDK: Database Monitoring configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/python/#database-monitoring).

When a service runs the same SQL a million times, service-level correlation alone does not pick out a single trace. Conversely, a sample linking to a specific trace does not prove every run of that query has a retained trace.

Other SDKs/engines may offer additional modes or propagation mechanisms. Do not copy configuration from PostgreSQL to Oracle, SQL Server, or another driver assuming identical behavior. Check the current compatibility matrix for your exact stack before deploying.

With SQL-comment propagation paths, the tracer injects metadata into statement comments. The Database Agent reads data usable for correlation. This does not route queries through the APM Agent; the application still connects to the database through its driver and network path.

Do not hand-concatenate trace IDs into SQL comments. Trace/span context must correspond to the executing operation and be managed by the integration. A comment with an arbitrary service name is not proof that a specific trace is properly linked either.

## 4. Keep application and database identities accurate

On the application side, set stable identities:

```text
DD_SERVICE=orders-api
DD_ENV=lab
DD_VERSION=1.0
```

`env`, `service`, and `version` are standard tags helping correlate telemetry and isolate release impact. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

In the lab, the application is named `orders-api`; the database instance has its own instance identity and may carry a managed service name like `orders-db`. Do not rename every database span and DBM instance to the exact same string to create an illusion of linkage. Calling service, dependency display name, and database host identity play distinct roles.

When multiple sources exist such as writer, replica, and analytics database, confirm exactly where the query goes. The same `SELECT ... FROM orders` can run on different databases. If APM calls replica B while you filter DBM only on writer A, missing matching samples is expected.

Do not use the application host from a trace as evidence of the database host. Inspect actual endpoint/dependency attributes, database inventory, and DBM scope together. For managed databases, include Region or resource IDs to avoid confusing two instances sharing a logical name.

## 5. Prepare an observable lab

The lab uses an isolated PostgreSQL instance and a small Python script, without creating tables or altering business data. Prepare:

- DBM already collecting lab workload on the target instance, including query activity/samples per supported config.
- An application user with connect rights; the Agent monitoring user is a separate principal with appropriate privileges.
- APM sending data from the application to the Agent or environment-supported endpoint.
- Compatible Python, `ddtrace`, and `psycopg2` versions pinned in the lab environment.
- Application DSN provided via a separate secret/config mechanism and never printed to logs.

In Python, you can instrument by starting the entry point via `ddtrace-run`; diagnostic `ddtrace-run --info` inspects startup settings, though it does not reflect every runtime code change. [Tracing Python Applications](https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/python/).

Datadog's `psycopg` integration instruments both `psycopg` and `psycopg2`, enabled via entrypoints like `ddtrace-run` or `ddtrace.auto`. [Python SDK integrations: psycopg](https://ddtrace.readthedocs.io/en/stable/integrations.html#psycopg).

Set propagation in the application process environment before process startup:

```text
DD_DBM_PROPAGATION_MODE=full
DD_SERVICE=orders-api
DD_ENV=lab
DD_VERSION=1.0
LAB_PG_DSN=<LAB_DSN_PROVIDED_BY_SECRET_BACKEND>
```

This is a configuration list, not a secret file to commit to a repository. Setting `DD_DBM_PROPAGATION_MODE` on the database Agent instead of the application process will not make the running driver inject context.

## 6. Generate a workload with parent traces and child SQL

The following code runs 30 sequential operations, each with a parent span and a synthetic query. Sleep duration is bounded so the query has a chance of appearing in activity sampling without creating heavy concurrency.

```python
# lab_dbm.py
import json
import os
import time
import uuid

import psycopg2
from ddtrace import tracer


def main():
    run_id = str(uuid.uuid4())
    conn = psycopg2.connect(
        os.environ["LAB_PG_DSN"],
        application_name="orders-dbm-link-lab",
        connect_timeout=5,
        options="-c statement_timeout=2000",
    )
    conn.autocommit = True

    try:
        with conn.cursor() as cursor:
            for attempt in range(30):
                with tracer.trace(
                    "orders.lab.request", resource="lab/sql-correlation"
                ) as span:
                    span.set_tag("lab.run_id", run_id)
                    cursor.execute(
                        "SELECT pg_sleep(%s), %s::integer AS lab_value",
                        (0.4, attempt),
                    )
                    cursor.fetchone()

                print(json.dumps({
                    "stage": "lab_query_completed",
                    "run_id": run_id,
                    "attempt": attempt,
                }))
                time.sleep(0.2)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

Launch after providing the configuration variables to the lab environment:

```sh
ddtrace-run python lab_dbm.py
```

`tracer.trace` creates the application operation scope; the database span is created inside that scope by the driver integration. A custom span does not replace `psycopg2` instrumentation. [Python custom instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/python/).

The query uses parameter binding via `execute` rather than interpolating strings into SQL. Follow Psycopg's proper parameter-passing methods when adapting examples to business queries. [Psycopg basic usage](https://www.psycopg.org/docs/usage.html#passing-parameters-to-sql-queries).

`pg_sleep` deliberately slows a synthetic SQL statement here; it does not simulate missing indexes, large page reads, or real workload contention. Never hold locks inside a transaction and sleep on a user-facing database. [PostgreSQL delaying execution](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-DELAY).

The loop is bounded and lab-only. Running once does not guarantee a matching query sample because DBM sampling and APM sampling are independent steps. If more evidence is needed, run another small batch within the chosen scope after verifying config, rather than ramping up concurrency or extending sleep indefinitely.

`lab.run_id` is a marker to locate the run in traces; it is not a trace ID and does not automatically link DBM. Do not put this ID into metric tags or service names. Logs only emit synthetic markers, never printing DSNs, passwords, or SQL with customer data.

## 7. Verify from DBM back to APM

After running the workload, pick a time range covering the exact test batch and confirm target instance/database. In DBM, open Query Samples, locate the lab SQL, and look for APM correlation indicators. When the corresponding trace is captured by APM, Datadog lets you view the sample in trace context. [Verify DBM/APM integration](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/#verify-the-integration).

Cross-check at least these facts:

| Fact | What must match |
|---|---|
| Environment | Same `lab`, not a production instance with similar SQL |
| Database source | Exact PostgreSQL instance used in the DSN |
| Database/user | Matches lab workload and application user |
| Timestamp | Falls within the recorded test run |
| Calling service | `orders-api` per application config |
| Openable trace/span | Contains lab parent span and expected database call |

Do not stop at merely seeing the service name. For the `full` test, stronger evidence is navigating from a sample to a specific trace and locating the exact database span within that trace.

Query Samples are snapshots of running or recently completed queries; they do not represent every query. You can filter by source, host, database, user, and attributes present in collected data. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

If a sample exists yet the link cannot open a trace, record that state separately. There is no need to re-run immediately with higher database permissions: the collected query already proves DBM capture works and shifts inspection toward context propagation, sampling, retention, or Datadog viewing permissions.

## 8. Verify from APM to DBM

Find the lab trace by environment, service, resource, and `lab.run_id` if that attribute is searchable in query scope. If not searchable by tag, open the service and time window to locate `orders.lab.request`.

Inside the trace, select the database span and check:

1. Which parent span encloses the database call?
2. Does the SQL resource match the lab query shape?
3. Do dependency and database attributes point to the expected target?
4. Is corresponding DBM information or navigation available?
5. Does the link open a query group, an instance, or a specific execution sample?

The UI can surface information at different levels. A link to the database instance page shows source health; a link to the normalized query group shows trends; a link to a specific query event verifies a single execution. Record the exact correlation level achieved rather than calling all three "fully linked."

When navigating, preserve the timestamp and source under comparison. If the destination page opens with broader default filters, re-check host/database/service before interpreting results.

## 9. Pivot from one execution to trends

Once a sample/trace pair matches, shift from "where was this run slow?" to "is this an isolated outlier or has the workload changed?"

DBM Query Metrics track historical performance of normalized queries. When filtering for a specific query, `query_signature` is more reliable than matching SQL strings that may be long or truncated. Query groups must still be read within the right instance and time scope. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Composite example:

```text
Sample under investigation: query took ~900 ms
Group average in window: ~25 ms
Group execution rate rose: from 200 to 2,000 calls/min
Service version changed: orders-api 1.0 -> 1.1
```

This data points in two distinct directions: the query has outliers and total call volume rose. It does not yet prove the new version caused a bug. Check rollout timing, traffic, code paths, and other workloads sharing the database.

Record hypotheses to test:

| Hypothesis | Evidence still needed |
|---|---|
| New version calls the query more times per request | Compare database span counts across equivalent traces |
| Query waits on locks at certain moments | Wait/lock evidence on the exact instance and timestamp |
| Database dependency globally overloaded | Workloads and resources across multiple services simultaneously |
| Only one request path has an issue | Compare resources, versions, and latency distributions in APM |

A SQL group with a low average does not rule out a few very slow requests. Conversely, one long outlier does not prove most traffic is affected. Compare distributions and execution counts in consistent units.

## 10. A normalized query is not an execution ID

Queries with different parameters can collapse into one normalized query. For example:

```sql
SELECT status FROM lab_orders WHERE id = 101;
SELECT status FROM lab_orders WHERE id = 202;
```

Can appear as the same shape:

```sql
SELECT status FROM lab_orders WHERE id = ?;
```

DBM normalizes queries to group workloads and track trends; individual samples and traces provide per-observation context. [DBM normalized queries](https://docs.datadoghq.com/database_monitoring/data_collected/#normalized-queries).

Therefore:

- A query signature does not replace a trace ID.
- Two spans with the same SQL resource are not automatically the same run.
- Sample count is not total execution count.
- One query group can be called by multiple services.
- One request can call the same query group multiple times.

If an endpoint issues 100 short sequential database calls, total user wait time can be large even when no individual query stands out. APM exposes repeated call structure; DBM evaluates SQL workload and cost from the server side. This is where the two views complement each other.

## 11. Compare latencies with accurate boundaries

Database client spans and database-side durations need not be identical. Measurement boundaries depend on instrumentation, driver, and which DBM data you view. Before comparing numbers, confirm what each number measures.

Hypothetical example:

```text
Application span wrapping business operation: 1,200 ms
Database client span in trace:                   900 ms
Query sample on database:                        620 ms
Normalized query average:                         40 ms
```

You must not compute `900 - 620 = 280 ms network` and blame the network. The gap could involve instrumentation boundaries, client processing steps, or comparing a sample from a different execution. First prove the sample and span actually belong to the same run.

Do not substitute the 40 ms average for the query time of a slow request either. Group averages summarize many runs in a window, while a trace describes a single execution path.

When hunting for connection pool wait time, instrument and inspect the connection-acquisition segment directly. Do not assume every driver span covers time spent waiting on the pool. If pool acquisition sits outside the database span, DBM cannot explain that missing application-side signal.

For parallel queries, do not sum all overlapping span durations to infer request latency. For sequential queries, inspect call counts and total time on the critical path. Both cases require traces to understand execution order.

### Explain plans are evidence requiring context

When an explain plan exists, verify plan type, source instance, timestamp, and query group. Do not assume every plan reflects the execution of the exact request you opened. Plan collection and representations vary by engine/configuration.

Explain cost is a unitless value for comparing plans under the database's model; do not read cost as milliseconds or cloud billing cost. [Query Samples: explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

If a plan hints at a missing index, still check selectivity, write workload, table size, and rollout impact. APM–DBM correlation surfaces evidence to decide; it does not automatically validate that a schema change improves the whole system.

## 12. Sampling and retention govern what data is visible

For a query sample to open a specific trace, the linked pieces must exist within query scope. Picture the verification chain:

```text
Driver has instrumentation
  -> Span and context created
  -> Context traverses valid SQL path
  -> DBM collects matching query event
  -> APM sends trace
  -> Data is retained and viewer has access
```

APM ingestion controls affect which traces the application sends to Datadog. Changing a retention filter does not bring back traces dropped prior to ingestion. [APM Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

Retention filters run post-ingestion to keep spans matching account policies. A trace visible during testing is not guaranteed to remain queryable indefinitely afterward. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

DBM sampling is a separate pipeline. A very fast, rare query may lack a sample when you check even though APM instrumented that call. Conversely, DBM can observe workloads from an uninstrumented batch job lacking APM.

When verifying in a lab, use small bounded traffic and policies sufficient to observe test runs within permitted scope. If you temporarily increase sampling, document the change and revert it once evidence is captured. Do not raise system-wide collection just for one missing lab link.

Counting APM spans, query samples, and SQL executions measures different things. If computing a link rate in a test run, explicitly define the denominator as eligible captured events rather than dividing arbitrary counts.

## 13. Troubleshoot when correlation does not appear

| Symptom | First hypothesis | Verification step |
|---|---|---|
| APM has request, no database span | Driver uninstrumented or wrong init order | Check actual driver and tracer initialization order |
| DBM has SQL, no calling service | Propagation disabled or context stripped | Check effective config on app process and SQL path |
| Has service, cannot open specific trace | Only at service level or trace unavailable | Check mode, sampling, and time range |
| Has trace, no query sample | DBM missed event or wrong scope | Check instance/database, timing, and activity collection |
| Only one pod/version lacks correlation | Inconsistent config rollout | Compare runtime configuration across app instances |
| Raw SQL links, ORM does not | Different execution path/driver or prepared statements | Compare actual calls, versions, and stack support |
| Link drops behind proxy, works direct | Metadata or connection semantics altered | Inspect comment/session context and routing in lab |
| Link worked earlier, now fails to open | Retention, scope, or viewing permissions | Check retained data and access permissions |
| Identical SQL, vastly different numbers | Different execution, instance, or window | Compare context rather than SQL text alone |

To separate context-propagation bugs from collection bugs, use a minimal baseline path: one process, one supported driver, one lab query, one DBM instance. Once working, reintroduce ORM, proxy, or pooler layers one by one and record which change breaks linkage.

Prepared statements must be checked by tracer, driver, and engine; you cannot infer behavior solely from parameterized SQL. For example, some Java paths have dedicated settings affecting sessions/pooling. Follow the guide for your exact stack instead of toggling a config variable meant for another runtime.

With application pools, ensure context belongs to the current operation rather than a previous borrower of the connection. Let supported integrations manage context; never stash trace IDs into global or session variables where they can go stale across connection reuse.

If inspecting SQL comments is necessary, check only lab data and needed metadata regions. Do not enable full production SQL logging just to inspect context. If a proxy strips comments, fix or switch mechanisms per supported patterns rather than escalating Agent SQL privileges.

A useful diagnostic finding looks like: "driver spans appear in version 1.1, DBM collects the right instance, and correlation breaks only through adapter X." That isolates a testable boundary rather than asking to reinstall all of APM and DBM.

## 14. SQL comments, custom tags, and data to keep private

Datadog allows adding tags via SQL comments in supported formats; they can appear under Propagated Tags on a query sample. Custom tagging adds context and does not replace trace propagation. [Tagging SQL Statements](https://docs.datadoghq.com/database_monitoring/guide/tag_database_statements/).

If an extra application tag is needed, use bounded-cardinality values such as worker name or job type. Do not put passwords, tokens, emails, order contents, or customer IDs into comments as search handles.

SQL comments can be collected and transmitted without going through the exact same obfuscation step as bind parameters. Therefore, never assume data placed in comments will be masked. [DBM query comments and sensitive information](https://docs.datadoghq.com/database_monitoring/data_collected/#query-comments).

Assess everyone who can read data across databases, logs, proxies, and Datadog. Propagation exists for observability and does not make metadata an authentication or authorization mechanism. Never use a service name in a comment to decide which tables an application may access.

When rolling back, change the propagation mode via your deployment mechanism and restart/roll out processes to apply effective configuration. Then confirm the active state with a new lab batch. Disabling propagation does not disable APM spans or stop DBM from collecting statistics.

## 15. Practice comparing three modes and handing off results

Keep workload code, database, and driver constant. On each run, change only the propagation mode in the application process, recording timestamps and distinct run IDs.

| Run | Configuration | What to verify |
|---|---|---|
| A | `disabled` | Independent APM and DBM still work; do not expect execution correlation |
| B | `service` | Appropriate service context appears; do not treat as proof of a specific trace |
| C | `full` | Locate at least one matching sample/trace if captured by sampling pipelines |

Each mode requires a process started with that configuration. Do not just export an environment variable in a terminal and assume an already-running worker picked it up.

If run C lacks a matching sample, report the exact evidence observed and the next step. Do not mark it successful simply because `full` was set; do not mark propagation broken merely because one run was not sampled.

Once linked, perform two mini-investigations:

1. From a lab trace, locate the database span and find related DBM data; note the level of linkage reached.
2. From a query sample, locate the service/trace, then pivot to query metrics to distinguish that single run from SQL group trends.

Report template:

```text
Environment / app service / version:
Runtime / SDK / ORM / driver:
Database engine / instance / database:
Agent version and APM/DBM collectors:
Actual propagation mode:
Timestamp and run ID:
Observed APM trace / database span:
Observed DBM query signature / sample:
Correlation level achieved: instance / query group / execution
Sampling and time range checked:
Valid latency comparisons:
Missing data gaps:
Hypotheses and next probe:
Temporary config needing restoration:
```

Wrap up the lab by stopping the workload, reverting temporary sampling or config changes, and keeping evidence free of secrets. If testing multiple versions or modes, explicitly record which run produced which sample and trace so stale data is never mistaken for results of a new setting.

You achieve the objective when you can move between request context in APM and SQL evidence in DBM while clearly stating whether you are viewing a service, a query group, or a single execution. Error and latency investigations can then rest on the right data sources rather than surface similarity in SQL strings or convenient UI links.
