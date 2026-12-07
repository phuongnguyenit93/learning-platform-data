# Distinguishing Grafana-Evaluated Alerts from Prometheus-Evaluated Rules

## 1. Scenario: Same PromQL, Why Are There Two Places Raising Alerts?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects metrics, organizes labels/time series, stores TSDB data, evaluates PromQL, manages recording/alerting rules, and serves as a data source for Grafana. When an operations team creates an "API down" alert in Grafana, a fundamental question needs answering:

> **Who actually evaluates the alert condition — Grafana or Prometheus?**

Connecting Prometheus to Grafana lets Grafana **query** Prometheus data for charts. However, a rule created in Grafana Alerting as **Grafana-managed** is evaluated by **Grafana's scheduler**; Prometheus only **serves queries** and does not automatically gain a new alerting rule. Conversely, a rule in a `rules.yml` file loaded by Prometheus is evaluated by **Prometheus's rule manager**, even if you can **view** it inside the Grafana UI.

This distinction determines:

- **Where the rule definition lives:** Grafana's database/provisioning or Prometheus rule files.
- **Who runs evaluation, tracks Pending/Firing state, and fails if downed.**
- **How No Data, query errors, and missing series are handled.**
- **Where notifications are configured:** Grafana Alertmanager, Prometheus Alertmanager, or a specifically designed integration.
- **How testing, updates, rollbacks, audits, and preventing duplicate alerts for the same incident are managed.**

**Lesson objective:** understand the architecture of both alerting paths, configure one example for each path, predict resulting states and labels, choose the right responsible system, verify from UI/API, and plan migrations without gaps or double paging.

## 2. Two Concepts That Must Not Be Conflated

| Term | Exact Meaning |
| --- | --- |
| **Grafana-managed alert rule** | Rule **stored/managed and evaluated by Grafana**. Queries can read Prometheus, Mimir, Loki, or other alerting-capable backend data sources. |
| **Prometheus alerting rule** | Rule **loaded and evaluated by Prometheus** from configuration/rule files. It creates alert instances when the PromQL expression returns matching elements. |
| **Data source-managed rule in Grafana** | Rule **managed/evaluated by the data source system**; Grafana may display/manage it depending on the data source type. |
| **Prometheus data source** | Connection configuration allowing Grafana to **query metrics / read certain Prometheus resources**. Does not equate Grafana-managed with Prometheus-managed. |
| **Grafana Alertmanager** | Notification receiver/router/grouper/silencer inside Grafana Alerting; **not a PromQL evaluation engine**. |
| **Prometheus Alertmanager** | Receiver for alerts from Prometheus and supported clients performing routing/grouping/silencing/inhibition; **does not evaluate PromQL for Prometheus**. |

**Core point:** "Grafana uses Prometheus" describes the **data source**, whereas "Grafana-managed / Prometheus-managed" describes **ownership and the rule evaluation engine**.

## 3. Quick Comparison by Responsibility

| Question | Grafana-managed | Prometheus-evaluated |
| --- | --- | --- |
| Where is the rule created? | Grafana Alerting UI, or provisioning/API/Terraform | YAML files read by Prometheus or Prometheus config workflow |
| Where is the rule stored? | Grafana storage/configuration | Prometheus rule files/deployment |
| Evaluation engine? | Grafana alert scheduler / expression engine | Prometheus rule manager / PromQL engine |
| How does it read Prometheus data? | Grafana sends queries to the Prometheus data source | Prometheus reads its own local TSDB/query engine |
| Can it combine multiple data sources? | Yes, when backend plugins support Grafana Alerting | Not directly in local PromQL; data must reside in the queried system |
| Firing condition? | Grafana query + Reduce/Math/Threshold or equivalent condition | `expr` returning instant-vector elements plus `for` |
| Wait duration? | Pending period | `for` |
| Hold firing after recovery? | Keep firing for, Recovering state | `keep_firing_for`, remains Firing |
| No Data / Error | Configurable per-rule behavior (Grafana-managed) | Empty vector or evaluation error; needs separate rules/monitoring |
| Identity labels? | Output labels of Grafana expressions + rule labels | Labels from PromQL vector + rule labels |
| Where to inspect state? | Grafana Alerting → Alert rules/instances/history | Prometheus Rules/Alerts UI, `/api/v1/rules`, `/api/v1/alerts`, `ALERTS` |
| Typical notification path? | Grafana Alertmanager or configured external Alertmanager | Prometheus sends firing alerts to configured Alertmanagers |
| When Grafana is down? | Stops evaluating unless another Grafana HA evaluator exists | Keeps evaluating as long as Prometheus runs |
| When Prometheus is down? | Queries against Prometheus error / go No Data | That Prometheus evaluator itself stops running |
| Appears in Prometheus `ALERTS`? | **Not automatically** | Yes, with `alertstate` label while active |

**Version note:** Grafana and Prometheus evolve features, UIs, and APIs over time. This lesson uses the modern **Grafana Alerting** model rather than replaced *legacy dashboard alerts*.

## 4. Both Architectural Flows Side by Side

```mermaid
flowchart TB
  subgraph P["Path A: Prometheus-managed"]
    E["Exporters / applications"] --> SCR["Prometheus scrape + TSDB"]
    SCR --> PR["Prometheus rule manager<br/>expr, for, labels, annotations"]
    PR --> PA["Prometheus Alertmanager"]
    PA --> PN["Pager / chat / email"]
  end
  subgraph G["Path B: Grafana-managed"]
    SCR -. "Prometheus HTTP query API" .-> DS["Grafana data source query"]
    DS --> GE["Grafana alert scheduler<br/>Reduce / Math / Threshold"]
    GE --> GA["Grafana Alertmanager<br/>or external Alertmanager"]
    GA --> GN["Pager / chat / email"]
  end
```

**Simultaneous operation:** both Prometheus and Grafana can read the **same time series** and evaluate **two separate rules**. If both send to on-call, a single physical incident can generate **two alert identities and two notifications**. No default mechanism guarantees deduplication simply because they share PromQL or a datasource.

## 5. Prometheus-Managed Example: YAML Rule Loaded by Prometheus

Suppose Prometheus scrapes API targets and has:

```text
up{job="api",instance="api-1:8080"} 1
up{job="api",instance="api-2:8080"} 0
```

A rules file `api-alerts.yml`:

```yaml
groups:
  - name: api-health
    interval: 30s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
        keep_firing_for: 1m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "Scrape failed: {{ $labels.instance }}"
          description: |
            Target {{ $labels.instance }} in job {{ $labels.job }}
            has continuously reported up=0 for at least 3 minutes.
          runbook_url: "https://runbooks.example.invalid/prometheus/api-scrape-down"
```

This is an **illustrative file** and the runbook URL is not a real endpoint; replace metric names, labels, thresholds, owners, and runbooks for your real system.

### Prometheus Loads the Rule File

```yaml
# Excerpt from prometheus.yml
global:
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/api-alerts.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - "alertmanager:9093"
```

Prometheus reads `rule_files`, evaluates `up{job="api"} == 0` on the group's cadence, and pushes alerts to the Alertmanager configured under `alerting`.

### How the Expression Works

- `instance="api-1:8080"` has `up=1`, so it **does not appear** in the `== 0` output.
- `instance="api-2:8080"` has `up=0`, so the output contains an element with **value 0** and its labels.
- Because the returned element **is present**, Prometheus creates a Pending alert instance, transitioning to Firing if the condition persists for `3m`.
- `for` belongs to **Prometheus**, not Grafana's pending period.

