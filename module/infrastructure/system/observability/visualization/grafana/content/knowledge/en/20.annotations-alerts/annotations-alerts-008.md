# Linking Dashboards and Panels to Alert Rules in Grafana

## 1. Goal: Alerts Must Lead On-Call Directly to the Right Evidence

A Grafana Alerting rule reports **checkout service HTTP 5xx rate exceeded 3% over 5 minutes**. The person notified knows *what* is abnormal, yet often still needs to determine:

- **Which service and environment** are affected?
- **When did the alert start**—is it still firing or resolved?
- Is the error rate genuinely rising, and is the **request denominator** large enough to matter?
- On the chart, did any **deployment, configuration change, or telemetry loss** occur during that period?
- Should we open **Prometheus metrics, Loki logs, or Tempo traces** to gather further evidence?

Linking an **alert rule** to a **dashboard/panel** takes on-call from the alert notification straight to the visualization designed for investigation. However, **this link does not mean the rule and panel share evaluation configuration**. The alert rule still runs its own lifecycle and execution pipeline.

This lesson belongs to the **Annotations and Alerts** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **Grafana-managed alerting rules**, **panel definitions**, **dashboard links**, and **alert ↔ panel link metadata**.
2. Choose the right **dashboard, panel, data source, variables, labels, evaluation window**, and time context for an alert.
3. Configure/verify the **Dashboard and panel** link in the alert rule editor **when supported by the Grafana version and rule type**.
4. Understand that **panel queries, transformations, variables, and thresholds** do not automatically become **alert queries, expressions, pending periods, and notification routing**.
5. Investigate an alert from **rule/alert instance → dashboard panel → Explore Prometheus/Loki → Tempo trace** when correlated data exists.
6. Test **Normal, Pending, Alerting/Firing, Recovering, No Data, Error, Missing Series**, timing, permissions, notification links, and compatibility across provisioning/upgrades.
7. Avoid common mistakes: changed panel UID/ID, unassigned service variable, 0–1 ratio misread as %, links pointing to the wrong tenant, and rules continuing to run after a panel is deleted.

> **Principle:** Alert rules decide **when to respond**; dashboards/panels help on-call **inspect evidence and investigate**. Good linking connects those two goals, without **merging them into a single configuration**.

## 2. Four Independent Objects in the Alerting Workflow

| Object | Responsibility | Example | What Must Not Be Assumed |
|---|---|---|---|
| **Panel** | Queries and renders data per dashboard/time range | Time series `HTTP 5xx ratio` | Panel's red threshold automatically creates an alert |
| **Dashboard** | Organizes panels, variables, links, and triage layout | `Checkout Observability` | Dashboard variables automatically pass into every alert query |
| **Grafana-managed alert rule** | Queries/evaluates on schedule, manages conditions, states, and labels | `checkout_http_5xx_ratio_high` | Editing the panel query updates the rule query automatically |
| **Alert instance / notification** | State of one specific label set and message sent to on-call | `service=checkout, environment=prod` firing | Notification recipient automatically has permission to open target panel |

Another helpful component: **runbooks or incident tools**—documenting mitigation steps, owners, and investigation history. Dashboard links lead to evidence, whereas runbook links lead to **response procedures**.

### 2.1. Flow Diagram from Data to On-Call

```mermaid
flowchart TD
    P[Prometheus / Loki metrics<br/>authorized query data]
    R[Grafana-managed alert rule<br/>query + expressions + evaluation]
    I[Alert instance<br/>labels + state + timestamps]
    N[Notification policies<br/>contact points / templates]
    U[On-call receives notification]
    D[Linked dashboard / panel<br/>time series + breakdown]
    E[Explore Prometheus / Loki<br/>verify queries]
    T[Tempo trace view<br/>if trace_id exists]
    P --> R --> I --> N --> U
    I -.->|dashboard/panel metadata| D
    U -->|View dashboard/panel| D
    D -->|Inspect / Explore| E
    E -->|logs, exemplar, or data link| T
```

The dashed line in the diagram is **navigation metadata**, not value or permission synchronization. If a panel is renamed, re-ID'd, deleted, or the dashboard moves across instances, re-verify the link.

## 3. What Does "Link to Panel" Mean?

In supporting Grafana Alerting versions, when creating/editing a **Grafana-managed alert rule**, editors can select a **dashboard and panel** to link; this option group is typically called **Link dashboard and panel** or equivalent. Exact workflow and UI location vary by version, permissions, and rule type.

Core meaning:

1. The rule stores identifiers for **dashboard UID** and **panel ID** or equivalent internal linkage.
2. The rule/alert instance details page and certain notifications can expose a **navigation link to that dashboard/panel**.
3. On-call follows that link to examine behavior around the alert window.
4. Alert evaluation continues **independently** using its own data source, expressions, evaluation group, pending period, and policies.

### 3.1. What Does **Not** Happen Just Because of Linking?

- The alert **does not inherit** `Last`, `Max`, or transformations from the panel.
- Dashboard variables like `$service` or `$environment` **do not turn into valid template variables inside alert evaluation**.
- Red thresholds on Stat/Gauge **do not become alert thresholds**.
- Changing the panel query **does not guarantee** the rule query updates.
- Changing the rule threshold **does not guarantee** panel thresholds update.
- Deleting the panel or dashboard **is not** an intentional way to disable/delete the rule.
- Receiving a panel URL **does not grant** viewers query access to metrics/logs/traces.

