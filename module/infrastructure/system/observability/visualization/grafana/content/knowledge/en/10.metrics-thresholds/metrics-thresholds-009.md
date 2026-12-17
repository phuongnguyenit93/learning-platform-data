# Distinguishing Display Color Thresholds from Alerting Rules

A Grafana panel shifts from **green** to **red** when p95 latency exceeds 800 ms. That **does not mean** Grafana sent an alert to the on-call team. Conversely, an alert rule can be **Firing** even while a viewer sees a green panel, because the chart uses a different time frame, query, or aggregated value. Both mechanisms use the word "threshold", yet they have **different objects, execution schedules, states, and operational consequences**.

This lesson belongs to the **Metrics and Thresholds** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches dashboard design to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, cross-signal links, permissions, and provisioning to analyze incidents. This lesson cleanly separates **visualization colors/thresholds** from **alerting rules that can transition to Firing and route notifications**.

> **Rule to remember:** **Panel thresholds** answer "which color or reference line should help a dashboard viewer interpret this value?". **Alert rules** answer "which condition is checked automatically on a schedule, for how long, what alert state it creates, and who gets notified?". They do not stay synchronized automatically just because you entered the same number.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between a **visual threshold**, an **alert rule query/condition**, an **alert instance state**, and a **notification**.
2. Configure color thresholds for **Stat**, **Gauge**, or **Time series** panels without confusing them with creating alerts.
3. Construct an example Prometheus rule with an appropriate calculation, condition, **evaluation interval**, **pending period**, and No Data/Error policy.
4. Distinguish current dashboard colors from **Normal**, **Pending**, **Firing**, or **Recovering** states (when keep-firing is configured).
5. Select thresholds in the exact **unit**: 0–1 vs. 0–100 percentages, seconds vs. milliseconds, counters vs. rates.
6. Understand how **contact points**, **notification policies**, mutes/silences, and permissions affect whether notifications arrive.
7. Troubleshoot why a panel is red with no alert, or why a rule is Firing while a panel looks normal; build a safe dashboard handoff checklist.

## 2. Two Independent Processing Flows

~~~mermaid
flowchart TB
    DS["Backend<br/>Prometheus / Loki / other source"] --> PQ["Panel query"]
    DS --> AQ["Alert rule query"]
    PQ --> PT["Transformations / reduce<br/>per panel config"]
    PT --> V["Thresholds + Field options<br/>colors, units, threshold lines"]
    V --> UI["Dashboard viewer<br/>green / yellow / red"]
    AQ --> EX["Alert condition + expressions<br/>evaluated on schedule"]
    EX --> ST["Alert instances<br/>Normal / Pending / Firing ..."]
    ST --> NP["Notification policies<br/>grouping, routing, muting"]
    NP --> CP["Contact point<br/>email / chat / other receiver"]
~~~

This is a **conceptual diagram**, not a claim that the backend and Grafana always execute every step in the same process. Depending on deployment, rules may be evaluated by **Grafana-managed alerting** or a **data-source-managed alerting system**. Either way, **changing color inside a panel is never a command to send a notification**.

### 2.1. Calling Each Component by Its Right Name

| Component | Function | Example |
|---|---|---|
| **Panel query** | Fetches data for display | PromQL computing p95 latency |
| **Visual threshold** | Bands values to draw colors, threshold lines, or shaded regions | Yellow from 0.3 s; red from 0.8 s |
| **Field configuration** | Chooses unit, color scheme, min/max, display name | Unit = seconds |
| **Alert rule** | Defines query and condition evaluated periodically | p95 greater than 0.8 s for 5 minutes |
| **Evaluation group / interval** | Schedule on which the rule runs | Every 1 minute |
| **Pending period** | Duration condition must hold before turning Firing | 5 minutes |
| **Alert instance** | Alert state tied to a specific label set | checkout, region=apac, Firing |
| **Contact point / notification policy** | Defines how and where notifications go | On-call team receives email/chat |
| **Silence / mute timing** | Suppresses notifications by condition/time | Planned maintenance mute |

A dashboard can contain dozens of thresholds and **zero alert rules**. An alert rule can run and Fire **even with nobody viewing any dashboard**; in fact, a rule does not even have to be linked to a specific panel.

## 3. What Is a Visual Threshold?

### 3.1. Meaning of Panel Colors

Thresholds in a visualization specify how Grafana interprets values **already present in the panel**, e.g.:

- **Stat:** current p95 number turns green/yellow/red per steps.
- **Gauge / Bar gauge:** bar/arc color expresses severity along the scale.
- **Time series:** can render **threshold lines or regions**, and depending on color scheme/field overrides, line or fill color reflects severity.
- **Table:** cells/values are colored via field options, thresholds, or value mappings.

For colors to be meaningful, verify the **query**, **reduction** (e.g., Last), and **unit** first. Color acts solely as a visual guide for viewers, never replacing evaluation/event machinery.

