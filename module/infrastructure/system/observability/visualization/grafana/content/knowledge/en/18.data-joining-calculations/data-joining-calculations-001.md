# Choosing a Join Key by Time, Identifier, or Labels

A Grafana dashboard displays **requests/s**, **HTTP 5xx/s**, and **p95 latency** for each service. The dashboard author uses **Join by field** to place the three metrics as columns in a single table. The result looks clean, yet the “checkout” row pulls its request rate from production and its error rate from staging, or an inventory value gets joined onto checkout simply because two series share the same timestamp. This is a **join key selection error**: the source numbers may all be accurate, but the relationship between them has been modeled incorrectly.

This lesson belongs to the **Data Joining and Calculations** chapter in the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Within this module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible data sources; and use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. Here we focus on the question **“what makes two records truly belong to the same entity or point in time?”**, before choosing a field in Join, Merge, or a subsequent calculation.

After this lesson, you will be able to:

- Choose a **Time**, **identifier**, or **label** key based on the observation unit of the result.
- Explain why “same timestamp” does not necessarily mean “same service,” and “same service” does not necessarily mean “same point in time.”
- Verify key **uniqueness**, completeness, and stability; and identify 1–1, 1–n, and n–n joins.
- Distinguish **multiple labels** from a **composite key** that includes environment/cluster/tenant.
- Determine when to **join at the source** (PromQL/SQL), when to use **Grafana transformations**, and when to link through Explore instead of forcing a data join.
- Handle nulls, missing series, misaligned timestamps, duplicate identifiers, sampled data, and unintended row multiplication.
- Complete a hands-on lab with a control dataset and verify all inputs and outputs.

## 1. What Question Does a Join Key Answer?

A **join key** is the field or set of fields used to determine which record on side A corresponds to which record on side B. Having two records share a value is not enough; the key must represent the **right entity, right scope, and right observation unit**.

Three common key categories in system observability dashboards:

| Key Category | Examples | When Appropriate | Risk If Used Alone |
| --- | --- | --- | --- |
| **Time** | `Time = 10:05:00 UTC` | Two time series of the same quantity/scope aligned to evaluation points | Same timestamp but different service, instance, or region |
| **Identifier** | `service_id`, `trace_id`, `span_id`, `deployment_id` | Two tables containing information for the **same entity/event** | ID may only be unique within a tenant/cluster or may be reused |
| **Labels** | `service`, `environment`, `region`, `status` | Metric/log series already grouped by the same one or more dimensions | Joining solely on `service` can mix prod/staging or multiple pods |

A final row meaning **“checkout in prod at minute 10:05”** actually requires three dimensions of information: **service + environment + time bucket**. Choosing only `Time` or only `service` can leave the key incomplete.

### 1.1. Determine the Grain Before Determining the Key

**Grain** is the unit that each resulting row or point represents. Examples:

- “One row per **service in an environment at the current time**.”
- “One row per **service and per minute**.”
- “One row per **client → server in a 5-minute window**.”
- “One row per **trace ID**.”
- “One row per **span ID within a trace**.”
- “One row per **log event**.”

Two tables can be joined safely when you know how one row in A relates to one or more rows in B **according to the defined grain**. If A has one row/service and B has multiple rows/service/route, joining only on service can multiply rows: that might be intentional for a detailed route report, but it is **no longer** one row/service.

### 1.2. Input and Output Relationship Model

```mermaid
flowchart TD
    Q["Query A and B Results"] --> G{"What grain do the two tables have?"}
    G --> T["Same time series and entity"]
    G --> I["Same event/entity with ID"]
    G --> L["Same grouping by labels"]
    T --> TK["Check Time + series identity"]
    I --> IK["Check ID + uniqueness scope"]
    L --> LK["Check label set + cardinality"]
    TK --> V["Verify uniqueness, nulls, timestamps"]
    IK --> V
    LK --> V
    V --> J["Verified Join"]
    J --> C["Calculations / table / drilldown"]
```

Do not pick Join by field simply because a field named `Time` or `service` appears in both frames. **Identical names do not prove identical semantics**.

## 2. Decision Flow: Time, ID, or Labels?

Before selecting a field in Grafana, answer four questions:

1. **What does one row/point on each side represent?** A service, an instance, a trace, a minute, or a request?
2. **Which pairs of rows truly correspond?** Same timestamp, same trace ID, same client–server pair, or same label set?
3. **Is the key unique within that scope?** If not, how many B rows will each A row match?
4. **Are multiple attributes needed to disambiguate?** For example, `(environment, cluster, service)` or `(service, Time)`.

### Quick Selection Matrix

| What do you want to build? | Target Grain | Key / Join Condition to Verify |
| --- | --- | --- |
| A Time series with request rate and 5xx rate for the same service | `service × evaluation time` | **Time** after fixing the service; if multiple services exist, service identity is also needed |
| Table of “current” RPS/p95 across multiple services | `environment × service` | **Labels** environment/service, typically using Instant/Reduce to one value per service |
| Table comparing metrics across multiple regions | `environment × region × service` | **Full label set**, not just service |
| Ownership metadata for a service list | `service_id` in a catalog | Stable **identifier**, scoped by tenant if needed |
| Joining log events with trace information | `trace_id` and sometimes `span_id` | **Event identifier**; one trace has many logs/spans |
| Service dependency table | `client × server × environment` | **Directed relationship label set**; caller differs from callee |
| Counting error logs per time interval | `service × time bucket` | **Service identity + time bucket** after aggregation |
| Comparing deployments against p95 fluctuations | `service × environment × deploy time` | Usually requires **time correlation**, not a forced equality join |

**Practical tip:** document the expected grain and key directly in the panel description or dashboard documentation. This is especially important when others change queries, add labels, or import the dashboard into another environment.

## 3. Grafana Receives Frames, Not Business Keys Automatically

Grafana processes query results as **data frames**. Each frame has fields, rows, data types, and may have labels attached to the series/field. **Join by field** is a transformation that operates on this structure; it does not automatically understand that `service="checkout"` is the same entity as `app_name="checkout-api"`.

| Component | Role | What to Verify |
| --- | --- | --- |
| **Ref ID A, B, C** | Query identifier in the panel | Not synonymous with a field name or join key |
| **`Time` field** | Timestamp of the sample/row | Time type, timezone, and precision |
| **`Value` field** | A numeric result | Which metric/unit? A and B might both be named Value |
| **`service` field** | Business key in the table | Is it an actual field or only label metadata? |
| **Labels** | Metadata such as service, region, instance | Do they need to be converted to fields or aggregated first? |
| **Field type** | Number, String, Time, ... | Do both keys have the same type; are numeric values returned as text? |
| **Transformation output** | Frame(s) after a step | Does it change row counts, fields, or grain? |

For example, Prometheus might return series like:

```text
Query A series:
  labels={environment="prod", service="checkout", instance="pod-1"}
  Time=10:05:00
  Value=65

Query A series:
  labels={environment="prod", service="checkout", instance="pod-2"}
  Time=10:05:00
  Value=55
```

If you want a single `checkout` row with 120 requests/s, you must **aggregate by service** at the source or through a step with clear arithmetic semantics, rather than simply hiding the `instance` column. Joining by Time at 10:05 also does not combine the two series into the same service.

### Typical Data Flow for a Table

