# Distinguishing Inner Join, Outer Join, and Missing Data

A Grafana dashboard displays a system status table containing **requests/second** and **HTTP 5xx errors/second** by service. After adding a **Join by field** transformation, the `checkout` service suddenly vanishes from the table. Meanwhile, Prometheus is still recording traffic for checkout, and the on-call engineer is investigating a critical incident.

What happened? Most likely, the two queries do not share the same key set: the traffic query returns `checkout`, whereas the error query returns no series for `checkout` in the selected range. With an **Inner Join**, Grafana keeps only keys present on **both sides**, causing the checkout row to be dropped. With an **Outer Join**, the checkout row can remain visible, but its error field becomes **null**. Both outcomes are logical, yet without understanding them, viewers will mistake a **dropped row** for a **non-existent service** or mistake **missing error data** for **0 errors**.

This lesson belongs to the **Data Joining and Calculations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, learners build Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; and use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to investigate system incidents. The focus here is **choosing the right join and accurately interpreting missing data**, not merely building a pretty table.

> **Principle:** Inner Join answers “which keys match across sources?”, whereas Outer Join helps reveal “which keys exist in at least one source?”. Having a field lack a value after joining **does not mean** its value is 0.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **join key**, **cardinality**, **Inner Join**, **Outer Join**, and why matching keys differs from semantically matching data.
2. Predict accurately **which rows are kept**, which are dropped, and which fields become **null** on example tables.
3. Distinguish **Outer join for Time series** from **Outer join for tabular data** in Grafana's **Join by field** transformation, where supported by the current version.
4. Identify three distinct cases: **valid zero**, **post-join null**, and **query returning no series**; and avoid treating query errors as zero.
5. Check **timestamp alignment**, timezone, query step, labels, and time in metric joins.
6. Detect **one-to-many or many-to-many joins** that multiply rows and corrupt sums; determine each metric's level before joining.
7. Join data within the proper scope when using Prometheus, Loki, Tempo, or compatible SQL/API sources; never confuse log/span counts with request counts.
8. Use **Explore, Query inspector, Inspect → Data**, and per-transformation debugging to validate output.
9. Weigh when to **push joins/calculations down to the backend** instead of performing them in the panel.
10. Verify dashboards after Save, reload, variable changes, and provisioning.

## 2. Input Structure: A Join Requires at Least Two Datasets

Suppose Query A returns **request rate** by service:

**Table A — Request rate**

| service | requests_per_second |
|---|---:|
| checkout | 100 |
| payment | 80 |
| inventory | 50 |

Query B returns **HTTP 5xx error rate** by service:

**Table B — Error rate**

| service | errors_per_second |
|---|---:|
| checkout | 2 |
| inventory | 5 |
| notification | 1 |

Both tables use the `service` column as the key. However, the key sets differ:

```text
Keys(A) = {checkout, payment, inventory}
Keys(B) = {checkout, inventory, notification}

Intersection = {checkout, inventory}
Union = {checkout, payment, inventory, notification}
```

**Inner Join** operates on the **intersection** of the two key sets. **Full Outer Join** operates on the **union** of the two key sets, filling null into fields that lack a corresponding record.

Do not read these two tables as “A is the right service list and B is the wrong service list.” They are simply two observation sets that may differ in filters, retention, labels, and counting rules.

### 2.1. What Role Does the Join Key Play?

A join key is one or more fields used to decide whether rows belong to the same entity or point in time.

Examples:

| Key | Use Case | Risk |
|---|---|---|
| `service` | One row per service within the same environment | Service name collisions across clusters/tenants |
| `environment + service` | One row per service per environment | Missing either key during join |
| `cluster + namespace + pod` | Combining pod-level telemetry | Pod restarts/IDs change; names are ephemeral |
| `Time` | Two series with the same evaluation points | Timestamps offset by a few seconds produce nulls |
| `Time + service` | Multiple services across the same timestamps | Joining on Time alone can multiply rows |
| `trace_id` | Joining logs and trace metadata for the same trace | One trace has multiple log lines/spans, prone to 1-n join |

The key **must describe the right observation unit**. Having both tables share a field named `service` does not guarantee they share the same cluster, tenant, or definition.

### 2.2. Choose the Level Before Choosing the Join

A `requests_per_second` metric may be at the **service** level, while health status is at the **pod** level. Joining on `service` without defining the desired result can repeat RPS across pods. Answer these questions:

- Is a final row a **service**, **pod**, **request**, **log line**, or **timestamp/service**?
- Are keys **unique** on each side?
- Do the metrics share the same time range, labels, and units?
- Does any service return no data on one side?
- Will **Group by / Sum / Reduce** be used after the join?

A syntactically valid join at the wrong observation level can produce wrong numbers without Grafana raising any error.

## 3. Inner Join: Keeps Only Keys Matching on Both Sides

With A and B from Section 2, an **Inner Join on `service`** produces:

| service | requests_per_second | errors_per_second |
|---|---:|---:|
| checkout | 100 | 2 |
| inventory | 50 | 5 |

Explanation:

- `checkout` is in both A and B ⇒ **kept**.
- `inventory` is in both A and B ⇒ **kept**.
- `payment` is only in A ⇒ **dropped**.
- `notification` is only in B ⇒ **dropped**.

Do not conclude “payment has no requests” or “notification has no errors.” Those two rows simply **did not qualify to appear in the Inner Join result under the chosen key**.

### 3.1. When Is Inner Join Appropriate?

Inner Join can be appropriate when:

- The question applies strictly to **entities present in both sources**.
- You want to combine two metrics and **do not want to keep rows missing one metric**.
- You have verified that **absence on one side** is a case that business logic requires excluding.
- The table feeds a calculation that can only run when both numerator and denominator are present, and exclusions are **intentional and transparently documented**.

Example of an accurate title: **“Services with both request rate and error rate observed in the selected range”**.

### 3.2. When Is Inner Join Dangerous?

Inner Join is unsuitable when you intend the dashboard to be a **complete list of running services**. If Query B has no series for a service with zero errors or broken instrumentation, an Inner Join can **hide that service**.

Another mistake is using the row count of an Inner Join table as the **total number of active services**. It is only the **number of services in the intersection of those query results**.

### 3.3. Visual Representation

```mermaid
flowchart TD
    A["A: checkout, payment, inventory"] --> J{"Inner Join on service"}
    B["B: checkout, inventory, notification"] --> J
    J --> C["Output: checkout, inventory"]
    C --> D["payment and notification do not appear"]
```

## 4. Outer Join: Keeps Unmatched Rows and Surfaces Missing Parts

A **Full Outer Join on `service`** on the same data:

| service | requests_per_second | errors_per_second |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | **null** |
| inventory | 50 | 5 |
| notification | **null** | 1 |

The table has **four rows**, the union of keys from A and B.

- `payment` still has RPS=80, but Query B **has no matching result**.
- `notification` still has errors/s=1, but Query A **has no matching result**.

Here **null is not a symbol for “has errors” or “no errors.”** It merely indicates there was no value from the corresponding side of the join for that key.

### 4.1. Advantages During System Investigation

Outer Join exposes **data coverage**:

- A service has traffic metrics but no error metrics.
- A service has error logs but lacks an application request metric.
- A target exists in inventory but has no scrape data.
- At the same timestamp, one query returns no sample.
- A service/label is visible in only one source.

It is useful for **coverage reconciliation** tables and spotting missing sources instead of letting Inner Join erase anomalous rows.

### 4.2. Outer Join Does Not Mean All Data Is Correct

A table with more rows is **not necessarily better** if:

- A key is spelled differently across two sources (`checkout` vs. `checkout-api`).
- The same service name across two tenants gets merged.
- Query A and B use different time ranges.
- A non-unique key causes row multiplication.
- A dashboard variable makes only one query filter production while the other pulls staging.
- One side genuinely lacks data due to broken instrumentation.

Outer Join reveals **mismatches**, but you still must distinguish **legitimately absent records** from **wrong keys/labels**.

## 5. Summary Comparison: Inner vs. Outer

| Criterion | Inner Join | Full Outer Join |
|---|---|---|
| Keeps keys present on **both** sides | Yes | Yes |
| Keeps keys only in A | No | Yes, field B is null |
| Keeps keys only in B | No | Yes, field A is null |
| Can hide a service missing one metric | **Yes** | Less likely, as the row remains inspectable |
| Prone to nulls from missing counterpart | Not from unmatched keys, though source fields may still be null | **Yes** |
| Suitable for coverage tables | Not the primary choice | Often helpful |
| Suitable for calculations needing both metrics | Possible | Requires deliberate null handling |
| Automatically knows null means zero? | No | No |
| Automatically fixes wrong timestamps/labels? | No | No |
| Automatically prevents 1-n joins? | No | No |

### 5.1. SQL Also Has Left/Right Join

In SQL, **LEFT JOIN** keeps all keys on the left side, **RIGHT JOIN** keeps the right side, and **FULL OUTER JOIN** keeps both. These are helpful concepts for understanding joins.

However, **Grafana Join by field does not necessarily provide every SQL LEFT/RIGHT variant separately** in all versions. Common Grafana UI modes include **Inner**, **Outer (time series)**, and **Outer (tabular)**. Select from the modes actually present and inspect the result rather than assuming every SQL option appears in the panel editor.

If the business requirement is strictly **“all services in inventory even if metrics are missing in both sources”**, you may need to build a **base table (universe) from inventory** and perform an intentional join in the backend/SQL source; an Outer Join between A and B **cannot manufacture a service absent from both A and B**.

## 6. Distinguishing Missing Data from Zero

When a post-Outer Join table contains:

| service | rps | error_rps |
|---|---:|---:|
| checkout | 100 | 0 |
| payment | 80 | null |
| inventory | null | 2 |

Three different situations:

1. **checkout.error_rps = 0:** a numeric value of **0 was returned**. If instrumentation and the query are valid, this can be evidence of 0 errors/second in the observed set/window.
2. **payment.error_rps = null:** missing B value matching `payment`. Unknown whether errors are 0 or the query lacked a series, missed a label, timed out, lacked permissions, or lacked instrumentation.
3. **inventory.rps = null:** missing A value. Do not calculate an error ratio `2/null` as a meaningful percentage.

**Do not replace all nulls with 0** just because you do not want blank cells in the Table.

### 6.1. Five States to Keep Separate

| State | Evidence | Treat as 0 Automatically? |
|---|---|---|
| **Valid 0 value** | Query returns numeric field equal to 0 | Is 0 per query definition |
| **Null value** | Field exists but lacks a value | **No** |
| **No series/row** | Query returns no corresponding record | **No**, investigate why |
| **Query error** | Backend timeout, syntax error, or insufficient permissions | **No**, data has no trustworthy result |
| **Late data** | One side has not finished ingesting for the same interval | **No**, needs lag/refresh cycle |

The same visual “blank” can stem from five different causes. Investigate the source before setting value mappings.

### 6.2. Missing Is Not Healthy

If a Stat panel after a join takes `null`, maps it to 0%, and colors it green, viewers may assume **there are no errors**, while the metric pipeline is actually down.

Safe presentation practices:

- Display **No data** or null cells distinctly.
- Allow drill-down to an ingestion/scrape health panel.
- If a justified zero-fill rule exists, **document its conditions** and test independently.
- For Alerting, configure explicit **No Data/Error** policies; a panel transformation does not automatically create an alert rule.

### 6.3. Example: Why 0/0 Is Not 0%

Suppose you compute:

\[
\text{error ratio (\%)}=100\times\frac{\text{error\_rps}}{\text{request\_rps}}.
\]

| request_rps | error_rps | Result |
|---:|---:|---|
| 100 | 2 | 2% |
| 80 | 0 | 0% if both are valid values in the same scope |
| 80 | null | **Undefined from available data** |
| 0 | 0 | **Undefined** because denominator is 0 |
| null | 2 | **Undefined** |
| 100 | 200 | Anomalous 200%; check units, counting sets, and duplication |

Do not apply a “Replace null with 0” transformation across the whole table and compute ratios without proving the conditions are valid.

## 7. Outer Join in Grafana: Time Series vs. Tabular Differ

In **Transformations → Join by field**, Grafana supports multiple join modes depending on version and data type. Common names include:

- **Inner**: keeps records with matching keys.
- **Outer (time series)**: joins timestamps; retains points not present in every series.
- **Outer (tabular)**: joins tabular data by field; retains unmatched rows.

**Note:** display names, field options, and output shapes can vary by Grafana version, data source plugin, and frame type. Use your instance's Inspect Data output to confirm rather than assuming direct SQL behavior.

### 7.1. Tabular Inner Join

Source with one record per service:

```text
A: [service, rps]
B: [service, error_rps]

Join by field:
  Field = service
  Mode  = Inner
```

Output contains services **present in both** sets.

### 7.2. Tabular Outer Join

```text
A: [service, rps]
B: [service, error_rps]

Join by field:
  Field = service
  Mode  = Outer (tabular)
```

Output retains services present on only one side, with the missing field set to null per the corresponding semantics.

