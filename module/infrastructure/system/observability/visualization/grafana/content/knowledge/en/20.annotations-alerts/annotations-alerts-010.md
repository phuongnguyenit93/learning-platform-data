# Defining the Boundary Between Visualization and Alerting System Design

## Lesson Objectives

A Grafana dashboard shows the HTTP 5xx error rate of `checkout-api` at **8%**. The Time series panel draws a red line because it crossed a 5% threshold. On-call sees the red color and assumes the system automatically paged the on-call rotation. Yet nobody gets notified: the dashboard is only **visualizing a metric**, with no alert rule evaluating periodically, no notification policy, and no contact point configured.

Conversely, an alert rule may be **Firing** while the dashboard looks green. Reasons could be the rule evaluates a 5-minute window while the panel plots a 1-hour average; the dashboard selected a different service; the panel applies display-only transformations; or the rule handles No Data, pending periods, and multi-dimensional logic impossible to infer from panel color.

This is a fundamental architectural boundary in observability:

- **Visualization** helps humans *see, compare, explore, and interpret* signals in context.
- **Alerting design** defines *when the system automatically evaluates a condition*, which entities count as impacted, when state changes, and what notifications reach whom.
- **Incident response operations** decide *who owns mitigation, what to do, how to suppress noise, and when to close an incident*.

This lesson belongs to the **Annotations and Alerts** chapter, `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module's goal is designing Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Distinguish **panels, thresholds, value mappings, annotations, Explore, alert rules, notification policies, and contact points**.
2. Explain why a panel changing color or an annotation appearing **does not create an alert automatically**.
3. Describe the pipeline **data collection → rule evaluation → alert state → notification routing → runbook/response**.
4. Translate "I want to see when errors spike" into an alert specification with **conditions, timing, labels, No Data policy, and owner**.
5. Distinguish **Grafana-managed alerts** from **data-source-managed alerts**, without assuming every panel query/transform runs verbatim in the evaluator.
6. Understand **evaluation interval, pending period, keep firing for**, state transitions, source errors, stale data, and missing series.
7. Reduce false positives via **denominators, traffic floors, time windows, grouping, mute timings, silences, and severity tiers**.
8. Design flows from **alert → dashboard → Loki logs → Tempo trace → runbook** without mistaking correlation for causation.
9. Test discrepancies between dashboard output and rule output, including variables, time range, timezone, units, sampling, and permissions.
10. Manage alerting via provisioning/version control, RBAC, and safe change workflows.

> **Principle:** A chart aids human decision-making, yet should never be treated as an **automated alerting system** without tested evaluation rules and an operational handoff path.

---

## 1. Three Layers of an Observability System

### 1.1. Data and Query Layer

Prometheus stores or serves metrics, Loki stores logs, Tempo stores traces, and other sources provide events, inventory, or SQL data. Grafana dispatches queries to the appropriate sources and renders results.

Examples:

- HTTP 5xx counter in Prometheus.
- `"payment timeout"` log in Loki.
- Slow request trace in Tempo.
- Deployment event in PostgreSQL.
- Service inventory in a configuration management store.

These systems differ in **granularity, units, ingest latency, retention, sampling, and label scope**.

### 1.2. Visualization and Investigation Layer

Grafana dashboards, panels, and Explore help answer:

- What is the current value?
- When did it change?
- Which services/regions/routes are affected?
- Did errors coincide with a deployment or maintenance window?
- Which logs/traces relate to it?
- Are there gaps with missing data or stale data?

These tasks normally require an **active viewer** opening a dashboard or clicking through to a panel.

### 1.3. Automated Evaluation and Response Layer

An alerting system must answer:

- When nobody is watching a dashboard, what detects the condition?
- How often does evaluation run?
- Will a brief transient spike trigger Firing?
- How is loss of the data source handled?
- Are alerts keyed per service or per pod?
- Who gets notified and over which channel?
- Is there a runbook/owner/escalation path?
- Under what policy do notifications repeat?
- When metrics recover, how do state and notifications update?

### 1.4. Boundary Diagram

```mermaid
flowchart TD
  A["Prometheus / Loki / Tempo<br/>SQL / compatible sources"] --> B["Data and queries"]

  B --> C["LAYER 1: Visualization<br/>Dashboard, Panel, Explore"]
  C --> D["On-call investigates<br/>trends, annotations, correlations"]

  B --> E["LAYER 2: Alert rule evaluation<br/>scheduler, query, reduce/math/threshold"]
  E --> F["Alert instances + states<br/>Normal / Pending / Firing / Recovering<br/>No Data / Error per config"]
  F --> G["LAYER 3: Notification routing<br/>policies, grouping, contact points"]
  G --> H["On-call / Incident response<br/>runbook, escalation, acknowledgement"]
  H --> D

  E -. "Dashboard link for triage" .-> C
  F -. "Alert history/annotation if supported" .-> C
```

**Reading the same data does not mean executing the same pipeline.** Panels can run client-side transformations and display formatting. Grafana-managed alert rules run server-side inside the alerting engine with dedicated queries and expressions; they do not automatically replay arbitrary UI transformations, overrides, and interactive actions.

---

## 2. Table Distinguishing Easily Confused Components

| Component | Primary Role | Auto-Evaluates Periodically When Unwatched? | Sends Notifications Automatically? |
| --- | --- | --- | --- |
| **Time series / Stat / Table panel** | Displays data | Panel queries serve rendering/refresh; not an alert rule | **No** |
| **Panel threshold** | Changes color/styling by cutoff | Not an independent alert evaluator | **No** |
| **Value mapping** | Maps 0/1/2 to Healthy/Warning/Critical | No | **No** |
| **Transformation** | Joins, filters, computes, converts for display | Not in alert evaluator by default | **No** |
| **Dashboard annotation** | Marks event points/intervals | Can be queried/displayed on dashboards | **Never sends automatically** |
| **Explore** | Interactive ad-hoc investigation | Not an alert scheduler | **No** |
| **Alert rule** | Evaluates conditions on schedule and manages state | **Yes**, when enabled and evaluator healthy | Not necessarily; needs routing/contact point |
| **Notification policy** | Controls routing, grouping, timings | Routes already-evaluated alerts | Yes if routed to valid contact point |
| **Contact point** | Receiver endpoint/channel | Does not replace evaluator | Delivers notifications sent by policy |
| **Runbook / on-call process** | Human mitigation and coordination | May be triggered by alert, not a rule itself | Not automatically without integration |

A red panel, a "Deploy" annotation, and a `Firing` alert **can appear together**, yet each stems from a distinct mechanism.

---

## 3. End-to-End Example: `checkout-api` HTTP 5xx Ratio

### 3.1. Dashboard Question

Dashboard viewers ask:

> "Over the past 24 hours, how did `checkout-api` HTTP 5xx ratio behave, when did it spike, which regions were involved, and did it align with a deployment?"

This is a **visualization/analysis task**.

A sensible panel includes:

- Time series `error_ratio` with Unit **Percent (0.0–1.0)**.
- Yellow threshold at raw `0.02` and red at raw `0.05`.
- Legend split by service/region.
- Deployment annotations.
- Data links to Loki logs/Tempo traces.
- Interactive time range and dashboard variables.

### 3.2. Alerting Question

On-call needs a different specification:

> "If a production service's HTTP 5xx ratio exceeds 5% long enough, with minimum defined traffic and reliable telemetry, raise an alert for that service, route it to the owning team, and attach a triage path."

This is an **alerting specification**. It must additionally resolve:

- Threshold is **fraction `0.05`**, not string `"5%"`.
- What is the ratio window? 5 minutes, 10 minutes, or SLO windows?
- How often is evaluation scheduled?
- How long must the breach persist before Firing?
- Is there a traffic floor to prevent 1 error / 1 request = 100%?
- What is the `environment=prod`, `service`, `region` scope?
- How are missing numerator/denominator handled?
- Which team receives the notification?
- When the alert stops Firing, is a recovery notification sent?
- Who maintains the rule and owns signal quality?

### 3.3. A Red Chart Answers None of Those Questions

A panel threshold may be `0.05`, yet red at one point **does not prove the condition held for five minutes**. Red can appear when a viewer picks a different range or Reduce mode than the rule evaluator. And a closed browser panel never acts as a notification dispatcher.

**Conclusion:** Dashboards and alerts should share **the same metric/SLI definition** when compared, yet be designed for **two distinct purposes and execution engines**.

---

## 4. What Belongs to Visualization?

### 4.1. Data Exploration and Context

A dashboard may contain:

- Time series for minute/hour/day trends.
- Stat panels for Last/Mean/Max, while checking freshness.
- Tables comparing services, owners, and error levels.
- Heatmaps/histograms for latency distributions.
- Logs panels/Loki links for error messages.
- Tempo drill-downs when trace IDs exist.
- Annotations for deploys, rollbacks, or incidents.
- Variables selecting environment/service/region.
- Transformations reshaping, joining, typing, or deriving auxiliary columns.

These help humans **understand data in context**; they do not replace deciding who gets woken up at 03:00.

### 4.2. Panel Thresholds

Threshold example:

```text
Raw error ratio:
  Base: 0.00  → green
  0.02        → yellow
  0.05        → red