```text
PromQL A/B (one value/service)
  → verify frame/labels/Ref IDs
  → Labels to fields or table format if needed
  → normalize service field and metric aliases
  → Join by field on service
  → Add field from calculation / Organize fields
  → Table + units/thresholds/data links
```

This order is a **conceptual pattern**. Some queries already return a `service` field so Labels to fields is unnecessary; some versions/panels require different Merge/normalization steps. What matters is that **Inspect → Data** confirms the actual inputs to each step match.

## 4. Choosing a Time Key: Measurement Points Must Align

Joining on `Time` is appropriate when two time series need to be compared at the **same evaluation timestamp** while preserving the same series identity. However, two time series can have different timestamps due to scrape cadence, query step, offset, ingest lag, or different data sources.

### 4.1. Same Service but Mismatched Timestamps

Query A:

| Time (UTC) | service | requests/s |
| --- | --- | ---: |
| 10:00:00 | checkout | 100 |
| 10:01:00 | checkout | 120 |
| 10:02:00 | checkout | 80 |

Query B:

| Time (UTC) | service | errors/s |
| --- | --- | ---: |
| 10:00:30 | checkout | 5 |
| 10:01:30 | checkout | 6 |
| 10:02:30 | checkout | 2 |

If Join compares timestamps using **exact equality**, `10:00:00` does not equal `10:00:30`, so there is no complete joined row at that timestamp. An outer join can produce rows with only one numeric column; an inner join can be empty. Never fill in 0 and call it “no errors.”

### 4.2. Same Timestamp but Different Services

Query A:

| Time | service | requests/s |
| --- | --- | ---: |
| 10:05 | checkout | 120 |
| 10:05 | inventory | 80 |

Query B:

| Time | service | errors/s |
| --- | --- | ---: |
| 10:05 | checkout | 6 |
| 10:05 | inventory | 2 |

If you join **only on Time**, every row carries the key `10:05`; a relational many-to-many join can produce 4 combinations. Other frame-merging mechanisms can yield unpredictable tables. **Time is not a unique key** when multiple services exist at the same point in time.

The correct logical key in this example is **`(Time, service)`**, adding environment/region if multiple groups coexist.

### 4.3. Different Step, Calculation Window, and Time Bucket

- **Time range:** the entire From–To interval being viewed.
- **Step:** the spacing between evaluation points in a range query, e.g., 1 minute.
- **Rate window:** the lookback interval of `rate(counter[5m])` or `rate(counter[$__rate_interval])`.
- **Scrape interval:** the cadence at which Prometheus collects samples.
- **Time bucket:** the interval for grouping events/values in SQL or log metric sources.

Two points with the same `Time = 10:05`, where one value is `rate(...[5m])` and the other is `increase(...[1h])`, **do not represent the same unit or statistical scope**. Joining aligns the timestamp, but any subsequent calculation or comparison can still be wrong.

### 4.4. Where to Handle Misaligned Timestamps?

| Measure | When Appropriate | What to Watch Out For |
| --- | --- | --- |
| Query both A/B from the same data source, same step/range | Two metrics with the same cadence | Metrics can still miss samples or have different labels |
| Compute ratios directly in PromQL at the same evaluation time | Want the same timestamp and same labels | PromQL vector matching requires matching labels |
| **Resample** via Grafana server-side expressions where supported | Two series with different timestamps needing a common cadence | Fill/interpolation rules alter data semantics |
| **Time bucketing** in SQL/LogQL/source | Event data that needs interval grouping | Consistent timezone, bucket boundaries, and late-event policy |
| Use **Instant** and join on service/ID | Want a current-status Table | “Instant” does not guarantee all sources are fresh; check freshness |
| Do not join; place two panels side by side | When timestamps cannot be reliably aligned | Clearly document the two different sources/timescales |

**Do not “align” data by dropping the Time field and joining only on service** if you still need to interpret minute-by-minute changes. Doing so can pair a 10:00 value with a 10:15 value without anyone noticing.

### 4.5. Timezone and Precision

Two time columns both displaying “10:05” can differ due to timezone, seconds vs. milliseconds, or rounding boundaries. For example, an epoch timestamp in milliseconds is not equivalent to a seconds value with the same leading digits. With SQL, use standard timestamps and explicit time bucket rules; with dashboards, save absolute From–To bounds when reproducing an incident. **Identical display formatting does not prove timestamps are equal in the backend.**

## 5. Choosing an Identifier Key: Same Entity or Same Event?

Identifiers are useful when joining metadata, lookup tables, logs, or traces to a specific record. However, a display name is not always a canonical ID.

### 5.1. Service ID vs. Friendly Name

Table A (normalized metrics):

| environment | service_id | requests/s |
| --- | --- | ---: |
| prod | svc-checkout | 120 |
| prod | svc-inventory | 80 |

Table B (catalog):

| environment | service_id | owner_team | display_name |
| --- | --- | --- | --- |
| prod | svc-checkout | orders | Checkout API |
| prod | svc-inventory | stock | Inventory API |

The logical key is `(environment, service_id)`; the `display_name` field is only a human-readable name. If a staging environment also has service ID `svc-checkout`, joining solely on `service_id` can mix metadata when IDs are not globally unique.

### 5.2. Trace ID Differs from Span ID

A **trace** contains multiple spans; each span has its own identifier within the trace. Logs for the same request may share `trace_id` while having different span IDs or event timestamps.

| Information to Link | Usually Appropriate Key | Post-Join Grain |
| --- | --- | --- |
| A log containing a Trace ID to a Tempo trace page | `trace_id`, correct tenant/data source | **Link to a trace**, not one row/log |
| Trace-level metadata table | `trace_id` scoped by tenant | One row/trace if metadata is unique |
| Span-specific details | `trace_id + span_id` if source needs distinction | One row/span |
| Multiple log events in the same trace | `trace_id` may repeat multiple times | Can be one-to-many, not automatically 1–1 |
| Deployment metadata | `environment + deployment_id` per system | One deployment; may involve multiple services |

**Do not use `service` as a key to join an aggregate metric with every trace of that service**, and then label the result as per-request latency. Aggregate metrics and individual traces have different grains; in most situations use a **data link/drilldown** instead of a direct join.

### 5.3. IDs Need Clear Scope, Type, and Lifecycle

Before joining on an ID, verify:

- Is the ID **globally unique** or unique only within an environment/tenant?
- Is the ID a **string** or a **number**? `"0012"` and `12` can represent two different keys.
- Can the ID be **reused** across deploy/restart lifecycles?
- Can the ID be **null/empty** on either side?
- Is the ID consistent in letter casing and whitespace?
- Are there multiple records with the same ID due to versioning/updates? If so, you need **valid_from/effective_time** or a rule to select the record valid at that point in time.

Joining current metrics with **last month's owner metadata** can execute cleanly and still assign the wrong owning team. **An identifier key must also match on effective validity time.**

## 6. Choosing a Label Key: Right Label Set, Right Scope

Prometheus metrics typically distinguish series by **metric name and a set of labels**. Loki also uses stream labels; Tempo has resource/span attributes, though they do not necessarily map 1–1 to metric labels.

Suppose a system has two environments, each containing a `checkout` service:

| environment | service | requests/s |
| --- | --- | ---: |
| lab | checkout | 10 |
| prod | checkout | 120 |

And an error rate table:

| environment | service | errors/s |
| --- | --- | ---: |
| lab | checkout | 1 |
| prod | checkout | 6 |

