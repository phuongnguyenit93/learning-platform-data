# Creating Recording Rules and Alerts Testable with `promtool`

A team owning the `checkout` payment service wants to monitor its HTTP 5xx error ratio. The dashboard currently runs a long expression `sum(rate(...[5m])) / sum(rate(...[5m]))` on every refresh. The team decides to introduce **recording rules** to precompute rates and ratios, then add an alert when the error ratio exceeds 20% for three minutes with request volume above 1 request/second. The challenge is: how do you prove these rules **compute accurately, keep the right labels, stay quiet under low traffic, and never treat missing telemetry as a healthy service** before deploying them to live Prometheus?

This is a **comprehensive hands-on project** in the **OBSERVABILITY_METRICS_PROMETHEUS** module: covering Counter metric and label design, `rate` windows, recording/alerting rules, unit testing with `promtool test rules`, CI gating, safe rollouts, and troubleshooting discrepancies. Learners will build a reproducible project with **copyable `rules.yml` and `test.yml` files**, without needing a running Prometheus Server to evaluate test cases.

> **Safety convention:** all service/job names, samples, and endpoints are synthetic. The files appear **inline inside this lesson**; to run them, learners copy them into their own **authorized isolated sandbox**. Never edit production `prometheus.yml`, rules, or Alertmanager configs without approval. During authoring of this lesson, no test files were created outside this Markdown document and no runtime changes were executed.

## 1. Project Deliverables and Learning Objectives

Upon completion, learners will be able to:

1. Write two recording rules for **request rate** and **5xx rate**, plus one **error ratio** recording rule, all aggregated by `service`.
2. Explain why `rate` must run on **per-series Counters before `sum`** to handle Counter resets properly.
3. Choose unit-clear metric names and stable output labels suited for dashboards and alerting.
4. Write alert `CheckoutHigh5xxRatio` with a 20% threshold, a 1 req/s minimum traffic gate, and `for: 3m`.
5. Write an independent alert `CheckoutTelemetryMissing` using `absent_over_time` without coercing No data into a 0% error ratio.
6. Author test fixtures with `input_series`, `interval`, and `a+bxn` notation spanning multiple instances and status codes.
7. Use `promql_expr_test` to assert **metric name, full labelset, and value**.
8. Use `alert_rule_test` to verify **pending-not-firing**, real firing states, labels, and rendered annotations.
9. Design negative cases that **must not fire**: healthy traffic, zero traffic, and low-volume high-ratio traffic.
10. Run sandbox mutations proving the test suite catches regressions.
11. Integrate `promtool check rules` and `promtool test rules` into CI with a pinned Prometheus version.
12. Build a deployment/canary/rollback checklist without mistaking unit tests for live scrape, TSDB, or Alertmanager verification.

## 2. Deliverables and Acceptance Criteria

| Deliverable | Contents | PASS Condition |
|---|---|---|
| `rules.yml` | 3 recording rules + 2 alerting rules | `promtool check rules` PASSES |
| `test.yml` | 5 test scenarios and expected outputs | `promtool test rules` PASSES on matching release |
| Oracle table | Raw data, requests/s, errors/s, ratio | Hand calculations match PromQL |
| Alert contract | Severity/team/service/job, annotations, `for` | Matches expected pending/firing states |
| Regression demo | Intentional mutations make tests fail | Covers one label bug + one threshold/logic bug |
| CI gate | Rule validation and unit tests | Failures block merge |
| Rollout checklist | Canary, Targets/Rules API, alert routing, rollback | Unit tests never substituted for runtime QA |

**Acceptance principle:** a rule can return the **right number with the wrong labels**; an alert condition can match yet stay **pending**. Always verify metric names, full labelsets, series counts, and evaluation timing alongside numeric values.

## 3. Overall Testing Architecture

~~~mermaid
flowchart TD
  REQ["SLO: 5xx ratio & request volume"] --> RULE["rules.yml<br/>recording + alerting"]
  REQ --> ORACLE["Hand-computed oracle<br/>values + labels + timeline"]
  DATA["test.yml<br/>input_series, timestamps"] --> TOOL["promtool test rules"]
  RULE --> TOOL
  ORACLE --> TOOL
  TOOL -->|PASS| CI["CI gate + review"]
  TOOL -->|FAIL| FIX["Debug rules/fixtures/expected"]
  FIX --> TOOL
  CI --> CANARY["Sandbox/staging canary<br/>Targets + Rules + Alerts"]
  CANARY --> PROD["Approved production rollout"]
~~~

`promtool test rules` evaluates against explicitly declared test series, requiring **no connection to production data** and verifying neither exporter discovery nor real Alertmanager delivery. Use this layer to catch logic bugs early, then verify runtime behavior upon deployment.

## 4. Defining Business Requirements Before Writing PromQL

The `checkout` service exports a Counter:

~~~text
http_requests_total{
  job="api",
  service="checkout",
  instance="a",
  method="GET",
  code="200"
}
~~~

Rules specification:

- Total HTTP requests/s: sum rates across series with `job="api"`, retaining **only `service`**.
- HTTP 5xx requests/s: same scope filtered to `code=~"5.."` (assuming three-digit `code` labels).
- Error ratio: **total 5xx requests/s divided by total requests/s per service**, not an average of per-Pod ratios.
- High-ratio alert: `service="checkout"`, ratio **> 0.20**, request rate **> 1/s**, sustained for **3 minutes**.
- Missing telemetry alert: zero Counter samples seen for `checkout` over **10 minutes**, persisting for **2 minutes** before firing.

Thresholds and durations above are **educational defaults**, not universal production SLOs. In practice, confirm ownership, error budgets, minimum traffic floors, severities, and runbook links before merging.

## 5. Three Output Contracts: Value, Labels, and Timing

| Output | Type | Expected Labels | Unit |
|---|---|---|---|
| `service:http_requests:rate5m` | Recorded float sample | `service` | requests/s |
| `service:http_errors:rate5m` | Recorded float sample | `service` | 5xx requests/s |
| `service:http_errors:ratio5m` | Recorded float sample | `service` | Ratio 0..1 when valid |
| `CheckoutHigh5xxRatio` | Alert instance | `service,team,severity` | Pending / Firing |
| `CheckoutTelemetryMissing` | Alert instance | `job,service,team,severity` | Pending / Firing |

`service:http_errors:ratio5m` evaluates to `NaN` when both numerator and denominator equal 0; **do not** assume ratios always fall inside `0..1` under missing/idle data. When the denominator has **no series**, vector division returns an **empty vector**, distinct from `0/0 => NaN`.

Furthermore, recording rules attach a **new metric name** (`__name__`). A bare `sum by(service)(rate(...))` drops `__name__`, whereas `record:` restores the declared name.

## 6. Oracle Table for Scenario HIGH: High Ratio, Sufficient Traffic

Fixture with two instances in the same service and two status codes:

| Instance | 200 / min | 500 / min | Total / min | Errors / min |
|---|---:|---:|---:|---:|
| a | 60 | 30 | 90 | 30 |
| b | 120 | 30 | 150 | 30 |
| **Total** | **180** | **60** | **240** | **60** |

Because Counters climb linearly, at timestamp `10m` with full samples:

~~~text
requests/s  = 240 / 60 = 4
errors/s    =  60 / 60 = 1
error ratio = 1 / 4 = 0.25 (25%)
~~~

The high-ratio alert must stay pending initially and start **firing once the condition persists for `for: 3m`**. At `10m` it has lasted long enough to fire; at `2m` it has not.

## 7. Oracle Table for Scenario HEALTHY: Traffic Present, Below Threshold

The healthy fixture still receives **240 requests/min**, with only **30 errors/min**:

| Instance | 200 / min | 500 / min | Total / min |
|---|---:|---:|---:|
| a | 60 | 10 | 70 |
| b | 150 | 20 | 170 |
| Total | 210 | 30 | 240 |

Expected at `10m`:

~~~text
requests/s             = 4
errors/s               = 0.5
ratio                  = 0.125 (12.5%)
High5xxRatio alert     = NOT FIRING
MissingTelemetry alert = NOT FIRING
~~~

**Why use two instances?** With only one instance, mistakenly writing `sum by(instance)` could go unnoticed if checking numeric values alone; two instances with unequal rates expose both **cardinality and labelset** bugs.

## 8. Two Cases Never to Confuse with HIGH

**ZERO TRAFFIC (metrics still scraped):**

