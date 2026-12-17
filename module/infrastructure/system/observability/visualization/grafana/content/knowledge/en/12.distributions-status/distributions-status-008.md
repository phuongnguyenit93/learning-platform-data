# Mapping Numeric Codes or Strings into Meaningful States

## Lesson Objectives

A Grafana panel displays **`2`** next to `payment-worker`. The on-call engineer cannot tell whether `2` means **processing**, **completed**, or **failed**. Another table shows `ERROR`, `FAILED_PAYMENT`, and `timeout` in three different styles and colors, even though the operations team wants them categorized consistently.

**Value mappings** in Grafana turn raw numeric or string values into **human-readable status labels** and, in supported visualizations, assign appropriate colors. For example, code `2` can display as **“Completed”**, `3` as **“Failed”**; string `DEGRADED` can display as **“Degraded”**.

This lesson belongs to the **Distributions and Status** chapter, within the Grafana module on designing dashboards that query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use panels, Explore, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. Here the focus is **translating state semantics accurately** without altering or hiding source data.

After this lesson, you can:

1. Define a **semantic contract** for numeric codes or strings before creating mappings.
2. Distinguish **Value, Range, Regex, and Special mappings**, selecting the right type for your data.
3. Configure status labels/colors in **Stat, Table, State timeline, Status history**, and other supported panels.
4. Keep clear boundaries among **value `0`, value `1`, null, empty string, and absent series**.
5. Distinguish **value mapping** from **modifying values via query/transformation**, **thresholds**, and **alert rules**.
6. Design mappings for Prometheus metrics, Loki log fields, and SQL columns; verify using **Query inspector** and **Explore**.
7. Avoid common mistakes such as type mismatches between numbers and strings, losing entity identity, merging unrelated root causes into one label, or applying unfounded colors.

> **Core rule:** Change display text from `2` to “OK” only when you have **evidence that `2` actually means OK** in the source schema. Value mapping makes data **easier to read**, yet cannot verify what a status code means by itself.

---

## 1. From Raw Data to Operator-Readable States

### 1.1. Example Worker State Contract

Suppose an application defines metric `payment_worker_state_code`:

| Raw value | App-defined meaning | Suggested display label | Suggested color |
| ---: | --- | --- | --- |
| `0` | Waiting to pick up work | Pending | Blue/neutral |
| `1` | Actively executing work | Processing | Blue |
| `2` | Last execution succeeded | Completed | Green |
| `3` | Execution failed | Failed | Red |
| `9` | Unable to determine state | Unknown | Gray or warning |
| `null` | Field exists with no value | Missing value | Gray |
| No series | Query returned no worker entity | No data | Handle separately |

This is an **illustrative schema** only. Another application could easily define `0=SUCCESS`, `1=FAILURE`. There is no universal standard that **0 is always good** or **1 is always bad**.

Value mappings are reliable only when:

- The source field is clearly identified: `state_code`, `status`, `severity`, or `up`.
- Every code has an official description from the app/exporter, database schema, or integration docs.
- Plans exist for new codes, invalid codes, nulls, and empty data source results.
- Colors reflect **operational severity**, not personal aesthetic taste.
- Users still have a way to inspect **raw values** and underlying causes.

### 1.2. Four Layers to Keep Separate

```mermaid
flowchart LR
  A["Data source<br/>state_code = 3"] --> B["Query / data frame<br/>Value = 3"]
  B --> C["Value mapping<br/>3 → Failed"]
  C --> D["Panel display<br/>Failed, red"]
  B -.-> E["Explore / Inspect<br/>raw value 3"]
  B -.-> F["Alert rule / expression<br/>evaluates independent condition"]
```

- **Source:** Defines initial codes and semantics.
- **Query/transformation:** Selects fields, optionally computes or reshapes values.
- **Value mapping:** Primarily formats **display labels and colors** for a value.
- **Visualization:** Chooses presentation form: big stat, colored cell, table, or state timeline band.

**Value mapping is not backend data normalization.** Having a panel display “Failed” does not mean Prometheus turned metric `3` into a string, Loki rewrote logs, or the alert evaluator compares against the text “Failed”.

### 1.3. Raw Value, State, and Severity Differ

| Concept | Example | What to distinguish |
| --- | --- | --- |
| **State code** | `3` from `payment_worker_state_code` | Depends on application contract |
| **State label** | “Failed” | Human-readable display text |
| **Operational severity** | Critical | A policy decision that can vary by environment |
| **Display color** | Red | Visual indicator, not an alert substitute |
| **Alert condition** | Worker failing continuously > 5 minutes | Independently evaluated calculation/condition |
| **Root cause** | Timeout calling payments database | Requires logs/traces, cannot be inferred from code 3 |

Even when sharing the label “Failed”, two workers may fail for **two different causes**. If multiple error codes map to identical text, keep the granular code in another field or link for investigation.

---

## 2. Four Common Value Mapping Types in Grafana

In supported Grafana versions, the main mapping types are **Value**, **Range**, **Regex**, and **Special**. Exact UI layout, button names, and Special options can vary by version and visualization.

| Mapping type | How it matches | Example | When to use |
| --- | --- | --- | --- |
| **Value** | Exact value | `0 → Pending`, `1 → Running`, `2 → Done` | Discrete codes, enums, booleans |
| **Range** | Numeric value inside an interval | `200–299 → Success` | Grouping numeric codes into bands or tiers |
| **Regex** | **String** value matching regular expression | `^FAILED_.* → Failed` | Multiple strings following a stable pattern |
| **Special** | UI special cases, e.g., Null/NaN/boolean | `Null → Missing value` | Surfacing missing or invalid conditions |

### 2.1. Value: Discrete Codes

Example configuration:

| Raw value | Display text | Color |
| --- | --- | --- |
| `0` | Pending | Gray |
| `1` | Running | Blue |
| `2` | Completed | Green |
| `3` | Failed | Red |

Advantage: **explicit and unambiguous**. For a small enum, Value mappings are usually easier to maintain than Regex or broad ranges.

**Watch field types:** Numeric `2` and string `"2"` must not be assumed identical across all plugins and transformations. If a mapping does not trigger, check **field type** in Inspector, parsing logic, or Convert field type.

