# Keeping Colors Consistent to Identify the Same Service Across Panels

> **Chapter:** Time Series Charts  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

In a system health dashboard, operators routinely watch multiple charts side by side: **requests/second**, **5xx error ratio**, **p95 latency**, and **resource consumption**. If the `checkout` curve is blue on the traffic chart, orange on the error chart, and purple on the latency chart, viewers must re-read the legend every time their eyes shift. During incident response, these random color shifts make it easy to cross-reference the wrong service.

The goal of this lesson is to apply the convention **"same service → same identifying color"** across Time series panels, even when series ordering or dashboard variable values change. We will compare automatic palettes against **fixed colors assigned via field overrides**, standardize series names, test data-filtering scenarios, and distinguish **service-identity colors** from **threshold-status colors**.

After this lesson, learners can design a service color palette; use `Classic palette (by series name)` when appropriate; configure `Fixed color` via UI or dashboard config; read series names/labels properly; and verify color consistency across panels, time ranges, and UI themes.

## 1. Why Must Colors Carry Stable Meaning?

Suppose a dashboard tracks three services: `checkout`, `payment`, and `inventory`. On-call engineers need to spot `checkout` across all three charts:

| Panel | Quantity | Lines That May Appear |
|---|---|---|
| **Traffic** | HTTP requests/second | checkout, payment, inventory |
| **HTTP 5xx ratio** | Ratio of requests returning 5xx | checkout, payment, inventory |
| **Latency p95** | p95 response time | checkout, payment, inventory |

During an investigation, a viewer notices `checkout` spiking in p95 and immediately glances over to Traffic and 5xx ratio to check load and errors. When `checkout` wears the **same color** on all three panels, scanning across panels takes far less effort. Even so, color is only **a supporting visual cue**: legends, panel titles, and units must remain explicit.

### Two Color Roles Serving Two Different Questions

| Color Role | Question the Viewer Needs Answered | Example |
|---|---|---|
| **Categorical (identity) color** | "Which service does this line belong to?" | checkout blue, payment orange, inventory purple |
| **Semantic (status) color** | "Is this value normal, warning, or critical?" | Threshold lines, warning regions, red state when SLO breached |

**Do not swap these two meanings within the same legend.** If blue always stands for checkout, a checkout curve should not suddenly turn red while the legend still presents it as "checkout's identity color," unless status-based coloring is explicitly documented. To preserve recognition, keep **fixed line colors** and represent thresholds using **reference lines, annotations, threshold bands, or separate status panels**.

## 2. Understanding How Grafana Automatically Picks Colors

When a Time series panel holds multiple fields/series, Grafana uses a **Color scheme** to pick colors. Relevant choices for this lesson:

| Color Mode | Mechanism | Stable Across Data Changes? | When to Use |
|---|---|---|---|
| **Classic palette** | Assigns colors by field/series **order** | **Not guaranteed** if series reorder, appear, or disappear | Standalone charts with little cross-panel color linking needed |
| **Classic palette (by series name)** | Assigns colors based on **series name** | Usually stable when names match and palette rules match | Dynamic series lists without requiring exact pre-specified colors |
| **Single color** | One shared color for targeted fields | Stable per choice, yet cannot distinguish multiple services if panel-wide | Single series, or as the color inside one field override |
| **From thresholds (by value)** | Color depends on thresholds and value | Not fixed per service | Panels depicting alert/SLO severity |
| **Fixed color via override** | Assigns an exact color to matching fields/series | **Most stable for intentional color conventions** as long as name/matcher matches | Same service must hold the same color across multiple panels |

Per Grafana documentation, `Classic palette` assigns by order, while `Classic palette (by series name)` assigns by name. This explains why a query adding a new service or a variable filtering out the first service can shift the colors of remaining series under an order-based palette.

### Illustration When Series Order Changes

**Initially:**

| Returned Order | Series | Example Color from Order Palette |
|---:|---|---|
| 1 | checkout | Blue |
| 2 | payment | Orange |
| 3 | inventory | Purple |

**After filtering to only payment and inventory:**

| New Order | Series | Example Color from Order Palette |
|---:|---|---|
| 1 | payment | Blue |
| 2 | inventory | Orange |