~~~text
Every Counter emits samples each minute without increasing.
requests/s = 0
errors/s   = 0
0/0 = NaN (non-finite float), not a 0 ratio.
High5xxRatio alert: NOT FIRING.
MissingTelemetry alert: NOT FIRING (series exist).
~~~

**LOW VOLUME, HIGH RATIO:**

~~~text
4 Counter series, each growing by 3 per minute.
requests/s = 4*3/60 = 0.2
errors/s   = 2*3/60 = 0.1
ratio      = 0.1/0.2 = 0.5
High5xxRatio alert: NOT FIRING because request rate 0.2 <= 1.
MissingTelemetry alert: NOT FIRING because samples exist.
~~~

The fifth scenario, **MISSING TELEMETRY**, has zero series matching `http_requests_total{job="api",service="checkout"}`. `absent_over_time(...[10m])` returns 1, and after `for: 2m`, `CheckoutTelemetryMissing` fires. Traffic remaining on another service like `search` must never mask `checkout` disappearing.

## 9. Preparing the Sandbox and Tool Versions

Learners create the two files from subsequent sections inside their own sandbox, e.g.:

~~~text
prometheus-rule-lab/
  rules.yml
  test.yml
~~~

No `prometheus.yml` or running Prometheus Server is required. Use a `promtool` binary matching your target Prometheus deployment release:

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

In container images and CI, pin exact versions or digests; avoid floating `latest` tags that alter PromQL semantics silently across upgrades. Run commands on your OS with matching paths, and keep real credentials or TSDBs out of the sandbox.

## 10. Why `rate` Must Come Before `sum`

Right:

~~~promql
sum by(service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Wrong semantically across Counter resets:

~~~promql
# Attempting to sum raw Counters instead of taking rates (do NOT use):
sum by(service) (http_requests_total)
~~~

Summing raw Counters does not produce request rates; plotted as traffic, it shows an ever-growing cumulative sum. Even in a subquery like `rate((sum by(service)(http_requests_total))[5m:1m])`, one Pod resetting while another grows hides the reset inside the combined total, yielding wrong rates. Handle resets at the **individual Counter series level** via `rate`, **then** aggregate.

## 11. Recording Rule Naming and Label Contract

Names:

~~~text
service:http_requests:rate5m
service:http_errors:rate5m
service:http_errors:ratio5m
~~~

follow the descriptive convention: aggregation level `service`, source metric, and operations/window. The `:rate5m` suffix does not automatically enforce a 5m range — **the `rate(...[5m])` expression does**.

Keeping only `service` and dropping `job,instance,code,method` in service-level SLIs ensures:

- Stable alert routing per service.
- No extra recorded series per ephemeral Pod.
- Immunity to cardinality churn when instrumentation adds `pod`, `revision`, or `instance`.
- Short, clean Grafana queries.

If cluster or region separation is needed, define a new explicit contract such as `sum by(cluster,service)` rather than accidentally leaking `region` via `sum without(instance)`.

## 12. Complete Artifact #1: `rules.yml`

Copy the **entire** YAML block below into `rules.yml` inside your **sandbox folder**. It places three recording rules and two alerts in **one group**, evaluated sequentially in declared order.

~~~yaml
groups:
  - name: checkout-sli
    interval: 1m
    rules:
      # 1) Total HTTP request Counter rate by service.
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      # 2) Total 5xx Counter rate by service.
      - record: service:http_errors:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )

      # 3) Ratio computed from the two recording rules above.
      - record: service:http_errors:ratio5m
        expr: |
          service:http_errors:rate5m
          /
          on (service)
          service:http_requests:rate5m

      # 4) High ratio with sufficient volume; hold pending for 3 minutes.
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            service:http_errors:ratio5m{service="checkout"} > 0.20
          )
          and on (service)
          (
            service:http_requests:rate5m{service="checkout"} > 1
          )
        for: 3m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "High 5xx ratio on {{ $labels.service }}"

      # 5) Missing request telemetry for checkout.
      - alert: CheckoutTelemetryMissing
        expr: |
          absent_over_time(
            http_requests_total{job="api",service="checkout"}[10m]
          )
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "No request telemetry for {{ $labels.service }}"
~~~

Here, the high-ratio alert has **two gates**: ratio above 20% and traffic above 1 req/s. Both recording rules share `{service="..."}`, so `on(service)` matches 1:1. If production metrics retain an extra label like `region` per service, aggregate or disambiguate explicitly before dividing.

## 13. Why Place All Five Rules in One Group?

Prometheus evaluates rules within **one group** sequentially at the same evaluation timestamp:

~~~text
T0: http_requests_total read over [5m].
  ↓
Record service:http_requests:rate5m.
  ↓
Record service:http_errors:rate5m.
  ↓
Record service:http_errors:ratio5m.
  ↓
Alert CheckoutHigh5xxRatio reads freshly recorded series.
  ↓
Alert CheckoutTelemetryMissing inspects source telemetry.
~~~

Splitting dependent rules across separate groups provides **no guaranteed cross-group evaluation order** at runtime. Unit tests accept `group_eval_order`, yet production deployments would suffer evaluation lag unless planned carefully. Keeping all five in one group keeps behavior simple and deterministic.

Never create circular dependencies across recording rules or emit identical metric names + labelsets from two separate rules. Validate with `promtool check rules` and rule linting before rollout.

## 14. Contract for the High-Ratio Alert

~~~text
alertname: CheckoutHigh5xxRatio
identity label: service="checkout"
added labels: team="payments", severity="warning"
condition: ratio > 0.20 AND requests_rate > 1
for: 3m
rendered annotation:
  summary="High 5xx ratio on checkout"
~~~

Neither `instance` nor `code` appears in the output because the recording rules already aggregated to `service`. This is a **service-level alert**; referencing `$labels.instance` in annotations produces empty text because that label was dropped.

When the condition first matches, the alert enters **Pending**. It becomes **Firing** only after matching continuously across `for: 3m` of rule evaluations. Alertmanager grouping/routing timers (`group_wait`, `group_interval`, `repeat_interval`) operate downstream and are **separate from `for`**.

## 15. Contract for the Missing-Telemetry Alert

~~~text
alertname: CheckoutTelemetryMissing
condition: absent_over_time(http_requests_total{job="api",service="checkout"}[10m])
for: 2m
expected labels synthesized by absent_over_time:
  job="api", service="checkout"
added labels:
  team="payments", severity="critical"
annotation:
  summary="No request telemetry for checkout"
~~~

`absent_over_time` outputs 1 only when **zero samples** match the selector over 10 minutes; a Counter present at value 0 does **not** trigger it. Even if `search` continues emitting metrics, `checkout` disappearing still triggers this alert.

Limitations to keep in mind:

- Does not distinguish intentional scale-to-zero from a dead exporter unless paired with an **expected service inventory**.
- Checks **whole-service** absence; it will not catch one vanished instance if another instance still emits telemetry.
- When Prometheus Server itself crashes, in-server alerts stop running — requiring independent external/HA monitoring.
- `10m` is the absence lookback window, while `2m` is the pending hold **after** the absence condition begins matching; do not conflate the two timers.

## 16. Synthetic Datasets Independent of Prometheus Server

`promtool` defines synthetic series as:

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0+60x15'
~~~

With `interval: 1m`, `0+60x15` produces **16 samples**: value `0` at `t=0m`, `60` at `t=1m`, ..., `900` at `t=15m`. Similarly, `0x15` creates 16 samples equal to `0`. This represents **periodic counter samples**, not 15 total requests.

Evaluate at `eval_time: 10m` so `rate(...[5m])` has plenty of samples and steady values. Do not check `rate` at `t=0m` because computing a rate requires at least **two** samples.

## 17. Key `test.yml` Directives

Fields:

| Field | Meaning |
|---|---|
| `rule_files` | Rule files loaded and evaluated by the test |
| `evaluation_interval` | Rule evaluation cadence (1m here) |
| `interval` | Input sample cadence inside a test group (1m here) |
| `tests[].name` | Independent scenario label |
| `input_series` | Synthetic metric series with labels and sample progressions |
| `promql_expr_test[].expr` | Expression evaluated at `eval_time` |
| `exp_samples` | Expected **complete labelset + value** |
| `alert_rule_test[].alertname` | Alert rule under test |
| `exp_alerts` | Expected **firing** alerts only (excludes pending) |
| `exp_labels`, `exp_annotations` | Rendered alert labels and annotations |

Each entry in `tests` has isolated series state with zero leakage across scenarios. `exp_samples: []` and `exp_alerts: []` assert an **empty vector**, not a sample whose value equals 0.

## 18. Designing Five Purpose-Built Scenarios

