# Setting Actionable severity, team, and Runbook Links in Prometheus Alerting Rules

## 1. A "CPU High" Alert Is Not Enough to Handle an Incident

A checkout service's HTTP 5xx ratio climbs from 0.2% to 9% over 10 minutes. Prometheus detects the condition and Alertmanager sends a notification:

```text
[FIRING] HighErrorRate
value=0.09
```

This notification may be technically true, yet the on-call engineer still has to guess:

- What is the severity? Should it wake someone up 24/7 or just open a ticket?
- Which team owns primary responsibility: application, platform, or database?
- Which service, cluster, and environment are affected?
- Does `0.09` mean 9% errors over some window, or 0.09 errors/second?
- Which dashboard or query should be opened to verify?
- Where is the runbook, and does it include safe mitigation steps, escalation criteria, and recovery verification?

An alert with "a valid PromQL condition" yet no clear path to action causes **slow response, misrouted pages, repeated manual lookups, and alert fatigue**.

This lesson shows how to design actionable alerts using three elements:

1. **`severity`:** response priority defined by impact and required action.
2. **`team`:** single owning group aligned with responsibility matrices and on-call rotations.
3. **`runbook_url`:** link to an investigation, mitigation, and recovery-verification guide usable immediately during an incident.

We place these elements into **Prometheus alerting rules**, configure Alertmanager routing, test with `promtool`, and integrate them into metrics/SLO operations. Content belongs to the **Alerting Rules** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, covering Prometheus operations from scraping, relabeling, label design, and PromQL to alerting, Grafana, TSDB, performance, and cardinality.

### Learning Objectives

After this lesson, you will be able to:

- Explain responsibility boundaries between Prometheus, Alertmanager, and notification receivers.
- Set stable, standardized, accurately owned `severity` and `team` labels.
- Distinguish **labels** from **annotations**, understand alert identity, and explain how labels drive routing/grouping/deduplication.
- Author `summary`, `description`, `runbook_url`, and `dashboard_url` providing genuinely useful context for on-call.
- Write PromQL tied to user impact, traffic volume, and evaluation windows.
- Build routes by `team` + `severity` plus fallbacks for ownerless alerts.
- Know when to use `for`, `keep_firing_for`, group timings, and when never to hide an alert.
- Detect template bugs, duplicate/fluctuating labels, 404 runbooks, misroutes, and missing data.
- Test metadata with `promtool test rules` and validate Alertmanager routes in a lab.
- Author runbooks with verification, diagnosis, safe mitigation, escalation, and incident closure steps.

## 2. Three Layers of the Alerting System

```mermaid
flowchart LR
    A["Application / exporter"] -->|"scrape"| P["Prometheus TSDB"]
    P --> R["Alerting rule<br/>expr / for / labels / annotations"]
    R -->|"firing alerts"| AM["Alertmanager<br/>routing / grouping / silences / inhibition"]
    AM -->|"receiver"| C["On-call pager / chat / ticket / webhook"]
    C --> U["Responder<br/>opens dashboard + runbook"]
```

| Component | What does it decide? | What doesn't it do automatically? |
| --- | --- | --- |
| **Prometheus rule** | Condition, `for` wait time, labels/annotations, and alert instances | Doesn't know who is on call or how to deliver notifications without integration config |
| **Alertmanager** | Selects route/receiver, grouping, silencing, inhibition, notification/repeat timings | Doesn't verify whether the PromQL expression reflects a real SLO |
| **Receiver** | Dispatches to configured pager, chat, ticket, or webhook | Doesn't guarantee responders have a working runbook, access permissions, or remediation skills |
| **Runbook** | Verification, diagnosis, and safe remediation instructions | Doesn't replace monitoring or apply production changes automatically |

### 2.1. Attaching a Label Does Not Mean a Notification Is Sent

Rule example:

```yaml
labels:
  severity: critical
  team: payments
```

Prometheus **does not inherently know** `critical` means phone call, nor does it know which channel `payments` maps to. These are **organization-defined string conventions**.

Alertmanager must have matching routes such as `severity="critical"`, `team="payments"`, corresponding receivers, and configured integrations. Without a matching child route, alerts fall into the **default receiver**; if the receiver fails, on-call receives nothing even though Prometheus is firing.

### 2.2. What Is an Alert Instance?

An alerting rule can return multiple elements in an instant vector. Each element corresponds to one **alert instance** distinguished by its final label set (including `alertname` and other labels).

Example:

```text
HighHttp5xxRatio{cluster="prod-a",service="checkout",severity="critical",team="payments"}
HighHttp5xxRatio{cluster="prod-b",service="checkout",severity="critical",team="payments"}
```

These are two distinct alerts because `cluster` differs. Alertmanager can **group** them into one notification or split them depending on `group_by` and routes, yet grouping never merges two alert instances into a single alert.

## 3. Labels and Annotations: Placing Information in the Right Spot

An alerting rule typically looks like:

```yaml
- alert: CheckoutHigh5xxRatio
  expr: |
    ...
  for: 5m
  labels:
    severity: critical
    team: payments
    service: checkout
    environment: production
  annotations:
    summary: "Checkout returning elevated HTTP 5xx"
    description: "5xx ratio over 5 minutes is exceeding threshold"
    runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
    dashboard_url: "https://grafana.example.com/d/checkout-overview"
```

The URLs here use **illustrative domains**, not real runbooks/dashboards. When deploying, replace them with real operational URLs with verified permissions.

### 3.1. Labels Fit Stable Identification and Routing Data

Examples of commonly useful labels:

| Label | Purpose | Example |
| --- | --- | --- |
| `alertname` | Alert class generated by Prometheus from `alert` | `CheckoutHigh5xxRatio` |
| `severity` | Response classification | `critical`, `warning`, `info` |
| `team` | Primarily responsible team | `payments` |
| `service` | Affected service | `checkout` |
| `cluster` | Infrastructure scope | `prod-east` |
| `namespace` | Kubernetes scope when needed | `commerce` |
| `environment` | Production/testing context | `production` |
| `instance`/`pod` | Specific target when alerting per target | `10.0.1.5:9100` |

**Retain only genuinely needed labels.** Never stuff `user_id`, `request_id`, raw URLs, timestamps, or continuously changing error messages into alert labels: they spawn new alert instances, inflate cardinality, break grouping/deduplication, and cause notification storms.

### 3.2. Annotations Hold Explanations and Links

| Annotation | Should contain | Affects default routing? |
| --- | --- | --- |
| `summary` | One short line stating the issue and entity | No |
| `description` | Measurement meaning, threshold, window, impact | No |
| `runbook_url` | Runbook URL with actionable steps | No |
| `dashboard_url` | Helpful dashboard URL | No |
| `ticket_url` | Related ticket or incident record (when applicable) | No |
| `owner_hint` | Extra escalation notes | No |

Names `runbook_url` and `dashboard_url` are widespread **conventions**; Prometheus does not validate links or route notifications based on URL annotations. Templates/receivers must explicitly render these annotations, or the UI must display links.

### 3.3. Why Avoid Long or Changing Messages in Labels?

**Labels participate in alert identity.** Writing:

```yaml
labels:
  severity: warning
  current_ratio: '{{ printf "%.4f" $value }}'
```

causes `current_ratio` to change every evaluation, making **alert identity unstable**. On-call may receive multiple notifications treated as separate alerts for the exact same incident.

Better:

```yaml
labels:
  severity: warning
annotations:
  description: 'Current error ratio: {{ $value | humanizePercentage }}'
```

The current ratio updates inside the annotation without altering alert identity.