Do not confuse tabular mode with outer time series if the data is an Instant query table without a meaningful time field.

### 7.3. Time Series Outer Join

Sources:

**Query A**

| Time | rps |
|---|---:|
| 10:00 | 100 |
| 10:05 | 80 |
| 10:10 | 70 |

**Query B**

| Time | error_rps |
|---|---:|
| 10:00 | 2 |
| 10:06 | 4 |
| 10:10 | 1 |

**Inner Join by Time:**

| Time | rps | error_rps |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:10 | 70 | 1 |

**Outer Join by Time:**

| Time | rps | error_rps |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:05 | 80 | null |
| 10:06 | null | 4 |
| 10:10 | 70 | 1 |

Point 10:05 in A **does not automatically match** point 10:06 in B. Outer Join must not be understood as “find nearest sample” or “automatically interpolate sensible data.”

### 7.4. When Query Steps Do Not Match

Prometheus Query A has a 30s step; Loki metric query B has a 1m step; or two backends begin evaluation at different timestamps. In this case:

- Inner Join on Time can drastically reduce the number of common points.
- Outer Join produces many timestamps with null on the counterpart side.
- A Calculate step immediately after joining may return mostly nulls.
- Values after “Fill previous” or “Connect null” can create the **illusion of continuous data** if no freshness limit is enforced.

**Prioritize checking query step, time range, timestamp alignment, and window nature** before adding transformations to patch gaps.

### 7.5. A Continuous Graph Line Does Not Guarantee Continuous Data

A Time series panel has options to connect nulls or span gaps. That is a display choice; it does not prove the metric was measured continuously. When an Outer Join exposes gaps, the on-call engineer should be able to see them rather than hiding them with infinite line connection.

## 8. How Do Resolution and Time Windows Affect Joins?

A time series point may be the result of aggregating over a **lookback window**.

Prometheus example:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

The value at 10:05 represents a rate estimate based on **counter samples in the five minutes preceding 10:05**, not a single request occurring exactly at 10:05.

In Loki:

```logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "timeout" [5m]
  )
)
```

The value at 10:05 is the **number of matching log lines in the five minutes preceding 10:05**, not requests/s throughput. Two queries may match timestamps yet **still not yield numbers that can be divided directly**.

### 8.1. Matching Timestamps Differs from Matching Semantics

A post-join table:

| Time | HTTP RPS | Timeout log lines/5m |
|---|---:|---:|
| 10:05 | 120 | 18 |

Can be a helpful observational table. However, the formula `18 / 120 = 15%` has **mismatched units**: the numerator is log lines/5m and the denominator is requests/s. Moreover, a single request can emit multiple log lines.

When you want a request error ratio, use **error request counters** and total requests with the same definition from Prometheus, or a compatible metric proven to count per request.

### 8.2. Rate and Count Cannot Be Substituted via Rename

| Expression | Quantity | Unit |
|---|---|---|
| `rate(counter[5m])` | Estimated counter increase rate | Units/second |
| `increase(counter[1h])` | Estimated counter increase over interval | Units |
| `count_over_time(logs[5m])` | Matching log lines in window | Log lines/5m |
| `rate(logs[5m])` | Matching log lines rate | Log lines/second |

You cannot rename `log_count_5m` to `error_rps` or set its unit to requests/s in a field override to give the join a new meaning.

### 8.3. Avoid Overly Sparse Sampling on One Side

If p95 latency is evaluated once every 5 minutes while request RPS is evaluated every 15 seconds, an Outer Join can generate many nulls in the p95 column. Consider:

- Do the two series really need to be joined at every timestamp?
- Can you show **two separate Time series** with window annotations?
- Can both metrics be queried with the same appropriate evaluation step?
- Should they be reduced to **one value per service** for an investigation table instead of joining every point?
- If resampling/aggregation is used, are its error margin and semantics documented?

No transformation can automatically turn heterogeneous windows into uniform data when business rules are unclear.

## 9. Join by Time or by Service?

A common problem: two Prometheus queries both return multiple services and multiple timestamps.

Query A:

| Time | service | rps |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 80 |

Query B:

| Time | service | error_rps |
|---|---|---:|
| 10:00 | checkout | 2 |
| 10:00 | payment | 1 |

If you join only on **Time**, at 10:00 there are two rows from A and two rows from B. With a typical tabular join on Time, **four pairs** can be created:

```text
checkout RPS 100 — checkout errors 2    (correct)
checkout RPS 100 — payment errors 1     (wrong)
payment  RPS 80  — checkout errors 2    (wrong)
payment  RPS 80  — payment errors 1     (correct)
```

This is a **many-to-many join bug because the key lacks service**.

### 9.1. A Sufficiently Specific Join Key Is Needed

The observation unit is **(Time, service)**. Therefore, joining accurately requires both elements.

Grafana Join by field may let you pick **one field** as the key in a given mode; do not assume the UI supports multi-field combinations like SQL across all versions. Solutions include:

- **Compute both quantities in the same backend query** if possible.
- Use **Join by labels** or transformations suited to the shape/labels when supported.
- Create a composite key **(Time, service)** in the backend/intermediate table when logic is clear.
- Normalize queries and frames into a shape per service/series before joining on Time.
- Use a **SQL/API backend** with multi-key JOINs when requirements are complex.
- Split into separate panels if joining adds no operational value.

**Do not join solely on Time on a table containing multiple services and compute a ratio** without proving all resulting pairs belong to the same service.

### 9.2. When Environment/Cluster Disambiguation Is Required

The same `service=checkout` can exist in:

```text
environment=production, cluster=cluster-a
environment=staging,    cluster=cluster-test
```

Joining on service while omitting environment/cluster mixes different scopes. The minimum logical key may be **environment + cluster + service**, sometimes requiring tenant/namespace as well.

Before designing transformations, establish an **identity contract**: do the two sources use `service`, `service_name`, or `resource.service.name`, and are they truly equivalent?

## 10. One-to-Many Join: Why Metric Totals Can Double

Suppose Query A returns service-level RPS:

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 60 |

Query B returns pod status:

| service | pod | ready |
|---|---|---|
| checkout | checkout-a | true |
| checkout | checkout-b | true |
| payment | payment-a | true |

Joining on `service` can produce:

| service | rps | pod | ready |
|---|---:|---|---|
| checkout | 100 | checkout-a | true |
| checkout | 100 | checkout-b | true |
| payment | 60 | payment-a | true |

If a subsequent transformation runs **Group by service / Sum rps**, checkout becomes **200 RPS**. Yet the source query only measured **100 RPS at the service level**.

### 10.1. Reading Cardinality Before and After