**Do not use `up == bool 0` for this alert**: boolean comparison also returns healthy targets with value 0; alerting rules check **element presence**, rather than treating value=0 as false.

## 6. Updating and Verifying Prometheus Rules

Before deploying in an authorized environment:

```bash
promtool check rules ./api-alerts.yml
promtool check config ./prometheus.yml
```

Once the updated file is placed at Prometheus's mounted path, ops workflows can reload via **SIGHUP** or `POST /-/reload` **only if** `--web.enable-lifecycle` is enabled and the admin HTTP endpoint is protected. **Grafana does not need to be running for Prometheus to load rules**.

Verify via:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Or:

```promql
ALERTS{alertname="ApiScrapeDown",alertstate="pending"}
ALERTS{alertname="ApiScrapeDown",alertstate="firing"}
```

**Prometheus Alertmanager is not where `expr` is written.** Alertmanager only receives already-evaluated alerts and handles routing, grouping, silencing, and inhibition. Alertmanager configs never make Prometheus create rules if `rule_files` has not loaded them.

## 7. Grafana-Managed Example: Grafana Evaluates Data Provided by Prometheus

For equivalent logic in **Grafana Alerting**, create a new rule of type **Grafana-managed** (typically the default).

### UI Setup (Applies to Versions with Matching Configuration)

1. Go to **Alerting → Alert rules → New alert rule** (menu labels vary by version/config).
2. Name it, e.g. `ApiScrapeDownGrafana`, and pick the folder and appropriate edit permissions.
3. In **Query A**, select the **Prometheus data source**, Instant mode, query `up{job="api"}`.
4. Set the condition **IS BELOW 1** per **series** of A via Threshold/Reduce if required by the UI.
5. Choose an evaluation group running every **30s**, pending period **3m**, keep firing for **1m** if desired.
6. Attach static labels `severity=page`, `team=platform`; write annotations using result labels, impact, and runbook.
7. Deliberately configure **No Data** and **Error** policies rather than blindly accepting defaults.
8. Select a notification policy / contact point in Grafana Alertmanager or an integrated external Alertmanager.
9. Click **Preview** to inspect series and expected states, then save per team workflow.

**Why query `up` instead of `up == 0` in Query A?** In Grafana, an easier-to-control pattern returns **0/1 for every target with data**, then uses a Threshold checking **below 1** per instance. Using `up == 0` directly in Query A returns an empty vector whenever all targets are healthy, which can trigger **No Data** in Grafana-managed rules even when the true state is **zero targets down**.

### Note on Conditions with Labels

When Query A returns multiple instances, use **multi-dimensional alerts** (appropriate Reduce/Math/Threshold) to preserve `instance` and `job`. Avoid **Classic condition (legacy)** when alerting **per instance**: it tends to collapse into **one alert instance** and strip dimension labels from source series.

## 8. Grafana Expressions: A → Reduce B → Threshold C

A very common Grafana-managed pattern:

```text
Query A  (Prometheus, 5m range)
   |
   v
Expression B (Reduce: last)
   |
   v
Expression C (Threshold: B < 1)
   |
   v
Grafana scheduler determines Normal / Pending / Alerting
```

With `up`, an instant vector already gives one current value per series, so A can feed Threshold directly depending on version and UI. With range queries, Reduce converts each time series into a single comparable number.

| Component | Job | Common Confusion |
| --- | --- | --- |
| Query A | Queries data source via Grafana backend | **Prometheus returns data; it does not govern the Grafana rule** |
| Reduce B | Collapses range/time series to one number per labelset | Choosing last/mean/max changes meaning |
| Threshold/Math C | Identifies violating labelsets | Must preserve required dimensions |
| Scheduler | Evaluates on interval; tracks Pending/Firing/Recovering | Does not depend on anyone keeping a dashboard open |
| Notification routing | Sends active/resolved alerts via Alertmanager/contact points | Does not replace the evaluation step |

### Two Ways to Query `up` and a Dangerous Difference

```promql
# For Prometheus alerting rules: returns series only when failing.
up{job="api"} == 0

# For Grafana-managed Query A: returns 0/1 for each target with a sample.
up{job="api"}
```

In Grafana Threshold, set `A < 1`. When a target vanishes from discovery, `up` **no longer has an element** for that target; see the No Data / MissingSeries section below. Do not treat `A < 1` as a complete replacement for missing-target detection.

## 9. Why a Rule Visible in Grafana Is Not Necessarily Evaluated by Grafana

Grafana can **display data source-managed alert rules**. With **Prometheus** as a data source, current Grafana docs state:

- Enable **Manage alerts via Alerting UI** on the data source when you want Prometheus alert/recording rules displayed inside Grafana Alerting (depending on UI version).
- Grafana can **read and display** Prometheus rules in the Alerting UI.
- **You cannot create or edit Prometheus alert rules directly in Grafana** via data source-managed editing because Prometheus does not expose a Ruler API like Mimir/Loki.
- To modify Prometheus rules, edit **rule files / GitOps / operator configs** and reload/redeploy Prometheus per process.

This is a very common misconception:

```text
Rule visible in Grafana Alerting
               ≠
Rule evaluated by Grafana
```

### Distinguishing from Mimir/Loki

With **Grafana Mimir** and **Grafana Loki**, Grafana can support **creating/editing data source-managed rules** through their Ruler APIs. Even then, the rule is **still evaluated inside the data source backend**, not by Grafana's scheduler.

**Do not generalize "Grafana cannot edit data source-managed rules" to every backend.** For Prometheus, Grafana access is generally **view/import**; for Mimir/Loki, management capabilities differ. In Grafana Cloud, some pre-provisioned data source-managed styles are being restricted for new stacks; verify your version/plan policies.

## 10. Consequences of Where Rules Live and Where Evaluation Runs

### Prometheus-Managed

- Source of truth is **rule files** or Operator resources compiled into Prometheus configuration.
- The rule manager drives alert lifecycle; `for`/`keep_firing_for` are native Prometheus parameters.
- If Grafana stops, Prometheus **keeps evaluating rules** as long as Prometheus and Alertmanager are up.
- Editing a rule means updating config/rules with proper deployment permissions, not editing dashboard JSON.

### Grafana-Managed

- Source of truth is **the rule in Grafana DB/provisioning/API/Terraform**, as configured.
- The Grafana scheduler executes queries and expression evaluation.
- If the Grafana evaluator dies with no HA peer, **evaluation stops** for Grafana-managed rules even if the Prometheus data source stays healthy.
- If the Prometheus data source becomes unreachable, Grafana loses fresh metrics; **Error/No Data** and pipeline health must be handled.

### Key Automation Warning

**Never manage the same Grafana rule via both UI edits and provisioning files as competing sources of truth.** File-provisioned rules are often **locked from UI edits**, because reloads/restarts overwrite state from files. Similarly, in Prometheus-managed setups, GitOps/operators overwrite ad-hoc manual edits inside containers.

## 11. Comparing Clauses, Wait Times, and State Transitions

