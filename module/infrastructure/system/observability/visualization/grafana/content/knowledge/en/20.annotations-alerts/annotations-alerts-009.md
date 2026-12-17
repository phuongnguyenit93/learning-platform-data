# Distinguishing Threshold Colors, Alert States, and Sent Notifications

> **Chapter:** Annotations and Alerts  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

An `HTTP 5xx ratio` panel can turn **red** as soon as its value crosses 5%, yet **no alert instance is Alerting**; conversely, an alert rule can be **Firing** while a panel shows green due to a different time range, service selection, or calculation. Even after an alert transitions to Alerting, on-call **may not have received an email, Slack message, or page**: notification policies might still be waiting to group alerts, a silence/mute timing might apply, label matchers might miss the intended contact point, or delivery might fail.

Therefore, three independent events must be distinguished:

1. **Threshold color:** a **display** setting inside the visualization, based on values and field configuration.
2. **Alert state:** the result of **evaluating an alert rule**, with its own query window, evaluation interval, and per-instance state.
3. **Notification delivery:** the attempt to **route and dispatch** a message through Alertmanager, notification policies, and contact points; requires delivery history to confirm.

This lesson uses Prometheus to calculate HTTP 5xx ratio, Grafana Alerting to evaluate conditions, Loki to inspect logs where available, and Tempo to trace requests when a trace ID is provided. Examples apply across Grafana Cloud or self-hosted Grafana with UI/feature differences by version.

**Learning outcomes:** Learners do not infer "notification sent" from red color or the word Firing; know how to configure panel thresholds separately from alert rules; read Normal/Pending/Alerting/Recovering/No Data/Error at the proper layer; trace notification policies, group wait, silences, and contact points; correlate alert state history with notification history; and run a safe experiment without paging production.

## 1. Overview Map: Three Separate Pipelines

~~~mermaid
flowchart TD
    SRC["Prometheus / metrics source"] --> PQ["Panel query"]
    SRC --> AQ["Alert rule query"]
    PQ --> PANEL["Visualization: Stat / Time series / Gauge"]
    PANEL --> COLOR["Thresholds / Value mappings / Overrides: color change"]
    AQ --> EVAL["Grafana-managed alert evaluator"]
    EVAL --> STATE["Alert instance: Normal / Pending / Alerting / Recovering / No Data / Error"]
    STATE --> HIST["Alert events / State history"]
    STATE --> ROUTE["Notification routing: direct contact point or policy"]
    ROUTE --> WAIT["Group wait / grouping / silence / mute / active interval"]
    WAIT --> CP["Contact point: email / Slack / webhook / IRM..."]
    CP --> NH["Notification history: delivery attempts and outcomes"]
~~~

In the diagram, **panel color does not connect directly to a send-notification button**. Panel queries and alert rule queries may share a metric source, yet they are **two separate configurations and schedules**. When a viewer opens a dashboard, colors compute from displayed panel data; alert rules evaluate on their own schedule even when nobody has the dashboard open.

| Statement | What Can Be Concluded? | Evidence Source to Inspect |
|---|---|---|
| "Panel is red" | **Only** that value/threshold styling is in the configured red band | Panel query, unit, thresholds, overrides |
| "Rule is Pending" | Condition evaluated true, but pending period has not elapsed | Alert rule details, instance state |
| "Alert is Firing" | Rule has at least one Alerting instance per Grafana semantics | Alert rule state and instance list |
| "Email was sent" | **Cannot** be inferred from Firing | Notification history or contact point delivery logs |
| "Delivered successfully" | Contact point/integration recorded a successful send attempt | Notification history, integration logs; verify receiver side |
| "On-call read/acked it" | **Cannot** be inferred from send success | On-call/IRM system or human acknowledgement |

**Memory aid:** **color = display**, **state = evaluation**, **notification = message delivery**. All three are operationally related, yet never automatically synonymous.

## 2. What Does a Panel's Threshold Color Mean?

In Grafana, **Thresholds** are numeric cutoffs used to **color or mark zones** in visualizations: Stat changes text/background color, Time series draws threshold lines/bands, Gauge colors dial arcs, Table colors cells. This lives in **panel field options/overrides**, not alerting conditions.

### Example: HTTP 5xx Ratio

Suppose PromQL returns float `0.024` for checkout, i.e., **2.4%**. The designer configures:

| Property | Lab Example | Meaning |
|---|---|---|
| Field | `error_ratio` | Ratio of errors to total requests |
| Unit | **Percent (0.0–1.0)** | `0.024` renders as `2.4%` |
| Threshold mode | **Absolute** | Thresholds compare raw field numbers |
| Base | Green | Region below first threshold |
| Warning | `0.02`, yellow | Starting at 2% |
| Critical | `0.05`, red | Starting at 5% |

With values:

| Actual `error_ratio` | Displayed | Expected Color per Config |
|---:|---:|---|
| 0.010 | 1.0% | Green |
| 0.024 | 2.4% | Yellow |
| 0.065 | 6.5% | Red |
| *null* / No data | No valid number | Configure explicit no-data state, **never treat as green** |

**Common trap:** Picking Unit **Percent (0.0–1.0)** while setting Absolute threshold = `5` means 500%, **not 5%**. To turn red at 5%, the cutoff must be `0.05` on the 0–1 data scale.

### Threshold Mode Percentage Is Not the Percent Unit

Grafana has two threshold modes:

- **Absolute:** compares directly against numeric values, e.g., `0.05`.
- **Percentage:** threshold values are relative to the field/display range's **Min/Max**, **not synonymous** with "5% HTTP 5xx" in business terms.

For error ratios with SLO bounds, normally use **Absolute 0.05** with unit **Percent (0.0–1.0)**. Never select Percentage mode just because the field represents a percentage.

### Changing Color Creates No Alert Rule

A **Time series** panel showing a red line at 5% does not mean Grafana created an alert rule. The dashboard might have zero rules, or rules tracking another metric. Conversely, a Firing alert rule does not force a panel red; the panel may use fixed per-service colors or filter a different cluster/time range.

**Never rely on color alone for operational status:** add clear titles, units, legends, tooltips, SLO notes, and explicit **No data** indicators.

## 3. From Metric to Alert Condition: Formulas Must Align

For learning, suppose Prometheus has counter `http_requests_total` with labels `environment`, `cluster`, `service`, `status`. A ratio query per deployment:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      status=~"5.."
    }[5m]
  )
)
/
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging"
    }[5m]
  )
)
~~~

**Metric/labels are examples only**; replace with verified names from Explore. The query returns a 0–1 ratio **when both numerator and denominator exist, match labels, and have a valid denominator**. If a service lacks 5xx series, division can drop that series; **never assume 0% automatically**. If requests equal 0, division yields no finite value; handle No Data/NaN per telemetry definitions.

### Panel Queries and Alert Queries Can Differ in Time Windows

A panel might use:

~~~promql
rate(http_requests_total[$__rate_interval])
~~~

because Grafana computes `$__rate_interval` from panel width, time range, and scrape interval. In a **Grafana-managed alert rule**, never blindly copy dashboard-only macros like `$__rate_interval`, dashboard variables, or dashboard time pickers into rule queries. Pick a **fixed, justified window** such as `[5m]` with a compatible evaluation interval.

**Document the shared KPI definition**: numerator, denominator, labels, aggregation, 5-minute window, 0–1 unit, and condition `> 0.05`. If the panel uses 1 minute while the rule uses 5 minutes, red colors can appear **earlier** than alert Firing without any bug.

## 4. Rule Evaluation: RefID, Expressions, and Execution Schedule

In Grafana-managed alerting, a rule contains **data source queries** and optionally **server-side expressions** such as Math, Reduce, or Threshold, depending on design. Rules evaluate inside an **evaluation group** on a configured interval.

Clear query split example:

~~~text
Query A: HTTP 5xx ratio per (environment,cluster,service)
Expression B: Reduce Last from A if query returns time series
Expression C: Threshold B > 0.05 (or corresponding alert condition)
Evaluation interval: 1 minute
Pending period: 2 minutes
Keep firing for: 1 minute (example)
~~~

If A is already an **instant vector** or appropriate scalar/numeric shape, Reduce may be unnecessary; if A returns range series, Reduce collapses each series to one value for evaluation. Follow your version's UI and data source conventions rather than adding redundant expressions.

**Two traps:**

1. **Panel field overrides** are never read by the alert evaluator as rule thresholds.
2. **Panel transformations** like Join by field, Add field from calculation, or Organize fields do not automatically execute inside Grafana-managed alert rules. Rules must evaluate their own queries/expressions.

One rule can emit **multiple alert instances**: `checkout` and `payment` each become an instance when identifying labels are kept. One Alerting instance does not mean every service under the rule is Alerting.

## 5. Reading Alert Instance State, Alert Rule State, and Health Accurately

Grafana distinguishes:

- **Alert instance state:** state of *one* entity for a specific label set.
- **Alert rule state:** overall state of the rule, rolled up across its instances.
- **Alert rule health:** whether evaluation hit query errors or missing data.

### Alert Instance States

| State | Meaning | Can You Conclude Notification Was Sent? |
|---|---|---|
| **Normal** | Alert condition not met at evaluation | **No**; if just transitioned from firing, a Resolved notification might send |
| **Pending** | Condition matched, pending period not yet completed | **No**; not Alerting yet |
| **Alerting** | Condition breached threshold long enough | **Not guaranteed**; only eligible to enter routing |
| **Recovering** | Condition cleared, still within `Keep firing for` | **Not guaranteed**; lifecycle not finished |
| **No Data** | Query returned no points or all nulls per relevant checks | **Never treat as healthy**; policy may raise dedicated alerts |
| **Error** | Query evaluation failed or timed out | **Never treat as healthy**; governed by Error policy |

Per Grafana docs, No Data and Error are special states in **Grafana-managed alert rules** with configurable handling. By default, they may generate dedicated alerts like `DatasourceNoData` or `DatasourceError`; exact behavior depends on rule settings.

### Rule State and Rule Health Are Not Synonymous

| Observation Level | Typical Values | Meaning |
|---|---|---|
| **Alert rule state** | Normal, Pending, **Firing** | Rollup of whether any instance is Pending/Alerting |
| **Alert instance state** | Normal, Pending, **Alerting**, Recovering, No Data, Error | Detail for one label set |
| **Rule health** | Ok, No Data, Error, KeepLast variants per config | Evaluation/source health quality |

A rule displaying **Firing** generally has at least one instance in **Alerting**, yet that **is not a "notification delivered" log**. A multi-instance rule can also hold different health/status values across sources/label sets.

### Multi-Instance Example

~~~text
Rule: High5xxRatio
  checkout / stg-a → Alerting
  payment  / stg-a → Normal
  inventory/ stg-b → No Data