| Test Group | Data | Ratio | Volume Gate | Expected High Alert | Expected Missing Alert |
|---|---|---:|---|---|---|
| `high-traffic-high-errors` | 4 checkout Counters rising steadily | 25% | Passes (4 req/s) | Firing at 10m | No |
| `healthy-traffic` | 4 checkout Counters rising steadily | 12.5% | Passes (4 req/s) | No | No |
| `missing-checkout` | Data only for `search` service | N/A | N/A | No | Firing at 2m |
| `zero-traffic` | Checkout Counters present, flat at 0 | 0/0 NaN | Fails | No | No |
| `low-traffic-high-errors` | 4 checkout Counters rising 3/min | 50% | Fails (0.2 req/s) | No | No |

Testing the cases that **must not fire** is just as vital as testing the firing cases. A suite with only high-error fixtures can easily approve broken alerts that fire even with zero traffic.

## 19. Complete Artifact #2: `test.yml`

Copy the **entire** YAML block below (down to the closing code fence at the end of this section) into `test.yml` alongside `rules.yml` in your sandbox. Input data lives **solely inside `test.yml`** — no live exporter is needed.

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
group_eval_order:
  - checkout-sli

tests:
  # SCENARIO 1: high error ratio + sufficient request volume.
  - name: high-traffic-high-errors
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0+60x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0+30x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0+120x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0+30x15'

    promql_expr_test:
      # Raw aggregate expression loses __name__, retaining only service.
      - expr: 'sum by(service)(rate(http_requests_total{job="api"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 4

      # Recording rule assigns new __name__.
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 4

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 1

      - expr: 'service:http_errors:ratio5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.25

      # The service named ghost must NOT be invented by the rules.
      - expr: 'service:http_requests:rate5m{service="ghost"}'
        eval_time: 10m
        exp_samples: []

    alert_rule_test:
      # Not enough pending time to fire.
      - eval_time: 2m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      # Condition has remained true long enough.
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              team: payments
              severity: warning
            exp_annotations:
              summary: "High 5xx ratio on checkout"

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

  # SCENARIO 2: 12.5% errors, below the 20% threshold.
  - name: healthy-traffic
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0+60x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0+10x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0+150x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0+20x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 4

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 0.5

      - expr: 'service:http_errors:ratio5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.125

    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

  # SCENARIO 3: checkout gone, another service still has traffic.
  - name: missing-checkout
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="search",instance="x",method="GET",code="200"}'
        values: '0+60x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples: []

      - expr: 'absent_over_time(http_requests_total{job="api",service="checkout"}[10m])'
        eval_time: 10m
        exp_samples:
          - labels: '{job="api",service="checkout"}'
            value: 1

    alert_rule_test:
      # The missing condition is pending but not firing.
      - eval_time: 1m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

      # Condition has persisted for 2 minutes.
      - eval_time: 2m
        alertname: CheckoutTelemetryMissing
        exp_alerts:
          - exp_labels:
              job: api
              service: checkout
              team: payments
              severity: critical
            exp_annotations:
              summary: "No request telemetry for checkout"

      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

  # SCENARIO 4: all Counter series exist but remain at zero.
  - name: zero-traffic
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 0

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 0

      # Absence is NOT true when series are present with value zero.
      - expr: 'absent_over_time(http_requests_total{job="api",service="checkout"}[10m])'
        eval_time: 10m
        exp_samples: []

    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

  # SCENARIO 5: 50% errors but only 0.2 requests/second.
  - name: low-traffic-high-errors
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0+3x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0+3x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0+3x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0+3x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 0.2

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 0.1

      - expr: 'service:http_errors:ratio5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.5

    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []
~~~

**Important:** `promql_expr_test` verifies metric names and labels on recorded series; `alert_rule_test` lists **Firing alerts only**. A Pending state asserts `exp_alerts: []`. Never use `exp_alerts: []` expecting it to cover query parser errors; invalid queries fail the test and must be fixed.

## 20. Running the Test Suite and Reading `promtool` Output

Inside your **isolated sandbox** containing the two copied YAML files:

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

`check rules` checks YAML/PromQL syntax and linting; `test rules` evaluates rules against synthetic samples and compares outputs with expectations — requiring **no live Prometheus Server** or Alertmanager.

Example PASS output:

~~~text
Unit Testing:  test.yml
  SUCCESS
~~~

This is an **illustrative target output**, not an execution log from authoring this lesson. When a test FAILS, keep expected outputs intact and compare `exp` vs `got` closely — never alter tests to green without understanding the cause.

## 21. Asserting the Recording Rule's Metric Name

These two expressions:

~~~promql
sum by (service) (rate(http_requests_total{job="api"}[5m]))

service:http_requests:rate5m{service="checkout"}
~~~

both expect **value 4 req/s** in the HIGH fixture, yet carry different metric names:

~~~text
Bare sum by(...) expression:
  {service="checkout"} = 4

Recorded series:
  service:http_requests:rate5m{service="checkout"} = 4
~~~

`promql_expr_test` intentionally includes **both assertions**. This catches mistakes if someone alters `record:` to another metric name or accidentally drops `service`.

A recording rule's metric name is stored in TSDB's special `__name__` label; when validating output contracts, always check `__name__` alongside numeric values.

## 22. Asserting Labels and Cardinality: Right Number Can Still Be Wrong Service

The source emits four series across `instance=a|b` and `code=200|500`, also carrying `job=api,method=GET`. The recording rule:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

outputs **exactly one** series:

~~~text
service:http_requests:rate5m{service="checkout"} 4
~~~

Neither `instance`, `code`, `job`, nor `method` remains, since the rule defines service-level aggregation. Changing `sum by(service)` to `sum by(instance)` might still sum visually to 4 **if added by eye**, yet produces **two series** and loses `service` — causing unit tests asserting the exact labelset to FAIL.

In production, if `cluster` or `namespace` must be kept, update the **data contract and tests first** rather than retaining extra labels passively.

## 23. Asserting `ratio` as Total Errors Divided by Total Traffic

From the HIGH fixture:

~~~text
Success a =  60/min = 1 req/s
Failure a =  30/min = 0.5 req/s
Success b = 120/min = 2 req/s
Failure b =  30/min = 0.5 req/s

Global requests/s = 1 + .5 + 2 + .5 = 4
Global 5xx/s      = .5 + .5 = 1
Global 5xx ratio  = 1 / 4 = 0.25
~~~

In HEALTHY, total is 240/min and errors 30/min → ratio `0.125`. Testing both scenarios verifies thresholds and outputs; a HIGH-only suite misses bugs like an alert predicate that always triggers (`>= 0`).

**Never** compute `avg(rate(5xx) / rate(all))` across instances with unequal loads; per-instance ratios carry unequal weights, skewing arithmetic means away from the service-wide ratio. Divide summed numerators by summed denominators after taking per-series Counter `rate`.

## 24. Timeline for Testing HIGH Alert with `for: 3m`

With `evaluation_interval: 1m` and Counters running from minute 0 to 15:

~~~text
t=0m:   rate[5m] lacks 2 samples -> HIGH has no value yet.
t>=1m:  >=2 samples present; volume and ratio climb to steady levels.
t=2m:   under 3m pending hold -> not firing.
t=10m:  steady and continuously true across cycles -> firing.
~~~

In YAML:

~~~yaml
alert_rule_test:
  - eval_time: 2m
    alertname: CheckoutHigh5xxRatio
    exp_alerts: []
  - eval_time: 10m
    alertname: CheckoutHigh5xxRatio
    exp_alerts:
      - exp_labels:
          service: checkout
          team: payments
          severity: warning
        exp_annotations:
          summary: "High 5xx ratio on checkout"
~~~

This is an **excerpt**; the complete file stays in Section 19. To pinpoint the exact second Pending transitions to Firing, construct a fixture jumping immediately above threshold at a known tick and probe granular `eval_time` steps, keeping window boundary extrapolation in mind.

## 25. Timeline for Testing MISSING Alert with `for: 2m`

In MISSING, `search` emits data while **no `checkout` samples exist**:

~~~text
t=0m:  absent_over_time(...checkout...[10m]) returns 1
       -> MISSING condition matches for the first time, Pending.
t=1m:  still Pending, not yet firing.
t=2m:  condition persisted continuously for 2 minutes -> Firing.
t=10m: still absent -> stays Firing.
~~~

Testing at `1m` expects `exp_alerts: []`; at `2m`, expects an alert carrying `job=api`, `service=checkout`, `team=payments`, and `severity=critical` (synthesized from exact matchers in `absent_over_time` plus added rule labels).

