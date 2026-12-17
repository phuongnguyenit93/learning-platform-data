# Using Alert List to Display Relevant Alert Status

## 1. Goal: Placing Alert Status Next to Decision-Making Data

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources. Learners use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents. Within the **Annotations and Alerts** chapter, this lesson solves a specific on-call task: **using the Alert list visualization to see alerts relevant to the dashboard being viewed without hunting through the entire alert rules catalog**.

A checkout dashboard might show **5xx rate = 6%**, **p95 latency = 930 ms**, and **steady RPS**. Placing an Alert list alongside those charts showing **Checkout 5xx high — Firing (prod/ap)** and **Checkout p95 high — Pending (prod/ap)** tells on-call:
- Which rule breached its condition and is actively alerting.
- Which rule recently breached its condition but has not completed its **pending period**.
- Which **services/regions/environments** the rules monitor.
- Which rule or dashboard to open to inspect expressions, evaluation schedule, and evidence.
- Whether a **No Data/Error** condition needs telemetry-quality investigation rather than reading as healthy.

**Alert list does not detect problems on its own**: it displays states from configured alerting rules/alert instances accessible to the panel. Without matching rules, the panel can stay empty even while the service is failing.

After this lesson, you will be able to:
1. Explain how **alert rule**, **alert instance**, **rule evaluation**, **notification**, **annotation**, and **Alert list panel** differ.
2. Add an Alert list to a dashboard, configuring **rule/instance scope** and **states to display** per version capabilities.
3. Read **Normal, Pending, Firing/Alerting, Recovering** states and **No Data/Error** situations without misinterpreting them.
4. Filter alerts by **folder, dashboard association, alert labels**, or equivalent options so production, staging, and unrelated services do not mix.
5. Design placement, sorting, row limits, refresh, and links so on-call quickly spots critical alerts.
6. Use **Prometheus metrics, Loki logs, Tempo traces, and Explore** to verify alert signals; understand why panel display and notifications can differ.
7. Practice handling **Firing, Pending, Normal, missing data, silenced rules, and empty lists**.

> **Version and permission note:** Alert list visualization option names, displayed states, whether Grafana-managed or data-source-managed rules appear, **Current/Recent** modes, folder/label filters, detail links, and RBAC permissions can vary. This lesson covers common behaviors and meanings, yet **do not assume a UI option exists** if your running Grafana version does not provide it.

## 2. What Is Alert List, and What Is It Not?

**Alert list** is a **visualization panel** placed on a dashboard to display **a list of alerts/alert instances and their states** according to supported scope, filters, and view mode.

| Component | Function | Example | Do Not Confuse With |
| --- | --- | --- | --- |
| **Alert rule** | Defines query, expression, condition, and evaluation schedule | `checkout_5xx_high` | A confirmed incident |
| **Alert instance** | A stateful entity produced by a rule, typically per label set | `checkout_5xx_high{region="ap"}` | A separate rule solely due to another region |
| **Alert list panel** | Displays alerts/instances matching filters | Row `Firing · checkout · ap` | The rule evaluation engine |
| **Grafana Alerting** | Manages rules, evaluation, labels, policies, and state | Rule group, contact point | Just a chart |
| **Notification** | Message sent per routing/grouping/timing | Email, webhook, on-call integration | Every Alert list row always emitting a message |
| **Annotation** | Marks an event point/interval on a time series | Deploy at 14:00 | An alert currently Firing |
| **Explore** | Interactively inspects queries and related data | PromQL 5xx, LogQL timeout, Tempo trace | Replacing continuous rule evaluation |

**Key distinction:** one rule can produce **multiple alert instances** across services/regions. An Alert list can show one or many instances and may cap row count. **Row count in the list does not equal rule count, notification count, incident count, or failed request count.**

### 2.1. Data Flow from Query to List

```mermaid
flowchart TD
    A["Prometheus/Loki/data source: observability data"] --> B["Alert rule queries and expressions"]
    B --> C["Evaluation group/schedule"]
    C --> D["Alert instances by labels and state"]
    D --> E["Grafana Alerting API/state backend"]
    E --> F["Alert list visualization with filters"]
    D --> G["Notification policies and contact points"]
    F --> H["On-call reviews list and opens rule"]
    H --> I["Dashboard metrics, Explore Loki, Tempo"]
    G --> J["Notifications per routing/timing"]
```

The **Alert list** and **notification** paths both consume alert state yet serve different tasks. Changing Alert list sort order **does not** change notification policies; increasing dashboard auto-refresh **does not** speed up rule evaluation.

## 3. When Is Alert List Genuinely Useful on a Dashboard?

An Alert list panel helps when viewers need to answer:

1. **Which alerts currently relate to the service I am viewing?**
2. **Which rules are already Firing vs. still Pending/Recovering?**
3. **Which region, cluster, instance, or route is impacted?**
4. **Is an anomalous metric already covered by a monitoring rule?**
5. **Is there a No Data/Error situation needing investigation instead of trusting 0 or green?**
6. **Can I open the rule page, related panel, and runbook directly from the list?**

Do not use Alert list as:
- **A 5xx error-rate table**: PromQL/metrics are needed to quantify impact.
- **Sole source of truth for service health**: rules may be missing or misconfigured.
- **A full historical event log**: current mode is typically a snapshot; history/notification logs require proper tools.
- **A way to create or disable alert rules**: it is a display panel, not an administrative editor for all changes.
- **An incident management system**: a Firing alert is an investigation cue; severity assessment, ownership, and closure belong to operational processes.

## 4. Alert Instance Lifecycle: Reading States Conditionally