If you join only on `service`, side A has two rows for checkout and side B also has two; lab–prod pairs can get mixed or multiplied. The logical key must be **`(environment, service)`**.

### 6.1. When Is `service` Alone Sufficient?

In a dashboard that already **filters environment=prod in both queries**, if each query returns **one row per service** at the same evaluation time, joining on `service` can be sufficient. However, these conditions must be documented and verified:

1. A and B **both filter production**.
2. Dropped labels such as `instance`, `pod`, and `route` have been aggregated properly.
3. Each service has **only one row** on each side.
4. Both queries share the same time semantics and the same tenant/data source context.

If the dashboard allows selecting `All environments`, or one query forgets the environment filter, **a service-only key is no longer sufficient**.

### 6.2. Are Labels Metadata or Real Columns?

In some formats, a Prometheus query returns:

```text
Frame series:
  labels: environment="prod", service="checkout"
  field Time
  field Value
```

In a Table after a **Labels to fields** step, this may be represented as:

| environment | service | Value |
| --- | --- | ---: |
| prod | checkout | 120 |

If you need Join by field on `service`, confirm that `service` is actually a field visible to the transformation, not just label metadata inside a series. **Labels to fields** or the appropriate Query Format can convert it, though merge/multi-frame effects depend on the data and Grafana version.

### 6.3. Do Not Confuse a Dropdown Label with a Backend Label

In a Grafana variable:

```text
Name: app
Label: Service
Selected Text: Checkout API
Selected Value: checkout
```

Queries may use `service="${app}"` in Prometheus, `service_name="${app}"` in Loki, and `resource.service.name="checkout"` in Tempo. The text “Service” on the dropdown is not a field to join on, and the Text “Checkout API” is not automatically equivalent to the Value `checkout`.

When labels across sources have different names or naming schemes (`checkout` vs. `checkout-api`), a **verified mapping table** is required. Changing the UI label does not make the underlying data share the same identifier.

### 6.4. Multi-Dimensional Labels Are Not Always Decorative

| Label | When to Keep in Key | When Safe to Aggregate |
| --- | --- | --- |
| `environment` | When comparing multiple environments | When both queries already filter a single environment |
| `cluster` | When service names repeat across clusters | When the goal is aggregating across the entire region/cluster set |
| `region` | When investigating slowness/errors by geography | When the true goal is a multi-region service-wide metric |
| `route` | When per-endpoint errors are needed | When service-wide metrics are desired and the aggregation method is valid |
| `status` | When distinguishing HTTP code groups | After selecting the right numerator/denominator |
| `instance`/`pod` | When investigating a single instance | When retrieving service-level metrics, usually via sum/aggregate |
| `tenant` | When multiple tenants exist with access constraints | Drop only when permissions and semantics allow |

**Keeping too few labels** can mix entities; **keeping too many labels** can create mismatched rows/series during a join. The rule for selecting labels starts from the target grain, not from the list of labels that happen to exist.

## 7. Composite Keys and Normalization: A Single Field May Not Suffice

A **composite key** is a tuple of values that must all match to identify an entity or measurement point, for example:

```text
service-level snapshot: (environment, cluster, service)
time series point:     (environment, service, Time)
service dependency:    (environment, client, server)
span:                  (tenant, trace_id, span_id)
```

In SQL, joining on multiple columns with `ON A.env=B.env AND A.service=B.service` is standard. However, **Join by field** in Grafana has UI/modes that vary across versions; you should not assume multi-field composite keys can always be selected directly.

### 7.1. SQL Multi-Column Join Example

Suppose two SQL tables `service_requests` and `service_errors` are already aggregated over the same window:

```sql
SELECT
    a.environment,
    a.service,
    a.requests_per_sec,
    b.errors_per_sec
FROM service_requests AS a
LEFT JOIN service_errors AS b
  ON a.environment = b.environment
 AND a.service = b.service
WHERE a.environment = 'lab';
```

This is illustrative SQL: the tables and fields must actually exist, and the data source/plugin must support SQL. **LEFT JOIN** preserves rows from A and can leave `errors_per_sec` as null when B has no matching row. That does not mean null = 0 errors.

### 7.2. If Grafana Only Conveniently Joins on a Single Field

You can handle this **at the source** to return a canonical, unique identifier within the target scope, for example:

```text
key = encode(environment, cluster, service)
```

A naive string concatenation like `env + "/" + service` can collide if components contain the delimiter. If using this approach, enforce a controlled escaping/encoding convention, or leverage an existing ID managed by a catalog system.

**Do not concatenate fields with an arbitrary string and assume uniqueness is solved.** Before and after generating the key, check whether two distinct tuples can produce the same key; watch for nulls, whitespace, casing, and normalization rule versions.

### 7.3. Normalize Before Joining, Without Losing Meaning

Common discrepancies:

| Data A | Data B | Treat as Identical Automatically? |
| --- | --- | --- |
| `checkout` | `Checkout` | Only when the identity contract confirms case-insensitivity |
| `checkout ` | `checkout` | Can trim when the source confirms trailing whitespace is meaningless |
| `prod` | `production` | Requires a formal mapping, never guess |
| `01` | `1` | Do not auto-cast if leading zeros in the ID are significant |
| `svc-checkout` | `checkout` | Requires an identity/alias catalog |
| `1700000000` (seconds) | `1700000000000` (milliseconds) | Must convert to the proper timestamp unit |

Improper normalization is more dangerous than a failed join, because it can silently merge **two genuinely different entities** without raising an error.

## 8. Checking Cardinality: 1–1, 1–n, or n–n?

When joining, the output row count depends on how many records share the same key on each side.

### 8.1. One-to-One (1–1): Ideal for a One-Row-Per-Service Table

| A | B | Desired Result |
| --- | --- | --- |
| one `checkout` row with requests/s | one `checkout` row with errors/s | one `checkout` row with both numbers |

The condition is that **each key appears only once in A and once in B** within the comparison scope.

### 8.2. One-to-Many (1–n): Can Be Valid, but Changes Grain

A:

| service | requests/s |
| --- | ---: |
| checkout | 120 |

B:

| service | route | errors/s |
| --- | --- | ---: |
| checkout | /orders | 4 |
| checkout | /payments | 2 |

Joining solely on `service` in a 1–n relational model places requests/s = 120 onto **both rows**. If you later sum the requests/s column, the result becomes 240 req/s even though the source total is 120. The fault does not lie in Query A, but in **multiplying a service-level total across route-level rows**.

The fix depends on the question:

- If you want one row/service: **aggregate B by service before the Join**.
- If you want one row/route: A also needs per-route metrics or a justified allocation rule; do not use service-wide requests/s as each route's requests/s.
- If the goal is finding error-prone routes: keep B by route in a separate table and link via drilldown.

### 8.3. Many-to-Many (n–n): Strong Warning

A has 3 rows for checkout (by pod), B has 4 rows for checkout (by route). A relational join solely on service can produce up to **3 × 4 = 12 combinations** for the same service. Implementations may handle or limit this case differently, but **it is no longer a one-row-per-service table**.

Do not patch this with `Distinct`, dropping duplicate rows, or Limiting to 1 row. Those operations mask a wrong grain choice and make subsequent calculations depend on whichever row happens to be picked.

### 8.4. Concrete Pre-Join Checks

