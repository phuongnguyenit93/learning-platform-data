# Coordinating Standard Options with Multiple Overrides Without Conflicts

## Lesson Objectives

A Grafana Table for `checkout-api` has four columns: **error ratio**, **p95 latency**, **request rate**, and **memory**. The designer wants each column to display the right unit, readable name, and appropriate colors. However, they set **Unit = Percent** in global Standard options, then add a regex override `.*` to apply colors and a separate override on `p95_latency` to display milliseconds. The resulting table contains nonsensical outputs: memory shows percentages, newly added fields get misformatted, or a broad rule silently shadows a specific configuration.

That is not a source data bug. It is a **scope** and **formatting rule interaction** bug.

In Grafana, **Standard options** provide defaults for eligible fields in a panel. **Field overrides** specify different configurations for **one or more fields** via matchers such as field name, regular expression, field type, or query refId, depending on version. Coordinating these two layers intentionally keeps dashboards consistent without breaking new fields.

This lesson belongs to the **Field Customization** chapter in the `OBSERVABILITY_VISUALIZATION_GRAFANA` module on designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Distinguish among **global Standard options**, **override matchers**, **override properties**, and the **final effective configuration per field**.
2. Choose proper scope for **Unit, Decimals, Display name, Min/Max, Thresholds, Value mappings, Color scheme**, and supported visualization properties.
3. Design multiple overrides **without conflicting overlaps**; identify when to group fields vs. target individual fields.
4. Handle fields from multiple queries or data sources, understanding the impact of **refId, labels, aliases, transformations**, and data frames.
5. Verify raw data and display configurations using **Inspect → Data, Query inspector, and Explore** across healthy, error, null, and changing dashboard variable states.
6. Maintain configurations in dashboard JSON/provisioning by testing against schema or Grafana version changes.

> **Design Rule:** Use global defaults **only for what is truly shared**. Each override should have **one clear purpose and a suitably narrow matcher**, and if two overrides touch the same property on one field, either eliminate or explicitly test that conflict.

---

## 1. Four Layers of a Field in Grafana

A value passes through several steps before appearing as text and color on screen:

```mermaid
flowchart LR
  A["Prometheus / Loki / SQL / other sources"] --> B["Queries A, B, C<br/>Data frames + labels"]
  B --> C["Transformations<br/>Join, Rename, Reduce..."]
  C --> D["Standard options<br/>defaults for fields"]
  D --> E["Field overrides<br/>matcher + properties"]
  E --> F["Visualization<br/>Table / Time series / Stat"]
  C -.-> G["Inspect Data / Query inspector<br/>check pre-format data"]
```

Steps in this diagram form a mental debugging model. Depending on Grafana version/plugin and visualization type, display processors, overrides, and transformations have differing internal mechanics. For designers, the key rule is: **raw values and query logic do not change simply because a formatting property is overridden**.

### 1.1. Global Standard Options

In **Edit panel → Standard options** (or equivalent panel section), you typically find:

- **Unit:** whether numbers represent seconds, bytes, percent, requests/s...
- **Decimals:** decimal places rendered on display.
- **Display name:** field/series name in legends, tooltips, tables, or Stat.
- **No value:** fallback string when values are missing in supported contexts.
- **Min/Max and additional display properties:** depending on visualization and version.

Setting **Decimals = 2** as default applies that precision to most eligible numeric fields unless overridden. Setting **Unit = seconds** as default when the panel also contains **memory_bytes** introduces risk right at the default layer.

### 1.2. What Does an Override Contain?

A Field override has two parts:

1. **Matcher:** selects which fields match—for example, field name `error_ratio`.
2. **Properties:** properties overridden away from defaults—for example, Unit = percent 0–1, Decimals = 1, Display name = "HTTP 5xx ratio".

Conceptually:

```text
Override: "Error ratio"
  Matcher: field name == "error_ratio"
  Properties:
    Unit: Percent (0.0–1.0)
    Decimals: 1
    Display name: "HTTP 5xx ratio"
```

This is a logical description, not direct CLI input. One field can **match multiple overrides**, which is the source of conflicts that must be managed.

### 1.3. Defaults vs. Exceptions

| Setting | Apply Global Default When | Use an Override When |
| --- | --- | --- |
| Unit | All numeric fields share one unit | Panel mixes %, ms, bytes, or multiple units |
| Decimals | All fields share display precision | Small ratios need 3 digits, counts need 0 |
| Display name | Single field or a uniform naming template distinguishes all | Series need service/region names or distinct aliases |
| Color | Color semantics are identical across fields | Higher is bad on one field, good on another |
| Thresholds | All fields share business scale/breakpoints | Error ratio 5% vs. latency 500 ms need distinct thresholds |
| Min/Max | Fields share scale for direct comparison | Fields span different domains or need peak visibility |
| No value | Missing-value interpretation is identical | One field's missing state has specialized meaning |
| Value mappings | All fields share identical state codes and contract | Only `state_code` is an enum while others are measurements |

**Do not apply a shared config across fields solely because all have type `number`.** A numeric field can be a counter, gauge, duration, ratio, enum, or timestamp.

---

## 2. A Concrete Problem: Four Fields, Four Units

Suppose a Table returns this production snapshot:

| service | error_ratio | p95_latency_seconds | request_rate | memory_bytes |
| --- | ---: | ---: | ---: | ---: |
| checkout-api | 0.038 | 0.42 | 84.7 | 1,073,741,824 |
| payment-api | 0.061 | 0.78 | 32.4 | 536,870,912 |
| catalog-api | 0.004 | 0.12 | 218.2 | 2,147,483,648 |

Meanings:

- `error_ratio = 0.038` is a **fraction**, needing display **3.8%**.
- `p95_latency_seconds = 0.42` is **0.42 seconds**, equal to **420 ms**.
- `request_rate = 84.7` is **84.7 requests/second**.
- `memory_bytes = 1,073,741,824` is **bytes**, equal to **1 GiB**.
- `service` is an identifier string needing no numeric Unit.

### 2.1. Misconfigured Approach

The designer configures Standard options:

```text
Unit = Percent (0.0–1.0)
Decimals = 1
Display name = "Status"
```

Without compensating overrides:

- Latency `0.42` renders as **42%**.
- Request rate `84.7` renders as **8,470%** under a fractional formatter.
- Memory bytes receive percent formatting, losing all meaning.
- Multiple fields get renamed "Status", making Table headers or legends indistinguishable.

Adding many overrides afterward to patch every column works superficially, yet leaves **a dangerous default ready to corrupt any new field**. Fixing the default layer is far cleaner.

### 2.2. Maintainable Design

Set global Standard options only for safe properties, e.g.:

```text
Decimals = 2
No value = "—"
Unit = None (do not force one unit onto every field)
Display name = field default
```

Then apply targeted overrides:

| Matcher | Properties to Override | Expected Output |
| --- | --- | --- |
| Field name = `error_ratio` | Unit Percent (0.0–1.0); Decimals 1; Display name "HTTP 5xx ratio" | **3.8%** |
| Field name = `p95_latency_seconds` | Unit seconds; Decimals 2; Display name "HTTP p95 latency" | **0.42 s** or equivalent time format |
| Field name = `request_rate` | Unit requests/s; Decimals 1; Display name "HTTP requests/s" | **84.7 req/s** |
| Field name = `memory_bytes` | Unit bytes (IEC); Decimals 1; Display name "Resident memory" | **1.0 GiB** |
| Field name = `service` | Display name "Service" | **checkout-api** |

**Outcome:** If the query later adds `error_budget_remaining`, the new column will **not be forced into percent by a panel-wide default**. Naturally, still add explicit overrides and tests for new fields as business needs dictate.

### 2.3. Why Never Set a Static Global Display Name?

A static Display name applies to matching fields. If every field becomes "Health", values and units might remain right yet viewers cannot tell **error ratio** from **memory**. In multi-field panels, leave Display name at field default or set names inside individual overrides.

---

## 3. Choosing Matchers Intentionally

Grafana provides common matchers in Field overrides; depending on version/visualization these include:

| Matcher Type | Example | Best Fit | Risk |
| --- | --- | --- | --- |
| **Fields with name** | `error_ratio` | One specific field | Alias/transform renames can break the match |
| **Fields with name matching regex** | `^latency_.*_seconds$` | Group of fields sharing a stable naming convention | Overly broad regex hits unintended fields |
| **Fields with type** | Number | Shared trait across fields of same type | Number spans many units and semantics |
| **Fields returned by query** | Query A/B | Group of fields from one uniform query | Query refId can change; transformations merge frames |
| **Other plugin/version matchers** | Per UI conditions | Specialized scenarios | Cannot infer exact behavior solely from matcher name |

Exact option names and UI placement must be verified on **your deployed Grafana version**. Not all versions or panels expose identical matchers.

### 3.1. Exact-Name Matcher

Use when one field has a **unique definition**:

```text
Fields with name: p95_latency_seconds
  Unit: seconds
  Decimals: 2
  Display name: HTTP p95 latency
```

Pros: easy to audit and minimal overlap. Cons: if SQL changes alias `p95_latency_seconds` to `latency_p95_seconds`, the override stops applying.

**Maintenance practice:** establish stable alias contracts and check field names after transformations. Re-audit matchers whenever queries change.

### 3.2. Regex Matcher

Suppose a group of latency fields share unit seconds:

```text
http_latency_p50_seconds
http_latency_p95_seconds
http_latency_p99_seconds
```

A relatively tight regex:

```regex
^http_latency_p(50|95|99)_seconds$
```

Override for all three:

```text
Unit = seconds
Decimals = 2
```

You can add a separate override for p99 changing only **Display name** to "HTTP p99 latency" without touching Unit/Decimals. Here **multiple overrides match without competing over the same property**, provided scope and names remain stable.

An overly broad regex like `.*latency.*` is dangerous because it can hit all of:

- `latency_seconds`.
- `latency_ms`.
- `latency_bucket_count`.
- `latency_slo_ratio`.

Those fields **do not share a unit**. Good matchers **match both the quantity and its unit suffix** when field names follow conventions.

### 3.3. Field-Type Matcher

Suppose every numeric field in a table should default to **Decimals = 2**. A `Number` type matcher fits this need.

However, assigning **Unit = Percent** to all numeric fields is unsafe when seconds, bytes, counts, or state codes coexist.

**Rule:** Type matchers suit **display traits largely independent of metric semantics**, not inferring measurement units or severity thresholds.

### 3.4. Query RefId Matcher

A Time series panel has multiple queries:

- **A:** Error ratio (0–1 fraction).
- **B:** Request rate (requests/s).
- **C:** CPU usage (cores).

You can add an override "Fields returned by query A" for percent, query B for requests/s, query C for cores—**provided output frames retain their refId association**.

This helps when **each query returns multiple series of one quantity**, e.g., A returns error ratios per region. However:

- One query can return heterogeneous fields after transformations.
- RefIds A/B/C can shift if an author reorders or edits queries.
- Join/Merge/Reduce or specific datasource plugins can obscure field provenance.
- If query A includes both latency and request count, a query-wide Unit is still wrong.

Verify **which fields the matcher actually selects** after every edit, and never treat refId as a permanent semantic contract.

---

## 4. How to Detect Override Conflicts

### 4.1. What Is a Conflict?

Two overrides **conflict** when:

1. Both match **the same field**.
2. Both set **the same property**.
3. Their property values **differ or contradict semantically**.

Example:

```text
Override A:
  Matcher = regex ".*latency.*"
  Unit = milliseconds

Override B:
  Matcher = name "p95_latency_seconds"
  Unit = seconds
```

Field `p95_latency_seconds` matches both A and B. Unit is set **twice** with opposite meanings. Which wins may depend on **override order and resolution mechanics in your Grafana version**; future maintainers might reorder or add rules unknowingly. Even if the UI looks right today, the config is **fragile to maintain**.

### 4.2. Not Every Overlap Is Harmful