### 3.2. Example: p95 Latency in Seconds

Suppose Prometheus provides classic histogram **http_request_duration_seconds_bucket** for checkout. Estimate p95 from bucket rates:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      env="prod"
    }[5m])
  )
)
~~~

This illustrative query uses a **classic histogram** with the `le` label. Metrics and labels must exist in the real environment; native histograms or other sources use different queries. Returned values are in **seconds**.

Hypothetical color threshold set:

| p95 value range | Suggested color | Interpretation |
|---|---|---|
| Below **0.3 s** | Green | Target zone for the illustrative dashboard |
| **0.3 s** to under **0.8 s** | Yellow | Needs monitoring |
| **0.8 s** and above | Red | Value at critical level per convention |

These are **hypothetical learning thresholds**, not universal SLOs for all systems.

In a Stat panel with **Thresholds mode: Absolute**, set base **green**, step **0.3** yellow, and step **0.8** red. Select **Unit: seconds (s)** or an appropriate duration unit, verify values in the UI share the same scale; if backend data is in seconds, never enter **800** for **800 ms** without converting the data.

### 3.3. Absolute and Percentage Are Not the Same

In visualizations/versions offering **Thresholds mode**:

- **Absolute:** step equals the field value, e.g., **0.8 s**.
- **Percentage:** step is computed relative to the field's configured/derived min–max range, not automatically "request error ratio".
- **Percent (0.0–1.0)** and **Percent (0–100)** under **Unit** are display scales; neither implies thresholds are using **Percentage mode**.

For example, an error ratio query returns **0.07**. With unit **Percent (0.0–1.0)**, Grafana displays ~**7%**; the Absolute threshold to turn red at **5%** is **0.05**, not **5**. Only when the query multiplies by 100 and returns **7** is red threshold **5** appropriate.

### 3.4. Which Value Does a Stat Panel Display?

A Time series has many points over 1 hour, whereas **Stat** usually selects one value via a **calculation/reducer** such as Last, Last not null, Mean, or Max. Depending on choice:

- **Last:** color reflects the final selected point.
- **Mean:** color reflects the average of samples received by the panel.
- **Max:** color reflects the maximum value in the active data range.

Never title a panel "Current p95" while coloring it from the **Mean of a 24-hour p95 series** without documenting it. Moreover, colors can shift whenever viewers change the dashboard time range or variables; alert rules do not automatically inherit that panel reduction.

## 4. How Is an Alert Rule Different?

### 4.1. Conditions Run on Schedule, Independent of Open Dashboards

A **Grafana-managed alert rule** typically defines:

1. **Data source and query** fetching data (or queries A/B).
2. **Expressions** to reduce or transform data if needed, such as Reduce Last, Math, or Threshold.
3. Final **Condition** deciding whether the threshold was breached.
4. **Evaluation group** and **evaluation interval** dictating when the system evaluates the rule.
5. **Pending period / keep firing for** (if used) governing condition persistence before/after Firing.
6. **Labels and annotations** describing service, severity, runbook/dashboard links, and context.
7. **No Data/Error policies** and notification routing per Grafana Alerting architecture.

Depending on UI version, form order and features may vary. For rules managed by Prometheus/Alertmanager or another data source, rule location and routing mechanics can differ from Grafana-managed alert rules.

**Key takeaway:** Rules evaluate **even when no dashboard is open**. Panel colors appear only when data is queried and rendered on a dashboard.

### 4.2. Alert Conditions Require Unambiguous Quantities

Example rule "**checkout p95 exceeds 800 ms**":

- Query **A:** PromQL computing p95, returning **seconds**.
- Expression or condition: **A > 0.8** (or Reduce Last then check > 0.8 depending on rule format/config).
- Evaluation interval: **1 minute**.
- Pending period: **5 minutes**.
- Labels: **service=checkout**, **env=prod**, **severity=warning** or internal conventions.
- Annotation: **summary**, metric meaning, window, dashboard/runbook link.

A rule does not automatically fire a notification just because its query condition matches **red** in a panel. You need a valid, enabled rule, proper permissions/evaluation path, and notification routing. Even a **Firing** rule does not guarantee recipients saw a message: delivery still depends on notification policies, mutes/silences, contact points, network connectivity, and delivery status.

### 4.3. Distinguishing Rule State from Notification

| Concept | Question answered | Example |
|---|---|---|
| **Condition true** | Did a single evaluation cross the threshold? | p95 at evaluation timestamp is 0.95 s |
| **Pending** | Is the condition true, but not yet held long enough? | True for 2 minutes out of a 5-minute pending period |
| **Firing** | Has the rule instance satisfied condition and duration rules to alert? | True continuously across required evaluations |
| **Recovering** | Has the condition cleared, yet still inside keep-firing window if set? | No longer breached, temporarily held Firing |
| **Notification** | Was a message routed/sent to a contact point? | Email/chat sent, possibly grouping multiple instances |
| **Silence / mute** | Are notifications temporarily suppressed while rule state remains active? | Scheduled maintenance window |