These colors illustrate only the **position-based mechanism**, not a guarantee of the exact first color in every Grafana version. The point is that **payment can change color even though the service did not change**. With a by-name palette, the same series name generally keeps the same color across panels using the same rule; with a **fixed override**, the author explicitly locks which hex code payment receives.

## 3. Building a Service Identity Color Palette

Before editing dashboards, standardize the mapping from canonical service name → color code. Example for the lab:

| Canonical Service | Suggested Color | HEX Code | Semantics |
|---|---|---|---|
| `checkout` | Blue | `#5794F2` | Identifies checkout **only** |
| `payment` | Orange | `#FF9830` | Identifies payment **only** |
| `inventory` | Purple | `#B877D9` | Identifies inventory **only** |

This is an **illustrative palette**, not a mandatory Grafana standard. Verify legibility on both light and dark themes, on monitors used in operations rooms, and for viewers with color-vision deficiency. Do not claim these hex codes automatically satisfy every contrast or accessibility guideline.

### A Simple "Visual Contract"

1. **The identity key is the canonical service name**, not position in query results or legend order.
2. **A service's color stays consistent** across Traffic, Error ratio, Latency, and other per-service panels.
3. **Units are defined by each panel**: requests/s, percent, seconds, etc.; colors never replace titles and units.
4. **Alert states have independent markers**: threshold lines, Error labels, deploy annotations, or status panels if needed.
5. **Adding a new service requires updating the convention**; avoid accidentally reusing a color already assigned to a frequently compared peer service.
6. **The palette is tested across both themes** together with legends, tooltips, strokes, and contrast.

If a dashboard tracks dozens or hundreds of services, keeping every color clearly distinguishable is impossible. Instead add **filter variables**, split dashboards by group, or use a by-name palette while highlighting only a few key services. Manually maintaining hundreds of HEX overrides usually costs more upkeep than it returns.

## 4. Input Data: One Series Name Must Point to the Same Service

By-name coloring works well when **series names stay stable**. For metrics, display names can come from metric names, labels, legend formats, and transformations. Two queries both measuring checkout yet returning different names can receive two different colors.

Suppose Prometheus emits counter `http_requests_total` with labels `service`, `env`, `status`, and a classic histogram `http_request_duration_seconds_bucket`. These metric and label names are **illustrative data only** and do not automatically exist in every application.

### Panel 1: HTTP Traffic

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service"
    }[$__rate_interval]
  )
)
~~~

Set the Prometheus query **Legend format** to:

~~~text
{{service}}
~~~

The panel shows series names `checkout`, `payment`, `inventory` instead of long expression strings. The formula runs `rate()` on each counter before summing by service, preserving the `service` label for the legend. Unit: **requests/second**.

### Panel 2: HTTP 5xx Ratio

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service"
    }[$__rate_interval]
  )
)
~~~

Also set **Legend format** to `{{service}}`. The result is a **0–1 ratio**: `0.02` equals 2%; in the panel choose **Percent (0.0–1.0)**. If no 5xx series or traffic exists, data may be absent; never assume it means 0% errors.

### Panel 3: p95 Latency from Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        env=~"$env",
        service=~"$service"
      }[$__rate_interval]
    )
  )
)
~~~

After computing the quantile, the result retains the `service` label. Set **Legend format** to `{{service}}` and choose **seconds** as the unit. This estimates p95 from a **classic histogram** with `le` buckets; native histograms or different instrumentation require different queries.

**Important:** `$env` and `$service` variables must be created in the dashboard with valid values; regex matchers support multi-value/All selection per Prometheus variable interpolation. In a lab without variables yet, start with fixed selectors like `env="staging"`, `service=~"checkout|payment|inventory"`, then introduce variables later.

### Why Not Use Full Metric Names as Color Keys?

If one panel names the series `checkout requests/s`, a second `checkout 5xx %`, and a third `checkout p95`, **Classic palette (by series name)** hashes them into different categories despite representing the same service. In a dashboard where **each panel already has its own title and unit**, setting the legend to `checkout` on all three panels is usually cleaner.