```text
Override A:
  Matcher = regex "^http_latency_p(50|95|99)_seconds$"
  Unit = seconds

Override B:
  Matcher = name "http_latency_p99_seconds"
  Display name = "HTTP p99 latency"
```

Field p99 matches both, yet:

- A sets only **Unit**.
- B sets only **Display name**.

No single property is contested. Such overlap **can be acceptable** if documented and tested. Still, the more overlapping rules exist, the harder the final state is to reason about; prefer simpler designs where possible.

### 4.3. Conflict Matrix

| Override 1 | Override 2 | Affected Field | Assessment |
| --- | --- | --- | --- |
| Regex `^.*_seconds$`: Unit seconds | Name `p95_latency_seconds`: clear Display name | `p95_latency_seconds` | **Safe**, distinct properties |
| Regex `.*latency.*`: Unit ms | Name `p95_latency_seconds`: Unit seconds | `p95_latency_seconds` | **Unit conflict** |
| Type Number: Decimals 2 | Name `requests_total`: Decimals 0 | `requests_total` | **Intentional override or conflict**; document and test |
| Query A: Thresholds 0.05 | Name `error_ratio`: Thresholds 0.02/0.05 | `error_ratio` from A | **Threshold collision** |
| Regex `^state_.*`: enum Value mappings | Name `state_age_seconds`: Unit seconds | `state_age_seconds` | **Risk of mis-mapping** if regex hits sample age |
| Name `region`: Display name Region | Name `error_ratio`: Unit percent | Disjoint fields | **No conflict** |

The **Number Decimals 2** vs. **requests_total Decimals 0** case can be a "shared default → specific exception" pattern, though moving Decimals 2 into **global Standard options** is clearer: `requests_total` becomes a single explicit exception rather than two competing overrides.

### 4.4. Notes on Precedence Order

In Grafana versions, multiple rules matching the same field and property resolve according to **rule order / override merging behavior**. Never design around assumptions like "exact name always beats regex automatically" or "top rule always wins" without checking the actual UI and JSON.

**Safe procedure:**

1. List all matchers hitting the target field.
2. List overlapping properties.
3. If one property has two distinct values, prefer **removing the overlap** or narrowing matchers.
4. If exceptions are required, document tested rule order and inspect the panel directly in your target version.
5. After upgrading Grafana or importing dashboard JSON, re-run the test matrix rather than relying on memorized precedence.

---

## 5. A Low-Conflict Configuration Pattern

A practical approach splits customization into **three tiers**:

```mermaid
flowchart TB
  A["Tier 1: Standard options<br/>safe defaults applied globally"]
  A --> B["Tier 2: Group overrides<br/>fields sharing definition/unit"]
  B --> C["Tier 3: Field-specific overrides<br/>custom name/decimals/thresholds"]
  C --> D["Inspect final config<br/>right field, right semantics, no collisions"]
```

### Tier 1 — Safe Defaults

Example for a multi-unit panel:

- **No value:** "—", if consistent with missing-data messaging.
- **Decimals:** 2 for numeric fields if widely appropriate.
- **Display name:** leave to field/labels; never hardcode one panel-wide constant.
- **Unit:** leave unset/None unless every field truly shares one unit.
- **Thresholds:** never share thresholds across distinct metrics.

### Tier 2 — Unit-Aligned Groups

Fields with suffix `_seconds` representing durations:

- Unit = seconds.
- Shared Decimals if precision matches.
- Matcher via **suitably narrow** regex or query refId when query semantics are clean.

A group of ratio fields might use Percent (0.0–1.0), provided the schema confirms **every field in the group is a fraction**.

### Tier 3 — Exceptions

For instance, p99 needs Decimals = 3 and a distinct Display name:

- Match by exact name.
- Set only **Decimals = 3** and **Display name = HTTP p99 latency**.
- Do not repeat Unit if already set by Tier 2 without conflict.

This structure lets readers follow "global rules → group → exceptions" without duplicating settings across a long list of rules.

### When to Split Panels Instead

If two fields have **completely different units and questions**, e.g., p95 latency (ms) and error ratio (%), plotting both on one Y-axis in Time series is hard to interpret. Even with right Unit overrides, chart scales mislead viewers.

Instead:

- **Split into two panels** (easiest to read).
- Or use **explicitly labeled left/right axes** if supported and correlation really must be viewed together.
- Verify axis placement, legends, thresholds, and tooltips.

**Overrides are formatting tools, not substitutes for choosing the right visualization.**

---

## 6. Practice with a Multi-Query A/B/C Time Series

### 6.1. Context

On-call monitors `checkout-api` via three metrics:

- **Query A — HTTP 5xx ratio:** fraction of failed requests over total requests.
- **Query B — Request throughput:** requests per second.
- **Query C — p95 latency:** request duration in seconds.

Queries assume instrumentation with `service`, `status` labels and a classic histogram.

**A — Error ratio (fraction):**

```promql
sum(
  rate(http_requests_total{
    service="checkout-api", status=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[$__rate_interval])),
  1e-9
)
```

**B — Requests/second:**

```promql
sum(
  rate(http_requests_total{
    service="checkout-api"
  }[$__rate_interval])
)
```