**A Firing alert instance and a delivered notification are two separate events.** When testing, check both **rule state** and **notification log/history** if provided.

## 5. Comparing Color Thresholds and Alert Rules

| Criterion | Visual threshold | Alert rule |
|---|---|---|
| Goal | Guide viewers to interpret severity | Automatically check conditions and produce alert states |
| Where configured | Panel editor → Field options/Thresholds | Alerting → Alert rules or corresponding rule manager |
| Target | Plotted field/series/value | Query + condition + alert instance labels |
| Active time | When panel is rendered/queried | On the rule's evaluation schedule |
| Pending period | No pending alert mechanism | Can require sustained condition |
| No Data/Error | Reflects how panel renders query | Requires explicit No Data/Error handling policy |
| Colors | Green/yellow/red, threshold lines or bands | Has alert state, does not rely on panel color |
| Sends notifications | **Never sends automatically** | Can send via policies/contact points |
| Affected by dashboard time range | Yes, via query and reducer | Uses time range/window configured in rule |
| Permissions | Dashboard/folder view/edit permissions | Rule/folder, policy, contact point management permissions |
| Versioning target | Dashboard JSON/provisioning | Rule definitions/provisioning/management |
| Data source | Data queried by panel | Data queryable by alert evaluator |
| Editing panel threshold | Changes visual look | **Does not modify rule condition** |
| Editing alert rule | Changes alerting evaluation | **Does not change panel color thresholds** |

Note: Some UIs allow **creating an alert rule from a panel** or linking rules and dashboards. That is a **creation/linking convenience**, not a guarantee the two configurations stay synchronized if you edit one later.

## 6. Real-World Scenario: Red Panel, No Firing Alert

Suppose a Stat panel uses **Last** on p95 and turns red at **0.8 s and above**. An alert rule evaluates **p95 > 0.8 s**, **once per minute**, with a **5-minute** pending period. A hypothetical incident unfolds:

| Time | Checkout p95 | Stat color (threshold from 0.8) | Hypothetical rule state |
|---|---:|---|---|
| 10:00 | 0.25 s | Green | Normal |
| 10:01 | 0.85 s | Red | Pending starts if condition is true at evaluation |
| 10:03 | 1.05 s | Red | Pending, under 5 minutes |
| 10:06 | 0.98 s | Red | May turn Firing if continuously true from ~10:01 and schedule aligns |
| 10:07 | 0.20 s | Green | May turn Normal or Recovering depending on keep-firing/rule |
| 10:08 | 0.18 s | Green | Normal if recovered; notification grouping may still linger |

**Timestamps in the table illustrate the principle only.** Actual Firing time depends on evaluation alignment, pending duration, query duration, and No Data/Error state transitions. Color threshold **0.8** and condition **> 0.8** also differ at exact value **0.8**: the panel can turn red at 0.8 while the "strictly greater than" rule has not triggered.

### 6.1. Red for 30 Seconds Without Sending an Alert

If p95 exceeds 0.8 s for only **30 seconds**, someone watching the dashboard at that exact moment may see red, yet a 1-minute evaluation interval may miss the spike entirely, or the condition fails to persist for the **5-minute pending period**.

Never assume a rule is broken just because "I saw red and got no message". Compare **expression**, **unit**, **window**, **evaluation interval**, and **pending period**.

### 6.2. Firing While the Panel Is Green

Examples:

- The panel shows **Last** of p95 aggregated across **all regions**, while the rule evaluates per **region=apac**.
- The panel uses **Last 24 hours** with **Mean**; the rule checks **Last** of the latest 5 minutes.
- The panel sets red threshold at **0.8 s**, while the rule checks **> 0.5 s**.
- The rule uses **keep firing for**; the condition cleared, yet the alert instance stays in Recovering.
- The panel query hit **No data** or shows a default color; the rule has a separate No Data policy.

The solution is verifying the **exact entity and calculation** rather than comparing colors alone.

## 7. Measurement Window, Evaluation Interval, and Pending Are Three Separate Axes

Example rule using:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m])
  )
)
~~~

And configuration:

~~~text
Metric window:       5 minutes in rate(...[5m])
Evaluation interval: 1 minute
Pending period:      5 minutes
Alert condition:     p95 > 0.8 seconds
~~~

Four distinct parameters:

1. **Range window [5m]**: each p95 calculation uses bucket growth rates over the trailing 5 minutes.
2. **Evaluation interval 1 minute**: evaluates the rule on schedule every minute.
3. **Pending period 5 minutes**: condition must remain true across the configured duration before Firing.
4. **Threshold 0.8 seconds**: comparison cutoff.

