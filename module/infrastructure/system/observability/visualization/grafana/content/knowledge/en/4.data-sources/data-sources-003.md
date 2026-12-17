# Connecting SQL or Cloud Services When Supplementary Data Is Needed

## Lesson Objectives

Grafana dashboards often begin with metrics, logs, and traces: Prometheus shows **how much the error rate increased**, Loki provides **error events**, and Tempo reveals **which step slowed a request down**. Yet real-world investigations sometimes require answering additional questions: "How many payment orders failed?", "Is the cloud service experiencing higher load?", or "Is the managed database hitting connection or I/O limits?".

Those questions may call for **SQL data sources or cloud service monitoring APIs**. Grafana provides built-in data sources and plugins suited to bringing both business data and cloud signals into the same investigation workflow.

After this lesson in the **Data Sources** chapter, learners will be able to:

1. Decide **when** to add SQL, CloudWatch, Azure Monitor, Google Cloud Monitoring, or another appropriate data source.
2. Explain the query path between Grafana and the backend, as well as networking, authentication, and authorization requirements.
3. Configure SQL sources following **read-only, load-limiting, and security** principles, and run test time-series/table queries.
4. Understand the workflow for adding a cloud data source, selecting the right account/project/subscription, region, namespace/resource, and permissions.
5. Design panels, variables, and links to **cross-reference telemetry with business data** without confusing timestamps, scopes, or metric semantics.

This lesson focuses on Grafana as the **connection, query, and visualization layer**; Grafana does not replace SQL databases, Prometheus, Loki, Tempo, or cloud providers' telemetry stores.

---

## 1. When Should Additional Data Sources Be Added?

Suppose `checkout-api` has errors after a deployment. Prometheus shows HTTP 5xx rising; Loki has `payment timeout` logs; Tempo points to a slow payment gateway call. The operations team still cannot answer:

- **Business impact:** During that window, how many orders entered the `failed` status in the database?
- **Managed service signals:** Is the cloud database hitting connection, CPU, or I/O limits?

PostgreSQL can supply failed order counts from business tables; CloudWatch/Azure Monitor/Google Cloud Monitoring can supply infrastructure metrics already collected by the cloud provider.

| Question | Typically suited source | Type of insight |
| --- | --- | --- |
| Request rate, error ratio, latency, app CPU | Prometheus/Mimir or compatible metrics | Technical trends and symptoms |
| Exceptions, error messages, correlation IDs | Loki or logs backend | Event progression |
| Which services a request traversed, which span was slow? | Tempo or tracing backend | Request path and timing |
| How many order records failed? | PostgreSQL, MySQL, SQL Server, reporting DB | Business state |
| Are AWS RDS/Lambda/Load Balancers anomalous? | CloudWatch | AWS service metrics/logs |
| Are Azure App Service/SQL/VMs anomalous? | Azure Monitor/Log Analytics | Metrics/logs ingested by Azure |
| Are GCP Cloud SQL/GKE/Compute Engine anomalous? | Google Cloud Monitoring | Metrics by project/resource |

**Choose the source based on the question.** A direct SQL query against transaction tables suits business reporting, though overly frequent refreshes can create heavy load. For high-frequency technical metrics, Prometheus is usually better suited. Cloud monitoring comes with managed service metrics out of the box, though it will not generate application traces if the app is uninstrumented.

### Selection Questions

1. **Where does the raw data live?** A transaction table does not appear in CloudWatch automatically, and cloud CPU metrics do not necessarily reside in Prometheus.
2. **How fresh does it need to be?** Reporting tables may lag due to replication/batching; cloud metrics have publication delays.
3. **Who is allowed to read it?** Grafana's identity must have read permissions on the source side.
4. **Load and cost?** Every refresh and every viewer can increase query volume.
5. **Is querying directly necessary?** Consider a read replica, view, summary table, or warehouse instead of the live transactional database.

---

## 2. Architecture: How Grafana Connects to Sources

```mermaid
flowchart LR
    U["Viewer<br/>Dashboard / Explore"] --> G["Grafana<br/>data source + query"]
    G -->|Read-only SQL| DB[("PostgreSQL / MySQL / SQL Server<br/>business data")]
    G -->|Cloud API + identity| CL["CloudWatch / Azure Monitor<br/>Google Cloud Monitoring"]
    G -->|PromQL| P[("Prometheus / Mimir")]
    G -->|LogQL| L[("Loki")]
    G -->|TraceQL| T[("Tempo")]
    A["Application / infrastructure"] --> P
    A --> L
    A --> T
    C["Managed cloud services"] --> CL
```