Display Unit: Percent (0.0–1.0)
Value 0.038 → "3.8%", yellow
Value 0.080 → "8.0%", red
```

Configuring **Unit** and **Decimals** changes presentation only, creating neither rules nor notifications.

A dashboard editor might raise the red threshold from 5% to 10% without touching any alert rule. Conversely, on-call might update an alert rule while the panel keeps old colors. Watch for **configuration drift**.

### 4.3. Value Mappings

A `health_code` field might map:

```text
0 → Healthy
1 → Degraded
2 → Critical
```

Those strings **are not automatically alerting states**. A Stat panel reading Critical from code 2 is not equivalent to a `Firing` alert instance with a receiver and notification history.

### 4.4. Annotations

A marker "Deploy checkout-api v2.14" at 14:01 helps investigate suspected causes. It does not fire an alert rule or open an incident. Alert state history can appear as annotations **when integrated**, yet an annotation remains an **event representation**, not a notification router.

### 4.5. Dashboard Variables Are Solely for Interactive Context

Variable `$service` lets viewers switch from `checkout-api` to `payment-api`. That is essential for visualization. **Never assume** a Grafana-managed alert rule automatically reads each viewer's `$service`/`$environment` dropdown.

Rules require explicit server-side selectors/expressions and alert labels, or parameterization explicitly supported by the alert evaluator.

---

## 5. What Belongs to Alerting System Design?

An **alert rule** requires at least these decisions:

| Decision | Question to Answer |
| --- | --- |
| **Monitored entity** | Which service, region, endpoint, cluster, or database? |
| **Signal** | 5xx ratio, latency, availability, queue depth, backlog, error budget burn? |
| **Query** | Is the expression reproducible and verifiable? |
| **Condition** | What threshold/combined condition is actionable? |
| **Evaluation interval** | How often should it evaluate? |
| **Pending period** | How long must the breach persist before Firing? |
| **Recovery / keep firing** | When recovering, how do we prevent flapping? |
| **No Data / Error** | What should happen when data is missing or queries fail? |
| **Labels** | How are alert instances identified/routed by service, team, severity? |
| **Rule annotations** | Summary, description, runbook URL, dashboard link? |
| **Notification policy** | How are alerts routed by team/severity/tenant and grouped? |
| **Contact point** | Sent to whom, via which channel, and tested? |
| **On-call ownership** | Who receives, acks, escalates, and mitigates? |
| **Test/rollback** | How do we test in staging, prevent false alarms, and roll back changes safely? |

For an alert lacking an owner, delivery path, or actionable response, the math might be right yet **the alerting system is operationally incomplete**.

---

## 6. Evaluation and Notification Pipeline Independent of Panels

### 6.1. Conceptual State Model

```mermaid
flowchart LR
  A["Alert rule enabled<br/>evaluation scheduler"] --> B["Query / expression"]
  B --> C{"Valid result?"}
  C -- "Yes" --> D{"Condition breached?"}
  C -- "No data / query error" --> E["No Data / Error policy<br/>per configuration"]
  D -- "No" --> F["Normal / recovered"]
  D -- "Yes" --> G["Pending<br/>if wait configured"]
  G --> H["Firing when condition satisfied"]
  H --> I["Notification policy<br/>matching + grouping"]
  I --> J["Contact points<br/>on-call / chat / paging"]
  J --> K["Triage + runbook<br/>dashboard / logs / traces"]
  H --> L["Recovering / keep firing<br/>if configured"]
  L --> F
```

Exact state names and display vary by Grafana version and rule type. The essential point: **rule evaluation and notification delivery are not behaviors of panel thresholds**.

### 6.2. Rules Evaluate Without Anyone Opening Dashboards

Grafana-managed rules run in the alerting backend per schedule and configuration. Data-source-managed rules run in the supporting backend (such as Prometheus/Mimir/Loki rulers in applicable architectures).

By contrast, dashboards depend on time pickers, refresh rates, variables, and user interaction. **Closing all dashboards does not pause alert evaluation** while the evaluator and dependencies stay healthy.

### 6.3. Rule Firing Does Not Guarantee Delivery

Getting from `Firing` to a received message depends on:

- Does a notification policy match the labels?
- Are grouping and group wait delaying dispatch?
- Is the contact point configured and working?
- Is a mute timing or silence currently active?
- Are permissions/connectivity to email/chat/pager failing?
- Is the rule/alert instance disabled or managed through another channel?

Not every Firing state equals a notification successfully reaching on-call.

### 6.4. Conversely, Silenced Notifications Do Not Mean Normal Rule

An alert can stay Firing while **silenced/muted** for maintenance or noise control. Operators must inspect **rule state**, **notification history**, and **silence/mute state** independently.

---

## 7. Grafana-Managed Alerts vs. Data-Source-Managed Alerts

Both forms can coexist in one ecosystem, yet **their execution location must never be confused**.

### 7.1. Grafana-Managed Alert Rules

Conceptual traits:

- Rules/queries/expressions are managed by Grafana Alerting.
- Scheduler/evaluator executes inside Grafana alerting.
- Can query data sources **supported for server-side alerting**.
- Evaluation produces alert instances; labels/annotations drive notifications.
- Routing uses Grafana Alerting/Alertmanager configuration.

Example: Grafana evaluates a Prometheus query returning error ratio, then applies Reduce/Math/Threshold inside the alert rule.

**Do not assume every data source plugin supports alerting evaluation**: it must support backend querying and rule-engine contracts; exact capabilities depend on version.

### 7.2. Data-Source-Managed Alert Rules

Some backends run their own rule evaluators, e.g.:

- Prometheus alerting rules.
- Grafana Mimir ruler.
- Loki ruler for supported expression/rule types.

In that model:

- Queries and rule evaluation run at the data source.
- Rules, schedules, and retention are managed by that source.
- Alertmanager/notification backends receive alerts per integration.
- Grafana may provide a UI to view/manage them depending on support and permissions, **which does not move evaluation into Grafana**.

### 7.3. Why Knowing Where the Rule Lives Matters

| Question | Grafana-Managed | Data-Source-Managed |
| --- | --- | --- |
| Who runs evaluation? | Grafana alerting backend | Prometheus/Mimir/Loki ruler or source equivalent |
| Who is impacted if Grafana evaluator stops? | Rules managed by Grafana | Depends on source/ruler, not necessarily identical |
| Where are rules provisioned? | Grafana alerting provisioning/API | Rule files, ruler API, source-specific GitOps |
| Expression structure | Grafana rule/query expressions | Source-native language/format |
| Operational check | Grafana alert rule state, health, scheduler | Ruler/Prometheus evaluation, Alertmanager state |
| Notification options | Configured Grafana/Alertmanager pipeline | Source/Alertmanager pipeline |

Neither model is universally superior; choose based on scale, reliability, data source availability, governance, and owning team.

### 7.4. Avoid Accidentally Duplicating Rules in Two Places

If the exact same `HighErrorRate` rule is defined in both Grafana and Prometheus/Mimir with equivalent labels/receivers, you risk **dual alert instances/duplicate paging**. Define clear ownership, a rule catalog, and dedup conventions; never assume notification systems merge them simply because rule names match.

---

## 8. From Time Series Panel to Alert-Ready Query

### 8.1. Example PromQL Query

5xx ratio by service from a counter:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m])
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m])
)
```

Here:

- Numerator: **5xx requests/second**.
- Denominator: **all requests/second**.
- Output ratio is a **0–1 fraction** when valid data and positive denominator exist.
- `service` label stays on both sides via `sum by(service)`.
- Window is 5 minutes, independent of "Last 24h" on a dashboard.

### 8.2. Same Metric, Two Uses

**Dashboard:** Runs a Range query to plot ratio over time with legends, thresholds, and data links.

**Alert:** Evaluates a concrete condition at each tick across one or more series. One Grafana-managed pattern:

```text
A: Prometheus query returning error_ratio by service
B: Reduce per rule-supported logic if A returns range series
C: Threshold / Math: B > 0.05
Evaluation interval: 1 minute
Pending period: 5 minutes
```

This is a **conceptual model**, not importable config. If A is already an instant vector supported by the rule editor, the pipeline differs. Verify query type, evaluation timestamp, expressions, and state preview on your deployed version.