States may be labeled **Normal**, **Pending**, **Alerting/Firing**, or **Recovering** depending on version or UI. **No Data** and **Error** may also appear as execution-quality states, special alert instances, or handled via separate policies. Do not assume identical enum terminology across all versions.

| State / State Group | Typical Meaning | What On-Call Should Check |
| --- | --- | --- |
| **Normal/OK** | Alert condition did not hold at the relevant evaluation | Is data fresh? Are rule scope and denominator valid? |
| **Pending** | Condition matched, but `for`/pending period not yet satisfied to fire | Breach severity, duration, whether still climbing? |
| **Firing/Alerting** | Alert instance satisfied firing criteria per rule | Severity, real impact, runbook, metrics, and start time |
| **Recovering** if present | Condition cleared, yet rule remains within keep-firing or transition window | Keep firing for duration, is telemetry truly stable? |
| **No Data** | Query returned no data per No Data handling policy | Selector, scrape, service existence, time range, pipeline |
| **Error** | Rule evaluation/query failed | Data source, timeout, syntax, permissions, backend health |
| **Resolved** in history/notifications | Alert transitioned out of firing per rule logic | Rule resolution timestamp differs from full system recovery |

### 4.1. Normal Does Not Prove the Service Is Healthy

For example, a rule monitoring `5xx rate > 5%` can show **Normal** because:
- Error rate is genuinely below 5%.
- Traffic is 0, yielding no valid ratio.
- 5xx numerator lacks series, so the query returns no data.
- The rule is excluded from Alert list by filters or permissions.
- The rule is paused/not evaluating as the viewer assumes.

Only when the rule is active, data is valid, the denominator is positive, and scope/conditions are sound does **Normal** support a healthy assessment.

### 4.2. Pending Does Not Mean "No Problem Yet"

A rule with `5xx rate > 5%` and a 5-minute pending period stays **Pending** during the first minutes of an outage even though users are already failing. Filtering a list to Firing only while hiding Pending can fool on-call into thinking nothing has started. Whether to show Pending depends on **on-call workflow and acceptable noise**.

## 5. No Data and Error Are Data-Quality States, Not Zero

A Prometheus query missing series **does not mean** the metric equals 0. When rule evaluation gets no data or errors, Grafana can apply dedicated **No Data/Error handling** policies or emit corresponding state/alert instances per version and setup.

Examples:

| Situation | Actual Meaning | What Not to Conclude |
| --- | --- | --- |
| `rate(requests_total[5m]) = 0` with fresh samples | Observed request rate is 0 | Service is healthy or down by itself |
| Query returns no checkout series | Missing metric, wrong selector, or lost telemetry | Confirmed 0 requests/second |
| `up{job="checkout"}=0` scraped | Observed target scrape failed | 0 application errors |
| Prometheus data source times out | Evaluation Error | Rule Normal or 5xx is 0 |
| Loki received no logs for 5 minutes | Could be zero logs or pipeline lag | Zero HTTP errors |
| No Tempo traces | Could be sampling/retention/search lag | Zero slow requests |

**Safe Alert list design** must let operators spot **meaningful missing-data conditions**, or pair with a dedicated telemetry-health panel/alert. Filtering exclusively for Firing and excluding No Data/Error turns an empty list into a false sense of security.

## 6. Alert Rule vs. Alert Instance: Why One Rule Produces Many Rows

Suppose rule **Checkout 5xx high** computes error rate by `service` and `region`. In one evaluation it sees three series:

| Rule | Label `service` | Label `region` | Query Result | Instance State |
| --- | --- | --- | ---: | --- |
| `checkout_5xx_high` | checkout | ap | 6.0% | Firing |
| `checkout_5xx_high` | checkout | eu | 0.7% | Normal |
| `checkout_5xx_high` | checkout | us | 5.5% | Pending |

These can be **three instances of the same rule**, not three separate rules. An Alert list filtered to Firing only shows **ap** while hiding **us** in Pending. Another state filter or row cap can likewise give an incomplete picture.

### 6.1. Labels Are Key to Filtering and Identity

Labels generally come from two sources:
- Static labels set on the **rule**, e.g., `team=payments`, `severity=page`, `environment=prod`.
- Labels from the **query result/series**, e.g., `service=checkout`, `region=ap`, if preserved through evaluation/expressions and used as dimensions.

Exact labels depend on rule design, query, expressions, and engine. Never assume an alert instance carries every Prometheus label if the rule's aggregation dropped labels.

**Avoid high-cardinality labels** like request IDs, raw URLs with user parameters, or trace IDs on alert instances. One rule can explode into excessive instances, flooding Alert list and notifications. Keep identity labels stable; place dynamic details in dashboards/traces via appropriate links.

## 7. Scope of "Relevant" Must Be Defined Before Configuring the List

The word **relevant** in the lesson title needs concrete criteria:

- **Same service:** checkout dashboard shows checkout alerts and dependencies affecting checkout.
- **Same environment:** production never mixes with staging.
- **Same region/cluster:** if the dashboard narrows to `ap`, should `eu` alerts be excluded?
- **Same team:** payments on-call cares about payments-owned rules and critical infrastructure dependencies.
- **Same purpose:** overview pages may need Firing/Pending/No Data, while detail views include Normal/Recovering and recent changes.

| Dashboard | Suitable Alert Filter | What Must Be Documented |
| --- | --- | --- |
| `Checkout overview` | Service checkout + prod, SLI and telemetry rules | Are DB/pool dependency alerts included? |
| `Payments on-call` | Team payments + prod, actionable severities | Restricted by rule folder? |
| `Region ap incident` | Env prod + region ap + select global dependency rules | Global rules lacking `region` label need separate handling |
| `All services status` | Broad rule set with deliberate sort and limit | A Top N list is not exhaustive |
| `Checkout history review` | Recent states and appropriate time range if supported | Recent events ≠ full incident history |