When the condition uses sliding **[5m]** windows, a brief latency spike can affect multiple subsequent evaluations. Thus "Firing after 5 minutes" **does not** mean the system was slow for every single second of those 5 minutes; it describes how **condition evaluations** stayed true.

### 7.1. Rate and Histograms Must Be Calculated Properly

For classic histograms:

- Compute **rate** on each bucket counter before aggregating.
- Preserve the **le** label when calling **histogram_quantile**.
- When breaking down by service/region, keep required labels alongside **le** in aggregations.
- Never average per-instance p95s to form a service-wide p95.

If your source uses **native histograms** or another metric type, pick expressions suited to actual data rather than blindly copying classic histogram formulas.

### 7.2. Backend Queries May Look Similar While Timing Differs

A panel using **$__rate_interval** dynamically resizes its rate window based on resolution and time range; an alert rule may use a fixed **[5m]**. Even if both share the title "Checkout p95", they can return different numbers.

To compare, inspect:

- Interpolated PromQL from the panel.
- Actual query and expressions in the alert rule.
- Time range, query step, evaluation timestamp, and window.
- Data source, tenant, labels, and filters.
- Reduction method (Last, Mean, Max) before condition or display.

## 8. Designing an Illustrative Alert Rule

### 8.1. Preparing Data and Permissions

You need:

- Grafana connected to **Prometheus** or a source with suitable metrics.
- A data source allowing the rule evaluator to query; some queries/plugins work only in panel display or require special setup for alerting.
- An account with permissions to create/edit alert rules in the assigned folder. Dashboard edit rights **do not automatically grant** alert management rights.
- A lab environment or approved test rule; **never send test notifications to production on-call without authorization**.

Even without alert permissions, you can complete the **visual thresholds** portion and design the rule configuration on paper.

### 8.2. Creating the Panel and Visual Thresholds

1. Open your lab dashboard and click **Add visualization**.
2. Select Prometheus and run the p95 query from section 7 using metrics/labels supported in your environment.
3. Choose **Time series** to view the trend. Optionally add a **Stat** using Last for current status.
4. Under **Field / Standard options**, select the unit matching seconds or real duration.
5. Under **Thresholds**, pick **Absolute** mode; set green base, **0.3** yellow, **0.8** red.
6. On Time series, enable **threshold lines/regions** if supported by the UI; do not expect identical coloring mechanics to Stat.
7. Click **Apply → Save dashboard**, then reopen to confirm colors and thresholds persisted.

**Note:** These steps create a **visualization**, not an alert rule.

### 8.3. Creating a Scheduled p95 Alert Rule

In Grafana with alert rule management, navigate to **Alerting → Alert rules → New alert rule** (or equivalent flow).

1. Give a contextual name, e.g., **checkout-prod-p95-latency-high**.
2. Pick a folder/evaluation group with permissions and an appropriate schedule.
3. **Query A:** query Prometheus for p95 over a **[5m]** window. Confirm the query is supported by the alert evaluator.
4. If the query returns a multi-point time series, add a **Reduce → Last** expression or equivalent condition to get one value per evaluation. Call the expression **B**.
5. Add a **Threshold → Is above 0.8** expression/condition on the reduced value (or equivalent). Never enter 800 when the query returns seconds.
6. Set **evaluation interval = 1m** and **pending period = 5m** for the example. Configure keep-firing/recovery only if anti-flapping is genuinely required.
7. Deliberately configure **No Data** and **Error** handling per system policy.
8. Add labels such as **service=checkout**, **env=prod**, **severity=warning**, and annotations explaining purpose, query, and dashboard/runbook links.
9. Save the rule and run **Preview / Test rule** if available in your version to verify query output and state.
10. Route notifications only to an **approved test contact point**, or stop after rule configuration if the lab forbids sending notifications.

**Important:** Exact **A/B/Threshold** inputs, preview UI, and pending selectors vary across Grafana versions. What matters is verifying **query → comparable condition → evaluation schedule → state → routing path**, rather than memorizing button names.

### 8.4. Inspecting Rule and Notification Separately

After saving:

- Confirm the rule is **not paused** and belongs to an active evaluation group.
- Check **rule details / state history** (if supported) to verify evaluation results.
- Confirm a notification policy matches the alert instance labels.
- Check contact point, permissions, mute schedules, and send a test notification if authorized.
- Never conclude "the rule isn't running" solely because no email arrived: the alert might be Pending, unrouted, silenced/muted, grouped, or failing delivery.

## 9. Example `up` Alert: Zero Threshold and Missing Data

Another easy-to-observe learning example is Prometheus's **up** metric generated on target scrapes:

~~~promql
up{job="checkout"}
~~~

Normally **1** = scrape succeeded, **0** = scrape failed for a monitored target. On a Stat panel using **Last**, you can set:

| Result | Suggested visual color | Semantics |
|---|---|---|
| **up=1** | Green | Latest scrape succeeded |
| **up=0** | Red | Latest scrape failed |
| **No data** | Surfaced distinctly, never equated to 0 | Target may be missing, wrong label, or data lost |