### 8.3. Panel 5% Threshold vs. Evaluator `> 0.05` Condition

When raw ratio = `0.08`:

- Panel Unit Percent (0.0–1.0) → renders **8%**.
- Rule numeric condition `> 0.05` → breaches 5%.
- Accidentally writing `> 5` in the rule because the panel says 5% means the alert **never fires** in normal 0–1 ratios.
- If the query is altered to multiply by 100 (0–100 percent), update the rule to `> 5` or normalize consistently rather than leaving `0.05`.

**Maintain one unit contract between query and rule.** Display unit formatters do not convert numeric scale.

### 8.4. One Small Query Difference Changes Results

Dashboard:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Alert:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Dashboard `$__rate_interval` depends on query context/resolution and may differ from 5 minutes. When windows differ, do not expect identical numbers at every timestamp.

Likewise:

- Dashboard uses `service=~"checkout-api|payment-api"`.
- Rule accidentally hardcodes `service="checkout-api"`.
- Dashboard plots region-level, rule aggregates globally by service.
- Dashboard panel applies a time shift/offset.
- Rule handles missing series differently from the panel.

When reconciling discrepancies, compare **actual PromQL, labels, time range/step, and windows**—not panel titles.

---

## 9. Pending Period: Filtering Out Brief Spikes

### 9.1. Example

Rule evaluates every 1 minute, condition `ratio > 0.05`, pending period 5 minutes.

Hypothetical sequence:

| Minute | Error Ratio | Exceeds 5%? | Assessment |
| --- | ---: | --- | --- |
| 14:00 | 2% | No | Normal |
| 14:01 | 7% | Yes | Enters Pending |
| 14:02 | 8% | Yes | Remains Pending |
| 14:03 | 4% | No | Condition interrupted |
| 14:04 | 9% | Yes | New Pending window |
| 14:05 | 10% | Yes | Not necessarily Firing yet |
| 14:09 | 11% | Yes | Can qualify if continuous per evaluator |

Exact transitions depend on evaluation schedule, pending logic, data state, and version. **Do not interpret "5 minutes" as literally five datapoints or a browser timer**.

### 9.2. Do Not Pick Overly Long Pending Just to Silence Annoyances

- Severe outages may demand rapid paging.
- Noisy metrics may require sustained conditions.
- SLO burn-rate alerts often pair multi-window checks to cut noise better than stretching pending indefinitely.

Pending period is a **trade-off between sensitivity and notification latency**, not a visual attribute of panel color.

### 9.3. Data Drops Mid-Pending

If a query returns No Data/Error while Pending, subsequent state depends on policy and evaluator. Never assume pending "definitely keeps counting" or "definitely resets"; test on your exact version and configuration.

---

## 10. Recovery and Keep Firing For

### 10.1. Why Do Alerts Flap?

An oscillating ratio:

```text
4.9% → 5.1% → 4.8% → 5.2% → 4.7%
```

A naive rule checking `> 5%` without stabilization flips Firing/Normal repeatedly. Notification policies can group and throttle frequency, yet **cannot fix unstable condition semantics**.

### 10.2. Keep Firing For

In supporting Grafana Alerting versions, **keep firing for** holds an alert in firing/recovering state for a defined duration after the condition stops matching to prevent flapping.

Key facts:

- It differs from **pending period** (waiting before firing).
- It differs from **mute timing** (controlling notifications).
- It cannot be replaced by hiding panels.
- Once recovery completes, resolved notifications still depend on configuration/routing.

### 10.3. Hysteresis

A hysteresis design might trigger at 5% and recover at 3%, yet **do not assume Grafana threshold rules offer dual-threshold hysteresis as a universal checkbox**. To implement asymmetric recovery, use supported expressions/state pipelines verified by tests, or source-native rule mechanisms.

### 10.4. Choosing Severity Levels

Do not make every 5% spike a P1 page. Tier severities:

- **Informational:** dashboard marker or non-urgent ticket.
- **Warning:** investigate during business hours.
- **Critical:** significant user impact requiring immediate on-call action.

Severity must reflect user impact, SLOs, traffic, and ownership; **panel yellow/red colors never dictate notification priority**.

---

## 11. No Data, Error, Zero, and Stale Data Are Distinct States

### 11.1. Situation Table

| Query/Evaluation Result | Possible Meaning | Must Not Be Inferred |
| --- | --- | --- |
| Numeric `0` | Observed or computed value 0 | Not equivalent to "no telemetry" |
| Numeric `0.08` | 8% fraction ratio if properly defined | Does not tell duration from one point |
| No Data / empty series | No values to evaluate in scope | Not 0%, not Healthy |
| Query Error / timeout / 403 | Evaluation failed to execute validly | Not "no incident" |
| `Last` value 40 minutes old | Historical data exists, possibly stale | Does not represent current state |
| `NaN` / ±Inf | Non-finite special numeric value | Not a valid measurement for routing |
| One service drops out of label set | Series absent | Does not spawn a normal alert instance for that service automatically |

### 11.2. No Data Policy

Grafana-managed rules offer options when queries return no data or cannot evaluate, depending on version. Those options can yield special states or route to a designated state.

Never claim:

> "If data stops arriving, my alert will definitely page Critical."

That holds only when a matching **rule/policy/telemetry health** setup exists and has been tested.

### 11.3. Query Execution Errors

When Prometheus becomes unreachable, rule queries fail. Decide whether to route a dedicated **data source unavailable** notification at appropriate priority rather than framing query failure as "HTTP 5xx spiked."

**A query-failure alert differs from an application alert.** Annotations/labels/messages must accurately state the failure domain.

### 11.4. One Missing Service Differs from Whole-Query No Data

Suppose a rule returns 100 series and `checkout-api` suddenly vanishes. The rule **still has data** for the other 99 services. A rule-level No Data policy does not necessarily detect **one missing instance**.

Implement **target/service inventory, scrape health, absent-series detection, or telemetry completeness checks** to catch vanished monitoring coverage. Missing-instance handling also depends on Grafana version and instance staleness timers.

### 11.5. Error Counter Instrumentation

An exporter may only emit `http_requests_total{status="500"}` after the first 500 occurs. With zero errors, the numerator **has no series** rather than numeric 0. PromQL division may omit that service.

For error-spike alerts, verify the instrumentation contract. For completeness tables, never coerce missing numerators to 0 without confirming active traffic/health.

### 11.6. Rules Monitoring Observability Itself

Separate at least three monitoring layers:

- **Application health:** error rates, latency, availability.
- **Telemetry health:** scrape `up`, collector dropped spans/logs, query backend health, data freshness.
- **Alert pipeline health:** rule evaluator execution, notification routing, and receiver delivery.

A dashboard covering all three explains why nobody got paged during a user-facing outage.

---

## 12. Low Traffic: High Error Ratios May Not Warrant Waking On-Call

### 12.1. Example: 1 Request, 1 Error

In a 5-minute window:

```text
Total requests = 1
5xx requests   = 1
Error ratio    = 100%
```

The ratio is extreme, yet the sample size is tiny. An unguarded `5xx > 5%` rule pages on a single failed request.

### 12.2. Example: 2,000 Requests, 160 Errors

```text
Total requests = 2000
5xx requests   = 160
Error ratio    = 8%
```

User impact is vastly larger and likely page-worthy depending on service tier and SLO.

### 12.3. Minimum Traffic Conditions

A rule can require:

- Error ratio > 5%.
- Traffic > defined floor.
- Sustained over required duration.
- Reliable telemetry.

Illustrative PromQL returning **services with ratio > 5% and traffic rate > 1 req/s**:

```promql
(
  sum by (service) (
    rate(http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  )
) > 0.05
and on (service)
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
) > 1
```

**Limitations:**

- This illustrates **PromQL vector matching**, not a complete rule definition.
- Comparisons without `bool` preserve matching series values rather than yielding Boolean 1.
- If the numerator lacks series due to instrumentation, the expression omits that service.
- A zero-traffic service is not automatically Healthy; if traffic is expected, alert on missing traffic separately.
- `1 req/s` and `5%` are illustrative; choose thresholds from real impact and SLOs.
- With extra labels like region/route, aggregate at matching granularity before vector matching.

### 12.4. Do Not Merely Raise Thresholds to Cut Noise

Bumping 5% to 20% hides severe outages. Address **volume, window, pending, segmentation, missing data, and notification grouping** before weakening user-impact thresholds.

---

## 13. Multi-Dimensionality and Labels: One Rule Can Spawn Many Alert Instances

### 13.1. Per-Service Expression

Query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

May return:

| service | Error Ratio |
| --- | ---: |
| checkout-api | 0.08 |
| payment-api | 0.01 |
| catalog-api | 0.07 |