~~~

When seeing a rule header, open **Alert instances** or rule details to find **which service** actually has an issue. Never read a Firing rule as meaning all services are failing.

## 6. Pending and Recovering Introduce Intentional Delays

Two rule parameters are frequently overlooked:

- **Pending period:** condition must evaluate true continuously long enough before Alerting.
- **Keep firing for:** after the condition clears, holds the instance in Recovering briefly to prevent alert flapping.

~~~mermaid
flowchart LR
    N["Normal"] -->|"Condition starts matching"| P["Pending"]
    P -->|"Pending period met"| A["Alerting"]
    P -->|"Condition clears early"| N
    A -->|"Condition clears"| R["Recovering"]
    R -->|"Keep firing for expires"| N
    R -->|"Breaches again"| A
~~~

### Illustrative Timeline

Suppose a rule evaluates **every 30 seconds**, **Pending = 90 seconds**, **Keep firing for = 60 seconds**. Timestamps below are simulated, not real system history:

| Time | HTTP 5xx > 5%? | Instance State | Interpretation |
|---|---|---|---|
| 10:00:00 | No | Normal | No breach |
| 10:00:30 | Yes, first time | Pending | Pending timer starts |
| 10:01:00 | Yes | Pending | 30 seconds elapsed |
| 10:01:30 | Yes | Pending | 60 seconds elapsed |
| 10:02:00 | Yes | **Alerting** | 90 seconds met, eligible for routing |
| 10:02:30 | No | **Recovering** | Keep firing for starts |
| 10:03:00 | No | Recovering | 60 seconds not yet elapsed |
| 10:03:30 | No | **Normal / Resolved** | May emit resolved notification per policy |

Reaching Alerting at 10:02:00 **does not mean an email arrived at 10:02:00**. Dispatch still depends on grouping, `group wait`, suppression, and receiver integration.

If the condition breaches again during Recovering, the instance can return to Alerting **without necessarily firing a brand-new notification cycle** if state and grouping rules retain the active alert. Never treat panel color flickers as an exact mirror of this state machine.

## 7. Notification Routing: Why Alerting Does Not Equal "Sent"

Grafana Alerting can route notifications **directly to a contact point** attached to the alert rule, or through a **notification policy tree** with label matchers. In policy trees, labels like `team=checkout`, `severity=critical`, or `environment=staging` decide where messages go.

~~~mermaid
flowchart TD
    A["Alert instance → Alerting"] --> B{"Which routing?"}
    B -->|"Direct"| C["Rule's contact point"]
    B -->|"Notification policies"| P["Match labels, group alerts, apply timings"]
    P --> M{"Silence / mute / active interval / suppression?"}
    M -->|"Yes"| S["Suppress notification during active window"]
    M -->|"No"| C
    C --> R{"Send via integration"}
    R -->|"Sender-side success"| H["Notification history: success"]
    R -->|"Failed / retry"| F["Notification history: failure and error details"]
~~~

**Contact points** hold configs for email, Slack, Teams, webhooks, PagerDuty/Grafana IRM, or other integrations. **Notification policies** decide which contact point to pick, how to group alerts, and when to send; they have nothing to do with panel threshold colors.

### Notifications Are Grouped

One group can bundle **multiple alert instances**, so on-call gets **one notification covering multiple services**, not one email per red line. Conversely, an instance staying Alerting does not mean emails arrive **on every evaluation tick**.

### Three Notification Policy Timers

| Timer | Meaning | Common Default Mentioned in Grafana Docs |
|---|---|---|
| **Group wait** | Wait before sending the first notification for a new group | 30 seconds |
| **Group interval** | Interval before sending updates for changes inside an existing group | 5 minutes |
| **Repeat interval** | Reminder interval while an unchanged group still has firing alerts | 4 hours |

These values are **documented defaults for notification policies**, not guaranteed delivery SLAs. Live configs may override them; verify the exact Alertmanager, policy, version, and system clock.

### Group Wait Example

Checkout instance flips **Alerting at 10:02:00** with a 30s group wait. The **first delivery attempt schedules around 10:02:30**, assuming no mutes/silences/other routing apply. If checkout **resolves before group wait finishes**, **zero firing notifications may be sent**, even though state history records that the instance entered Alerting.

**Conclusion:** the lag between red panel, Alerting state, and notification is **by design**, not automatically "Grafana forgot to send."

## 8. Silence, Mute Timing, Active Interval, and Pause Evaluation

These mechanisms behave differently:

| Mechanism | Still Evaluates Alert? | Sends Notifications? | Purpose |
|---|---|---|---|
| **Silence** | **Yes** | Blocked for matching labels during window | Maintenance/acknowledged ongoing issue |
| **Mute timing** | **Yes** | Blocked on recurring policy schedule | Planned recurring maintenance windows |
| **Active time interval** | **Yes** | Sent only during active hours; blocked outside | Restrict on-call hours |
| **Pause evaluation** on rule | **No** while paused | No new normal scheduled evaluations | Temporarily halt rule itself |
| **Changing panel threshold color** | Unrelated | No effect | Visual display edit only |

Silences and mute timings **do not erase state history**. Instances remain Alerting and visible in Grafana while notifications are **intentionally suppressed**. Silences are usually **one-off time windows** with label matchers; mute timings are recurring schedules. Active intervals invert that schedule. **Silence/mute does not mean resolved.**

