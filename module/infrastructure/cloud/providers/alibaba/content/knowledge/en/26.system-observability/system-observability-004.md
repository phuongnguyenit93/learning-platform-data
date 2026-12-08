# Logstore, Indexing, Querying, and Log Retention in Alibaba Cloud Simple Log Service

## 1. Learning Objectives and Context

When a Java/Spring Boot application runs on Elastic Compute Service (ECS), Container Service for Kubernetes (ACK), or other Alibaba Cloud compute services, logs are a vital data source for troubleshooting errors, tracking behavior, and auditing actions. However, merely "having written logs" does not mean you can locate a failing request in seconds, analyze error rates over time, or retrieve events from months ago. Those capabilities depend on **how Logstores are organized, how indexes are configured, query syntax, and data retention periods**.

**Simple Log Service (SLS)**, also known as Log Service, provides infrastructure for collecting, storing, searching, analyzing, and managing the lifecycle of logs on Alibaba Cloud. This lesson belongs to the **System Observability** chapter of the `CLOUD_PROVIDERS_ALIBABA` module: learners use SLS to operate applications securely, monitor performance, and control costs alongside ECS, VPC, OSS, databases, and containers.

After this lesson, learners will be able to:

1. Distinguish `Project`, `Logstore`, log collection mechanisms, `Index`, and queryable data scopes.
2. Design a structured log schema for Java applications and select indexes suited for search or SQL analytics.
3. Write queries to find error logs, filter by request ID, aggregate HTTP statuses, compute p95 latency, and analyze time trends.
4. Configure **retention**, distinguish data retention from the time range selected in the query UI, and explain the effects of changing retention.
5. Plan RAM access control, protect sensitive data, monitor ingestion, and estimate costs.

Running scenario: a retail system has an `order-api` Spring Boot application running in ACK, writing JSON logs to stdout. The goal is to look up requests returning HTTP 500, trace the root cause via `trace_id`, and determine the service error rate over the last 15 minutes.

## 2. Where Does Logstore Fit in the SLS Architecture?

```mermaid
flowchart LR
    A[Spring Boot / Nginx on ECS or ACK] --> B[LoongCollector / Logtail / SDK]
    B --> C[Simple Log Service: Project]
    C --> D[Logstore: order-api-prod]
    D --> E[Log data & retention period]
    D --> F[Full-text / Field Index]
    F --> G[Search & Analysis: filters + SQL]
    G --> H[Dashboard / Alert / Incident investigation]
    E --> I[Retention expired: data automatically purged]
```

| Component | Function | Example |
| --- | --- | --- |
| **Project** | Organizational and resource-isolation unit in SLS, tied to a region and permission boundary | `commerce-prod` |
| **Logstore** | Storage, query, and lifecycle configuration boundary for a log stream or group | `order-api-prod` |
| **Log event** | A collected event consisting of a timestamp and content fields | A failed HTTP request |
| **Collector** | Reads files, container stdout, or other sources and ships logs to SLS | LoongCollector/Logtail or SDK |
| **Index** | Structure supporting search and analytical queries over log content | `level` (text), `status_code` (long) |
| **Search & Analysis** | UI/API for searching, filtering, and analyzing logs | `status_code>=500 | SELECT ...` |
| **Retention** | Duration for which logs are kept in the Logstore | 30 days for standard application logs |

The fundamental relationship is **one Project contains multiple Logstores**. You can separate Logstores by system, environment, and purpose: `order-api-prod`, `payment-api-prod`, `gateway-access-prod`, `audit-prod`. Sensible separation lets you assign independent retention, avoid query confusion, and restrict team permissions.

Avoid creating a separate Logstore per pod, per day, or per request by default. A Logstore **does not automatically create daily/monthly folders**; time-based analysis relies on event timestamps and the user's selected query window. Dynamic ACK replicas are usually represented via `pod_name`, `namespace`, and `service` fields within the same appropriate Logstore.

### 2.1. Standard and Query Logstores

SLS provides Logstore types with different feature scopes:

| Type | Strengths | Limitations / considerations |
| --- | --- | --- |
| **Standard** | Search and **SQL analysis**, used for statistics, dashboards, alerts, and real-time operations | Indexing/analytics incur charges depending on billing mode |
| **Query** | Suited for keyword lookup, log storage, and basic investigation with minimal analytics needs | **Does not support SQL analytics** such as `SELECT ... GROUP BY ...` |

For calculating `order-api` error rates and p95 latency, choose a **Standard Logstore**. For an audit log store that only requires keyword search and appropriate retention, you may consider Query after confirming it still meets audit requirements. Billing, pricing, and feature availability must be checked against your current region and payment mode.

## 3. Designing Structured Logs Before Creating Indexes

Indexes work best when data has consistent field names, data types, and semantics. Free-form prose logs are easy to write but hard to aggregate. In Spring Boot applications, prefer single-line JSON per event (JSON Lines), extracting key fields rather than packing everything into one long `message`.

Example of an **illustrative JSON log** from `order-api`:

```json
{
  "timestamp": "2026-11-29T06:20:18.312Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "prod",
  "instance_id": "order-api-7f9d9d48bb-nzq2v",
  "trace_id": "8eaf6b7d209b49d68f8f327be234891b",
  "request_id": "req-b6fa8b7a",
  "http_method": "POST",
  "route": "/api/orders",
  "status_code": 500,
  "latency_ms": 734.5,
  "error_type": "DatabaseTimeoutException",
  "message": "Timeout while creating order"
}
```

The example above is normalized and contains no personal data. In real collection, Logtail/LoongCollector must be configured to **parse JSON into separate fields** or perform equivalent processing. If the collector merely pushes the raw string into `content`, `status_code` and `latency_ms` may not exist as standalone fields for field indexing.

| Field | Desired data type | Purpose |
| --- | --- | --- |
| `timestamp` | ISO 8601 string | Business event time; consistent UTC or explicit offset |
| `level` | text | Search `ERROR`, `WARN`, `INFO` |
| `service`, `environment`, `route` | text | Filter by service, environment, API group |
| `trace_id`, `request_id` | text | Correlate logs within a request, link to tracing |
| `status_code` | long | Numeric filtering for HTTP errors and aggregation |
| `latency_ms` | double | Compute p95/p99, detect slow requests |
| `error_type` | text | Group errors by cause |
| `message` | text | Error description for keyword searches when needed |

**Do not log** access tokens, passwords, API keys, card numbers, sensitive identifiers, or full request/response bodies by default. Hash, mask, or omit fields according to business and regulatory requirements. `request_id` can correlate logs without recording personal data.

In Java, you can use **MDC (Mapped Diagnostic Context)** or tracing libraries to populate `trace_id`/`request_id` on every event emitted during request handling. Pay attention to context propagation across executors/async tasks; otherwise, async logs can lose correlation IDs. Logback/Log4j2 JSON logging configuration must match your Spring Boot version and project libraries.

### 3.1. Event Timestamp, Log Ingestion Time, and Timezone

Distinguish the application-generated `timestamp`, the timestamp SLS uses for time-range search (system fields such as `__time__`), and the time SLS ingests the log. Depending on configuration, the collector/SDK may map the event time or use collection time. If host clocks drift or the collector falls behind, those two times can diverge significantly.

For accurate investigations, synchronize NTP, keep timestamps in UTC or with offsets, use matching timezones across dashboards, and verify how the parser assigns time to SLS. **The time range on the Query & Analysis page must cover the timestamp used by SLS**, which may differ from when you observed the line on the console.

## 4. Creating a Logstore and Sending Application Logs to SLS

### 4.1. Console Workflow