**Rule-type note:** Grafana may show both **Grafana-managed** and **data-source-managed** alert rules depending on backend architecture. Do not assume every rule managed by Prometheus/Mimir/Ruler supports the same Link dashboard/panel workflow or metadata storage. Verify on your exact instance, rule type, and version.

### 3.2. Alert Rule Metadata Differs from Dashboard Annotations

The word **annotation** in Grafana can refer to:

- **Dashboard annotations:** vertical lines/regions marking deploys, config changes, incidents on the time axis.
- **Alert rule annotations:** descriptive metadata like `summary`, `description`, `runbook_url` providing alert context/notification details.
- **Dashboard/panel link metadata:** navigation links handled per version capability.

All three work together yet **are not equivalent**. Writing "View checkout panel" inside `summary` does not guarantee Grafana builds an internal panel link.

## 4. End-to-End Scenario: Checkout HTTP 5xx Spike

Suppose the application emits counter `http_requests_total` with labels:

```text
service:     checkout | catalog | payment
environment: prod | staging
status:      200 | 302 | 400 | 500 | 503 ...
instance:    corresponding pod/target
```

**Metric, label, service names, and thresholds in this lesson are study examples.** Verify actual instrumentation in Explore. The SRE team wants an alert when:

- Production **5xx ratio** of a service **exceeds 3%**;
- Traffic volume is high enough for the ratio to matter (e.g., **at least 5 requests/second**);
- Condition persists for a **pending period** (e.g., **3 minutes**);
- Alert instances preserve `service` and `environment` labels so on-call knows the target;
- Rule links to panel `HTTP 5xx ratio by service` on dashboard `Service Observability – Details`.

### 4.1. Expected Behavior

| Component | Illustrative Value | Meaning |
|---|---|---|
| Panel | Raw ratio `0.042`, displayed **4.2%** | Observed state over current time range |
| Alert query | Ratio over fixed `[5m]` window | Data evaluated at each rule cycle |
| Alert condition | Ratio > `0.03` and sufficient throughput | Determines whether threshold breached |
| Pending period | 3 minutes | Condition must persist per rule mechanism |
| Alert labels | `service=checkout`, `environment=prod` | Identifies the alert instance |
| Linked panel | `HTTP 5xx ratio by service` | Starting point for investigation |
| Runbook | `HTTP 5xx investigation` | Operational response steps |

**Crucial detail:** if the panel uses **Percent (0.0–1.0)**, `0.042` displays as **4.2%**. When the rule compares raw ratio, a **3%** threshold is **`0.03`**, **not `3`**. Setting threshold `3` on a 0–1 ratio makes the condition nearly unreachable.

## 5. Designing Alert Queries with the Same Semantics as the Panel

### 5.1. Prometheus Panel Query

A dashboard letting viewers pick a service might use:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Here `${service:regex}` and `$__rate_interval` belong to **dashboard/panel** context when variables and data source support them. The query returns a 0–1 ratio when numerator/denominator share population and the denominator is valid.

**Never copy a query containing dashboard template variables verbatim into a Grafana-managed alert rule** expecting the server to read a user's dropdown. Alert evaluation runs **server-side**, independent of interactive dashboard state.

### 5.2. Alert Query with Explicit Filters and Fixed Duration

PromQL example for the rule:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

The query returns one series/value per **(service, environment)** at evaluated timestamps. Rule expressions define the **reduction/threshold** on that output. Choose query output/reduction compatible with your rule type and data source; not all data sources support alert queries identically.

A separate **Throughput** query to ensure sufficient traffic:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

In multi-query/expression rules, preserve accurate **label joins/matching**: checkout's error ratio must never join against catalog's throughput. Where expression UI supports multi-series math/thresholds, use **preview** and verify every instance. When needed, express conditions directly in backend PromQL rather than trusting GUI expressions to align rows magically.

### 5.3. Do Numerator and Denominator Share the Same Event Population?

Example: 42 5xx responses out of 1,000 requests in the same population → ratio `42/1000 = 0.042 = 4.2%`.

When using counters:

- `rate` handles **counter increases/resets** far better than subtracting raw samples.
- Labels on numerator and denominator must **aggregate identically by `service, environment`**; avoid accidentally keeping `status` on one side and breaking vector matching.
- If requests are recorded at both **ingress** and **service**, summing both double-counts.
- If metrics lack 5xx `status` series when zero errors occur, the ratio query may return no series. Design and test **No Data / Missing Series** explicitly rather than treating absence as 0%.
- At very low traffic, 1 error out of 2 requests yields a 50% ratio; inspect **absolute counts/throughput** to judge real severity.

### 5.4. Alerting and Panels May Use Two Different Resolutions

A Time series panel may use `$__rate_interval`, step sized to screen width, and viewer-chosen time ranges. An alert rule uses `rate(...[5m])` at its configured evaluation interval. Both values **can differ** at a given timestamp even when both are titled "HTTP 5xx ratio."

To avoid confusion, document in panel/alert descriptions:

- Metric and data source;
- Numerator/denominator formula;
- Window and evaluation timing;
- Raw unit 0–1;
- Handling for No Data/low traffic;
- Service/environment scope;
- Differences between displayed series and rule-evaluated values.

## 6. Choosing Rule Structure and Splitting Granularity

### 6.1. One Multi-Instance Rule vs. One Rule per Service?

| Design | Pros | Limitations |
|---|---|---|
| **One rule across services, keeping `service, environment` labels** | Less config duplication, creates instances by labels | Must manage cardinality, labels, Missing Series, routing |
| **Dedicated rule for each critical service** | Allows per-service SLO/thresholds/policies | Easy to duplicate logic and drift over time |
| **Rule per service tier/region/tenant** | Aligns with operational and routing boundaries | Needs proper keys/labels, avoid overly broad queries |

When a rule returns multiple series preserving `service` and `environment`, each label tuple can map to **one alert instance**. Consequently, a **rule linked to an overview panel** may land on-call on a panel holding many series rather than automatically filtering down to the single firing instance.

This is a primary reason to design **dashboard variables and drilldowns** carefully.

### 6.2. Which Labels Should Be Kept?

Keep operationally meaningful labels like `service`, `environment`, and `cluster` when genuinely needed for distinction. Avoid high-cardinality or rapidly changing labels:

- `request_id` or `trace_id` do not belong as labels on a **service-level ratio alert**.
- `pod` helps for per-pod rules, but causes alert instance identities to churn during rolling deployments.
- `version` helps compare rollouts, provided stability and population definitions are verified.
- Emitting labels holding dynamic query values (like current error ratio) alters alert instance identity uncontrollably.

**Principle:** Labels identify *what is alerting*; annotations describe *the alert details*. Labels used for routing must remain stable.

## 7. Configuring the Rule and Linking Dashboard/Panel

The steps below describe **functional actions**; exact UI labels depend on Grafana version/edition/permissions. Use only options present on your instance.

### 7.1. Prepare the Dashboard/Panel First

1. Create dashboard `Service Observability – Details` with `service` and `environment` variables matching real data values.
2. Create panel `HTTP 5xx ratio` as a Prometheus Time series, setting Unit Percent (0–1).
3. Add throughput, errors/s, and a route/pod breakdown table so on-call can inspect **denominator and scope**.
4. Save the dashboard and verify its exact **dashboard UID** and **panel ID** via Grafana inspection rather than guessing from title/slug.
5. Test opening the dashboard with a scoped viewer account.

### 7.2. Create or Edit the Grafana-Managed Alert Rule