### When No Notification Arrives

Do not blame SMTP/Slack immediately. Check step by step:

1. Did the instance actually reach Alerting?
2. Is the alert rule active or paused?
3. Does the route target the **right Alertmanager**?
4. Do label matchers route the instance to the expected notification policy?
5. Are group wait/group interval timers still pending?
6. Is any silence/mute/active interval or inhibition blocking it?
7. Is the contact point configured and healthy?
8. Is there an attempt in Notification history—Success, Failed, or no entry?

If your setup uses an **external Alertmanager** or Prometheus/Mimir-managed rules, notification checks belong in that manager rather than only in Grafana-managed history.

## 9. "Notification Sent" Has Multiple Confirmation Levels

This is the most commonly misunderstood boundary:

| Evidence Level | What It Proves | What It Does Not Prove |
|---|---|---|
| **Alert instance = Alerting** | Evaluator confirmed breach | Notification was created |
| **Matched policy/contact point** | Routing path exists in config | Delivery attempt started |
| **Active notifications / pending group** | Group queued per policy timers | Contact point was called |
| **Notification history: attempt** | System attempted delivery to integration | Integration accepted it |
| **Delivery outcome: Success** | Grafana/Alertmanager got a success response from integration | Email landed in inbox, Slack user saw it, or on-call read it |
| **Delivery outcome: Failed** | Attempt failed with logged error | Error has been fixed or will self-heal |
| **Acknowledged in IRM/on-call** | Person or receiver acknowledged per workflow | Incident is resolved |

Never write "on-call received the alert" solely because Grafana reports **notification attempt Success**. Email still passes through spam filters and mail queues; Slack/webhook HTTP 200 only means the API accepted the payload, not that a human is watching.

### Resolved Notifications Differ from Firing Notifications

When an instance transitions from Alerting/Recovering back to **Normal (Resolved)**, Grafana can emit a **resolved notification**. Contact points can be configured to suppress resolved messages; grouping/timing policies also affect timing. History can contain both **Firing** and **Resolved** entries even when the alert is now Normal.

**A past notification Success does not prove the alert is still firing now**; check timestamp, Firing/Resolved type, and current instance state.

## 10. Where to Inspect State History and Notification History

In recent Grafana-managed alerting UIs:

### Alert Rule and Instance State

1. Open **Alerts & IRM → Alerting → Alert rules** (navigation labels vary by version).
2. Locate the rule by name/labels and open **Details**.
3. Check **rule state**, **health**, **alert instances**, query, evaluation interval, pending, and keep firing for.
4. Open **State history** or event history; inspect transitions Normal → Pending → Alerting → Recovering → Normal.

### Notification History

1. Open **Alerts & IRM → Alerting → History**.
2. Switch to the **Notifications** tab (if supported and history is enabled).
3. Filter by **time range, Firing/Resolved status, contact point, delivery outcome, and labels**.
4. Open an entry to inspect group labels, grouped alert instances, delivery outcome, and error details if any.
5. Compare attempt timestamps against state history, policy timers, and silences.

**Deployment note:** Grafana Cloud manages notification history out of the box. For **Grafana OSS/Enterprise**, current docs require configuring **Loki-backed notification history** (e.g., `[unified_alerting.notification_history]`) to use this view. When the History tab is unavailable, never claim "no notification was ever attempted"; verify **history configuration, permissions, and Alertmanager/contact point logs**.

### Comparing Three Timestamps

~~~text
10:00:30  Panel 5xx ratio turns red (query/dashboard)
10:02:00  Alert instance flips Alerting (state history)
10:02:31  Contact point receives delivery attempt (notification history)
~~~

This is a **simulated timeline**. Offsets arise from rate windows, evaluation intervals, pending, group wait, data source lag, or clock skew; verify those before blaming delivery failure.

## 11. Chart Annotations Are Not Notifications

In Grafana, two concepts share the term **annotation**:

1. **Dashboard annotations:** markers/events plotted on charts to explain deploys, incidents, or alert state history.
2. **Alert rule annotations:** metadata like `summary`, `description`, `runbook_url` attached to alerts to give recipients context.

They are related, yet **neither is a notification**.

### Dashboard Annotations

An operator might manually add `Deploy checkout v2.4` at 10:02, or enable an annotation query fetching events. Grafana docs describe the **built-in annotation query** using `-- Grafana --` that can display dashboard annotations and **alert state history annotations** where configured/supported.

**A marker on Time series does not prove a message was sent.** It may be manual, queried from logs, or emitted from alert state history. Always check **annotation source, tags, timestamp, and creator/mechanism**.

### Alert Rule Annotations

Example triage metadata:

~~~yaml
summary: "HTTP 5xx ratio exceeded 5% for checkout"
description: "Check traffic, per-route errors, and logs in the same time range."
runbook_url: "https://example.invalid/runbooks/checkout-5xx"
~~~

This is **content illustration**, not a complete alert rule YAML; the URL uses an intentionally non-routable domain. Templates insert `summary`/`description` into notification bodies if configured. Editing annotation text **never changes thresholds, alert state, or guarantees delivery**.

### Best Use of Annotations

During incident analysis, place **deploy milestone**, **threshold breach time**, **Alerting transition time**, and **notification attempt time** on one timeline. Label each clearly so no one mistakes a red chart marker for a dispatched page.

## 12. Classic Example: Red Panel While Rule Stays Normal

Suppose dashboard and rule use different windows:

| Component | Configuration |
|---|---|
| Time series panel | `rate(http_requests_total[1m])`, red threshold when `error_ratio > 0.05` |
| Alert rule | Same formula with 5-minute window, 2-minute pending |
| Situation | A 5xx burst hits 12% for 30 seconds then drops back to normal |

**What happens:** The panel draws a clear red spike or band; the 5-minute alert rule stays below 5% or enters Pending briefly and returns to Normal. **No notification sent is expected behavior**, not a dropped alert.

### Proof Workflow

1. Compare interpolated queries, time ranges, and metric labels.
2. Inspect **raw values** on the panel, not just color.
3. Inspect the rule's 5-minute query, condition, and evaluation ticks.
4. Inspect state history; if the instance never entered Alerting, do not expect a Firing notification.
5. If missing short spikes violates SLO needs, review **SLO/alert policy** with ops; never shrink pending periods solely to make red colors and alerts match visually.

**Message:** Colors can be more sensitive than rules by design; make that intentional and documented rather than assuming a bug.

## 13. Opposite Example: Rule Firing While Panel Stays Green

Common causes:

| Clue | Likely Reason | What to Check |
|---|---|---|
| Rule Firing for `production`, dashboard set to `staging` | Different environment | Instance labels and current variable |
| Rule still Recovering, panel already below threshold | Keep firing for | State transitions and keep-firing duration |
| Dashboard shows aggregated 1h range | Panel smoothed/downsampled | Query step, time range, raw values |
| Panel overrides fixed color for `checkout` | Ignores threshold colors | Field overrides, palette, threshold config |
| Rule uses 5m, panel uses 15m (or vice versa) | Different calculation windows | Rate/aggregation windows |
| Rule alerts on another instance/cluster | Mismatched labels | Label set of each instance |
| Panel has No data mapped to green | Wrong value mapping/fallback | Separate missing telemetry from 0 |

**Never tweak panel colors to "match" an alert you haven't investigated.** First prove identical scope, metric, time range, and aggregation.

## 14. No Data and Error: Distinct States, Not Green

### Four Distinct Source Outcomes

| Data | Meaning | Required Design Behavior |
|---|---|---|
| Genuine `error_ratio = 0` | Zero errors measured in metric at that sample | Safe to show green when query is valid |
| **No Data** | Query returned no series/points or all nulls | Check scrape/labels/retention and No Data policy |
| **Error** | Query timeout, permission denied, connection/parser failure | Monitor rule health and Error policy |
| **Stale** | Old data, panel shows last known point | Check freshness and time range |

In Grafana-managed rules, No Data/Error handling **is configurable**—raising a dedicated alert, treating as Alerting, Normal, or KeepLast per policy. Never default **No Data → Normal** just to keep dashboards green if losing telemetry is an operational risk.

### Bad Practice Example

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

When the numerator has no series, the query **returns nothing**. Some engineers add a `or vector(0)` fallback without checking whether "no errors" or "no telemetry" occurred. The panel stays green and rules stay silent while the source is dead.

**Better approach:** define explicit missing-data semantics, check total request metrics and target `up`/ingest health, and build queries/alerts for each case. Never coerce all missing data into "zero errors."

## 15. Testing Contact Points: "Test" Is Not an End-to-End Test

Grafana provides a **Test** button for certain contact points (especially with Grafana Alertmanager). It sends a **test notification** with sample payload or custom labels/annotations to verify endpoint integration.

### What Does Contact Point Test Verify?

| Aspect Tested | Proven? |
|---|---|
| Grafana can send a test payload to the integration | **Verifiable** via test result and receiver response |
| Contact point credentials/URL/API endpoint work at test time | **Verifiable** at integration-response level |
| Alert rule query/threshold is right | **No** |
| Pending period and condition work | **No** |
| Notification policy matches real labels | **Not by default**; test bypasses full production routing |
| Silence/group wait/repeat interval behave properly | **Not by default** |
| On-call saw or acked the message | **No** |

### End-to-End Testing Requires Separate Steps

1. Create a **dedicated lab rule** using a lab metric and an authorized test contact point.
2. Configure threshold, evaluation interval, and pending period.
3. Observe Normal → Pending → Alerting transitions in **Alert rules**.
4. Verify notification policy matches instance labels.
5. Wait through group wait and check **Notification history**.
6. Confirm the test contact point received the real alert, then **Resolved** on recovery.
7. Clean up/disable lab rules and test contact points per workflow so production channels never get spammed.

**Never simulate production outages or flood live channels** just for testing. Use permitted test setups and recipients.

## 16. When Notifications Don't Arrive: Layered Diagnostic Workflow

Suppose someone reports: "Panel is red and Alerting says Firing, yet I got no Slack message."

### Step 1 — Verify the Panel

Record dashboard/panel UID, data source, time range, service labels, unit, and threshold. A red panel in production does not prove a rule is Firing for production.

### Step 2 — Verify the Alert Instance

Open rule details; record instance labels `service`, `cluster`, `environment`, Alerting timestamp, Health, Pending, and Keep firing for. If the instance is actually Pending, a Firing notification is not expected yet.

### Step 3 — Verify Alertmanager

Confirm whether the rule uses Grafana Alertmanager or an external Alertmanager; policies/contact points/silences **are not shared across separate Alertmanagers**. Inspect the matching UI/logs.

### Step 4 — Verify Routing

Check labels `team`, `severity`, `environment`. Confirm policy matchers match actual labels; check **direct contact point** routing if configured on the rule.