## 4. Building an Action-Based Severity Taxonomy

Prometheus imposes no mandatory `critical`, `warning`, or `info` standard. You must define each tier clearly and align rule authors, Alertmanager routes, on-call schedules, and incident workflows.

An illustrative taxonomy:

| Severity | Impact / action | Typical channel | Example |
| --- | --- | --- | --- |
| **critical** | Significant customer impact requiring immediate response, including off-hours | Pager/on-call with escalations | Checkout payments failing, wide outage |
| **warning** | Risk requiring handling during business hours or before SLO breach | Operations chat or ticket | Disk at 15% remaining, latency rising without significant errors |
| **info** | Informational/reporting signal, no need to interrupt on-call | Dashboard, event stream, or low-noise feed | Confirmed topology change |

This is a **policy template**, not an automatic Prometheus mapping. Organizations may use `page`/`ticket` instead of `critical`/`warning`; what matters is **consistent behavior**.

### 4.1. Severity Is Not Just a Percentage

An 8% HTTP 5xx rate can be critical on payments yet a warning on a low-traffic test endpoint. Conversely, 1% errors on a core payment endpoint can be severe if it hits huge transaction volumes.

Classification should weigh:

1. **User impact**: how many requests/transactions are failing?
2. **Service criticality**: tier, product, financial, safety.
3. **Persistence**: how long has the threshold been breached?
4. **Self-healing likelihood**: transient glitch or human intervention required?
5. **Urgency**: error budget burn rate, time to severe outage.
6. **Actionability**: does on-call have permissions and mitigations to act?

### 4.2. Same Alert, Two Severity Thresholds?

You can define two separate rules:

```yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - alert: Checkout5xxElevated
        expr: checkout:http_5xx_ratio:rate5m > 0.02
        for: 10m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Checkout error rate elevated"

      - alert: Checkout5xxCritical
        expr: checkout:http_5xx_ratio:rate5m > 0.10
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Checkout critically failing"
```

If the ratio crosses 10%, **both rules can fire simultaneously** after their respective wait periods. Choose between:

- Allowing both alerts and designing clear **inhibition**/notification grouping.
- Or restricting the warning expression so it stops firing at critical levels, while noting the risk of rapid state churn or missing warnings during transitions.

In many real SLO setups, a **multi-window, multi-burn-rate** strategy works better than two simple percentage thresholds because it ties directly to error budgets. Never label something `critical` solely because a number looks big without checking traffic and impact.

### 4.3. Critical Must Lead to Someone Who Can Act

A `severity=critical` alert is only worthwhile if:

- It routes to an actual pager.
- Someone is on call with an escalation policy.
- A runbook guides initial steps.
- Fault/recovery can be verified with metrics.
- It is not a chronic noisy alert with no action to take.

When those aren't met, fix the **process** rather than merely flipping labels.

## 5. Choosing a Single Owning Team

The `team` label should identify the **primary owning group** of the alert, not every group remotely involved.

Example:

| Alert | Primary team | Dependent / escalation team |
| --- | --- | --- |
| Checkout HTTP 5xx spike | `payments` | `platform` if ingress/cluster is failing |
| Prometheus node exporter scrape down | `platform` | Host ops team per inventory |
| Database connection pool exhausted in checkout | `payments` | `database` if root cause is DB |
| Kubernetes NodeNotReady | `platform` | Cloud/infra provider |
| Prometheus self-monitoring missed rule evaluations | `observability` | SRE/platform |
| Certificate expiry on platform-managed load balancer | `platform` | Security/PKI if assigned |

**Ownership depends on your actual organization.** The table is illustrative; never deduce teams mechanically from metric names alone.

### 5.1. Multiple Teams May Care, Yet Ownership Cannot Be Ambiguous

Without a clear owner:

- Alertmanager may drop it into a fallback nobody watches.
- Both teams assume "the other team is handling it."
- Runbooks rot after infrastructure changes.
- Critical pages bounce around endlessly.

Establish **one primary team**, an escalation path, and clear ownership for keeping the runbook current.

### 5.2. Team Label Is Not a Channel Name

`team: payments` is an **owner identifier**. An Alertmanager route can map it to receiver `payments-pager`, so never hardcode temporary chat rooms like `#checkout-hotfix-2026` as the `team` label.

When on-call schedules, chat channels, or paging tools change, you only edit routing/receivers while alert labels stay stable.

### 5.3. When One Rule Covers Multiple Services

Suppose:

```promql
sum by (service) (rate(http_requests_total[5m]))
```

returns multiple series where each `service` belongs to a different team. You **cannot** hardcode `team: payments` on a multi-service rule if they don't share an owner.

Sensible options:

1. Split rules per service/team with fixed `team` labels per rule.
2. Maintain a stable inventory metric carrying ownership and join `team` via matching keys, provided data is reliable and cardinality is controlled.
3. Route by `service` inside Alertmanager when source metrics lack `team`, while maintaining a canonical ownership map and fallback.

When joining metadata via `group_left(team)`, the info metric side must have **exactly one series per entity**; duplicate or stale inventory entries can make alerts vanish or fail. Treat ownership joins as critical telemetry.

### 5.4. Never Put Routing Metadata in Annotations

Wrong:

```yaml
labels:
  severity: critical
annotations:
  team: payments
```

When an Alertmanager route matches `team="payments"`, it inspects **labels**, not annotations. With the config above, the route fails to match as intended.

Right:

```yaml
labels:
  severity: critical
  team: payments
annotations:
  runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
```

## 6. Structure of an Actionable Alerting Rule

A good alert gives responders enough data to answer **"what — where — impact — priority — what to do right now"** without hunting down the rule author.

Example using a pre-recorded HTTP 5xx ratio metric:

```yaml
groups:
  - name: checkout-user-impact
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            checkout:http_5xx_ratio:rate5m > 0.05
          )
          and on(cluster, service)
          (
            checkout:http_requests:rate5m > 10
          )
        for: 5m
        keep_firing_for: 2m
        labels:
          severity: critical
          team: payments
          environment: production
        annotations:
          summary: >-
            Checkout HTTP 5xx elevated in {{ $labels.cluster }}
          description: >-
            5xx ratio: {{ $value | humanizePercentage }}.
            Condition met with traffic >10 RPS sustained for 5m.
            Check 5xx breakdown, per-instance distribution, and dependencies.
          runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
          dashboard_url: "https://grafana.example.com/d/checkout-overview"
```

**Explicit assumption:** the two recording metrics are sample data standardized with identical `cluster,service` labels; they are not auto-created by Prometheus and must be defined first to practice. If your real metrics carry different labels, adjust the expression.

### 6.1. Key Fields

- `alert`: stable name describing the specific fault.
- `expr`: PromQL condition tied to impact and scope.
- `for`: fires only after condition holds long enough.
- `keep_firing_for`: holds firing briefly after clearing to damp flapping; balance against urgency.
- `labels.severity`: response level.
- `labels.team`: owner for routing.
- `annotations.summary`: immediate headline in notifications.
- `annotations.description`: measurement, meaning, threshold, and first diagnostic step.
- `annotations.runbook_url`: link to SOP/runbook.
- `annotations.dashboard_url`: quick investigation entry point.

### 6.2. Important Note on Expression `$value`

In the example above, `expr` joins the ratio condition **and** the traffic condition using `and`. `and` preserves left-hand-side sample values, so the alert instance's `$value` remains the **error ratio** (0–1), matching `humanizePercentage`.

If you change the expression to `> bool 0.05`, `$value` becomes 0 or 1, **no longer the actual error ratio**. Never write "current error ratio is X%" if `$value` is actually a boolean flag.