**Practical nuance:** if `checkout` had samples prior to `t=0`, the alert waits a full **10m of zero matching samples** plus **2m pending** before firing. In this unit test, `checkout` is absent from `t=0`, so the very first evaluation enters Pending immediately; never assume live production telemetry outages always fire 2 minutes after the last scrape.

## 26. Why ZERO Scenario Must Not Trigger “Missing”

With `values: '0x15'`, each Counter has **16 samples** all equal to 0. `rate` equals 0, so:

~~~text
request rate = 0
error rate   = 0
ratio = 0/0  = NaN
absent_over_time(...[10m]) -> empty vector (samples exist)
~~~

In the test file, we assert `value: 0` for request/error rates and `exp_samples: []` for absence, while both alerts stay **unfired** at `10m`.

Never tack `or vector(0)` onto ratios and erase the distinction between **zero traffic** and **no telemetry**. Even if an SLO contract defines idle traffic as “zero errors”, track telemetry absence independently so broken instrumentation stays visible.

## 27. Why a 50% Ratio Does Not Fire in Scenario LOW

All four Counters grow by only 3 per minute:

~~~text
Total requests = 4 × 3/min = 12/min = 0.2 req/s
5xx errors     = 2 × 3/min =  6/min = 0.1 req/s
Error ratio    = 0.1 / 0.2 = 0.5 = 50%
~~~

`0.5 > 0.20` is true, while `0.2 > 1` is false. `and on(service)` passes LHS series only when RHS still matches after `> 1`, suppressing noisy low-volume paging.

Volume gates do not excuse ignoring rare critical errors. If failing a single low-volume payment transaction is unacceptable, pair this with availability checks, synthetic probes, or absolute failure count alerts per your threat model.

## 28. When `promql_expr_test` Expects Empty Output

In MISSING:

~~~yaml
- expr: 'service:http_requests:rate5m{service="checkout"}'
  eval_time: 10m
  exp_samples: []
~~~

Even though `search` generates `service:http_requests:rate5m{service="search"}`, filtering for `checkout` must return empty.

In HIGH:

~~~yaml
- expr: 'service:http_requests:rate5m{service="ghost"}'
  eval_time: 10m
  exp_samples: []
~~~

This negative check confirms rules never invent data for non-existent services. **Never** replace `exp_samples: []` with `value: 0`; a present sample holding 0 is semantically distinct from empty.

## 29. `fuzzy_compare` Only Tolerates Tiny Float Rounding

Setting `fuzzy_compare: true` handles **mantissa least-significant-bit rounding** in floating-point arithmetic, never meaningful logic discrepancies:

~~~text
Expected 0.25, got 0.25    → ok
Expected 0.125, got 0.125  → ok
Expected 0.25, got 0.5     → logic/threshold error, never ignore
Expected service label, got instance label → contract violation, not float noise
~~~

Because `increase()` and `rate()` extrapolate across window edges, extending fixtures with Counter resets or scrape gaps requires checking your Prometheus engine version carefully rather than assuming raw `(last - first) / window`.

## 30. When Two Recording Rules Depend on Each Other

In `rules.yml`, the ratio rule reads **both recorded rate metrics**:

~~~promql
service:http_errors:rate5m
  / on(service)
service:http_requests:rate5m
~~~

Reordering the ratio rule *before* the rate rules in the same group forces it to read stale samples from the previous evaluation (or empty on the first tick). Because rules inside one group evaluate **sequentially** at a single timestamp, putting rates first avoids lag.

When splitting across multiple groups:

~~~yaml
group_eval_order:
  - checkout-rates
  - checkout-ratio
  - checkout-alerts
~~~

`group_eval_order` controls evaluation sequence **inside unit tests**, yet **does not enforce ordering across production rule groups** — redesign dependencies or account for group evaluation lag if splitting groups in production.

## 31. Source Counter Reset and Test Extension

Simulating a process restart:

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0 60 120 180 10 70 130 190 250 310 370'
~~~

At minute 4, the Counter drops `180 → 10` on reset. Taking `last - first` directly gives low or negative changes, whereas Prometheus `rate()` detects resets and compensates automatically.

To extend the test suite:

1. Add a separate `tests[]` group where one instance resets and another does not.
2. Compute `rate(counter[5m])` **per series**, then `sum by(service)`.
3. Run under your pinned `promtool` version and inspect extrapolation at `eval_time: 4m, 5m, 8m`.
4. Compute exact expectations using the engine's behavior at each step rather than naive `last - first`.
5. Confirm `service` labels hold and zero negative dips appear.

This is an **optional extension**, kept separate from the base pair of files to preserve clean hand-calculable oracles.

## 32. Scrape Gaps and Staleness Make `rate` Empty

Fixture syntax supports `_` for missing samples and `stale` for stale markers:

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0 60 120 _ _ stale _ _'
~~~

Unlike a 0 sample:

- `_`: missing sample slot; instant selectors still look back within delta.
- `stale`: marks the series stale so subsequent instant selectors ignore prior values.
- `rate(...[5m])`: evaluates only when at least two valid float samples appear inside the window for **that series**.
- When no valid error numerator exists, vector division turns **empty**, not 0% errors.

Note Prometheus v3 changed range selector boundary inclusivity (left-open, right-closed) relative to some v2 behaviors; pin `promtool` versions in CI and test boundaries explicitly during upgrades.

## 33. Label Contracts That Must Never Break

Source metrics may carry:

~~~text
job, instance, service, method, code
cluster, namespace, pod, revision, replica (environment-dependent)
~~~

Our service-level rule enforces `sum by(service)` so only `service` remains, which:

- Keeps recorded cardinality small relative to per-Pod series.
- Prevents `pod`, `instance`, or `revision` churn during deployments from fracturing charts or alerts.
- Keeps alert routing stable.

**Risk:** if multiple clusters share `service="checkout"` in one Prometheus/remote store, `sum by(service)` merges clusters. Upgrade the contract to `sum by(cluster,service)` when multi-cluster isolation is needed, and update unit test labels accordingly.

In HA remote backends, summing two un-deduplicated Prometheus replicas doubles request rates while keeping error ratios deceptively unchanged (since numerator and denominator both double). Always test **request rates** and HA deduplication directly, since offline fixtures do not cover remote sharding/dedup.

## 34. Consuming Recorded Metrics with Proper Semantics

Recorded outputs:

~~~promql
service:http_requests:rate5m
service:http_errors:rate5m
service:http_errors:ratio5m
~~~

differ from raw Counter `http_requests_total`:

| Metric | Logical Type | Apply `rate()` Again? |
|---|---|---|
| `http_requests_total` | Raw Counter | Yes, to measure throughput |
| `service:http_requests:rate5m` | Gauge-like precomputed rate | **No** |
| `service:http_errors:rate5m` | Gauge-like precomputed rate | **No** |
| `service:http_errors:ratio5m` | Gauge-like precomputed ratio | **No** |

Never wrap `rate(service:http_requests:rate5m[5m])` in dashboards as if it were still a Counter. For 30-minute error ratios, write rules matching the 30m counters rather than calling `avg_over_time` on ratios and pretending it is traffic-weighted.

## 35. Interpreting `promtool check rules` Errors

Common failures:

| Category | Example | Fix |
|---|---|---|
| YAML indentation | Misaligned `expr:` block | Check group/rules nesting and YAML syntax |
| PromQL syntax | Missing `)` or `[5m]` | Run `promtool check rules` |
| Invalid rule name | Malformed `record:` string | Follow metric naming rules |
| Invalid label keys | Disallowed label characters | Fix `labels` per data model |
| Duplicate rules | Colliding output name + labelset | Deduplicate or partition cleanly |
| Schema field type | `interval: 60` instead of duration | Use `1m` or `60s` |
| Lint warnings | Duplicate or naming convention hints | Check `--lint` flags/version |

Passing `check rules` never proves ratio math or firing timings; always run **unit tests** afterward.

## 36. Interpreting `promtool test rules` Failures

Example failure:

~~~text
exp:
  service:http_errors:ratio5m{service="checkout"} 0.25
got:
  service:http_errors:ratio5m{service="checkout"} 0.75
~~~

Inspect likely bugs: numerator filtering `code="200"` instead of `code=~"5.."`, wrong job/service in denominator, duplicate scrapes, or wrong fixture arithmetic. If `got` prints:

~~~text
service:http_errors:ratio5m{instance="a"} ...
service:http_errors:ratio5m{instance="b"} ...
~~~