1. Open **Alerting → Alert rules** (or your version's equivalent area).
2. Create a **Grafana-managed alert rule** or edit an existing one if authorized.
3. Name it clearly, e.g., `checkout-http-5xx-ratio-high`, and choose folder/evaluation group.
4. Configure the Prometheus data source and ratio query **without dashboard template variables**.
5. Configure expressions/reduction/threshold matching query output; verify raw 0–1 scale.
6. Set evaluation interval, pending period, and recovery behavior per operational policy.
7. Set appropriate labels, summary/description, and runbook URL.
8. In the dashboard/panel linkage section **if supported by UI**, select the saved dashboard and `HTTP 5xx ratio` panel.
9. Preview/test expressions against real or test data; save rule and inspect rule details.
10. Click **View dashboard/View panel** or the corresponding link from rule/alert instance to confirm it opens the right panel.

If your UI lacks **Link dashboard and panel**, never invent speculative JSON keys to force it. Check **rule type, permissions, version, and official docs/schema for your running release**. Use runbook links or data/dashboard links meanwhile when planning compatibility.

### 7.3. Navigating to the Exact Alert Timestamp

When an alert fires, on-call needs not only the right panel, but also the **right time window**:

1. Note when the alert transitioned Pending/Firing or when symptoms first appeared.
2. Open the panel via the link.
3. If the dashboard opens "Last 1h" for yesterday's alert, set an appropriate **absolute time range**.
4. Verify no panel time override/time shift skews the window.
5. Use Explore to reproduce the rule query at that exact evaluation time/window if needed.

Do not assume rule → panel links across all versions automatically lock the time range around the alert state; **verify in practice** which range viewers actually land on.

## 8. From Rule Details and Notifications to the Dashboard

### 8.1. Two Different Entry Points

**From Grafana UI:** on-call inspects the rule/alert instance on the Alerting page, reads labels, state, and details, then opens the linked dashboard/panel if supported.

**From notifications:** on-call receives a message/email/ticket via **notification policy → contact point**. Payload may include rule name, labels, summary, timestamps, and links supported by Grafana/receiver/templates.

Both paths can differ in URL and context depth. Some templates/receivers expose dashboard or panel links; do not assume every notification channel automatically renders them merely because the rule is linked.

### 8.2. Minimum Information a Notification Should Carry

| Info | Example | Why Needed |
|---|---|---|
| Rule name | `HTTP 5xx ratio high` | Identifies the signal |
| Alert labels | `service=checkout, environment=prod` | Identifies exact target |
| State | `Firing` or `Resolved` | Status at send time |
| Threshold/window | `>3%, [5m], pending 3m` | Detection criteria |
| Timestamps | Alert starts/ends/evaluated at | Choose right triage window |
| Dashboard/panel link | Metadata-generated internal link if supported | Direct path to evidence |
| Runbook link | HTTP 5xx triage page | Next operational action |
| Error/No Data note | Source status when applicable | Avoid confusing missing telemetry with healthy |

Keep **summary** concise and put formula, key labels, symptoms, and verification steps in **description**. Avoid dumping raw multi-line PromQL with zero context into every receiver notification.

### 8.3. Notification Templates and URLs

When writing Grafana Alerting notification templates, reference only **fields actually supplied by your version and template context**. Some notification schemas expose dashboard/panel link metadata; syntax and rendering across email, webhook, Slack, or other systems can differ.

**Avoid** manually concatenating Grafana URLs from raw labels without verifying encoding:

```text
# Illustrative pattern, not a cross-version template
/d/<dashboard-uid>/<slug>?var-service=checkout&var-environment=prod
```

If constructing custom URLs from labels, verify target variable names, URL encoding, multi-value handling, timezone, From/To format, and recipient permissions. Prefer **Grafana-generated links** when supported, adding verified context if needed.

## 9. Dashboard Variables and Alert Instance Labels Do Not Sync Automatically

This is one of the most common investigation traps.

Suppose a rule fires:

```text
Rule:        http-5xx-ratio-high
service:     payment
environment: prod
state:       firing
```

The linked panel sits on a dashboard whose dropdown defaults are:

```text
service:     checkout   (default value)
environment: staging    (default value)
```

If on-call simply clicks **View panel**, the dashboard **may still show default `checkout/staging`**, depending on how the link is built and version features. On-call sees "no errors" while `payment/prod` stays firing.

### 9.1. How to Prevent This

1. Name variables semantically matching alert labels (`service`, `environment`) where practical.
2. Ensure the target dashboard lists all values that alert instances can emit.
3. Upon opening a panel, **verify dashboard dropdowns match the alert instance's labels**.
4. Provide an **auxiliary data link/dashboard link** capable of pre-selecting the right `service/environment` when target design requires it.
5. If building URLs manually, use encoding accepted by Grafana/receivers and test special characters.
6. For multi-instance rules, test two distinct services rather than only one matching the default.

**One rule with multiple instances** can link to **one panel**. Link metadata usually identifies the panel, **not dynamically passing every instance label** as a valid filter.

### 9.2. Dashboard Queries and Rule Queries Should Share Definitions, Not UI State

If a dashboard uses `service=${service}` in PromQL, the rule should define its own server-side scope/evaluation explicitly. Both can derive from the same **standard SLI definition** or recording rule if managed by the team, yet server-side alerting **must never depend on a browser dropdown**.

If a recording rule such as `service:http_5xx_ratio:rate5m` exists (illustrative name only), both panel and alert rule can query that recording metric, while carefully managing backend recording rules, cardinality, and missing data.

## 10. Alert States and Lag Relative to Time Series Curves

### 10.1. Illustrative Timeline

Suppose:

| UTC+07 Time | Event | What On-Call Must Distinguish |
|---|---|---|
| 10:05 | Checkout deploy completed | Deployment annotation, not an alert |
| 10:12 | 5xx ratio crosses threshold in data | Metric/query event |
| 10:13 | Rule evaluation sees breach | Rule can enter Pending |
| 10:16 | Breach persists, rule transitions to Firing | Alert instance state |
| 10:17 | Notification dispatched | Contact point/policy event |
| 10:18 | On-call declares incident | Incident lifecycle event |
| 10:32 | 5xx drops below threshold | Metric recovery observation |
| 10:35 | Rule transitions to Resolved (per config) | Alert recovery; may differ from metric timestamp |
| 10:42 | Incident closed | Incident resolved, distinct from Alert Resolved |

This is a **learning timeline**, not live history; timings/lags vary by evaluation interval, pending period, **keep firing for**, routing, ingest lag, and incident policy.

### 10.2. Pending Period Is Not Built Into Panels

A Stat panel with a red `>3%` threshold turns red immediately when the latest displayed ratio breaches 3%. An alert rule with a 3-minute pending period remains Pending. Comparing both screens and seeing red without a notification **is not necessarily a bug**.

### 10.3. Evaluation Interval and Time Range

Rules evaluate on a server-side schedule, e.g., every minute. Panel queries may refresh every 10 seconds with viewer range Last 6h. Therefore:

- Panel sample timestamps need not align to the second with rule evaluation ticks.
- Step/rate window/downsampling may differ.
- The rule may remain Firing even after the panel renders one fresh sample below threshold.
- A panel showing Max over 1h can stay red after a rule evaluating current/5m ratio already Resolved.
- Notifications may lag due to policy grouping/mutes or receiver delivery.

**Proper diagnosis:** check **rule state history/evaluation details** and **raw queries over the matching window**, rather than judging solely by panel color.

### 10.4. Alert State Annotations on Charts

Some Grafana setups can render alert state markers/events near linked panels. **Do not assume** merely linking a rule to a panel automatically plots every Pending/Firing/Resolved state as annotations across all visualizations. Support depends on version, alert history storage, and dashboard config.

Dashboard annotations for deploys/configs/incidents are a **separate layer**; firing markers must explicitly cite **alert state event** as their data source.

## 11. Naming and Descriptions to Prevent Misinterpretation

### 11.1. Rule Names and Panel Titles Should Be Comparable

A clean naming set:

```text
Dashboard: Service Observability – Details
Panel:     HTTP 5xx ratio by service (5m rolling)
Rule:      Prod service HTTP 5xx ratio > 3% for 3m
Runbook:   HTTP 5xx increase – triage
```

Rule names should state **prod/service** scope when scoped to prod. Panel titles should state the measurement window. If the rule evaluates a 5m ratio while the panel displays 1h Max, the title must make that difference explicit.

### 11.2. Labels and Annotations Inside Rules

A **conceptual structure** (not directly importable JSON/YAML provisioning schema):

```yaml
# PSEUDOCODE – NOT A VALID GRAFANA ALERT RULE FILE
alert_rule:
  name: "Prod service HTTP 5xx ratio high"
  query: "ratio_5xx_by_service_and_environment[5m]"
  threshold_raw_ratio: 0.03
  pending: "3m"
  labels:
    team: "sre"
    severity: "warning"
  annotations:
    summary: "HTTP 5xx ratio elevated for the service in alert labels"
    description: "Check numerator/denominator, traffic, and missing data; open dashboard"
    runbook_url: "https://runbooks.example.invalid/http-5xx"
  linked_dashboard: "<UID from real instance>"
  linked_panel: "<panel ID from real instance>"
```

Fields `linked_dashboard`, `linked_panel`, and `threshold_raw_ratio` **only express the conceptual model**, not schema keys you can invent arbitrarily. Real rules must use the editor/API/provisioning format of your **target Grafana version**; verify how annotations/labels and link metadata are stored.

### 11.3. Never Use Panel Colors to Determine Severity

Panel red reflects **display thresholds**. Alert `severity=warning` or `critical` must come from operational policy (impact, duration, blast radius, customer effect), not panel color. Raising a visual threshold to make the page "greener" does not alter provisioned alert conditions.

## 12. Investigating in Explore Prometheus When a Rule Fires

After opening the panel, use **Explore** to inspect raw queries and expand labels.

### 12.1. Split Numerator and Denominator

**5xx/s:**

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

**All HTTP requests/s:**

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

If 5xx/s climbs while total throughput holds steady, that points to a genuine error spike. If the denominator nears 0, ratios become noisy; if both disappear, investigate telemetry and selectors.

### 12.2. Inspect Route, Instance, and Deployments

From a firing rule on `checkout/prod`, break down by `route` or `pod` **where metrics provide those labels**, avoiding high-cardinality raw URL labels.

Typical triage path:

1. Frame the window right before and at alert onset.
2. Break down by route/pod to locate error concentration.
3. Compare throughput, p95 latency, queues, and dependencies.
4. Check deploy/config annotations nearby; note **hypotheses** without assuming causation.
5. Verify ingestion/scrape health and environment filters.

**Alert timestamps** should be locked to an absolute From/To when reviewing past incidents. Opening "Last 1h" days later hides the anomaly even though the rule fired back then.

## 13. Moving from Alerts to Loki Logs and Tempo Traces

### 13.1. Loki: Search Logs Matching Service, Environment, and Time

Suppose Loki has stream labels `service` and `environment`:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

This is a **logs query** suitable for reading log lines and timestamps in Explore. For a log metric:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Units are **log lines/second**, **not HTTP requests/second**. Never apply HTTP 5xx ratio colors/thresholds directly to log rates without defining matching criteria.

**Conditional path:** linking a Grafana alert rule to a 5xx panel does not automatically give it links to individual error logs. You need **data links, correlations, or Explore workflows** supported by plugins and telemetry.

### 13.2. Tempo: Requires a Real Trace ID

A TraceQL search might look like:

```traceql
{ resource.service.name = "checkout" }
```

This searches for checkout traces within source capabilities; it **does not open a specific failing request**. When Loki logs carry `trace_id`, or metric exemplars carry trace IDs, configure **derived fields/internal links** to Tempo.

**Limitations:** missing traces do not prove requests never happened. Sampling, retention, ingestion lag, propagation failures, missing permissions, and tenant mismatches can keep links from returning traces. One slow trace does not define service-wide p95.

### 13.3. Multi-Signal Workflow

```mermaid
flowchart TD
    A[Alert firing: checkout/prod<br/>5xx ratio > 3%]
    B[Linked dashboard/panel<br/>check 5xx & throughput]
    C[Explore Prometheus<br/>route, pod, latency]
    D[Loki Explore<br/>errors/timeouts in same window]
    E{Real trace_id?}
    F[Tempo Trace view<br/>specific request]
    G[Runbook + incident notes<br/>hypotheses and evidence]
    A --> B --> C --> D --> E
    E -->|Yes, retained and permitted| F --> G
    E -->|No| G
```

Every step must preserve **service, environment/tenant, time range, and units**. A link opening the right page filtered to staging instead of prod is not an accurate drilldown.

## 14. No Data, Error, and Missing Series: Not Synonymous with "Healthy"

This is essential whenever connecting rules to panels.

### 14.1. Three Distinct Source Situations

| Case | Actual Data | Interpretation and Risk |
|---|---|---|
| **Valid 0 ratio** | Requests exist and 0 errors measured | Likely healthy, assuming complete telemetry |
| **No Data** | Query returns no series/values | May be lost scrape, wrong selector, expired retention, zero requests, or denied access |
| **Execution Error** | Query timeout/auth/parser/backend failure | Must never be equated with 0 ratio or Normal |

Additionally, **Missing Series** occurs when a **previously active series** vanishes in a multi-instance alert rule. Stale/resolve handling for that instance may differ from whole-query No Data rules depending on Grafana version and alert state semantics; test separately.

### 14.2. Checking State Handling Settings

In the rule editor, verify supported **No Data and Error** policies match requirements:

- Does **data source failure** raise a distinct state/alert?
- Does it keep prior state briefly or take another action?
- Is there a dedicated rule monitoring **scrape/ingestion/telemetry freshness**?
- When a series disappears during rolling deploys/label changes, are on-call engineers notified sensibly?

Never set **No Data → Normal** just to quiet noise if doing so blinds production monitoring. Conversely, genuinely idle services may need explicit missing-data rules. Policies must fit service semantics and backend behavior.

### 14.3. Alert Rules Should Not Depend on UI Filters

If a panel displays `No data` because dashboard variable `service=payment` has no data, that **does not mean** the checkout alert rule stopped. Server-side rules still run their own queries. Always check **both places**: interpolated panel query and evaluated rule query.

## 15. Permissions, Tenant Isolation, and Link Safety

### 15.1. A Link Does Not Grant Permissions

On-call receives a notification with a panel URL, yet might:

- Lack view access to the dashboard/folder.
- Have dashboard access without permission to query the production data source.
- Have Prometheus access without Loki/Tempo access.
- Be viewing a **different Grafana org/tenant** from where the rule evaluated.

Design permissions **matching on-call roles** ahead of time, rather than tweaking URLs/variables to work around policies. Data source permissions, service accounts, and backend tenant isolation must enforce access independently.

### 15.2. Notifications and URLs Can Be Forwarded

Alert notifications travel over email/chat/webhooks/tickets. Therefore:

- Never put API keys, tokens, passwords, credentials, or PII in labels/annotations/query URLs.
- Only include **runbook URLs** pointing to trusted, access-controlled systems.
- Never use untrusted log fields as **arbitrary URL hosts** in data links.
- Keep sensitive log/trace bodies out of query strings; URL encoding **is not encryption**.
- External links must adhere to organizational sharing/retention rules.

### 15.3. Security Boundaries Do Not Live in Panels

Hiding a panel, hiding data links, or stripping fields via transformations **does not protect** data already returned by the backend. Alert rules also need appropriate service-account query permissions; evaluator execution permissions are not automatically identical to those of a viewer clicking a link.

## 16. Provisioning and Maintaining Linkage Long-Term

When dashboards and alert rules are managed via **provisioning files, Terraform, or API**, treat linkage as a **relationship between two artifacts with independent lifecycles**.

### 16.1. Identifiers That Must Stay Stable

| Component | What to Manage | Why Important |
|---|---|---|
| **Dashboard UID** | Created/managed consistently across environments | Links avoid breaking when title/slug changes |
| **Panel ID** | Preserved when cloning/refactoring | Linked rule metadata breaks if panel ID shifts |
| **Alert rule UID/identifier** | Prevent duplicate rules on deploy | Preserves routing/history and governance |
| **Folder / evaluation group** | Scope, schedule, permissions | Ensures rule evaluates in right place and cadence |
| **Data source UID** | Mapped across dev/staging/prod | Prevents rule/panel pointing to wrong backend |
| **Label/annotation keys** | Compatible with notification policies/templates | Ensures meaningful routing and messages |
| **Time range/URL contract** | Target reproduces incident | Prevents opening wrong window or tenant |

### 16.2. Review Both When Changing Dashboards or Alert Rules

Editing a panel **does not automatically propagate** to the rule. During code review, ask:

1. Did SLI, numerator/denominator, window, unit, or group labels change on the panel?
2. Should the rule update **to match**, or was it purely visual?
3. Did panel ID/dashboard UID change after cloning, moving, or exporting/importing?
4. Does the rule still link to a valid panel?
5. Do notification templates still deliver working links/labels to receivers?
6. Will the next provisioning sync overwrite manual UI tweaks?
7. Can both dashboard and rule roll back cleanly to a verified version?

Never hardcode speculative `linked_panel` YAML/JSON keys like the pseudocode in Section 11. Always **export from the target instance or follow the published schema/API for your running version**. Data-source-managed rules may follow separate workflows.

### 16.3. Testing in Staging

Set up a dashboard and rule **pointing only to test sources** before deploying to production. Never deliberately trigger a production contact point paging on-call just to verify a link. Use authorized preview/test recipients/sandboxes and verify rule state/history and links.

## 17. Alerting System Performance and Reliability

A human dashboard might be opened a few times a day; alert rules evaluate **continuously on schedule**. Overly broad rule queries generate sustained load against Prometheus/Mimir/Loki.

Check:

- **Query cost:** `rate` across excessive series, overly broad regex selectors, or rising cardinality.
- **Evaluation interval:** aligned to detection goals, never tightly spaced just because a panel refreshes every 5s.
- **Pending/keep firing:** prevents flapping and contextless pages.
- **Multi-dimensional instances:** how many alert instances do service/pod/region dimensions generate?
- **Missing Series:** during rolling deploys that swap labels, do alert instances disappear/reappear?
- **No Data/Error:** are backend timeouts distinguished from recovery?
- **Notification grouping:** do alerts sharing a root cause spam separate notifications?

A rule querying `service=~".*"` grouped by `pod` creates rapidly churning per-pod instances. Group by the **unit responsible for remediation**, reserving per-pod rules only when genuinely required.

**Linking to a panel does not reduce rule query cost**; optimize queries/rules/evaluation design and measure directly. Conversely, collapsing a panel does not pause rule evaluation—nor should it.

## 18. Rule ↔ Panel Test Matrix

| Scenario | Test | Expected Outcome |
|---|---|---|
| **Normal** | Ratio below threshold, sufficient traffic | Rule Normal; panel shows right unit and scope |
| **Pending** | Ratio breaches threshold shorter than pending period | Pending, not mistaken for Firing |
| **Firing** | Condition sustained long enough | Instance carries right service/environment; link opens panel |
| **Recovery** | Ratio drops, keep firing expires if set | Rule resolves per config; dashboard retains history view |
| **Low traffic** | High ratio from 1–2 requests | Throughput condition/policy verified |
| **No Data** | Query returns no series | Never displayed as healthy 0% unintentionally |
| **Datasource Error** | Backend timeout/auth failure | Error separated from Normal |
| **Missing Series** | Previously active service drops metric | Clean state/lifecycle with telemetry triage path |
| **Multiple instances** | `checkout` and `payment` fire separately | Each carries accurate labels; dashboard filters cleanly after opening |
| **Panel default differs from instance** | Alert `payment/prod`, dropdown `checkout/staging` | On-call spots mismatch and adjusts filter without false conclusions |
| **Old incident** | Click link from yesterday's alert | Absolute range can be set to view exact event |
| **Panel changed** | Panel query/threshold updated | Rule known not to auto-sync; both reviewed |
| **Panel deleted/ID changed** | Dashboard cloned or refactored | Broken link caught and repaired |
| **Notification receiver** | Test route email/chat/ticket | Message includes context/link if template & receiver support |
| **Viewer permissions** | Clicked by real on-call account | Views permitted sources without crossing tenants |
| **Provisioning upgrade** | Deploy/reimport/version upgrade | UID/IDs/links/expressions/routing stay aligned |

### 18.1. Diagnostic Flow When Link or Numbers Mismatch

```mermaid
flowchart TD
    A[Alert firing yet panel mismatches?]
    B{Right Grafana org,<br/>dashboard UID, panel ID?}
    C[Check link metadata,<br/>UID/ID, folder, and permissions]
    D{Dashboard filters<br/>match alert labels?}
    E[Check service/env/tenant,<br/>variables, and encoding]
    F{Time range and<br/>evaluation window match?}
    G[Check absolute time,<br/>panel override, step, [5m]]
    H{Rule query and panel query<br/>share SLI/units?}
    I[Compare numerator/denominator,<br/>transformations, thresholds]
    J[Inspect alert state history,<br/>No Data, Error, traffic]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

## 19. Lab: HTTP 5xx Rule with Complete Investigation Path

**Context:** applications `checkout` and `payment` in `prod` have Prometheus instrumentation, plus Loki logs and Tempo traces as available. Goal: build **one 5xx ratio rule** and link it to the Time series panel on-call uses for triage, with links to logs/traces when context exists.

**All names, thresholds, and figures are lab assumptions.** Create rules/test notifications only in **authorized test environments**, never sending fake pages to production on-call.

### Part A — Dashboard and Panel

1. Verify `http_requests_total` and `service/environment/status` labels in Explore.
2. Create dashboard `Service Observability – Details` with `service` and `environment` variables; specify single/multi-value behavior clearly.
3. Build `HTTP 5xx ratio` Time series by `service`, paired with throughput requests/s panel.
4. Set Unit Percent (0–1); confirm raw `0.042` displays as **4.2%**.
5. Add a route/pod breakdown Table if labels exist, linking to Explore Loki.
6. Save the dashboard; record actual **dashboard UID** and panel ID via Grafana inspection.

### Part B — Alert Rule

7. Create a Grafana-managed alert rule inside a test folder/evaluation group.
8. Use PromQL ratio with `rate[5m]` and filters **free of dashboard variables**.
9. Keep labels `service, environment`; never create alert instances keyed by `trace_id` or `request_id`.
10. Require ratio `>0.03` and sufficient throughput using version-supported expressions/queries; preview each series.
11. Set pending period (e.g., 3 minutes), evaluation interval, and clear recovery behavior.
12. Add summary/description/runbook link; distinguish rule annotations from dashboard annotations.
13. Configure **Link dashboard and panel** if supported by UI, pointing to the `HTTP 5xx ratio` panel.
14. Save the rule and open rule details to confirm link metadata.

### Part C — Test States and Notifications

15. Use preview/test metrics to verify Normal, Pending, Firing, and Resolved per allowed workflow.
16. Test data source No Data and Error; record handling policy instead of treating as 0% errors.
17. Test a service losing its series after rollout; distinguish Missing Series from whole-query Error.
18. Send a **test notification** through a test contact point; verify `service/environment` labels, timestamps, dashboard/panel link, and runbook URL.
19. Click the link using a test viewer/on-call account. Confirm right panel UID/ID, folder, and permissions.
20. With instance `payment/prod`, test when dashboard default is `checkout/staging`; observe the context mismatch and fix the filtering flow if needed.
21. Pick a hypothetical past firing time and set an absolute range to verify numbers match that period.

### Part D — From Panel to Evidence and Config Management

22. Open Explore Prometheus from the panel; verify ratio, 5xx/s, requests/s, step/window/labels.
23. Switch to Loki for timeout logs matching service/environment and firing window.
24. If logs contain `trace_id` or exemplars exist, open the Tempo trace; if absent, document sampling/retention/permissions.
25. Add a deploy/config annotation in the test dashboard and evaluate temporal correlation without claiming causation.
26. Try renaming/cloning the panel so its ID changes; check whether the rule link still points accurately.
27. Export/provision configs per org workflow; review rule and dashboard **as two separate artifacts**.
28. Write a concise incident note: rule, firing time, dashboard/panel, query, labels, log/trace evidence, telemetry limits, and response steps.

### Acceptance Criteria

| Competency | Evidence |
|---|---|
| Architecture | Explains rule evaluates independently of dashboard/panel |
| Query | Panel uses variables; server-side rule does not rely on them |
| Units | Raw ratio 0.042 = 4.2%; 3% threshold = 0.03 |
| Link | Rule targets exact test dashboard UID/panel ID |
| Labels | Alert instance accurately identifies service/environment |
| States | Distinguishes Pending, Firing, Resolved, No Data, Error, Missing Series |
| Time | Reproduces past alert with absolute range |
| Notification | Includes right context and link per template/receiver support |
| Multi-signal | Metrics → Loki → Tempo preserving real context |
| Security | Viewer accesses within permissions; no secrets in URLs |
| Provisioning | Both rule and dashboard reviewed/tested after edits |

## 20. Self-Check

1. A dashboard has a panel turning red when 5xx > 3%; does that mean a Grafana alert rule is firing?
2. Does linking a rule to a panel allow the rule to use **dashboard variables** during evaluation?
3. A rule emits alert instance `payment/prod`; the link opens a dashboard defaulting to `checkout/staging`. Which layer needs checking?
4. Why is a 3% threshold in an expression on a 0–1 ratio written as `0.03`?
5. Why can a rule's `rate[5m]` differ from a panel's `$__rate_interval`?
6. An alert keeps firing after someone deletes the panel; is that necessarily a Grafana bug?
7. How does Pending differ from Firing? Can notifications arrive after Firing?
8. Are Alert Resolved and Incident Resolved guaranteed to share the same timestamp?
9. How does an alert query returning No Data differ from a measured 0 ratio with complete metrics?
10. Why does a single service vanishing from a multi-dimensional query require checking Missing Series separately?
11. For notifications to include a panel link, what else must be verified besides linking the rule to the panel?
12. When a rule uses `service` and `environment`, why must both labels remain in query output/instances?
13. Does a timeout log coinciding with firing automatically reveal the request's trace ID?
14. Can hiding a Logs panel replace backend Loki permissions for protecting sensitive data?
15. When cloning a dashboard, what causes rule links to break or point to the wrong panel?
16. Why must a rule be tested independently of the panel during Grafana upgrades or provisioning changes?

**Hints:** (1) no, panel color is not a rule; (2) no; (3) alert labels → dashboard filters/time/URL; (4) raw 0–1 ratio; (5) different window/step; (6) no, independent rule lifecycle; (7) pending period unsatisfied, notification policy may delay; (8) no; (9) missing differs from measured 0; (10) per-instance lifecycle differs from whole-query errors; (11) notification templates/receivers, timing, permissions; (12) accurate instance identity/tenant/routing; (13) no, requires real trace ID; (14) no; (15) UID/ID/path changed; (16) queries, expressions, states, routing, links, and schemas can drift.

## 21. Key Takeaways

**Linking dashboards and panels to alert rules** builds a trustworthy path from **actionable alert signals** to **verification and investigation data**. With Grafana-managed alerting, use only dashboard/panel linking mechanisms **actually supported by your version/rule type**; manage dashboard UIDs, panel IDs, and permissions carefully. Rules evaluate **server-side** and do not inherit dropdown variables, transformations, or panel thresholds; changing one requires reviewing the other. Keep **0–1 ratios, evaluation windows, `service/environment` labels, pending/keep firing, No Data, and Missing Series** clear. When a notification opens a panel, verify **target identity and absolute time range**; then continue through Explore Prometheus, Loki logs, and Tempo traces if `trace_id` exists. A strong link not only opens the right page, but lets on-call reproduce **the exact symptom, at the exact time, with proper permissions**, never mistaking panel color, annotations, or alert states for root-cause proof.