In a panel containing **multiple quantities at once**, `checkout` alone cannot distinguish two curves. Then include metric names in legends and consider a convention like **color = service, line style = metric**, or split quantities into separate panels. Never give two different quantities the exact same color without labels or line styles to tell them apart accurately.

## 5. Approach A: Using "Classic palette (by series name)"

This is a straightforward approach when series names are stable and you do not yet require `checkout` to match an exact custom hex code.

1. Open **Dashboard → Time series panel → Edit**.
2. Under **Standard options**, locate **Color scheme** or the equivalent color selector in your Grafana version.
3. Choose **Classic palette (by series name)**.
4. In the Prometheus query editor, set a consistent **Legend format** of `{{service}}` across all three panels.
5. Save panel/dashboard and apply the same Color scheme on each peer panel.
6. Select one service, multiple services, then uncheck one via dashboard variables to verify each series keeps its color by **name**.

**Advantage:** no per-service overrides to write; suits dynamically changing service lists. **Limitation:** Grafana picks colors automatically from the name, which can yield hard-to-distinguish colors or shift across plugin/version/theme palette handling. Do not treat this as a fixed HEX contract across every dashboard or version.

Therefore, if the team requires **"payment is always `#FF9830`"** on long-lived dashboards, use **field overrides with fixed colors** in the next section.

## 6. Approach B: Assigning Fixed Color via Field Overrides

A **Field override** applies properties to one or more fields/series matching a rule. Grafana supports matchers like **Fields with name**, **Fields with name matching regex**, by field type, by query, and others. For service color conventions, **explicit name matchers** are usually easiest to read and verify.

### 6.1. Configuring in the Panel Editor

1. Open the **Traffic** panel showing checkout/payment/inventory data; click **Edit**.
2. Open **Overrides** and click **Add field override**.
3. Choose **Fields with name**; pick `checkout` from the list.
4. Click **Add override property**; locate the field's color setting (depending on version, under **Standard options → Color scheme / Single color**, or **Color → Fixed color**).
5. Pick fixed color `#5794F2` for checkout using the color picker or custom HEX if the UI allows.
6. Repeat for `payment` → `#FF9830` and `inventory` → `#B877D9`.
7. Save, refresh, and check the legend to confirm all three lines match the palette; select/deselect services to test.
8. Repeat those three rules on **HTTP 5xx ratio** and **Latency p95**; save the dashboard.

A quick shortcut when series already appear in the **legend** is **clicking the color swatch next to the series name** and picking a color. Per Grafana docs, changing color from the legend automatically creates the **corresponding override**; afterward, open the Overrides tab to confirm it matched the right series.

### 6.2. Using "Fields with name matching regex" When Needed

If multiple panels genuinely use structured field names that cannot be simplified to plain service names, regex can target every field for a service, e.g.:

~~~text
^checkout(?:$| · )
~~~

This illustrative regex matches `checkout` or names starting with `checkout · `. It **does not** match other patterns such as `service=checkout`, `checkout-01`, or `HTTP | checkout`. Always inspect real field names and test the regex inside the editor before relying on it.

**Note:** Regex matching inspects the **field/series name** seen by overrides, and does not automatically inspect a Prometheus `service` label in every data frame shape. If post-transformation names differ from legends or the matcher misses, check **Inspect → Data** for field name and display name and update the matcher to match actual output. Avoid overly broad regexes like `.*check.*`, which can accidentally recolor `healthcheck` and unrelated metrics.

### 6.3. Keep Override Rules Clean and Readable

| Matcher | Value | Property | Expected Result |
|---|---|---|---|
| Fields with name | `checkout` | Fixed color `#5794F2` | Only the checkout series is blue |
| Fields with name | `payment` | Fixed color `#FF9830` | Only the payment series is orange |
| Fields with name | `inventory` | Fixed color `#B877D9` | Only the inventory series is purple |

Avoid creating two overrides targeting color on the same series with conflicting values. When both regex and exact-name rules match, check **application order and effective value** in your actual Grafana version. Keep one authoritative color rule per category to ease maintenance.

## 7. Applying the Same Rules Across Multiple Panels

Grafana manages **field overrides per panel**; setting checkout's color in Traffic does not automatically apply that override in Latency. Establish a workflow so panels do not drift apart as new panels or queries are added.