the bug is **labelset/cardinality**, not just numeric calculation.

On alert test failures, check rendered `exp_labels` and `exp_annotations`; mismatched `team` or `severity` fails the assertion even when the trigger condition passes.

## 37. Running Targeted Tests While Debugging

Check `--help` on your installed `promtool` version; supported flags commonly include:

~~~bash
# List supported flags in your release:
promtool test rules --help

# Filter scenarios by regex:
promtool test rules --run 'high-traffic-high-errors' test.yml

# Print detailed evaluation trace (if supported):
promtool test rules --debug test.yml

# Show colored diffs between expected and actual (experimental in some releases):
promtool test rules --diff test.yml
~~~

Once fixed, always re-run the **full test suite**, not just the isolated `--run` group, to catch regressions across healthy or missing scenarios.

## 38. Unit Tests Do Not Replace Prometheus/Alertmanager Runtime

| Verified by `promtool` | Still Requires Post-Deploy Verification |
|---|---|
| Valid rule syntax | Did live Prometheus reload the rule file? |
| Correct math on fixture | Do live exporters emit identical labels/status codes? |
| `for` timing on synthetic steps | Does rule group evaluation miss iterations? |
| Expected alert labels/annotations | Do Alertmanager routes, silences, and inhibitions work? |
| `rate` across sample progressions | Do live scrape intervals, jitter, or gaps behave cleanly? |
| Service-level output labels | Do HA replicas/shards/remote storage deduplicate cleanly? |
| Missing-telemetry detection | Are expected service inventories and external monitoring active? |

A green unit test suite never proves notifications arrived or Grafana queries the right data source; perform staging/canary validation and live checks after rollout.

## 39. Minimal Prometheus Configuration to Load Rules (Illustrative)

To run these rules on a live Prometheus Server, `prometheus.yml` must **reference** the rule file:

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 1m
rule_files:
  - /etc/prometheus/rules/checkout.yml
scrape_configs:
  - job_name: api
    static_configs:
      - targets:
          - 'api.example.internal:9100'
~~~

This snippet is **illustrative**, assuming targets expose `http_requests_total` and the rule file is mounted at that path. Under Prometheus Operator, package rules in a matching `PrometheusRule` CR rather than hand-editing generated `prometheus.yml` inside Pods.

Before production changes: review the PR, run `promtool check config`, `check rules`, and `test rules`, deploy/reload via approved workflows, and **query the Rules API on each replica**. Never expose `/-/reload` publicly; protect lifecycle endpoints intentionally.

## 40. Post-Deploy Verification via Direct Instance HTTP API

**Read-only** checks in a sandbox or authorized endpoint:

~~~bash
# Confirm rules loaded in memory, not just on disk.
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'

# Check active Pending/Firing alerts on the server.
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'

# Check config reload status.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

Verify systematically:

1. Group `checkout-sli` exists with exactly **5 rules**.
2. All three recorded metrics populate per contract once raw metrics exist.
3. Alert states match traffic/error state (never inject fake errors in production to test).
4. Rule health, `lastEvaluation`, and evaluation durations stay healthy.
5. Metrics and logs show zero reload or evaluation errors.
6. With HA replicas, **query each instance directly** rather than only via load balancers.

Seeing a rule in `/api/v1/rules` does not guarantee it wrote samples; mismatched selectors or under two samples in `[5m]` leave outputs empty.

## 41. Observing Alert States and Synthesized Labels

Prometheus exposes internal `ALERTS` series for Pending and Firing alerts:

~~~promql
ALERTS{alertname="CheckoutHigh5xxRatio",alertstate="pending"}
ALERTS{alertname="CheckoutHigh5xxRatio",alertstate="firing"}
~~~

These series carry `alertname`, `alertstate`, and alert labels. An alert firing on service-level `service:http_errors:ratio5m` retains `service="checkout"`, `team="payments"`, and `severity="warning"`, **without `instance`**.

In `promtool`, `exp_alerts` inspects **Firing only**, not Pending. Observe live Pending transitions in the Prometheus Alerts UI, `/api/v1/alerts`, or `ALERTS{alertstate="pending"}` during approved integration checks.

Alertmanager groups and routes notifications using alert labels; bad labels misroute pages or split alert groups even when `expr` calculates the right ratio.

## 42. Integrating Validation + Tests into CI

A CI runner with a **pinned `promtool`** runs:

~~~bash
set -eu
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Merge policy:

- **Block merge** if either `check rules` or `test rules` exits nonzero.
- Never mask failures with `|| true`.
- Never blindly overwrite `exp_samples` to match failing outputs without reviewing the SLI contract.
- Any change to `record:` names, `sum by()` labels, thresholds, or `for` durations must update unit tests in the same PR.
- CI must run the entire `test.yml`, not a filtered `--run` subset.
- Restrict failed assertion logs appropriately so raw metrics containing user IDs/PII or tokens are never leaked.
- Pin releases strictly since PromQL boundaries, flags, and native histogram behavior evolve.

In containerized CI, pick an image containing your exact `promtool` release with explicit entrypoints rather than unpinned `latest`. Unit tests run at build time with zero production credentials.

## 43. Mutation Testing: Proving Assertions Actually Catch Bugs

**Edit only your sandbox copy of `rules.yml`**, run tests, and revert afterward. Suggested mutations:

| Mutation | Expected Failure | Caught By |
|---|---|---|
| `sum by(service)` → `sum by(instance)` on request rate | Output drops `service` and multiplies series | Recording metric `exp_samples` |
| `code=~"5.."` → `code="200"` | Error rate turns into success rate | Error rate/ratio assertions |
| Threshold `0.20` → `0.30` | HIGH 25% stops firing | Firing assertion at `10m` |
| Remove `for: 3m` | HIGH fires prematurely at `2m` | Pending assertion at `2m` |
| Remove volume gate `> 1` | LOW 50% fires falsely | LOW alert assertion |
| Replace `absent_over_time` with `vector(0)` | Emits unlabeled 0 even with full telemetry; fires wrongly | HEALTHY/ZERO alert & MISSING label tests |
| Retain `instance` on recorded metric | Breaks service-only contract | Expected labelset check |

**Goal:** at least two distinct mutations must fail the suite — one **label bug** and one **alert logic bug**. If all mutations still pass, your test assertions are too weak.

## 44. Extending Fixtures Across Services, Regions, and Clusters

Suppose production emits:

~~~text
http_requests_total{service="checkout",cluster="vn",instance="a",...}
http_requests_total{service="checkout",cluster="sg",instance="b",...}
~~~

`sum by(service)` merges both clusters. If SLOs alert per cluster, update recording rules to:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Then match ratio division via `on(cluster,service)` and preserve `cluster` in alert labels and routing. Update everything in lockstep:

1. Source metric labels and scrape relabeling.
2. Recording rules and naming contracts.
3. Alert expressions and routing/ownership labels.
4. Multi-cluster fixtures and expected outputs.
5. Grafana template variables and panels.
6. HA deduplication and query-layer assumptions.

Never add high-cardinality labels like `request_id`, `user_id`, or `pod_uid` to recorded SLIs.

## 45. Using Prometheus Operator and `PrometheusRule` CRDs

Under Prometheus Operator, package rules inside a `PrometheusRule`:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-sli
  namespace: monitoring
  labels:
    prometheus: main
spec:
  groups:
    - name: checkout-sli
      interval: 1m
      rules:
        - record: service:http_requests:rate5m
          expr: sum by(service)(rate(http_requests_total{job="api"}[5m]))
        # Remaining rules must be copied verbatim from rules.yml.
~~~

This is an **illustrative CRD fragment, not a full deployment manifest**. Ensure Prometheus CR `ruleSelector` and `ruleNamespaceSelector` match its labels and namespace. Applying the CRD does not itself prove the Operator regenerated config, config-reloader succeeded, or rules evaluate properly.

Verify via the Rules API on each replica/shard as in Section 40, never editing generated Pod configs directly since Operator reconciliation overwrites manual changes.

## 46. Checking Alertmanager Dependencies Beyond Rule Tests

`promtool test rules` **never** delivers notifications to Alertmanager. Live notifications require:

~~~text
Prometheus alerting config points to active Alertmanager endpoints
    ↓
Firing alert labels & annotations match contract
    ↓
Alertmanager route / group_by / receiver configured cleanly
    ↓
Silences & inhibitions behave as intended
    ↓
Notification integration delivers and receives successfully
~~~

When an alert fires in Prometheus without generating messages:

- Check `/api/v1/alertmanagers` for active endpoints.
- Audit Alertmanager routing and receivers rather than altering silences arbitrarily.
- Inspect rule labels (`team`/`severity`), external labels (`cluster`), and HA dedup behavior.
- Distinguish Prometheus `for` from Alertmanager `group_wait`/`group_interval`/`repeat_interval`.

Run end-to-end tests only against **authorized test/canary receivers** to avoid paging live on-call engineers.

## 47. Rule Evaluation Health and Cost Limits

Recording rules cut dashboard query overhead yet still consume periodic evaluation cycles. If recorded series turn missing or No data, inspect:

~~~promql
prometheus_rule_evaluation_failures_total
prometheus_rule_group_last_duration_seconds
~~~

Exact metric names vary by release; track rule evaluation failures, missed evaluations, group durations, group counts, and reload status. Rules taking longer than their `interval` cause skipped ticks and gaps in recorded series.

Additionally, `sum by(service)` scales with distinct `service` values; if bad instrumentation injects user IDs into `service`, recording rules still blow up TSDB series. Never assume recording rules are free just because they precompute expressions.

## 48. Protecting the Production Rule Change Pipeline

Gating flow:

~~~mermaid
flowchart LR
  PR["Rule change PR"] --> LINT["promtool check rules"]
  LINT --> UNIT["promtool test rules"]
  UNIT --> REVIEW["SLO + labels + noise review"]
  REVIEW --> CANARY["Staging/canary verification"]
  CANARY --> ROLLOUT["Controlled per-replica rollout"]
  ROLLOUT --> MON["Observe rules, alerts, load"]
  MON --> DONE{"Gate PASS?"}
  DONE -->|Yes| CLOSE["Complete + evidence"]
  DONE -->|No| BACK["Rollback last-known-good"]
~~~

**Post-merge:** confirm loaded rule revisions, actual target labels, and alert states. If a canary reveals defects, roll back via GitOps/reloader/restart procedures and re-verify every replica rather than assuming `git revert` alone fixes running processes.

## 49. Lab A — Building `rules.yml` and `test.yml` in a Sandbox

**Goal:** assemble a standalone test suite independent of Prometheus Server, run it, and verify outputs.

### Preparation

1. Pick a writable sandbox directory you control.
2. Copy the **entire** `rules.yml` code block from Section 12.
3. Copy the **entire** `test.yml` code block from Section 19.
4. Confirm no Markdown headings, fences, or prose slipped into either YAML file.
5. Confirm `rule_files: [rules.yml]` resolves relative to `test.yml`.

### Execution

~~~bash
# Run on sandbox copies; never modify production rules.
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

### Expected Result

~~~text
check rules: SUCCESS / exit 0
test rules:  SUCCESS / exit 0
5 scenarios evaluated:
  high-traffic-high-errors
  healthy-traffic
  missing-checkout
  zero-traffic
  low-traffic-high-errors
~~~

**Lab A PASS:** explain all 3 recording rules + 2 alerts, all 5 test groups, and each key expected result against the YAML — not merely seeing SUCCESS without knowing `check rules` vs `test rules`.

## 50. Lab B — Hand-Calculating Oracles Before Looking at Outputs

**Problem:** using `input_series` for HIGH and HEALTHY, fill in the table:

| Case | Requests/s | Errors/s | Ratio | High Alert at t10 |
|---|---:|---:|---:|---|
| HIGH | ? | ? | ? | ? |
| HEALTHY | ? | ? | ? | ? |
| LOW VOLUME | ? | ? | ? | ? |
| ZERO | ? | ? | ? | ? |

**Answers:**

| Case | Requests/s | Errors/s | Ratio | High Alert at t10 |
|---|---:|---:|---|---|
| HIGH | 4 | 1 | 0.25 | Firing |
| HEALTHY | 4 | 0.5 | 0.125 | No |
| LOW VOLUME | 0.2 | 0.1 | 0.5 | No (volume gate) |
| ZERO | 0 | 0 | NaN | No |

**Lab B PASS:** express `rate()` in requests/s, distinguish `0.25` from `25`, and never write `0` for `0/0`. When numbers disagree, double-check increments in `input_series` before altering PromQL.

## 51. Lab C — Checking Pending and Firing Along the Evaluation Timeline

### Questions

HIGH uses `for: 3m`; MISSING uses `for: 2m`. Based on `alert_rule_test` in `test.yml`, answer:

1. Does HIGH fire at `2m`?
2. Does HIGH fire at `10m`?
3. Does MISSING fire at `1m`?
4. Does MISSING fire at `2m` when checkout never emitted samples?
5. Does `exp_alerts: []` guarantee an alert resolved completely?

### Answers

1. **No:** `for: 3m` has not elapsed yet, even though the condition is Pending.
2. **Yes:** elevated ratio and volume hold continuously past 3m.
3. **No:** MISSING is still Pending.
4. **Yes:** absence matches right from `t=0` and persists for 2m.
5. **Not necessarily:** in unit tests it asserts only **zero firing alerts** at that step — the alert may be inactive, Pending, or resolved.

**Lab C PASS:** distinguish `range [10m]` from `for: 2m`, without confusing Prometheus timers with Alertmanager timers.

## 52. Lab D — Distinguishing ZERO TRAFFIC from MISSING TELEMETRY

### Fixture A — Counter Still Present

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0x15'
~~~

Illustrative single-series excerpt (the standard test includes **four** zero-traffic series).

### Fixture B — Zero Checkout Samples

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="search",instance="x",code="200"}'
    values: '0+60x15'
~~~

Evaluate:

~~~promql
absent_over_time(http_requests_total{job="api",service="checkout"}[10m])
~~~

Expected: Fixture A returns empty (checkout emits `0` samples); Fixture B returns `{job="api",service="checkout"} 1` — proving **metric presence** is distinct from **metric value**.

**Lab D PASS:** maintain an independent missing-telemetry alert and explain why `or vector(0)` must not mask gaps in SLIs.

## 53. Lab E — Volume Gate Preventing False Positives

In HIGH:

~~~text
ratio = 0.25 > 0.20
request rate = 4 > 1
→ High alert valid.
~~~

In LOW:

~~~text
ratio = 0.5 > 0.20
request rate = 0.2 < 1
→ High alert MUST NOT fire.
~~~

### Steps

1. Verify `promql_expr_test` assertions for rate and ratio in `low-traffic-high-errors`.
2. Verify the alert test at `10m` expects `exp_alerts: []`.
3. In your sandbox copy, remove `and on(service)(... > 1)` from the rule.
4. Run `promtool test rules test.yml`.
5. Confirm LOW alert test FAILS, then restore the gate so the suite PASSES.

**Lab E PASS:** understand that volume gates constrain the **alert predicate**, without replacing metric availability or low-traffic monitoring.

## 54. Lab F — Mutation Testing Labels and Thresholds

**Mutate only sandbox copies.** Confirm `promtool test rules test.yml` PASSES beforehand.

### Mutation 1 — Wrong Label

~~~promql
# Break aggregation intentionally:
sum by (instance) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Expected failure: `service:http_requests:rate5m` stops emitting `{service="checkout"} 4`, emits per-instance series instead, and breaks downstream rules.

### Mutation 2 — Wrong Threshold

~~~text
Change alert comparison from > 0.20 to > 0.30.
HIGH fixture ratio = 0.25.
~~~

Expected failure: HIGH stops firing at `10m`, failing `exp_alerts`. Restore the baseline file and re-run the whole suite.

**Lab F PASS:** catch at least two distinct regressions rather than editing expectations to match broken rules.

## 55. Lab G — Designing Change Review & CI Gates

### Checklist

Create a PR checklist for checkout alert updates covering:

~~~text
Change owner:
Reason for threshold:
Source metric: http_requests_total
Required labels: job,service,code,instance
Recorded labels: service
Windows: rate 5m, absent 10m
Alert for: high 3m, missing 2m
Volume gate: >1 req/s
Test cases: HIGH,HEALTHY,MISSING,ZERO,LOW
Promtool version:
Rollback revision:
Canary owner:
~~~

Gating script:

~~~bash
set -eu
promtool check rules rules.yml
promtool test rules test.yml
~~~

Reviewers approve only once tests lock labels/values cleanly without mixing zero and missing states, and rollout monitors scrape failures, rule evaluations, and HA replicas.

**Lab G PASS:** logic PRs pair code edits with tests and noise/cost impact notes rather than merely checking “PromQL parses”.

## 56. Case Study A — Metric Renames Label `code` to `status`

After an app upgrade, HTTP instrumentation changes:

~~~text
Before: http_requests_total{service="checkout",code="500"}
After:  http_requests_total{service="checkout",status="500"}
~~~

The recording rule still filters `code=~"5.."`. `service:http_requests:rate5m` continues populating since it does not filter `code`, whereas `service:http_errors:rate5m` turns **empty** — silencing both ratio and HIGH alerts.

### Detection Steps

1. Query raw Counters without a `code` filter to inspect live labels.
2. Compare `code` vs `status` post-scrape and post-relabeling.
3. Add **source-label contract** checks or exporter integration tests.
4. Update rules or producers carefully via review rather than blindly regex-matching arbitrary labels.
5. Re-verify request rate, error rate, ratio, and missing telemetry independently.

**Suite limitation:** if all fixtures keep `code`, unit tests pass even after production switches to `status`. Canary checks against **live raw labels** close that gap.

## 57. Case Study B — Averaging Per-Instance Error Ratios Skewing Global SLIs

Someone replaces the global ratio with:

~~~promql
avg by(service) (
  sum by(service,instance) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by(service,instance) (
    rate(http_requests_total[5m])
  )
)
~~~

Whenever instances serve uneven traffic, averaging ratios **does not equal** total errors divided by total requests. In HIGH:

~~~text
Instance a: 30 errors / 90 total  = 0.3333...
Instance b: 30 errors / 150 total = 0.2
Arithmetic mean ≈ (0.3333 + 0.2) / 2 = 0.2667
True global ratio = 60 / 240 = 0.25
~~~

**The HIGH fixture intentionally skews traffic** to expose this bug: expected `0.25` vs broken `~0.2667`. Equal-traffic fixtures hide this error, so keep at least one asymmetric test case.

## 58. Case Study C — Dropping the Volume Gate Triggers Alert Noise

`checkout` serves just 12 requests in a minute, with 6 errors (50% ratio), while alert policy expects alerts only above 1 req/s.

A developer simplifies to:

~~~promql
service:http_errors:ratio5m{service="checkout"} > 0.20
~~~

dropping the volume gate, causing noisy pages at 0.2 req/s. Scenario LOW tests `exp_alerts: []` at minute 10 and immediately catches this regression.

**Reminder:** volume gates do not guarantee low-traffic safety; add synthetic availability or absolute failure-count alerts where warranted.

## 59. Case Study D — Masking No Data as 0%

A Grafana panel uses:

~~~promql
service:http_errors:ratio5m{service="checkout"} or vector(0)
~~~

When source metrics vanish, the LHS empties and `vector(0)` injects an unlabeled `0`, painting “0% errors” while telemetry is broken.

Scenario MISSING isolates both invariants:

- The recorded ratio can stay empty when source metrics vanish.
- `CheckoutTelemetryMissing` fires reliably after its configured delay.

**Never replace missing-telemetry alerts with 0 fallbacks.** Build explicit No data panel states backed by freshness and target health alerts.

## 60. Case Study E — Duplicate HA Scrapes Doubling Request Rate

A remote query backend aggregates two Prometheus replicas scraping `checkout`:

~~~text
Replica a: 4 requests/s
Replica b: 4 requests/s (same source, HA copy)
Global sum without HA dedup: 8 requests/s (WRONG)
~~~

When both errors and total traffic double, the error ratio stays unchanged:

~~~text
errors   = 2/s
requests = 8/s
ratio    = 2/8 = 0.25  (looks right!)
~~~

Hence the test suite asserts `service:http_requests:rate5m = 4` and `service:http_errors:rate5m = 1` individually, not just `0.25`. Since offline fixtures cannot test multi-cluster HA deduplication, add integration checks on the remote query plane with explicit `replica`/`shard` labels.

## 61. Case Study F — Tests PASS Yet Rules Are Missing in Live Prometheus

A rule PR passes CI `promtool test rules`, yet server `prometheus.yml` omits the path in `rule_files`, or Prometheus Operator's label/namespace selectors skip the `PrometheusRule` CRD. Queries for:

~~~promql
service:http_errors:ratio5m{service="checkout"}
~~~

return empty even though raw `http_requests_total` exists.

### Triage Steps

1. Confirm deployed artifact revision and file paths on disk.
2. Read `/api/v1/status/config` for active `rule_files`.
3. Read `/api/v1/rules?type=record` for loaded groups and rules.
4. Check reload status/timestamp and group evaluation health.
5. Query raw metrics directly and check range windows and labels.
6. Inspect **every replica**, not a single load-balanced response.

**Takeaway:** unit tests validate math; **deployment verification** proves live processes load and evaluate rules. Never equate `promtool` SUCCESS with live alert notifications delivered.

## 62. Self-Assessment Questions with Answers

**1. How does a recording rule differ from a dashboard PromQL query?**

**Answer:** Recording rules evaluate periodically and **write results back as new time series** under `record:`, reducing repeated query load across dashboards and alerts.

**2. How many recording rules and alerts does this project define?**

**Answer:** **3 recording rules** (request rate, error rate, error ratio) and **2 alerts** (high 5xx ratio and missing telemetry).

**3. Why run Counter `rate` before `sum`?**

**Answer:** `rate` handles Counter resets per series; summing raw Counters first lets other replicas mask individual resets, corrupting rates.

**4. What is the input metric in this project?**

**Answer:** `http_requests_total`, a Counter carrying `job,service,instance,method,code`.

**5. What labels appear on the recorded request rate?**

**Answer:** Strictly `service`, because the rule aggregates via `sum by(service)`.

**6. What metric name stores the recorded request rate?**

**Answer:** `service:http_requests:rate5m`, assigned as the new `__name__` label.

**7. How many total requests per minute occur in the HIGH fixture?**

**Answer:** **240/min** (90 from `a` + 150 from `b`), equal to **4 requests/s**.

**8. How many errors per second occur in HIGH?**

**Answer:** **1/s** (60 errors/min).

**9. What is the HIGH error ratio?**

**Answer:** **0.25 (25%)**: `1 / 4`.

**10. What is the HEALTHY error ratio?**

**Answer:** **0.125 (12.5%)**: `30 / 240`.

**11. Why does HIGH alert stay silent in LOW despite a 50% ratio?**

**Answer:** Request rate is only **0.2/s**, failing the `> 1/s` volume gate.

**12. What are request and error rates in ZERO?**

**Answer:** Both **0/s**, since Counters have samples without increasing.

**13. In ZERO, does `0/0` equal 0?**

**Answer:** No — `0/0` is floating-point **NaN**, distinct from an empty vector.

**14. If `checkout` source Counters vanish completely, does the recorded ratio become 0%?**

**Answer:** No. Inputs turn empty so the ratio produces no series; trigger an independent missing-telemetry alert instead.

**15. Does `absent_over_time` return 1 when Counters emit 0 samples?**

**Answer:** No. It checks only **sample presence in the range**, treating 0 as valid present data.

**16. How long does `CheckoutTelemetryMissing` take to fire?**

**Answer:** **10m with zero matching samples** followed continuously by **2m pending**; in the fixture `checkout` never existed from `t0`, so it fires at `t2`.

**17. What are the threshold and `for` duration of HIGH?**

**Answer:** Ratio **> 0.20**, request rate **> 1 req/s**, **`for: 3m`**.

**18. In `alert_rule_test`, what does `exp_alerts: []` assert?**

**Answer:** Zero **firing alerts** at that evaluation time — the alert could still be inactive or Pending.

**19. What does `promql_expr_test` verify besides numeric value?**

**Answer:** Metric name, **full labelset**, series count, and empty vs non-empty output.

**20. How many samples does `0+60x15` produce?**

**Answer:** **16 samples**, from 0 at `t0` to 900 at `t15` at 1m intervals.

**21. Does `0x15` create 15 samples?**

**Answer:** Expanding notation yields **16 zero samples** (1 initial + 15 repeats), not 15.

**22. How do `evaluation_interval` and test `interval` differ?**

**Answer:** `evaluation_interval` governs rule evaluation cadence; test `interval` governs spacing between synthetic input samples.

**23. What does `group_eval_order` do in tests?**

**Answer:** Controls evaluation sequence across **rule groups inside unit tests**; it does not enforce production scheduling order.

**24. Why place the two rate rules before the ratio rule in one group?**

**Answer:** Rules inside one group evaluate sequentially at the same timestamp, so the ratio reads fresh rate outputs immediately.

**25. How do `promtool check rules` and `promtool test rules` differ?**

**Answer:** `check rules` validates YAML/PromQL syntax and linting; `test rules` runs fixtures verifying **calculations and alert firing**.