A multi-dimensional rule creates **one alert instance per label set** when configured in the evaluator. Condition `> 0.05` fires for `checkout` and `catalog`, not `payment`.

### 13.2. Label Sets Define Alert Instance Identity

Labels can include:

```text
alertname   = HighHttp5xxRatio
service     = checkout-api
environment = prod
severity    = critical
team        = checkout
```

Stable labels power:

- Alert instance identity.
- Grouping.
- Routing.
- Deduplication.
- Silence/mute selectors.
- Context display in notifications.

### 13.3. Beware High Cardinality

Never carelessly add:

- `request_id`.
- `trace_id`.
- `user_id`.
- Dynamic URL paths carrying order IDs.
- Per-evaluation timestamps.

Labels changing per request create **massive numbers of alert instances**, overloading evaluators and notification backends.

Dynamic details like current error count, timestamps, log samples, and trace links belong in **annotations/description** or runbook context, never identity labels.

### 13.4. Keeping Unnecessary Labels Also Creates Noise

If a rule emits one alert per `(service,pod,status)`, a single outage fires dozens of notifications. Pick the actionable unit:

- Page per service?
- Page per region?
- Ticket per pod?
- Incident per dependency?

Aggregating `sum by(service)` suits service-level paging, while dashboards still allow pod/status drill-down.

### 13.5. Losing the `service` Label Through Aggregation

```promql
sum(rate(http_requests_total{environment="prod",status=~"5.."}[5m]))
```

This strips the `service` dimension. If the rule creates one aggregate alert while receivers route by `team/service`, you cannot recover the exact failing service from a global sum.

Never hardcode `team=checkout` on a sum covering multiple services.

---

## 14. Notification Policies Differ from Alert Rule Logic

### 14.1. Rules Answer "When Is Something Abnormal?"

Example:

```text
name: HighHttp5xxRatio
query: 5xx ratio by service
condition: ratio > 0.05
pending: 5 minutes
labels: environment,service,severity,team
```

### 14.2. Policies Answer "Where Should It Go?"

Conceptual example:

```text
if severity=critical and team=checkout
    route → checkout-oncall
if severity=critical and team=payments
    route → payments-oncall
otherwise
    route → default-monitoring
```

This is **illustrative logic**, not importable Grafana notification policy syntax. Verify policy tree structure, matchers, contact points, and matching order on your deployed version.

### 14.3. Contact Points

Contact points define delivery targets:

- Email.
- Chat/on-call integrations.
- Paging/incident platforms.
- Policy-compliant webhooks.
- Other providers supported by your Grafana setup.

A Firing rule fails to reach the right person if policies miss labels or contact points are broken. Run authorized **test notifications** in staging or per operational workflow.

### 14.4. Grouping

Grouping bundles related alert instances into fewer notifications to curb noise.

For example, 50 failing checkout pods group by `service/team`. Yet overly broad grouping lumps unrelated services or severities together, hiding priority.

Group by **remediation ownership unit**, not purely to minimize message count.

### 14.5. Group Wait, Group Interval, Repeat Interval

Notification pipeline timing controls include:

- **Group wait:** waits to batch initial alerts before sending the first message.
- **Group interval:** controls update frequency within an active group.
- **Repeat interval:** reminder interval for persistently firing alerts per policy.

Exact mechanics depend on your notification system/Alertmanager integration. These differ entirely from **evaluation interval** and **pending period** on rules. Never cite repeat interval to explain whether a rule breached threshold.

---

## 15. Silences, Mute Timings, and Pause Are Not Equivalent

### 15.1. Silence

A time-bounded silence using label matchers blocks notifications for matching alerts, commonly during planned maintenance or active mitigation. It **does not turn errors into healthy**.

### 15.2. Mute Timing

A policy can apply a recurring mute schedule (e.g., off-hours for warnings). Rules keep evaluating while notifications stay suppressed per schedule.

### 15.3. Pausing Rule Evaluation

Pausing/disabling a rule—when applied—acts differently: the evaluator **stops updating state normally** for that rule. Do not use pause as a routine noise-suppression tool if you still need condition tracking during maintenance.

### 15.4. Hiding Panels or Annotations

Hiding a panel, turning off annotation queries, or changing threshold colors **never silences an independent alert rule**. Operators must go to alerting/routing to apply controlled silences/mutes/pauses.

### 15.5. Always Record Who, Why, and Until When

Well-run alerting records:

- Reason for silence/mute.
- Owner.
- Start/end timestamps.
- Matched label scope.
- Ticket/change ID if applicable.
- Post-maintenance check that notifications resumed.

Overly broad or non-expiring silences can mask real future outages.

---

## 16. SLI/SLO Metrics and Designing Meaningful Alerts

### 16.1. Visual Thresholds vs. Service Objectives

A p95 latency panel might turn red above 500 ms. Should the alert page whenever p95 > 500 ms for one minute? That depends on:

- User impact.
- Exact SLI/SLO definition.
- Traffic volume.
- Breach duration.
- Distribution and histogram availability.
- On-call actionability.

Not every **visual cue threshold** on a dashboard is an **urgent paging threshold**.

### 16.2. Error Budget Burn Rate

Suppose availability SLO is **99.9%**; per the defined error model, the error budget fraction is:

\[
b = 1-0.999=0.001
\]

With observed error ratio `0.012` (1.2%) over a window:

\[
\text{burn rate}=\frac{0.012}{0.001}=12
\]

In that measurement model, error budget is burning 12x faster than the sustainable average rate. This is a **numeric quantity** for alert logic, not an arbitrary percent display format.

### 16.3. Why Multi-Window Checks Help

SLO alerting strategies can pair long and short windows simultaneously to avoid:

- Paging on harmless few-second bursts.
- Reacting too slowly to severe ongoing outages.
- Equating minor blips with broad user impact.

Thresholds and windows must align with SLOs, org policies, and data; never copy formulas without checking sample sizes and metric semantics.

### 16.4. Dashboards Provide Strategic Visibility

Dashboards can present:

- Error ratios across multiple windows.
- Remaining error budget.
- Burn rate.
- Traffic.
- Latency distribution.
- Deploy annotations.
- Links to logs/traces.

Alert rules focus strictly on **actionable conditions**, not emitting pages for every fluctuation visible on dashboards.

---

## 17. Metrics, Logs, and Traces Do Not Share Identical Alerting Capabilities

### 17.1. Prometheus Metrics

Time series metrics suit alerts for:

- HTTP error ratios.
- Request latency/histogram thresholds.
- CPU/memory/disk saturation.
- Queue backlog.
- Availability/`up`.
- Error budget burn.
- Scrape freshness/telemetry health.

For instance, `container_memory_working_set_bytes` requires clear resource limits/working-set semantics. A "memory high" alert shouldn't compare raw bytes against one arbitrary constant for every container.

### 17.2. Loki Logs

Loki can produce numeric signals from log queries, e.g., count of `"timeout"` log lines over 5 minutes by service:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

When data source and alerting evaluator support such metric queries, rules can alert on these counts.

**Important limitations:**

- Measures **matching log lines**, not necessarily failing HTTP requests.
- One request can emit multiple log lines.
- Log sampling/drops/rate limiting alter populations.
- Log ingestion can lag.
- Specific error searches need tight filters to avoid unrelated matches.

When the SLI is request failure rate, prefer request-population metrics/counters when available.

### 17.3. Tempo Traces

Tempo excels at tracing request paths and slow spans. However, sampled/retained traces do not form a complete time series across all requests.

Tracing-based alerting normally relies on **span metrics/service-graph metrics or aggregated signals** emitted by pipelines, evaluating rules on those metrics. Never assume direct trace search queries in Explore make reliable alerts out of the box.

### 17.4. SQL and Other Sources

Dashboards can query SQL for queue depth or business events. Yet not every SQL data source/plugin supports **server-side alerting**; verify rule-editor support, permissions, query cost, and cadence. A query running in a panel **is not guaranteed** to run inside Grafana-managed alert rules.

### 17.5. Never Alert Off a Pretty Display Join

A Table joining Prometheus `request_rate` with SQL inventory and Loki log counts helps human triage. If that join happens via panel transformations, the alert evaluator will not replay it automatically.

To alert across multiple sources:

1. Verify backend evaluation support for required queries/expressions.
2. Standardize labels, units, and time windows.
3. Choose a reliable aggregation source/layer.
4. Account for volume, missing data, and partial failures.
5. Test the rule evaluator independently.

---

## 18. A Panel Is Not a Clone of an Alert Rule

### 18.1. Common Divergences