**Do not rely merely on the dashboard title** expecting Grafana to guess which alerts are "relevant." Define scope via supported config, or structure labels/folders/rules so the list filters reliably.

## 8. Folder and Dashboard Association: Different Concepts from Service Labels

Depending on version, Alert list may filter by **folder**, alerts associated with the **current dashboard**, a rule list, or **alert instance labels**. Their meanings differ.

| Filter Method | Helps Answer | Risk |
| --- | --- | --- |
| **Folder** holding alert rules | Which rules belong to an admin domain? | Related rules may live in another folder |
| **Alerts linked to current dashboard** (if supported) | Which rules are dashboard-associated? | Unlinked rules may be missed even if relevant |
| **Label `service=checkout`** | Which instances identify as checkout? | Missing/mismatched label names drop alerts |
| **Label `team=payments`** | Alerts owned by which team? | Excludes shared DB/dependency rules owned by another team |
| **State filter** | Firing only, Pending, or other states? | May hide No Data/Error or recently Resolved alerts |
| **Limit/Sort** | Which alerts appear first? | A tight cap can hide critical alerts |

**Note:** associating an alert rule with a dashboard/panel may require explicit config in the rule or metadata; simply placing an Alert list on a dashboard **does not automatically register all rules in its folder** as "associated with dashboard" across versions.

### 8.1. Scoping Principles Independent of UI

If your version lacks a needed filter, do not claim it works. You can:
- Standardize **rule labels** for filtering with supported options.
- Organize rules into structured **folders** when permitted and needed.
- Place **two Alert lists** with distinct scopes (service vs. shared dependencies) if practical.
- Use **Alerting → Alert rules** or a dedicated investigation dashboard for the full view.

Avoid pasting a "global all alerts" Alert list into every dashboard expecting on-call to sift through hundreds of unrelated rows.

## 9. Do Dashboard Variables Automatically Filter Alert List?

A dashboard may select `environment=prod`, `service=checkout`, `region=ap`. That **does not guarantee** Alert list filters by the same variables as PromQL panels.

A Time series may run:

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Meanwhile, Alert list pulls data **from the alerting state system** using its own filters. Never assume that because PromQL uses `$service`, Alert list interpolates `$service` identically.

**Mandatory tests:**
1. Select `service=checkout` and record which alert instances appear.
2. Switch to `service=catalog` and verify whether the list actually updates.
3. If unchanged, check whether Alert list filters **support dashboard variable interpolation** in your version.
4. If unsupported, use **clear titles/labels** ("Alert list: all production payments") or clean grouping; never claim the list follows service if it does not.
5. Test `All`, multi-select, and label values with special characters.

A hard-coded `service=checkout` filter fits a dedicated checkout dashboard, not a dynamic multi-service dashboard where users switch services freely. **Configuration must match what the UI promises.**

## 10. Building a Label Convention So Alert List Remains Useful Long-Term

Illustrative convention for payments rules:

| Label | Example | Suitable For |
| --- | --- | --- |
| `environment` | `prod` | Separating production/staging |
| `service` | `checkout` | Filtering by application |
| `team` | `payments` | Ownership/routing |
| `severity` | `page`, `ticket` | Display priority and policy routing |
| `region` | `ap`, `eu` | Regional scoping when rule keeps region dimension |
| `alertname` or rule name | `checkout_5xx_high` | Identifying condition type |
| `cluster` | `payments-a` | Infrastructure scope when needed |

**Do not assume all these labels exist out of the box** in Grafana. They must be explicitly defined on rules or preserved from queries.

### 10.1. Consistent Naming Prevents Empty Filters

If one rule uses `service_name=checkout` while another uses `service=checkout`, an Alert list filtering `service=checkout` misses the first rule. Mixing `env=production` and `environment=prod` causes the same bug.

When migrating label conventions:
- Inventory actual labels in **Alerting → Alert rules** and accessible alert instances.
- Standardize through rule governance rather than ad-hoc label edits that break routing.
- During transition, clearly document **incomplete filter coverage** on dashboards.
- Check notification policies and silences matching those labels before renaming: changing a label can alter notification routing.

### 10.2. `severity` Label Is Classification, Not a Numeric Metric

A `severity=page` instance can be Normal while a `severity=ticket` instance is Firing. `severity` expresses **policy priority**, whereas state indicates **current condition**. Sorting solely by severity without prioritizing Firing/Pending can bury an active issue.

## 11. Current State, Recent Changes, and History Depth

Some Alert list versions offer **Current** state or **Recent** alerts/state changes, or similar modes. Know which question each answers:

| Goal | Suitable View Mode | What Not to Assume |
| --- | --- | --- |
| "Which alerts are active right now?" | Current/Firing/Pending, if supported | Zero rows means no incidents ever happened |
| "Did any alert just change state?" | Recent/recent changes, if available | All historical alert events are retained |
| "Why did an alert resolve?" | Alert rule state history, event history, Explore | Current list tells the whole story |
| "Are any alerts missing data?" | Suitable state/health filter or dedicated view | Viewing Firing alone is sufficient |
| "How many notifications did each team get?" | Notification history/receiver system | Alert list row count equals notification count |

**Dashboard time picker** and **the time semantics used by Alert list** do not necessarily match. A Current panel reflects the latest evaluation, not "all alerts that fired during the Last 30 minutes." Recent mode uses its own window/retention depending on version. **Verify in the UI** rather than trusting the dashboard time picker label.

### 11.1. When Investigating Past Incidents