### 2.2. Range: Grouping Numbers by Interval

Example with **numeric HTTP status codes**:

| Raw code | Desired display group |
| ---: | --- |
| `200` | 2xx — Success |
| `204` | 2xx — Success |
| `302` | 3xx — Redirect |
| `404` | 4xx — Client error |
| `503` | 5xx — Server error |

You can use Range mappings for **200–299**, **300–399**, **400–499**, **500–599**.

**Boundary check:** When setting ranges, verify how your UI/version treats endpoints. Avoid overlapping ranges with conflicting meanings; test exact boundary values `299`, `300`, `399`, `400` before publishing.

In particular, not every integer is a valid HTTP code. Values like `700` or negatives should be **flagged as anomalous/unknown** rather than swept carelessly into “5xx”.

### 2.3. Regex: Grouping String States by Pattern

Suppose a system emits:

```text
QUEUED
RUNNING
FAILED_TIMEOUT
FAILED_AUTH
FAILED_RATE_LIMIT
SUCCEEDED
```

You can create individual Value mappings for `QUEUED`, `RUNNING`, `SUCCEEDED`, while using Regex for strings matching `FAILED_*`:

```regex
^FAILED_.*
```

The Regex mapping sets display text to **“Failed”**, colored red. This is illustrative regex syntax; flag or capture group support inside mapping fields depends on Grafana version and field type.

**Why keep patterns strict?**

- An overly broad pattern like `FAIL` can match unintended strings or miss `Failed` due to case differences.
- `^FAILED_.*` anchors at string start, reducing false positives compared to unanchored `FAILED`.
- A new state such as `FAILED_RECOVERED` might erroneously map to “Failed” even though it means “recovered”, if naming contracts are sloppy.
- Regex on a **numeric field** is usually the wrong tool; prefer Value/Range or convert the field to string deliberately.

When a state schema is stable with few codes, **explicit Value mappings** are safer than broad regexes.

### 2.4. Special: Null, NaN, and Special Values

Fields may contain **null**, **NaN**, **booleans**, or empty strings; Grafana versions expose matching Special options per capability.

Examples:

| Case | Suggested label | What not to infer |
| --- | --- | --- |
| Numeric field with `null` | Missing value | Does not mean worker succeeded |
| Numeric result with `NaN` | Invalid value | Does not mean result is 0 |
| Boolean `true` | Enabled | True only if field actually defines true as enabled |
| Boolean `false` | Disabled | Not automatically a failure |
| Empty string `""` | Unset | Not identical to `null` in all pipelines |

**Important:** A `Null → “No data”` mapping applies only when **the field/record exists with a null value** in a visualization that supports it. If the query returns **zero series or frames**, the panel renders its own **No data** state. Nothing guarantees a Special mapping will conjure a row or timeline for an entity that does not exist.

---

## 3. Designing a “State Contract” Before Touching the UI

A durable mapping must answer:

1. **Who produces the code?** Application, exporter, database, collector, or a query expression?
2. **Which entity does the code belong to?** Service, pod, payment job, connection, HTTP request, or deployment?
3. **Are states mutually exclusive?** A worker at one instant has one state, whereas a service can be simultaneously “degraded” and “deploying”.
4. **Is the state time-dependent?** `RUNNING` at 10:00 differs from `SUCCEEDED` at 10:03; an Instant query sees only the evaluated timestamp.
5. **Is data present?** `UNKNOWN` is a code emitted by the app; `No data` is the source returning nothing—these are two distinct facts.
6. **Does color imply action?** “Running” is normal for a worker, yet abnormal if a job should have finished long ago.
7. **Is there a schema version?** Code `2` in exporter v1 may not equal `2` in v2.

### State Documentation Template

| Field | Type | Raw | Display | Meaning | Priority |
| --- | --- | --- | --- | --- | --- |
| `worker_state_code` | number | 0 | Pending | Queue has not picked up job | Neutral |
| `worker_state_code` | number | 1 | Processing | Job picked up | Info |
| `worker_state_code` | number | 2 | Completed | Prior work succeeded | Positive |
| `worker_state_code` | number | 3 | Failed | Prior job errored | Warning |
| `worker_state_code` | number | 9 | Unknown | App cannot classify | Needs check |

A state code is intelligible only alongside its **field name**, entity, timestamp, and data source. A dashboard receiving code `1` from two independent fields **must not share one mapping if their definitions differ**.

### A State Diagram to Catch Nonsensical Mappings

```mermaid
stateDiagram-v2
  [*] --> Pending
  Pending --> Processing: Job received
  Processing --> Completed: Success
  Processing --> Failed: Error
  Failed --> Pending: Retry
  Completed --> Pending: Next job
  Pending --> Unknown: Lost visibility
  Processing --> Unknown: Telemetry error
```

This diagram illustrates logic only. In real investigations, know valid transitions. Displaying `Completed → Processing` is normal for a continuously polling worker, yet anomalous for a **single unique job ID** that already finished. Mappings do not validate transition legality automatically.

---

## 4. Configuring Value Mappings on a Grafana Panel

Depending on version, learners navigate from **Edit panel** to **Field → Value mappings** (or the equivalent value config section). Do not confuse this with **Thresholds** or **Standard options → Unit**.

### Steps for a Numeric Field

Suppose Grafana receives numeric field `state_code`:

1. Open the dashboard and **Edit** the target panel.
2. Confirm the **data source and query** actually return `state_code` as a number.
3. Select **Stat** or **Table** visualization, depending on whether you want one state or a multi-entity list.
4. Under **Value mappings**, click **Add value mapping**.
5. Choose type **Value**, enter the raw code, display text, and color if supported by the visualization.
6. Create mappings for each code: `0`, `1`, `2`, `3`, `9`.
7. To display nulls, add a **Special** mapping matching your UI options; never assume non-existent codes become null.
8. Set **Unit**, **Decimals**, **Value options/Calculation**, and **Color mode** fitting the panel type.
9. Preview with varied data and save the panel.
10. Return to the dashboard under a real time range, open **Inspect → Data / Query inspector**, and compare raw values against displayed labels.

### Before/After Verification Table