| Concept | Grafana-managed | Prometheus-managed |
| --- | --- | --- |
| Evaluation cadence | Grafana evaluation group interval | Prometheus `evaluation_interval` / rule group `interval` |
| Condition | Grafana query & expression/threshold | PromQL `expr` returning violating elements |
| Wait before firing | Pending period | `for` |
| Firing state | **Alerting** state | **Firing** state |
| Hold firing after condition clears | **Keep firing for**, often shown as **Recovering** | `keep_firing_for`, state generally stays **Firing** |
| No Data from query | Explicit configurable state/behavior | Empty vector usually emits no active alert for that labelset |
| Query error or timeout | Explicit configurable **Error** state/behavior | Rule evaluation fails; check logs/self-metrics, does not alert on itself by default |
| Single series vanishes | Stale/missing-series policy (Grafana-managed) | Instance drops from output; lifecycle follows Prometheus rules |

**Do not equate UI state names:** Grafana uses `Normal`/`Pending`/`Alerting`/`Recovering` plus `No Data`/`Error`; Prometheus typically uses `inactive`/`pending`/`firing`.

## 12. Timeline: Both Require Conditions to Persist

Suppose evaluation interval is `30s`, pending/`for` is `2m`, and `instance="api-2"` violates from 10:00:

| Time | Prometheus-managed | Grafana-managed |
| --- | --- | --- |
| 09:59:30 | Inactive | Normal |
| 10:00:00 | Pending starts | Pending starts |
| 10:00:30 | Pending | Pending |
| 10:01:00 | Pending | Pending |
| 10:01:30 | Pending | Pending |
| 10:02:00 | Firing | Alerting |
| 10:02:30: condition clears | Inactive, or stays Firing if `keep_firing_for>0` | Normal, or Recovering if Keep firing for >0 |

This timeline is **illustrative**, assuming steady schedulers, stable identity labels, sufficient samples, and zero query errors. Real timestamps depend on evaluation jitter, scrape timing, network latency, and scheduler execution ticks.

### Important Notes

- **Do not set interval=5m with Pending=1m** expecting firing after exactly 60 seconds; engines only detect state transitions on evaluation ticks.
- Grafana-managed and Prometheus-managed engines can evaluate **out of phase** even with the same 30-second interval, so firing timestamps need not match.
- A Grafana expression may Reduce a range while Prometheus `expr` evaluates an instant vector. When logic differs, do not claim the two rules are equivalent.

## 13. No Data: The Biggest Difference in Telemetry Outage Handling

Separate three distinct cases:

1. **Valid data equal to 0** — e.g., `up{instance="x"} 0`.
2. **No series at all** — empty vector, e.g., target removed from discovery.
3. **Unable to query** — query timeout, auth error, DNS failure, Prometheus data source down.

These three cases **are not the same**.

### Prometheus-Managed

```promql
up{job="api"} == 0
```

If `up` disappears completely, the expression **returns zero elements**, so this rule **does not fire** on target disappearance alone. You need a **separate** rule with `absent(up{...})`, expected target count checks, or Prometheus/Service Discovery health alerts.

```promql
# Fires only when NO up series exists at all for job api:
absent(up{job="api"})

# Individual tracked targets whose scrapes failed:
up{job="api"} == 0
```

`absent` **will not detect** one out of ten replicas disappearing while the other nine still emit `up`. Monitoring replica counts requires an inventory source.

### Grafana-Managed

Grafana Alerting lets you configure **No Data** handling when evaluation succeeds yet **returns no data**:

- **No Data (default in many versions)**: enters No Data state and can generate a `DatasourceNoData` alert.
- **Alerting**: treats missing data as a breach.
- **Normal**: treats missing data as healthy — risky because it masks telemetry loss.
- **Keep last state**: retains the prior state, reducing flapping while potentially masking prolonged data outages.

Exact behavior depends on pending periods and rule configuration. **Never assume Grafana treats an empty vector as good**, nor assume Grafana will page unless No Data notifications are routed.

## 14. `DatasourceNoData` and `DatasourceError` Are Not Application Errors

Grafana-managed rules can emit special alert instances:

```text
alertname="DatasourceNoData"
alertname="DatasourceError"
```

These instances often carry labels like `datasource_uid` and `rulename`, identifying **the affected query/rule**.

| State | Interpretation | Action |
| --- | --- | --- |
| `No Data` | Query succeeded, returned no matching data | Check time range, PromQL, labels, scraping, retention |
| `Error` | Query failed/timed out or data source error | Check Grafana backend ↔ Prometheus, auth/TLS/network/query load |
| `Alerting` | Values breached the rule condition | Investigate SLIs/metrics and user impact |
| `Normal` | Condition not breached per evaluated data | Does not prove all applications are healthy |

**Routing trap:** `DatasourceNoData` and `DatasourceError` carry **different labels** from the original rule. If a notification policy matches only `alertname="ApiScrapeDownGrafana"`, data source failure alerts can take a **different route** or get dropped unowned.

Design dedicated notification policies for `DatasourceNoData`/`DatasourceError`, e.g., routing to the observability team with owner/source context. **Avoid sending hundreds of duplicate pages** if one Prometheus outage causes a hundred Grafana rules to lose data.

## 15. Missing Series Is Not Quite the Same as No Data

Suppose Grafana query `up{job="api"}` returns two series on the first tick:

```text
up{instance="api-a"} 1
up{instance="api-b"} 0
```

On the next tick, only one remains:

```text
up{instance="api-a"} 1
```

The query overall **still returns data** (A), so it does not necessarily trigger **rule-wide No Data**. Yet dimension `api-b` **disappeared**.

For Grafana-managed alerts, current documentation describes **stale alert instances / MissingSeries**:

1. A prior alert instance had identity `api-b`.
2. That instance is absent from query results for a configured number of evaluation intervals (commonly **2** by default, depending on config).
3. Grafana can mark it `Normal (MissingSeries)`, resolve it, and evict it from active instances.
4. You may see annotation `grafana_state_reason=MissingSeries` in state history.

**System design:** MissingSeries **does not prove `api-b` recovered**. It only indicates the query no longer returns that instance. Alerting on vanished replicas still requires an independent **target inventory / desired replicas check**.

### Why It Differs from Prometheus

Prometheus-managed alerts derive directly from `expr` output on every tick; when a labelset stops appearing, the rule resolves active state per `for`/`keep_firing_for`. Grafana-managed rules apply their own policy for **disappearing series dimensions**, which matters during migrations because alerts can resolve at different times.

## 16. Query Errors: Grafana and Prometheus Handle "Erroring on Errors" Differently

Suppose the Prometheus query API returns `503` due to a query timeout.

### Grafana-Managed

The Grafana scheduler **acts as a client** calling Prometheus. When the query fails:

- Grafana marks **Error** or follows the rule-level error policy.
- It may emit `DatasourceError` for notification routing.
- Depending on config, it can map to Alerting, Normal, Keep last state, or Error.
- Rules have query-dependent states; separate **bad metrics** from **unreachable metrics**.

### Prometheus-Managed

Prometheus's rule manager evaluates PromQL locally:

- When query/rule evaluation fails, inspect self-metrics, logs, and the Rules UI/API.
- Do not assume a failing rule automatically fires an **alert about its own evaluation failure**.
- If the Prometheus process dies outright, its rules **stop running** and cannot page about Prometheus's own death.

**Critical practice:** set up **external meta-monitoring** covering both Prometheus and the Grafana alerting scheduler/Alertmanager. Never make an alerting system solely responsible for reporting its own failure.