If an incident happened yesterday and the alert is now Resolved, a Current list will not show it as Firing. Switching the dashboard time picker to yesterday does not make a Current list "rewind time." Use **rule state history** or a supported historical source alongside logs/metrics for that window.

## 12. Alert List Refresh Differs from Rule Evaluation Timing

A dashboard may refresh every **30 seconds**, while an alert rule evaluates every **1 minute** with a **5-minute** pending period and **45-second** data ingest lag.

Illustrative timeline:

```text
14:00:00  Error rate actually crosses threshold
14:00:45  New samples arrive at data source after ingest lag
14:01:00  First evaluation sees condition true → Pending
14:06:00  Pending period satisfied, condition still true → Firing
14:06:30  Dashboard refreshes and Alert list reflects Firing
```

Timestamps are illustrative; actual schedules, evaluations, and states may vary. **Key point:** tightening Alert list refresh from 30 seconds to 5 seconds will not make a rule fire sooner while the rule evaluates every minute with a 5-minute pending period.

### 12.1. Distinguish at Least Four Delays

1. **Telemetry delay:** scrape, batch, remote-write, Loki/Tempo ingestion.
2. **Query/evaluation window:** `rate(...[5m])`, step, aggregation.
3. **Alert lifecycle delay:** evaluation interval, pending/keep-firing period, state transitions.
4. **UI delay:** dashboard auto-refresh, network, browser render.

Do not read "Firing" timestamp on Alert list as **the first moment customers saw errors**. Dashboard metrics and annotations are needed to identify actual onset.

## 13. Configuring an Alert List on a Dashboard

Perform this in an **editable dashboard or practice copy**. Menu labels vary by version.

1. Open `Checkout overview` dashboard and identify **target audience**: production on-call.
2. Add a new panel/visualization and pick **Alert list** from installed visualizations.
3. Pick **Current** or **Recent** if your version offers that choice. For shift dashboards, prefer current state; for historical forensics, use a proper history source.
4. Configure **rule/instance scope**: folder, dashboard-associated alerts, labels `service=checkout`, `environment=prod`, or version-supported filters.
5. Select **states to display** per goal: typically Firing/Alerting, Pending, and No Data/Error signals; include Recovering if available. Normal helps verify rule coverage, though it can lengthen lists.
6. Configure **sort order and limit** if available: viewers need critical alerts at the top; ensure limit does not hide a critical instance.
7. Set a **panel title** reflecting actual scope, e.g., `Checkout production — relevant alerts`. Never name it `All checkout alerts` if filtered to one folder or Top 10.
8. Size and position the panel so rule names, states, and labels remain readable rather than squishing it into a tiny Stat box.
9. Save, switch to **View**, inspect displayed rows, rule/dashboard links, and update behavior.
10. Test changing **environment/service variables**, different user permissions, and cross-check the Alerting page to verify no relevant alerts were dropped.

If your version configures queries/filters differently, use its native controls; **never place a Prometheus query in a panel assuming it replaces the Alert list engine**.

## 14. Where to Place Alert List to Support Investigation Flow?

Suggested layout for a checkout dashboard:

```text
[Environment: prod] [Service: checkout] [Region: All] [Last 30m] [Refresh: 30s]

OVERVIEW
[5xx rate (%)] [p95 latency (ms)] [Requests/s] [Telemetry freshness]

RELEVANT ALERTS
[Alert list: checkout prod — Firing / Pending / No Data/Error]

PROGRESSION & SCOPE
[5xx and traffic timelines] [p95 timeline] [Top affected routes / regions]

EVIDENCE
[Open Loki logs] [Open Tempo traces] [Runbook / incident link]
```

**Why next to metrics?** On-call can compare:
- A Firing alert with the **exact metric value** and time range.
- A Pending alert with a **worsening trend**.
- A No Data/Error alert with **sample age** or target scrape health.
- A recently Resolved alert with whether **traffic/latency/5xx actually recovered**.

Do not bury Alert list beneath dozens of charts where it loses rapid visibility. Conversely, on a TV SLO screen with hundreds of rules, keep **team-level Alert lists** on a dedicated dashboard so core SLIs stay uncluttered.

### 14.1. Multiple Small Lists or One Long List?

Two panels can work better than one 200-row list:
- **Customer impact:** 5xx, latency, availability, request success SLOs.
- **Observability/dependencies:** scrape/ingest health, queues, DB pool, upstream outages.

However, two lists might overlap instances; if splitting, **document filter criteria and deduplication**. Never treat "sum of rows across two lists" as unique alert count.

## 15. Sorting, Row Limits, and Avoiding Hiding Critical Alerts

Depending on version, Alert list may offer sort order, row limits, or grouping/ordering by state/time. Designers must verify:

- **Sorted by what?** State, time of last change, rule name, or another UI-supported field.
- **Limit = what?** A cap of `10` can hide the 11th Firing alert.
- **Which states were excluded?** Normal? Pending? No Data/Error?
- **Can one rule with 100 instances** fill the entire list and hide other rules?
- **Is there a link to the full list** on the Alerting page or a drill-down dashboard?

### 15.1. Do Not Promise "Sorted by Severity" Unless Supported by UI

`severity` is usually an org-defined label, not always a native Alert list sort field. If you cannot sort by that label, **do not title it `Priority sorted`**. Use filters/folders, separate lists, or link to a page supporting severity sorting.

### 15.2. One Rule with Many Instances and Top N Caps

For instance, `Pod restart high` generates 50 per-pod instances while the list caps at 20. If all 20 top rows are pods from one service, on-call may completely miss a `DB unavailable` alert.