### Step 5 — Verify Timers and Suppression

Check `group wait`, `group interval`, `repeat interval`, silences, mute timings, active time intervals, and inhibitions. If the rule entered Firing seconds ago with a 30s group wait, having no attempt yet is normal.

### Step 6 — Verify Contact Point

Inspect integration, target channel/address, endpoint config/credentials (never print secrets), webhook status, rate limits, and error logs. Confirm the contact point **is routed to**, not merely listed as existing.

### Step 7 — Verify History

In Notification history (if configured), search by labels/contact point/time. If **Failed**, read error details. If **Success**, inspect receiver logs and inbox/Slack/IRM processing. If **no entry exists**, re-check state/routing/timing or confirm whether history recording is enabled.

### Step 8 — Write an Evidence-Based Conclusion

Good conclusion example:

> "Instance `checkout/stg-a` entered Alerting at 10:02; policy `team=commerce` has 30s group wait; notification history logged an attempt at 10:02:31 with HTTP 429 from the integration. This is a delivery failure, not a threshold-evaluation failure."

Never write "Grafana didn't send because panel is red" or "Slack blocked it" without supporting logs/errors/routing proof.

## 17. Three-Layer Test Scenario Matrix

| ID | Situation | Panel Color | Instance State | Expected Notification |
|---|---|---|---|---|
| S01 | Ratio 1%, everything normal | Green | Normal | No new Firing |
| S02 | Ratio 3%, crosses only panel yellow band | Yellow | Normal if rule set `>5%` | No new Firing |
| S03 | Ratio 8% on one evaluation tick | Red | Pending | Firing not sent yet |
| S04 | Ratio 8% sustained past pending period | Red | Alerting | Enters routing, **not yet guaranteed sent** |
| S05 | Alerting for 10s, group wait 30s | Red | Alerting | Likely waiting |
| S06 | Alerting with matching silence | Red or per panel | Alerting | Suppressed |
| S07 | Alerting yet contact point returns HTTP 429 | Red or per panel | Alerting | Attempt **Failed** |
| S08 | Alerting, notification history Success | Red or per panel | Alerting | Integration accepted per send logic, **does not prove human read** |
| S09 | Ratio drops below 5%, `Keep firing for` active | Green/yellow | Recovering | Resolved not necessarily sent yet |
| S10 | Keep firing for expires | Green/yellow | Normal / Resolved | Resolved may send per policy |
| S11 | Panel has no data | No data | No Data/KeepLast/per rule config | Follows No Data policy |
| S12 | Prometheus query times out | Panel Error/No data | Error/KeepLast/per rule | Follows Error policy |
| S13 | Panel shows staging, rule fires in prod | Green | Alerting on prod instance | Notifications may have fired for production |
| S14 | Multi-instance rule, only checkout fails | Depends on selected service | One Alerting, others Normal | Routing may group alerts |
| S15 | Contact point test succeeds, rule not Alerting | Per panel | Normal/Pending | Does not prove rule E2E |
| S16 | "Deploy checkout" annotation on chart | Per metric | Indeterminate from annotation alone | Never infer notification |

**Do not treat this table as absolute color rules:** color column assumes the **illustrative threshold config** and matching query scope. If a panel uses a fixed palette, real colors differ; always verify raw values and policies.

## 18. Lab: From a Red Region to Verified Delivery Evidence

**Lab context:** Grafana connected to Prometheus; use Loki/Tempo to trace 5xx causes if available. Learners must prove all three layers separately on a `Checkout incident lab` dashboard without notifying production channels.

### Part A — Build Panel with Accurate Colors

1. In **Explore**, verify a real counter metric with service and status labels; if `http_requests_total` is absent, use a meaningful equivalent.
2. Create a **Stat** panel `HTTP 5xx ratio` returning a 0–1 ratio in lab scope.
3. Set unit **Percent (0.0–1.0)**.
4. Set Threshold mode **Absolute**, warning `0.02` (yellow), critical `0.05` (red), Base (green).
5. Test series below 2%, between 2–5%, and above 5% using verified lab data; record raw values and colors.
6. Test No data/null; record how the panel renders and ensure it is never read as 0%.

### Part B — Create Dedicated Rule

7. Create a **Grafana-managed alert rule** in an authorized lab folder; add labels `team=training` and `environment=staging`.
8. Use valid query/Reduce/Threshold on `error_ratio` with condition `>0.05`.
9. Set evaluation interval (e.g., 30s or 1m), pending period (e.g., 90s), and keep firing for if needed.
10. Configure **No Data/Error** per lab spec rather than turning missing data unconditionally healthy.
11. Confirm the rule produces instances with exact labels; never alter production traffic to force breaches.
12. Use authorized lab/test metrics to sustain a breach long enough to observe **Normal → Pending → Alerting**.
13. Lower values back to normal and observe Recovering/Resolved if configured.

### Part C — Test Notification Routing

14. Create a safe **test contact point**, e.g., an agreed lab email/webhook channel.
15. If Grafana Alertmanager supports it, click **Test contact point** and log the result as a standalone integration test.
16. Configure direct contact point or a notification policy route matching `team=training`; ensure it never matches production labels.
17. Set/record group wait and timing options; run an end-to-end test when the lab rule enters Alerting.
18. Compare Alerting timestamp against **Notification history**. If history is disabled, note feature/permissions and check alternative logs.
19. Verify **one Firing notification** and, if configured, **one Resolved notification**.
20. Mark "received" only with evidence from the integration/recipient; History Success alone does not equal human reading.