**C — p95 latency (seconds):**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api"
      }[$__rate_interval]
    )
  )
)
```

### 6.2. Desired Configuration

| Query | Example Raw Value | Unit | Decimals | Display Name |
| --- | ---: | --- | ---: | --- |
| A | 0.038 | Percent (0.0–1.0) | 1 | HTTP 5xx ratio |
| B | 84.7 | requests/s | 1 | HTTP requests/s |
| C | 0.42 | seconds | 2 | HTTP p95 latency |

No single global Unit fits all three. Therefore:

1. Global Standard options: leave Unit unset, leave Display name unset.
2. Override for Query A fields: Percent (0.0–1.0).
3. Override for Query B: requests/s.
4. Override for Query C: seconds.
5. Set Display name via query legend/alias or specific matchers so series do not collide.
6. If queries return multiple series per region, preserve **region identity** in Display name instead of three static strings.

### 6.3. Independent Thresholds

Illustrative policy:

- Error ratio **warning ≥2%**, **critical ≥5%**. Raw thresholds are `0.02` and `0.05` on a 0–1 fraction.
- p95 latency **warning ≥0.5 s**, **critical ≥1 s**.
- Throughput has no fixed red threshold if capacity varies by region.

Never add a **Type Number → threshold 0.05** override across A/B/C. Threshold 0.05 makes sense for ratio, yet is meaningless for 84.7 req/s or 0.42 s latency.

### 6.4. Notes on Multiple Axes

If still using one Time series panel:

- Query A: 0–1 ratio, assigned its own axis.
- Query B: req/s, better in its own panel or separate axis.
- Query C: seconds, normally split out.

A single panel with **three units** is hard to read even with flawless formatters. Overrides cannot guarantee viewers parse three scales cleanly. Prefer **splitting panels** on on-call dashboards.

### 6.5. Verification

1. Open Query inspector to confirm A/B/C interpolated variables and time range properly.
2. Verify each query returns data frames/series with expected values and labels.
3. Check which fields each override hits in preview.
4. Cross-check raw values against displayed numbers and units.
5. Switch time range from 30m to 6h; check `$__rate_interval` and data.
6. Test `region = All` so legends never lose identity.

---

## 7. Practice with Table: Multiple Numeric Fields and One Enum Field

### 7.1. SQL Data

Suppose reporting PostgreSQL has table `service_status_snapshot`. Each row contains:

- `service_name`.
- `error_ratio`: 0–1 fraction.
- `p95_latency_ms`: milliseconds.
- `resident_memory_bytes`: bytes.
- `state_code`: 0/1/2 enum per contract.

Illustrative query:

```sql
SELECT
  service_name,
  error_ratio,
  p95_latency_ms,
  resident_memory_bytes,
  state_code
FROM service_status_snapshot
WHERE environment = 'prod'
ORDER BY service_name;
```

**Hypothetical lesson-only** enum contract:

| Code | Meaning | Color |
| --- | --- | --- |
| 0 | Normal | Green |
| 1 | Degraded | Yellow/orange |
| 2 | Incident | Red |

### 7.2. Per-Column Configuration

| Field | Override | Example Formatted Value |
| --- | --- | --- |
| `service_name` | Display name = Service | checkout-api |
| `error_ratio` | Unit percent 0–1; Decimals 1; Display name 5xx ratio | 3.8% |
| `p95_latency_ms` | Unit milliseconds; Decimals 0; Display name p95 latency | 420 ms |
| `resident_memory_bytes` | Unit bytes (IEC); Decimals 1; Display name Memory | 1.0 GiB |
| `state_code` | Value mappings 0/1/2; Display name State | Degraded |

### 7.3. Risk of Overly Broad Value Mappings

If a `Fields with type Number` override contains Value mapping:

```text
0 → Normal
1 → Degraded
2 → Incident
```

then `resident_memory_bytes` or `p95_latency_ms`, whenever equal to 0, 1, or 2, renders as a status string instead of a number. **Mappings must target only `state_code`.**

### 7.4. Risk of Field Renames

If an **Organize fields** transformation renames `p95_latency_ms` to `Latency`, or a pivot turns rows into new columns, original name matchers stop hitting. Therefore:

1. Inspect query output.
2. Inspect **post-transformation data frames** in Inspect → Data.
3. Observe final field names seen by the panel.
4. Design matchers only afterward.
5. Test with the new names before saving.

### 7.5. Null and No Data

If `error_ratio` is null because total requests are 0, never set No value = "0%": null means **uncomputable**, whereas 0% means sufficient samples with zero errors. Display "Insufficient samples" or "—" per contract.

If the query returns zero rows, that is a separate **No data** case; Field overrides never synthesize missing service rows.

---

## 8. Transformations Can "Break" Matchers

Transformations reshape data frames before rendering. Operations like **Join by field**, **Merge**, **Labels to fields**, **Rename by regex**, **Organize fields**, **Reduce**, or **Convert field type** can alter field names, counts, types, or labels relative to the raw query.

### 8.1. Example: Rename Orphans an Override

Before transformation:

```text
Fields:
  Time
  p95_latency_seconds