Mitigations:
1. Design alert-rule label dimensions intentionally.
2. Prefer **team/service dashboards** with clear scope.
3. Where appropriate, build a service-level rollup rule for shifts and keep per-pod rules in deep-dive views.
4. Clearly note **list is capped** and link to full Alerting.
5. Fix cardinality and notification grouping rather than just raising the UI limit.

## 16. Firing, Silence, Mute, and Notification: Distinct States

An alert instance can be **Firing** while **sending no notifications** because of a silence, mute timing, routing config, or notification grouping. Alert list may still display it as Firing, depending on how your version surfaces suppression.

| Aspect | Question | Configured In |
| --- | --- | --- |
| **State** | Is the condition Firing? | Alert rule evaluation |
| **Silence** | Are notifications temporarily blocked for matching labels/instances? | Silence/Alertmanager or equivalent |
| **Mute timing** | Is there a recurring schedule blocking delivery? | Notification policy/timing |
| **Grouping** | Are multiple instances batched into one message? | Notification routing |
| **Contact point** | Where does the message go? | Email, webhook, on-call system |
| **Alert list filter** | Should this instance show on the dashboard? | Visualization config |

**Never conclude** "no notification" means the alert is Normal. Nor conclude a Firing row guarantees on-call received a message. To verify delivery, inspect **notification routing/delivery history** per permissions, not just the panel.

### 16.1. Paused Rule vs. Silenced Alert

- **Paused/disabled evaluation**: the rule may stop scheduled evaluation; displayed state varies by version.
- **Silence**: suppresses notifications for matches without altering metric evaluation.
- **Mute timing**: schedules when notifications are sent or suppressed.
- **Alert list filter**: only picks what appears on the dashboard.

These four **are not interchangeable**. In particular, hiding an alert from Alert list **is not** incident mitigation or alert muting.

## 17. Prometheus: Building Underlying Signals to Understand Why Rules Fire

Illustrative system has counter `http_requests_total` with labels `environment`, `service`, `region`, `status` and histogram `http_request_duration_seconds_bucket`. These are **hypothetical metric names**; replace with real instrumentation.

### 17.1. Total Requests/Second

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Returns **requests/second by service and region**. If rate is 0 with fresh samples, that is **observed zero traffic**, not automatic service health.

### 17.2. HTTP 5xx Rate (%)

```promql
100 *
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

When numerator and denominator exist with matching scope/window and positive denominator, the result is **0–100 percentage**. However:
- When **no 5xx series exist**, the numerator can be empty rather than producing 0.
- When denominator is **0**, the ratio is undefined or non-finite.
- When samples are missing, the rule may enter No Data/Error handling rather than Normal depending on config.
- If the rule keeps `region` while the dashboard aggregates away `region`, verify both calculations match granularity before comparing.

### 17.3. p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

With a **classic histogram** measured in seconds, p95 is in **seconds**. Never compare `0.93` seconds in a rule against a `900` millisecond threshold without unit conversion. Other histogram types/instrumentation may need different syntax.

**Alert list does not display these checks as charts.** Place Time series/Stat panels alongside so on-call can verify raw evidence.

## 18. Rule Model: Condition, Pending Period, and Labels

Suppose the payments team designs a rule for checkout. A **conceptual specification** (not directly runnable provisioning YAML):

```yaml
rule_name: checkout_5xx_high
data_source: Prometheus
scope:
  environment: prod
  service: checkout
group_by:
  - service
  - region
signal: 5xx_rate_percent_over_5m
condition: value > 5
evaluation_interval: 1m
pending_period: 5m
labels:
  team: payments
  severity: page
  environment: prod
annotations:
  summary: "Checkout 5xx high for an evaluated region"
  runbook: "Internal approved runbook reference"