| Aspect | Dashboard | Alert Rule |
| --- | --- | --- |
| **Time range** | Viewer picks Last 6h or custom | Fixed evaluation time/window per rule |
| **Query step** | Optimized for pixels/max data points | Governed by evaluator/source |
| **Template variables** | `$service`, `$region`, All/multi | Does not inherit user selections by default |
| **Filters** | Can live in queries or transformations | Must exist inside rule queries/expressions |
| **Reduce** | Panel Last, Mean, Max | Evaluator Reduce configured explicitly |
| **Unit** | Formatter like Percent 0–1 | Numeric comparison on raw values |
| **Thresholds** | Colors | Evaluation logic/conditions |
| **No Data** | Panel display message | Explicit alerting state/policy |
| **Annotations** | Deploy/event markers | Rule annotations are notification metadata |
| **Permissions** | Dashboard/data source view rights | Rule/evaluator/data source/service rights |
| **Refresh** | Viewer UI cadence | Evaluation schedule |
| **Data links** | Clickable triage links | Notification/runbook/dashboard links configured explicitly |

### 18.2. Pixel Resolution Can Mislead Viewers

A Last 30 days dashboard downsamples data to fewer points. A multi-minute spike may smooth out or disappear depending on step/zoom. Meanwhile, a 1-minute alert rule fired at that spike.

Never cite a downsampled screenshot to claim a rule fired falsely. Inspect **queries at evaluation time, raw samples, and state history**.

### 18.3. Last (Not Null) and Stale Data

Stat panels can show `Last (not null) = 0.01` from 40 minutes ago in green while the alert rule sits in No Data/Error or fires due to lost scraping.

Dashboards should surface freshness and source; never call a system "healthy" just because Stat retains a stale green value.

### 18.4. Transformations Do Not Replay in the Evaluator

A panel with:

```text
Query A: errors/s from Prometheus
Query B: requests/s from Prometheus
Transformations:
  Join by field
  Add field from calculation: A/B
  Convert field type / Sort / Filter
Field options:
  Unit = Percent (0.0–1.0)
  Red threshold = 0.05
```

You cannot expect an alert rule created from this panel to replay **Join by field + Add field from calculation** identically. Write queries or **server-side expressions** supported by Grafana Alerting and test evaluator output.

### 18.5. Linking Rules to Panels Does Not Merge Responsibilities

Grafana may allow linking rules to dashboards/panels for navigation. That speeds up triage, **without creating bidirectional synchronization between panel thresholds/queries and alert rules**.

Change reviews must check both dashboard and alert rule whenever metric definitions change.

---

## 19. Template Variables: Great for Dashboards, Risky for Alert Inference

### 19.1. Dashboard Variables

Example dashboard:

```text
environment = prod
service     = checkout-api
region      = All
```

Viewers switch `service` freely. Alert rules cannot depend on whoever happens to have a dashboard open and what they selected to decide whether to page.

### 19.2. Multi-Dimensional Rules Instead of Viewer Variables

Instead of `service="$service"` tied to a dropdown, write a PromQL query returning all alertable services with `sum by(service)` and corresponding labels.

The evaluator generates alert instances per label set, and notification policies route by `team`/`service`.

### 19.3. Fixed Scopes or Explicit Conventions

If environments require distinct alert policies, maintain separate per-environment rules or query prod/staging with explicit labels and routing.

Never let a dashboard `environment=All` variable cause a rule to page production on-call over staging data.

### 19.4. Dynamic Labels Must Stay Stable

`service` is a stable identity; putting `current_ratio=0.0813` in a label changes identity every evaluation, breaking deduplication and spawning endless alert instances. Time-varying values belong in numeric values/annotations, never identity labels.

---

## 20. From Firing to Incident: Human Responsibility

### 20.1. What Makes a Good Notification?

Illustrative message:

```text
Severity: critical
Service: checkout-api
Environment: prod
Signal: HTTP 5xx error ratio
Observed: 8.1% over 5m
Threshold: >5%
Pending: 5m
Started firing: 14:07 UTC+07
Dashboard: service-details URL
Runbook: high-http-5xx runbook URL
Owner: checkout-oncall
```

**This is an illustrative payload.** Live values/timestamps must come from the evaluator and real data; never hardcode dynamic figures into static labels.

### 20.2. Runbooks

A helpful runbook includes:

1. How to confirm the alert isn't a telemetry glitch.
2. Queries/links to inspect 5xx by service/region/route.
3. How to check nearby deploy annotations.
4. How to locate relevant Loki logs.
5. How to open Tempo traces when trace IDs exist.
6. Known failure-prone dependencies.
7. Authorized rollback/mitigation procedures.
8. Escalation contacts and owners.
9. Criteria for verifying recovery.
10. How to document evidence/incident timelines.

### 20.3. Alerts Can Be Accurate Yet Unactionable

An alert `CPU > 50%` across every pod floods on-call with hundreds of messages lacking user-impact clarity. A clean CPU chart does not define an **actionable incident**.

Ask:

- Is there user impact?
- Is there an immediate concrete action to take?
- Does the recipient have enough context to act?
- Is the condition triggered by normal traffic/autoscaling/deploys?
- Does an owner maintain the alert's signal quality?

### 20.4. Acknowledgement Is Not Resolution

Someone acknowledging an alert means **investigation/ownership has started**, not that the error ratio recovered. Alerting systems and incident management platforms maintain separate lifecycles/states.

---

## 21. Designing Permissions, Ownership, and Provisioning

### 21.1. Separation of Permissions

A user might:

- View dashboards without editing alert rules.
- View alert states without modifying notification policies.
- Administer contact points without querying every tenant's data source.
- Read Loki logs without reading Tempo traces.
- Edit panel thresholds without changing paging policies.

Seeing green/red on a panel never implies permission to create/modify alerts.

### 21.2. Sensitive Data in Labels/Annotations

Labels/notification payloads can expose:

- Internal service names.
- Customer/tenant IDs.
- Internal paths.
- Incident URLs.
- Trace IDs.
- Log snippets with personal info.

Never embed API tokens, secrets, or raw log bodies in alert labels/URLs. External notification receivers and third-party integrations must adhere to security policies.

### 21.3. Alert Rules as Code

When using IaC/provisioning:

- Manage rule definitions, folders, evaluation groups, contact points, policies, and mute timings via supported mechanisms.
- Keep data source UIDs/receiver IDs accurate per environment.
- Review query expressions and rule labels.
- Test policy matchers, grouping, and contact points with authorized staging permissions.
- Document changelog/owner/runbook.
- Never commit secrets to Git/dashboard JSON.

### 21.4. Do Not Invent Provisioning Schemas

Internal design spec example:

```yaml
alert_contract:
  id: high-http-5xx-ratio
  owner_team: checkout
  environment: prod
  signal: http_5xx_ratio
  unit: fraction
  query_window: 5m
  condition: value > 0.05
  evaluation_interval: 1m
  pending: 5m
  no_data_policy: investigate_separately
  severity: critical
  notification_route: checkout-oncall
  runbook: internal/service-5xx
```

**This is an illustrative design document, not an importable Grafana Alerting provisioning file.** When deploying, use the exact schema for your Grafana version/edition and installed plugins; prefer building in the UI or official templates and then exporting/reviewing.

### 21.5. Promoting Across Environments Requires Checking Three Places

When promoting staging → production:

1. **Query/data source UID** and labels (environment/team).
2. **Rule evaluator/evaluation group** and enabled status.
3. **Notification routing/contact points** targeting production teams without accidental staging pages.

Importing a dashboard alone never guarantees alerting pipelines came along.

---

## 22. Testing Alerting Differs from Testing Panels

### 22.1. Testing Panels

A panel displays properly when:

- Queries return valid data frames.
- Time range/variables/labels match intent.
- Units/threshold colors match scale.
- No Data is not mistaken for zero.
- Drill-down links work accurately.
- Annotations match event/time.

### 22.2. Testing Rules

Rules must verify:

- Evaluation query returns expected values.
- Threshold matches numeric scale.
- Pending/recovery behave as designed.
- Multiple label sets generate expected alert instances.
- No Data/Error policies behave sensibly.
- Missing services/series have dedicated monitoring where critical.
- Rule is enabled and evaluator runs.
- State transition history is verifiable.

### 22.3. Testing Notifications

Independently of rules, verify:

- Routes match labels to the right team.
- Severity maps to the right channel.
- Grouping preserves required context.
- Mutes/silences apply strictly to intended scope.
- Contact points deliver successfully.
- Repeat/resolved notifications match policy.
- On-call can open runbook/dashboard links.
- Target permissions/tenancy hold when links are clicked.

### 22.4. Test Case Matrix