| Check | Before mapping | After mapping |
| --- | --- | --- |
| Raw field in inspector | `state_code=3` | Still shows `state_code=3` |
| Stat display | `3` | “Failed” |
| Display color | Default styling | Red if mapping/color mode is applied by panel |
| Value in Prometheus/SQL | `3` | **Unchanged** |
| Alert condition checking raw value | Evaluates `3` | Evaluator must still test numeric/raw expression |
| Source logs/traces content | Unchanged | Unchanged |

Settings like **Text mode**, **Color mode**, **cell display mode**, or table column options determine whether mappings affect text, text color, or background color. Not every visualization renders mapping colors identically.

### When a Panel Has Multiple Fields

Suppose a Table contains:

- `service`: text.
- `state_code`: number.
- `cpu_cores`: number.
- `latency_ms`: number.

Mapping `0 → Pending` must attach solely to **`state_code`**. Applying a `0` mapping panel-wide turns other numeric fields equal to 0 into “Pending”, breaking table semantics.

The solution is **Field overrides**:

1. Match the field by name or appropriate matcher, e.g., `Fields with name = state_code`.
2. Inside the override, configure **Value mappings** for that field only.
3. Confirm field names were not renamed by aliases/transformations; if renamed, the override matcher may stop matching.
4. Set separate Unit/Decimals/Cell type for `cpu_cores` and `latency_ms`.
5. Test rows containing `0`, as misapplied `0` mappings are the easiest bug to spot.

---

## 5. Prometheus Example: `up` to Meaningful Scrape Status

### 5.1. Nature of the `up` Metric

Prometheus generates `up` for scrape targets:

- `up = 1` generally means **the scrape succeeded**.
- `up = 0` generally means **the scrape failed**.
- **No `up` series** for a target occurs when the target drops from discovery, the metric falls outside range/lookback, labels mismatch, or the backend has no data.

Therefore labeling `up=1` as **“Application healthy”** overstates the evidence. It proves only that **Prometheus scraped the target**, not that HTTP requests succeed, 5xx is absent, or dependencies are stable.

Illustrative query:

```promql
up{job="checkout-api"}
```

If results return these instances:

| instance | Raw up | Label to display |
| --- | ---: | --- |
| `10.0.1.10:9090` | 1 | Scrape OK |
| `10.0.1.11:9090` | 0 | Scrape failed |
| `10.0.1.12:9090` | *(no series)* | No data in result set |

### 5.2. Building Stat/Table

- For **one instance**: a Stat panel can display **Scrape OK** or **Scrape failed**, provided Reduction picks an appropriate point.
- For **multiple instances**: use **Table** with an instance identifier field and numeric `up` field, or controlled Stat cards.
- Value mappings: `1 → “Scrape OK”` (green), `0 → “Scrape failed”` (red).
- Use **Last** or **Last (not null)** while checking sample timestamp; stale values do not guarantee current state.
- Never conflate **missing series** with `up=0`: a target gone from service discovery disappears from the table rather than turning into a “Scrape failed” row automatically.

### 5.3. Distinguishing Missing Metrics from Scrape Failures

Investigation workflow:

1. Open **Explore** or **Query inspector**, inspect raw series and `instance` labels.
2. Check whether `up` equals `0` or the query returns no series.
3. Inspect target health, scrape interval, service discovery config, and data source.
4. To detect **targets vanishing completely**, design queries/alerts against an expected target list, e.g., using inventory telemetry or PromQL `absent` in an appropriate context.
5. Do not use a blanket expression forcing **every No data into 0** without understanding semantics, as it can hide telemetry loss.

PromQL offers `absent()` and `absent_over_time()` for certain missing-series checks. Yet they cannot reconstruct a list of all expected targets without a reliable inventory source; alert rules must match scoped labels and expected lists.

---

## 6. Custom State Metric Example: From Numeric Code to History

Suppose an application exposes gauge:

```text
payment_worker_state_code{worker="worker-01",env="prod"} 1
payment_worker_state_code{worker="worker-02",env="prod"} 3
payment_worker_state_code{worker="worker-03",env="prod"} 2
```

Assuming code meanings from section 1. In Grafana:

- **Stat**: displays the latest state of one worker.
- **Table**: displays multiple workers in rows, with states and related columns.
- **State timeline**: shows workers transitioning between states over time.
- **Status history**: shows discrete state observations at individual timestamps.

### Querying State per Worker

```promql
payment_worker_state_code{env="prod"}
```

For timelines, pick **Range query** to retrieve samples over time and preserve **worker identity** from labels. For a current-state table, **Instant** mode may fit better depending on visualization.

### Why Must You Never Average Enum Codes?

Suppose a worker produces state sequence `0, 1, 2, 3`. The mean is **1.5**. Yet `1.5` is **not** a valid state. If Grafana selects Calculation **Mean** on the series, Stat displays `1.5` and matches no Value mapping.

For discrete enum codes:

- **Last/Last (not null)** fits when wanting the latest state and data is fresh.
- **Max** is usually **operationally meaningless** because a higher code number is not necessarily more severe.
- **Mean/Sum** of enum codes is almost always semantically wrong.
- To count failing workers, compute **count matching the state**, instead of summing codes.

Example count of failing workers, assuming one series per worker:

```promql
sum(
  payment_worker_state_code{env="prod"} == bool 3
)
```

This yields the **number of present workers** with code 3, not a state code to map. If a worker vanishes from data, the expression does not count it as healthy. Set Unit and inventory checks appropriately.

### State Labels and Identity Labels Differ

When a query returns multiple workers, mapping `3 → Failed` makes the **value** readable, yet you must keep **worker ID/instance**. Never overwrite the worker name with “Failed”, or on-call engineers won't know which worker needs attention.

---

## 7. HTTP Status: Numeric Codes, Strings, and Metric Labels

HTTP status is a common example because the same concept appears across data types.

| Source | Storage format | Approach |
| --- | --- | --- |
| SQL row | `status_code = 503` as number | Value/Range mapping on numeric field |
| JSON log | `"status": "503"` as string | Parse to number or string Regex/Value mapping |
| Prometheus counter | `http_requests_total{status="503"}` with sample = counter sum | **Status is in a label**; sample is not a status code |
| Trace span attribute | Status/error attribute per tracing schema | Check field type/attribute when extracted to table |