**26. Does `promtool test rules` require a running Prometheus Server?**

**Answer:** No — `promtool` evaluates rules directly against `input_series`.

**27. Do unit tests prove production exporters use `code` instead of `status`?**

**Answer:** No. Fixtures assume input labels; inspect real raw telemetry via canary checks.

**28. Why keep HEALTHY alongside HIGH in tests?**

**Answer:** To verify alerts stay **unfired** below thresholds, catching always-true predicate bugs.

**29. Why include an expected-empty check for `service="ghost"`?**

**Answer:** To verify rules never fabricate series for nonexistent services.

**30. Does `fuzzy_compare: true` accept expected `0.25` vs got `0.2667`?**

**Answer:** No; it forgives only tiny floating-point ULP rounding, never wrong ratios.

**31. What happens if `sum by(service)` becomes `sum by(instance)`?**

**Answer:** Output labelsets and cardinality change, failing service-only assertions.

**32. Why never apply `rate()` to the recorded `:rate5m` metric?**

**Answer:** `:rate5m` is already a computed Gauge-like rate, not a raw Counter.

**33. Does `absent_over_time` detect one dead Pod if sibling Pods still emit metrics?**

**Answer:** No — it checks absence of the **entire selector**; pair with expected target inventories to catch partial losses.

**34. Is Alertmanager `group_wait` equivalent to Prometheus `for`?**

**Answer:** No. `for` controls Pending → Firing on Prometheus; `group_wait` delays initial notifications in Alertmanager.

**35. Do passing CI tests prove live Prometheus loaded the updated rules?**

**Answer:** No. Verify loaded configs, `/api/v1/rules`, and series across every replica post-deploy.

**36. Why can ratio-only tests miss HA duplicate scrapes?**

**Answer:** When errors and totals both double, the ratio stays 25% while request rate doubles; assert rates individually and verify HA dedup.

**37. If `rate(...[5m])` returns empty, name two frequent causes.**

**Answer:** Fewer than **two samples** in the window or mismatched selectors (besides scrape failures or staleness).

**38. Why pin `promtool` versions in CI?**

**Answer:** PromQL edge semantics, CLI flags, and feature behaviors evolve between releases.

**39. What is mutation testing for?**

**Answer:** Deliberately breaking labels, thresholds, or volume gates in a sandbox to confirm the test suite **catches regressions**.

**40. What are the final project acceptance criteria?**

**Answer:** Valid rules file, all 5 fixtures passing labels/values/alerts under pinned `promtool`, key mutations failing as expected, plus canary/runtime verification and rollback readiness for live rollouts.

## 63. Hands-On Acceptance Checklist

| Area | Criterion | Expected Outcome |
|---|---|---|
| **Source** | Dataset uses `http_requests_total` | Clear Counter increments and labels |
| Source | Scoped strictly to `job="api"` | Excludes unintended scrape jobs |
| Source | 5xx matcher uses `code=~"5.."` | Excludes 200/400 codes |
| Source | Two instances carry unequal loads | Catches avg-of-ratios bug |
| **Rules** | 3 recording rules defined | Requests, errors, ratio |
| Rules | `rate` before `sum` | Handles Counter resets properly |
| Rules | `sum by(service)` | Drops instance/code/method/job |
| Rules | Ratio matches `on(service)` | Clean 1:1 matching |
| Rules | Sequential group order | Ratio placed after both rates |
| **Alerts** | HIGH threshold `> 0.20` | HIGH scenario triggers |
| Alerts | Volume gate `> 1/s` | LOW scenario suppressed |
| Alerts | `for: 3m` | Pending and Firing verified |
| Alerts | Severity/team/service labels | Stable alert routing contract |
| Alerts | Missing uses `absent_over_time(...[10m])` | Never mixes No data with 0 |
| Alerts | Missing `for: 2m` | Both negative and positive steps tested |
| Alerts | Annotations render labels | Summary names the right service |
| **Fixtures** | HIGH 240/min, 60 errors/min | Rate 4, errors 1, ratio 0.25 |
| Fixtures | HEALTHY 240/min, 30 errors/min | Rate 4, errors 0.5, ratio 0.125 |
| Fixtures | MISSING has `search` without `checkout` | Missing fires at `t2` |
| Fixtures | ZERO has Counter samples at 0 | Neither Missing nor HIGH fires |
| Fixtures | LOW has ratio 0.5 at rate 0.2 | Volume gate suppresses HIGH |
| **Tests** | `exp_samples` includes name, full labels, value | Matches output contract |
| Tests | `exp_samples: []` for `ghost` | No fabricated series |
| Tests | `exp_alerts: []` verifies non-firing | Never equates Pending with Firing |
| Tests | `exp_labels` / `exp_annotations` match | Team/severity/summary exact |
| Tests | `fuzzy_compare` guards tiny float noise only | Wrong ratios still FAIL |
| Tests | Label + threshold mutations caught | Suite detects regressions |
| **Tooling** | `promtool --version` recorded | Pinned version |
| Tooling | `promtool check rules` | Exit 0 |
| Tooling | `promtool test rules` | Exit 0 |
| **Rollout** | CI blocks merge on test failure | No `|| true` |
| Rollout | Rules loaded in live Prometheus | Rules API verified per replica |
| Rollout | Recorded samples & eval health healthy | No unexpected No data |
| Rollout | Alertmanager routes & receivers verified | Approved canary tested |
| Rollout | HA dedup and label cardinality audited | No doubled rates |
| Rollout | Clear rollback revision and owner | Safe deployment posture |

**PASS standard:** for a learner exercise, cleanly building both sandbox files, explaining all numeric oracles, and matching `promtool` outputs suffices. For production changes, add peer review, canary checks, live Rules API verification, and notification routing validation, since unit tests never inspect live telemetry paths.

## 64. Official References and Version Notes

Always verify the following documentation against your **exact Prometheus/`promtool` release**, as flags, syntax, and edge semantics evolve:

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `tests`, `input_series`, `a+bxn` notation, `promql_expr_test`, `exp_samples`, `alert_rule_test`, `exp_alerts`, and annotations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): YAML groups/rules, `record:` naming, sequential intra-group evaluation, `interval`, labels, reloads, and limits.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, label/annotation templating, Pending/Firing, and `ALERTS` series.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules`, `promtool test rules`, `--run`, `--debug`, `--diff`, and JUnit flags per release.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, labels, `offset`, and evaluation times.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on/ignoring`, vector matching, comparison filters, and `and`.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `absent_over_time`, Counter resets, extrapolation, and zero-traffic behavior.
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/): `level:metric:operations` convention and consistent recorded outputs.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): alert semantics, meaningful labels, and runbooks.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `scrape_configs`, `evaluation_interval`, and reloads.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, `/api/v1/alerts`, runtime config, and per-process inspection.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusRule` CRD and `ruleSelector`/`ruleNamespaceSelector`.
- [Prometheus — v3 Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): range boundary updates and feature flags to note when pinning CI runners.

**Explicit disclosure:** `rules.yml` and `test.yml` follow official schemas and hand-calculated oracles, yet **no runtime `promtool` execution logs were generated during this authoring pass**. Run both inside your sandbox matching your target release, followed by CI and staging canary verification of live deployment semantics. Never expose credentials or alter files outside your authorized scope.

## 65. Conclusion

This project turns “alert when HTTP 5xx is high” into a **verifiable contract**: three recording rules track request rate, error rate, and ratio; two alerting rules protect **volume-gated high error ratio** and **missing telemetry**. Every rule output specifies *metric name, labelset, value, window, and alert state* rather than a single bare number.

The `test.yml` suite covers five distinct cases: **HIGH (25% / 4 req/s)**, **HEALTHY (12.5% / 4 req/s)**, **MISSING checkout**, **ZERO (present flat Counters)**, and **LOW (50% / 0.2 req/s)**. Regressions in `sum by(service)`, status matchers, the 20% threshold, `for: 3m`, or the volume gate fail CI before touching production alerting. `promql_expr_test` locks metric names, labels, and numbers; `alert_rule_test` locks firing timelines and rendered alert metadata.

Standard workflow: **define SLI → write rules → hand-calculate oracles → author fixtures → `promtool check/test` → mutation checks → CI review → staging/canary → post-deploy observation**. Never turn `No data` into `0`, never average per-instance error ratios unweighted, never equate Pending with Firing, and never treat passing unit tests as proof that live Prometheus/Alertmanager loaded and routed rules cleanly. In live operations, verify every replica, preserve last-known-good revisions, and follow change approval for rollbacks.