~~~mermaid
flowchart LR
    S["Service color palette<br/>checkout = blue<br/>payment = orange<br/>inventory = purple"] --> Q["Standardized series name:<br/>{{service}}"]
    Q --> P1["Traffic panel"]
    Q --> P2["HTTP 5xx ratio panel"]
    Q --> P3["Latency p95 panel"]
    S --> O["Fixed color overrides<br/>applied per panel"]
    O --> P1
    O --> P2
    O --> P3
~~~

### Practical Deployment Approaches

- **Small dashboards:** configure overrides on each panel, using the color table as a review standard.
- **Many similar panels:** create one panel with the full override set as a **template**, duplicate it, then swap queries, titles, and units; verify rules still match the new series.
- **Code-managed workflows:** store overrides in dashboard JSON/provisioning or IaC, reusing the same mapping when generating panels.
- **Using library panels:** useful for reusing identical panels, though it does not create global color overrides across different panel types. Individual panel configs still require checking.

**Note:** Grafana's **Copy styles/Paste styles** feature (when available in your version) does not copy **field overrides** by default. Never paste styles and assume the service color palette transferred to the new panel. Open Overrides and inspect directly after copying.

### Naming Rules for Panels and Legends

| Location | Suggested Naming | Reason |
|---|---|---|
| Panel title | `HTTP requests/s by service` | States quantity and unit |
| Panel title | `HTTP 5xx ratio by service` | States this is a ratio |
| Panel title | `Latency p95 by service` | States the measured percentile |
| Legend in each panel | `checkout`, `payment`, `inventory` | Short, consistent color key |
| Description | Prometheus source, `rate()` window, threshold meaning | Readers never have to guess |

Do not name a series `Checkout API` in one panel and `checkout-prod` in another when both represent the same service. To distinguish environments, state it clearly in the **title**, filter variable, and description—or standardize a new category key like `checkout/staging` when intentionally separating two entities.

## 8. How Colors Appear in Dashboard JSON/Provisioning

In dashboards managed via Git and provisioning, field colors typically live inside `fieldConfig.overrides` in the **panel configuration**. The JSON below illustrates **only the `fieldConfig` fragment of a Time series panel**, not a complete dashboard JSON:

~~~json
{
  "fieldConfig": {
    "defaults": {
      "color": {
        "mode": "palette-classic-by-name"
      }
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "checkout"
        },
        "properties": [
          {
            "id": "color",
            "value": {
              "mode": "fixed",
              "fixedColor": "#5794F2"
            }
          }
        ]
      },
      {
        "matcher": {
          "id": "byName",
          "options": "payment"
        },
        "properties": [
          {
            "id": "color",
            "value": {
              "mode": "fixed",
              "fixedColor": "#FF9830"
            }
          }
        ]
      },
      {
        "matcher": {
          "id": "byName",
          "options": "inventory"
        },
        "properties": [
          {
            "id": "color",
            "value": {
              "mode": "fixed",
              "fixedColor": "#B877D9"
            }
          }
        ]
      }
    ]
  }
}
~~~

In common dashboard JSON schemas, matcher `byName` targets the field/series name and `color.mode = fixed` locks a specific hex color. Depending on Grafana version and dashboard API schema, JSON structures may migrate on import/export. Always **create an override in the UI, export the dashboard from your running version, and inspect the actual JSON** before automating generation. Never assume every version shares an immutable schema.

### Review Workflow When Managed in Git

1. Define a shared standard color palette for key services.
2. When adding new panels/queries, ensure queries keep the `service` label and legends display canonical names.
3. Cross-check `fieldConfig.overrides` on the new panel against the current mapping.
4. Test import/provisioning in a lab environment; check rendering on Time series and legends.
5. When renaming a service from `checkout` to `checkout-api`, update **matchers** or alias normalization, since old overrides will no longer match.
6. After upgrading Grafana, re-check by-name palettes and fixed colors on migrated dashboards, especially if field structures or transformations changed.

Colors configured in the UI or JSON are **display settings**; they do not modify metric values or data source permissions.

## 9. Preserving Colors Across Variables and Multiple Environments