For instance, set a red base threshold and step **1** green for the `up` field in **Absolute** mode. If the query returns multiple series by **instance**, Stat can show multiple values; set legends using the instance label.

### 9.1. Per-Target Alert Condition

Illustrative rule setup:

~~~text
Query A: up{job="checkout"}
Reduce B: Last
Condition C: B is below 1
Evaluation interval: 1 minute
Pending period: 2 minutes
~~~

If the query returns multiple instances and the rule preserves per-series labels, each target can produce **an independent alert instance**. Do not aggregate all targets before checking if the goal is identifying which specific target is down.

**Important point:** When a target disappears from service discovery, **`up` may stop returning a series** instead of switching from 1 to 0. If a rule checks only **up < 1**, you must configure No Data handling and track expected target inventory independently. Never blindly coerce No Data to 0, as that can cause false alarms or mask monitoring faults.

### 9.2. Alerting on Missing Data Is a Separate Need

If the team needs an alert when **zero matching `up` samples exist over 5 minutes**, consider:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

This fires when the **entire selector has zero series with samples** in the window; it **does not** automatically catch one missing instance while another instance still reports data. Monitoring **completeness of all expected targets** requires an inventory of expected targets or queries against stable identifying labels.

## 10. Error Ratio Example: 0–1 or 0–100 Scale?

Suppose counter **http_requests_total** has labels **env**, **service**, **status**. Checkout HTTP 5xx ratio:

~~~promql
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

The result is a **0–1** number when the denominator has non-zero data. For example, **0.05** means **5%**.

| Goal | If query returns 0–1 | If query returns 0–100 |
|---|---|---|
| Value for 5% | 0.05 | 5 |
| Panel red threshold from 5% | 0.05 | 5 |
| Alert condition > 5% | > 0.05 | > 5 |
| Matching Grafana Unit | Percent (0.0–1.0) | Percent (0–100) |

**Dangerous bug:** Panel uses **Percent (0.0–1.0)** displaying 7% from raw **0.07**, yet the alert rule condition is **> 5**. That rule will never Fire on normal 0–1 raw values even while the panel glows red.

### 10.1. Do Not Check Ratios Alone

A service handling 1 request in 5 minutes with 1 failure has a **100%** error ratio, yet tiny scale. A service with 10,000 failed requests out of 1 million has a **1%** error ratio, yet massive impact.

When designing alerts, consider:

- Both **error ratio** and **traffic/denominator** in the same scope and window.
- User impact, SLOs, and error budgets.
- Whether the rule needs a **minimum traffic** gate, burn rate, or low-traffic policy.
- Intentional handling of **No Data** or division by zero; never replace with 0% and declare "no errors".

### 10.2. Never Average Ratios with Unequal Weights

With two regions handling different request volumes, system-wide error ratio must be **total errors / total requests** in the same scope. Never take the **Mean** of regional error ratios as an overall ratio without proper weighting.

Similarly, never average per-instance p95s into a service-wide p95. The more complex the alert logic, the more vital it is to agree on metric definitions before picking thresholds.

## 11. Pending, Recovering, and Anti-Flapping

### 11.1. What Does Pending Period Solve?

Suppose rule **p95 > 0.8 s**, evaluated every minute:

| Progression | With 0m pending | With 5m pending |
|---|---|---|
| Single evaluation > 0.8 s | Can turn Firing immediately | Stays Pending; insufficient duration |
| Multiple consecutive breaches | Turns Firing early | Turns Firing after holding long enough |
| Condition oscillates around cutoff | Likely flapping | Pending resets whenever condition clears |
| Backend No Data while Pending | Depends on No Data policy | Cannot assume Pending continues counting |

Pending prevents noise when you only want alerts for sustained conditions, yet **it delays alerting**. For a severe 30-second outage, a 5-minute pending period may stop the rule from ever Firing; size it to actual impact rather than copying one value everywhere.

### 11.2. Keep Firing For and Recovery

In versions/configs supporting **keep firing for**, an alert instance can stay **Recovering** after the condition returns to normal before returning to Normal. This prevents rapid Firing/Normal oscillation near a threshold.

**Keep firing for does not keep the panel red.** The panel may already be green on fresh data while the rule holds state to confirm stability. Additionally, **recovery threshold** (where available) is a separate feature allowing a different exit cutoff than entry cutoff to reduce flapping.

### 11.3. Never Treat One Breached Sample as the Full Incident Timeline

Record:

- Length of the **range window** in the metric query.
- **Evaluation interval**.
- **Pending period** and keep-firing/recovery if used.
- **No Data/Error** policy.
- Lag from ingestion or sampling.

Otherwise, postmortem readers may mistakenly think "errors started at 10:06" merely because the rule entered Firing then; the condition may have degraded earlier, and each evaluation itself looks back over a trailing window.