### Part D — Test Controlled Suppression and Failure

21. Create a short silence matching `team=training`; confirm instances still evaluate without emitting notifications.
22. Remove the silence afterward so lab rules are not left blocked.
23. Simulate a delivery error using a **mock lab contact point** if allowed, never hitting production endpoints. Log the Failed attempt and error details.
24. Test an Alerting burst **shorter than group wait**; explain why no Firing notification may be sent.
25. Clean up by disabling/removing the lab rule and test contact point per workflow to prevent stray messages.

### Part E — Add Annotations and Investigate

26. Add a dashboard annotation `Lab deploy/incident marker` at the test milestone.
27. If state history annotations exist, compare markers against real state history; never infer notification delivery time from annotation markers.
28. In Loki, query service logs matching environment/cluster and the 5xx window; in Tempo, open traces only with valid trace IDs and retained data.
29. Add a Data link or dashboard link from the error-rate panel to the triage page, preserving scope/time range.
30. Document root cause, rule state, and delivery outcome clearly, separating observed results from configured rules.

### Evidence to Submit

| Component | PASS Evidence |
|---|---|
| Panel threshold | Raw ratio, Unit, Threshold mode/values, colors at each tier |
| Rule evaluation | Query/Expressions, instance labels, Pending/Keep firing for |
| State history | Timestamps of Normal/Pending/Alerting/Recovering/Resolved where available |
| Notification routing | Alertmanager, policy matchers, contact point, group timers |
| Delivery | Notification history attempt, Success/Failed status, and timestamps |
| Test contact point | Proof integration works without mistaking it for E2E rule testing |
| Suppression | Silence/mute stops notifications without halting evaluation |
| No Data/Error | Never assumed 0/healthy; explicit handling policy |
| Annotations | Distinguishes chart markers from alert metadata |
| Observability | Log/trace correlation with accurate timestamps, labels, and permissions if present |
| Lab safety | Zero production alerts, zero leaked secrets, zero spam |

## 19. Real-World Diagnostic Scenarios and Solutions

### Scenario A — Panel Red Yet No Alert Rule Exists

**Symptom:** Time series turns red when p95 latency breaches threshold. Alert rules page has no matching rule.

**Conclusion:** That is **visualization threshold coloring**, not a queued alert. To send notifications, build an independent alert rule with metric, condition, evaluation, labels, No Data/Error policy, and contact point.

### Scenario B — Rule Firing for 2 Minutes Without Email

**Check:** Notification policy has 30s group wait and an active silence matching `team=commerce`.

**Conclusion:** Rule evaluation works normally, while **silence suppresses notifications**; never tweak panel thresholds to "fix" this. Expire or adjust the silence per authorized workflow.

### Scenario C — Slack Reports Sent Yet On-Call Doesn't See It

**Evidence:** Notification history Success, right Slack contact point, yet no acknowledgement from recipient.

**Conclusion:** Grafana recorded **successful handoff to integration**, which does not prove Slack posted to the right channel/user or someone acknowledged it. Check downstream routing, channel membership, permissions, filters, and on-call workflow.

### Scenario D — Resolved Email Arrived Yet Dashboard Still Shows Red

**Possible Explanation:** A 24-hour dashboard range still renders **historical red data points**, whereas the rule is now Normal/Resolved; or the panel uses a different window/aggregation. Inspect current timestamp and rule state instead of misreading historical color as an active alert.

### Scenario E — Chart Has No Data Yet Nobody Was Paged

**Check:** Rule query has No Data policy set to `Normal` while Prometheus target stopped scraping. This is a **monitoring blind spot**. Review rule health/No Data handling and add target `up`/ingest alerts instead of painting nulls green.

### Scenario F — Contact Point Test PASSES, Real Rule Fails to Send

**Explanation:** Test proves the endpoint accepts test payloads; the real rule may not be Alerting, policy label matchers may miss it, or a silence blocks it. Trace **state history → routing → notification history** to pinpoint the break.

## 20. Troubleshooting: Quick Reference Table

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| Panel red, Alert rules not Firing | Panel threshold differs from rule condition; pending or no rule | Compare raw value, window, rule config |
| Panel green, rule Firing | Different env/cluster/step/window, color override, Recovering | Compare labels and data source |
| Ratio `0.06` yet panel not red at 5% | Absolute threshold set to `5` instead of `0.05` | Fix unit/threshold to 0–1 scale |
| Red means "warning" on one panel | Custom color field overrides | Read threshold bands, do not guess colors |
| Rule stuck in Pending | Pending period not yet met | Check evaluation interval and first breach tick |
| Rule Alerting yet nothing sent | Group wait, policy, silence/mute, contact point | Check Active notifications, policy, and history |
| Rule Firing yet notification history empty | History disabled/no Loki/permissions or no attempt yet | Verify history setup and delivery logs |
| Notification history Failed | Endpoint down, credential/rate limit/network error | Open error details, inspect contact point |
| Notification history Success yet unread | Reaching integration ≠ seen/acked | Inspect downstream/IRM/inbox |
| One email bundles multiple services | Notification grouping | Inspect Group by and group labels |
| No reminders on every evaluation | Repeat interval ≠ evaluation interval | Inspect repeat/group interval |
| Breach ended yet still not Resolved | Keep firing for/Recovering | Check lifecycle and timers |
| No resolved message received | Contact point/policy skips resolved or suppressed | Check config and history |
| No Data treated as healthy | Rule No Data policy Normal, value mapping hides gap | Review policy and telemetry freshness |
| Query timeout causes Error | Slow backend, network/permissions | Check rule health, data source logs |
| Silenced yet rule stays Firing | Silences only suppress notifications | Expected behavior; do not confuse with pause |
| Paused rule stops updating state | Evaluation halted | Inspect pause setting, never treat as resolved |
| Red annotation on Time series without email | Annotation is not a notification | Check annotation source and history |
| Dashboard edit left alert unchanged | Rule and panel configs are independent | Review both rule/queries and panel |
| Wrong contact point selected | Wrong Alertmanager or policy match | Pick right manager, check direct/policy routing |
| Logs/Tempo empty during alert window | Mismatched labels/time range/retention/sampling | Open Explore and verify data links |