| Side A per key | Side B per key | Possible Matched Pairs | Meaning |
|---:|---:|---:|---|
| 1 | 1 | 1 | One-to-one, usually easy to verify |
| 1 | 2 | 2 | One-to-many, A's value is repeated |
| 3 | 2 | 6 | Many-to-many, high duplication risk |
| 1 | 0 | 0 Inner; 1 unmatched in Full Outer | Missing B side |
| 0 | 2 | 0 Inner; 2 unmatched in Full Outer | Missing A side |

This reflects relational table join semantics; exact Grafana output shapes depend on mode/frame/plugin. However, the warning that **a non-unique key can multiply rows** always requires verification.

### 10.2. Align Levels Before Joining

If the goal is one row per service:

- Aggregate pod health into **ready pod count** and **total pods** per service (or a defined service state).
- Keep service-level RPS once.
- Join two tables that **both have one row per service**.

If the goal is one row per pod:

- Obtain actual **per-pod** RPS, or state explicitly that service-level RPS does not belong to any individual pod.
- Do not copy service-wide RPS onto each pod and call it pod RPS.

Do not expect **Organize fields**, **Sort by**, **Unit**, or **Thresholds** to fix join duplication bugs.

## 11. Joining from Prometheus: “No Error Series” Is a Major Trap

Suppose an app instruments counter `http_server_requests_total` with labels `service`, `status`, `environment`. Always verify actual metric and label names in Explore; these are not mandatory names generated by Grafana.

### 11.1. Query A: Total Request Rate

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

### 11.2. Query B: HTTP 5xx Request Rate

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

If a service has never had an HTTP 5xx, there may be **no counter series for status 5xx**; thus Query B may **return no series** for that service. This differs from a returned series having a numeric value of 0.

When joining Query A and B as a per-service table:

- **Inner Join** can drop the service missing from B.
- **Outer Join** retains the service if A returns it, but the 5xx field may be null.
- **Ratio expressions** post-join must not automatically treat null as 0 unless full metric instrumentation is proven.

### 11.3. Computing Error Ratio Directly in PromQL Is Often Safer Than Manual Joining

When the actual metric and labels match:

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

**Benefit:** Prometheus performs label-based vector matching in the backend, eliminating the need to join Time series via panel timestamps/transformations.

**Still need to verify:**

- A missing numerator series can cause the ratio to be absent, not automatically 0.
- A denominator of 0 or no traffic does not mean 0% healthy.
- The `service` label is insufficient if multiple clusters/tenants are merged.
- Numerator and denominator windows must be compatible.
- Percentile latencies must not be divided or summed like counts.
- If Prometheus sees only one tenant while the dashboard title reads “all of production,” fix the scope.

If you want to express **no error series** as zero when aggregate requests are confirmed present and instrumentation guarantees all errors are counted, you can design a conditional zero-fill **anchored to the valid aggregate metric**. That is a monitoring semantics decision, not a default action of Outer Join.

### 11.4. PromQL Vector Matching Differs from Grafana Join by Field

Prometheus uses binary operations with **label-based vector matching**. Grafana Join by field operates on **already-returned query data frames**.

Key differences to remember:

| Aspect | PromQL Vector Matching | Grafana Join by Field |
|---|---|---|
| Where it runs | Prometheus/compatible backend | Panel transformation layer |
| Identity | Sample labels | Fields/keys inside frames |
| Evaluation time | When backend evaluates the expression | After query responses |
| Cross-datasource handling | Cannot directly join Loki/Tempo raw frames | Can accept frames from multiple sources, but needs normalization |
| Missing data | Follows PromQL vector matching semantics | Follows join mode, null/missing rows |
| Verification | Prometheus Explore/query | Explore + Inspect/Debug transformations |

Do not treat them as the same function with the same edge cases.

## 12. Loki and Log Data: Joinable Does Not Mean Comparable

Loki stores log lines with timestamps, labels, and messages. Example error log search:

```logql
{service_name="checkout"} |= "timeout"
```

This is a **log query**, not a table of request/second counts.

A LogQL metric query:

```logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "timeout" [5m]
  )
)
```

can return the **number of matching log lines in a 5-minute window** per service.

### 12.1. Joining Log Metrics with Application Metrics Requires Annotation

If you join Prometheus RPS with a Loki count of timeout logs by service/time:

| service | HTTP RPS | timeout_logs_5m |
|---|---:|---:|
| checkout | 100 | 12 |
| payment | 80 | null |

This table can be useful to see **whether traffic and timeout logs coexist**. However, you must not compute `timeout_logs_5m / HTTP RPS` and call it “request error ratio.”

Reasons:

- Logs are **line counts**, not requests.
- One request can emit multiple timeout lines.
- A log line can be written even without a user request.
- Log ingestion can lag behind metrics.
- Labels, tenants, or time ranges may differ.
- A windowed count and a rate are two heterogeneous quantities.

### 12.2. Joining Log Event Lists by Trace ID

Suppose a Table source parsed from Loki has:

| trace_id | service_name | log_message |
|---|---|---|
| t-01 | checkout | timeout |
| t-01 | checkout | retry |
| t-02 | payment | unauthorized |

A trace summary source has:

| trace_id | duration_ms |
|---|---:|
| t-01 | 430 |
| t-02 | 80 |

Joining on `trace_id` produces **two t-01 rows**, both with duration_ms=430. That can be appropriate if the goal is **attaching duration to each log line**, but you must not Sum duration and conclude total trace latency = 860 ms.

If you want **one row per trace**, normalize the log side into one row per trace (e.g., count log events per trace) before joining.

### 12.3. Log Timestamps and Trace Timestamps Need Consistent Rules

Even when logs contain trace IDs, do not join solely on timestamp, because:

- Log timestamp and span start can differ by milliseconds or seconds.
- One trace can have multiple log events at multiple timestamps.
- Ingestion timestamp can differ from event timestamp.
- Clock skew between services can occur.

Trace ID serves as a better identifier if properly instrumented and valid; time ranges should still be preserved for investigation and bounding searches.

## 13. Tempo: One Trace Has Many Spans, Not a Request-Rate Series

Tempo stores traces and spans in a parent/child structure. One trace can contain multiple spans, multiple services, and duration fields.

If you have a **trace summaries** table from a compatible source, you can join it with a logs table on trace ID. However, understand that:

- **One trace ID** can match multiple **log lines**.
- **One trace** can have multiple **spans**; joining trace summaries with span rows is one-to-many.
- Traces may be **sampled**; those rows cannot be treated as all production requests.
- Summing span durations may **not equal end-to-end duration**, because spans can overlap.
- Trace IDs/strings must be preserved intact, not Converted to Numeric.