### 7.1. Never Apply Range 500–599 to a Prometheus Counter

Suppose Prometheus returns:

```text
http_requests_total{job="checkout-api",status="503"} 8200
```

Here:

- `status="503"` is a **string label**.
- `8200` is the **counter value**, i.e., cumulative request count.
- Applying Range mapping `500–599` to the **counter's numeric field** does not classify HTTP 5xx. It accidentally colors the cell whenever the counter happens to pass through 500.

To track HTTP 5xx, filter by label in the query:

```promql
sum(
  rate(
    http_requests_total{
      job="checkout-api",
      status=~"5.."
    }[5m]
  )
)
```

The output is **5xx requests/s**, not code 503. Title the panel `HTTP 5xx request rate`; do not map that numeric rate to “Server error” just because it tracks an error class.

### 7.2. Numeric SQL Status Codes

An SQL table returns rows:

| time | request_id | status_code |
| --- | --- | ---: |
| 10:00:01 | req-a | 200 |
| 10:00:05 | req-b | 404 |
| 10:00:08 | req-c | 503 |

You can apply Range mappings to `status_code`:

- `200–299` → **2xx · Success**
- `300–399` → **3xx · Redirect**
- `400–499` → **4xx · Client error**
- `500–599` → **5xx · Server error**

In a **Table**, alongside the grouped status column, keep **raw `status_code`** in another column or inspectable field. Both `401` and `404` are 4xx yet require different fixes; `500` and `503` differ too.

### 7.3. When Status Is String `"503"`

If a JSON log field is a string:

- Use exact string Value mapping `"503"`.
- Use an anchored Regex, e.g., `^5[0-9][0-9]$`, to group 500–599 strings.
- Or use a transformation/query to cast to integer, then apply numeric Range mapping.

Which approach fits depends on **schema and reuse needs**. If you need counts/math by HTTP class, normalizing types and grouping **before or inside the query** is usually easier to audit than UI-only text mappings.

---

## 8. Loki Logs: From Technical Strings to Readable States

Suppose an application emits JSON logs:

```json
{
  "time": "2026-12-08T10:03:20+07:00",
  "service": "checkout-api",
  "payment_state": "FAILED_TIMEOUT",
  "severity": "ERROR",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Loki/LogQL can parse JSON:

```logql
{service="checkout-api"} | json
```

Depending on ingestion path and display mode, results can hold log lines, extracted fields, or labels. To apply **Value mapping on `payment_state`**, ensure the panel actually exposes **`payment_state` as a distinct string field** in the data frame or Table; merely writing `| json` does not make every visualization turn keys into columns automatically.

Practical workflow:

1. Open **Explore → Loki**, run the query over a range with data.
2. Inspect raw logs and parsed JSON fields, verifying `payment_state` exists.
3. For **Table** output, select a query format and **Extract fields**/transformations fitting your data structure and version.
4. Check field type: string or number.
5. Add **Value mappings** for `QUEUED`, `RUNNING`, `SUCCEEDED`; add Regex for strings starting with `FAILED_` if allowed by the schema.
6. Use **Field overrides** so mappings apply only to `payment_state`, not `severity` or `trace_id`.
7. Keep `trace_id` intact and add a data link to Tempo when correlation/tracing is configured.
8. Test case variations, whitespace, unknown values, and late-arriving data.

### Do Not Turn Mapping into Erasure of Diagnostic Detail

If both `FAILED_TIMEOUT` and `FAILED_AUTH` display as “Failed”, operators see the high-level state yet still need to know whether it was a **timeout** or an **authentication error**.

Two good patterns:

- One **Display status** column with mapping and one **Raw code** column for drilldown.
- One summary panel by error class linking to a **Logs table** preserving detailed codes and trace IDs.

**Value mapping does not count cause distributions.** To get “count of `FAILED_TIMEOUT` lines by service”, compute counts in LogQL/SQL or appropriate transformations rather than merely relabeling rows as “Failed”.

---

## 9. SQL: When to Use Value Mappings vs. CASE

### 9.1. Keep Raw Codes and Map in the Panel

Suppose PostgreSQL table `payment_job_events` has:

- `occurred_at`: event timestamp.
- `job_id`: job identifier.
- `state_code`: numeric enum 0/1/2/3/9.

Query:

```sql
SELECT
  $__time(occurred_at),
  job_id,
  state_code
FROM payment_job_events
WHERE $__timeFilter(occurred_at)
ORDER BY occurred_at, job_id;
```

In a Table, the output fields are `Time`, `job_id`, and `state_code`. Apply mappings solely to `state_code`. This works well when you **want to preserve raw codes** and display formatting serves a single dashboard.

For State timeline/Status history, verify the data frame exposes **individual series/fields per job**; you may need to reshape “Time, job_id, state_code” into a suitable series structure. Changing mappings alone does not pivot tables or generate per-job time series.

### 9.2. Normalize with SQL CASE

If multiple dashboards and tools need consistent state labels, generate a text field in the query:

```sql
SELECT
  $__time(occurred_at),
  job_id,
  state_code,
  CASE state_code
    WHEN 0 THEN 'QUEUED'
    WHEN 1 THEN 'RUNNING'
    WHEN 2 THEN 'SUCCEEDED'
    WHEN 3 THEN 'FAILED'
    WHEN 9 THEN 'UNKNOWN'
    ELSE 'UNRECOGNIZED'
  END AS state_name