**Data sources** store connection and authentication configurations so Grafana can send queries to a SQL engine or cloud monitoring API through the appropriate plugin. Grafana receives the results, converts them into **data frames**, and renders panels. In many common deployments, queries to sources are sent from the Grafana server/backend via the plugin/proxy mechanism; actual network paths depend on the plugin and configuration.

Two permission layers must be kept separate:

- **Permissions in Grafana:** Users/teams permitted to use the data source or view the dashboard according to features and edition.
- **Permissions at the source:** The database user/IAM role/service principal/service account permitted to read specific data in the SQL/cloud backend.

**Saving a dashboard does not create a copy of source data.** SQL queries still execute on the database; CloudWatch, Azure Monitor, and Google Cloud Monitoring remain responsible for storing and querying their own data.

## 3. Choosing SQL vs. Cloud Monitoring

| Criterion | SQL (database/warehouse) | Cloud monitoring API |
| --- | --- | --- |
| Business tables like `orders`, `payments` | Well-suited with `SELECT`/`GROUP BY` | Does not replace business table records |
| Failed transaction totals, grouped by region/channel | Suitable if queries are optimized | Can use business metrics if already emitted |
| Managed database CPU, IOPS, connections | Dedicated DB views may exist | Often more convenient via resource metrics |
| Lambda, managed queues, load balancers | Not a typical direct source | Suitable when provider emits metrics |
| Long-term business history | Reporting DB/warehouse per retention policy | Depends on metric retention and granularity |
| Fast refresh, many panels | Must avoid overloading transactional DBs | Watch rate limits/quotas/costs |
| Query language | DBMS-specific SQL | Builder/API/KQL or plugin-specific syntax |

A data source appearing in Grafana documentation **does not guarantee** the plugin is installed in your system or compatible with your current version, edition, authentication setup, licensing, and network.

---

## 4. Connecting SQL Databases

Grafana supports popular SQL data sources such as **PostgreSQL, MySQL, and Microsoft SQL Server**. Other warehouses or SQL products may require dedicated plugins. The query examples below use **PostgreSQL**; macros and SQL syntax differ across DBMSs.

### 4.1. Pre-Configuration Checklist

| Item | Example | Check |
| --- | --- | --- |
| Host/port | `pg-reporting.internal:5432` | Reachable **from the Grafana host/container**, not just a laptop |
| Database | `commerce_reporting` | Correct environment, database name, and schema |
| Account | `grafana_reader` | `SELECT`-only on required tables/views |
| Transport | TLS per policy | Valid CA, hostname, certificate |
| Network | Grafana egress to 5432 | DNS, security groups, network policies |
| Performance | Index on time/filters, row limits | Does not overload transactional DB |
| Data semantics | `created_at` is a timestamp | Timezone, freshness, correct business milestone |

**Safety rule:** Create a dedicated read-only account for Grafana. Do not use a superuser (`postgres`, `root`, etc.), and do not grant `INSERT`/`UPDATE`/`DELETE`/DDL unless truly necessary. Prefer a reporting database or read replica for heavy queries.

### 4.2. Adding the Data Source

In the Grafana UI, typically navigate to **Connections → Data sources → Add new data source**; menu names may vary by version/permissions.

1. Select **PostgreSQL** or the appropriate SQL data source.
2. Fill in host/port, database, username, authentication mechanism, and secret.
3. Configure TLS; verify certificate/hostname checking per policy.
4. Set connection pool/timeout options if supported by the plugin and needed.
5. Run **Save & test** or the equivalent connection test action.
6. Open **Explore**, select the SQL data source, and run a small query over a time window known to contain data.

**Save & test passing does not mean every query will succeed.** You still need to verify schemas, `SELECT` grants, timestamp types, variable interpolation, and execution cost.

### 4.3. Example Dataset

Suppose an `orders` table in a PostgreSQL reporting database has the following schema:

| Column | Example type | Meaning |
| --- | --- | --- |
| `id` | `bigint` | Internal order ID |
| `created_at` | `timestamptz` | Order creation timestamp |
| `status` | `text` | `paid`, `failed`, `pending` |
| `region` | `text` | Business region |
| `total_amount` | `numeric` | Transaction value |

This is an **illustrative schema**, not a schema created by Grafana; adapt queries to match your actual database.

### 4.4. Time Series: Counting Orders per 5 Minutes