| Check | Why Needed |
| --- | --- |
| Count total rows and distinct keys in A/B | Detects duplicate keys |
| Find keys with more than one row | Indicates many-to-many / one-to-many |
| Check whether keys have nulls or missing values | Avoids false matches or dropped rows |
| Compare sums of values before/after | Detects sum duplication caused by Join |
| Inspect at least two environments/services | Detects mixed scopes |
| Document input and output grain | Prevents mislabeling per-route as per-service |

If a metric has unit `requests/s` before Join, the sum of that column **does not necessarily remain preserved** after a 1–n Join. Do not use a post-Join sum as a system-wide KPI without verifying against duplication.

## 9. Inner Join, Outer Join, and Missing Values

The join type determines whether rows **without a matching key** are kept or dropped. In Grafana, **Join by field** may offer modes such as Inner and Outer for time series or tabular data depending on the version. Verify the available options and actual output.

### 9.1. Example of One-Sided Missing Data

Query A:

| service | requests/s |
| --- | ---: |
| checkout | 120 |
| inventory | 80 |
| catalog | 200 |

Query B:

| service | errors/s |
| --- | ---: |
| checkout | 6 |
| inventory | 2 |

**Inner join** on service typically keeps only checkout and inventory:

| service | requests/s | errors/s |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |

An appropriate **Outer join** can keep catalog:

| service | requests/s | errors/s |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |
| catalog | 200 | — |

**Having no errors/s for catalog does not automatically equal 0 errors/s.** It may be due to an uninstrumented counter, a missing series after filtering, or a collection failure.

### 9.2. When to Use Inner?

Use inner when the question strictly concerns entities that have complete data on **both sides** and dropping rows is acceptable—for example, an offline analysis requiring both measurements. However, system health dashboards frequently need to spot **entities missing telemetry**; an inner join can erase the very rows that need alerting.

### 9.3. When to Use Outer?

Use outer when you want to see entities present in one source but absent in another. After the Join, you must:

- Display null/No data cells **distinctly from 0**.
- Guard division/calculations when the numerator or denominator is absent.
- Use a service catalog independent of telemetry if you need to retain **every expected service**, even when both A and B are missing.
- Verify what a null in a numeric field means; some nulls come from **unmatched keys**, while others come from a **query returning a null sample**—two different reasons.

### 9.4. Outer Join Does Not Fix Duplicate Keys

Outer can retain unmatched keys, but it does not turn an n–n join into 1–1. Before choosing inner/outer, **align both sides to the right grain**. Do not choose outer simply because the table looks fuller.

### 9.5. Missing Does Not Mean 0 or Error

| State | Interpretation |
| --- | --- |
| **Measured 0** | Data exists and the actual value is 0 per the calculation |
| **Null in a row after outer join** | No corresponding value on the joined side, or source data is null |
| **Query returns no series** | No results for selector/time range; cause must be investigated |
| **Query error/timeout/permission** | Unable to query; does not mean the metric is 0 |
| **0/0 in a ratio** | Undefined division, not a 0% rate |

If the `No value` field option displays “—”, that is a **display string**. It does not make the upstream query more accurate and does not fix join conditions. Include a scrape/freshness check panel or query error logs when the dashboard is used for on-call operations.

## 10. Prometheus Has Its Own Vector Matching: Do Not Confuse with Join by Field

Many simple metric joins **do not require** pulling two independent queries into Grafana and joining them. PromQL has a **vector matching** mechanism for binary operators between instant vectors: series are matched based on their label sets and keywords such as `on(...)`, `ignoring(...)`, or appropriate group modifiers.

### 10.1. 5xx Ratio: Matching by Environment and Service at the Source

Suppose the backend has counter `http_requests_total` with labels `environment`, `service`, `status`. For a service/environment-level SLI:

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
on (environment, service)
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Meaning:

- The numerator is **HTTP 5xx responses/s** aggregated by environment/service.
- The denominator is **all HTTP responses/s** in the same group.
- `on(environment, service)` selects the **label set used for matching**; `status` has been aggregated away on both sides.
- The result is a 0–1 ratio when series match and the denominator is valid.

Before using this in practice, verify that the counter/labels exist and that the denominator's definition of “all requests” matches the numerator's response set. If a service has no numerator series, the vector operator may **return no resulting series** for that service: that **does not automatically mean 0%**.

**Benefit:** Prometheus computes the ratio across matched series in the backend, avoiding joining two tables and dividing in the panel. The result can be reused in dashboards/alerting as permitted by the architecture.

### 10.2. `on`, `ignoring`, and Dropping Labels

| PromQL Syntax | Conceptual Meaning | What to Watch Out For |
| --- | --- | --- |
| `on(service)` | Match using only the `service` label | Wrong when the same service exists across multiple environments/regions |
| `on(environment, service)` | Match on both environment and service | Appropriate when there is one series/group per side after aggregation |
| `ignoring(status)` | Exclude `status` from the label set considered during matching | Still must control other labels like instance, region |
| `group_left` / `group_right` | Specifies a 1–n/n–1 relationship in eligible vector operators | Not a pass to “allow joining any n–n combinations” |

Example: Query A retains the `instance` label, while Query B is aggregated only by `service`. Direct division can fail to match due to differing label sets or multiple series on one side. Determine the desired grain and **aggregate consistently**; do not add `group_left` just to silence an error without understanding the series cardinality.

### 10.3. Many-to-Many Matching Is Not a Presentation Issue

PromQL generally requires appropriate uniqueness of series groups in vector matching; invalid many-to-many relationships in matching arithmetic operators can raise errors. This is a **signal of an unclear data model**, not something to bypass by arbitrarily dropping labels.

If A has data by `instance` and B by `route`, first decide the question: is the error rate at the service level, instance level, or route level? If service-level, aggregate both sides with `sum by(environment,service)` first, then divide. If route-level, both sides need the same route label and compatible event sets.

### 10.4. When to Choose PromQL vs. Grafana Join?

| Situation | Preferred Option to Consider |
| --- | --- |
| Ratio of two counters in the same Prometheus, same timestamp and labels | **PromQL vector matching** at the source |
| A table combining p95, RPS, and owner metadata from different queries | **Grafana transformations** or an intermediate table source |
| SQL tables with composite keys and complex join conditions | **SQL JOIN** at the source |
| Service-level metrics and multi-line raw logs | **Data link/Explore**, do not join by default |
| Aligning two series with offset timestamps | **Resample/normalize time** via an appropriate mechanism before calculating |
| Logic needed for an alert rule | Define using **data source queries/server-side expressions** compatible with alerting, not panel-only transformations |

A formula can be implemented at several layers; choose the layer that fits **semantics, reusability, permissions, load, and alerting**, not merely the fewest clicks in the UI.

## 11. Hands-On Join by Field in Grafana: Current Service Table

Goal: a **Table** with one row per service in `lab`, showing requests/s, errors/s, and error ratio. The least ambiguous approach regarding time is to use **Instant queries** evaluated at the same timestamp to get one value per service, then Join on `service`.

### 11.1. Query A: requests/s

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

### 11.2. Query B: HTTP 5xx/s

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Both queries share the **same environment filter** and are aggregated into **one series/service** per the metric logic. To illustrate the result when full data is present:

| service | A: requests/s | B: errors/s | B/A |
| --- | ---: | ---: | ---: |
| checkout | 120 | 6 | 5% |
| inventory | 80 | 2 | 2.5% |
| payment | 30 | 0.6 | 2% |