### 13.1. Illustrative Tables

**Traces:**

| trace_id | root_service | total_duration_ms |
|---|---|---:|
| t-01 | checkout | 430 |
| t-02 | payment | 80 |

**Spans:**

| trace_id | span_id | service | duration_ms |
|---|---|---|---:|
| t-01 | s-1 | checkout | 430 |
| t-01 | s-2 | payment | 250 |
| t-01 | s-3 | database | 35 |
| t-02 | s-4 | payment | 80 |

After joining on `trace_id`, there may be 3 rows for t-01. The `total_duration_ms=430` field is repeated three times. **Do not Sum it to 1,290 ms**.

If the goal is **one trace summary per row**, keep the trace summary source separate or aggregate spans into a semantically valid set of metrics before joining.

### 13.2. Avoid Forcing Raw Traces into Join by Field If Shapes Are Incompatible

Trace view is a specialized structure; do not assume it returns a **relational table** with `trace_id/span_id/duration` ready for Joining. When a join is needed, confirm that the **data source/plugin actually returns a tabular data frame** with valid fields and keys.

If the on-call engineer wants to find the cause of a slow request, linking from a metrics or logs panel to the **Tempo Trace view** is usually safer than turning all spans into a giant table and joining arbitrarily.

## 14. Joins in SQL: A Clear Reference Comparison

When a compatible SQL backend is available, SQL syntax clearly illustrates join operations. SQL runs **in the database** before Grafana receives data frames; use it only if the environment has a SQL data source and corresponding tables.

Self-contained PostgreSQL example with simulated data:

```sql
WITH traffic(service, rps) AS (
  VALUES
    ('checkout', 100.0),
    ('payment', 80.0),
    ('inventory', 50.0)
),
errors(service, error_rps) AS (
  VALUES
    ('checkout', 2.0),
    ('inventory', 5.0),
    ('notification', 1.0)
)
SELECT
  COALESCE(t.service, e.service) AS service,
  t.rps,
  e.error_rps
FROM traffic AS t
FULL OUTER JOIN errors AS e
  ON t.service = e.service
ORDER BY service;
```

The result contains four services and null fields just like Section 4.

### 14.1. Comparing INNER and FULL OUTER in SQL

Changing:

```sql
FULL OUTER JOIN errors AS e
```

to:

```sql
INNER JOIN errors AS e
```

keeps only checkout and inventory, as in Section 3.

**This illustrates PostgreSQL syntax**, not instructions to paste SQL into the Prometheus/Loki Query editor. Different DBMSs vary in `FULL OUTER JOIN` syntax and capabilities; use the actual backend's syntax.

### 14.2. COALESCE on Keys Differs from COALESCE on Metric Values

In the SQL statement:

```sql
COALESCE(t.service, e.service) AS service
```

merely picks the **present key** from A or B to display the service name on unmatched rows. It **does not turn a null metric into 0**.

Conversely:

```sql
COALESCE(e.error_rps, 0) AS error_rps
```

will **convert every null in error_rps into 0**, regardless of whether the null came from a missing record, source error, or an actual null value. Do not use this formula in operational dashboards without a **data contract** proving null means 0.

### 14.3. Left Join for a Defined Base Set

If an independent **service inventory** exists, a SQL LEFT JOIN starting from inventory can preserve all catalog services:

```sql
SELECT
  i.service,
  t.rps,
  e.error_rps
FROM service_inventory AS i
LEFT JOIN service_rps AS t
  ON t.service = i.service
LEFT JOIN service_errors AS e
  ON e.service = i.service;
```

This is a **hypothetical schema**, not runnable SQL unless all three tables exist. It illustrates why an Outer Join between two telemetry tables is **not enough** when you want to list even services lacking any metrics.

Also recognize that a service inventory may include decommissioned services; define an “actively serving” criterion rather than assuming inventory=healthy.

## 15. Add Field from Calculation After Join

After an Outer Join, the table:

| service | rps | error_rps |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | null |
| inventory | 50 | 5 |
| notification | null | 1 |

To create the **error_ratio_pct** field, you need:

1. Both metrics in the same unit **requests/s** for the same service/window.
2. The numerator genuinely being the error subset of the denominator.
3. Denominator greater than 0.
4. No null/NaN/Inf values.
5. No row duplication from the Join.
6. Properly matched service/environment names.

Expected result:

| service | rps | error_rps | error_ratio_pct |
|---|---:|---:|---:|
| checkout | 100 | 2 | 2% |
| payment | 80 | null | **Undefined** |
| inventory | 50 | 5 | 10% |
| notification | null | 1 | **Undefined** |

### 15.1. Using Add Field from Calculation

In Grafana, **Add field from calculation** can create a field via a binary operation between two fields, with modes such as Binary operation or Reduce row depending on version.

Illustrative pipeline:

```text
Query A → rps per service
Query B → error_rps per service
        ↓
Join by field: service, Outer (tabular)
        ↓
Add field from calculation:
  ratio = error_rps / rps
        ↓
Add field from calculation:
  ratio_pct = ratio * 100
        ↓
Unit: Percent (0-100)
        ↓
Table: service, rps, error_rps, ratio_pct
```

**Do not assume** operating on two fields with null rows yields 0. Check actual output in Inspect Data; if Infinity/NaN appears, handle it according to defined rules.

### 15.2. Post-Join Ratios Are Wrong If Keys Were Multiplied

If service-level RPS is joined with pod-level errors, a single service line can multiply into many rows. Computing ratios across mismatched levels can cause:

- Unusual percentage outputs.
- Group by Mean ratio not matching the ratio of total requests.
- Post-join summed numerators/denominators to be duplicated.
- A service with more pods to inadvertently receive greater weight.

To get a **service-wide ratio**, aggregate numerator and denominator to the same level before dividing, rather than taking an unweighted mean of per-pod ratios.

### 15.3. Missing States Need Dedicated Presentation

For observability systems, you can add a **data_quality** column:

| service | data_quality | Action |
|---|---|---|
| checkout | complete | Allow ratio calculation |
| payment | missing_error_metric | Check error series/metric |
| inventory | complete | Allow ratio calculation |
| notification | missing_request_metric | Check traffic metric |

This is a **proposed table design**, not a transformation Grafana auto-generates with those exact columns. It requires grounded classification from fields/queries and backend errors. You cannot assert data quality is “complete” merely because two numbers are non-null if the source has sampling or mixed labels.

## 16. Post-Join Transformations: Order Matters Greatly

Grafana executes transformations **sequentially**. A common chain:

```mermaid
flowchart TD
    A["Queries A/B → data frames"] --> B["Normalize names/types/labels"]
    B --> C["Join by field: right key and mode"]
    C --> D["Inspect output: rows/nulls/duplicates"]
    D --> E["Add field from calculation (if semantically valid)"]
    E --> F["Organize/Filter/Sort"]
    F --> G["Field options: unit, thresholds, mappings"]
    G --> H["Table/Time series"]
    H --> I["Inspect → Data & Save/reload"]
```

### 16.1. Dropping Keys Too Early

If Filter fields by name drops `service` before the Join, Grafana no longer has the key field to join on. Picking another field afterward just to make the Join “run” is a dangerous workaround.

**Keep the key until after the Join**; only then choose how to hide or rename it in the Table if appropriate.

### 16.2. Renaming Fields Before Joining

One source uses `service`, another uses `service_name`. You may need to **normalize field names** before Joining, but make sure their values truly share the same meaning.

Renaming `service_name` to `service` does not automatically make `checkout-api` equal `checkout`. If values follow different conventions, a controlled mapping is needed.

### 16.3. Reduce Before Joining

If you want one row per service, apply the right Reduce/aggregation so each series has **one value** before joining. However, if Reduce strips the `service` field or leaves all series named only `Value`, the Join may not know which service to match on.

Inspect the output after Reduce and preserve series/label identity. Never pick Reduce Total on `rate()` points and call it total requests.

### 16.4. Filtering Nulls After Outer Join

If you use an Outer Join to **detect services missing data**, and immediately follow it with Filter data by values to drop every row containing null, the net result becomes essentially an Inner Join table.

This can be intentional if the title reads **“Only services with both metrics”**. However, if the table is advertised as **“Coverage check across all services”**, it is a design flaw.

### 16.5. Field Overrides After Join

A Join can create field names such as `Value A`/`Value B` or suffixed names to distinguish sources. If an existing override matcher relies on the name `Value`, it may stop matching.

After Join, verify:

- Final field names and labels.
- Units for RPS, log lines/5m, seconds, ratio 0–100.
- Thresholds and No data mappings.
- Data links referencing the right source/target fields.
- Whether hidden fields remain usable for links.

## 17. Common Mismatch Troubleshooting Table

| Symptom | Likely Cause | What to Check |
|---|---|---|
| A service disappears after Join | Inner Join lacks key in both sources | Compare A/B key sets; use Outer if coverage is needed |
| Row has null in a field | Unmatched key or source field is null | Compare query A/B, check source and key |
| Outer Join has more rows than expected | Large key union, duplicate keys, or 1-n join | Count keys and rows on each side |
| Table RPS doubled | One-to-many join followed by Sum | Check cardinality, service/pod level |
| Timestamps 10:05 and 10:06 do not match | Timestamp join requires exact match | Check step, time range, and source data |
| Time series Inner Join leaves very few points | Query evaluation timestamps misaligned | Check interval, step, query mode |
| Error ratio shows 0% when series is missing | Null filled with 0 or wrong mapping | Inspect raw output and No data policy |
| 200% ratio | Numerator differs in population, wrong unit, or duplication | Check both sources, keys, and counts |
| Prometheus rps and Loki count cannot be divided | Different units/log semantics | Do not compute request ratio from log lines |
| Two services merged into one | `service` key missing tenant/cluster | Retain composite key |
| Service missing despite Outer | Absent in both A/B, variable filter, or query error | Check inventory and independent source |
| Tempo data link opens wrong trace | 1-n log lines ↔ traces join, wrong field reference | Check trace_id, data frame, and URL |
| Value mappings disappear after Join | Field name changed / override no longer matches | Inspect final fields and Overrides |
| Backend query fast, panel slow | Joining too many frames/rows on frontend | Push appropriate aggregation/filtering down to backend |
| Table looks full but misses production | One query staging, one query production | Check variables/tenants for each query |
| Saved dashboard changes behavior | Provisioning overwrote / different UID | Verify source-of-truth and readback |
| Viewer cannot see one source | Missing data source/tenant permissions | Test with an actual Viewer account |

## 18. Verification Workflow for Joins in Grafana

### Step 1 — State the Question and Target Set

Example:

> “Display every service with a **traffic metric or error metric** in production over the last five minutes. Keep rows when one metric is missing and flag missing items for on-call inspection.”

This wording points to an **Outer Join** and transparent No data logic.

If the requirement is:

> “Calculate error ratio only for services with **both metrics** valid, sharing the same key and unit.”

You can use an Inner Join or backend ratio query, though dropped rows still need justification.

### Step 2 — Check Query A and B Separately in Explore

For each query:

- Data source, tenant, and permissions.
- Time range, Instant/Range, interval/step.
- Labels: environment, cluster, service, pod.
- Field names/types.
- Row count and **distinct key count**.
- Null, zero, No data, or errors.
- Unit and source reliability/sampling.

Record both key sets in a comparison table rather than just glancing at two charts.

### Step 3 — Inspect Query Inspector

In the panel, open **Inspect → Query / Query inspector** to verify:

1. Actual query after dashboard variable interpolation (if displayed by UI).
2. Ref IDs A/B, data source UIDs, org/tenant.
3. Instant/Range query mode and step.
4. Start/end timestamps.
5. Response, errors, and returned series count.
6. Was Query B filtered short of the service, or is there truly no data?

If the two queries use different time ranges, do not blame the Join before aligning the ranges.

### Step 4 — Select the Right Mode and Key

In **Transformations → Join by field**:

- Choose **Inner** if only matching keys are needed.
- Choose **Outer (tabular)** for tabular data needing unmatched rows retained.
- Choose **Outer (time series)** when joining by timestamps in a supported shape.
- Select the **key field** that actually identifies the observation unit.
- Confirm frame shapes are compatible.

Do not assume a mode always works across every combination of data sources; when the UI does not support it, revisit query formats and normalizing transformations.

### Step 5 — Debug Join Output

If the UI provides a **transformation debugger** or per-step input/output view:

- Compare A/B rows, key counts, and result counts.
- Note unmatched keys.
- Look for keys appearing multiple times.
- Confirm nulls land in the right side's fields.
- Verify timestamps genuinely align.
- Try temporarily disabling the Join to pinpoint where errors begin.

Never add Reduce/Sum before knowing whether the Join output multiplies rows.

### Step 6 — Inspect → Data

Verify the **final data frame**:

| Criterion | Question |
|---|---|
| Rows | Did Inner/Outer retain the intended key set? |
| Fields | Are names/types and sources clear? |
| Duplicates | Does any key unexpectedly have multiple rows? |
| Nulls | Are nulls due to unmatched keys or inherently null source fields? |
| Timestamps | Do they align to the same point/resolution? |
| Labels | Were environment/service/cluster merged erroneously? |
| Units | Do both fields have compatible units for calculation? |
| Calculation | Does the ratio have a positive denominator and shared population? |
| Override | Does the post-Join new field have proper unit/thresholds? |
| Link | Do trace/log drill-downs use the right ID and scope? |

### Step 7 — Test Variables and Edge Cases

Test:

- A service present in both A and B.
- A service only in A.
- A service only in B.
- A service absent from A/B but present in inventory.
- A service with a valid 0 value.
- A service with RPS=0.
- A service with multiple pods in B.
- Short/long time ranges, different steps.
- Multi-select/All variable selections.
- Query errors/backend permission denials, not just No data.

### Step 8 — Save and Readback

1. Apply panel changes and **Save dashboard**.
2. Reload on the tested URL/time range.
3. Diff dashboard JSON/transformations if governance workflow allows.
4. If the dashboard is provisioned via GitOps, update the source of truth and verify after deployment.
5. Open using a Viewer account with appropriate permissions in Prometheus/Loki/Tempo.
6. Document an A/B/output verification example and the null policy in the description/runbook.

## 19. Calculating with Missing Data: Which Option Is Safe?

No single policy fits every case, so use a decision matrix:

| Goal | Recommended Approach | Missing Data Handling |
|---|---|---|
| **Only entities with complete A/B data** | Inner Join or backend ratio query | Explicitly note excluded set; do not call it complete |
| **Detect sources missing metrics** | Outer Join | Show null/Unknown and a data_quality column |
| **Retain every known service in inventory** | Inventory as base set, controlled join | Keep rows even when both A and B are missing |
| **Compute request error ratio** | Backend query with label matching or verified join | Do not divide when denominator is 0/null |
| **Compare logs and throughput** | Side-by-side table or annotated outer join | Do not calculate unit-mismatched logs/requests ratios |
| **Correlate trace/log for same request** | Join on valid `trace_id`/`request_id` | Control one-to-many; preserve original records |
| **View trend of two metrics** | Two Time series or joined frame if time aligns | Do not connect points across large gaps |
| **Critical Alerting/SLI** | Verified backend/rule/expression logic | Dedicated No Data/Error policies |

### 19.1. When Can Null Be Replaced with 0?

Consider this only when you **simultaneously** prove:

1. The telemetry source is healthy and reliable during the interval.
2. The entity set is completely present in an authoritative source.
3. Metric definitions guarantee that “absent child series” under those conditions **is equivalent to zero events**, not a collection failure.
4. Zero-filling is restricted **to the exact field and condition**, never applied blindly to all nulls.
5. Backend disconnects/query errors are tested so zero does not mask outages.
6. Viewers know the value was **inferred by rule**, not a raw measurement from the source.

For SLI/SLO visualization layers, prefer explicit rules in the backend or curated data layer rather than relying on an unverified “No value = 0” mapping.

### 19.2. Do Not Average Post-Join Row Ratios

If service A has 1,000 requests and 10 errors (1% ratio), and service B has 10 requests and 1 error (10% ratio), the **average of 1% and 10% is 5.5%**, whereas the true ratio across both is:

\[
\frac{10+1}{1000+10}\times100\%\approx1.089\%.
\]

To compute an overall ratio, take **sum of numerators / sum of denominators** over the same population, rather than averaging per-row ratios. After a Join, be doubly sure no duplicated rows skew the weights.

## 20. Hands-On Lab: One Dataset, Two Join Modes

### 20.1. Lab Conditions

Edit access to a test Grafana dashboard and a data source capable of returning **two tables**: Query A and Query B. You may use SQL/TestData/compatible source or verified live metrics. Do not alter production telemetry to simulate failures.

Lab data:

**Query A:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 80 |
| inventory | 50 |

**Query B:**

| service | error_rps |
|---|---:|
| checkout | 2 |
| inventory | 5 |
| notification | 1 |

### Part A — Inspect Raw Data

1. Open Explore and run A and B separately; verify `service` fields have the same type and naming convention.
2. Note row counts A=3, B=3, with differing keys.
3. Identify which keys appear in both tables.
4. Record units for `rps` and `error_rps`.
5. Create a Table panel with both queries and inspect input frames in Inspect.

### Part B — Inner Join

1. Add **Join by field**, mode Inner, field `service` if data/frames are compatible.
2. Observe output; expect **2 rows**: checkout and inventory.
3. Document that payment and notification **were dropped due to unmatched keys**.
4. Try renaming the key field on one side; explain why the join stops matching as before.
5. Restore field names and expected output.

### Part C — Tabular Outer Join

1. Switch mode to **Outer (tabular)** if supported by your version and table types.
2. Expect **4 rows**: checkout, payment, inventory, notification.
3. Record exact null cells at payment.error_rps and notification.rps.
4. Compare Inner and Outer results, confirming the difference lies in the **retained key set**.
5. Try creating a `data_quality` column or an annotation for missing rows, within lab capabilities.
6. Do not replace null with zero in the baseline validation exercise.

### Part D — Join by Time

Prepare two series:

```text
A: (10:00,100), (10:05,80), (10:10,70)
B: (10:00,2),   (10:06,4), (10:10,1)
```

1. Inner Join on Time and confirm **2 points**: 10:00, 10:10.
2. Outer (time series) Join and confirm **4 points**: 10:00, 10:05, 10:06, 10:10.
3. Record nulls at timestamps present in only A or B.
4. Try altering step/time range between the two queries; explain why common point counts change.
5. Do not use Fill previous/Connect null to hide gaps without a freshness policy.
6. Restore configuration to match the dashboard's intent.

### Part E — One-to-Many Join

1. Create Query B2 containing two pods for checkout.
2. Join with service-level RPS on `service` and observe checkout's RPS repeating.
3. Try Sum rps on the joined result to observe the corrupted total.
4. Propose two fixes: aggregate B2 to service before Join, or use pod-level RPS metrics with a matching key.
5. Verify the corrected total using an independent query/source.

### Part F — Calculation and Data Quality

1. Compute `error_ratio_pct=100×error_rps/rps` after Outer Join on the lab data.
2. Expect checkout=2%, inventory=10%.
3. Payment/notification have **undefined** ratios because one side is missing.
4. Test `rps=0/error_rps=0`, confirming **0/0 is not 0%**.
5. Verify unit Percent (0–100), and ensure thresholds (if any) do not turn nulls into a healthy state.
6. If real sample Prometheus metrics exist, cross-check against a backend ratio query for the same scope.