### 6.3. Why Include a Traffic Gate?

If a service receives only 2 requests in 5 minutes, a single 500 yields a 50% ratio despite minimal impact. `checkout:http_requests:rate5m > 10` is an example traffic threshold to avoid critical pages on tiny sample counts.

The 10 RPS threshold is **illustrative**, not universal. On a high-value financial transaction API, even a single error at low RPS can be critical. Decide based on SLOs and business risk.

## 7. Writing Queries Directly From Counters Without Recording Rules

Example assuming Counter `http_requests_total` with labels `cluster`, `service`, `status`:

HTTP 5xx rate:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Total HTTP rate:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

Ratio:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

### 7.1. Common Bug: Empty Numerator When Zero 5xx Occur

If the app has never emitted a `status=500` series, the numerator may **lack any series** and division returns empty rather than 0.

You can handle this where total rate is present:

```promql
(
  sum by(cluster, service) (
    rate(http_requests_total{
      service="checkout",
      status=~"5.."
    }[5m])
  )
  or on(cluster, service)
  (
    0 *
    sum by(cluster, service) (
      rate(http_requests_total{
        service="checkout"
      }[5m])
    )
  )
)
/
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

This pattern produces a 0 error value **only where the total counter exists**. It does not falsely turn scrape outages or missing services into healthy state.

### 7.2. Missing or Zero Denominator

Without requests, there is no statistically meaningful error ratio. If the denominator equals 0, division can produce `NaN`/`Inf` or drop samples per PromQL semantics.

Never blindly use `clamp_min(denominator, 1)` to prettify graphs, because it distorts true error ratios on low-traffic services. Use a traffic-gate condition, or a dedicated **NoTraffic** alert when traffic is expected.

### 7.3. Align Label Scope

If the numerator aggregates by `cluster,service,status` while the denominator aggregates by `cluster,service`, you need `on(cluster,service) group_left` when the numerator has multiple status series. If you only want the **overall 5xx ratio**, aggregate the numerator to `cluster,service` as well and divide one-to-one as above—simpler and less error-prone.

### 7.4. `rate` First, `sum` Second

Per-instance Counters can reset on restart. Always compute `rate` on individual counter series **before** `sum by` so resets are handled per series. Never sum raw counters across replicas before calling `rate`.

## 8. Setting Severity by SLO Instead of Purely Technical Thresholds

Good alerts tie directly to **service impact**:

| Signal | Suggested severity | Verify |
| --- | --- | --- |
| Sustained high error-budget burn rate affecting prod checkout | Critical | SLO target, traffic volume, blast radius |
| p95 above target while service still responds | Warning or Critical by tier | Client/server latency scope, persistence |
| Volume filling within several days | Warning | Forecast, growth rate, cleanup options |
| Node exporter scrape lost on one test target | Warning/Info | Expected inventory, redundancy |
| Prometheus losing data for all production targets | Critical | Monitoring blind spot, observability owner |
| Alert confirmed to have zero real impact | Info | Worth notifying or just log as event? |

### 8.1. Symptom Alerts vs. Cause Alerts

- **Symptom**: users actually suffer impact, e.g., HTTP 5xx, timeouts, SLO burn.
- **Cause**: resource degradation, e.g., rising disk latency, full queue, CPU throttling.

Helpful rule of thumb:

- Highest severity prioritizes **real-impact symptoms**.
- Cause alerts aid diagnosis, yet should not page on every potential cause when users are unaffected, barring safety risks or imminent failure.

### 8.2. Alert Routing vs. Escalation

`severity` is metadata; **escalation** is policy inside the on-call system and receiver. Never hardcode personal phone numbers/emails in Prometheus rules. Organizations can rotate on-call schedules without modifying rule YAML.

### 8.3. Severity Changes Require Review

Promoting `warning` to `critical` increases pager load, changes responders, and alters response SLAs. Treat it as an operational change requiring review just like editing thresholds.

## 9. Label Precedence: Expression, Group, Rule, External Labels

Prometheus takes the vector element's labels produced by `expr`, then adds/overrides them with labels defined at group/rule level.

Example:

```yaml
groups:
  - name: checkout-alerts
    labels:
      team: platform
      environment: production
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: checkout:http_5xx_ratio:rate5m > 0.05
        labels:
          team: payments
          severity: critical
        annotations:
          summary: "Checkout 5xx rising"
```

When both group and rule set `team`, **rule-level `team: payments` overrides** `team: platform` for this alert.

### 9.1. Why Be Careful With Overridden Labels?

If raw/recorded series carry `cluster="staging"` yet a rule forces `environment: production`, staging faults can page production on-call.

Better:

- Filter `environment` properly inside the expression; or
- Keep production-only rules in a properly scoped Prometheus; and
- Only apply static environment labels when the scope truly matches.

**Never use static labels to cover up mis-scraped clusters.**

### 9.2. External Labels Behave Differently

`global.external_labels` in `prometheus.yml` typically identifies the Prometheus server/cluster when exchanging data or sending alerts externally.

Example:

```yaml
global:
  external_labels:
    cluster: prod-east
    monitor: prometheus-primary
```

Inside Prometheus alert templates, reference external labels via `$externalLabels`; do not assume they all live in `$labels` of the PromQL result.

```yaml
annotations:
  description: >-
    Monitor={{ $externalLabels.monitor }},
    service={{ $labels.service }}
```

When labels conflict during alert delivery, Prometheus/Alertmanager external-label rules do not always match rule-level override behavior. Verify the actual label set in the Alerts page and Alertmanager API, especially in HA Prometheus setups.

### 9.3. Group Labels Also Affect Identity

If group labels set `team=platform` and a rule doesn't override it, every alert from that rule inherits team platform. Moving the rule to a group with a different team **changes identity and routing**, even if `expr` stays identical.

Thus group-level labels are convenient for shared-owner groups, yet require careful review before moving rules between groups.

## 10. Templating Annotations with `$labels`, `$value`, and `$externalLabels`

Prometheus supports Go templates inside alerting rule labels/annotations.

Example:

```yaml
annotations:
  summary: 'HTTP 5xx rising on {{ $labels.service }} / {{ $labels.cluster }}'
  description: >-
    Current error ratio {{ $value | humanizePercentage }}.
    Check metrics and logs within the same 5-minute window.
  runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
```

### 10.1. Commonly Used Variables

| Variable | Meaning | What to check |
| --- | --- | --- |
| `$labels.service` | `service` label of alert instance | Did the expression retain `service`? |
| `$labels.cluster` | `cluster` label of alert instance | Is `cluster` present in query output? |
| `$labels.instance` | Target instance | If `sum by(service)` dropped `instance`, this renders empty |
| `$value` | Sample value of alert expression result | Do unit and value type match description? |
| `$externalLabels` | External labels configured on Prometheus | Not automatically identical to query result labels |
| `$externalURL` | Configured external URL of Prometheus server | Use only when reachable |

### 10.2. Format Values for Readability

If `$value=0.083` is a ratio, `humanizePercentage` renders roughly 8.3% (per template function formatting).

If `$value=120.5` is requests/second, do not use `humanizePercentage`, as it will turn 120.5 into a nonsensical percentage.

For decimal numbers:

```yaml
annotations:
  description: 'Request rate: {{ printf "%.1f" $value }} requests/s'