| ID | Input / Situation | Expectation to Verify |
| --- | --- | --- |
| T01 | Raw ratio 0.08, rule threshold 0.05 | Rule detects > 5% breach |
| T02 | Panel Unit changed from fraction-percent to percent-number | Rule condition does not silently change if query unchanged |
| T03 | Brief ratio spike then normal | Pending suppresses transient noise per design |
| T04 | Ratio breaches threshold long enough | Rule transitions to Firing |
| T05 | Ratio oscillates around threshold | Recovery/flapping policy behaves cleanly |
| T06 | 1 request with 1 error | Low-traffic floor/policy applies |
| T07 | Query returns numeric 0 | Not mistaken for No Data |
| T08 | Query returns no series | Clear No Data/missing policy |
| T09 | Data source 403/timeout | Error separated from healthy app |
| T10 | One service drops series, 99 remain | Telemetry completeness check catches it |
| T11 | Rule returns multiple service labels | Correct instances and receivers |
| T12 | Prod fails while staging normal | Environments stay isolated |
| T13 | Dashboard variable `service=All` | Rule stays independent of dropdown |
| T14 | Panel computes ratio via Transformations | Rule uses explicit backend expression |
| T15 | Panel Last 24h, rule 5m window | Do not expect identical numbers across windows |
| T16 | Alert Firing under active silence | Rule stays Firing, notifications suppressed per policy |
| T17 | Alert Firing fails to reach on-call | Check routing/contact point, not only query |
| T18 | Alert resolved | Recovery and resolved notification match policy |
| T19 | Dashboard imported to prod | Alert rules not forgotten |
| T20 | Data source UID changed | Affected rules/receivers re-tested |
| T21 | Added `request_id` label to rule | High-cardinality risk flagged |
| T22 | Log count increases while request ratio flat | Log lines distinguished from requests |
| T23 | Tempo trace missing | Check sampling/retention/permissions |
| T24 | Alert evaluator fails | Monitoring exists for alerting pipeline itself |

---

## 23. Lab Workflow 1 — From Panel Threshold to Verified Alert Rule

### Context

A dashboard has Time series `HTTP 5xx ratio` turning red when raw `> 0.05`. Goal: establish a production-grade alert following organizational workflow.

### Step 1 — Document SLI Contract

```text
Metric: http_requests_total counter
Numerator: status 5xx
Denominator: all HTTP responses in same population
Scope: environment=prod
Dimension: service
Output unit: fraction 0–1
Window: 5m
```

Never proceed solely because a panel is titled "Error rate." Ratio differs from errors/second.

### Step 2 — Verify Source in Explore

Run PromQL for numerator, denominator, and ratio independently; verify labels, traffic volume, counter resets, zero-traffic, and missing series. Confirm Query/Range context.

### Step 3 — Define Actionable Conditions

Illustrative example:

```text
Ratio > 0.05
Traffic > 1 request/s
Sustained for 5m
Environment=prod
```

Define missing-source behavior and severity per SLO/owner. Never treat illustrative thresholds as universal standards.

### Step 4 — Create Rule in the Right Engine

Decide Grafana-managed vs. data-source-managed. Build query/expressions per engine docs. Preview condition against live/test data.

### Step 5 — Configure Evaluation Lifecycle

Select evaluation interval, pending period, recovery/keep firing, and No Data/Error policies.

### Step 6 — Set Labels and Annotations

Example:

```text
Labels:
  environment=prod
  service=<matching series label value>
  severity=critical
  team=<stable assigned owner>

Annotations:
  summary="HTTP 5xx ratio elevated for checkout-api"
  description="Check traffic, recent deploys and dependencies"
  runbook_url=<internal runbook>
```

This is **conceptual**, not literal templating syntax. When configuring rules, use the exact template syntax and data context supported by your evaluator.

### Step 7 — Routing and Contact Point

Bind notification policies by team/severity, configure environment-appropriate contact points, and test through authorized channels.

### Step 8 — Verify Firing and Delivery

Separate these milestones:

- Rule condition breached.
- Pending.
- Firing.
- Notification dispatched.
- On-call received.
- Incident acked/triaged.
- Recovery.

One milestone succeeding does not prove all subsequent milestones succeeded.

### Step 9 — Test No Data and Recovery

Test empty queries, data source errors, and falling ratios. Never induce real production outages unless authorized; use staging/test inputs or query previews.

### Step 10 — Record Ownership and Version Control

Document rule owner, query, thresholds, conditions, dashboard/runbook links, contact points, and review cadence. Align panel titles/descriptions so viewers do not misread discrepancies.

---

## 24. Lab Workflow 2 — Reconciling Dashboard vs. Alert Evaluator

### Hypothetical Data

- Dashboard Stat shows `3.8%`.
- Alert rule shows `8.1%`, Firing.

### Investigation Steps

1. Lock matching **service, environment, region**.
2. Lock matching **evaluation timestamp**.
3. Compare query expressions and raw values on both sides.
4. Check panel time range, step, and `$__rate_interval`.
5. Check dashboard Stat Reduce (Last/Mean/Max) and freshness.
6. Check alert Reduce/Math/Threshold expressions.
7. Compare labels/aggregations.
8. Check No Data/Keep firing/pending states.
9. Check whether the rule stays Firing during recovery while current values fell.
10. Inspect notifications and rule state separately.

### Example Root Finding

- Panel Last 1h took **Mean** = 3.8%.
- Rule evaluated **5m** ratio = 8.1%.
- Both numbers are right for **different windows**.

Never alter notification policies just to "match panel color"; verify whether both measure the same semantics first.

---

## 25. Lab Workflow 3 — Separating No Data from OK

### Situation

`payment-api` stops reporting `http_requests_total` for 10 minutes. Dashboard uses Last (not null), still displaying 0.7% from 20 minutes ago.

### Questions

1. Is current error ratio actually 0.7%?
2. Does the ratio rule still see series for payment?
3. What do `up` or target discovery show?
4. Does the rule report No Data, or merely drop one instance?
5. Is there a dedicated alert for scrape/telemetry completeness?
6. Might users mistake green Stat color for current health?

### Resolution

- Check latest sample timestamp and scrape status.
- Never coerce missing data to 0% errors.
- Configure dashboards to surface age/freshness/No Data.
- Design scoped telemetry-health alerts.
- Verify rules and notifications independently.

---

## 26. Lab Workflow 4 — Notifications Muted While Rule Is Firing

### Situation

A production rule is Firing, yet zero pages arrived for 30 minutes.

### Workflow

1. Check rule state and last evaluation timestamp.
2. Check notification policy matchers.
3. Check grouping and group wait/interval.
4. Check active mute timings/silences.
5. Check contact points and delivery attempts/history.
6. Confirm receiver is the production team, not staging.
7. Check incident/on-call provider if integrated.
8. Run a policy-compliant test notification.
9. Document root cause in incident review.

**Never conclude "Grafana stopped evaluating alerts" solely from missing messages.** The evaluator may be running normally while the notification pipeline suppresses or fails delivery.

---

## 27. Lab Workflow 5 — Using Logs and Traces to Investigate Post-Alert

### Context

`checkout-api` 5xx rule Fires at 14:07 UTC+07.

### Steps

1. Open the detail dashboard via the alert link.
2. Set an absolute time range spanning before and after 14:07.
3. Compare traffic/5xx/latency by service/region.
4. Inspect deploy annotations around 14:00.
5. Open Explore Loki in the same scope; search error logs.
6. From a log carrying `trace_id`, open the matching Tempo trace.
7. Check dependency wait times, retries, and downstream status.
8. Record evidence and hypotheses; never treat a deploy annotation as automatic root cause.
9. Mitigate per runbook/authorized access.
10. Verify rule recovery and actual metric impact before closing the incident.

### LogQL Example

```logql
{environment="prod",service="checkout-api"}
|= "timeout"
```

This is an illustrative selector/filter; production requires exact labels, parsing, and security controls.

---

## 28. Case Study 1 — Red Panel Yet Nobody Notified

### Symptom

Dashboard shows `8%` with red threshold at 5%, yet no notification reached `checkout-oncall`.

### Hypotheses

- No alert rule created yet.
- Rule disabled/paused.
- Rule query/condition differs from panel.
- Rule still Pending, not Firing.
- Notification policy does not match.
- Active mute/silence.
- Contact point failing.
- Rule runs in another backend and routes elsewhere.

### Layered Investigation

1. **Visualization:** raw value, Unit, threshold.
2. **Rule catalog:** does a rule exist with matching SLI/scope?
3. **Evaluation:** condition, pending, state, No Data/Error.
4. **Routing:** do labels match a notification policy?
5. **Delivery:** did the contact point send cleanly?
6. **Operations:** did the on-call provider receive/ack?

### Sample Conclusion