### Part G — Loki, Tempo, and Linking

1. If Loki has data, create a Table of log events with `trace_id` and a compatible trace summary table if allowed.
2. Join on `trace_id`; observe cases where one trace has multiple log lines.
3. Explain why repeated durations must not be Summed.
4. Create a link to Tempo and test opening the exact trace ID within retention and permission limits.
5. If Tempo/tabular data is unavailable, record **insufficient data for extension** instead of fabricating traces.

### Part H — Save and Acceptance

1. Use Query inspector and Inspect → Data to verify A/B/Inner/Outer outputs.
2. Test `service/environment` variables, both single and multi-select/All where supported.
3. Save the dashboard; reload and confirm mode/fields persist.
4. If provisioned, compare source config and deployed instance.
5. Use a Viewer account to verify permissions and links.
6. Document the conclusion: Outer Join for coverage visibility or Inner Join for matched sets, plus the dashboard's **missing policy**.

### Acceptance Table

| Code | Passing Criterion |
|---|---|
| **AC-01** | Correctly states the join key and observation unit of each row |
| **AC-02** | Predicts Inner Join of A/B yields two rows: checkout, inventory |
| **AC-03** | Predicts Outer Join of A/B yields four rows with exact null cells |
| **AC-04** | Distinguishes Outer time series mode from Outer tabular mode |
| **AC-05** | Explains timestamp matching requires aligned points and consistent step/time range |
| **AC-06** | Clearly distinguishes zero, null, absent series, and query error |
| **AC-07** | Does not fill null as 0% healthy without evidence |
| **AC-08** | Detects 1-n join/duplication and fixes at the service/pod level |
| **AC-09** | Computes post-join ratio with proper denominator, units, and no division on missing/zero |
| **AC-10** | Distinguishes PromQL vector matching from Grafana Join by field |
| **AC-11** | For Loki/Tempo, does not mistake log lines/spans for requests or sum repeated durations |
| **AC-12** | Inspects Query inspector/Inspect Data and debugs step by step |
| **AC-13** | Tests variables, No data, Save/readback, and access permissions |
| **AC-14** | Explains when inventory/source queries/backend SQL are needed instead of simply Outer-joining two metrics |

## 21. Pre-Handover Checklist for Data-Joining Panels

- [ ] Target entity set is clearly stated: service/pod/trace/timestamp.
- [ ] Both sources share the intended environment, tenant, cluster, and time range.
- [ ] Key fields have consistent names, types, and values.
- [ ] Keys have appropriate **uniqueness** or cardinality has been addressed.
- [ ] Inner vs. Outer chosen based on the **operational question**, not visual fullness.
- [ ] If Outer, nulls are preserved and interpreted transparently.
- [ ] Null, No data, absent series, query error, and zero are never conflated.
- [ ] When joining time series, alignment, step, timestamps, and aggregation windows are verified.
- [ ] Never join solely on Time if multiple services/instances exist at the same point.
- [ ] Never join solely on service if data spans multiple environments/clusters.
- [ ] 1-n/n-n joins do not multiply RPS, counts, or durations.
- [ ] All metric units are verified before calculations.
- [ ] Ratios use numerator/denominator from the same population and a positive denominator.
- [ ] Log counts/span counts are not used to infer unverified request error ratios.
- [ ] Required keys/fields are not dropped before Join by transformations.
- [ ] Null rows are not filtered out if the goal is checking coverage.
- [ ] Field overrides/thresholds/links remain valid after Join renames fields.
- [ ] Backend queries and each transformation's output have been cross-checked.
- [ ] If all inventory services are needed, a complete base source is used.
- [ ] Save/reload and provisioning have been verified.
- [ ] Prometheus/Loki/Tempo links have proper permissions and expose no secrets.

## 22. Self-Check Questions

1. Which keys does Inner Join keep from two tables A and B?
2. Does Full Outer Join retain rows appearing only in Query A? What does field B receive?
3. Given A={checkout,payment,inventory} and B={checkout,inventory,notification}, how many keys result in Inner vs. Outer?
4. Why does a null after Outer Join not mean 0?
5. How can a service with RPS but no error series in Prometheus be hidden by an Inner Join?
6. Can an Outer Join of two metrics uncover a service absent from both sources?
7. Why is a service inventory needed as a base set if you want to check all declared services?
8. When joining on Time, why does 10:05 not automatically match 10:06?
9. How can differing query steps between Prometheus and Loki affect Inner Join row counts?
10. What error occurs when joining solely on Time while each timestamp has multiple services?
11. When must the key include environment, cluster, and service?
12. What risk arises when joining service-level RPS with two checkout pods followed by Group by Sum?
13. Why is 0/0 not a 0% request error ratio?
14. Can dividing log `count_over_time` by RPS yield a valid request error ratio?
15. Why can a trace summary repeat when joined with multiple log lines sharing `trace_id`?
16. What risk occurs if a trace ID is Converted to a number?
17. At what layer does PromQL vector matching differ from Grafana Join by field?
18. How does SQL `COALESCE(service_a, service_b)` differ from `COALESCE(error_rps,0)`?
19. If data is sampled, does Outer Join restore uncollected requests?
20. Why can an Outer table with more rows still be semantically wrong?
21. When should backend aggregation be used instead of a panel Join?
22. What does Query inspector help check that post-Join Inspect Data does not directly reveal?
23. If a Filter step removing nulls follows an Outer Join, does a coverage-check table still serve its purpose?
24. What information should be documented in the panel description so others know what null means?
25. If a dashboard is provisioned, why is post-deploy readback necessary?
26. Does a Time series line connected across nulls prove the metric is continuous?

## Key Takeaways

**Inner Join keeps matching keys; Outer Join keeps unmatched keys as well and exposes gaps.** In Grafana, distinguish **Time series** from **Tabular** shapes, pick the key field at the right level, and verify time, labels, and row counts before calculating.

When you see an empty cell, ask **“is this a valid 0, a post-join null, a query with no series, late-arriving data, or a query error?”**. Never let a dashboard turn blind spots into healthy indicators. After joining, continue checking **cardinality, units, ratios, field overrides, and data links**, then save and read back on the live dashboard. A good-looking result is only trustworthy when it can be traced back to **every source, every key, and every transformation**.

## References

- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Join by field, Inner/Outer, transformation order, and debugging.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Inspect Data, Query, and JSON for inspecting data frames.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): panel query/transformation processing flow.
- [Prometheus Docs — Operators / vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): binary operators, label-based vector matching, and unmatched cases.
- [Grafana Loki Docs — Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/): distinguishing `rate()` and `count_over_time()` for log lines.