In the PostgreSQL query editor, choose SQL code mode and **Format: Time series**:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed_orders,
  COUNT(*) AS total_orders
FROM orders
WHERE $__timeFilter(created_at)
GROUP BY 1
ORDER BY 1;
```

- `$__timeFilter(created_at)` expands the time condition from the dashboard's time picker.
- `$__timeGroupAlias(created_at, '5m')` creates 5-minute buckets and aliases the time column.
- `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` counts failed rows, while `COUNT(*)` is the total rows in the bucket.
- `GROUP BY 1` groups by the first column, and `ORDER BY 1` sorts chronologically.

Grafana can plot two series: `failed_orders` and `total_orders`. For a ratio, you can use `100.0 * SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)` or an appropriate transformation per bucket.

**Distinguish the definition:** The result is the number of orders created in each 5-minute bucket **that currently have** a failed status. If you want to know "when payment failures **occurred**", you need a `failed_at` column or a separate event table. `created_at` is no substitute for the failure event's timestamp. This is a critical semantic difference when comparing with HTTP 5xx metrics.

The macros above illustrate the **PostgreSQL data source**. Do not assume macro syntax and expansion behave identically in MySQL, SQL Server, or other plugins.

### 4.5. Table: Viewing Records Within the Time Range

Select **Format: Table**:

```sql
SELECT
  id,
  created_at,
  region,
  status,
  total_amount
FROM orders
WHERE $__timeFilter(created_at)
  AND status = 'failed'
ORDER BY created_at DESC
LIMIT 100;
```

`LIMIT 100` works well for inspecting sample details, **not as a denominator** for total error counts. Avoid exposing PII columns or sensitive payment details without legitimate need and authorization.

### 4.6. Dashboard Variables for SQL

Example `region` variable queried from the same PostgreSQL data source:

```sql
SELECT DISTINCT region
FROM orders
WHERE region IS NOT NULL
ORDER BY region;
```

If **Multi-value** is enabled on the variable, you can use SQL-oriented interpolation formatting:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  COUNT(*) AS failed_orders
FROM orders
WHERE $__timeFilter(created_at)
  AND status = 'failed'
  AND region IN (${region:sqlstring})
GROUP BY 1
ORDER BY 1;
```

In this example, `${region:sqlstring}` is **Grafana variable interpolation** with the `sqlstring` format, properly quoting/escaping region values for a SQL list. **Variables are not an authorization layer**; the source account must still be read-only and queries controlled. Check the **Include All** option: a custom All value of `*` does not automatically become a valid `IN (...)` clause.

### 4.7. Keeping Dashboards from Overloading the Database

A 10-panel dashboard refreshing every 5 seconds for multiple viewers can generate considerable query volume:

- Add `WHERE` filters on time range and selective columns.
- Add appropriate indexes on reporting systems and inspect execution plans when possible.
- Use read replicas, aggregate views/materialized views, warehouses, or precomputed metrics for large tables.
- Set refresh intervals proportional to data freshness: an hourly-updated table does not need 5-second polling.
- Limit rows and time ranges; avoid `SELECT *` against large tables.
- Check query timeouts, connection limits, and concurrent users.
- If using query caching, document acceptable data staleness.

**Never run heavy ad-hoc queries on production just to test a dashboard.** An incident dashboard should stay lightweight enough to open even while the system is under stress.

---

## 5. Adding Cloud Service Data Sources

Cloud providers typically offer monitoring services containing metrics/logs for managed resources that you have not yet exported to Prometheus or Loki. Grafana can connect using the appropriate plugin and identity.

### 5.1. Amazon CloudWatch

**When to use:** You need metrics for AWS RDS, Application Load Balancers, Lambda, queues, or other services. The CloudWatch data source also supports certain CloudWatch Logs queries, including Logs Insights depending on plugin capabilities.

**Steps:**

1. Identify the target **AWS account, region, service, and resource**.
2. Prefer **IAM roles/temporary credentials** attached to the Grafana runtime environment where supported; avoid long-lived access keys when a better option exists.
3. Grant **least-privilege read permissions**, noting that CloudWatch metrics permissions differ from CloudWatch Logs permissions.
4. Add the **CloudWatch** data source and configure authentication, default region, and cross-account roles if needed.
5. Open Explore/panel and pick **Namespace → Metric → Dimensions → Statistic → Period**, matching the actual resource.
6. If querying Logs Insights, check log group, region, time range, permissions, and query cost.