## 12. No Data and Error: Never Color Green to Mask Missing Data

### 12.1. Two Types of Monitoring Anomalies

- **No Data:** Query returns no data matching evaluation criteria or an empty result. Causes include missing metrics, label changes, lost scrapes, expired retention, zero traffic…
- **Error / execution failure:** Rule failed to evaluate due to query errors, timeouts, unavailable datasource, or processing bugs.

Depending on Grafana Alerting version/configuration, you can tune how No Data/Error states behave or generate dedicated alert instances. Check how your lab's specific rules handle them; never assume every No Data is **Normal** or every Error is **Firing**.

### 12.2. Panel Thresholds Do Not Solve Missing Data

When a panel shows **No data**, green/red thresholds cannot turn "unobservable" into "proven healthy". Using **value mappings** to render a distinct labeled badge helps viewers recognize the state, **without turning it into an automated check**.

Especially for availability or error-rate alerts:

1. Monitor **scrape/collector/data source** health separately.
2. Understand when a query genuinely returns **0** vs. no series.
3. For Loki log rates, **zero ERROR logs** could be normal—or a broken log pipeline.
4. When tracing uses sampling, **finding no traces** does not prove no requests happened.
5. Define rule No Data/Error policies around system protection goals and false-alarm risks.

### 12.3. Never "Fix" No Data with Arbitrary Zero-Filling

A panel transformation **Fill missing with 0** can turn a Stat green when error ratio has no data; that merely alters panel rendering without proving service health. Likewise, a careless **or vector(0)** in an alert rule can hide lost scrapes. If defaults are needed, clearly separate **absent because zero events occurred** from **lost observability**.

## 13. From Firing to Notification: A Separate Path

~~~mermaid
flowchart LR
    A["Alert instance Firing"] --> B["Notification policy<br/>match labels, group, timing"]
    B --> C{"Active silence/mute<br/>or other policy?"}
    C -- "Suppressed" --> D["Not sent per policy<br/>even though state remains"]
    C -- "Allowed to send" --> E["Contact point"]
    E --> F["Email / chat / webhook..."]
    F --> G["On-call receives and responds"]
~~~

**Notification policies** typically decide which alert instances route to which contact points, and whether they are grouped, repeated, or delayed. **Contact points** define destination and transport. **Silences** and **mute timings** suppress notifications during specified windows/conditions.

Never equate a **red line** on a dashboard with a notification. Even a **Firing rule** does not guarantee on-call received a message, because routing policies and delivery health still apply.

### 13.1. Troubleshooting "No Alert Notification Received"

Logical check order:

1. Is the rule created and **enabled**?
2. What do the query and condition actually return at evaluation times?
3. Is the alert instance **Normal**, **Pending**, **Firing**, **Recovering**, **No Data**, or **Error**?
4. Does a notification policy match the instance labels and severity?
5. Are any silences, mute timings, grouping waits, or pause policies active?
6. Is the contact point valid, authorized, and passing a test send (when permitted)?
7. Are there delivery failures or network/permission issues at the receiving system?

Never rush to lower threshold sensitivity just to "force an email" before checking the routing pipeline.

### 13.2. High-Dimension Alert Instances and Notification Floods

Example:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    env="prod",
    status=~"5.."
  }[5m])
)
~~~

This can produce multiple series by **service** and **region**; if the rule retains those labels, a single query can spawn **many independent alert instances**, depending on condition and evaluation.

Benefit: pinpoints which region is failing. Risk: hundreds of regions/instances can cause alert storms. Pick **stable labels**, avoid high cardinality like request IDs, group notifications sensibly, and add dimensions only when on-call can take distinct action per dimension.

## 14. Linking Panels, Alerts, Logs, and Traces

An observability system can share **service=checkout, env=prod, region=apac** context across:

- **Time series** panels of p95/error ratio.
- Alert rules carrying service, environment, and region labels where appropriate.
- Dashboard links or runbook URLs in annotations.
- Explore Loki for error logs around the condition spike.
- Tempo trace views via exemplar or log trace IDs when linked.

When an alert Fires, on-call should see **why the condition evaluated true**, **when it began**, and **open a dashboard covering the metric window**. If an alert query uses **rate(...[5m])**, the value at 10:05 reflects errors from the preceding minutes; data links should not open a 1-second slice at 10:05 alone.

**Never embed secrets** such as tokens, cookies, or credentials inside labels/annotations, dashboard URLs, or notification templates.

### 14.1. Dashboards and Alert Rules May Be Provisioned Separately

Dashboard JSON/file provisioning and alert rule provisioning/APIs have separate lifecycles. Updating a color threshold in a provisioned dashboard **does not automatically sync** condition values in separately managed alert rules.

When using GitOps/provisioning, maintain a **shared source document for thresholds/SLIs/SLOs**, verify consistency via review or tests, and declare a clear **source of truth** for alert conditions. Never change a production rule solely to match a dashboard color without service-owner approval.