```

Override:

```text
Fields with name = p95_latency_seconds
Unit = seconds
```

After someone renames the field to `HTTP p95`, the matcher misses the final field. The panel falls back to defaults and loses its Unit.

**Prevention:**

- Keep technical field names stable and use **Display name** for human reading.
- Or if renaming structurally, update matchers and test in the same change.
- Avoid relying on arbitrary plugin-generated aliases when explicit aliases are possible.
- For regexes, rely on **actively maintained naming conventions**, not coincidental prefixes.

### 8.2. Join Can Change Cardinality and Field Distinction

Suppose Query A returns `region` and `error_ratio`, while Query B returns `region` and `requests_per_sec`. Use **Join by field** on `region` to build a Table.

If both queries originally returned a field named `Value`, joining produces renamed or suffixed fields. An override `Fields with name = Value` may:

- Hit only one field.
- Hit unintended fields.
- Match nothing once plugins/transforms rename columns.

The fix is **explicit aliases in queries** and checking post-join schemas. Set `error_ratio` and `request_rate` prior to joining so each retains a stable semantic name.

### 8.3. Reduce Removes the Time Dimension

When a Time series is reduced to one value per series, **Display name, Unit, and Decimals** remain helpful, while axis/time-series options or matchers expecting time fields lose meaning. Never copy overrides blindly from a Time series to a Stat/Table without testing the reduced data frame.

### 8.4. Convert Field Type Alters Matching Logic

A `status_code` field can start as string `"503"` or number `503`. After Convert field type:

- **Fields with type Number** may start matching it.
- Numeric/range Value mappings behave differently.
- Numeric regexes no longer match the same way as original strings.

Keep **data-layer type conversion** distinct from **display-text Value mapping**.

---

## 9. Layers Easily Confused with Overrides

### 9.1. Unit vs. Mathematical Conversion

Example Prometheus query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Output is **seconds** if buckets are defined in seconds. Setting an override Unit = milliseconds on raw `0.42` causes viewers to read `0.42 ms`—**off by 1,000x**.

Two valid approaches:

- Keep `0.42`, Unit = seconds (Grafana may render 420 ms where appropriate).
- Multiply by `1000` in the query/transformation to get `420`, Unit = milliseconds.

**Overrides never fix upstream unit mistakes.**

### 9.2. Display Name vs. Renaming Fields

Display name is **for visual display**, not always an alias renaming raw fields in the query or data frame. Chaining a new override against displayed text can fail when internal vs. display naming layers diverge.

Prefer:

- Stable technical aliases for schemas and matchers.
- Meaningful, readable Display names for operators.
- Data links and variables built on real labels/field context rather than formatted display strings.

### 9.3. Thresholds vs. Alerting

Thresholds are **visualization** settings; alert rules have separate queries, evaluation intervals, conditions, pending periods, and No Data handling.

For example, a panel has overrides:

- `error_ratio` red from `0.05`.
- `p95_latency_seconds` red from `1`.

Sharing red does not imply identical alerting. For automated paging, inspect **actual rules**, units, and evaluation windows.

### 9.4. Value Mappings vs. Raw Data

An override on `state_code` maps 0/1/2 to "OK / DEGRADED / FAILED". If `requests_per_sec` also equals 1, never accidentally apply that mapping to render "DEGRADED".

Value mappings alter panel presentation; they **do not convert every 2 into an error** at the data source and cannot replace grouping/counting by state.

### 9.5. Hiding Fields Does Not Replace Permissions

Hiding a field in a panel or changing Display name does not protect sensitive data if users can query the backend or open Inspect. Enforce access controls at the **source, data source, folder/dashboard, and organization policy** layers—not presentation settings.

---

## 10. Anti-Conflict Model for Multiple Overrides

Maintain a rule inventory table:

| ID | Matcher | Properties | Purpose | Expected Targets |
| --- | --- | --- | --- | --- |
| R1 | Regex `^http_latency_p(50|95|99)_seconds$` | Unit seconds, Decimals 2 | HTTP duration | p50, p95, p99 |
| R2 | Name `http_latency_p99_seconds` | Decimals 3, Display name p99 | Higher precision for p99 | p99 |
| R3 | Name `http_error_ratio` | Unit Percent (0–1), Decimals 2 | Error SLI | error ratio |
| R4 | Name `http_requests_per_second` | Unit req/s, Decimals 1 | Throughput | request rate |
| R5 | Name `worker_state_code` | Value mappings | Worker state | state code |

In this table, R1 and R2 **both set Decimals** on p99: an **intentional exception that still contests the same property**. Two cleaner ways:

**Approach A — tested exception:** R1 sets Decimals 2 for p50/p95/p99, R2 sets 3 for p99; verify Grafana resolves as expected in your version and document rule order.

**Approach B — avoid property collision:** Set Decimals 2 in default Standard options; R1 sets only Unit seconds; R2 sets only Decimals 3 and Display name p99. Approach B is easier to maintain if other fields also accept 2 decimals.

### "Property Collision" Checklist Table

For each field, verify:

| Field | Unit | Decimals | Display Name | Thresholds | Mapping |
| --- | --- | --- | --- | --- | --- |
| `http_latency_p95_seconds` | R1 | Default | Query alias | Separate if needed | None |
| `http_latency_p99_seconds` | R1 | R2 | R2 | Separate if needed | None |
| `http_error_ratio` | R3 | R3 | Query alias | R3 or dedicated rule | None |
| `http_requests_per_second` | R4 | R4 | Query alias | If defined | None |
| `worker_state_code` | Default / None | Default | Query alias | Optional | R5 |

**Any cell with two conflicting rule sources must be explained or narrowed.** The goal is a predictable final config for every field.

---

## 11. Reusable UI Setup Sequence

1. **Choose the right visualization.** Time series for trends, Table for mixed units, Stat for single KPIs.
2. **Verify query output.** Open Query inspector/Inspect → Data; record field names, types, labels, refIds, and values.
3. **Write a display contract.** Map field → unit → decimals → display name → thresholds/mappings.
4. **Set minimal Standard options.** Apply only truly universal properties.
5. **Add group overrides.** Use narrow matchers and apply uniform group properties.
6. **Add specific overrides.** Only for real exceptions, avoiding repeating already-right properties.
7. **Preview every field.** Don't eyeball one nice number; inspect all visible fields.
8. **Build a collision matrix.** List fields matching multiple rules and overlapping properties.
9. **Test input variations.** Switch service, region, time range, add/drop series; ensure matchers survive.
10. **Check related logs/traces if a KPI looks suspect.** Separate display bugs from source bugs.
11. **Save panel/dashboard and export config** when provisioning.
12. **Re-verify after imports or upgrades** since schemas, plugins, and UI behavior can evolve.

### Recommended Naming Convention

| Element | Helpful Convention |
| --- | --- |
| Query aliases | `error_ratio`, `request_rate`, `p95_latency_seconds` |
| Unit suffixes | `_seconds`, `_bytes`, `_ratio`, `_count` per team agreement |
| Display name | `HTTP 5xx ratio`, `Requests/s`, `p95 latency` |
| Override matcher regex | Anchored `^...$`, combining semantics and suffix |
| Override documentation | Explain why each rule exists in description/provisioning review |
| Query/schema edits | Accompanied by override updates and test matrix |

Never treat metric suffixes as infallible proof. A legacy exporter might violate conventions; if spotted, fix instrumentation/query and document units during migration.

---

## 12. Dashboard Provisioning and JSON Inspection

In Git/IaC environments, overrides live in panel JSON. Do not rely solely on UI screenshots; inspect **matcher + properties** in your target Grafana version.

### 12.1. Illustrative Structure Sample

A panel may hold a `fieldConfig` block like this. This is an **illustrative JSON snippet**, not a complete importable dashboard. Exact IDs/units/schema vary by version.

```json
{
  "fieldConfig": {
    "defaults": {
      "decimals": 2,
      "noValue": "—"
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "error_ratio"
        },
        "properties": [
          { "id": "unit", "value": "percentunit" },
          { "id": "decimals", "value": 1 },
          { "id": "displayName", "value": "HTTP 5xx ratio" }
        ]
      },
      {
        "matcher": {
          "id": "byName",
          "options": "p95_latency_seconds"
        },
        "properties": [
          { "id": "unit", "value": "s" },
          { "id": "displayName", "value": "HTTP p95 latency" }
        ]
      }
    ]
  }
}
```

Do not copy examples blindly without validating against your running Grafana schema/formatter. Sustainable workflow:

1. Configure **accurately in the UI** of the running version.
2. Export dashboard JSON or use supported API/provisioning formats.
3. Inspect the diff: ensure only intended matchers/properties changed.
4. Check JSON to verify no broad wildcard matchers crept in.
5. Commit to version control for review by someone familiar with metric semantics.
6. Deploy to staging and verify data frames and rendered values.
7. Roll out/rollback in production per team change control.

### 12.2. Schema Change Warning

If an SQL query renames column `p95_latency_seconds` to `p95_latency_ms` while JSON keeps a byName Unit=seconds override on the old name:

- The override stops matching.
- The new field falls back to unitless defaults.
- Operators see `420` without knowing if it is 420 ms or 420 s.

Therefore schema changes require **dashboard compatibility testing**, not merely checking that queries return rows.

### 12.3. Do Not Place Secrets in Example Configs

Dashboard JSON, Query inspector, and data links can contain internal URIs, internal labels, customer data, trace IDs, or parameters. Never share raw production payloads publicly without sanitization. Field overrides are presentation-only and do not protect raw response data.

---

## 13. Testing with Edge Cases

An override that "looks right on one snapshot" is not enough. Test across states:

| Case | What to Check | Expected |
| --- | --- | --- |
| Healthy | Normal values and units | All fields formatted accurately |
| Latency spike | p95 jumps from 0.4 s to 2 s | Not misread as ms or inadvertently clipped |
| Tiny error ratio | 0.0004 fraction | Decimals do not hide it as "0%" |
| Zero | Queue depth = 0 | Still displays **0**, not mapped to "OK" from wrong field |
| Null | Uncomputable error ratio | Shows "—" or meaningful text, not fake 0% |
| No data | Query returns no series | Missing data distinguished from null field |
| New field | SQL adds `error_budget_remaining` | Does not inherit wrong Unit from another field |
| Rename | `p95_latency_seconds` alias changes | Broken override detected promptly |
| New region | `region=ap-southeast-2` | Legend names remain distinguishable |
| All regions | Multiple series in Query A | Shared unit override holds; Display names stay unique |
| Transform join | Merge two queries into Table | Name/refId matchers still apply properly |
| Upgrade/import | New Grafana/plugin version | Displayed values match contract without regressions |

### 13.1. Discrepancies from Unit and Decimals

Raw ratio `0.0004` = **0.04%**.

- Unit Percent (0.0–1.0), Decimals = 2 → renders near **0.04%**.
- Unit Percent (0.0–1.0), Decimals = 0 → renders near **0%**.

Both stem from one raw value, yet the second obscures error signals. For SLO evaluation, align precision with operational thresholds and inspect raw values near boundaries.

### 13.2. Series Lacking a Label

A dynamic Display name using region, e.g.:

```text
${__field.labels.region} · HTTP 5xx ratio
```

requires verifying the field **actually carries the `region` label** after the query. `sum(rate(...))` without `by(region)` strips `region`, yielding blank or identical names. Avoid templates lacking fallbacks without real data tests.

### 13.3. Multiple Matching Overrides

Suppose:

```text
R1: regex "^.*_seconds$" → Unit = seconds
R2: name "p95_latency_seconds" → Unit = milliseconds
```

This is **a test that must fail review** because one field gets two conflicting Units. Looking "right" today does not make it safe. Fix by writing:

```text
R1: regex "^.*_seconds$" → Unit = seconds
R2: name "p95_latency_seconds" → Display name = p95 latency
```

or intentionally converting **raw query output to milliseconds** and renaming the suffix `_ms` before setting Unit milliseconds.

---

## 14. Debugging Process When Overrides "Fight"

Sometimes operators say: "I set Decimals=2, yet after saving or changing queries it shows 0" or "Why does latency show percent when source returns seconds?" Instead of clicking randomly in the UI, debug with evidence.

### Step 1 — Read Real Values and Schema

In **Inspect → Data**, verify:

- What is the exact name of the displayed numeric field?
- Which labels/metadata accompany it?
- Which query generated the data frame (if shown by Inspector)?
- Is the field type number or string?
- What unit does raw value `0.42` actually carry?

If the response already contains `420` milliseconds, setting Unit seconds is a display bug. If the response is `0.42` seconds, Unit seconds is right.

### Step 2 — Inspect Transformations

Toggle Join, Rename, Organize fields, Convert field type, or Reduce step by step to see where field names/types change. Never tune overrides to an intermediate name before knowing the final schema.

### Step 3 — List Every Matcher Hitting the Field

Locate:

- Exact-name matchers.
- Regexes that might match.
- Type `Number` matchers.
- Query A/B refId matchers.
- Stale rules carried over from cloned panels.

Use a small table recording **field → matched rules → expected final properties**, focusing on Unit, Decimals, Display name, Thresholds, and mappings.

### Step 4 — Remove Harmful Overlaps

If two rules set different Units on the same field:

- Narrow the regex.
- Move genuinely shared settings into Standard options.
- Or delete redundant rules.
- Never merely drag rules into a new order and consider it fixed unless ordering is an intentional, documented, tested requirement.

### Step 5 — Verify in Preview and Inspector

Compare raw vs. displayed across at least:

- A small value.
- A large value.
- A zero/null case.
- A newly added or renamed field.
- A dashboard variable set to All.

### Step 6 — Test on the Live Dashboard

The panel editor may differ from the dashboard in panel width, variables, or time range. After saving:

- Refresh the live dashboard.
- Inspect legends/tooltips/table headers at user screen widths.
- Confirm links to Explore, Loki logs, and Tempo traces preserve labels/time range.
- Commit changes to version control if provisioned.

---

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Default Unit percent on multi-unit Table | New fields silently misformat | Default Unit None; per-field overrides |
| Regex `.*` applying thresholds | All numeric fields share nonsensical thresholds | Thresholds per metric contract |
| One field matched by two rules with opposing Units | Precedence-dependent and brittle | Narrow matchers; remove conflict |
| Changing aliases while keeping fixed byName overrides | Matchers silently break | Stable schema naming + rename tests |
| Attaching enum Value mappings to all Number fields | CPU/request 0s turn into status text | Override only state-code field |
| Static Display name across all series | Loses service/region identity | Label-based aliases; unique names |
| Query RefId A returning mixed quantities | One Unit/threshold corrupts unlike fields | Split queries/panels or override per field |
| Checking only color to verify state | Color may stem from wrong thresholds/mappings | Cross-check raw values, labels, and rules |
| Decimals 0 for all ratios | Small error rates round to 0% | Precision aligned with SLO |
| Capping axis Max to hide spikes | Masks critical incidents | Soft bounds/auto scale + detail panel |
| Using overrides instead of query conversions | Misreads seconds/ms or bytes/bits | Convert data prior to formatting |
| Cloning panels with stale overrides | New query has different fields/units | Re-audit the entire override matrix |
| Copying dashboard JSON across versions untested | Schemas/formatting differ | Export from target UI; test staging |
| Setting No value "OK" for missing series | Masks telemetry loss | Handle No Data/freshness separately |

---

## 16. Case Study: Production Dashboard Falsely Shows "All KPIs Green"

### 16.1. Symptom

A dashboard has three Table fields:

| Field | Raw | True Meaning |
| --- | ---: | --- |
| `error_ratio` | 0.061 | 6.1% errors |
| `p95_latency_seconds` | 1.2 | 1.2 s |
| `request_rate` | 97 | 97 requests/s |

An author cloned a panel from an error-ratio-only dashboard. The new panel kept:

- Standard Unit Percent (0.0–1.0).
- Standard thresholds normal <0.05, critical ≥0.05.
- Regex `.*` override with green/red Color scheme.
- Name override `p95_latency_seconds` with Display name "Latency".
- Name override `request_rate` with Decimals 0.

Outcome: all three fields were evaluated against **error-ratio thresholds**, with wrong Units on latency and request rate. On-call saw misleading colors and numbers, creating false confidence or false alarms.

### 16.2. Root Cause Analysis

If raw values are right, the query is not at fault. Root causes:

1. **Wrong scope on default Unit:** Percent fits only `error_ratio`.
2. **Wrong scope on default Thresholds:** 0.05 applies only to ratio.
3. **Overly broad `.*` regex:** no semantic filter; hits all fields.
4. **Overrides changed too few properties:** updating Display name/Decimals left wrong units/thresholds intact.
5. **No testing on new fields:** cloned panel retained old styling.

### 16.3. Remediation

**First:** Reset Standard options to safe defaults:

```text
Unit = None
Decimals = 2
Display name = by field
Thresholds = only if a shared policy makes sense
```

**Next:** Create per-field overrides:

| Field | Unit | Decimals | Thresholds |
| --- | --- | ---: | --- |
| `error_ratio` | Percent (0–1) | 1 | 0.02 / 0.05 (illustrative) |
| `p95_latency_seconds` | seconds | 2 | 0.5 / 1.0 s (illustrative) |
| `request_rate` | requests/s | 0 or 1 | Only if capacity policy exists |

**Finally:** Remove/narrow the `.*` regex because no shared business color/threshold rule applies to all three.

### 16.4. Verify Fix

- Error ratio `0.061` → **6.1%**, critical ≥5%.
- p95 `1.2` → **1.2 s**, critical ≥1 s if policy defines that.
- Throughput `97` → **97 req/s**, no longer flagged critical simply for exceeding 0.05.
- Tooltips/Table headers show clear names.
- Query inspector still returns **the exact same raw values**.
- Independent alert rules are still checked in the evaluator; fixing panel colors does not fix alert rules.

### 16.5. Lesson Learned

**Cloning a panel does not clone its semantics.** Overrides built for `error_ratio` can break completely when the field changes to `request_rate`. Always review units, thresholds, matchers, and display names alongside queries whenever reusing a panel.

---

## 17. Self-Check Exercises

### Exercise 1 — Default or Override?

A Table has `service_name` (string), `memory_bytes` (number), `error_ratio` (number), and `latency_seconds` (number). The designer wants all numeric fields to show 2 decimal places while keeping separate Units per field.

**Question:** What goes into global Standard options vs. overrides?

### Exercise 2 — Overly Broad Regex

Both `request_latency_seconds` and `request_latency_ms` match `.*latency.*`, which sets Unit seconds.

**Question:** What risk arises and how should the regex be fixed?

### Exercise 3 — Two Overrides Matching Together

Override A matches `^http_latency_p(50|95|99)_seconds$` and sets Unit seconds. Override B matches `http_latency_p99_seconds` and sets Decimals 3.

**Question:** Is this a property conflict? Why or why not?

### Exercise 4 — Competing Units

Override A (regex `.*_seconds$`) sets Unit seconds. Override B (name `p95_latency_seconds`) sets Unit milliseconds.

**Question:** Even if the panel looks fine today, should both rules remain?

### Exercise 5 — Query RefId

A panel has Query A returning error ratio by region and Query B returning throughput by region. You want all A series in percent and all B series in requests/s.

**Question:** Which matcher fits? What must be checked if a Join transformation is present?

### Exercise 6 — SQL Rename

An SQL query renames alias `resident_memory_bytes` to `memory_used_bytes`. The old byName override stops applying.

**Question:** How do you detect and reduce schema-change risk?

### Exercise 7 — Status Code

A Table has `worker_state_code = 0` and `cpu_cores = 0`. A `Fields with type Number` override maps `0 → "Waiting"`.

**Question:** Why does `cpu_cores` break and how should you fix it?

### Exercise 8 — Unit and Calculation

PromQL histogram returns p95 `0.75` seconds. A panel override sets Unit milliseconds and Display name "750 ms".

**Question:** Did raw data change? How should you fix values/Units honestly?

### Exercise 9 — Thresholds

Raw error ratio is `0.035`. Policy is 2% warning, 5% critical. An override sets thresholds `2` and `5` assuming Grafana always stores percents in 0–100.

**Question:** Why is that wrong, and what raw numbers should thresholds use?

### Exercise 10 — Dynamic Names

Query `sum by (region)(rate(...))` returns three regions, yet shared Display name is "Traffic".

**Question:** How do you fix colliding legend names? What must be checked when the dashboard variable selects All?

### Exercise 11 — No Data

A panel keeps showing "Healthy" because Last (not null) picks a 20-minute-old sample. The author adds override No value = "OK".

**Question:** Does this fix data loss?

### Exercise 12 — Provisioning

A team deploys dashboard JSON to a new environment and notices some fields lost overrides because a plugin returns different aliases.

**Question:** Propose a verification workflow prior to release.

### Exercise 13 — Intentional Overlap

Standard Decimals = 2, regex `^latency_.*_seconds$` sets only Unit seconds, and exact name `latency_p99_seconds` sets Decimals 3 and Display name p99.

**Question:** Why is this design easier to maintain than putting Decimals 2 inside the regex override and overriding Decimals 3 in the name override?

### Exercise 14 — Split Panel or More Overrides?

A Time series panel has 12 series: 4 p95 latencies (seconds), 4 HTTP ratios (%), and 4 throughputs (req/s). Operators cannot read the axes even though all Unit overrides are correct.

**Question:** Should you solve this by adding more overrides? What design is better?

### Reference Answers

1. Put **Decimals = 2** in Standard options if appropriate, with no shared Unit. Use per-field overrides: `memory_bytes` → bytes, `error_ratio` → Percent (0–1), `latency_seconds` → seconds; leave `service_name` as text.
2. The broad regex forces seconds onto the milliseconds field. Use strict patterns like `^request_latency_seconds$` or `^.*_latency_seconds$` matching real naming, and add a separate rule for `_ms`.
3. **No**, A sets Unit while B sets Decimals—two distinct properties. Still verify matchers hit intended fields and check final rendering.
4. **No.** Two rules set opposing Units; remove the overlap or perform an explicit query conversion/rename. Never rely on implicit ordering to stay correct.
5. **Fields returned by query A/B** fits if every series within each query is uniform. After Join/Transform, verify frame provenance, field names, and matched series.
6. Check **Inspect → Data** after query edits, update matchers, enforce stable alias contracts, and include schema/override checks in code review.
7. Number type cannot distinguish enum codes from CPU cores; the mapping misapplies. Target **Fields with name = worker_state_code** and keep CPU numeric.
8. Raw remains `0.75` seconds; setting Unit milliseconds is wrong. Keep Unit seconds, or multiply by `1000` so raw becomes `750` and then use Unit milliseconds. Display name never alters raw values.
9. While the field remains a 0–1 fraction, raw thresholds must be **0.02** and **0.05**. `2` and `5` are off-scale.
10. Use a Display name/alias incorporating `region`, e.g., `checkout-api · eu-west-1`; ensure the query preserves `region` and names stay unique when All returns multiple series.
11. **No.** Last (not null) keeps stale data; No value does not measure freshness. Monitor timestamp/age, scrape health, No Data, and dedicated alert policies.
12. Export from the real Grafana version, diff configs, check matchers against actual data frames in the new environment, test null/zero/new fields/renames, and verify UI before rollout.
13. Decimals 2 has **one default source**, with p99 as the single exception. Two overrides never compete over Decimals.
14. Usually **split into three panels** or design dedicated clear axes/legends. Right Unit overrides alone cannot make three incompatible scales readable on one chart.

---

## 18. Pre-Save Dashboard Checklist

- [ ] Identified **field name, type, labels, refId, and raw unit** of every field.
- [ ] Global Standard options **do not force meaningless Units/Thresholds** onto multi-unit fields.
- [ ] Every override has a **clear matcher and purpose**.
- [ ] Regex matchers are narrow enough not to catch fields with different unit suffixes.
- [ ] RefId matchers are used only when each query is uniform, and tested after transformations.
- [ ] No two overrides set conflicting **Unit/Thresholds/Value mappings** on the same field.
- [ ] Where Decimals/Display name exceptions exist, logic and ordering are verified.
- [ ] Display names preserve identity across series/regions without colliding under All variables.
- [ ] Name-based overrides are not silently broken by aliases/renames/Organize fields.
- [ ] Value mappings apply only to fields sharing the same state contract.
- [ ] Decimals do not turn small errors into "0%" without annotation.
- [ ] Null, No Data, and stale values are handled distinctly from zero.
- [ ] Threshold colors are not confused with alerting rules.
- [ ] When multiple scales exist, considered **splitting panels** or labeling axes properly.
- [ ] Tested healthy, spike, zero, null, no data, new fields, and query renames.
- [ ] Verified in practice using Inspect → Data/Query inspector and Explore.
- [ ] Tested in target environment/tenant and time range.
- [ ] Dashboard JSON/provisioning reviewed, version-controlled, and re-tested post-upgrade.
- [ ] Display formatting or hidden fields are never used in place of data source permissions.

## 19. Summary and References

To coordinate **Standard options** with multiple **Field overrides** without conflicts, start from **data schema and field semantics**, then apply the minimal configuration needed:

1. Standard options for **defaults genuinely valid across all relevant fields**.
2. Group overrides when fields share **units/definitions**.
3. Exact-name overrides when **exceptions** are required.
4. Audit every field that can **match multiple matchers**, especially if identical properties receive opposing values.
5. Re-verify against raw responses, transformations, and the live dashboard before saving or provisioning.

A maintainable panel is not one with the fewest overrides at any cost, but one with **clear rule scopes, zero contradictions, accurate units, and easy testability**. When incidents happen, on-call engineers need the truth from Prometheus, Loki, Tempo, and related sources—not a puzzle of self-contradicting formatting rules.

Official documentation for your Grafana version:

- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