Example: plot `CPUUtilization` and `DatabaseConnections` for an RDS instance. Pick the exact `DBInstanceIdentifier`, region, and period; not every resource emits the same metrics.

**Common mistakes:** confusing `Sum` with `Average`, picking wrong dimensions, expired metric retention, missing IAM permissions, API throttling, or overly broad log queries driving up cost.

### 5.2. Azure Monitor / Log Analytics

**When to use:** You need Azure Monitor Metrics for VMs, App Service, Azure SQL, etc., or logs stored in a Log Analytics workspace.

1. Identify the **tenant, subscription, resource, and workspace**.
2. Use a service principal/managed identity or another method supported by Grafana/the plugin.
3. Assign read permissions at the right scope; resource permissions and workspace permissions can differ.
4. Add the **Azure Monitor** data source and configure authentication and subscription.
5. Test Metrics queries or Azure Monitor Logs queries using **Kusto Query Language (KQL)** where appropriate.

KQL operates on the workspace schema, typically using a timestamp like `TimeGenerated`; table and column names vary by log source. Seeing resource metrics **does not prove logs are being shipped**: diagnostic settings/ingestion to the workspace must be enabled where required.

### 5.3. Google Cloud Monitoring

**When to use:** You need metrics from Google Compute Engine, GKE, Cloud SQL, or metric-emitting Google Cloud services.

1. Identify the **project**, metric type, monitored resource type, and labels.
2. Choose the appropriate identity method: service account/workload identity or a mechanism compatible with the plugin/deployment.
3. Grant monitoring read permissions at the right project/scope.
4. Add the **Google Cloud Monitoring** data source, configure project/auth, and test a query.
5. Select the exact metric, alignment period, per-series alignment, and aggregation.

Do not compare two `cpu` lines simply because their names look similar; inspect **unit, statistic, resource labels, alignment, and aggregation conditions**. Reading Cloud Logging, BigQuery, or other Google services depends on specific plugins/sources; do not assume one plugin queries all GCP data.

### 5.4. SQL Warehouses and Other Plugins

BigQuery, Snowflake, Athena, Azure Data Explorer, or other SaaS platforms can be integrated via appropriate plugins. However, each plugin carries its own **installation, edition/licensing, authentication, region, and network requirements**. Standardize dashboards only after confirming the plugin is available and can be provisioned, version-controlled, and operated in your organization's environment.

---

## 6. Designing Multi-Data-Source Dashboards

Example investigation screen for `checkout-api`:

| Panel | Data source | Question |
| --- | --- | --- |
| HTTP 5xx rate (%) | Prometheus | Technical impact level and onset time |
| Failed orders / 5 min | PostgreSQL reporting | Business impact on orders |
| RDS DatabaseConnections | CloudWatch | Did DB connections change around the same time? |
| Payment timeout logs | Loki | What specific error messages were logged? |
| Link to request trace | Tempo | Did connection wait or SQL execution cause the slowdown? |

A sensible layout flows from **symptom → impact → infrastructure hypothesis → logs/traces confirming the mechanism**. Panels can share time ranges and variables, while avoiding false conclusions caused by differing metric semantics.

### 6.1. Aligning Time and Scope

Prometheus might compute `rate(...[5m])` by scrape time; SQL uses `created_at` when the row was inserted; CloudWatch metrics have **period and publication delay**. When all three charts spike at 10:05, still verify:

- Are the timestamps the same kind: event time, ingestion time, `created_at`, `failed_at`?
- Do timestamps share the same timezone/UTC and resolution?
- Is the SQL `region` a business region or an AWS region?
- Do they represent the same subset of requests/customers/instances?
- Is there replication lag, batch processing, or missing data?

**Temporal correlation does not prove causation.** If HTTP 500s rise alongside DatabaseConnections, DB saturation might be causing errors, retries might be driving up connections, or traffic surge might be the shared cause.

### 6.2. Denominators Must Be Meaningful

The count of failed orders does not equal the count of HTTP 500s: one order may involve multiple API requests/retries; an HTTP error might not create an order; an order may fail for business reasons. When computing ratios, state **numerator, denominator, timestamp, and status**.

Use explicit panel titles, such as **"Orders currently failed, grouped by created_at"** rather than `Failed orders per 5m` if the query does not actually group by failure time.

### 6.3. Variables and Transformations