## 15. Hands-On: Same Metric, Two Separate Configurations

This exercise has two parts: **panel thresholds** can be done by anyone with dashboard edit access; **alert rules** only when authorized to create test rules.

### 15.1. Part A — Configure Panel Colors

1. Open Grafana and select or create a lab dashboard.
2. Pick the provided Prometheus source.
3. Use a query with data. Without latency histograms, practice basic workflow with **up**:

~~~promql
up
~~~

4. Choose **Stat**. If multiple series return, filter to a specific target using existing labels or display multiple Stats per instance with clear legends.
5. Choose **Last not null** if wanting the latest available value; note this can skip missing recent timestamps.
6. Set **Absolute** thresholds: red base, step **1** green (for `up`).
7. Observe: when 1, Stat is green; when 0, Stat is red (if real 0 data exists); on No Data, observe distinct state.
8. Click **Apply → Save dashboard → reopen** to verify settings persisted.

**Goal:** Prove changing colors does not create an alert rule or notification.

### 15.2. Part B — Design the Corresponding Rule on Paper or in Lab

Write the planned configuration:

~~~text
Rule name: checkout-target-scrape-failed
Query A: up{job="checkout"}        (substitute real lab label)
Reduce B: Last
Condition: B < 1
Evaluation interval: 1 minute
Pending period: 2 minutes
No Data/Error: state chosen policy explicitly
Labels: service=checkout, env=lab, severity=warning
Notification: use authorized test contact point only
~~~

If permitted to create rules in the lab, go to **Alerting → Alert rules** and configure per section 8. Otherwise, complete the written spec and discussion without altering production alerting.

### 15.3. Part C — Compare Results

Record in a table:

| Check | Panel threshold | Alert rule |
|---|---|---|
| Where configured | Field options/Thresholds | Alerting/Alert rules |
| Input value | Reduced Stat value | Evaluator query/expression |
| Red mark / condition | red base, 1 green | B < 1 |
| Runs when nobody views dashboard? | No rendering needed? No, runs on render | Yes, while rule is enabled and evaluator runs |
| Has pending? | No | Yes, 2 minutes |
| Has dedicated No Data/Error state? | Depends on panel empty rendering | Handled per rule policy |
| Sends notifications? | No | Only via policies/contact points when Firing and routed |
| Changes the other when edited? | Never auto-syncs | Never auto-syncs |

### 15.4. Part D — Safe Verification

If the lab permits test alert rules:

1. Use **Preview/Test** to verify the condition without triggering unauthorized notifications.
2. Inspect **alert rule state** on the latest evaluation.
3. Only with administrator permission, use a **test** contact point to verify notification delivery.
4. Restore lab config or disable/delete the test rule per team procedure.
5. Never stop scrapes or inject real production errors just to make a rule Fire.

## 16. Troubleshooting Checklist When Colors and Alerts Disagree

| Symptom | Possible cause | Check/fix |
|---|---|---|
| Panel red, no alert | Visual threshold only; no rule created | Check Alerting → Alert rules |
| Panel red, rule Normal | Different query, unit, threshold, or time range | Compare raw values and condition |
| Panel red, rule Pending | Pending period not elapsed yet | Check evaluation schedule and condition hold time |
| Panel red at 0.8 s, rule uses >0.8 | **>=** vs. **>** boundary difference | Align comparison operator |
| Panel shows 7%, rule condition >5 does not Fire | Query returns 0.07; 0–1 mixed up with 0–100 | Align unit and scale |
| Panel green, rule Firing | Rule uses different labels or keep firing | Inspect series/labels, condition, and rule state |
| Panel green on No Data | Last not null/value mapping or missing data | Check No Data and data-health metrics |
| Rule Firing, no message arrives | Notification route, silence/mute, contact point, grouping, or delivery error | Inspect policies, logs/history |
| Cannot create rule from panel | Missing permissions or query/datasource unsupported for alerting | Check folder RBAC and evaluator support |
| One rule spawns too many instances | Grouping labels too fine / high cardinality | Drop unneeded dimensions; tune notification grouping |
| p95 alert disagrees with panel color | Different window/aggregation/query | Compare histogram query and reducer |
| Alert stopped Firing, dashboard still red | Time range/Mean/Max still reflects past outage | Check reducer and panel time frame |
| Editing dashboard threshold leaves rule unchanged | Two independent configurations | Update/test both per governance process |
| No ERROR logs visible while alert still Fires | Alert may be metric-based; log query mismatch or ingest lag | Check Loki labels, log level, trace ID, and timestamps |
| Rule hits Error/No Data without expected notification | Wrong No Data/Error policy | Check rule settings, raw data, and notification policies |

## 17. Operational Scenario: 5xx Spikes After Deployment