"Dashboard threshold is rendering accurately for display, yet no matching alert rule/route exists. Red color does not dispatch notifications."

---

## 29. Case Study 2 — Alert Firing While Dashboard Stays Green

### Symptom

`HighHttp5xxRatio` Firing while `checkout-api` Stat panel shows 1.2% in green.

### Investigation Data

- Rule query uses 5-minute ratio.
- Dashboard Stat uses 1-hour Mean of time series.
- A 10-minute spike reached 12%, while the 1-hour average stayed 1.2%.
- Rule uses keep firing for to avoid flapping.

### Conclusion

Both reflect different calculations/states. Actions:

- Compare using identical query time/window.
- Inspect state transitions and keep firing.
- Never lower rule thresholds just because Stat averages look low.
- Add a 5m ratio panel so viewers understand the alert.

---

## 30. Case Study 3 — Alert Noise from Missing Traffic Floor

### Symptom

A low-traffic service gets `1/1` failed request in 5 minutes, producing a 100% ratio and paging critical.

### Diagnosis

- Numerator/denominator math is correct.
- Sample size is tiny.
- Rule lacks a traffic floor or adequate pending period.
- Severity not tiered by user impact.

### Improvements

- Require minimum traffic/request count.
- Re-evaluate window and pending period.
- Align with SLOs and error budgets.
- Never coerce 100% to 0 just to silence alerts.
- Maintain separate monitoring for services expected to carry traffic that drop to zero requests.

---

## 31. Case Study 4 — One Service Loses Telemetry While Alert Table Still Has Data

### Symptom

Multi-dimensional rule keeps 50 services, yet `payment-api` vanishes because scraping broke. Zero application alerts fire for payment.

### Diagnosis

- Query is not globally empty.
- Payment series disappeared from the vector.
- Rule-level No Data does not automatically flag one missing instance.
- Dashboard variables populated from live metrics also drop payment from dropdowns.

### Mitigation

- Maintain an expected service inventory/deployment catalog.
- Monitor `up` and target discovery.
- Build reliable telemetry-completeness/absent-series alerts.
- Never read "no alert for payment" as payment being healthy.
- Verify missing-instance expiration behavior in your Grafana version.

---

## 32. Case Study 5 — Misrouted to Wrong Team Because of `team` Label

### Context

Alert `HighHttp5xxRatio` sets `team=checkout` while querying across all services. Notification policy routes every alert instance to `checkout-oncall`.

### Problem

When `payment-api` errors spike, the checkout team gets paged despite not owning payment. A hardcoded label breaks **routing logic**, not visual thresholds.

### Fix

- Preserve `service`/`environment` identity.
- Map ownership from a stable source or verified lookup.
- Split rules by team/scope where appropriate.
- Test one service per team before rollout.
- Never derive owner from display names or UI transformations missing in the evaluator.

---

## 33. Case Study 6 — Panel Color Changed Without Changing Rule

### Context

To make dashboards less red, someone bumps the panel threshold from raw 0.05 to 0.10. Rule stays `> 0.05`.

### Consequence

- At 8%, the panel appears yellow or green depending on bands.
- Rule still evaluates `> 5%` and Fires.
- Viewers assume the alert is "buggy."

### Improvement

- Document **display thresholds** vs. **paging thresholds** and their purposes.
- If kept in sync, govern changes across both dashboard and alert rule in review.
- Never copy `5`/`10` blindly across differing query scales.
- Re-test raw data and rule previews after every edit.

---

## 34. Case Study 7 — Silencing Notifications Mistaken for Fixing the Bug

### Context

A team adds a silence during maintenance. The alert keeps Firing without sending notifications. After maintenance, they forget to expire the silence.

### Risk

Future real incidents matching those labels also get suppressed silently.

### Fix

- Use tight label scopes and explicit expiry.
- Record owner/reason/change ID.
- Inspect alert state after maintenance.
- Confirm notification routing resumed.
- Never interpret silence (no messages) as system health.

---

## 35. Case Study 8 — Loki Log Count Misused as Request Failure Ratio

### Context

A rule divides LogQL `"timeout"` line count by Prometheus HTTP request rate over 5 minutes.

### Bug

- Numerator is **log line count** in 5 minutes.
- Denominator is **requests/second**.
- Incompatible units.
- One request can write multiple log lines.
- Logs may be sampled/dropped.
- Windows and ingestion timing differ.

### Fix

- Use metrics/counters measuring the same request population.
- If alerting on log volume, name and unit it accurately as **timeout log count in 5m**.
- For request-level errors from logs, enforce request IDs and deduplication.
- Never use Table joins/transformations to mask unit mismatches.

---

## 36. Case Study 9 — Tracing Aids Investigation but Is Not a Complete Alert Source

### Context

An engineer spots a Tempo trace with a 2-second DB span and proposes paging if "any trace > 2 seconds."

### Problem

- Traces may be sampled.
- One trace does not represent the latency distribution across all requests.
- Tempo search queries differ in retention/cost from metrics.
- Rare outliers can be slow while overall SLO remains healthy.
- Span duration differs from total request duration.

### Improvement

- To alert on latency distributions, use histograms/span metrics.
- Evaluate p95/p99, volume, SLO, and multiple windows.
- Keep Tempo links inside alerts to inspect slow examples.
- Never claim one sampled trace proves the whole service is slow.

---

## 37. Case Study 10 — Rule Promoted to Production Yet Contact Point Still Points to Staging

### Context

Dashboard and Grafana-managed rule are imported into production. Queries point to prod Prometheus, yet notification policies still route to staging channels.

### Symptom

Rule Fires properly in UI; prod on-call gets nothing while staging channel receives pages.

### Diagnosis

1. Check data source UID in the rule.
2. Check environment, team, and severity labels.
3. Check policy tree and route matchers.
4. Check contact point IDs and credentials.
5. Check mute timings/silences.
6. Run an environment-safe delivery test.
7. Compare deployment/provisioning diffs.

### Lesson

**Alert evaluation and notification routing must be deployed, tested, and governed as two halves of one system**, not just copying dashboard JSON.

---

## 38. Self-Check Questions

### Question 1 — Threshold

A Time series turns red when ratio > 5%.

**Ask:** Does this prove Grafana has an alert rule and sent a notification?

### Question 2 — Annotations

A dashboard has annotation "Deployment at 14:00".

**Ask:** Does this annotation open an incident automatically or only provide context?

### Question 3 — State vs. Display

A Stat panel displays `Critical` via Value mapping for code 2.

**Ask:** Can this be treated as an alert state Firing?

### Question 4 — Firing Rule

Grafana Alerting shows Firing, yet no email arrived.

**Ask:** Which layers downstream of the evaluator should you inspect?

### Question 5 — Units

Query returns fraction `0.08`; panel displays 8%.

**Ask:** If the rule should page above 5% without changing the query, should numeric threshold be `0.05` or `5`?

### Question 6 — Pending

Ratio exceeds 5% for one minute then drops. Rule pending is 5 minutes.

**Ask:** Must it fire?

### Question 7 — Keep Firing

Condition just dropped below threshold yet the alert has not flipped to Normal.

**Ask:** What configuration besides a buggy query could explain this?

### Question 8 — No Data

Query returns an empty vector.

**Ask:** Should it display/evaluate as 0% ratio?

### Question 9 — Missing One Service

A multi-dimensional rule has 99 remaining series while one service vanishes.

**Ask:** Will the rule definitely raise global No Data?

### Question 10 — Dashboard Variables

User picks `service=All` on a dashboard.

**Ask:** Should the rule evaluator depend on viewer selections?

### Question 11 — Transformations

A panel uses Join by field then Add field from calculation to compute a ratio.

**Ask:** Can an alert rule reuse that calculation automatically?

### Question 12 — Rate Window

Dashboard uses `$__rate_interval`, rule uses `[5m]`.

**Ask:** Why can both numbers differ?

### Question 13 — Low Traffic

One request with one error produces 100% ratio.

**Ask:** Should it always page Critical? What else must be checked?

### Question 14 — Notification Routing

A rule sets label `team=payments`.

**Ask:** Which component decides to route it to `payments-oncall`?

### Question 15 — Severity

A panel threshold is red.

**Ask:** Does that automatically assign `severity=critical` on the alert?

### Question 16 — Alert Labels

A designer adds `request_id` to labels of every alert.

**Ask:** What is the risk?

### Question 17 — Silence

A silence blocks notifications for `checkout-api`.

**Ask:** Does the rule automatically turn Normal?

### Question 18 — Pause

Hiding a panel from a dashboard.

**Ask:** Does the backend rule stop automatically?

### Question 19 — Data-Source-Managed

A rule is evaluated by Prometheus/Mimir ruler.