Grafana variables like `environment`, `service`, and `region` help preserve context. **Interpolation syntax depends on the data source**—for example, SQL `${region:sqlstring}` is not the same as filtering a CloudWatch dimension or KQL. If SQL region lists differ from cloud regions, build a mapping table.

Transformations can join/rename/reduce data frames, though unaligned timestamps and missing values can skew results. For large datasets or complex joins, prefer handling them close to the source (SQL view, warehouse, pipeline) rather than making Grafana perform full ETL.

### 6.4. Linking Signals

From an error graph, open Explore on Loki scoped by service/time range; from a log with `trace_id` or an exemplar carrying trace info, link to Tempo. SQL tables can add business impact via business keys or authorized drill-down URLs. **Grafana does not generate correlation IDs if the application has not recorded them**, and it cannot guarantee a one-to-one mapping between a SQL row and a trace without a linking key.

---

## 7. Security and Provisioning

### 7.1. Least-Privilege Access Control

**SQL:** Dedicated account with `SELECT`-only access on reporting schemas/views. Consider row-level security/masking when business data has access partitions. Never allow Grafana users to execute writes through the SQL data source credentials.

**Cloud:** Use an IAM role/managed identity/service account with minimal permissions at the right scope. Keep metrics and logs permissions separated where applicable. Never grant admin roles just to let a panel display data.

**Grafana:** Manage team/folder/dashboard/data source permissions according to your edition's capabilities. **Hiding a panel does not replace source-level permissions**: if the data source identity can read sensitive data, anyone authorized to query that data source can access data outside the panel.

**Secrets and TLS:** Use a secret store or secure injection—do not commit real passwords/API keys; enable TLS and validate certificates/hostnames; monitor rotation and permission expiration. Avoid leaking sensitive data into dashboard URLs, query text, labels, or screenshots.

### 7.2. Provisioning a PostgreSQL Data Source

Data sources can be managed via YAML configuration and IaC, keeping connections consistent across environments. Illustrative example:

```yaml
apiVersion: 1

datasources:
  - name: Orders Reporting
    uid: orders-reporting-pg
    type: postgres
    access: proxy
    url: pg-reporting.internal:5432
    user: grafana_reader
    jsonData:
      database: commerce_reporting
      sslmode: require
    secureJsonData:
      password: $GRAFANA_ORDERS_DB_PASSWORD
```

`GRAFANA_ORDERS_DB_PASSWORD` is a **securely injected environment variable** for Grafana, not a real password stored in the repository. Verify provisioning/secret interpolation syntax for your Grafana version. `secureJsonData` only marks sensitive fields for Grafana to handle securely; if a real password is put straight into the YAML file, **the file still contains a plaintext secret** and must be protected.

A stable `uid` lets dashboards reference the right source across deployments. Provisioning can overwrite manual edits when reapplied, so maintain a clear source of truth. YAML provisioning **neither grants SQL permissions nor opens firewalls**; both must still be configured on the backend.

### 7.3. Keeping Dashboards Stable Under Load

| Issue | Symptom | Mitigation |
| --- | --- | --- |
| SQL full table scan | DB CPU spikes, panel timeouts | Indexing, time-range filters, read replicas, aggregation |
| Cloud API quota | Throttling, intermittent panel failures | Reduce refresh rate, limit dimensions/queries, check quotas |
| Overly broad cloud logs | Slow queries/high costs | Scope to specific log groups/workspaces and narrow time ranges |
| Expired token/secret | Auth fails after some time | Workload identity/automated rotation where supported |
| Delayed fresh data | Cloud/SQL lags behind Prometheus | Document freshness and eventual consistency |
| Missing permissions | Metrics show up while logs are empty | Verify permissions per feature and scope |

---

## 8. Common Connection Issues

| Symptom | What to check |
| --- | --- |
| SQL `connection refused` or timeout | Host, port, DNS, firewall **from the Grafana host**, not just a personal laptop |
| SQL authentication failed | Username, secret, account, database grants, rotation |
| Save & test OK, yet queries fail | `SELECT` on right schema, table/column names, SQL dialect, query macros |
| SQL Time series empty | Time range, timezone, timestamp type, `time` column, generated SQL |
| Slow SQL queries | Index/plan, filters, row count, connection limits, refresh rate |
| Cloud data source 403/401 | IAM/service principal, account/project/subscription/workspace scope |
| Missing cloud metrics | Wrong region, resource, namespace, dimensions, period, retention, or unemitted metric |
| Missing cloud logs | Log group/workspace, log permissions, ingestion/diagnostic settings |
| Panels from different sources misaligned | Event time vs. ingestion time, sampling, batch delay, timezone, alignment |