Suppose checkout deploys a new version at **14:05**. The error ratio panel turns red at **14:06**, the alert instance Fires at **14:11**, and on-call receives the notification at **14:12**. Verifiable explanation:

1. **14:06:** Panel threshold sees a breached value; exact UI timing depends on refresh and reducer.
2. **14:06–14:11:** Rule was likely **Pending** while condition stayed true across a 5-minute pending window; inspect real state history to confirm.
3. **14:11:** Rule transitioned to Firing on its evaluation schedule; this is a **state timestamp**, not necessarily when errors first started.
4. **14:12:** Notification was sent/received after routing/grouping delays and receiver latency; inspect notification history to verify.

During investigation, on-call checks **traffic, HTTP 5xx requests/s, error ratio**, then opens **Loki logs** just before 14:06 and **Tempo traces** via matching trace IDs. Two curves rising together does not prove deployment was the root cause; correlate version, dependencies, and affected requests.

A strong postmortem separates four timestamps: **bad signal onset**, **panel shows anomaly**, **rule transitions to Firing**, **notification reaches on-call**. This accurately evaluates detection capability without confusing dashboard issues with alerting issues.

## 18. Self-Check Questions

**Q1.** You set a red threshold at 90% on a Gauge panel. Does Grafana automatically send notifications when the Gauge turns red?

**Q2.** An alert rule runs every 1 minute with condition p95 > 800 ms and 5-minute pending. A viewer sees Stat red for 1 minute then green. Has the rule definitely Fired?

**Q3.** PromQL returns error ratio 0.08. Panel unit is Percent (0.0–1.0) showing 8%. Is rule condition **> 5** right for alerting above 5%?

**Q4.** Rule is Firing, yet no email arrived. What three groups of causes should be checked?

**Q5.** A target leaves service discovery; `up{job="checkout"}` no longer returns a series for it. Can rule **up < 1** reliably catch the missing target?

**Q6.** Why can the p95 panel turn green while the p95 rule remains Firing under keep-firing?

**Q7.** When editing a color threshold on a provisioned dashboard, does a separately provisioned alert rule condition update automatically?

**Q8.** Is red coloring based on **Max** over 24 hours equivalent to a rule checking **Last** over the past 5 minutes?

### Suggested Answers

1. **No.** Visual thresholds are visualization settings only; automated alerting requires a rule and notification pipeline.
2. **Not necessarily.** A 5-minute pending period may prevent Firing; inspect evaluations and No Data/Error policies.
3. **Wrong.** For a raw 0–1 ratio, the right condition is **> 0.05**, not > 5.
4. Check **rule state and evaluation history**, **notification policies/silences/mutes/grouping**, and **contact point/delivery errors**.
5. **No.** Targets missing from discovery stop returning series; add No Data handling and an expected-target inventory check.
6. The rule may be **Recovering**, holding state until stability; or both places use different queries/labels/windows.
7. **No.** Both configurations have independent lifecycles and must be kept consistent via management processes.
8. **No.** Two reducers and two time frames answer different questions; align definitions before comparing.

## 19. Dashboard and Alerting Handoff Checklist

- [ ] I distinguish **visual thresholds**, **alert conditions**, **alert states**, and **notifications**.
- [ ] I document metric, labels, time window, and unit before picking colors/thresholds.
- [ ] I do not confuse **0–1 percent** with **0–100 percent**, or **seconds** with **milliseconds**.
- [ ] I verify panel **Last/Mean/Max** matches its title accurately.
- [ ] I check actual alert queries, expressions, and **> / >= / <** operators.
- [ ] I design **evaluation interval**, **pending period**, and recovery/keep-firing around operational goals.
- [ ] I distinguish **No Data** and **Error** from a measured zero.
- [ ] I do not treat red as a notification, nor Firing as proof a message arrived.
- [ ] I verify **labels**, **notification policies**, **contact points**, and mutes/silences where authorized.
- [ ] I include dashboard/runbook links and a plan to inspect logs/traces when alerts fire.
- [ ] I avoid unnecessary cardinality and alert storms.
- [ ] I test safely in lab without firing unauthorized production alerts.
- [ ] I manage panel thresholds and rule conditions as **two separate configs** requiring separate review.
- [ ] I saved the dashboard and rule per permissions, reopened them, and verified live state.

## 20. Takeaways

**Panel threshold colors** help humans **read displayed values**. **Alert rules** define **scheduled conditions**, complete with pending/recovery, No Data/Error handling, alert instances, and notification routing. Red can appear **before** a rule Fires, **without any rule**, or **in disagreement** with rule state whenever queries, labels, windows, or reducers differ.

When building observability in Grafana, first write clear **backend metrics and calculations**, then design **two separate layers**: presentation for dashboards and automated alerting for on-call. Only after verifying **queries**, **thresholds/units**, **evaluation schedules**, **states**, and **notification paths** can you trust the system both to surface issues visually and to page on time.