These are example numbers. To compute real figures, confirm that the metric and data are instrumented.

### 11.3. Verified Pipeline

```mermaid
flowchart LR
    A["A Instant: rate all requests"] --> L["Expose service as field"]
    B["B Instant: rate 5xx requests"] --> L
    L --> J["Join by field: service"]
    J --> C["Calculate B/A"]
    C --> O["Organize: names, units, columns"]
    O --> D["Table + drilldown"]
```

Steps:

1. Create a **Table** panel and select the right Prometheus data source UID.
2. Run A and B in **Explore** first, verifying `service` labels and meaningful values.
3. Set query options appropriate for **Instant**; confirm the panel receives **one value per service**, not hundreds of timestamps.
4. Use **Labels to fields** or the appropriate query format when needed to turn `service` from a series label into a **field**; record the actual output.
5. Distinguish the two value fields via aliases/data formatting: `requests_per_sec` and `errors_per_sec`. Default names may be `Value`, `Value #A`, etc., depending on the plugin.
6. Select **Join by field** on `service` after confirming the frames contain this field. Choose inner/outer deliberately.
7. Use **Add field from calculation** after the Join for `errors_per_sec / requests_per_sec`, naming it `error_ratio`.
8. Use **Organize fields** after the calculation to rename, reorder, or hide unneeded presentation fields.
9. Set units: requests/s, errors/s, and **Percent (0.0–1.0)** for error_ratio.
10. Open **Inspect → Data** and Query Inspector to confirm two services have distinct Values and total rows were not multiplied.

This is a **conceptual workflow**, not a guarantee that field names or Join modes are identical across all versions. If a transformation returns an unexpected number of frames or fields, inspect that step's output before continuing.

### 11.4. What Happens If You Join by Time Instead of Service?

If A and B are both Instant at the same timestamp, all services may carry the **same Time value**. Joining on Time can cross-pair services or merge series with the wrong key; the result may look like “one row with multiple columns” without preserving each service. For the table in this section, **service** is the matching unit; Time indicates evaluation timestamp and is not enough to distinguish rows.

### 11.5. Catching a Step That Drops the Key

Suppose you place **Organize fields** to hide/remove `service` before the Join. Then the Join no longer has the key field. If you set **Filter fields by name** to keep only `Value` before the calculation, the two numeric fields may become indistinguishable. A good order is:

```text
Query → normalize/expose keys → Join → Calculation
      → Organize/Filter at the end → Sort/Limit when needed
```

If you want the Top 3 services by error_ratio, **Sort descending first, then Limit 3**. Putting Limit before Sort can discard high-error services right at the start.

### 11.6. Service-Level Is Not Route-Level

If Query B is changed to `sum by(service,route)` while A remains `sum by(service)`, joining solely on service can multiply one service-wide requests/s across multiple routes. In that case, B/A **is not the error rate of each route** because the denominator is not per-route. You must aggregate B back to service or obtain a proper route-level denominator.

## 12. Joining Logs and Traces: Use Event Keys, Preserve Context

Prometheus metrics typically aggregate over a time interval and many requests. Loki stores logs, while Tempo stores traces/spans. Data from these three sources have different grains, so before joining, ask: **does the on-call responder need a single combined table, or navigation to detailed evidence?**

### 12.1. LogQL: If a Trace ID Exists, You Can Link

Suppose checkout JSON logs have fields `trace_id`, `span_id`, `route`, `status`, and `duration_ms`, with Loki label `service_name`:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

This query is an example; pipeline parsing, the `status` field, and the comparison must be verified on real LogQL/log sources. A log line with a valid `trace_id` can have a **data link to Tempo** to open that trace.

Do not join millions of log events with **a single request rate row** for checkout solely on `service`: the join copies the aggregate value onto many log rows, creating the illusion that each log has “its own” 120 requests/s.

### 12.2. Tempo: Traces and Spans Have Different Identifiers

An example TraceQL query in a supported environment:

```traceql
{ resource.service.name = "checkout" }
```

Trace search results may include Trace IDs and other fields depending on the data source/version. To join a **specific log** with a **specific span**, a composite key can be `(trace_id, span_id)` if both sides record those fields accurately; whereas to open the entire trace from a log, `trace_id` is usually sufficient for a **navigation link** within the right tenant/backend.

A trace can contain many spans; a span can emit many log events; joining on `trace_id` can be 1–n or n–n. **Span timestamps also differ from metric time buckets** and do not align automatically by equality.

### 12.3. When Linking Metrics to Logs by Time

There are two approaches:

- **Correlate via dashboard:** select the Time series interval where error rate spikes, keep From–To, and filter service/environment in Loki Explore. This is usually the simplest approach and least likely to break grain.
- **Aggregate logs into a metric first:** count log events by the same service/time bucket and place them beside the metric, but only when events, labels, and windows are clearly defined, and with the understanding that **log lines do not default to requests**.

Example LogQL metric query counting log lines containing `timeout` over 5 minutes:

```logql
sum by (service_name) (
  count_over_time(
    {environment="lab", service_name="checkout"} |= "timeout" [5m]
  )
)
```