Suppose the dashboard has a `service` variable allowing **Multi-value** and `All`. With Prometheus, the query is:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service"
    }[$__rate_interval]
  )
)
~~~

Scenarios to test:

| Variable Selection | Series That May Appear | Expected Color |
|---|---|---|
| checkout, payment, inventory | All three | Matches the finalized palette |
| Only payment | payment | **Payment stays orange**, does not become the palette's first color |
| payment + inventory | Two series | Payment orange, inventory purple |
| Uncheck checkout then re-check | Order and list may shift | Checkout stays blue |
| Add new service `search` | Adds series without override | Uses temporary default color until palette is updated |

If the query uses `sum(...)` **without** keeping `service`, all selected services collapse into one aggregate series. Then a legend named `checkout` becomes wrong, and there is no basis for per-service coloring. **Preserve the grouping label in the query** whenever a chart compares services.

### When Label Names Differ Across Data Sources

In a full observability dashboard, sources may use:

| Source | Example Label / Attribute | Sensible Normalization |
|---|---|---|
| Prometheus | `service` | Preserve service via `sum by (service)` |
| Loki | `service_name` or `app` | Rename in query/transform when plotting **aggregated counts**, if suitable |
| Tempo | `resource.service.name` | Align service name mapping when analyzing traces |
| Tabular/SQL data | `application_name` | Select canonical alias/column as series name when building Time series |

**Do not assume every source uses the same label name.** When building a Time series from LogQL error counts per service, standardize the legend's series name to the same canonical service name. Yet never alter raw log messages or trace attributes purely for color matching; investigation evidence must stay intact.

### Multiple Instances of the Same Service

A query `sum by (service, instance)(...)` can produce `checkout / instance-1`, `checkout / instance-2`. Design depends on purpose:

- **Overview panel:** aggregate by service for **one series per service** with fixed service color.
- **Instance-level panel:** keep instance, give clear names, and optionally style instances in the same **color family** or distinct line styles while keeping them distinguishable; never pretend they are one series.
- **Overcrowded screen:** filter with an instance variable or drill down to a detail dashboard. Color cannot replace reducing line counts and bounding cardinality.

## 10. Coordinating Color with Line Styles, Legends, Tooltips, and Thresholds

Keeping colors consistent is step one; a good dashboard must also **remain readable without relying on color alone**.

### Line Style and Width

When one service has multiple line types on the **same panel**, apply additional overrides:

| Quantity | Identity Color | Line Style | Example Legend Name |
|---|---|---|---|
| checkout requests/s | Blue | **Solid** | `checkout · traffic` |
| checkout 5xx/s | Blue | **Dashed** | `checkout · 5xx` |
| payment requests/s | Orange | **Solid** | `payment · traffic` |
| payment 5xx/s | Orange | **Dashed** | `payment · 5xx` |

If error ratio and traffic differ in units, **do not force them onto the same Y-axis** just to use this style trick. Separate panels are usually easier to read; this table merely illustrates combining **color = service** with **stroke = metric** when comparing on one panel is genuinely valid.

**Line style** (Solid, Dash, Dots), **Line width**, and **Show points** can be configured globally or via field overrides depending on version/visualization. Verify after updating panels, especially with line stacking or closely packed series.

### Legends and Tooltips

- **Show the legend** on panels with more than one service; never rely on color alone.
- Place the legend sensibly (e.g., below the panel), making sure service names are not truncated.
- When adding `Last`, `Max`, or `Min` to legends, know which time range they aggregate over.
- Use tooltips to verify **timestamp, service, and value**, avoiding comparing two points at different timestamps.
- If clicking a legend entry isolates one series, restore all series before concluding "no other services exist."

### Thresholds Must Not Break the Color Contract

Suppose the `HTTP 5xx ratio` panel has a 1% or 2% warning mark per the service's actual SLO. Keep the `checkout` line blue and draw **threshold lines** or annotated levels with explicit values. If you switch to **From thresholds (by value)** so lines change color by value, update legends and conventions accordingly because color now **encodes status** rather than service identity.

**Do not treat 1% or 2% as universal standards**: those thresholds are illustrative; configure thresholds strictly from agreed SLOs and operational rules. Breach limits vary by service and environment.