```

Remember to quote YAML strings containing `{{ ... }}`, since braces and colons can break parsing if written as plain scalars.

### 10.3. Avoid Heavy Templates

Prometheus supports auxiliary template queries in some cases, yet templates execute during alert evaluation and can render across many instances. Extra queries in annotations add load and fail when metrics are empty.

Favor clear expressions and lightweight annotations. For detailed breakdown, link to Grafana dashboards and runbooks rather than embedding full reports inside annotations.

### 10.4. Broken Templates Make Alerts Hard to Use

A typo like:

```yaml
annotations:
  summary: '{{ $labels.service }'
```

is a template syntax error. `promtool check rules` catches syntax errors on load, whereas referencing a non-existent label renders silently as empty without a structural error.

Verify metadata on a real alert instance or via `promtool test rules` to confirm expected output.

## 11. Designing Truly Actionable `runbook_url` Guides

A `runbook_url` is only valuable if an engineer woken up at midnight can **open, understand, and safely execute its steps** immediately.

An inadequate runbook:

```text
Runbook: https://wiki.example.com/observability
Content: "Check the system and restart if needed."
```

Problems:

- Generic landing page, does not match the alert.
- Gives no specific impact or queries to run.
- Unconditional "restart" command risks losing in-flight transactions.
- Lacks owner/escalation, rollback, or closure criteria.

A solid runbook should contain at minimum:

| Section | Required content |
| --- | --- |
| Alert identity | `alertname` and scope/version |
| Owner | Primary team, backup/escalation |
| Meaning | Expression, threshold, window, metric type |
| Impact | Affected services/customers and consequences |
| First response | Ordered steps for the first 2–5 minutes |
| Verification | Dashboard links, PromQL, logs/traces, freshness checks |
| Diagnosis | Hypothesis branches and checks |
| Mitigation | Safe actions, preconditions, approval authority |
| Rollback | How to revert if a change worsens state |
| Escalation | When to escalate and how via on-call system |
| Resolution | Criteria confirming SLO recovery and incident closure |
| Maintenance | Owner, last-reviewed date, links to related changes |

### 11.1. Use Stable URLs Independent of Individuals

Use paths keyed by alert type:

```text
https://runbooks.example.com/payments/checkout-high-5xx
```

Never link to temporary chat threads, unmerged PRs, personal files, or closed issues. If documentation reorganizes, maintain stable redirects rather than manually updating hundreds of rules.

### 11.2. Access Permissions and Incident Mode

A runbook accessible only behind an internal VPN may become unreachable when the network itself breaks. Maintain secure access policies, offline copies, or mirrors aligned with organizational security rules.

Never place sensitive data like tokens, passwords, SSH private keys, or personal info inside annotations or public runbooks. Alert payloads pass through multiple third-party integrations; include only minimal data needed for triage.

### 11.3. Should `runbook_url` Be Templated by Service?

You can use:

```yaml
annotations:
  runbook_url: 'https://runbooks.example.com/services/{{ $labels.service }}/high-5xx'
```

**Only safe when** every service genuinely has that page, `service` values are normalized/bounded, and URLs are tested. If one service lacks a page, responders hit a 404.

For critical alerts, static versioned/redirect-stable URLs are usually more reliable. Never interpolate raw user input into URLs due to broken-link and data-leak risks.

## 12. Complete Sample Runbook: CheckoutHigh5xxRatio

The following is a **runbook template for the owning team to fill with real system details**, not immediate instructions to modify production.

### 12.1. Identity

```text
Runbook: CheckoutHigh5xxRatio
Owner: payments
Backup/escalation: platform, database (based on investigation)
Default severity: critical
Service: checkout, production
Source: Prometheus alerting rule + HTTP counter
Symptom: HTTP 5xx ratio >5% over 5m window
Secondary condition: Traffic >10 requests/s
for: 5m, keep_firing_for: 2m
```

### 12.2. Step 0 — Confirm the Alert Is Trustworthy

1. Open the alert in Prometheus or Alertmanager.
2. Check `status=firing`, `alertname`, `service`, `cluster`, and start time.
3. Check target scrapes: `up`, recent errors, and whether metric names/labels just changed.
4. Confirm error ratio and request rate on the same cluster/service via PromQL.
5. Cross-check dashboard against request logs/ingress/traces to avoid being misled by an empty counter or missing replica.

Suggested queries:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

If the real metric is not `http_requests_total`, substitute the name from exposition. Never run meaningless queries and draw conclusions.

### 12.3. Step 1 — Isolate Blast Radius

- Only one cluster or multiple clusters?
- Only the payment route, all routes, or one dependency?
- Do HTTP 502/503/504 originate from ingress/proxy or application JVM?
- Which requests affect real end users?
- Was there a recent rollout, config change, certificate rotation, or dependency upgrade?

Example status breakdown if `status` label exists:

```promql
sum by(cluster, service, status) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

By instance (when metric carries `instance`):

```promql
sum by(cluster, instance) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Never add raw URLs or customer IDs to metric labels to "trace requests"; use logs/traces with correlation IDs.

### 12.4. Step 2 — Check Saturation and Dependencies

| Hypothesis | Priority signals |
| --- | --- |
| JVM CPU/GC saturated | CPU usage, GC pauses, thread pools, CPU throttling |
| DB connections exhausted | Connection pool active/max, pending, acquire timeouts |
| Slow database | Query latency, lock waits, disk I/O latency, pool wait |
| Gateway/network failure | Ingress 5xx, connection errors, TCP retransmits, pod endpoints |
| Single bad replica | Per-instance/pod error ratio, restarts, health probes |
| Load spike / retry storm | Request rate, concurrency, retries, downstream traffic |
| Incompatible deployment | Change timeline, logs, version labels (bounded) |

Only conclude a root cause when evidence aligns in time, route, and cluster with plausible causality.

### 12.5. Step 3 — Controlled Mitigation

Options **depend on context and authority**:

- If a new deployment correlates clearly with errors, propose rollback **through change/incident commander workflows** while safeguarding data integrity.
- If one replica is unhealthy, isolate or replace per dedicated runbook after confirming remaining replicas have headroom.
- If a dependency is overloaded, dial back concurrency/retry rates or enable graceful degradation if service policy allows.
- If DB pools are exhausted, never raise max pool size blindly without checking DB capacity and connection hold times.
- If a cluster or ingress outage occurs, escalate to platform per on-call rotation and invoke DR plans if criteria are met.

**Never instruct "restart all Pods" or "scale replicas infinitely" unconditionally** in a runbook: it can worsen outages, drop in-flight transactions, or trigger thundering herds.

### 12.6. Step 4 — Verify Recovery

- HTTP 5xx ratio and absolute error counts return to baseline.
- p95/p99 and throughput recover on the affected service/cluster/route.
- Dependency saturation and timeouts subside.
- No new errors or queue backlogs shift elsewhere.
- Alert transitions to resolved per Prometheus/Alertmanager mechanics.
- Responder records timestamps, decisions, changes applied, and evidence links.

### 12.7. Step 5 — Post-Incident

- Record incident summary and verified root cause.
- Fill missing context into the runbook.
- Review threshold, `for`, severity, and receiver: did the alert reach the right person on time?
- Add tests/observability improvements to prevent recurrence.
- Re-verify the runbook link still works with responder permissions.

## 13. `dashboard_url` Links Must Aid Triage Without Misleading

A useful Grafana URL should open the right service overview dashboard and support filtering by cluster/service.

Example annotation:

```yaml
annotations:
  dashboard_url: "https://grafana.example.com/d/checkout-overview"