When needed, use Grafana's **Query Inspector** or corresponding diagnostics to inspect generated queries and returned errors; protect values that may contain sensitive data.

**Investigation sequence:** (1) verify the right data source is selected, (2) check connection/auth, (3) run a minimal query, (4) check time range and source metadata, (5) inspect permissions, network, quotas, and performance.

---

## 9. Lab Exercise: Linking Business Data to an Incident

**Scenario:** From 10:00–10:30, the Prometheus dashboard shows `checkout-api` HTTP 5xx spiking. Orders are stored in PostgreSQL; the managed database runs on AWS (or an equivalent cloud).

**Part A — PostgreSQL**

1. Create/select a **read-only** SQL data source pointing to the reporting database.
2. In Explore, query `orders` in 5-minute buckets using `$__timeFilter`.
3. Create an **Orders currently failed by creation time** panel and state its exact definition.
4. Test a Table query with `LIMIT 100`, without treating sample rows as total order counts.
5. If `failed_at` or a status history table exists, add a count by **failure timestamp** and compare.

**Part B — Cloud Monitoring**

1. Add the cloud data source and identify the exact account/project, region, and resource.
2. Pick available connection, CPU, or I/O metrics, noting statistic/period/unit.
3. Align the time range with SQL/Prometheus and account for publication delay.
4. If no data appears, check permissions/metric availability rather than assuming the cloud service is healthy.

**Part C — Conclusion**

1. Use Loki/Tempo to inspect timeout logs and slow spans.
2. Propose **two hypotheses**: DB overload; application connection pool too small.
3. Identify signals distinguishing them: DB connection count, pool wait time, SQL execution duration, config diff.
4. Write a brief report on business impact, available/missing evidence, and next verification steps.

**Pass Criteria:** SQL panel with accurate timestamp semantics, cloud panel on the right resource, least-privilege read permissions configured, clear distinction between technical metrics and business records, and no causal claims made solely from two correlated graphs.

---

## 10. Self-Check Questions

**1.** Why should a read replica or reporting DB be preferred for dashboards aggregating order data?

**2.** SQL Save & test succeeds, yet the panel shows "No data". Name four possible causes.

**3.** HTTP 500s, failed orders, and DB connections all rose at 10:05. Does that prove the DB caused checkout failures?

**4.** CloudWatch metrics display cleanly, yet Logs Insights cannot be queried. Can you conclude there are no logs?

**5.** Can a PostgreSQL `region` variable be used directly as a CloudWatch region?

**Reference Answers:**

1. Separates analytical workloads from transactional workloads, limiting locks/load/latency impact on production. Read replicas may lag in replication, so freshness should be noted.
2. Wrong time range or timezone; wrong timestamp/column; variable filtering out all data; table actually empty/different schema; missing `SELECT` grant; Time series format or alias misconfigured.
3. **Not yet.** That is correlation. You must check chronological order, mechanisms in logs/traces, confounding variables, and alternative hypotheses.
4. **No.** Log permissions may be missing, region/log group may be wrong, ingestion may not be configured, or query conditions may be incorrect.
5. **Not necessarily.** Business regions may differ from AWS regions. Data mapping and plugin-specific interpolation syntax are required.

---

## 11. Summary and Further Reading

Adding SQL/cloud sources to Grafana helps when investigative questions extend beyond application metrics, logs, and traces: requiring **business impact in databases** or **managed service state** published by the cloud provider. A sound data source requires **the right target, least privilege, bounded queries, and clear metric definitions**. Supplementary panels help test hypotheses better alongside Explore, variables, transformations, and links, while conclusions must account for timestamps, coverage, denominators, and failure mechanisms.

Official documentation:

- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/)
- [Grafana — PostgreSQL query editor/macros](https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/)
- [Grafana — MySQL data source](https://grafana.com/docs/grafana/latest/datasources/mysql/)
- [Grafana — Microsoft SQL Server](https://grafana.com/docs/grafana/latest/datasources/mssql/)
- [Grafana — Amazon CloudWatch](https://grafana.com/docs/grafana/latest/datasources/aws-cloudwatch/)
- [Grafana — Azure Monitor](https://grafana.com/docs/grafana/latest/datasources/azure-monitor/)
- [Grafana — Google Cloud Monitoring](https://grafana.com/docs/grafana/latest/datasources/google-cloud-monitoring/)
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/)