## 17. Why `up==0` Should Not Be Copied Verbatim Between the Two Systems

The Prometheus alerting engine checks **presence of elements** in `expr`. Grafana-managed rules usually use **query + explicit condition/threshold**.

| Scenario | Prometheus `expr: up == 0` | Grafana query A=`up`, condition `A < 1` |
| --- | --- | --- |
| Target UP=1 | No element => inactive | A=1, threshold false => Normal |
| Target DOWN=0 | Element with value 0 => active | A=0, threshold true => Pending/Alerting |
| Target removed from discovery | No element => no alert | Series may transition via MissingSeries |
| Job has zero targets | Empty vector => rule inactive | Query-wide No Data, handled by policy |
| Prometheus query timeout | Local rule error if server fails eval | Grafana data source Error/timeout |

**Lesson:** match the two engines by **semantic intent** (target down), **not necessarily identical literal PromQL**. A faithful migration must test UP, DOWN, ABSENT, timeout, and stale source cases.

## 18. Second Example: Service Error Ratio

Suppose a Counter:

```text
http_requests_total{cluster="prod",service="orders",instance="a",status="200"}
http_requests_total{cluster="prod",service="orders",instance="a",status="500"}
http_requests_total{cluster="prod",service="orders",instance="b",status="200"}
http_requests_total{cluster="prod",service="orders",instance="b",status="503"}
```

Compute error ratio:

```promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

Illustrative output:

```text
{cluster="prod",service="orders"} 0.08
{cluster="prod",service="catalog"} 0.02
```

### Prometheus-Managed

```yaml
groups:
  - name: api-slo
    interval: 1m
    rules:
      - alert: ApiHigh5xxRatio
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{status=~"5.."}[5m])
            )
            /
            sum by (cluster, service) (
              rate(http_requests_total[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
          team: api
        annotations:
          summary: "5xx >5%: {{ $labels.service }}"
          description: "Measured ratio is {{ $value }}."
```

With `orders` at 0.08, Prometheus emits an element with value **0.08**, progressing Pending/Firing per `for`. `catalog` at 0.02 is excluded.

### Grafana-Managed

1. Query **A** = the ratio expression **without** `> 0.05`; Instant mode where appropriate.
2. Per-series Threshold: **A IS ABOVE 0.05**.
3. Evaluation interval **1m**, Pending period **10m**.
4. Labels `severity=warning`, `team=api`, retaining `cluster,service`.
5. Configure explicit No Data and Error policies.
6. Configure notification routing and annotations with Grafana templates.

**Why separate the threshold from PromQL in Grafana?** Letting Query A return ratios for both `orders` and `catalog` keeps Grafana aware of **normal series**. If Query A only returns breaching series, healthy services disappear from query output and can interact unexpectedly with MissingSeries/NoData handling.

### Numbers Are Not Official SLOs

`5xx` is only one failure mode; gateway timeouts, business errors returning HTTP 200, retries, or requests dropped before instrumentation may go uncounted. Both engines returning 0.08 **does not prove the metric accurately represents user experience**.

## 19. Why Two Alerts Can Differ Despite Using the Same Metric

Several reasons:

- **Different evaluation timestamps**: Grafana and Prometheus rarely evaluate on the exact same second.
- **Different query ranges**: Grafana range query + Reduce mean/last vs. Prometheus instant query with `rate(...[5m])`.
- **Step and lookback**: Grafana query window/step can differ from Prometheus rule evaluation.
- **Different data source**: Grafana might point to a different Prometheus replica, LB, Mimir, remote-read backend, or tenant.
- **Different fixed labels**: Grafana data source may inject custom headers/tenant IDs, while Prometheus rules read local TSDB.
- **Rollout lag**: a Prometheus recording rule may not have a fresh sample yet at Grafana query time.
- **Different No Data/Error semantics**: empty vector on one side vs. `DatasourceNoData` on the other.
- **Aggregation and reducer**: Query A=`sum by(service)(...)` followed by an extra Grafana Reduce step can strip dimensions.
- **Comparison direction**: `> 0.05` vs. `>= 0.05` differs at the boundary.

When comparing, record **exact query text, datasource UID/URL, evaluation timestamp, interval, reducer, threshold, labels, and data source status** before declaring either rule "wrong".

## 20. Alert Labels and Notifications Are Not Identical Just Because Names Match

In Prometheus:

```yaml
labels:
  severity: page
  team: platform
annotations:
  summary: "Target {{ $labels.instance }} down"
```

In Grafana-managed rules, you can also set `severity`/`team` labels, yet template syntax and variables reflect **Grafana's context**; never copy Prometheus template variables verbatim assuming identical behavior.

Aspects to compare:

| Property | Prometheus | Grafana-managed |
| --- | --- | --- |
| Rule name | `alert: ApiScrapeDown`, becomes `alertname` | Grafana rule title, with UID/organization/folder metadata |
| Labels from query | From `expr` vector | From dimensions surviving the query/expression pipeline |
| Custom labels | `labels: ...` in rule YAML | Labels in rule UI/provisioning |
| Annotation templates | Prometheus Go templates like `{{ $labels.instance }}` | Grafana Alerting template syntax for labels/values |
| Receiver routing | Prometheus Alertmanager | Built-in Grafana Alertmanager or configured external Alertmanager |
| Dynamic labels | Can reset identity and break `for` | Can spawn new identities and notification churn |

**Universal rule:** keep labels **stable** for identity and routing. Put live error values, durations, and descriptive details in **annotations**; never attach user IDs, request IDs, timestamps, or changing `$value` numbers to labels.

## 21. Notification Routing: Grafana Alertmanager vs. Prometheus Alertmanager

### Typical Prometheus Flow

```text
Prometheus rule manager
  -> Prometheus Alertmanager
     -> routing tree: team / severity / cluster
     -> group_wait, group_interval, repeat_interval
     -> silences, inhibition
     -> receiver: pager/chat/email
```

### Typical Grafana Flow

```text
Grafana alert scheduler
  -> Grafana Alertmanager (default in many setups)
     -> notification policies / contact points
     -> mute timings / templates
     -> receiver: pager/chat/email
```

Grafana can also **integrate an external Alertmanager** depending on capability/version, including Prometheus Alertmanager. However, it does **not automatically** send Grafana-managed alerts to that Alertmanager merely because Prometheus is configured as a *metrics data source*.

### Alertmanager Is a Receiver, Not an Evaluator

Two Alertmanagers can receive alerts for the same incident from two separate rules; conversely, one Alertmanager can receive alerts from **multiple evaluators**. Manage **notification paths** explicitly:

- Which rule is the source of truth?
- Which evaluator sends to which Alertmanager?
- Are labels stable and aligned with deduplication policies?
- Is an engineer creating a silence in what they assume is the "main" Alertmanager while notifications actually come from the other one?
- Is any contact point receiving two copies?

**Deduplication does not promise "same message text merges into one".** Alertmanager relies mainly on label fingerprints and grouping rules; two alerts with differing labels form two distinct identities.

## 22. When Grafana Is Only a Viewer for Prometheus Rules

A completely valid architecture:

```mermaid
flowchart LR
    P["Prometheus"] -->|/api/v1/rules and alerts| G["Grafana Alerting UI<br/>view-only for Prometheus rules"]
    P -->|"Firing alerts"| A["Prometheus Alertmanager"]
    A --> N["On-call notifications"]
```

Here:

1. Grafana displays Prometheus-managed rules so operators have a unified view.
2. Prometheus still owns the YAML, evaluation schedule, pending state, and alert dispatch.
3. Grafana UI **is not a critical dependency** in the production alerting path.
4. Grafana can go down while Prometheus + Alertmanager keep evaluating and sending notifications.

**Common trap:** seeing `ApiScrapeDown` in Grafana Alerting and deleting the Grafana data source thinking you "deleted the Grafana rule". Prometheus's YAML rule **remains intact and keeps firing**. Changing a data source connection only affects Grafana's **visibility/query path**, never Prometheus's rules.

## 23. Rules Grafana Can Create vs. Rules Prometheus Only Displays

According to current Grafana documentation:

| Type | Where Rule Runs | What Grafana UI Can Do |
| --- | --- | --- |
| **Grafana-managed** | Grafana | Create, edit, view, manage per permissions and provisioning |
| **Prometheus data source-managed** | Prometheus | **View** existing rules (when enabled); **cannot create/edit directly** via data source-managed editing |
| **Mimir data source-managed** | Mimir Ruler | Can create/edit when supported with proper permissions and API |
| **Loki data source-managed** | Loki Ruler | Can create/edit when supported with proper permissions and API |

Thus saying "Grafana manages our alert rules" is **underspecified**. Ask: "which rule type?", "which backend?", and "where are they stored?".

### Import/Convert Features Are Not Risk-Free Magic

Grafana offers tools to import data source-managed rules into Grafana-managed rules on supported versions. **Importing should not be assumed to automatically disable the old evaluator in every deployment**. Plan a proper cutover so two rules do not run and page simultaneously.

## 24. Provisioning: Managing Rules as Code Differs Between Systems

### Prometheus

```text
Git repository / Operator CRD / config management
  -> prometheus.yml + rule_files
  -> promtool check rules
  -> SIGHUP or authorized /-/reload
  -> Prometheus Rules API/UI
```

### Grafana-Managed

```text
Grafana Alerting UI / file provisioning / Terraform / Grafana Alerting APIs
  -> Grafana-managed rule definitions
  -> Grafana DB + scheduler
  -> Grafana Alerting UI / provisioning export
```

**Do not run `promtool check rules` directly on a Grafana rule provisioning file** with Grafana-specific schemas, as it is not Prometheus's `groups: - rules: - alert:...` format. Grafana has its own schemas/APIs and should be verified via UI/API, preview, and staging.

### Note on Grafana OSS/Self-Managed File Provisioning

File-provisioned resources are typically **locked against UI edits**; updates require editing the provisioning file and restarting/reloading provisioning per docs. In Grafana Cloud, local file provisioning has different constraints.

**Never mix two sources of truth:** never edit Prometheus rule YAML both inside a live Pod and via GitOps; never edit Grafana-provisioned rules in both UI and files without a clear sync strategy.

## 25. Pre-Computing Before Alerting: Where Do Recording Rules Sit?

A recording rule evaluates an expression ahead of time and writes the result as a new time series. It is not an alerting rule:

```yaml
# Illustrative Prometheus recording rule
groups:
  - name: api-aggregates
    rules:
      - record: service:http_errors:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
```

Prometheus produces the new `service:http_errors:rate5m` series. A **Grafana-managed alert** can query this series via the Prometheus data source and apply thresholds.

This enables a **hybrid** architecture:

```text
Prometheus scrape/TSDB
  -> Prometheus recording rules
     -> derived metrics
        -> Grafana-managed alert rules
           -> Grafana Alertmanager
```

In newer Grafana versions, Grafana-managed recording rules also have their own workflow, requiring a target/backend capable of receiving written samples. Do not assume every data source supports remote write or recording-rule targets.

### Evaluation Order Matters

If a Grafana alert reads a newly computed recording rule series, rollouts may hit **missing initial samples**, lag, or too short a `rate` window. Even if rule A runs before rule B, it does not guarantee samples are **immediately readable** in the backend. Design No Data policies and monitor freshness.

## 26. Fault Tolerance: When Something Dies, Which Alerting Path Stops?

| Scenario | Grafana-managed | Prometheus-managed |
| --- | --- | --- |
| Single Grafana instance dies (no Grafana HA) | No Grafana evaluator left for those rules | Keeps running if Prometheus is up |
| Prometheus query source dies | Grafana queries hit Error / No Data per connection | That Prometheus rule manager dies and stops evaluating |
| Grafana UI frontend errors while Grafana backend scheduler lives | Can still evaluate | Independent of Grafana UI |
| Prometheus queries work, Prometheus Alertmanager dies | Unaffected if Grafana routes elsewhere; affected if sharing that AM | Evaluates rules, but notifications fail |
| Grafana Alertmanager fails | Grafana can still evaluate, but notifications fail | Unaffected if Prometheus routes to its own AM |
| Grafana HA cluster still has surviving nodes | Continues evaluating per HA model | Independent of Grafana HA |
| Data lost because scrape target left discovery | Grafana queries lose series | Prometheus rules also lose series |
| Grafana and Prometheus point to a failing shared TSDB | Both at risk | Both at risk |

**Monitor evaluators and notifiers independently.** Never assume "Grafana down stops all alerts" (Prometheus may still run) or "Prometheus down stops all Grafana alerts" (Grafana may query other data sources).

## 27. HA and Query Load: Grafana-Managed Is Not Free

Per current Grafana Alerting HA documentation, by default **every Grafana instance in an HA cluster evaluates all Grafana-managed rules**; Alertmanagers coordinate best-effort to reduce duplicate notifications. This provides resiliency if a node fails, but **multiplies query load on Prometheus** by the number of Grafana nodes.

With 3 Grafana replicas each running 100 Grafana-managed Prometheus queries every 30s, backend query load scales accordingly—there is no single central evaluator splitting work by default.

Newer releases offer a **single-node evaluation mode** to reduce query load, trading off brief gaps during leader handoff. Enable it only after understanding your HA cluster config and verifying metrics.

### Prometheus HA Also Requires Explicit Design

Two Prometheus HA replicas typically scrape and evaluate rules independently; if both push to Alertmanager, configure **external labels and deduplication** properly to avoid double pages. Never assume identical rule names alone guarantee deduplication in all setups.

**Never leave mission-critical alerting on a single node/TSDB without external monitoring.**

## 28. Common Incident: Duplicate Alerts After Migration

Example:

```text
Prometheus:
  ApiHigh5xxRatio{cluster="prod",service="orders",severity="page"}
  -> Prometheus Alertmanager -> Pager

Grafana:
  ApiHigh5xxRatio{cluster="prod",service="orders",severity="page",folder="SLO"}
  -> Grafana Alertmanager -> Pager
```

Result: **two alert notifications** for one outage, because two evaluators and two notification pipelines ran independently.

### Sustainable Resolution

1. Pick an explicit **primary owner/evaluator** for each rule.
2. Test in staging or mute/reroute notifications on the trial rule.
3. Cross-check queries, thresholds, labels, intervals, and states.
4. Designate **one active paging path** at cutover.
5. After sign-off, disable/delete the legacy rule in its source of truth.
6. Audit both Alertmanager configs and silences—do not just delete a Grafana dashboard.

**Never change `severity` just to "avoid duplicates"**: altering severity changes routing and can suppress urgent pages or spawn conflicting identities.

## 29. Controlled Migration: Prometheus → Grafana

### Phase A — Inventory and Candidate Selection

Catalog:

- Rule name, YAML source, owner, Prometheus instance, and Alertmanager.
- PromQL, `for`, `keep_firing_for`, evaluation group/interval.
- Labels, annotations, and `cluster`/`service`/`instance` identity labels.
- Severity, receiver, silences, inhibitions, and escalation policies.
- Metric sources and SLO/tenant limits.

### Phase B — Condition Mapping

| From Prometheus | To Grafana-managed |
| --- | --- |
| `expr: up == 0` | Query A=`up` + threshold below 1; test No Data |
| `expr: rate(...[5m]) > 100` | A=`rate(...[5m])` + threshold above 100 |
| `for: 5m` | Pending period 5m |
| `keep_firing_for: 2m` | Keep firing for 2m (per Grafana behavior) |
| `labels` | Grafana labels preserving routing and identity |
| `annotations` | Grafana annotations/templates (verify syntax) |
| Prometheus group interval | Grafana evaluation group interval |
| Prometheus rule file | Grafana-managed rule provisioning/API/DB |
| Prometheus Alertmanager route | Grafana notification policy or explicit external AM |

**Do not treat this table as a blind 1:1 code conversion.** Grafana Reduce/Threshold, query type, No Data policies, and label semantics require separate QA.

### Phase C — Shadow Evaluation Without Paging

Run the Grafana-managed rule in an authorized environment with test routing or muted notifications. Never let both old and new rules page production on-call simultaneously.

### Phase D — Edge-Case Testing

Test: healthy, breaching, recovered, target missing, query-wide empty, query timeout, Grafana node restart, and Prometheus source down. Compare states, active alert instance counts, and labels.

### Phase E — Cutover and Rollback

Schedule a window, export/back up rules, switch routing cleanly, disable old rules via their source of truth, and verify both alerts and delivered notifications. If Grafana evaluation/notification fails, execute the planned rollback rather than leaving both running indefinitely.

## 30. Migrating Grafana → Prometheus Also Needs Equivalence Checks

If moving evaluation from Grafana to Prometheus:

- Grafana rules can combine **multiple data sources / Math expressions**, whereas Prometheus rules see only data queryable via PromQL in that Prometheus/Mimir/remote backend. Move or mirror metrics before migrating rather than copying Grafana expressions directly into Prometheus YAML.
- Grafana No Data/Error policies have no direct `expr` equivalent; build **separate `absent`/telemetry-health alerts**.
- Grafana Threshold/Reduce steps must translate into semantically equivalent PromQL (`avg_over_time` ≠ `last_over_time`).
- Preserve multi-dimensional `cluster/service/instance` labels in PromQL instead of over-aggregating.
- Update Prometheus `rule_files` and Alertmanager routing rather than merely deleting the Grafana rule.

**When this makes sense:** isolating foundational infrastructure alerts from Grafana, leveraging Prometheus's rule engine and `promtool` tests, or centralizing policies in Prometheus/Alertmanager. However, if a Grafana rule joins SQL, logs, and metrics across systems, direct migration to Prometheus is **not possible** without building a new metrics pipeline first.

## 31. Equivalence Testing with an Illustrative Data Table

Suppose source metric:

```text
Time      up{instance="api-a"}  up{instance="api-b"}
10:00:00            1                    1
10:00:30            1                    0
10:01:00            1                    0
10:01:30            1                    0
10:02:00            1                    0
10:02:30            1                    0
10:03:00            1                    1
```

Both rules use a 30s interval and 2m pending/`for`.

### Prometheus-Managed

```promql
up{job="api"} == 0
```

Assuming stable labelset for B, B enters Pending at 10:00:30 and Firing at the 10:02:30 evaluation; A stays inactive.

### Grafana-Managed

Query A:

```promql
up{job="api"}
```

Threshold: **A IS BELOW 1**, pending 2m. B enters Pending at 10:00:30 and Alerting at 10:02:30 assuming exact scheduler timing; A stays Normal.

### What If B Disappears at 10:01:30?

- Prometheus `up==0` omits B => Pending resets; **there is no evidence B recovered**.
- Grafana Query A still sees A while losing B => B enters the **MissingSeries** lifecycle.
- Both require contract-defined target inventory / missing telemetry monitoring.

**Conclusion:** both rules look identical when data is complete, yet **behave differently on absence**. Always test absence before swapping production evaluators.

## 32. Lab A — Inspecting Prometheus Rules Without Modifying Grafana

**Environment:** test Prometheus and Grafana with read permissions. Never execute in production.

### Step 1 — Run a Simple Query

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

### Step 2 — Inspect Prometheus Rules

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

If `ApiScrapeDown` is missing, the rule is not loaded in that Prometheus instance, or you queried the wrong instance/tenant. **Never rely solely on seeing a rule in the Grafana Alert rules UI**.

### Step 3 — Inspect State via PromQL

```promql
ALERTS{alertname="ApiScrapeDown",alertstate="pending"}
ALERTS{alertname="ApiScrapeDown",alertstate="firing"}
```

If there are no active instances, both return empty even though **the rule still exists**. Use the Rules API/UI to inspect rule definitions and health.

### Step 4 — Check Grafana's Display of Prometheus Rules

In the Prometheus data source settings, check the option controlling rule visibility in Grafana Alerting. **When view-only**, toggling Grafana data source display settings does not delete Prometheus's rules on disk.

## 33. Lab B — Creating a Controlled Grafana-Managed Rule with Synthetic Data

**Environment:** staging Grafana with a Prometheus data source and test contact point; **never** route to production notifications. Use `vector(0)`/`vector(1)` in PromQL so no exporter changes are needed.

### Step 1 — Always-Breaching Rule (Staging)

Query A on the Grafana Prometheus data source (Instant):

```promql
vector(0)
```

Threshold **A IS BELOW 1**, pending **1m**, evaluation interval **30s**. After enough ticks, an unlabeled alert instance enters **Alerting**. Give it a unique name like `GrafanaAlertingLabAlwaysBad` with identifiable team/test labels.

**Warning:** this rule intentionally breaches continuously. Create it only in staging with a test route, and **disable/delete it right after the lab**—never leave it in shared production.

### Step 2 — Always-Normal Rule

Change Query A to:

```promql
vector(1)
```

Threshold below 1 is false => **Normal** (assuming the expression pipeline adds no value-altering steps).

### Step 3 — No Data Behavior

Query A:

```promql
vector(1) > 2
```

This is a valid query returning an empty vector. Grafana enters **No Data** or the configured policy—**not threshold-false Normal** like `vector(1)`.

### Step 4 — Testing Error State

Use an **intentionally invalid PromQL expression in staging preview** or simulate an unavailable data source with approved test tooling if available. **Never stop a real Prometheus server** just to generate Error. Observe how Grafana surfaces query errors and routes `DatasourceError` in staging.

### Step 5 — Cross-Check Against Prometheus

Query `/api/v1/rules` or `ALERTS` on Prometheus. The lab's Grafana-managed rule **does not appear** as a Prometheus-managed alert rule in those endpoints.

### Step 6 — Clean Up

Disable/delete staging lab rules per policy, remove any unused test routes, and verify no always-firing `vector(0)` rule remains active.

## 34. Tracing the Origin of an Alert During an Incident

When on-call receives a notification:

| Clue | How to Verify |
| --- | --- |
| Alert name appears in Prometheus `/api/v1/alerts` | Likely Prometheus-managed; inspect `/api/v1/rules` and rule group |
| Alert appears only in Grafana-managed UI/history | Check Grafana rule UID, folder, and evaluation group |
| Alert shown in Grafana under data source-managed | Evaluated by Prometheus/Mimir/Loki; inspect the matching backend |
| Notification came from a Grafana contact point | Notified via Grafana, though still verify the source evaluator |
| Notification came from an external Alertmanager | Could come from multiple evaluators; inspect labels/source/receiver |
| `DatasourceError` fired | Check Grafana query/data source health before assuming app failure |
| Prometheus `ALERTS` is empty | Does not prove Grafana-managed alerts are inactive |
| Same service sends two pager messages | Check both Grafana and Prometheus rules for overlapping scope |

### Quick Origin-Tracing Runbook

1. **Capture alertname, labels, timestamps, and the sending Alertmanager/receiver**.
2. **Search Prometheus Rules/Alerts API** for the matching cluster/tenant.
3. **Search Grafana Alerting** and verify rule type (Grafana-managed vs. data source-managed).
4. Compare query expressions/thresholds, evaluation timestamps, data sources, and labels.
5. If duplicated, designate the primary rule owner and decommission/reroute the duplicate via change management.
6. If No Data/Error, inspect telemetry path and evaluator health before adjusting thresholds.
7. Document the source of truth and runbook for future incidents.

## 35. Which Engine Should You Choose per Scenario?

| Scenario | Reasonable Approach | Why |
| --- | --- | --- |
| Core infrastructure alert ("Prometheus scrape failed") | Usually **Prometheus-managed** + standalone Alertmanager | Avoids depending on Grafana when Grafana itself breaks |
| Multi-datasource alert (metrics + logs + SQL) | **Grafana-managed** if backend plugins support it | Grafana has a multi-source expression engine |
| Team manages GitOps rules via `promtool`/Operator | Keep **Prometheus-managed** unless a clear requirement demands change | Single source of truth, clean code review |
| New dashboard-centric rule in Grafana | **Grafana-managed** with clear owner and routing | Tight UI/provisioning integration with Alerting |
| Large-scale Mimir/Loki Ruler | Consider **data source-managed** on Mimir/Loki | Data source backend evaluates/manages rules at scale |
| SLO requiring zero dependency on Grafana UI/DB | Prefer Prometheus/Mimir ruler where appropriate | Removes dependency on Grafana evaluator |
| Prometheus-only data needing rich No Data/Error policies | Grafana-managed has an advantage | Dedicated data source states and routing |
| Rule already runs cleanly in production Prometheus | Don't migrate merely because Grafana has a "New alert" button | Migration adds risk and dual-system overhead |

**There is no universal answer that "Grafana is always better" or "Prometheus is always better".** Choose based on data sources, reliability requirements, governance, ownership, notification policies, HA, query cost, and QA capability.

## 36. Mistakes to Avoid When Treating Grafana Like Prometheus Alertmanager

| Misconception | Reality |
| --- | --- |
| "Grafana shows the rule, so Grafana evaluates it" | It may only be **viewing** a Prometheus data source-managed rule |
| "Adding a Prometheus datasource makes Prometheus aware of Grafana rules" | Grafana-managed rules evaluate inside **Grafana** |
| "Alertmanager runs PromQL" | Alertmanager **receives and routes** alerts; it never computes PromQL |
| "Empty `up==0` means every target is healthy" | The whole job may lack series or targets may have dropped from discovery |
| "Copying `up==0` to Grafana A + threshold gives identical logic" | Grafana No Data / MissingSeries semantics differ |
| "Grafana Pending period and Prometheus `for` behave identically" | Similar concept, different lifecycle and error handling |
| "Two alerts with the same name always deduplicate" | Differing labels/receivers/Alertmanagers can **double page** |
| "Grafana going down stops Prometheus rules" | Prometheus rules keep running as long as Prometheus lives |
| "Prometheus going down kills all Grafana rules" | Grafana can query other sources, though Prometheus-backed rules hit Error/No Data |
| "Prometheus `ALERTS` shows all Grafana alerts" | It does not automatically include Grafana-managed instances |
| "Editing the Grafana data source disables Prometheus rules" | Prometheus rules on disk remain untouched |
| "Both engines returning ratio 0.08 proves high SLO accuracy" | Still verify metric validity, population, cardinality, and missing data |
| "Grafana-managed rules need no HA planning" | Both scheduler and Alertmanager require HA and meta-monitoring |
| "Provisioned rules should be edited directly in the UI" | Provisioning source of truth locks or overwrites UI changes |

## 37. Scenario Exercises with Answers

### Exercise 1 — Identifying the Evaluator

**Prompt:** A Grafana-managed rule queries `rate(http_requests_total[5m])` from a Prometheus data source. Who evaluates the alert?

**Answer:** **Grafana's scheduler**. Prometheus only answers the query; it does not gain an `alert` in its rule files just because Grafana queried it.

### Exercise 2 — Prometheus Rule Visible in Grafana

**Prompt:** Grafana displays rule `NodeDiskNearlyFull` from a Prometheus datasource. Who governs Pending/Firing?

**Answer:** **Prometheus's rule manager**. Grafana is only viewing it (as a Prometheus data source-managed rule).

### Exercise 3 — Editing a Prometheus Rule Through Grafana

**Prompt:** A user wants to change `for: 5m` on a Prometheus rule directly inside the data source-managed Grafana UI.

**Answer:** With a Prometheus backend, Grafana **does not support creating/editing rules directly** in that UI. Update the YAML/Operator source, run `promtool check rules`, and reload/redeploy.

### Exercise 4 — Can Mimir/Loki Rules Be Edited?

**Answer:** Yes, when Ruler API config, version, and permissions support it; evaluation still runs on the Mimir/Loki backend rather than becoming Grafana-managed.

### Exercise 5 — When Grafana Dies

**Prompt:** Prometheus and Prometheus Alertmanager are still running.

**Answer:** Prometheus-managed rules **continue evaluating and notifying** via Prometheus Alertmanager. Grafana-managed rules rely on Grafana evaluators; if no HA node survives, new evaluations stop.

### Exercise 6 — When the Prometheus Query API Dies

**Answer:** Grafana-managed rules querying that Prometheus hit **Error/No Data** per failure mode and policy. Prometheus-managed rules on **the dead process itself** stop running; independent Prometheus servers keep running.

### Exercise 7 — `up==0` Returning Value 0

**Prompt:** In Prometheus, `up==0` returns a sample with value 0. Does the alert become active?

**Answer:** Yes. The Prometheus alert engine tests **whether output elements exist**, never treating `value=0` as boolean false.

### Exercise 8 — Grafana A=`up` and Threshold Below 1

**Prompt:** A has 1, B has 0, with `job/instance` labels. What happens?

**Answer:** A stays **Normal**, while B enters **Pending/Alerting** after the pending period, assuming a multi-dimensional condition preserving labels.

### Exercise 9 — Grafana No Data

**Prompt:** Query A returns an empty vector because the entire job vanished.

**Answer:** Depending on Grafana-managed policy, it enters **No Data**, emits `DatasourceNoData`, or switches to Alerting, Normal, or Keep last state. Never assume it definitely pages or that targets are healthy.

### Exercise 10 — MissingSeries vs. NoData

**Answer:** They differ. When series A remains while B disappears, it is a **missing dimension**; Grafana can resolve B via `MissingSeries` after the configured interval count rather than triggering query-wide No Data.

### Exercise 11 — Duplicate Notifications

**Prompt:** Both Prometheus and Grafana evaluate `ApiHigh5xxRatio` and page on-call.

**Answer:** This can generate **two alerts and two notifications**. Define a single owner, route, and cutover plan rather than assuming Alertmanager deduplicates by name alone.

### Exercise 12 — Prometheus `ALERTS` Empty While Grafana Is Alerting

**Answer:** Completely normal when the alert is Grafana-managed. `ALERTS` in Prometheus reflects only **Prometheus-evaluated alerts** on that server.

### Exercise 13 — Condition Mismatch

**Prompt:** Prometheus uses `expr: up==0`; someone configures Grafana Query A=`up==0` with Threshold `A > 0`.

**Answer:** Grafana's `up==0` returns value `0` for down targets, so `> 0` **never triggers**! Use Query A=`up` with condition below 1 or design and test an equivalent expression.

### Exercise 14 — Why Avoid Classic Condition for Per-Instance Alerts?

**Answer:** Classic conditions tend to collapse into **one single alert instance** even when multiple series breach; use multi-dimensional Reduce/Math/Threshold to preserve per-instance labels.

### Exercise 15 — Recording Rule Remains in Prometheus

**Prompt:** Prometheus computes `service:http_errors:rate5m`; a Grafana-managed rule queries that metric and applies a threshold.

**Answer:** **Prometheus evaluates the recording rule**, while **Grafana evaluates the alerting rule**. Rule engines differ even though both operate on the same metric pipeline.

### Exercise 16 — Grafana HA with 3 Replicas

**Prompt:** By default all Grafana instances evaluate rules. Can this multiply backend queries?

**Answer:** Yes; query load scales with the number of evaluators. HA Alertmanagers reduce duplicates best-effort without absolute guarantees. Single-node evaluation mode exists in supported versions with failover trade-offs.

### Exercise 17 — Grafana Rule Missing from Prometheus Rules API

**Answer:** Expected for Grafana-managed rules. Inspect Grafana Alerting UI / Provisioning APIs; never add `rule_files` to Prometheus just to "make them show up".

### Exercise 18 — A Rule Combining SQL and Prometheus

**Answer:** Grafana-managed alerting fits if both backend data sources support server-side alerting queries; local Prometheus rules cannot query SQL directly. Verify plugin support and connection reliability.

## 38. Checklist for Selecting and Operating Alert Evaluators

1. Clearly identified whether each rule is **Grafana-managed or Prometheus/data source-managed**?
2. Documented **where the rule is stored**, its source of truth, and who can edit it?
3. Confirmed whether Prometheus rules visible in Grafana are **view-only**?
4. When using a Prometheus backend, avoided assuming Grafana can edit Prometheus rules directly?
5. Verified whether evaluation runs on **Grafana scheduler** or **Prometheus rule manager**?
6. Verified which data source, URL/tenant/cluster is queried and reachable server-side?
7. Tested backend scheduler query reachability separately from Grafana UI/panel rendering?
8. Defined evaluation interval, Pending/`for`, and Keep firing for?
9. When Grafana uses range queries, verified Reduce last/mean/max matches the intended SLI?
10. Preserved multi-dimensional `cluster`/`service`/`instance` labels properly?
11. Avoided Grafana Classic conditions when per-instance alerts are required?
12. For Prometheus `expr`, understood **element presence is the active trigger**, even when value=0?
13. For Grafana Thresholds, verified comparison direction and numeric scale?
14. Defined policies separating **No Data** from value 0 and Error from No Data?
15. Assigned notification policies and owners for `DatasourceNoData`/`DatasourceError`?
16. Distinguished MissingSeries from query-wide No Data?
17. Added independent alerts for targets **missing from discovery**/inventory and Prometheus Down?
18. Configured external monitoring for Grafana scheduler and Grafana Alertmanager?
19. In Prometheus HA, verified external labels/dedup and Alertmanager clustering?
20. In Grafana HA, accounted for default multi-evaluator behavior and query load?
21. Mapped which Alertmanager receives alerts (Grafana, Prometheus, or external)?
22. Managed contact points, silences, inhibitions, and escalations in the **actual receiving Alertmanager**?
23. Prevented overlapping rules from **double paging** during dual-runs or migrations?
24. Verified dependent recording rules, their sources, labels, and sample freshness?
25. Run `promtool check rules` on **Prometheus rules**, never misapplying it to Grafana schemas?
26. Tested Grafana-managed rules via preview/staging across normal, breach, missing, and error states?
27. Enforced a single source of truth across provisioning files/Terraform/API/UI without overwrites?
28. Verified alert traceability via Prometheus `/api/v1/alerts` or Grafana Alerting UI/UID?
29. Confirmed real alerts **deliver end-to-end**, not just enter Firing?
30. Prepared a rollback plan with clear cutover timing and owners?
31. Documented handling of low traffic, missing telemetry, and sampling?
32. Included runbook/dashboard links while keeping secrets/PII out of annotations/notifications?
33. Verified who **externally** alerts if Prometheus goes down?
34. Documented which alerts still evaluate in Prometheus if Grafana goes down?
35. Checked current Grafana/Prometheus documentation for version-specific behaviors before adopting features?

**Summary:** The real distinction is not whether Grafana displays an alert, but **where the rule is stored and which engine evaluates it**. With **Grafana-managed** rules, Grafana executes queries and expressions, tracks Alerting/No Data/Error state, and notifies via Grafana Alertmanager or an external integration. With **Prometheus-managed** rules, Prometheus loads YAML from `rule_files`, evaluates `expr`/`for`, tracks Pending/Firing state, and notifies its Alertmanager. Grafana **can read and display Prometheus rules**, yet with a Prometheus data source that does not mean Grafana evaluates or can edit them. Always verify ownership, condition semantics, missing-data handling, HA behavior, and notification routes to avoid two costly failures: **missed incidents when an evaluator dies** and **duplicate pages when two evaluators run side by side**.

### Official Documentation

- [Grafana – Configure Grafana-managed alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/create-grafana-managed-rule/)
- [Grafana – Configure data source-managed alert rules (Prometheus view-only)](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/create-data-source-managed-rule/)
- [Grafana – Prometheus alerting datasource workflows](https://grafana.com/docs/grafana/latest/datasources/prometheus/alerting/)
- [Grafana – Alert rule evaluation and lifecycle](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/)
- [Grafana – No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/)
- [Grafana – Stale alert instances and MissingSeries](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/stale-alert-instances/)
- [Grafana – Queries and conditions](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rules/queries-conditions/)
- [Grafana – Alerting HA configuration](https://grafana.com/docs/grafana/latest/alerting/set-up/configure-high-availability/)
- [Grafana – Provision alerting resources via files](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/file-provisioning/)
- [Grafana – Alertmanager data source](https://grafana.com/docs/grafana/latest/datasources/alertmanager/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus – Configuration and rule_files](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – HTTP API rules/alerts](https://prometheus.io/docs/prometheus/latest/querying/api/)