FROM payment_job_events
WHERE $__timeFilter(occurred_at)
ORDER BY occurred_at, job_id;
```

Advantages:

- Query returns **both raw code and normalized name** for cross-checking.
- Multiple panels share consistent semantics when queries/views are centrally managed.
- Downstream SQL or consumers can filter/group by `state_name` reliably.

Drawbacks:

- Mapping logic lives in queries; copy/pasting CASE across many queries risks drift.
- Schema updates require updating CASE/views; manage via version control.
- `UNKNOWN` label must stay clearly separate from **NULL/missing rows**.

### Decision Comparison

| Criterion | Grafana Value mapping | SQL CASE / normalized source |
| --- | --- | --- |
| Primary purpose | Text and colors inside a panel | Creates a new semantic field/value |
| Alters raw value in backend? | No | Query returns a new field; source rows remain untouched |
| Usable directly in SQL WHERE/GROUP BY? | No | Yes, in compatible queries/views |
| Included when exporting data? | Depends on export format and formatted/raw option | Returned query field is directly present |
| Maintenance scope | Dashboard/panel or override | Shared query/view/schema |
| Risk | Applied to wrong field or cosmetic only on one panel | Logic fragmentation if CASE is duplicated everywhere |

**Pick one source of semantic truth.** Status codes must be defined at a trusted source (app/schema), then presented consistently at either the query or Grafana layer.

---

## 10. State Timeline and Status History: Using Mappings to Read Progression

A timestamped set of states can be viewed from two angles.

### 10.1. State Timeline

**State timeline** works well when wanting to see **how long a state persisted**. For example, worker transitions:

```text
worker-01
10:00 ├── PENDING ──┤ 10:02 ├── PROCESSING ──┤ 10:05 ├── COMPLETED ──┤
worker-02
10:00 ├── PENDING ──┤ 10:01 ├── PROCESSING ────────┤ 10:06 ├── FAILED ──┤
```

Value mappings turn codes 0/1/2/3 into readable labels and colors along the bands.

**However, exercise strong caution:** When the backend emits only discrete samples, stretching a color from 10:02 to 10:05 reflects **how the visualization infers state between two timestamps**, not proof that the state was continuously measured every millisecond.

For events with **explicit start/end**, prefer real interval data; if using samples only, document cadence, unknown states, and data-loss gaps.

### 10.2. Status History

**Status history** inspects **discrete state samples** at individual observation/evaluation points, suited when each interval or sample should be read separately.

The exact same query and mapping behave differently:

- State timeline emphasizes **state duration**.
- Status history emphasizes **history of samples/states across observation slots**.

Depending on Grafana version, relevant options include showing values, row height, merge equal values, or connecting gaps. Never assume a display setting turns an unobserved gap into a verified state interval.

### 10.3. When State Timeline Is the Wrong Choice

Do not build a timeline from fields that are not true states:

- `http_requests_total` is a **monotonically increasing counter**, not a state enum.
- `p95_latency_seconds` is a **continuous quantity**; separating normal/warning bands requires explicit thresholds/new queries.
- A “payment failed” log is **one event**, not automatically a persistent job state.
- A `0/1` metric might measure **scrape success**, not comprehensive “application healthy/unhealthy”.

When deriving states from continuous metrics, write out the **classification formula**, test boundaries and noise first, and only then map codes to text.

---

## 11. Turning Continuous Numbers into State Levels: Mapping vs. Thresholds

Suppose error ratio is calculated from HTTP requests in Prometheus:

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

The output is a **fraction**, e.g., `0.032` meaning **3.2%**. The ops team defines provisionally:

- Below **2%**: Normal.
- From **2%** to below **5%**: Watch.
- **5%** or above: Critical.

This is an **illustrative policy**, not a universal SLO standard.

### 11.1. Range Mapping on Ratio

If keeping the raw `0–1` ratio, range bounds must be set at **0.02** and **0.05**, not 2 and 5.

| Raw ratio | Desired label | Color |
| ---: | --- | --- |
| `0.01` | Normal | Green |
| `0.032` | Watch | Yellow/orange |
| `0.09` | Critical | Red |

Watch exact boundary values `0.02` and `0.05`. If UI Range mapping endpoints feel ambiguous around equality, classify explicitly in the query/transformation or test boundary points thoroughly before production use.

### 11.2. Thresholds Have a Different Role

**Thresholds** mark numeric cutoffs to color values or show severity levels. **Value mappings** replace values with status names.

| Need | Usually appropriate tool |
| --- | --- |
| Keep number `3.2%` while coloring at 2%/5% | Thresholds + Unit |
| Display text “Watch” instead of `0.032` | Appropriate Range mapping |
| Plot when system switched Normal/Warning/Critical | Query classifying into state codes + State timeline |
| Trigger alert when error ratio stays above threshold | Alert rule with expression, window, pending period, and No Data policy |
| Compute error ratio aggregated over 30 minutes | Proper metric query logic, not UI mapping alone |

Colors from mappings and thresholds can both influence visualization styling depending on field/color mode settings. **Do not guess a rigid precedence rule across all panels**; inspect actual rendered colors after configuration, especially with overrides.

### 11.3. Classifying in PromQL When Real State Codes Are Needed

Suppose recording rule `checkout_error_ratio5m` computes valid values per service and preserves series when data exists. You can generate a binary alert code:

```promql
checkout_error_ratio5m{service="checkout-api"} > bool 0.05
```

In PromQL, `bool` comparison yields **1 when true** and **0 when false** for present, valid series; missing series **do not appear as code 0**.

You can map:

- `0 → Within threshold`.
- `1 → Over 5%`.

This is **query-computed classification**, distinct from display value mapping. Real alerting still requires breach duration, denominator reliability, stability, and No Data handling; a red panel cannot replace an alert rule.

---

## 12. State Distributions: Mapping Does Not Count Entities

The **Distributions and Status** chapter often asks both questions:

- “What **state** is Worker A currently in?”
- “Out of 50 workers, **how many** are failing/pending/running?”

Value mapping answers the first question well; the second requires a **data aggregation**.

Illustrative example where each worker has gauge `payment_worker_state_code` and code 3 means failed:

```promql
sum(
  payment_worker_state_code{env="prod"} == bool 3
)
```

The output is the **count of failing workers among present series**. Set Unit = count; do not map `3 → Failed` onto this result, because `3` here means **three workers**, no longer **code 3**.

### Illustrative Distribution Table

| State | Worker count |
| --- | ---: |
| Pending | 7 |
| Processing | 24 |
| Completed | 16 |
| Failed | 3 |
| Total | 50 |

To render a **Pie chart** or **Bar chart**, the table above must come from a query/aggregation counting workers per state. Value mappings supply readable labels, not the counting itself.

**Another trap:** If only 45 series remain because 5 workers lost telemetry, summing present states totals **45**, not 50. Dashboards should show expected worker inventory or freshness signals to catch silent monitoring dropouts.

### Unknown Must Have Clear Semantics

There are two distinct stories:

- **Application emitted code 9 = Unknown:** a valid observation indicating the application could not classify its state.
- **No row/sample at all:** no observation exists for the entity, due to query, ingestion, permissions, sampling, retention, or non-existence.

Lumping both into one “Unknown” cell without distinction leaves on-call engineers unsure whether to debug application logic or the observability pipeline.

---

## 13. Semantic Design, Color, and Accessibility

### 13.1. Colors Do Not Equal Good/Bad in Every System

Examples:

| State | Suggested color | Why |
| --- | --- | --- |
| Pending | Gray/blue | Normal if wait times are short |
| Processing | Blue | Informational, not yet success |
| Completed | Green | Finished per contract |
| Failed | Red | Needs attention or intervention |
| Unknown | Gray/orange | Uncertainty, check cause |

You do not need to paint **every state red or green**. If a job sits in “Pending” for 3 hours, that is a **wait-duration problem**, not a defect with code 0 itself. Design colors around operational semantics and SLAs, not just code numbers.

### 13.2. Do Not Rely on Color Alone

- Show **text labels** alongside colors or provide a legend.
- Check **contrast** in both dark and light modes.
- Avoid two barely distinguishable shades as the sole cue between “Warning” and “Critical”.
- Keep state/legend ordering consistent across panels.
- If someone exports CSV or views a grayscale screenshot, labels must remain meaningful.
- Never let mapping colors hide units or obscure inspectable raw values.

### 13.3. Concise Labels Without Losing Meaning

In a narrow Stat panel, use:

- “Pending”
- “Processing”
- “Completed”
- “Failed”
- “Unknown”

Yet the panel description must specify **subject and criteria**: e.g., “Latest payment job state per `payment_worker_state_code`, collected via Prometheus”.

A bare `OK` label is often too vague: OK for scraping, readiness, business requests, queue, or overall service health?

---

## 14. Missing Data, Data Freshness, and Stale States

A Stat panel may display “Completed” because **Last (not null)** picked the final sample from 15 minutes ago. If the worker disconnected, that is no longer a valid current state.

### Four Frequently Confused Cases

| Case | What raw data may look like | Mapping risk |
| --- | --- | --- |
| Fresh code `2` sent | Value 2, current timestamp | “Completed” accurate per contract |
| Stale code `2` | Last valid value = 2, old timestamp | “Completed” misleads as current |
| Fresh code `9` sent | Value 9, recent timestamp | “Unknown” is an app-emitted state |
| Series vanished completely | No data | Mapping 9/Null cannot synthesize a new state |

### Checking Freshness

For an active Prometheus gauge:

```promql
time() - timestamp(payment_worker_state_code{env="prod"})
```

This returns **seconds elapsed between the selected sample timestamp and evaluation time**. It is not a full ingestion-latency metric across all sources; once a series drops out of lookback, the query returns empty.

Also monitor:

- Scrape health / receiver backlog.
- Count of reporting workers vs. expected workers.
- Refresh interval aligned with scrape cadence.
- Separate No Data policies in alerts when needed.
- In Loki/SQL, distinguish **event time** from **ingestion time** before calling a record the latest state.

**Never coerce `No data` into code 0 just to keep a panel green.** That turns telemetry outages into fake healthy status.

---

## 15. Linking Metrics, Logs, and Traces When States Report Failure

Suppose a Table displays:

| Worker | State | Last updated | Trace ID |
| --- | --- | --- | --- |
| `payment-worker-01` | Failed | 10:03:20 | `4bf92f3577b34da6a3ce929d0e0e4736` |
| `payment-worker-02` | Completed | 10:03:25 | — |

The on-call engineer should proceed:

1. **Metric:** Confirm `payment_worker_state_code=3` and its onset time in Time series/State timeline.
2. **Log:** Query Loki by worker/job ID around 10:03 to read **raw error codes** such as `FAILED_TIMEOUT`.
3. **Trace:** If logs contain a propagated trace ID, open Tempo to inspect spans, wait times, and dependencies.
4. **Other evidence:** Check retries, deploy events, queue depth, database errors, and payment gateway events.
5. **Conclusion:** Document that mapping revealed only the **state**. Root cause must be proven with additional signals.

Value mapping helps operators spot “Failed” faster; it **does not create trace IDs** or **automatically link sources**. Data links, correlations, and variables must be configured separately with proper tenants/permissions and time ranges.

If logs contain multiple `FAILED_*` codes, a Table can show both the mapped “Failed” group and the raw code column so investigators retain exact reasons.

---

## 16. Field Overrides, Transformations, and Processing Order

A configuration that looks fine in one panel can break when switching sources if field types or names change.

### 16.1. Transformations Can Alter Fields Before Mapping Runs

Suppose an SQL query returns:

| job_id | state_code |
| --- | ---: |
| job-a | 2 |
| job-b | 3 |

After an **Organize fields** step renames `state_code` to `Status`, an override matching the **old name** stops applying. Similarly, if **Convert field type** casts numbers to strings, Value/Range mappings must be re-verified.

Debugging steps:

1. In **Inspect → Data**, check actual field names and types.
2. Identify transformations filtering, renaming, joining, or converting fields.
3. Temporarily disable suspect transformations to compare.
4. Check **Field overrides** target the post-transformation field names.
5. Test mappings on sample values and nulls.
6. Return to the dashboard and verify at real panel size and time range.

### 16.2. Value Mapping Does Not Create a New Field

- **Mapping:** `3` displays as “Failed”.
- **Transformation:** Can create a new `state_label` field via calculation/logic if supported.
- **SQL CASE:** Directly returns field `state_name='FAILED'`.
- **PromQL boolean comparison:** Produces a 0/1 series per expression.
- **Alert rule:** Evaluates conditions independently of panel coloring.

If multiple teams need status labels for **filtering, grouping, aggregation, or downstream APIs**, normalize data at the query/schema layer rather than relying solely on display mappings.

### 16.3. Permissions and Provisioning

- Only authorized users may edit/save dashboards.
- Value mapping is not an access control; hiding raw codes in a Table does not restrict reading underlying source data.
- When using dashboard JSON provisioning, version-control mappings/overrides alongside queries, field names, and schemas.
- If state code contracts change, update mappings **in sync** and audit related alert rules/queries.
- Never include logs/traces containing PII, tokens, or secrets in screenshots/tickets merely to illustrate mappings.

---

## 17. Practical Scenario: Payment Worker Dashboard Shows Wrong States

### Context

Operations uses three sources:

- **Prometheus:** Gauge `payment_worker_state_code{worker,env}`, codes 0/1/2/3/9.
- **Loki:** JSON logs with `payment_state` and `failure_reason`.
- **Tempo:** Traces linked via trace ID when instrumented.

A dashboard has three defects:

1. A Stat panel displays `2` instead of “Completed”.
2. A Table displays `cpu_cores = 0` as “Pending” because `0 → Pending` applies to **all numeric fields**.
3. Worker `worker-03` disappeared from Prometheus, yet another panel still shows “Completed” because **Last (not null)** pulls a stale sample.

### Part A — Verify the Contract

Confirm via instrumentation/schema docs:

| Code | Meaning |
| ---: | --- |
| 0 | Pending |
| 1 | Processing |
| 2 | Completed |
| 3 | Failed |
| 9 | Unknown |

Never edit mappings before confirming code meanings and schema version. Test the real query in Explore:

```promql
payment_worker_state_code{env="prod"}
```

Record worker labels, raw values, and latest timestamps. Use an absolute time range if reproducing an incident.

### Part B — Fix the Stat Panel

1. Select the Stat panel for a specific worker.
2. Pick an appropriate query and Reduction, e.g., **Last (not null)** paired with freshness checks.
3. Under Value mappings, define 0/1/2/3/9 with agreed text/colors.
4. Title it “Payment worker state — worker-01”.
5. Confirm raw `2` renders as “Completed”.
6. When fresh data is absent, surface freshness/No Data status instead of defaulting to “Completed”.

### Part C — Fix the Table

1. Open **Inspect → Data**, confirm fields `worker`, `state_code`, `cpu_cores`.
2. Remove the global mapping applying to all numeric fields.
3. Add an **override targeting `state_code` only**, applying the Value mappings.
4. Keep `cpu_cores` numeric with Unit (cores) so `0` still reads `0 cores`.
5. Test rows with codes 0, 2, 3 and CPU values 0, 0.5, 2.
6. Check cell text/background colors in the actual theme and table size.

### Part D — Investigate the Missing Worker

1. Compare workers reporting `up`/state metrics against the expected worker inventory.
2. Inspect scrape errors, service discovery, last sample timestamps, and backend status.
3. Never map `worker-03`'s absence to code 0 or “Completed”.
4. Check Loki logs to see whether the worker stopped, network failed, or the collector broke.
5. If a related trace exists, open Tempo to see which step failed—do not cite mappings as root-cause proof.

### Part E — Using State Timeline

1. Switch the state code query to **Range** for per-worker history.
2. Prepare per-worker data frames/series and verify time fields.
3. Select State timeline and apply code → label/color mappings.
4. Check state during missing-sample intervals; avoid claiming a worker maintained a state across data gaps.
5. Document cadence, time range, state code contract, and model limits.

### Completion Criteria

- Code 2 renders accurately as “Completed” **only on the state field**.
- `cpu_cores=0` stays numeric 0.
- Empty query results are distinguished from state code 9.
- Timeline does not turn missing samples into a confident state.
- Investigation links/paths exist to raw metrics, logs, and traces.
- Mappings and overrides are saved in dashboard/provisioning per team workflow.

---

## 18. Common Mistakes and Diagnosis

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `2` stays `2` instead of “Completed” | Mapping on wrong field; field type is string while mapping is numeric; override name mismatch | Check Inspect Data, type, and matcher |
| String `FAILED_TIMEOUT` stays raw | Regex case/prefix mismatch | Test real samples, use anchored pattern or Value mapping |
| `Null → Missing` has no effect | Query returns **no frame/series**, not a null field | Handle No data and expected inventory separately |
| `cpu_cores = 0` turns into “Pending” | Mapping applied to all numeric fields | Move mapping into a Field override for state code |
| Red color yet text stays `3` | Only thresholds set; missing Value mapping or Color mode differs | Check mapping text and color settings |
| Stat shows `1.5`, unmapped | Using Mean on 0/1/2/3 enum | Pick Last/proper logic; never average enums |
| Vanished worker still shows “Completed” | Using Last (not null) on stale sample | Check sample age and handle staleness |
| HTTP counter 503 mapped as 5xx | Mapping placed on counter sample instead of status label | Query/transform by status label properly |
| All 5xx codes treated as one cause | Range/Regex groups too broadly | Retain raw codes for drilldown |
| New code `4` renders as raw `4` | Mapping not updated when app added enum value | Maintain versioned state contracts and fallbacks |
| Timeline bridges across missing data | Visualization connects/extends states between samples | Inspect sampling, gaps, and data model |
| Colors differ between Stat and Table | Different Color mode, cell display, thresholds, or overrides | Check visualization-specific settings |
| Alert stays silent despite red panel | Panel mapping/thresholds are not alert rules | Inspect rule expression, evaluation window, No Data |
| Mapping looks fine yet Pie chart miscounts | Relabeled values without aggregating group counts | Compute distribution via query/transformation first |
| Trace ID lost when grouping states | Transformation dropped or merged identifier field | Retain raw fields or link to detail table |

### Query Inspector Diagnostic Sequence

1. Lock **service, environment, data source UID, time range, and query refId**.
2. Inspect **actual request**: query, filters, labels, macros/variables.
3. Inspect **response/Data**: check frames/rows, field names, number vs. string types, nulls.
4. Inspect **transformations**: type casts, aliases, reduce, join, filter.
5. Verify **Value mappings and Field overrides** match target fields.
6. Check **Stat Calculation / Table cell type / State timeline formatting**.
7. Cross-check **raw codes against contract**, testing multiple intentional values.
8. Verify freshness and No Data before concluding system health.

---

## 19. Self-Check Exercises

### Exercise 1 — Enum Mapping

An app defines `state_code=0` as *Succeeded*, `1` as *Running*, `2` as *Failed*. An operator reuses a mapping from another dashboard: `0 → Pending`, `1 → Running`, `2 → Completed`.

**Question:** Why is reusing this mapping dangerous? What must be done before fixing the panel?

### Exercise 2 — Value or Range?

A numeric `http_status_code` field contains 200, 201, 302, 404, 503. You need to display groups 2xx/3xx/4xx/5xx. Which mapping type should you choose? What must be checked at boundaries?

### Exercise 3 — String Regex

A string field returns `FAILED_TIMEOUT`, `FAILED_AUTH`, `RUNNING`, `SUCCESS`. Write a Regex mapping matching only strings starting with `FAILED_`. Why avoid an overly broad regex like `FAIL`?

### Exercise 4 — Missing and Zero

Prometheus `up{job="checkout-api"}` has two instances: A returns `1`, B returns `0`. Expected instance C emits no series.

**Question:** What three states must be distinguished? Should C be mapped to `up=0` immediately?

### Exercise 5 — Mean of State Codes

A worker has states `0, 1, 2, 3`. Stat Calculation is set to `Mean` and shows `1.5`.

**Question:** Is `1.5` a valid state? Which Reduction should be selected to see the latest state?

### Exercise 6 — Field Overrides

A Table has `state_code = 0` and `cpu_cores = 0`. Both display as “Pending”.

**Question:** Where is the fix? Why avoid global mappings across all numeric fields?

### Exercise 7 — Error Ratio

A PromQL query returns error ratio `0.06`, i.e. 6%. Ops wants to display **Critical** when the ratio is 5% or higher.

**Question:** If using Range mapping/thresholds on the raw field, what numeric cutoff corresponds? Can you infer an alert is firing?

### Exercise 8 — Distribution Counting

Five workers have state codes `0, 3, 3, 2, 1`. You want a distribution bar chart by state.

**Question:** Is Value mapping `3 → Failed` enough to create a bar “Failed = 2”? What step is required?

### Exercise 9 — Logs and Causes

Loki has `payment_state=FAILED_TIMEOUT` and `payment_state=FAILED_AUTH`. Grafana maps both to “Failed”.

**Question:** What else should you design so on-call engineers know the specific cause?

### Exercise 10 — State Timeline

You only have one `RUNNING` sample at 10:00 and one `SUCCEEDED` sample at 10:10, while the pipeline lost connectivity from 10:02–10:09.

**Question:** Can you conclude the job remained `RUNNING` throughout all ten minutes?

### Suggested Answers

1. **Never reuse mappings by code number while ignoring the source.** Here `0` means Succeeded, not Pending; `2` means Failed, not Completed. Verify schema/contract, version, and entity before building dedicated mappings.
2. **Range mapping** for numeric groups; test boundary points like 299/300/399/400/499/500 and handle out-of-range codes. If data is string, cast deliberately or use an appropriate Regex.
3. Regex `^FAILED_.*`. `FAIL` can accidentally match unrelated states containing that substring or miss other casings; check actual schema and edge cases.
4. A: **scrape OK**; B: **scrape failed**; C: **no data/series**. Do not force C to 0 without logic verifying expected targets and source outage.
5. **No.** Mean of enums does not yield a valid state. Use **Last** or **Last (not null)** with freshness checks, or an explicitly defined state expression.
6. The mapping scope is too broad. Use a **Field override solely for `state_code`**; keep `cpu_cores` numeric. Both fields can equal 0 with completely different meanings.
7. Raw cutoff is **0.05** when the field keeps a 0–1 ratio. Panel display “Critical” **does not prove** an alert rule fired; inspect rule query, evaluation, and breach duration.
8. **Not enough.** You need to **count/group by state** via query or transformations. True distribution: state 0 = 1, state 1 = 1, state 2 = 1, state 3 = 2.
9. Retain **raw state/`failure_reason`** in a column, tooltip, or drilldown, and add logs/traces links plus trace ID where available. “Failed” is just a summary label.
10. **Uncertain.** The missing-telemetry gap could hide other states; State timeline may visually extend a color across samples. Inspect event timestamps, collector gaps, and source data.

---

## 20. Pre-Publish Status Dashboard Checklist

- [ ] Verified **source and contract** of every status code.
- [ ] Did not assume `0=OK` or `1=FAIL` for all applications.
- [ ] Confirmed whether each field is **number, string, boolean, or null** before picking mappings.
- [ ] Selected the right **Value, Range, Regex, or Special** mapping for data traits.
- [ ] Tested **valid codes, unknown codes, range boundaries, nulls, No Data, and stale data**.
- [ ] Applied mappings **only to intended fields** via overrides, without corrupting CPU/latency/counters.
- [ ] Colors and text are meaningful, never relying on color as the sole signal.
- [ ] Avoided Mean/Sum on **enum codes** to infer a state.
- [ ] Distinguished **Prometheus labels** from **numeric samples** when mapping HTTP status.
- [ ] For State timeline/Status history, verified **time range, gaps, identity, and freshness**.
- [ ] For state distributions, built proper **counts/aggregations** rather than merely relabeling.
- [ ] Raw values remain inspectable via Explore/Inspect or detail fields.
- [ ] Thresholds and alert rules verified independently of display mappings.
- [ ] Logs and traces preserve error codes/trace IDs for root-cause analysis.
- [ ] Mappings/overrides version-controlled if dashboard is provisioned.
- [ ] Tested dashboard across environments/variables in the actual UI.

## 21. Summary and References

**Value mappings turn numeric codes or strings into human-understandable state labels without altering the underlying measurement.** Use **Value** for discrete enums, **Range** for numeric intervals, **Regex** for string patterns, and **Special** for special cases. Across Stat, Table, State timeline, and Status history, mappings speed up state comprehension when paired with verified field types, sources, timestamps, and entity identities.

Most importantly, to avoid misleading dashboards, **distinguish state codes from missing data**, **display colors from alert conditions**, and **state groups from incident root causes**. When verifying, open Explore/Query inspector to check raw values; when diagnosing causes, pivot to Loki logs and Tempo traces with full context.

Official references by Grafana version:

- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/state-timeline/)
- [Grafana — Status history visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/status-history/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