1. Open the [Simple Log Service Console](https://sls.console.alibabacloud.com/), select the right **region**, and open or create a **Project** for the system.
2. Under `Log Storage` → `Logstores`, create a Logstore, e.g. `order-api-prod`.
3. Select **Standard** to enable both search and SQL analytics. Choose an appropriate billing mode (such as pay-by-feature or pay-by-ingested-data per current offerings).
4. Set **Data Retention Period** according to team policy, e.g. 30 days; confirm shards, auto sharding, and storage tier/lifecycle options if available.
5. Save and configure collection from ECS/ACK/application sources. Verify new logs appear in the target Logstore.
6. Enable indexes, then re-verify query capability after indexing takes effect.

Menu names and collector mechanics may vary by UI/region. Logstore names must be unique within a Project and cannot be renamed directly after creation. When deploying via IaC/API, keep Project, Logstore, index, and retention configurations under version control for easy auditing and recovery.

### 4.2. Collecting Logs from ECS and ACK

| Source | Approach | Critical checks |
| --- | --- | --- |
| Spring Boot on ECS writing files | Install and configure **LoongCollector/Logtail** to tail files, parse JSON, and ship to Logstore | Collector file access, directory permissions, log rotation, network |
| Spring Boot in ACK writing stdout | Configure SLS/collector integration for container logs with pod/namespace/service metadata | Right containers selected, collector permissions, no log loss on pod rotation |
| Nginx/ALB or other Alibaba Cloud services | Use service-supported log delivery/SLS integration | Correct Project/Logstore, field schema, and delivery fees |
| App pushing directly via SDK/API | Use SLS SDK with proper batching/buffering/retries | Do not block request threads, protect credentials, handle rate limits |

For containerized Java apps, **writing structured stdout and letting the collector harvest it** reduces coupling between application logic and log infrastructure. Still, configure rotation/buffering and monitor the collector. For ECS file logging, configure collector handling for file renames/truncation to minimize missing or duplicate reads during rotation.

Never assume logs reach SLS instantaneously: the pipeline flows through app → buffer/file → collector → network → ingest → index. The lag between emission and searchability is a metric worth monitoring when near-real-time troubleshooting is needed.

## 5. Indexing: Prerequisite for Search and Analytics

Logs stored in a Logstore **do not automatically have usable indexes**. SLS relies on indexes to accelerate search and queries. The two primary types are **full-text index** and **field index**.

### 5.1. Full-Text Index

A full-text index tokenizes text into terms using delimiters so you can quickly search for `Timeout`, `ERROR`, or `DatabaseTimeoutException`. A query consisting only of `Timeout` searches across indexed text fields per configuration.

**Characteristics and limitations:**

- Good for quick lookups when you do not know which field holds a keyword.
- Does not turn numeric strings inside `message` into numeric columns for SQL; to compute p95 or filter `latency_ms>500`, you need a properly typed numeric field index.
- Tokenization depends on delimiters, case sensitivity, and language settings. If `/` is a delimiter, `/api/orders` may be split into tokens; querying the full path vs. a keyword produces different results.
- Enabling full-text indexing on every long field increases index size and cost; enable only as needed for search.

### 5.2. Field Index

A field index is defined by field name and data type. SLS supports `text`, `long`, `double`, and `JSON` (configuring indexes on JSON subfields where supported).

| Field | Index type | Enable Analytics? | Purpose |
| --- | --- | --- | --- |
| `level` | text | Yes | `level:ERROR` and `GROUP BY level` |
| `service` | text | Yes | Filter/count by service |
| `environment` | text | Yes | Separate staging/prod |
| `route` | text | Yes | Group by endpoint template; avoid dynamic IDs |
| `trace_id` | text | As needed | Exact lookup of related request; aggregation rarely needed |
| `status_code` | long | Yes | `status_code>=500`, `GROUP BY status_code` |
| `latency_ms` | double | Yes | `latency_ms>500`, `avg`, `approx_percentile` |
| `error_type` | text | Yes | Aggregate error categories |
| `message` | text | As needed | Search strings or display in reports |

**Enable Analytics** must be turned on for fields used in `SELECT`/`GROUP BY` when configuring field indexes per SLS requirements. If you only enable full-text indexing and run `* | SELECT status_code, count(*) ...`, queries can fail or return unexpected results because the field lacks an analytical index of the proper type.

Important note: when both full-text and field indexes apply to a field, **the field index takes precedence**. If `latency_ms` is indexed as `text` instead of `double`, numeric range comparisons will not behave as intended. When changing a type from text to numeric, check service docs on reindexing historical data.

### 5.3. Enabling Indexes and Effective Scope

In the Logstore, go to `Query & Analysis` → `Enable Index`, enable full-text if keyword search is desired, and define field indexes for fields requiring filtering/analytics. You can use auto-generation from a sample log to bootstrap, then **review every data type**, especially numeric and timestamp fields.

> **Easy-to-miss detail:** A newly created or modified index typically takes about a minute to apply and **only indexes newly ingested logs**. To search historical data under the new index, use the SLS-supported **reindex** workflow. Changing an index today does not automatically make logs from 20 days ago queryable by the new field.

For Logstores managed by other Alibaba Cloud services, default indexes may power built-in dashboards/alerts. Deleting or modifying indexes on a service-managed Logstore can break existing dashboards/alerts; verify ownership before making changes.

## 6. SLS Query Syntax: Search and SQL Analysis

On the `Query & Analysis` page, first choose the **time range** (e.g. `Last 15 Minutes`) and Logstore. SLS supports two clauses separated by `|`:

```text
<search expression> | <SQL analytic statement>
```

The **Search** part filters logs using indexes. The **SQL** part aggregates matched data and requires a Standard Logstore with appropriate field indexes. If you only want to browse logs, omit `|` and SQL. `*` means no search filter is applied, still bounded by the selected time range.

### 6.1. Basic Search Queries

Assuming the field indexes listed above are configured:

```text
# All logs within the selected time range
*

# Search logs containing the keyword Timeout (requires suitable full-text index)
Timeout

# Find ERROR-level logs for a service
level:ERROR and service:order-api

# Look up a request by trace ID (text index, exact value)
trace_id:8eaf6b7d209b49d68f8f327be234891b

# Requests with HTTP status 5xx (long field index)
status_code>=500 and status_code<600

# Requests slower than 500 ms in production (double/text field indexes)
latency_ms>500 and environment:prod
```

Lines starting with `#` in the examples are **documentation comments**, not syntax to paste into the SLS query box. Run each uncommented line separately. If field names or values contain special characters (spaces, hyphens, colons, etc.), quoting and delimiters can affect results; consult SLS field search syntax and test on sample data before using in alerts.

### 6.2. Counting Logs by Level

```sql
* | SELECT level, COUNT(*) AS total
    GROUP BY level
    ORDER BY total DESC
    LIMIT 20
```

This query returns log counts per level within the Logstore's selected time range. Note that `COUNT(*)` counts **log records**, not HTTP requests if an app logs multiple lines per request. To compute HTTP error rates, emit **one summary event per request** or design an appropriate distinct-request count.

### 6.3. HTTP 5xx Rate per Minute

Assume `order-api` writes one summary event per request with `status_code` indexed as `long`. SQL grouping by the SLS log timestamp:

```sql
service:order-api and environment:prod |
SELECT
  date_trunc('minute', __time__) AS minute,
  COUNT(*) AS total_requests,
  COUNT_IF(status_code >= 500 AND status_code < 600) AS server_errors,
  ROUND(
    100.0 * COUNT_IF(status_code >= 500 AND status_code < 600) / COUNT(*),
    2
  ) AS error_rate_pct
GROUP BY minute
ORDER BY minute ASC
LIMIT 1000
```

`error_rate_pct` represents the percentage of HTTP 5xx responses among indexed request summary events in the time range. HTTP 4xx responses usually require separate business analysis; an HTTP 400 from client validation does not necessarily indicate a server error. When retries exist, distinguish HTTP attempts from successful business transactions.

### 6.4. Computing p95/p99 Latency and Finding Slow Endpoints

```sql
service:order-api and environment:prod |
SELECT
  route,
  COUNT(*) AS total_requests,
  ROUND(AVG(latency_ms), 2) AS avg_ms,
  ROUND(APPROX_PERCENTILE(latency_ms, 0.95), 2) AS p95_ms,
  ROUND(APPROX_PERCENTILE(latency_ms, 0.99), 2) AS p99_ms
GROUP BY route
HAVING COUNT(*) >= 20
ORDER BY p95_ms DESC
LIMIT 20
```

`APPROX_PERCENTILE` computes an **approximate** percentile, suited for high log volumes. `HAVING COUNT(*) >= 20` merely illustrates avoiding percentile interpretation on tiny sample sizes; it is not a universal statistical policy. Before declaring an API slow, verify what `latency_ms` measures: application handler time, gateway end-to-end time, or another boundary. Ensure consistent units (ms) across logs.

### 6.5. Finding the Most Common Error Types

```sql
level:ERROR and service:order-api |
SELECT
  error_type,
  COUNT(*) AS errors
GROUP BY error_type
ORDER BY errors DESC
LIMIT 10
```

After noticing a spike in `DatabaseTimeoutException`, look up matching `trace_id` values and cross-check distributed traces, connection pool metrics, RDS metrics, and system logs. Log queries help **identify events and correlations**, not prove root cause on their own; compare timelines across other signals.

### 6.6. SQL Queries with Time Conditions

Normally, users constrain time via the console selector such as `Last 15 Minutes`. Inside SQL, you can filter further using `__time__` if needed:

```sql
* | SELECT COUNT(*) AS request_events
    WHERE __time__ >= to_unixtime(current_timestamp) - 900
```

However, **SQL conditions cannot bring back logs outside the request/console time range or outside retention**. For example, to query data from 7 days ago, the search window itself must first span 7 days back. Watch timezones and how the collector assigns event timestamps.

### 6.7. When Results Differ from Expectations

| Symptom | Common possibilities | Checks |
| --- | --- | --- |
| Raw logs visible at source but missing in SLS | Collector not shipping, wrong region/Project/Logstore, or parser failure | Check collector status, logs, permissions, network, and paths |
| Logs arrive in SLS but searching `ERROR` returns nothing | Full-text disabled, delimiter/case mismatch, or index not yet active | Check Index Attributes, emit a new log, verify `level` index |
| `status_code>=500` returns no results | `status_code` not parsed or indexed as wrong type (text) | Inspect log content, schema, and `long` field index |
| SQL query fails to run | Using Query Logstore or missing field index/Enable Analytics | Verify Logstore type and index settings |
| SQL shows metrics only from recent minutes | New index applies only to newly ingested logs | Reindex historical data if needed and supported |
| Cannot find older logs | Retention expired, wrong time range, or skewed event timestamp | Check TTL, event times, ingest metrics, and retention change history |
| Abnormal error statistics | Multiple log lines per request or missing success logs | Verify event model, sampling, and gateway request counts |

## 7. Retention: How Long Are Logs Kept?

**Logstore retention** governs how long data exists before expiration processing removes it. It is a **data lifecycle** setting, distinct from picking `Last 15 Minutes`, `Last 24 Hours`, or a custom range on the search page.

| Property | Example | Meaning |
| --- | --- | --- |
| Data Retention Period | 30 days | Maximum time logs are retained under current lifecycle policy |
| Search page time range | 15 minutes | Filters logs displayed/analyzed within this window only |
| Index visibility | Post-indexing | Determines which records/fields are searchable via index |
| Storage tier | Hot / Infrequent Access / Archive if enabled | Determines storage class, access behavior, and cost |
| External export/archive | OSS or supported destinations | Separate copy with its own lifecycle and restore policy |

Per Logstore management docs, day-based retention typically ranges from **1–3650 days**; some UIs/APIs offer **Permanent Storage**, and CLI docs also note `3650` as the convention for permanent retention. The default when creating a Logstore in the basic flow is **30 days**. For long-term retention, choose the exact option supported by your Logstore type and API, then **re-verify in Logstore attributes** rather than guessing from a single number.

### 7.1. Configuring Retention

1. Go to `Project` → `Log Storage` → `Logstores`.
2. Select the target Logstore and open **Modify/Logstore Attributes**.
3. Update `Data Retention Period` or permanent storage per approved policy.
4. Save and reopen attributes to confirm the applied value.
5. Document who changed it, why, and when; verify related dashboards/alerts and audit requirements.

**Critical risk:** SLS does not offer arbitrary row-by-row log deletion like a database; it purges expired data according to retention. **Reducing retention can cause older logs beyond the new threshold to be deleted within a short time (documentation states within one hour)**. Deleted data cannot be recovered by increasing retention afterward. Deleting an entire Logstore also irreversibly destroys its logs. Always verify legal, audit, incident-response, and backup requirements before shortening TTL or deleting a Logstore.

### 7.2. Choosing TTL by Need Instead of One Value for All

| Log stream | Illustrative TTL | Reason to customize |
| --- | --- | --- |
| Development debug | 3–7 days | High volume, short-lived diagnostic value |
| Production access/application logs | 14–30 days | Recent incident investigation and trend tracking |
| Security/audit logs | 90–365 days or longer | May require long-term traceability per organizational policy and regulations |
| Special incident logs | Per evidence-preservation plan | Ensure integrity preservation and controlled access |

These values are **planning examples**, not Alibaba Cloud legal compliance standards. Appropriate retention depends on data sensitivity, investigation frequency, audit obligations, and budget; avoid retaining logs longer than necessary if they contain sensitive information.

### 7.3. Intelligent Tiering and Long-Term Storage

SLS supports storage classes such as **Hot**, **Infrequent Access (IA)**, and **Archive** in compatible configurations. Fresh data is queried frequently, whereas older logs are used less often for investigations or audits. Tiering lowers long-term storage cost, though you must check query characteristics, retrieval latency, and pricing per tier.

```mermaid
flowchart LR
    A[New logs arrive] --> B[Hot storage: frequent queries]
    B -->|Past hot TTL| C[IA: less frequent queries]
    C -->|Per lifecycle| D[Archive: long-term storage]
    D -->|Total retention expires| E[Expired / deleted]
```

In a multi-tier design, **total retention remains the lifecycle ceiling**. Moving from Hot to IA/Archive does not keep data forever if total TTL is finite. When independent preservation outside SLS is required, ship data to OSS using supported shipping/export features; the copy carries its own lifecycle, permissions, and cost. Do not equate OSS archival with instant Logstore index querying.

## 8. Cost: Ingestion, Indexing, Storage, and Queries

SLS costs depend on Logstore type, billing mode, ingested volume, indexed fields, stored volume, and queries/operations/add-on features. Two common models:

- **Pay-by-feature:** components such as storage, indexing, read/write, data transformation, and related features are billed individually by usage.
- **Pay-by-ingested-data:** primarily billed by raw ingested data volume, bundling selected features and baseline retention per current policy; verify overage fees for extended retention and external services.

Never assume `30-day retention = free` across all billing modes. Free quotas, regional rates, and exact terms can change. Review the **current billing documentation/price calculator** plus OSS, network, collector, dashboard, or related service costs before rollout.

### Storage Volume Estimation Example

Assume the entire application generates an average of `10 GB logs/day`, retention is `30 days`, excluding compression, indexes, or other tiers:

\[
\text{Approximate raw log volume} = 10\ \text{GB/day} \times 30\ \text{days} = 300\ \text{GB}
\]

This is a rough **raw log data** estimate, not an invoice or exact billable byte count; indexes consume additional space/fees, compression alters stored size, and storage tiers have different rates. Factor in peak traffic, replica counts, and logging levels during high seasons.

Cost-control measures:

1. **Cut noise at the source:** avoid logging the same failure repeatedly or dumping full payloads; apply `DEBUG/INFO/WARN/ERROR` sensibly.
2. **Design field indexes deliberately:** enable Analytics only on fields actually queried/aggregated; measure cost before indexing every JSON field.
3. **Separate storage tiers/lifecycles:** give access logs shorter TTLs and audit logs longer TTLs; pick appropriate Logstore types and storage tiers.
4. **Track ingestion volume, storage, and billing:** set up dashboards, spike alerts, and an accountable owner per Logstore.
5. **Check query/shipping pricing:** before running large-scan SQL queries or long-term data shipping.

## 9. Security, Access Control, and Log Governance

Logs often hold valuable operational data and can inadvertently capture sensitive data. SLS must be governed as a critical data store.

| Risk | Mitigation |
| --- | --- |
| Exposing production logs to unauthorized users | Project/Logstore-scoped RAM policies for read/write; separate collector identities from human queriers |
| Logging secrets/PII | Mask/redact at source, avoid logging request bodies and sensitive headers, audit logging libraries |
| Long-lived static AccessKeys on apps/collectors | Prefer roles/temporary credentials where supported; rotate and monitor credentials |
| Uncontrolled retention changes or deletions | Restrict admin rights, require approval workflows, audit config changes, enforce evidence holds |
| Unencrypted log transit | Enforce TLS/internal network paths per service support and network design |
| Tampering or loss of audit data | Consistent logging pipelines, ingestion gap checks, immutable permissions where supported, and required backups |

For access control, avoid granting `AliyunLogFullAccess` to every developer; readers/investigators only need query permissions, and collectors only need write access to designated targets. Exact policies depend on SDK/agent, RAM roles, Project/Logstore, and active features; test with least-privilege accounts before production.

## 10. Hands-On Lab: Observing Errors from a Spring Boot App

**Scenario:** create a Logstore for `order-api`, ship JSON logs, and answer: "How many HTTP 5xx requests occurred in the last 15 minutes, which endpoint has the highest p95, and what did a specific failing request do?"

### Step 1 — Prepare the Source and Logstore

- Select a Project in your test environment's region; record its name and owner.
- Create a Standard Logstore `order-api-lab` with a 7-day TTL (for this lab only).
- Set up a collector for your ECS or ACK Spring Boot app to parse JSON into fields.
- Generate test logs with at least a few dozen successful requests and several controlled failing requests. Never use real user data.

### Step 2 — Configure Indexes

Enable full-text if you want to search `Timeout`, then configure field indexes:

```text
level        text    analytics=on
service      text    analytics=on
environment  text    analytics=on
trace_id     text    analytics=off (search only)
route        text    analytics=on
status_code  long    analytics=on
latency_ms   double  analytics=on
error_type   text    analytics=on
```

Wait for the index to take effect and **emit new test logs** afterward. Verify using `service:order-api`. If older logs do not appear, do not jump to blaming the collector for data loss; check the effect of the new index and reindexing options.

### Step 3 — Write Three Queries

1. **Count HTTP 5xx requests:**

   ```sql
   service:order-api and status_code>=500 |
   SELECT COUNT(*) AS errors_5xx
   ```

2. **Find the endpoint with the highest p95:**

   ```sql
   service:order-api |
   SELECT route,
          ROUND(APPROX_PERCENTILE(latency_ms, 0.95), 2) AS p95_ms
   GROUP BY route
   ORDER BY p95_ms DESC
   LIMIT 10
   ```

3. **Look up a specific trace** via `trace_id:<id>` (replace `<id>` with a real value without angle brackets), read related events, check `error_type`, and cross-reference dependency logs/traces if available.

### Step 4 — Safely Test Time Range and Retention Changes

- In the console, switch the time range from `Last 15 Minutes` to `Last 1 Hour` to see how **filtering** changes while Logstore retention **stays unchanged**.
- Inspect and record the current TTL setting. In an isolated lab without data that needs keeping, examine the TTL adjustment UI, but **never shorten the TTL of a production Logstore**.
- Explain what happens to older logs if TTL changes from 30 days to 7 days, and why expired logs cannot be restored by raising TTL afterward.

### Step 5 — Write the Report and Clean Up Lab Resources

Your report should include:

```text
Project/Region:                  <...>
Logstore/Type:                  order-api-lab / Standard
Collector/Source:               ECS/ACK + LoongCollector/Logtail
Retention/Storage tier:         7 days / <tier>
Schema and index:               <fields, types, analytics>
Query time range:               <from ... to ...; timezone ...>
5xx requests:                   <measured count>
Top p95 endpoint:               <route and measured latency>
Investigated Trace ID:          <id or redacted if sensitive>
Emission-to-search latency:     <estimate or measurement>
Lab costs and resources:        <logstore, collector, storage, ...>
Remediation / lessons learned:  <...>
```

When the lab is complete, confirm no data retention is required and clean up resources per team permissions and procedures; verify billing so no unexpected cost-generating configurations remain active.

## 11. Common Design Mistakes and How to Avoid Them

1. **Creating a Logstore without configuring indexes:** logs may ingest, but field searches fail to work as expected. Enable proper indexes and emit new logs to verify.
2. **Using a Query Logstore for SQL dashboards:** Query Logstores lack SQL analytics. Choose Standard for aggregations, alerts, and analytical queries.
3. **Indexing every JSON field by default:** increases cost and field sprawl without guaranteed benefit. Select fields based on actual needs and control your schema.
4. **Indexing `latency_ms` as text:** numeric filters and percentiles will fail; use a `double` field index and verify millisecond units.
5. **Treating `COUNT(*)` on app logs as request count:** multiple log lines per request inflate the count. Emit one request summary event or count according to the exact data model.
6. **Modifying an index and expecting old logs to appear immediately:** new indexes apply mainly to new logs; reindex historical data if truly needed.
7. **Confusing query time range with retention:** widening the search window will not bring back logs already purged by TTL.
8. **Setting long TTLs on every Logstore:** expands sensitive-data exposure and cost. Classify logs by purpose and retention policy.
9. **Reading results in the wrong timezone:** mismatched app timestamps, SLS event times, and dashboard timezones derail investigations; standardize on UTC.
10. **Disabling indexes on service-managed Logstores:** can break integrated dashboards/alerts; verify ownership and impact before making changes.

## 12. Self-Check Questions

1. How do Project and Logstore differ? What criteria would you use to split access logs, application logs, and audit logs into separate Logstores?
2. Why might a record you just sent to SLS be visible, yet `status_code>=500` returns no results?
3. What problem does a full-text index solve, and when is a `long` or `double` field index mandatory?
4. Why can SQL `COUNT(*)` produce wrong totals when used to count requests from application logs?
5. If TTL drops from 30 to 7 days, what happens to 20-day-old logs? If you raise it back to 30 days afterward, do the deleted records return?
6. How does a query window like `Last 15 Minutes` relate to a Logstore's 30-day TTL?
7. When error rates spike rapidly, which log queries would you combine with ECS/ACK metrics, RDS metrics, and distributed tracing to confirm the root cause?
8. How would you choose Logstore type, field indexes, and storage tiers to lower costs while still meeting incident-investigation SLOs and audit obligations?

## 13. Official References

- [Alibaba Cloud — Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore/): Project/Logstore, Standard/Query, billing modes, TTL, and intelligent tiering.
- [Alibaba Cloud — Create indexes](https://www.alibabacloud.com/help/en/sls/create-indexes): full-text index, field index, Analytics, new indexes, and reindexing.
- [Alibaba Cloud — Search syntax and functions](https://www.alibabacloud.com/help/en/sls/query-syntax/): keyword search, field search, numeric comparisons, and combining conditions.
- [Alibaba Cloud — SQL syntax and functions](https://www.alibabacloud.com/help/en/sls/sql-syntax-and-functions/): `Search | SELECT` syntax, grouping, sorting, and aggregation.
- [Alibaba Cloud — Query and analysis quick start](https://www.alibabacloud.com/help/en/sls/quick-guide-to-query-and-analysis): guide from enabling indexes to running queries.
- [Alibaba Cloud — Approximate functions](https://www.alibabacloud.com/help/en/sls/approximate-functions): approximate percentiles and large-scale analytical functions.
- [Alibaba Cloud — How do I delete logs?](https://www.alibabacloud.com/help/en/sls/how-do-i-delete-logs): retention-based deletion and risks of shortening TTL.
- [Alibaba Cloud — Log management](https://www.alibabacloud.com/help/en/sls/log-management): concepts, collection sources, log governance, and storage.

**Key takeaway:** Logstore determines **where logs live and how long they are kept**; indexing determines **which fields can be searched and analyzed**; Search/SQL queries determine **which operational questions get answered**. For SLS to truly serve observability, design structured logs at the application, verify the collection pipeline, index intentionally, align retention with policy, and correlate logs with metrics and traces during investigations.