## 21. Self-Assessment Questions

1. Does a red `error_ratio=0.06` panel prove a notification was sent? Why?
2. If a field uses Unit Percent (0.0–1.0), what Absolute value sets the red threshold at 5%?
3. Does threshold mode Percentage calculate HTTP error percentages?
4. Distinguish **alert instance state**, **alert rule state**, and **alert rule health**.
5. Why does a Firing rule not mean every service under that rule is Alerting?
6. How does Pending period affect when an instance transitions to Alerting?
7. How does Keep firing for affect behavior once metrics return to normal?
8. How does Group wait differ from Group interval and Repeat interval?
9. Why can an alert be Alerting without sending a notification due to a silence?
10. Why does a PASS on Contact point Test not prove a real rule routes accurately?
11. What does Notification history Success prove, and what does it leave unproven?
12. If Notification history is missing in Grafana OSS, what must be checked?
13. Is a "Deploy" dashboard annotation proof that on-call received an alert?
14. Is alert rule annotation `summary` equivalent to a panel Threshold condition?
15. Why does No Data differ from a 0% error rate, and what should be configured?
16. When a rule sends Resolved while Time series still shows a red segment, how do you explain it?
17. Why don't Grafana-managed alert rules use dashboard variable `$__rate_interval` by default?
18. When correlating Prometheus, Loki, and Tempo, how do you verify service/time range/trace ID properly?

## 22. Pre-Handoff Checklist for Dashboards and Alerts

1. **Define metrics mathematically:** explicit numerator, denominator, labels, window, and data scale.
2. **Verify colors separately:** threshold mode, unit, field overrides, value mapping, and No data state.
3. **Verify rules separately:** Grafana-managed vs. data-source-managed, queries/expressions, and evaluation group.
4. **Read states accurately:** instance Normal/Pending/Alerting/Recovering; rule Normal/Pending/Firing; health Ok/No Data/Error.
5. **Compare panel vs. rule definitions:** never assume identical time range, scrape/step, or thresholds.
6. **Verify every alert instance:** sufficient `environment/cluster/service` labels so targets never misroute.
7. **Tune Pending/Keep firing for purposefully:** cut noise without missing real alerts.
8. **Verify direct contact point or notification policy:** label matchers, right Alertmanager, and group timers.
9. **Verify suppression:** silences, mutes, active intervals, inhibitions, and pauses are separate mechanisms.
10. **Separate attempted/success/received/acknowledged:** History Success does not replace human confirmation.
11. **Inspect state history and notification history:** if history is off, note limits and inspect appropriate logs.
12. **Never use annotations as delivery proof:** deploy markers and summary metadata only assist triage.
13. **Never turn nulls into healthy:** configure No Data/Error policies and monitor freshness.
14. **Keep secrets out of URLs/notifications:** enforce query permissions in Grafana/backends and protect recipient data.
15. **Test safely in lab:** dedicated contact points, clear labels, zero production spam.
16. **Maintain configuration:** if dashboards/alerting use provisioning/Git/IaC, update sources per process and verify after deploy.
17. **Hand off with evidence:** rule name, UID, source, sample raw values, state timestamps, route, delivery outcomes, PASS/FAIL, and owner.

**Takeaway:** A red zone in Grafana **only describes how a value is displayed**. An **Alerting** instance means the evaluator confirmed a breach per rule and schedule. A **truly sent** notification requires proof from the routing/delivery pipeline; a human **having read or responded** requires confirmation from the receiving side. Separating these three layers stops on-call from misreading charts, uncovers silent delivery failures, and builds observability dashboards you can trust during real incidents.

### Official Grafana Docs for Reference

- [Configure thresholds — visualization threshold colors](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-thresholds/).
- [Alert rule evaluation — Normal, Pending, Alerting, Recovering, No Data, Error](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/).
- [Alert rule state and health — rule state vs. instance state](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/alert-rule-state-and-health/).
- [No Data and Error states — configuring handling for missing data or errors](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/).
- [Notification policies — routing and timings](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/create-notification-policy/).
- [Group alert notifications — Group wait, interval, repeat](https://grafana.com/docs/grafana/latest/alerting/fundamentals/notifications/group-alert-notifications/).
- [Contact points — configuration and integration testing](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/).
- [Silences and mute timings — suppressing delivery while still evaluating](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/mute-timings/).
- [View alert state history — alert event history](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-alert-state-history/).
- [View notification history — delivery attempts and outcomes](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-notification-history/).
- [Annotate visualizations — marking events on charts](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/).