## 11. Testing Colors in Light/Dark Themes and Accessibility

Grafana supports light and dark themes; a color crisp on a dark background can wash out on a light background, especially with thin strokes or close hues. Evaluate **in real viewing conditions**:

1. Enable dark theme and inspect all three panels with all three services and default line styles.
2. Switch to light theme and repeat; watch pale colors that lose contrast.
3. Resize panels to the compact layout operators actually use; check whether legends, tooltips, thresholds, and lines stay distinguishable.
4. Test print/screenshot or low-color modes if needed in your workplace; add line styles/labels rather than relying solely on hue.
5. When multiple series rise/fall together, confirm tooltips still identify each service and timestamp accurately.

**Do not treat the three HEX codes in Section 3 as certified for accessibility.** Check contrast with tools suited to your line width, background, and viewing setup; swap colors if viewers cannot tell them apart reliably.

## 12. Real Troubleshooting Scenarios and Diagnosis

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Payment turns from orange to blue after filtering out checkout | Panel uses order-based **Classic palette** | Switch to by-name palette or Fixed color override for payment |
| Checkout has three different colors across three panels | Mismatched series names, order-based palette, or missing overrides | Standardize legend `{{service}}` and apply overrides on each panel |
| Checkout override exists yet does not apply | Field name mismatch, changed alias, or transformation renamed field | Check actual field/series in Inspect, fix matcher |
| Adding a new service shifts every color | Order-based palette relies on list index | Try `Classic palette (by series name)` or fixed overrides |
| Every series turns the same color | **Single color** selected panel-wide | Use single color only inside field overrides, or choose a categorical palette |
| Service color turns red above threshold | Panel uses `From thresholds (by value)` | Re-align color semantics; use independent threshold markers when keeping fixed identity |
| Same color on two different-metric lines blurs together | Legend shows only service without metric or line style | Split panels or add clear names/line styles |
| Traffic panel shows only one line named `Value` | Query dropped `service` during aggregation or output/legend lacks label | Use `sum by (service)` and verify post-query labels |
| Duplicated panel loses color mapping | Modified query changed series names; old overrides miss | Re-check matchers and legends after duplicating |
| Paste styles did not copy colors | Style paste does not copy field overrides | Copy full panel config appropriately or add overrides manually |
| Colors readable on dark theme fade on light | Insufficient contrast and stroke width | Pick higher-contrast colors, adjust width, show legend, test both themes |
| Colors shift after JSON import | Dashboard schema/field config/series names changed | Export JSON from target build and verify applied overrides |
| 5xx error line has no fixed color | No 5xx series returned because zero errors occurred | Verify query in Explore; do not invent 0 or blame missing overrides |

### Quick Debugging Sequence

**(1)** Open Explore to confirm the query still returns the `service` label → **(2)** open panel Inspect/Data to check actual field names → **(3)** confirm Legend format → **(4)** inspect Color scheme and each override → **(5)** check whether transformations/thresholds alter coloring → **(6)** test changing variables and themes.

If colors shift when a dashboard variable changes series count, fix palette/overrides. If the query fails to return the right services, **fix data and aggregation before touching colors**.

## 13. Hands-On Lab: Three Services, Three Charts, One Palette

**Scenario:** A Grafana lab has Prometheus metrics for `checkout`, `payment`, and `inventory`. The team wants to scan the dashboard and spot the same service across all three charts without memorizing legend positions.

### Preparation

- Grafana with dashboard edit permissions and an accessible Prometheus data source.
- HTTP counter and classic histogram metrics with data, or equivalent metrics; update illustrative queries to match real names and labels.
- Pre-created `env` and `service` variables, or fixed selectors.
- Every panel query returns **multiple series by service**, without aggregating away the label.

### Executing Both Approaches

**Approach A — By-name palette**

1. Build three Time series panels: requests/s, 5xx ratio, and p95 latency using PromQL from Section 4.
2. Set Legend format on all three to `{{service}}`. Confirm names render accurately.
3. Choose **Classic palette (by series name)** in all three panels.
4. Compare checkout/payment/inventory colors across panels; test filtering and refreshing.
5. Note the limitation: services do not yet have locked HEX codes; Grafana assigns colors.