**Ask:** Does Grafana displaying this rule mean evaluation moved into Grafana?

### Question 20 — Loki

LogQL `count_over_time` returns 50.

**Ask:** Can 50 be called failed HTTP requests?

### Question 21 — Tempo

One sampled trace shows a slow span.

**Ask:** Is that enough to conclude service-wide p95 breached SLO?

### Question 22 — SLO

SLO is 99.9%, observed error ratio is 1.2%.

**Ask:** What is the example burn rate?

### Question 23 — Freshness

Dashboard Stat Last (not null) shows 1% from 40 minutes ago.

**Ask:** Does that value prove the system is healthy right now?

### Question 24 — Deployment

An annotation appears before a 5xx spike.

**Ask:** Is that sufficient proof the deployment caused the error?

### Question 25 — Evaluation vs. Notification

Alert condition entered Firing, yet group wait has not elapsed.

**Ask:** Why hasn't a notification appeared yet?

### Question 26 — Contact Point

A route matches the right labels, yet the webhook contact point fails.

**Ask:** What needs fixing?

### Question 27 — Duplicate Rules

Identical conditions exist in both Grafana-managed and Prometheus-managed rules.

**Ask:** What is the danger?

### Question 28 — Incident

Someone acknowledged the alert in an incident platform.

**Ask:** Does that make the error ratio recover on its own?

### Question 29 — SQL

A SQL panel query works in the browser.

**Ask:** Can you assume that plugin supports Grafana-managed alert evaluation?

### Question 30 — Production Provisioning

Dashboard imported to production yet receivers still point to staging.

**Ask:** Which components must be checked?

### Question 31 — Mute Timing

Warnings are muted outside business hours.

**Ask:** Does the rule stop evaluating?

### Question 32 — Alerting Health

An application alert does not fire when Prometheus is unreachable.

**Ask:** Besides application rules, what class of alerts should be designed?

---

## 39. Reference Answers

1. **No.** That is display threshold coloring; it proves neither evaluator nor delivery.
2. Annotations provide **temporal context**, not automatic incident creation.
3. No. Value-mapping text is not equivalent to a Firing alert instance.
4. Inspect notification policy matching, grouping/timings, silences/mute timings, contact points, delivery errors, and on-call providers.
5. Compare raw fraction `0.08 > 0.05`. Threshold `5` has the wrong scale when queries return 0–1.
6. No. Pending requires the breach to persist long enough per evaluation semantics.
7. Could be **keep firing for/recovering**, state transition lag, or data handling; check rule config/history.
8. No. An empty vector is **missing data**; use proper No Data policies and telemetry checks.
9. Not necessarily. The query still holds 99 series; track missing instances/expected inventory explicitly.
10. No. Rules need server-side queries/labels/scope independent of viewer selections.
11. Not by default. Replicate with evaluator-supported rule queries/expressions.
12. Rate window, evaluation/step, and time range may differ, producing different numbers.
13. Not by default. Consider volume, user impact, pending, SLO, and low-traffic rules.
14. Notification policies/contact points match by labels, not panel colors.
15. No. Severity is a configured rule/policy label and routing classification.
16. High cardinality, constantly changing identities, spawning excessive alert instances and notification noise.
17. No. Silences suppress notifications; alert state can remain Firing.
18. No. Hiding a panel does not disable an independent rule.
19. No. The rule still runs in the source evaluator when data-source-managed.
20. Not necessarily; that counts matching log lines in the window, which may be multiple lines per request.
21. No. A sampled trace does not represent service-wide distribution; use proper metrics/distributions.
22. Error budget fraction `0.001`; burn rate `0.012/0.001 = 12`.
23. No. Last (not null) can be stale; inspect timestamp, scrape, and query health.
24. No. Only temporal correlation; check logs/traces, dependencies, and further evidence.
25. Rule state and notification schedules differ; group wait can delay delivery.
26. Check contact point config, endpoint auth/network, and delivery history—do not edit threshold colors.
27. Duplicate paging, duplicate alerts, muddled ownership/identity, and silence gaps.
28. No. Ack is an operational action, fixing neither metrics nor rule conditions.
29. No. Confirm backend alerting support for the plugin/query.
30. Query/source UID, rule evaluator/group, labels, policy tree, contact points, mutes/silences, and permissions.
31. Not by default. Mute timings govern notifications, not rule evaluation.
32. Telemetry health, data source/query availability, and alerting/notification pipeline health.

---

## 40. Operational Readiness Checklist Before Enabling Alerts

### 40.1. Visualization Boundary

- [ ] Distinguished **panel thresholds** from **alert rule thresholds**.
- [ ] Understood Unit/Decimals/Value mappings are presentation, not raw metrics.
- [ ] Aware dashboard time range/step and Reduce can differ from evaluator.
- [ ] Do not assume panel Transformations run automatically inside alert rules.
- [ ] Annotations provide context and never dispatch alerts automatically.
- [ ] Do not assume dashboard variables work inside rule evaluation.
- [ ] Panel links to Loki/Tempo and runbooks aid triage.

### 40.2. Alert Conditions

- [ ] SLI/metric explicitly defines numerator/denominator, window, and scope.
- [ ] Query output has accurate type, Unit, and scale.
- [ ] Labels used for alert identity stay stable with bounded cardinality.
- [ ] Full `service/environment/region` scope defined.
- [ ] Evaluation interval and pending period have operational justification.
- [ ] Keep firing/recovery/flapping considered and tested.
- [ ] Intentional No Data/Query Error policies set.
- [ ] Missing instances and telemetry completeness addressed where critical.
- [ ] Distinguished low traffic from broad user impact.
- [ ] Avoided averaging p95 or dividing log counts by request rates across mismatched units.
- [ ] Rule owner and appropriate severity assigned.

### 40.3. Routing and Response

- [ ] Notification policies route accurately by team/severity.
- [ ] Contact points tested via authorized channels.
- [ ] Grouping/group wait/repeat interval fit operational needs.
- [ ] Silences/mute timings carry explicit scope, owner, and expiry.
- [ ] Never confuse silence/mute with pausing rules.
- [ ] Notifications include summary, service, environment, and runbook/dashboard links.
- [ ] Tested Firing, recovery, and resolved notifications where supported.
- [ ] Escalation/acknowledgement/incident ownership defined.
- [ ] No secrets/PII in labels, annotations, or URLs.

### 40.4. Long-Term Operations

- [ ] Know whether rules are Grafana-managed or data-source-managed.
- [ ] Evaluators and data sources have health monitoring.
- [ ] Alerting pipeline/notification delivery is itself monitored.
- [ ] Dashboards and rules reviewed together when metric schemas/Units change.
- [ ] Provisioning JSON/rule definitions and policies stored in version control.
- [ ] Data source UIDs, receivers, and permissions verified on environment promotion.
- [ ] Staging tests cover No Data, query error, low traffic, and missing service.
- [ ] After rule edits, compared evaluated output against Explore at matching time/window.
- [ ] Historical alerts traceable for incident reviews.
- [ ] Periodically review false positives, false negatives, and alert fatigue.

---

## 41. Summary

The boundary between **visualization** and **alerting system design** does not lie in panel colors, but in **purpose and execution engine**.

**Visualization** answers: *"What is happening in the data and how can we understand it?"* Viewers actively explore trends, distributions, logs, traces, deployments, and context-filtered charts.

**Alert evaluation** answers: *"Which condition matters enough for the system to detect autonomously when nobody is watching?"* It demands accurate queries and units, schedules, state transitions, pending/recovery, No Data/Error semantics, multi-dimensional labels, and thorough testing.

**Notification and incident response** answer: *"Who needs to know, when, via which channel, and what must they do?"* They demand routing, contact points, grouping, mutes/silences, permissions, runbooks, and an accountable team.

When all three layers stay sharply separated, Grafana supports both **visual exploration** and **proactive detection/response** without mistaking red charts for pages, deploy markers for root causes, or silenced notifications for healthy systems.

---

## 42. References

These official links help verify features against your Grafana version/edition and deployed backends. Menu labels and provisioning schemas can change, so always check docs matching your running version:

- [Grafana — Alerting overview](https://grafana.com/docs/grafana/latest/alerting/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [Grafana — Alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/)
- [Grafana — Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/)
- [Grafana — Manage notification policies](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/create-notification-policy/)
- [Grafana — Contact points](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/)
- [Grafana — Silences](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/create-silence/)
- [Grafana — Mute timings](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/mute-timings/)
- [Grafana — Alerting provisioning](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Annotations](https://grafana.com/docs/grafana/latest/dashboards/annotations/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Querying operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — Metrics-generator](https://grafana.com/docs/tempo/latest/metrics-generator/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