```

What to read and verify:
- **Signal** has a positive denominator, accurate labels, and intentional missing-data handling.
- **Condition > 5** matches **0–100 %** scale, not confused with 0–1 ratio.
- **Evaluation interval 1m** differs from **dashboard refresh**.
- **Pending period 5m** creates a Pending phase before Firing when sustained per rule logic.
- **Labels** `team`, `severity`, `environment` support filtering/routing; `region` can come from series if preserved.
- **Alert rule annotations** like summary/runbook describe alert instances. They **are not the same** as dashboard time-series annotations marking deployments.

If p95 has too few samples in 5 minutes, the rule needs an **insufficient samples** and No Data policy. A "configured" alert rule does not guarantee trustworthy output.

## 19. Meaningful Alert List Example for Production Checkout

At illustrative timestamp 14:12, the dashboard targets production checkout. Alert list tracks SLIs, dependencies, and observability health:

| Displayed Alert Instance | Scope | Example State | Initial Interpretation |
| --- | --- | --- | --- |
| `checkout_5xx_high` | prod / ap | **Firing** | 5xx rate breached rule long enough |
| `checkout_p95_high` | prod / ap | **Pending** | Latency just crossed condition, watch trend |
| `checkout_5xx_high` | prod / eu | **Normal** if configured visible | Region `eu` below threshold |
| `checkout_db_pool_pending` | prod / payments-a | **Firing** | Saturation clue, not yet root-cause proof |
| `checkout_scrape_health` | prod / target-b | **No Data/Error or matching alert** | Inspect telemetry/evaluation per policy |
| `checkout_queue_depth` | prod / ap | **Normal** if shown | Below rule threshold; does not prove queue is trouble-free |

**Note:** rows above use **illustrative numbers and rule names**, not a live system. A real Alert list may hide Normal or lack separate health-state display. Never assume all six rows will show simply because rules exist.

### 19.1. Reading Alongside RPS, p95, 5xx, and Freshness

- If 5xx is Firing, check **absolute failed request count** and traffic.
- If p95 is Pending, check the **5-minute window and histogram** of the rule.
- If DB pool is Firing, check **pending connections, throughput, timeout logs**.
- If scrape health has issues, inspect **sample age and `up`** before concluding recovery.
- If an alert reads Normal while metric panels look bad, inspect **rule evaluation, condition, time windows, labels, and filters** rather than picking one source as "right" by gut feeling.

## 20. Scrape Health and Telemetry: Dedicated Alerts Are Essential

A common pitfall is creating only a `5xx rate high` alert. When a service loses scraping, the 5xx ratio query returns empty. If Alert list only shows Firing error-rate rules and drops No Data/Error, it looks empty/healthy while monitoring is blind.

Example Prometheus signal for **failed scrape**:

```promql
up{job="checkout"} == 0
```

When a target emits `up=0`, this returns scrape failure info per labels. Yet when the **`up` series disappears completely**, this expression cannot synthesize a vanished target entry.

A way to detect **absence of all matching series in a window**:

```promql
absent_over_time(up{job="checkout"}[10m])
```

This checks absence of **every matching series** in the window; it is **not a complete detector for one missing target** while sibling targets in the same job still report. Detecting individual vanished targets requires target-discovery inventories or expected-series patterns. A dedicated ingest/scrape-health rule should use your system's real metrics and labels.

### 20.1. Safe Display Guidelines

- Give **telemetry health** Alert lists explicit scope rather than hiding them as "secondary noise."
- Surface No Data/Error states or health alerts **where genuinely configured**.
- Place traffic and sample age beside SLIs.
- Never coerce No Data to 0% or use value mappings to turn the whole board green.
- When monitoring sources fail, fix observability before using missing values to make operational calls.

## 21. Loki and Tempo: Alert List Is the Starting Point, Not Final Proof

Alert instance `checkout_5xx_high{region="ap"}` can launch this investigation path:

```mermaid
flowchart TD
    A["Alert list: checkout 5xx Firing in prod/ap"]
    B["Time series Prometheus: 5xx, RPS, p95"]
    C["Explore Loki: timeout logs and HTTP errors"]
    D["Tempo: real trace ID or TraceQL search"]
    E["Correlate deploy annotations, dependencies, DB queue"]
    F["Classify root cause and verify recovery"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

### 21.1. Illustrative Loki Logs

If Loki has labels `service_name` and `environment`:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

This LogQL returns **log entries containing timeout**, not HTTP 5xx rate. Label naming differs from Prometheus: `service_name` does not automatically match `service` without mapping.

If logs are absent due to retention, sampling, batch lag, or wrong labels, **do not conclude** the Firing alert is a false positive.

### 21.2. Illustrative Tempo Traces

If Tempo has instrumentation `resource.service.name`:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

TraceQL returns traces/spans matching the search, **not a system-wide denominator**. Open specific traces via real trace IDs, exemplars, or configured correlations.

**Timing:** alert Firing can lag metric spikes due to pending periods; when opening Loki/Tempo, use an **incident window** based on metric shifts and annotations rather than just the single minute the alert fired.

## 22. Links, View Permissions, and Alert Editing Permissions

An Alert list can provide interactions opening **alert rule details, alert instances, associated dashboards, or sources** depending on version. When clicking a row, verify the **actual destination**:

- Does it open the **exact rule/instance**, not another rule with the same name in a different folder?
- Does the link preserve **service, region, environment, time range** needed for triage?
- Does the viewer have permission to read the target rule/data source/dashboard?
- If the rule includes a **runbook URL or panel/dashboard association**, is it reliable and up to date?
- For logs/traces, is there a valid drilldown path, or are you trying to open Tempo from an alert **with no trace ID**?

**Separate permissions clearly:**
- On-call may only need **view access to Alert list and rule details**.
- Creating/editing rules requires dedicated **folder/RBAC** permissions.
- Managing notifications/silences may require separate permissions.
- Viewing logs/traces still depends on **data source and tenant permissions**.

Never embed API tokens, secrets, personal data, or sensitive raw logs in alert labels/annotations/links. Having Alert list open a valid URL **does not** replace target permission checks and tenant isolation.

## 23. Provisioning and Rule Changes: Panels Are Not Configuration Sources

In real environments, dashboards and alert rules may be managed via **Git/provisioning, UI, or API**. Grafana-managed alert rules can be provisioned from files or deployment pipelines per workflow.

**Governance rules:**
1. If dashboards are managed via Git/provisioning, update Alert list **in the managed source** per process; direct UI edits may be overwritten.
2. If alert rules are provisioned, never tweak thresholds/evaluations/labels arbitrarily in the UI against source-of-truth policies.
3. If renaming `service` or `severity` labels to adjust Alert list filters, check impacts on **notification policies, silences, and routing**.
4. If renaming folders/rules, verify Alert list filters still match.
5. After changes, run **Save/reload/readback** on the dashboard and inspect actual listed alerts rather than assuming zero editor errors means success.
6. Create test rules and illustrative data **in practice environments**, never paging production on-call with fake alerts.

**Important:** adding an Alert list neither creates new alert rules nor updates contact points. If a list is empty because no relevant rules exist, author rules through the authorized workflow rather than treating the panel as a rule editor.

## 24. Case Study: Empty Alert List Tricks On-Call into Thinking Checkout Is Healthy

An on-call team uses dashboard `Checkout overview`. At 14:10, users report payment failures. The error-rate panel shows 5xx climbing, yet Alert list is empty. On-call concludes "no alerts means the issue isn't serious yet."

### 24.1. Four Causes Investigated

| Possibility | Clue | How to Verify |
| --- | --- | --- |
| **Wrong filter scope** | Rule has `service_name=checkout`, Alert list filters `service=checkout` | Open Alerting to inspect real labels, compare panel filter |
| **Rule not Firing yet** | Still Pending due to 5-minute pending period | Display Pending or open rule details |
| **Rule missing data** | `rate()` lost series due to scrape issue | Check No Data/Error policy, `up`, sample age |
| **Wrong dashboard/folder link** | Panel shows only dashboard-associated alerts, rule unlinked | Check association/folder/filters on your Grafana version |

On-call opens Alerting and finds `checkout_5xx_high` **Pending** with `region=ap`, while the panel filtered Firing only and the rule lived outside the selected folder. Meanwhile, `checkout_scrape_health` had a query issue outside list scope.

### 24.2. Fixing Layout and Verification

1. State list goal explicitly: **relevant prod checkout rules**.
2. Align label conventions, folders, and dashboard associations through governance.
3. Adjust state filters to include **Pending** and **No Data/Error** conditions where supported, or add a dedicated health view.
4. Place the list beside **RPS, 5xx, p95, and sample age** so an empty panel is never misread as healthy.
5. Add a link to **full Alerting list/rule details** in case rows hit limits.
6. Test against a real Firing/Pending rule in a practice environment, then re-test when Normal/Resolved.
7. Verify notifications independently: Firing in the list does not prove messages were delivered.

**Conclusion:** an empty Alert list only means **no instances matched its filters**, not "everything is fine." A trustworthy dashboard tells users its **filter scope and alerting coverage**.

## 25. Lab: Configuring and Verifying an Intentional Alert List

Perform in an **editable practice dashboard/copy**; modify rules only in learning environments with permission, avoiding production notification channels.

### Step 1 — Define Target and Alert Coverage

Choose service `checkout` in `prod`. List expected rules: `5xx_high`, `p95_high`, `no_traffic` or `scrape_health`, `DB_pool_pending`. Check which rules **actually exist** in Alerting; never assume from lesson names.

### Step 2 — Distinguish Rules and Instances

Pick a rule retaining label `region`. Record:
- **Rule name**, folder, rule group.
- Actual **instance labels** `service`/`environment`/`region`.
- State of each instance.
- Threshold and pending/evaluation interval if readable.

Explain why one rule can yield **2–3 rows/instances** across regions.

### Step 3 — Create Alert List Panel

Add **Alert list** visualization, titled `Checkout production — relevant alerts`. Configure folder/dashboard/label scope **supported by your version**. Document exactly what you picked, avoiding titles promising broader scope than configured.

### Step 4 — Select States

On a test rule or existing instances, inspect how the list shows **Normal, Pending, Firing**, and **No Data/Error** if supported by the rule model. Note which states are filtered/hidden and whether Recovering/recent changes appear.

### Step 5 — Test Filters and Limits

Test service checkout, catalog, region ap/eu, and `All` if supported. Temporarily set a low limit in practice to watch an instance vanish; then choose a sensible value and link to the full list.

### Step 6 — Compare Alert List with Alerting Page

Open **Alerting → Alert rules** and compare:
- Expected rules/instances in scope.
- Real state of a specific instance.
- Why an instance is absent from the list: filter/state/limit/permissions/source.
- How the list updates after an evaluation cycle.

Never inspect only the panel and assume completeness.

### Step 7 — Verify Metrics in Explore

Run PromQL for 5xx/traffic/p95 with the **exact service, region, and window** the rule uses. Note differences between dashboard time range, `rate[5m]`, rule evaluation interval, and pending period. When numerator is missing or denominator is 0, record No Data semantics instead of filling 0 arbitrarily.

### Step 8 — Drill Into Logs/Traces

If Loki exists, inspect `checkout` logs in the incident window for timeouts/HTTP errors. If Tempo exists, open a real trace ID or matching TraceQL query. Distinguish log lines and sampled traces from the failed request counts driving the alert.

### Step 9 — Verify Notifications and Silences Separately

If the test environment has a Firing rule without notifications, check **silences, mute timings, routing, contact points, grouping** per permissions. Confirm the list still reflects **state** per version behavior; never treat missing emails as Normal.

### Step 10 — Permissions and Environment

Open with a Viewer account holding matching permissions to confirm the list and rule detail links work. Never alter RBAC or inject tokens into URLs to make rows appear.

### Step 11 — Save and Readback

Save the dashboard per permissions, reload, and verify filters/states/sort/limit and title. If managed via provisioning/Git, apply changes at the source or approved copy. Capture/record **observable scope** so reviewers know which alert set the list represents.

## 26. Quick Diagnostic Table

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| Alert list completely empty | No matching rule/instance, wrong filter, restricted permissions | Cross-check Alerting page and scope |
| Dashboard shows high 5xx, list shows no Firing | Rule Pending, No Data, different threshold/window, or no rule | Check rule state/condition and raw metrics |
| List shows only Normal | Including Normal or no rule breaching; telemetry may be missing | Check RPS/freshness and No Data policy |
| Missing alerts for region `eu` | `region` label aggregated away or filter locked to `ap` | Check instance labels and `group by` query |
| List shows staging alert on prod dashboard | Wrong/missing environment filter | Check labels/rule folder and variables |
| Changing service variable leaves list unchanged | Alert list filter does not interpolate variable | Check version support; do not claim scoped if static |
| One rule appears on multiple rows | Multiple alert instances by labels | Distinguish rule count from instance count |
| Alert Firing yet no email | Silence/mute/routing/delivery failure | Check notification policies and delivery history |
| Email arrived yet alert missing from list | List filters differ from notification scope, resolved/limit/permissions | Check instance state, filters, and history |
| List reflects stale state | Slow rule evaluation, UI refresh, or backend/query lag | Compare evaluation timestamp and refresh |
| Alert just Resolved yet metric still poor | Rule window/condition differs from viewed metric | Check threshold, traffic, and state history |
| Alert list capped at 10, hiding critical instance | Limit/sort, many instances filling list | Adjust scope/limit and link full list |
| No Data not shown | No Data policy, state filter, or version | Check rule details/health; add dedicated health alert |
| Scrape target vanished yet `up==0` silent | No `up` series left rather than sample 0 | Check `absent`/inventory/target discovery |
| Viewer misses rules that editor sees | Folder/RBAC/data source permissions | Test read access with Viewer account |
| List config lost after reload | Dashboard unsaved or provisioning overwrote | Check managed source and Save/readback |
| Renamed alert or severity empties list | Filters rely on old labels/rules | Update naming/label conventions systematically |

## 27. Pre-Deployment Checklist for Shift Dashboards with Alert List

- [ ] Defined **audience and relevant alert scope** for the dashboard.
- [ ] Alert list is a **status visualization**, not a rule evaluator or notification engine.
- [ ] Understood **one rule can produce multiple instances** by labels.
- [ ] Verified labels `environment`, `service`, `region`, `team`, `severity` **actually exist**.
- [ ] Checked **folder, dashboard association, and label filters** per version capabilities.
- [ ] Confirmed whether Alert list **uses dashboard variables** or not.
- [ ] Panel title accurately reflects **filtered scope and states**, never claiming "All" when capped.
- [ ] Know whether the list uses **Current or Recent**, and its historical bounds.
- [ ] Important **Pending/Firing/Recovering/No Data/Error** states are not accidentally hidden.
- [ ] Never use an empty list to conclude a service is healthy.
- [ ] Never treat **Normal** as guaranteed valid traffic and telemetry.
- [ ] Understand **dashboard refresh, evaluation interval, and pending period** are three distinct settings.
- [ ] Verified **sort, limit, and excluded instances**.
- [ ] Alert list sits near **RPS, 5xx, p95, and sample age** for cross-checking.
- [ ] Distinguish **alert state**, **silence/mute**, **notification**, and **annotation**.
- [ ] Drill-down paths exist to **Prometheus/Explore, Loki, Tempo, or runbooks**.
- [ ] Verified **folder RBAC, data source permissions, tenant isolation**.
- [ ] Saved and **read back** dashboard/provisioned source after edits.
- [ ] Tested with at least one **Pending or Firing** instance in an authorized environment.

## 28. Self-Assessment Exercises and Reference Answers

**Question 1 — definition:** How does Alert list differ from the Alerting rule editor and notification history? Why does tightening Alert list auto-refresh not make a rule enter Firing sooner?

**Question 2 — rules and instances:** Rule `checkout_5xx_high` evaluates three regions: `ap` Firing, `eu` Normal, `us` Pending. If Alert list filters Firing only, how many rows appear? What does that say about `us`?

**Question 3 — filtering:** Dashboard sets `environment=prod, service=checkout`, yet Alert list shows a staging alert for `catalog`. Which attributes and filters will you inspect before editing rules?

**Question 4 — No Data:** An error-rate rule has no 5xx series while total rate still has series. Can you automatically conclude error rate = 0%? What if total-rate series are also missing?

**Question 5 — notifications:** Alert list shows Firing, yet on-call received no notification. Name at least four places to inspect without arbitrarily changing rule thresholds.

**Question 6 — current vs. recent:** Yesterday's incident is now Resolved. Why won't switching the dashboard time picker to yesterday make a Current Alert list show historical Firing state?

**Question 7 — empty Alert list:** Name at least five reasons the list could be empty while the system is failing, and how to design dashboards to avoid false conclusions.

**Question 8 — signal correlation:** A p95 latency rule is Firing in `prod/ap`. Why should you not use one slow Tempo trace to infer behavior across all request traffic? Which metrics and timestamps will you compare?

### 28.1. Reference Answers

1. **Alert list** displays alert states queryable from alerting per scope; **rule editor** defines/evaluates conditions; **notification history** tracks message delivery/routing. UI refresh never changes evaluation schedules or pending periods.
2. Likely only **one `ap` instance** appears if filtered to Firing and per-instance display is supported; **`us` can still be Pending** despite being hidden. Never infer "no alert in `us`."
3. Inspect rule/instance labels `environment, service`, folder, dashboard association, state filters, and whether dashboard variable interpolation actually applies to Alert list.
4. No; check whether instrumentation guarantees missing 5xx series means 0 errors. When total requests also lack series, you certainly cannot assume denominator 0; inspect scrape/ingest and No Data.
5. Check **silences**, **mute timings**, **notification policy matching/routing**, **contact points**, **grouping/timings**, delivery/receiver integration, and view permissions.
6. Current shows the **latest state**, not historical state at arbitrary past points; use rule state history/appropriate historical sources.
7. No rules exist; wrong folder/labels/dashboard association filter; viewing Firing only while Pending; different No Data/Error policy; rule paused; limit/sort; permissions; data source or UI lag. Place RPS/5xx/p95/freshness beside the list and link to full Alerting.
8. Traces may be **sampled** and reflect only a single request/span; compare **histograms/p95, error rate, RPS**, service/region labels, shift timing, logs, and ingest lag before concluding.

**Takeaway:** **Alert list lets on-call see *which relevant alerts are in what state*, right beside the metrics used to gauge impact**. Its usefulness relies on **rule coverage, accurate labels/filters, unhidden states, evaluation freshness, and follow-up investigation links**. Never treat an empty or all-Normal list as automatic proof of health; cross-check Prometheus, Loki, Tempo, Alerting, and telemetry quality before deciding.