**Approach B — Fixed overrides**

6. In each panel, add three **Fields with name** rules for checkout/payment/inventory.
7. Pick exact `#5794F2`, `#FF9830`, `#B877D9`. Do not use From thresholds for line color while testing the identity contract.
8. Save the dashboard. Select **All**, **payment**, **checkout + inventory**, and **All** again; confirm each service retains its exact hex code.
9. Open `HTTP 5xx ratio`, add a lab-appropriate threshold, and confirm the threshold line does not alter the service's identity color.
10. Test light/dark themes, panel sizes, and isolating one series via the legend.
11. Export or inspect dashboard JSON (if permitted) and confirm `byName` matchers and fixed colors inside `fieldConfig.overrides`; omit any secrets or sensitive data from submissions.
12. Add a hypothetical new service `search` and describe how to extend the palette without changing existing services.

### Verification Checklist

| Criterion | Evidence to Present |
|---|---|
| Three panels measure right quantities | Queries and units: requests/s, percent 0–1, seconds |
| Stable series names | Legends all contain `checkout`, `payment`, `inventory` |
| Palette applied | All three services use identical HEX codes across all three panels |
| Order-independent | Filtering/reordering series preserves colors |
| Thresholds separate from identity | Service lines and threshold markers remain distinct |
| Maintainable | Overrides are explicit; renaming aliases includes updating matchers |
| Readable across themes | Legends, tooltips, and acceptable contrast verified in practice |
| Proper boundaries | Does not claim color overrides enforce permissions or filter source data |

### Self-Evaluation Questions

1. Why can `Classic palette` change payment's color when checkout disappears?
2. What does `Classic palette (by series name)` solve, and why are fixed overrides still preferred when an organization mandates exact HEX codes?
3. What happens if the p95 panel uses legend `checkout-latency` while the traffic panel uses `checkout`?
4. How do you make checkout share the same color across all three panels? Which settings must be repeated per panel?
5. If PromQL uses `sum(...)` instead of `sum by (service)(...)`, why can you not keep distinct colors per service?
6. Clicking a color swatch in the legend changes color via which mechanism, and where should you inspect afterward?
7. A panel needs both checkout identity color and a visual cue when p95 breaches SLO. How should you represent the threshold so viewers do not confuse color meanings?
8. After pasting styles onto a new panel, why must you re-check field overrides?
9. With 100 services, can 100 distinct colors remain readable? What design adjustments are needed?
10. When an override fails to apply, name three checks before changing HEX codes.

## 14. Deployment Rules for Operational Dashboards

1. **Identify by canonical labels.** The same service must carry a consistent name across query results, legends, and peer panels.
2. **Use by-name palettes for dynamic lists.** When service lists change frequently without requiring exact HEX codes, `Classic palette (by series name)` is a clean choice.
3. **Use fixed overrides when colors are contractual.** Match via verified `Fields with name`/regex, apply per panel, and document the palette in dashboard governance guidelines.
4. **Separate categorical colors from status colors.** Service color answers "who?", threshold answers "how severe?"; never use one color channel to answer two conflicting questions.
5. **Never rely on color alone.** Legends, titles, units, tooltips, line styles, and layout order all aid recognition.
6. **Re-test after changes.** Whenever adding a service, editing queries, renaming fields, changing variables, importing/provisioning, or upgrading Grafana, re-verify colors and rendering across peer panels.
7. **Keep the observability goal.** Color helps eyes jump quickly from Traffic to Errors and Latency for the same service; when spotting anomalies, operators must still read values, time range, and queries, then drill down via Explore, Logs/Tempo, or configured links.

**Key Takeaways:** Order-based automatic coloring works fine for a single standalone chart, yet easily breaks recognition across panels. When tracking the same service across views, **standardize series names** and **pick a stable coloring mechanism**; when exact colors must be guaranteed, use **Fixed color field overrides** paired with verification checks whenever dashboards change.

### Official References

- [Grafana — Configure standard options: Color scheme](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Configure a legend: Change a series color](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Panel editor and Copy/Paste styles](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-editor-overview/).