```

When linking to specific queries, ensure:

- Dashboard UID/path is stable, never pointing to a personal draft dashboard.
- URL variables follow your Grafana syntax and are URL-encoded for special characters.
- Authentication and read permissions work for on-call engineers.
- Default time range is wide enough to show when the alert began.
- Datasource/cluster matches alert labels.
- No tokens, cookies, or secrets are embedded in the URL.

### 13.1. Never Use `dashboard_url` as a Substitute for `runbook_url`

Dashboards answer "what is happening?", whereas runbooks answer "what should I do, in what order, and under what safety checks?" A dashboard link is not a complete runbook.

### 13.2. Never Put Runbook Links Inside `summary`

A summary like:

```yaml
summary: "https://runbooks.example.com/payments/checkout-high-5xx"
```

does not describe the problem. Put the link in `runbook_url` so notification templates can render it as a dedicated link, and keep `summary` concise and readable.

## 14. Alertmanager Routing by `team` and `severity`

Labels only take effect once Alertmanager routing is configured to use them.

Lab `alertmanager.yml` example:

```yaml
route:
  receiver: fallback-triage
  group_by: ["cluster", "team", "alertname"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
        - severity="critical"
      receiver: payments-pager
      group_wait: 10s
      repeat_interval: 1h

    - matchers:
        - team="payments"
      receiver: payments-chat

    - matchers:
        - severity="critical"
      receiver: platform-pager

receivers:
  - name: fallback-triage
    webhook_configs:
      - url: "http://127.0.0.1:5001/fallback"

  - name: payments-pager
    webhook_configs:
      - url: "http://127.0.0.1:5001/payments-pager"

  - name: payments-chat
    webhook_configs:
      - url: "http://127.0.0.1:5001/payments-chat"

  - name: platform-pager
    webhook_configs:
      - url: "http://127.0.0.1:5001/platform-pager"
```

**Examples use hypothetical localhost endpoints**, not real notification channels. Without a webhook listener on port 5001, delivery fails even with valid route config. Replace receivers with your organization's pager/chat/ticket integrations and secure secrets before deployment.

### 14.1. Analyzing Route Order

Alertmanager walks the route tree from the root:

1. `team=payments` **and** `severity=critical` → `payments-pager`.
2. `team=payments` with any other severity → `payments-chat`.
3. `severity=critical` for teams not matching the prior two routes → `platform-pager`.
4. Everything else → `fallback-triage`.

By default, once a child route matches and `continue` is false, Alertmanager stops evaluating subsequent siblings. **Child route order matters greatly**.

Putting the broad `team="payments"` route before the specific `team="payments", severity="critical"` route sends critical alerts to chat instead of paging.

### 14.2. Fallback Must Have an Owner

`fallback-triage` must never be a silent black hole. It exists to catch:

- Alerts missing `team`.
- Newly introduced, unmapped severity values.
- Misspelled team names.
- Services that recently changed owners.
- Unconfigured new routes/receivers.

The goal is to turn **missing metadata** into a visible issue rather than silently dropping alerts. Production fallbacks must have an owner and triage SLA.

### 14.3. `group_by` Batches Notifications Without Changing Alert Identity

`group_by: ["cluster","team","alertname"]` batches multiple instances/pods of the same fault, cluster, and team into a single notification.

Never blindly batch **all alerts** into one group; dropping `team` mixes alerts across different owners. Adding `pod` can spawn hundreds of notification groups during a broken deployment.

Pick grouping keys that help responders view **one coherent incident**, not every label on the metric.

### 14.4. `group_wait`, `group_interval`, and `repeat_interval`

| Setting | Meaning |
| --- | --- |
| `group_wait` | Waits before the first notification to batch nearby alerts arriving together |
| `group_interval` | Cadence for checking new firing/resolved updates in an existing group |
| `repeat_interval` | Re-delivery interval when an unchanged alert group stays firing |

Values in the example are illustrative, not universal recommendations. Critical pages often need shorter `group_wait`, though too short sends multiple notifications before related alerts batch.

**Distinguish:** `for` belongs to the Prometheus rule; `group_wait` belongs to the Alertmanager route. A rule pending for 5 minutes is **not yet** firing, so `group_wait` cannot make it fire earlier.

## 15. Configuring Alert Delivery from Prometheus

To push firing alerts to Alertmanager, `prometheus.yml` needs `alerting` alongside `rule_files` and `scrape_configs`.

Lab example:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - "rules/checkout.rules.yml"

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - "127.0.0.1:9093"

scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "127.0.0.1:8080"
```

`127.0.0.1` only works when processes share the same network namespace. In Docker/Kubernetes use DNS/Service/IP reachable from **Prometheus**.

### 15.1. End-to-End Verification

- Prometheus Targets scrape cleanly.
- Rule file loads with zero evaluation errors.
- Alert meets condition and transitions `pending → firing` per `for`.
- Prometheus delivers alert to a valid Alertmanager endpoint.
- Alertmanager displays expected `team`/`severity` labels.
- Route selects the expected receiver.
- Actual receiver gets the notification.
- Notification template displays `summary`, `description`, `runbook_url`.
- On-call engineer can open the runbook and dashboard.

**A firing alert in Prometheus does not prove on-call received a notification**. Always verify both Alertmanager and the receiver.

## 16. Alertmanager Notification Templates Differ from Rule Templates

Prometheus alerting rules use:

```text
{{ $labels.service }}
{{ $value }}
```

Alertmanager notification templates use **alert group data** such as `.CommonLabels`, `.CommonAnnotations`, and `.Alerts`, depending on template context.

Illustrative *Go template* for a message-supporting channel:

```gotemplate
{{ range .Alerts.Firing }}
[{{ .Labels.severity }}] {{ .Labels.alertname }}
Team: {{ .Labels.team }}
Service: {{ .Labels.service }}
Summary: {{ .Annotations.summary }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
```

This snippet is an illustrative template body to place inside the appropriate field/template file of a real receiver. It is not full Alertmanager YAML.

### 16.1. Why Keep Them Separate?

Pasting `{{ $labels.service }}` directly into an Alertmanager notification template fails because `$labels` is not defined the way it is in Prometheus rules.

Conversely, `.Annotations.runbook_url` fits each alert inside Alertmanager, while `$value` belongs to Prometheus alert rules. The two template engines execute at **different stages and contexts**.

### 16.2. `.CommonAnnotations` May Not Suffice

When a group holds multiple alerts with different `runbook_url` values, `.CommonAnnotations.runbook_url` disappears because values are not identical across all alerts.

To guarantee every alert shows its own link, receiver templates should iterate over `.Alerts.Firing` and read `.Annotations.runbook_url` per alert.

## 17. Curbing Flapping Without Delaying Critical Incidents

An alert crossing threshold and returning immediately can cycle repeatedly:

```text
t0      t1      t2      t3      t4
OK ---- FAIL -- OK ---- FAIL -- OK
        ↑               ↑
  triggers alert  triggers alert again
```

Available mechanisms:

| Mechanism | Where configured | Effect |
| --- | --- | --- |
| `for` | Prometheus rule | Condition must hold for a duration before firing |
| `keep_firing_for` | Prometheus rule | Holds firing briefly after condition clears |
| `group_wait` | Alertmanager route | Waits to batch alerts before initial notification |
| `group_interval` | Alertmanager route | Controls update notification timing when group changes |
| `repeat_interval` | Alertmanager route | Limits repeat reminders while group stays unchanged |
| Silence | Alertmanager | Temporarily mutes notifications matching labels without editing PromQL |
| Inhibition | Alertmanager | Mutes certain alerts when a related higher-priority alert fires |

### 17.1. Never Use Excessively Long `for` Just to Cut Noise

A critical alert representing immediate outage impact may need a short `for` or none at all, per SLOs and false-positive tolerance.

Setting `for: 30m` just to "keep things quiet" leaves responders unaware for half an hour into an outage. Instead, refine queries, thresholds, traffic gating, grouping, and alert-quality reviews.

### 17.2. `keep_firing_for` Has Trade-Offs Too

`keep_firing_for: 5m` reduces resolved/firing churn, yet notifications stay firing **even after the underlying condition cleared** during the grace window.

Runbooks should distinguish "alert still firing under hold-down" from "metric currently above threshold." Avoid very long `keep_firing_for` on automated remediations or safety-critical signals needing instant accuracy.

## 18. Inhibition and the Risk of Masking Alerts

Suppose a service has both warning and critical rules for the same symptom. Alertmanager can **inhibit warnings** when a matching critical alert in the same scope is firing.

Illustration:

```yaml
inhibit_rules:
  - source_matchers:
      - severity="critical"
    target_matchers:
      - severity="warning"
    equal:
      - cluster
      - service
```

This is logic-illustrative only; integrate it into a tested Alertmanager config.

### 18.1. Verify All `equal` Labels Are Populated

If an alert **lacks `cluster` or `service`**, matching semantics can treat missing/empty labels as equal and inadvertently inhibit unrelated alerts. Never define broad inhibition assuming safety by default.

Add matchers constraining alert class or `alertname` when policy targets a shared symptom, and confirm scope labels exist on both source and target alerts.

### 18.2. Inhibition Does Not Override Team Ownership

A platform-team critical alert must not arbitrarily hide all payments-team warnings just for sharing a cluster. Suppression requires a designed and verified cause-and-effect link, not severity alone.

### 18.3. Silences Are Tools for Maintenance Windows

Silences must specify a reason, creator, expiration time, and narrow matcher scope. Never create permanent silences to ignore alerts missing runbooks or misrouted. Fix the underlying issue.

## 19. When Does an Alert Fail to Appear Despite System Failure?

Alerting rules rely on **PromQL output vectors**. If a query returns no series, Prometheus produces no alert instances.

Causes:

- Service vanished from discovery, leaving no current `up`.
- Counter only appears on traffic; 5xx numerator is missing.
- A `sum by` stripped `service`, causing route/matcher mismatches.
- Vector matching failed to pair numerator and denominator.
- Producer recording rule failed/lacked samples and consumer read stale data.
- Newly started Counter lacked enough samples for `rate`.
- Metric relabeling dropped data or duplicate series caused query errors.
- Prometheus rule evaluation missed cycles or timed out.

### 19.1. `up == 0` Does Not Catch Every Loss of Monitoring

```promql
up{job="checkout-api"} == 0
```

only detects targets **present in active discovery** whose scrapes fail. If a target disappears from service discovery, its `up` series may vanish.

To detect an expected Pod/service missing entirely, use Kubernetes/CMDB inventory or an independent metric with clean join/comparison logic; never treat `up==0` as comprehensive coverage for all disappearances.

### 19.2. Critical No-Data Alerts Require Clear Scope

If Prometheus drops scrapes for a few minutes during a rollout, a metric-absent alert can be critical or merely warning depending on blind-spot impact.

Distinguish:

- **Service down**: users cannot reach the service.
- **Target scrape down**: Prometheus cannot fetch data from target.
- **Rule evaluation failed**: alerting system cannot compute the condition.
- **No traffic**: could be an outage, or legitimate zero traffic.

Runbooks must guide responders to check before jumping to conclusions.

## 20. Avoiding Alert Storms and High-Cardinality Labels

A per-`pod` rule on a 300-Pod deployment can fire 300 simultaneous alerts. If each alert carries `request_id` or raw URLs, instance counts multiply far higher.

### 20.1. Favor Service-Level Symptoms Over Per-Pod Symptoms When Appropriate

Example service-wide 5xx ratio:

```promql
sum by(cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by(cluster, service) (
  rate(http_requests_total[5m])
)
```

When targeting service SLOs, aggregating by `cluster,service` sharply reduces fan-out compared to alerting per `instance`.

Per-Pod alerts still help diagnosis; differentiate their severity, receiver, and grouping from service-wide symptoms to avoid double paging.

### 20.2. Never Mutate Identity With Current Metric Values

Wrong:

```yaml
labels:
  team: payments
  severity: warning
  ratio: '{{ printf "%.3f" $value }}'
```

Right:

```yaml
labels:
  team: payments
  severity: warning
annotations:
  description: 'Current error ratio: {{ $value | humanizePercentage }}'
```

### 20.3. Avoid Overusing `version` or `pod_uid` in Service-Level Alerts

If a service-level alert keeps `version`, `pod_uid`, or `container_id`, rollouts fragment one symptom into multiple alert instances and disrupt grouping. Keep granular diagnostic labels in drill-down metrics rather than forcing every dimension onto the alert.

## 21. Testing Alert Rules with `promtool`

Unit tests ensure:

1. PromQL conditions hold at target timestamps.
2. `for` transitions pending/firing on schedule.
3. `severity` and `team` attach accurately.
4. `summary`/`description`/`runbook_url` render properly.
5. Healthy states never escalate to critical.

### 21.1. Create an Isolated Test Rule

File `lab-alert.rules.yml`:

```yaml
groups:
  - name: alert-metadata-lab
    interval: 1m
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          lab_checkout_5xx_ratio{
            service="checkout",
            cluster="lab"
          } > 0.05
        for: 2m
        labels:
          severity: warning
          team: payments
          environment: lab
        annotations:
          summary: 'Checkout has high HTTP 5xx on {{ $labels.cluster }}'
          description: "Error ratio exceeds 5% during evaluation window"
          runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
```

This lab uses a **simulated gauge** `lab_checkout_5xx_ratio`, rather than a ratio calculated from production counters, isolating alert logic and metadata for clarity.

### 21.2. Create Synthetic Series Unit Tests

File `lab-alert.test.yml`:

```yaml
rule_files:
  - lab-alert.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-alert-severity-team-runbook
    interval: 1m

    input_series:
      - series: 'lab_checkout_5xx_ratio{service="checkout",cluster="lab"}'
        values: '0.01 0.02 0.07 0.08 0.09 0.02'

    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutHigh5xxRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              cluster: lab
              severity: warning
              team: payments
              environment: lab
            exp_annotations:
              summary: "Checkout has high HTTP 5xx on lab"
              description: "Error ratio exceeds 5% during evaluation window"
              runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"

      - eval_time: 5m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []
```

Timeline:

| Time | Ratio | Condition `>0.05` | Expected state |
| --- | ---: | --- | --- |
| 0m | 0.01 | False | Inactive |
| 1m | 0.02 | False | Inactive |
| 2m | 0.07 | True | Pending starts |
| 3m | 0.08 | True | Pending, under 2m |
| 4m | 0.09 | True | Firing |
| 5m | 0.02 | False | Resolved / not firing |

`keep_firing_for` is omitted in this lab so alert clearing is easy to observe. Synthetic tests are illustrative; validate with `promtool`/Prometheus versions matching production.

### 21.3. Validation Commands

```bash
promtool check rules lab-alert.rules.yml
promtool test rules lab-alert.test.yml
```

- `check rules` verifies structure and loadable expressions/templates.
- `test rules` verifies outputs against synthetic inputs and expected labels/annotations.

Do not run lab commands inside the documentation repository; these are exercises for the learner.

### 21.4. Intentionally Inducing Failures

- Change `team: payments` to `payment`; label test will FAIL.
- Change `runbook_url` to another URL; annotation test will FAIL.
- Change `for: 2m` to `for: 4m`; firing expectation at 4m will FAIL.
- Change `summary` to reference missing `$labels.namespace`; rendered text will mismatch.
- Add `keep_firing_for: 2m`; expectations at 5m must be updated accordingly.

This turns "actionable metadata" into a **testable contract** instead of hand-writing YAML and hoping everything works.

## 22. Checking Routes and Receivers in Alertmanager

Check syntax via:

```bash
amtool check-config alertmanager.yml
```

Depending on Alertmanager and CLI version, additional commands test routing directly against config or API. Inspect `amtool --help`, `amtool config --help`, and docs for your running version instead of guessing incompatible flags.

### 22.1. Four Route Test Cases

| Alert labels | Expected receiver per lab config |
| --- | --- |
| `team=payments, severity=critical` | `payments-pager` |
| `team=payments, severity=warning` | `payments-chat` |
| `team=platform, severity=critical` | `platform-pager` |
| `team=unknown, severity=warning` | `fallback-triage` |

Never stop at YAML syntax checks. A syntactically valid routing tree can still have wrong match ordering that routes critical alerts into chat instead of paging.

### 22.2. Verify Notification Formatting Too

In a test environment:

1. Trigger a firing alert using an authorized test alert or lab rule.
2. Open Alertmanager UI/API and verify `team, severity` labels.
3. Point to a test receiver that does not touch production pagers.
4. Confirm notification renders `summary, description, runbook_url`.
5. Click runbook and dashboard links using an on-call account's permissions.
6. Verify grouping, duplicate handling, silences, and resolved notifications.
7. Confirm someone actually monitors the fallback channel.

**Never fire unannounced test alerts into production paging channels**; use staging receivers or approved maintenance windows.

## 23. Review Runbooks and Alerts Together

Treat alert changes like behavioral changes to the on-call system.

### 23.1. Pre-Merge Checklist

- [ ] `alert` name clearly states symptom without duplicating existing rules.
- [ ] `expr` measures proper metric/unit/window/scope; `rate` before `sum` on counters.
- [ ] `for` and `keep_firing_for` are deliberate and fit response urgency.
- [ ] `severity` uses valid values from organizational taxonomy.
- [ ] `team` points to an owner with an active rotation or triage channel.
- [ ] `cluster`/`service`/`environment` are accurate and preserve scope.
- [ ] Labels stay stable across evaluations; zero dynamic/high-cardinality values.
- [ ] `summary` is concise; `description` states clear threshold and unit.
- [ ] `runbook_url` opens, matches the alert, and avoids useless generic landing pages.
- [ ] Runbook includes verification, scoping, safe mitigation, escalation, and closure criteria.
- [ ] `dashboard_url` is accessible and properly scoped.
- [ ] `promtool check rules` and unit tests PASS in an appropriate environment.
- [ ] Alertmanager routes/receivers actually reach the right responders.
- [ ] Tested for missing metrics, boundary thresholds, and zero-error traffic.
- [ ] Fallback, grouping, and inhibition never mask critical alerts.
- [ ] Zero tokens/passwords embedded in annotations/URLs.

### 23.2. Ownership Review Flow

Rule authors are not always service maintainers. When adding a new alert:

1. Verify service owner against the real ownership directory.
2. Have the owning team review the condition and runbook.
3. Have on-call/platform review severity/routing.
4. Update rule code and runbook documentation together.
5. Assign someone to verify the alert post-deployment.
6. During ownership handoffs, update rule labels, route mappings, and runbooks/escalations systematically.

### 23.3. Post-Incident Review

Ask:

- Did the alert catch the symptom before users reported it?
- Was the page timing appropriate?
- Did the first routed team actually own it?
- Could responders open the runbook with on-call permissions?
- Which steps wasted time or need updates?
- Did duplicate alerts, misroutes, or missing data mislead responders?

Metadata proves its worth in **triage speed and response quality**, not label count.

## 24. Common Mistakes and Fixes

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| Prometheus firing yet no page | Unconfigured Alertmanager, broken route/receiver | Check alerting targets, Alertmanager UI, receiver errors |
| `severity=critical` goes to chat | Broad route precedes critical route, or bad matcher | Review child route ordering and `continue` |
| Payments alert goes to platform | Missing/wrong `team` or overwritten by group label | Check real label set, test rules and routes |
| Runbook URL returns 404 | Page moved, template missing label | Use stable URLs and link checks |
| Notification omits runbook | Receiver template skips `.Annotations.runbook_url` | Fix notification template |
| Alert keeps changing identity | Label embeds `$value`/timestamp | Move dynamic values to annotations |
| Multiple pages per outage | Per-Pod alerts, unsuitable grouping/inhibition | Design service-level symptom + grouping |
| Empty service in `summary` | `sum` expression stripped `service` | Preserve needed labels or fix template |
| Ratio alert empty with zero 5xx | Missing numerator counter | Controlled zero-fill on denominator, test no-data |
| Alert vanishes when target disappears | `up==0` misses targets dropped from discovery | Compare expected inventory against targets |
| Alert stops working after rule update | Metric name/labelset/recording producer changed | Test dependencies, raw PromQL, and group health |
| Critical page arrives too late | Overly long `for`, group/repeat pipeline, ingest lag | Measure timeline scrape → eval → AM → receiver |
| Alert flaps nonstop | Overly sensitive threshold, missing `for`/hold-down | Tune per SLO and evaluate `keep_firing_for` |
| Warnings suppressed too broadly | Missing/insufficient inhibition `equal` labels | Constrain source/target matchers and scope |
| Nobody claims new alert | Missing owner/fallback | Enforce `team` and actively triaged fallback |
| p95 formatted as `%` | Unit confusion on `$value` | Use seconds/ms matching expression |
| Alertmanager batches multiple teams | `group_by` omits `team` | Add `team` or split routes |
| Runbook instructs blind restarts | Lacks safety checks/approvals | Write decision tree, rollback, escalation |
| AM template fails in Prometheus rule | Different template contexts | Use `$labels` in rules and `.Labels` in AM |
| Critical on single failed request | Tiny traffic volume | Add SLO-based thresholds / traffic gate where suitable |
| Overly granular labels | Raw URL/`user_id`/`request_id` explosion | Normalize labels and scope |
| Syntax PASS yet routing wrong | `promtool` doesn't validate Alertmanager routing | Test with `amtool` and staging receivers |

## 25. Troubleshooting When a Critical Alert Goes to the Wrong Team

Suppose `CheckoutHigh5xxRatio` routes to platform instead of payments.

### Step 1 — Inspect the Alert Instance

Open Prometheus Alerts and confirm final alert labels:

```text
alertname="CheckoutHigh5xxRatio"
severity="critical"
team="payments"
service="checkout"
cluster="prod-east"
```

If `team` is missing or wrong, the bug lies in the **rule, group labels, or source expression**. Never patch Alertmanager to mask broken source labels.

### Step 2 — Check Which Route Matched

If labels are accurate yet receiver is platform:

- Review child route ordering.
- Verify matchers `team="payments"`, `severity="critical"`.
- Check if a broader `severity="critical"` route precedes it.
- Check `continue` on matching routes.
- Identify root receiver/fallback and inherited settings.

### Step 3 — Check Receiver Health

If Alertmanager picked `payments-pager` yet the pager stayed silent, check:

- Connectivity to external integration.
- Expired or wrong secrets/credentials.
- Provider rate limits.
- Receiver templates and config.
- Alertmanager notification delivery logs/metrics.

Do not blame the Prometheus expression when the fault sits in the delivery layer.

### Step 4 — Check Runbook and Permissions

Once notifications reach the right responder, open runbook/dashboard links using an on-call account—not the rule author's admin account—to confirm accessibility.

### Step 5 — Fix, Test, and Document

Update the rule/route per ownership policy, run unit tests, verify on staging, update incident notes, and confirm fallback still behaves cleanly.

## 26. Practice Scenarios: Classifying Four Alerts

### Scenario A — Checkout 5xx 12% for 8 Minutes

- Production service at 200 RPS.
- 5xx ratio exceeds 10%.
- Multiple payment routes failing to complete.
- Payments on-call holds mitigations and runbook.

**Suggestion:** `severity=critical`, `team=payments`; page directly with links to checkout high-5xx runbook and dashboard; tune expression/`for` to SLO.

### Scenario B — Lab Node `/var` Filesystem at 12% Free

- Test environment.
- No I/O errors; ample time for cleanup.
- Platform manages nodes.

**Suggestion:** `severity=warning` or `info` per policy; `team=platform`; capacity runbook checks filesystem, inodes, and fill rate without blindly deleting files.

### Scenario C — Prometheus Stops Scraping All Production Targets

- Target inventory shows exporters running yet Prometheus receives zero samples.
- Monitoring system has a blind spot.
- Observability team has on-call rotation.

**Suggestion:** `team=observability`, severity likely **critical** if losing visibility over tier-1 services; runbook covers discovery, network, scrape configs, and TSDB. Never assume customers lost service merely because monitoring went down.

### Scenario D — One Staging Pod Restarts Once

- Zero production traffic impact.
- Rollout underway.
- Restart counter ticks up by 1.

**Suggestion:** likely no page needed; possibly no alert, or `info`/dashboard per policy. Never mark every restart event critical.

## 27. Review and Interview Questions

**Q1.** Why should `severity` be a label rather than an annotation?

*Answer:* Alertmanager routes match on labels, and severity is a routing/priority attribute. Annotations cannot be used directly in route matchers.

**Q2.** Does `team: payments` automatically notify the payments team?

*Answer:* No. Alertmanager must have matching route matchers and a working receiver; verify delivery end-to-end.

**Q3.** Why avoid `value="{{ $value }}"` in labels?

*Answer:* Changing values mutate alert identity, causing flapping and alert storms. Place it in `annotations.description`.

**Q4.** Does Prometheus automatically call or validate `runbook_url`?

*Answer:* No. It is a conventional annotation holding a URL; rule authors and CI/on-call processes must validate both link and content.

**Q5.** If a rule uses `sum by(service)`, will `{{ $labels.pod }}` work?

*Answer:* You cannot rely on `pod` if the expression aggregated it away. Fix the template or expression.

**Q6.** Two child routes match. Which route wins?

*Answer:* In the default routing tree, Alertmanager evaluates routes in order; once one matches with `continue=false`, it skips remaining siblings. `continue=true` overrides this.

**Q7.** A critical alert is firing in Prometheus yet no notification arrives. First thing to check?

*Answer:* Verify Alertmanager target config, UI/API firing state, routes/receivers, and delivery errors; do not jump straight to editing PromQL.

**Q8.** How does `for: 5m` differ from `group_wait: 30s`?

*Answer:* `for` sets how long an alert waits before firing in Prometheus; `group_wait` delays the first notification of an alert group in Alertmanager.

**Q9.** When is `$value | humanizePercentage` appropriate?

*Answer:* When `$value` is a ratio in 0–1. Never use it on requests/s or `0/1` booleans from `bool`.

**Q10.** One rule covers 20 services yet hardcodes `team: payments`. What is wrong?

*Answer:* If services belong to multiple teams, alerts get assigned to the wrong owner. Split rules or use a reliable ownership map.

**Q11.** Why does a fallback receiver matter?

*Answer:* Catches alerts with missing/wrong `team`, unmapped severity, or unmatched routes so they get triaged rather than silently dropped.

**Q12.** If warning and critical fire together, can inhibition help?

*Answer:* Yes, when scope and source/target are properly designed; beware overly broad inhibition when labels are missing or empty.

**Q13.** Is a runbook saying only "restart Pod" enough?

*Answer:* No. It needs verification, safety preconditions, impact, approvals, rollback/escalation, and recovery criteria.

**Q14.** Why doesn't `promtool check rules` PASS guarantee on-call receives the right alert?

*Answer:* It does not validate Alertmanager routes/receiver secrets, delivery, permissions, or runbook links. End-to-end testing is required.

**Q15.** Should `request_id` be added to alert labels to aid investigation?

*Answer:* No. High cardinality and identity churn. Use logs/traces for request-specific data.

**Q16.** When a service has zero traffic, should you automatically emit 0 error ratio and conclude healthy?

*Answer:* No. No traffic/no data can indicate an outage or normal idle state depending on service. Use inventory and no-traffic alerts where expected.

**Q17.** Why doesn't `dashboard_url` replace `runbook_url`?

*Answer:* Dashboards display signals; runbooks guide verification, mitigation, rollback, escalation, and recovery checks.

**Q18.** If group labels set `team=platform` and rule labels set `team=payments`, which wins?

*Answer:* Rule-level labels override matching keys from group-level labels; always verify actual output.

## 28. Summary: Good Alerts Drive Clear Action

1. **`severity` and `team` are stable labels identifying, classifying, and routing alerts**. They only work when policies and Alertmanager routes actually consume them.
2. **`summary`, `description`, `runbook_url`, and `dashboard_url` belong in annotations**—explanatory context that avoids mutating alert identity when dynamic values change.
3. Severity should reflect **impact, urgency, and required action**, not merely a raw percentage threshold.
4. Every alert needs **one primary owning team**, an escalation path, and an actively managed fallback receiver.
5. **Runbook URLs must open reliably, match the incident, and provide safe steps**: verify → isolate blast radius → diagnose → mitigate → verify recovery → escalate/document.
6. Prometheus detects conditions; Alertmanager manages routing/grouping/inhibition; receivers must have verified delivery. Firing does not guarantee on-call received a page.
7. Keep `$value`, request IDs, raw URLs, and dynamic data out of labels to prevent identity churn and cardinality spikes.
8. Use `$labels`, `$value`, and `$externalLabels` accurately; verify surviving labels after aggregation and confirm `$value` units.
9. `for`/`keep_firing_for` differ from `group_wait`/`group_interval`/`repeat_interval`. Tune to SLOs and signal noise.
10. Test with `promtool check rules`, `promtool test rules`, and Alertmanager route/receiver tests in safe environments, covering no-data, missing owners, and critical escalation.
11. If an alert lacks an actionable response, **fix the rule, runbook, or policy** instead of decorating it with extra labels.
12. Review alert quality after incidents: right person, right time, working runbook, faster triage, and zero notification storms.

### Official References

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels, annotations, and template variables.
- [Prometheus — Template reference](https://prometheus.io/docs/prometheus/latest/configuration/template_reference/): `$labels`, `$value`, `$externalLabels`, Go template functions.
- [Prometheus — Template examples](https://prometheus.io/docs/prometheus/latest/configuration/template_examples/): summaries/descriptions and rendering alert metadata.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `exp_labels`, and `exp_annotations`.
- [Prometheus — Alerting configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `alerting.alertmanagers`, and `external_labels`.
- [Prometheus Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): route tree, matchers, receivers, grouping, timings, inhibition.
- [Prometheus Alertmanager — Concepts](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, inhibition, silences, deduplication.
- [Prometheus Alertmanager — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/): `.Alerts`, `.Labels`, `.Annotations`, and notification groups.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): writing high-impact alerts and reducing noise.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, functions for alert conditions.