The value is the **number of log lines in a 5-minute window** (per the query's semantics), not calls/s. To compare against request rate, you must address **differences in unit, timestamp, and window**, rather than dividing two incompatible quantities.

### 12.4. Trace Sampling and Missing Data

Traces may be subject to sampling, incomplete context propagation, or short retention; the absence of a matching trace at the time of an error **does not prove the request did not exist**. Do not use the count of found traces as the denominator for total requests without verifying coverage/sampling. When full-traffic statistics are needed, prefer properly instrumented metrics.

### 12.5. Minimum Requirements for a Cross-Source Join

| Requirement | Must Answer |
| --- | --- |
| **Same entity/event** | Is there a normalized ID across both sources? |
| **Same scope** | Are tenant, org, environment, and data source correct? |
| **Same effective time** | Are event time, ingest time, and Time bucket compatible? |
| **Cardinality** | How many logs/spans per trace? How many requests per service? |
| **Coverage** | Is there sampling, missing logs, line limits, or retention? |
| **Types and units** | String IDs, duration ns/ms/s, count vs. rate? |
| **Goal** | Need a combined metric calculation, or just drilldown? |

If the answer is unclear, **do not force a join** simply because two fields share a name. A context-preserving link is usually more honest than a misjoined Table.

## 13. After Joining, Choose Calculations Matching the Grain

A join with the right key can still produce a wrong table if the **subsequent calculation is wrong**. Specifically, ratios, means, percentiles, and time-based aggregations follow different rules.

### 13.1. Error Ratio: Numerator and Denominator Must Share the Same Event Set

Suppose the post-Join Table has:

| service | requests_per_sec | errors_per_sec | error_ratio |
| --- | ---: | ---: | ---: |
| checkout | 120 | 6 | 0.05 |
| inventory | 80 | 2 | 0.025 |

Formula:

\[
\text{error ratio}=
\frac{\text{HTTP 5xx responses/s}}{\text{all HTTP responses/s}}.
\]

Conditions for `0.05` to actually mean **5%**:

- Numerator and denominator are measured for the **same service, environment, and time window**.
- Same event definition, e.g., the same HTTP responses population.
- Positive denominator with sufficient data.
- No row multiplication from the Join.
- Both fields have type Number, not strings formatted with a percent sign.

**Field options** can format `0.05` as 5%, but cannot fix a numerator coming from lab and a denominator coming from prod.

### 13.2. Average of Ratios Differs from Ratio of Sums

Two illustrative intervals:

| Minute | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| 10:00–10:01 | 10 | 1 | 10% |
| 10:01–10:02 | 1,000 | 20 | 2% |

Taking the **Mean** of the two ratios:

\[
\frac{10\%+2\%}{2}=6\%.
\]

Ratio over all requests:

\[
\frac{1+20}{10+1000}
=\frac{21}{1010}\approx2.08\%.
\]

The two results answer **two different questions**. If the goal is the error ratio across all requests in the two minutes, compute from **total errors / total requests** or appropriate counter increases. If you want the arithmetic mean of per-minute ratios, 6% is the result of that definition. **Do not choose Reduce Mean simply because the previous step already produced ratios.**

### 13.3. P95 Cannot Be Simply Summed or Averaged

If you have per-pod p95 latency, you cannot compute service-wide p95 by averaging the p95 values. With classic histograms, you must aggregate buckets with the `le` label properly, then run `histogram_quantile` on the aggregated distribution. Without underlying distribution data, service-wide p95 cannot be reconstructed accurately from component p95s alone.

A Table joined on service can place **p95 and requests/s side by side** for reading, but that does not mean the two numbers can be added or divided.

### 13.4. Rate and Count Have Different Units

For example:

```promql
rate(http_requests_total{service="checkout"}[5m])
```

returns average rate per second per series, whereas:

```promql
increase(http_requests_total{service="checkout"}[5m])
```

returns the **estimated counter increase over 5 minutes** per series. Both handle counter resets per PromQL semantics. A Join at the same timestamp does not turn a rate into a count. To compare in a Table, give them separate names/units or convert intentionally to the same quantity.

### 13.5. Order of Reduce and Join Also Changes Meaning

Given two range queries A and B:

```text
Option A:
  Reduce A and B to one value/service
  → Join by service
  → Calculate errors / total

Option B:
  Align service + Time
  → Calculate ratio at each timestamp
  → Reduce Mean of ratio
```

Option A can compute a ratio from window-defined totals or rates; Option B computes the average of per-point ratios. Do not treat the two pipelines as equivalent when traffic fluctuates. Start from the statistical requirement, then choose the key and transformation order.

## 14. Verifying Join Inputs and Outputs at Every Step

A post-Join table with many columns does not mean the columns were joined correctly. The verification process should establish a **data contract** before and after each step.

### 14.1. Contract Table

| Stage | What Input May Contain | Output to Achieve | Criteria |
| --- | --- | --- | --- |
| Query A/B | Time, Value, labels `service`, `environment` | One value per service or series by timestamp | Same scope/time semantics |
| Normalize | Label metadata, default field names | `service` field, clearly named rate columns | Correct field types and Values |
| Join | A and B with matching keys | One row/service with both rates | No unintended dropped or multiplied rows |
| Calculation | `requests_per_sec`, `errors_per_sec` | `error_ratio` field | Valid formula / zero denominator handling |
| Organize | Calculated table | Readable column names, order, and units | Do not drop keys still needed for links |
| Sort/Limit | Numeric `error_ratio` field | Prioritized list by ratio | Sort before Limit |
| Data link | Service ID, environment, Time | URL to exact target | No mixed sources, tenants, or timestamps |

### 14.2. How to Verify in the UI

1. Open query A then B in **Explore** to understand raw values and labels.
2. In the panel, open **Inspect → Data** or the equivalent tool to view frames **before/after transformations** if supported by the version.
3. Temporarily disable transformations **after** the step under inspection or use a lab copy panel to avoid disrupting a production dashboard.
4. Record frame count, row count, field types, key fields, and the returned key list.
5. Take two concrete cases—`checkout` and `inventory`—and cross-check each query's values against the joined table.
6. Test at least one key **missing from B** and one **duplicate key** to observe whether results drop or multiply.
7. Open the data link on each row to confirm the right Value for service, environment, and From–To.

Do not assume a UI element named “Join by field” automatically infers all labels as a composite key. Inspect the actual frame structure and **a dataset with hand-calculated results**.

### 14.3. Minimum Control Test Cases

| Case | Why Testing Is Necessary |
| --- | --- |
| Two different services at the same timestamp | Catches joining erroneously on Time alone |
| One service in both lab and prod | Catches joins missing environment |
| One service with multiple pods | Catches wrong grain / row multiplication |
| A service present in A but absent in B | Compares inner/outer and null state |
| Two queries with timestamps offset by 30 seconds | Checks time alignment |
| A row with denominator requests/s = 0 | Checks undefined ratio handling |
| An ID with leading zeros or different casing | Checks normalization / key types |
| Logs and traces sharing a trace ID with multiple spans | Catches many-to-one / one-to-many |

An example with only two complete rows, unique keys, and identical timestamps will not expose most of these defects.

## 15. Performance, Permissions, and Provisioning

### 15.1. Join at the Source to Reduce Data When Appropriate

If SQL has millions of events, a `JOIN` and `GROUP BY` with the right key in the backend can drastically reduce the data transferred to Grafana. If you need a ratio of two Prometheus counters, an appropriate PromQL expression is also typically more efficient and reusable than two independent queries plus multiple panel transformations.

However, **there is no absolute rule that “joining at the source is always faster”**: performance also depends on indexes, cardinality, query planner, cross-source data, remote reads, and caching. More importantly, **never corrupt grain for the sake of optimization**.

### 15.2. Choose the Right Key Field to Avoid Row Explosion

With `n_A(k)` rows in A and `n_B(k)` rows in B sharing key `k`, a relational many-to-many join can yield up to `n_A(k) × n_B(k)` rows for that key. A dashboard that suddenly slows down after adding a Join can signal **multiplying cardinality**, not necessarily a Prometheus/Loki/Tempo outage.

Check:

- Have queries already aggregated to the needed grain before the Join?
- Is a multi-dimensional key missing environment/cluster/route?
- Are there too many series due to high-cardinality labels like pod, paths with IDs, or trace IDs?
- Should there be a Top N Table before drilling down to a multi-row detail view?
- Is auto-refresh set too aggressively on a heavy join?

### 15.3. Sensitive Keys and Multi-Tenancy

A `tenant` dashboard variable, a `customer_id` field, or a link carrying `trace_id` **is not a security boundary**. Users must be properly authorized in Grafana, the data source, and the backend. Do not join or share across tenants based on matching IDs; tenant/environment may need to be in the key as well as in query policies.

Do not embed tokens, API keys, credentials, or private data into fields/URLs merely for join convenience. For logs/traces containing sensitive content, follow your organization's access and redaction policies.

### 15.4. Provisioning and Schema Durability

When dashboards are managed via JSON/provisioning or version control:

- Keep target environment data source UIDs and query permissions accurate.
- Re-verify Query Format and how labels are represented as fields after importing or upgrading Grafana/plugins.
- Keep field names/aliases stable if Joins, Calculations, or overrides reference them.
- If a logical key is constructed by transformation or query, document the **ID generation rule** and data contract version.
- Verify which Join modes (Inner/Outer/Time series/Tabular) the target instance actually supports.
- Inspect a sample result after deployment rather than only verifying that the dashboard import succeeded.

A clean import does not guarantee a Join preserves row counts, keys, or units. Changing a label name from `service` to `service_name` is enough to break steps depending on the old field.

## 16. Investigation Scenario: Same Service Name Across Lab and Production

**Hypothetical scenario:** an operations dashboard needs to compare checkout's request rate and 5xx rate. The author filtered `environment="prod"` in Query A, but forgot the environment filter in Query B, leaving both lab and prod.

### 16.1. Actual Data in the Example

Query A:

| environment | service | requests/s |
| --- | --- | ---: |
| prod | checkout | 120 |

Query B:

| environment | service | errors/s |
| --- | --- | ---: |
| lab | checkout | 1 |
| prod | checkout | 6 |

**Production's error ratio must be `6/120 = 5%`**, not `1/120 ≈ 0.83%`.

### 16.2. Key Selection Mistake

If you join only on `service`, there can be **two matches** in B for row A: `checkout/lab` and `checkout/prod`. An implementation might multiply rows or pick/merge via its own rules; either way, the `service` key **is insufficient to guarantee only prod 5xx errors are taken**. If the table subsequently applies Reduce/Limit or displays a single “checkout” row without environment context, an on-call engineer can unknowingly read a ratio computed across two different environments.

### 16.3. Fix Starting from the Business Question

Explicit requirement: “One row for **checkout in production, within the same evaluation window**.”

Two sensible approaches:

**Approach 1 — Filter both A and B to production**, aggregate by `service`, then Join on service once each side has a single row:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

**Approach 2 — Retain multiple environments**, aggregate and Join on the logical key `(environment, service)` using a mechanism supporting composite keys or at the source:

```sql
SELECT
  a.environment,
  a.service,
  a.requests_per_sec,
  b.errors_per_sec
FROM service_requests AS a
JOIN service_errors AS b
  ON a.environment = b.environment
 AND a.service = b.service;
```

Both the query and SQL pattern here are illustrative and do not assert that the metric or SQL tables exist in any specific environment.

### 16.4. Post-Fix Verification

1. Inspect interpolated queries and selectors for A and B.
2. Cross-check a `prod/checkout` row against independent data in Explore.
3. Confirm the Join does not produce a `lab/checkout` row in a prod-only table.
4. Verify `requests/s` and `errors/s` share the same rate window and timestamp.
5. With the illustrative data, the table must show 120, 6, and 5%.
6. Verify production query permissions and the data link URL from the checkout row.

**Proven conclusion:** the dashboard error came from an insufficiently scoped join key/filter, not a sudden change in prod metrics. **Unproven conclusion:** the root cause of the HTTP 5xx errors is a specific dependency; corresponding logs/traces/time series are required to investigate.

## 17. Diagnosing Join Key Selection Errors

When a Table is wrong, do not adjust colors or rename labels before inspecting input/output relationships.

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Two services merged into one row by Time | Joined only on `Time`, missing `service` | Look for multiple rows at the same timestamp; define composite key |
| No rows match by Time | Timestamps offset by step, scrape cadence, timezone | Check exact timestamps and query range options |
| Table shows two different checkout rows | Mixing lab/prod or multiple instances/routes | Check environment/cluster and grain on both sides |
| Requests/s doubled after Join | 1–n / n–n relationship duplicated an aggregate field | Compare totals/row counts before and after |
| A service disappears after Join | Inner join; side B lacks the key | Test outer join and inspect B independently |
| A service has null errors/s | Query B missing series or key mismatch | Compare IDs/labels/typing and data source |
| Join does not recognize `service` field | `service` is still label metadata | Check Inspect Data, format, or Labels to fields |
| Fields named `Value` cause calculation to pick the wrong one | Stable aliases/field names not set | Distinguish Ref IDs and field names before Join |
| `trace_id` join produces too many rows | One trace has many logs/spans | Define grain and consider linking instead of Joining |
| Metadata join maps to wrong team | ID collides across environments or stale metadata | Scope IDs and use effective timestamps |
| Values look right but ratio changes on zoom | Rate window, step, time alignment changed | Check interpolated queries and evaluation times |
| 0% shown when queries are empty | Fill zero or wrong No value mapping | Separate 0, null, No data, and query error |
| PromQL reports vector matching errors | Incompatible labels/cardinality on both sides | Check `on/ignoring` and aggregation grain |
| Sort/Limit hides a high-error service | Limit or Filter placed too early | Sort before Limit, inspect upstream steps |
| Data link opens Loki with wrong service | Wrong Text/Value mapping or target variable Name | Compare URL, Loki label, and selected Value |
| Original query works but Table is empty after import | Schema, UID, alias, or Join mode changed | Inspect Data and check provisioning/plugins |
| Panel unusually slow | Join across many rows or high cardinality | Measure rows/frames and check non-unique join keys |

### Short Investigation Sequence

1. **Write down desired grain**: one row/service or one point/(service, Time)?
2. **Read both sides' data**: fields, labels, types, timestamps, Ref IDs, sample values.
3. **Write out the logical key** by Time, ID, or label set, including environment/cluster/tenant scope.
4. **Count duplicate keys** in A/B; check 1–1, 1–n, or n–n.
5. **Choose join mode** based on whether missing rows should be kept or dropped.
6. **Inspect output immediately after Join**, before calculation, filter, sort, or formatting.
7. **Cross-check one calculation by hand** from an independent source and inspect nulls.
8. **Share a reproducible link** including absolute time range, filters, and data source UID.

Do not interpret data until step 6 confirms columns truly belong to the same entity/timestamp.

## 18. Hands-On Lab: Comparing Three Key Selection Approaches

### Environment and Data

Use a lab Grafana instance with Prometheus or an authorized tabular data source. The following sample datasets are **simulated**; if the system lacks corresponding metrics, perform the key analysis on the sample tables and mark the live panel build as **NOT_VERIFIED**. Do not induce collection failures or modify production to fabricate test data.

### Part A — Choosing a Time Key

Prepare two tables:

**A — requests/s**

| Time UTC | service | requests/s |
| --- | --- | ---: |
| 10:00:00 | checkout | 100 |
| 10:01:00 | checkout | 120 |
| 10:00:00 | inventory | 60 |
| 10:01:00 | inventory | 80 |

**B — errors/s**

| Time UTC | service | errors/s |
| --- | --- | ---: |
| 10:00:00 | checkout | 5 |
| 10:01:00 | checkout | 6 |
| 10:00:00 | inventory | 1 |
| 10:01:00 | inventory | 2 |

1. Write the target grain: **one row/(service, Time)**.
2. Count how many times timestamp 10:00:00 appears in A and B.
3. Analyze why **Time alone** is not a unique key; if the backend executes an n–n relation, how many pairs could be produced for 10:00 alone?
4. Define the logical key **`(service, Time)`**. If Join by field in your version does not support a dual key directly, try normalizing/concatenating the key at the source or using a compatible combined query; document the method.
5. Change B's Time from 10:00:00 to 10:00:30. Confirm an **exact equality join** no longer matches that timestamp.
6. Explain why step, time bucket, or resampling must be unified before computing per-minute ratios.

**Expected result:** checkout's ratio at 10:01 is `6/120 = 5%`, inventory's at 10:01 is `2/80 = 2.5%`; do not divide inventory errors by checkout requests even though they share the same Time.

### Part B — Choosing an Identifier Key

Prepare a metadata table:

| environment | service_id | owner |
| --- | --- | --- |
| prod | svc-checkout | orders |
| lab | svc-checkout | training |
| prod | svc-inventory | stock |

And a metrics table:

| environment | service_id | requests/s |
| --- | --- | ---: |
| prod | svc-checkout | 120 |
| lab | svc-checkout | 10 |
| prod | svc-inventory | 80 |

7. Try joining on `service_id` alone. Count the unintended matches for `svc-checkout`.
8. Choose key **`(environment, service_id)`**; explain why prod checkout must link to owner **orders** and lab to owner **training**.
9. Test ID fields `0012` and `12`, or differing casing. Write a normalization rule **only when backed by an identity contract**.
10. Using a log with a real trace ID in the lab, explain when a data link to Tempo suffices and when you would join a trace metadata table. Do not treat an aggregate metric row as a per-span row.

### Part C — Choosing Label Keys

11. In Prometheus Explore, verify which labels exist on the real request metric: service, environment, instance, region, etc.
12. Use an **Instant query** aggregated by `service` in a fixed environment to produce one value/service; record the number of returned series.
13. Create the corresponding errors query. If one side retains `instance`, explain why aggregating to the same service grain before Join is required.
14. In a Table panel, convert labels to fields if needed, alias the Values, Join on `service`, and inspect the output.
15. Add lab/prod environments to the data and explain the risk of keeping only `service`.
16. Test inner and outer modes supported by your version; create a service missing from query B and record dropped rows or null fields.

### Part D — Computing Ratios and Checking Missing Data

17. Using matching service data from A/B, calculate `errors_per_sec / requests_per_sec` after Join.
18. Verify the ratios by hand, including checkout = 5% and inventory = 2.5% if using the chapter's sample numbers.
19. Test requests/s = 0 or null errors/s. Do not use No value = 0% to mask an undefined division.
20. Test joining when A is by service and B is by service + route. Count the multiplied rows; fix by aggregating B to the proper grain.
21. Add `p95_latency_seconds` to the Table; note that this is a **service-level** measurement column, not data that can be added to rates.
22. Sort descending by error_ratio then Limit Top 2; explain why Limit before Sort fails to guarantee the true Top 2.

### Part E — Cross-Signal and Handover

23. If Loki is available, open logs for the right service/environment/time range via a data link. If a log has a valid trace ID and Tempo is configured, open the exact trace.
24. Document whether logs/traces have sampling, ingest delay, line limits, or retention; do not use a missing trace as proof of no request.
25. Check Query Inspector and Inspect Data: do fields, rows, labels, and keys after each step match expectations?
26. If the dashboard is provisioned, verify data source UID, query format, and schema after saving/reloading/importing into lab.
27. Complete the verification sheet below with status PASS, FAIL, or NOT_VERIFIED.

### Verification Sheet

| Item | Record |
| --- | --- |
| Grafana version, data source UID | … |
| Desired grain | … |
| Key for Time case | … |
| Key for ID case | … |
| Label set for matching | … |
| Are keys unique in A/B? | PASS / FAIL |
| Row/frame counts before and after Join | … |
| Does inner/outer drop or keep missing rows properly? | PASS / FAIL |
| Raw key types, nulls, timezone, step | … |
| One control ratio calculation | … |
| Were rate sums doubled after Join? | Yes / No |
| Do drilldown URLs preserve service/environment/From–To? | PASS / FAIL |
| Missing sources and sampling/retention limits | … |
| Final result | PASS / FAIL / NOT_VERIFIED |

**Passing criteria:** the learner selects the **right Time, ID, or label key matching the grain** for at least three scenarios; demonstrates via a control dataset that lab/prod are not mixed, multiple services at the same timestamp are not cross-joined, total request rates are not multiplied, and nulls are not treated as 0; and knows when a **link/drilldown is needed instead of a direct Join**.

## 19. Self-Check Questions

**1. Two time series share the same `Time` but have different services; can you join only on Time?**  
No, if the goal is pairing **per service**. Service identity must be included; the logical key is usually `(service, Time)` and may include environment.

**2. The current Table has one value per service in production. Is the `service` key enough?**  
It can be sufficient if both queries **both filter production**, aggregate cleanly to one row/service, and share the same evaluation time. Those conditions must be verified; do not assume it suffices in multi-environment dashboards.

**3. Why might `service_id` not be enough as a key?**  
An ID may only be unique within an environment or tenant. When IDs collide across scopes, a scoped key such as `(environment, service_id)` is needed.

**4. What is the risk of joining A (one row/service) with B (many rows/service/route)?**  
A one-to-many relationship can repeat the service-level aggregate metric across each route. Summing this column after Join easily double-counts.

**5. If a service disappears after an inner join, is it definitely no longer running?**  
No. One side may lack a series or have a key mismatch; inspect data before the Join and consider an outer join if detecting missing telemetry is desired.

**6. An outer join produces nulls in errors/s. Should you automatically fill 0?**  
Only when the source definition proves a missing value equates to **measured 0**. By default, distinguish null from 0.

**7. Can two series offset by 30 seconds be joined by exact Time equality?**  
Not at non-matching timestamps. You must intentionally align timestamps/query steps, time buckets, or resample before calculating.

**8. What is the difference between PromQL `on(service,environment)` and Grafana Join by field?**  
PromQL matches series during operations **inside Prometheus**, whereas Join by field transforms **data frames already received by the panel**. Capabilities, cardinality, alerting, and formatting differ.

**9. Can `group_left` be used to bypass many-to-many errors?**  
No. Group modifiers require an appropriate cardinality relationship and do not replace choosing the right grain and labels.

**10. If logs and traces share `trace_id`, is the Join guaranteed to be 1–1?**  
No. One trace has many logs and spans; it can be one-to-many or many-to-many, and also requires proper tenant and ID semantics.

**11. Why shouldn't the count of found traces be used as total requests?**  
Traces may have sampling, missing propagation, or retention limits; coverage does not by default represent every request.

**12. What conditions are required for a 5xx ratio from two rate values?**  
Same service/environment/time window, same request definition, no row multiplication on numerator/denominator, positive denominator, and complete data.

**13. Does averaging two ratios of 10% and 2% equal the ratio over total requests?**  
Not necessarily. With 1/10 and 20/1000, the average of ratios is 6%, whereas total errors / total requests ≈ 2.08%.

**14. When should data links be used instead of joining metrics and raw logs?**  
When metrics are service-level aggregates while logs are individual events/requests, with no shared grain or key suitable for building a reliable combined table.

**15. If a provisioned Grafana dashboard displays columns with the right names, is that enough to trust the Join?**  
No. You must verify key values, types, Join mode, row counts, time alignment, query labels, and at least one control result.

## Key Takeaways

**A join key is not merely a field name selected from a dropdown; it defines whether two records genuinely refer to the same entity.** Use **Time** when aligning measurements at corresponding evaluation points, **ID** when linking the same entity/event with a stable identifier, and **labels** when joining telemetry groups aggregated to the same grain. In many cases, the logical key must be a **composite** such as `(environment, service, Time)`. Before Joining, check uniqueness, nulls, cardinality, types, scopes, and timestamps; after Joining, verify row counts and values by hand before calculating or coloring. With data from Prometheus, Loki, and Tempo, **do not force incompatible grains into one table**: sometimes a drilldown path preserving service, time, and Trace ID is more trustworthy than any Join.
