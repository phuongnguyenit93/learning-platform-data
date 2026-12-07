# End-to-End Integration Testing from Application to Queries, Dashboards, and Alertmanager

## 1. Why Exporter HTTP 200 Does Not Prove Monitoring Works

A `checkout` payment service exposes metrics at `/actuator/prometheus`, yet Grafana displays *No data*. A test alert fails to fire; or sometimes Prometheus reports Firing, yet the webhook receives zero notifications. Concluding “metrics are exposed so monitoring is healthy” skips critical layers:

- The application exports metrics with wrong names, types, units, or labels, or has not initialized series while idle.
- Service/Pod/EndpointSlice and ServiceMonitor carry mismatched selectors, namespaces, or port names.
- Prometheus fails to select the monitor, relabeling drops the target, or scraping errors out.
- Series exist in TSDB, yet PromQL uses wrong labels, wrong range windows, or double-counts replicas.
- Recording/alerting rules failed to load, expressions return empty vectors, or alerts sit in Pending.
- Grafana points to the wrong datasource, or dashboard variables/filters/time ranges yield empty panels.
- Alertmanager received the alert, yet routing, grouping, silences/inhibitions, or the webhook broke.
- Tests assert HTTP 200/liveness without verifying **values, labels, timestamps, states, and notification delivery**.

This lesson belongs to the **Testing** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It ties together time series, scraping/discovery/relabeling, PromQL, label design, recording/alerting rules, TSDB, Grafana, and performance/cardinality operations. Its direct focus is **integration testing from the application through queries, dashboards, and Alertmanager**.

### Learning Objectives

1. Define an end-to-end test contract for a metric and its alerting path.
2. Stand up an isolated test environment that never pages production.
3. Verify Spring Boot/Micrometer instrumentation and the HTTP metrics endpoint.
4. Inspect Service/ServiceMonitor/Endpoints, Prometheus Targets, and TSDB.
5. Test PromQL instant/range queries, Counters/rates, labels, staleness, and numerical outputs.
6. Distinguish `promtool check rules`, `promtool test rules`, and live integration tests.
7. Verify Grafana datasources, panel expressions, variables, time ranges, and rendering.
8. Drive `inactive → pending → firing → resolved` alert transitions in the lab.
9. Verify Alertmanager routing, grouping, deduplication, silences, and webhooks.
10. Build CI gates, synthetic probes, failure-injection checks, runbooks, rollbacks, and checklists.
11. Measure freshness, correctness, and delivery rather than mere HTTP availability.
12. Protect secrets, keep label cardinality bounded, and limit impact on production environments.

## 2. Signal Flow and Observation Checkpoints

~~~mermaid
flowchart LR
    T["Traffic driver<br/>controlled requests"] --> APP["Checkout application<br/>Micrometer Counter"]
    APP --> EXP["/actuator/prometheus<br/>exposition text"]
    EXP --> K8S["Kubernetes Service<br/>EndpointSlice"]
    K8S --> MON["ServiceMonitor<br/>scrape/relabel"]
    MON --> P["Prometheus TSDB"]
    P --> API["PromQL API<br/>instant/range"]
    API --> G["Grafana datasource<br/>dashboard"]
    P --> R["Recording / alerting rules"]
    R --> AM["Alertmanager<br/>routing/grouping"]
    AM --> WEB["Webhook test<br/>payload assertion"]
    M["Independent monitor"] -. "self-metrics" .-> P
~~~

**Every edge is a contract.** Testing the exporter proves only the exporter. Testing PromQL proves only queries against the backend. Testing the Alertmanager API by POSTing a synthetic alert directly **bypasses Prometheus rule evaluation** and cannot replace testing from app to notification.

### 2.1. Layer Matrix

| Layer | Passing Check | Not Yet Proven |
| --- | --- | --- |
| Instrumentation | Counter/Histogram increments cleanly with inputs | Prometheus scraped it |
| HTTP exporter | Metrics endpoint returns valid text, no PII leaks | Monitor selected target |
| Discovery | ServiceMonitor matches Service/Endpoint properly | Scrape succeeded |
| Scrape/TSDB | Target UP, series holds fresh samples | Dashboard uses right datasource |
| PromQL | Labels and calculations match contract | Alertmanager received alert |
| Rules | Rule loaded, Pending/Firing states match timing | Notification delivered |
| Grafana | Datasource + panel return data with right units | UI stays valid across all ranges |
| Alertmanager | Alert hits right route/receiver and webhook returns 2xx | Each alert generates one separate POST |
| End-to-end | Lab signal generated at app gets queried and notified | Cannot substitute for load/failover tests |

### 2.2. Available, Correct, Fresh, Delivered

- **Available:** endpoint or UI loads cleanly.
- **Correct:** series and values carry exact labels, units, and source measurements.
- **Fresh:** sample timestamps stay sufficiently close to current time per SLO.
- **Delivered:** webhook/receiver actually logs the payload with expected labels and annotations.

`vector(1)` succeeding reads zero application metrics. Grafana datasource health OK does not prove dashboard panels have data. Prometheus Firing does not prove Alertmanager delivered notifications.

### 2.3. Distinguish States Without Automatic Zero-Filling

| Symptom | Possible Meaning |
| --- | --- |
| `up=1` | Active target scraped successfully |
| `up=0` | Active target scrape failed |
| Missing `up` series | Target not discovered, dropped, or series already stale |
| Business metric missing | Uninstrumented, zero traffic, relabel-dropped, or wrong query |
| Rule inactive | Condition returns zero instant-vector elements |
| Rule pending | Condition holds, waiting for full `for` duration |
| Rule firing | Prometheus confirmed condition held long enough |
| Alertmanager active | Alert received; not yet proven notified |
| Webhook got POST | Notification arrived; inspect payload, grouping, status |

## 3. Test Contract, Scope, and Safety

### 3.1. Example Test Contract

~~~text
Environment:             integration isolated
App namespace:           e2e-observability
Prometheus namespace:    monitoring-e2e
App service:             checkout-e2e
Exporter path:           /actuator/prometheus
Scrape interval:         15s
Evaluation interval:     30s
Data source UID:         prometheus-e2e
Dashboard UID:           checkout-e2e
Alert environment:       integration
Webhook receiver:        webhook-e2e
Traffic:                 30 success + 10 expected error
Metric:                  demo_checkout_requests_total
Expected query:          number of errors / total, by service
Expected alert:          firing after condition continuously true through for
Expected webhook:        firing notification and, if configured, resolved
~~~

Names and thresholds are **illustrative**, not API/Prometheus defaults. E2E timeouts must cover scrape interval, rule evaluation interval, `for`, Alertmanager `group_wait`, and network latency. **Never hardcode `sleep 5` and assume synchronization completed.**

### 3.2. Data Isolation and Cardinality

Use bounded labels: `service="checkout"`, `environment="integration"`, `outcome="success|error"`. Never put per-request UUIDs, order IDs, emails, tokens, or trace IDs into metric labels. Keep run correlation IDs inside CI artifacts or webhook test logs instead of spawning unbounded series. Even in isolated labs, enforce series/cardinality budgets and cleanup.

### 3.3. Preventing Real Pages

- Use lab/staging namespaces and lab receivers; never edit production Alertmanager routes.
- Route only alerts carrying `environment="integration"` to the test webhook.
- Never stop production services to trigger `up=0`.
- Bound fault injections with explicit owner/rollback; never run cluster-wide deletions.
- Enforce network/TLS/secret policies; never expose public lifecycle/admin endpoints.
- Keep raw Secrets, Authorization headers, and customer data out of logs and artifacts.
- After lab teardown, verify test receivers cannot forward to production PagerDuty/email/Slack.

### 3.4. CI Run Artifacts (Blueprint Only; No Extra Files Created Here)

~~~text
run-summary.json                 run ID, timing, result
exporter-contract.json            redacted metric names/labels/values
prometheus-targets.json           active/dropped target metadata
promql-assertions.json            expression, time, expected and actual
rules-unit-test.txt               promtool output
prometheus-alert-state.json       pending/firing/resolved evidence
grafana-panels.json               query frames + datasource UID
alertmanager-route.json           secret-free receiver/status
webhook-received.json             redacted headers/payload
cleanup-checklist.txt             restored namespaces/fixtures
~~~

Enforce strict artifact permissions and retention. Never dump raw generated Prometheus Secrets, Grafana tokens, webhook auth secrets, or private keys into artifacts.

## 4. Spring Boot Application: Emitting Verifiable Metrics

### 4.1. Dependencies for Micrometer Prometheus

Illustrative `pom.xml` fragment with versions managed by Spring Boot BOM:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Spring Boot 3.x apps with Actuator and Prometheus registry typically expose `/actuator/prometheus` once enabled. Lab config example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      service: checkout
      environment: integration
~~~

Paths, management ports, and security filters may be customized. Never expose all Actuator endpoints publicly just to simplify tests.

### 4.2. Bounded-Cardinality Counter

Illustrative Java/Micrometer class:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class CheckoutMetrics {
  private final Counter succeeded;
  private final Counter failed;

  public CheckoutMetrics(MeterRegistry registry) {
    succeeded = Counter.builder("demo_checkout_requests")
        .description("Checkout requests processed")
        .tag("outcome", "success")
        .register(registry);

    failed = Counter.builder("demo_checkout_requests")
        .description("Checkout requests processed")
        .tag("outcome", "error")
        .register(registry);
  }

  public void onSuccess() { succeeded.increment(); }
  public void onExpectedError() { failed.increment(); }
}
~~~

Under Prometheus naming conventions, exported names usually become `demo_checkout_requests_total`; inspect directly since registry versions affect formatting. This code registers meters; real handlers must invoke both methods along matching execution paths.

Use bounded `outcome` values only. Never attach `order_id`, `trace_id`, UUIDs, or stack/error messages as metric labels; put those in logs/traces.

### 4.3. Generating Controlled Traffic

A test runner sends controlled success/error requests to a lab route or triggers authorized test code paths. When Counters already hold prior counts, assert deltas:

~~~text
before_success = 120
before_error   = 15
send 30 success events and 10 expected error events
after_success  = 150
after_error    = 25
delta_success  = 30
delta_error    = 10
~~~

Never assert absolute `after_success=30` when a process already handled traffic before the test. With background noise present, use isolated namespaces/instances or justified tolerances. Avoid manual runtime Counter resets: Counters reset naturally on process restarts and `rate()/increase()` handle them, whereas manual delta checks must watch for restarts.

### 4.4. Inspecting the HTTP Exporter Ahead of Prometheus

~~~bash
curl --fail --silent --show-error \
  'http://checkout-e2e:8080/actuator/prometheus' \
  | grep '^demo_checkout_requests'
~~~

Where TLS/auth applies, supply CA certs and credentials securely—never paste tokens on CLI lines or logs. Check:

1. HTTP 200 and Prometheus text/OpenMetrics Content-Type.
2. Accurate metric names, `TYPE`, and `HELP`.
3. `service`, `environment`, and `outcome` labels match contract.
4. Counters increase cleanly after test traffic without negative or unexpected `NaN` values.
5. Metric names and types match uniformly across all replicas.
6. No PII, bearer tokens, or exception strings leak into labels.
7. Series count stays flat across repeated traffic bursts.

Some meters appear only after their first observation. If missing, check instrumentation and Actuator config **before** blaming scraping or `ServiceMonitor`.

### 4.5. Extensible Latency Histogram Tests

When using Micrometer `Timer`, querying classic histogram quantiles requires configuring histogram/SLO buckets on the registry. Example PromQL when `_bucket` exists:

~~~promql
histogram_quantile(
  0.95,
  sum by(le,service) (
    rate(demo_checkout_latency_seconds_bucket[5m])
  )
)
~~~

`demo_checkout_latency_seconds_bucket` is illustrative—**never assume exporters automatically emit this exact metric**. Inspect real Histogram flavor, labels, units, and buckets; never aggregate client-side Summary quantiles across replicas. Native histograms differ in PromQL and data model from classic buckets. Never freeze CI assertions onto exact p95 numbers from tiny synthetic traffic bursts.

## 5. Kubernetes: Discovery Must Be Tested, Not Just CRD Existence

### 5.1. Sample Lab `Service` and `ServiceMonitor`

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-e2e
  namespace: e2e-observability
  labels:
    app: checkout-e2e
spec:
  selector:
    app: checkout-e2e
  ports:
    - name: metrics
      port: 8080
      targetPort: http-metrics
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-e2e
  namespace: e2e-observability
  labels:
    monitoring: e2e
spec:
  namespaceSelector:
    matchNames: [e2e-observability]
  selector:
    matchLabels:
      app: checkout-e2e
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
~~~

Assumes Pods carry `app=checkout-e2e` and container port `http-metrics`. Key relationships:

- `ServiceMonitor.metadata.labels.monitoring=e2e` lets the Prometheus CR select the monitor.
- `Prometheus.spec.serviceMonitorNamespaceSelector` must include the CR's namespace.
- `ServiceMonitor.spec.selector` matches **Service `metadata.labels`**, not Pod labels.
- `Service.spec.selector` selects Pods to populate EndpointSlices.
- `endpoints.port=metrics` references the **Service port name**, not container port `http-metrics`.

Without Prometheus Operator, static `scrape_configs` still let you test exporters, PromQL, and alerts—just mark **Operator `ServiceMonitor` selection** explicitly as not tested.

### 5.2. Read-Only Kubernetes Preflight Checks

~~~bash
kubectl get prometheus -A
kubectl -n e2e-observability get svc checkout-e2e -o yaml
kubectl -n e2e-observability get servicemonitor checkout-e2e -o yaml
kubectl -n e2e-observability get pods -l app=checkout-e2e -o wide
kubectl -n e2e-observability get endpointslices \
  -l kubernetes.io/service-name=checkout-e2e -o wide
~~~

Verify Ready Pods, matching Service selectors/ports, and ready EndpointSlice addresses. If `ServiceMonitor` exists without a generated job, check Prometheus CR selectors/namespaces and Operator reconciliation instead of widening cluster-wide selectors to fix a lab monitor.

### 5.3. Operator-Generated Config and Live Config Are Two Layers

For Prometheus CR `k8s-e2e` in `monitoring-e2e`, Operator typically writes Secret `prometheus-k8s-e2e`, key `prometheus.yaml.gz`:

~~~bash
kubectl -n monitoring-e2e get secret prometheus-k8s-e2e \
  -o json \
  | jq -r '.data["prometheus.yaml.gz"]' \
  | base64 --decode \
  | gzip --decompress \
  | grep 'checkout-e2e'
~~~

Although read-only, generated configs can hold sensitive endpoints/auth—never paste full output into tickets. Seeing a job in the Secret does not prove the Prometheus Pod reloaded it; check `/api/v1/status/config` on the live Pod too.

### 5.4. Testing the Targets API

Pod name is illustrative:

~~~bash
kubectl -n monitoring-e2e get pods -o wide
kubectl -n monitoring-e2e port-forward \
  pod/prometheus-k8s-e2e-0 9090:9090
~~~

In a second terminal:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any' \
  | jq '.data.activeTargets[] |
        {labels,discoveredLabels,scrapeUrl,health,lastError}'
~~~

**Assert** exact scrape URL, labels, `health="up"`, and fresh `lastScrape`. If absent, inspect Service Discovery / Dropped Targets, generated relabeling rules, Service labels, named ports, and Prometheus ServiceAccount RBAC. Dropped targets never auto-emit `up=0`.

### 5.5. Choosing Correct Labels for `up` and App Metrics

Example:

~~~promql
up{job="checkout-e2e"}
~~~

Actual `job` names depend on `jobLabel` and Operator config—read Targets first. Application labels like `service=checkout` / `environment=integration` live on **app metrics**, not automatically on `up` (unless target relabeling adds them). Query app metrics directly:

~~~promql
demo_checkout_requests_total{
  service="checkout",
  environment="integration",
  outcome="success"
}
~~~

When `up=1` yet app metrics vanish, check exporter output, metric names, and `metricRelabelings`. Compare `scrape_samples_scraped` vs. `scrape_samples_post_metric_relabeling` to catch post-scrape drops.

## 6. Testing TSDB and PromQL Against Live APIs

### 6.1. Instant Queries, Status, and Types

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=demo_checkout_requests_total{service="checkout",outcome="error"}' \
  | jq '{status, resultType:.data.resultType, result:.data.result}'
~~~

For an instant vector, responses return `data.resultType="vector"`, where each entry holds `metric` labels and `value: [unix_timestamp_number, "string_value"]`. In automated JSON assertions, parse string `"10"` properly rather than assuming a raw JSON number `10`.

HTTP 200 does not guarantee non-empty results: `status=success` with `result=[]` is a valid query returning No data.

### 6.2. Range Queries with Step and Time Windows

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode \
  'query=sum by(service) (rate(demo_checkout_requests_total{outcome="error"}[2m]))' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:10:00Z' \
  --data-urlencode 'step=15s' \
  | jq '{status, resultType:.data.resultType, result:.data.result}'
~~~

**Timestamps are illustrative**—plug in your actual lab run timestamps within TSDB retention. Range queries return a `matrix` with `values`; `step` sets query evaluation resolution rather than speeding up exporter scrapes. `[2m]` still needs at least two samples per series, so early ticks right after startup can stay empty.

### 6.3. Testing Counters via `increase` and `rate`

~~~promql
sum by(service,outcome) (
  increase(demo_checkout_requests_total[5m])
)
~~~

~~~promql
sum by(service,outcome) (
  rate(demo_checkout_requests_total[2m])
)
~~~

- `increase()` and `rate()` handle Counter resets across app restarts.
- `increase()` extrapolates across range boundaries; values **need not be exact integers matching sent requests**.
- For exact request count checks, rely on runner snapshots or app assertions; use PromQL for **range tolerances and directional shifts**.
- `rate()` needs at least two samples inside the window; one scrape is insufficient.
- Across multiple replicas, sum over clean labels—never sum overlapping streams from two HA Prometheus instances without deduplication.

### 6.4. Error Ratios Guarded Against Zero Division

~~~promql
(
  sum by(service) (
    rate(demo_checkout_requests_total{outcome="error"}[5m])
  )
  /
  clamp_min(
    sum by(service) (
      rate(demo_checkout_requests_total[5m])
    ),
    1e-9
  )
)
~~~

This prevents division by zero when total series exist with rate=0. Note, however, that if no **error series** was ever registered yet, division still yields an empty vector rather than 0. Register both success/error Counters upfront as shown earlier and verify series presence. Under zero traffic, avoid calling empty traffic “0% errors”—expose an “insufficient traffic” state per your SLI contract.

### 6.5. Testing Label Completeness, Duplicates, and Cardinality

~~~promql
count by(service,outcome) (
  demo_checkout_requests_total
)
~~~

~~~promql
count(demo_checkout_requests_total)
~~~

With 2 app Pods distinguished by `instance`/`pod`, expect 2 series per outcome. Tie expected counts to actual topology rather than hardcoding static numbers in autoscaling environments.

Any series missing `service`/`outcome` or unexpected metric names outside allowlists break contract. Tests must verify that rising request traffic increases **Counter values** while leaving **series cardinality** constant—and fail CI if unbounded or sensitive labels appear.

### 6.6. Freshness and Absence

For periodically scraped Counters, inspect sample age:

~~~promql
time() -
  timestamp(demo_checkout_requests_total{
    service="checkout",
    outcome="success"
  })
~~~

This measures **sample freshness at Prometheus evaluation time**, not total user-to-dashboard latency. Never coerce an empty vector into age 0. Combine expected inventory with:

~~~promql
absent_over_time(
  demo_checkout_requests_total{
    service="checkout",
    outcome="success"
  }[5m]
)
~~~

`absent_over_time` emits 1 when **no series exists** across the window, unlike an idle Counter present with flat values. Dropping a scrape target from discovery prevents `up==0` from firing, making dedicated No Data checks mandatory.

### 6.7. Assertions Must Check API Status and Warnings

Automated checks should verify:

- HTTP status and Prometheus JSON `status` (`success`/`error`).
- `data.resultType` matches `vector`/`matrix`/`scalar`.
- Minimum expected series count and exact labels.
- Sample timestamps stay fresh inside the window with finite, in-range values.
- Any API `warnings`/`infos` (especially via federated backends or native histograms).
- Correct tenant/datasource isolation (never substitute `vector(1)` for real business queries).
- Zero unintended series collisions causing double counts.

Avoid asserting at fixed wall-clock instants if CI cannot align scrape/evaluation schedules precisely. Poll until a deadline, recording actual timestamps and tolerance bounds.

## 7. Recording and Alerting Rules: From Unit Tests to Runtime

### 7.1. Sample Rule Set for Measurement and Alerting

Loaded into the lab Prometheus server:

~~~yaml
groups:
  - name: checkout-integration.rules
    interval: 30s
    rules:
      - record: checkout:errors_per_second:rate2m
        expr: |
          sum by(service) (
            rate(demo_checkout_requests_total{
              environment="integration",
              outcome="error"
            }[2m])
          )

      - alert: CheckoutE2EScrapeDown
        expr: up{job="checkout-e2e"} == 0
        for: 2m
        labels:
          severity: warning
          team: qa
          environment: integration
          service: checkout
        annotations:
          summary: "Checkout target {{ $labels.instance }} unavailable"
          runbook_url: "https://example.invalid/runbook/checkout-e2e"

      - alert: CheckoutE2EErrorBurst
        expr: |
          sum by(service) (
            rate(demo_checkout_requests_total{
              environment="integration",
              outcome="error"
            }[2m])
          ) > 0.1
        for: 1m
        labels:
          severity: warning
          team: qa
          environment: integration
        annotations:
          summary: "Checkout error throughput exceeded lab threshold"
~~~

**Labels and thresholds are lab-only.** `CheckoutE2EErrorBurst` measures error throughput (errors/s), **not error ratio**. Ratios require dividing error rate by total rate alongside missing/zero-traffic rules. Intentionally forcing targets down to test `CheckoutE2EScrapeDown` is permitted strictly in isolated lab/staging stacks.

`job="checkout-e2e"` must match the **actual target label**; if Operator creates a different job name, align rule/tests accordingly. Never place changing values like `$value` into alert labels because identity churn resets `for`; put them in annotations.

### 7.2. Static Syntax Checks Are Not Integration Tests

~~~bash
promtool check rules checkout.rules.yml
promtool check config prometheus.yml
~~~

These validate file syntax only—they **do not start applications, scrape endpoints, query dashboards, or dispatch webhooks**. When using Prometheus Operator `kind: PrometheusRule`, never pass raw `apiVersion/kind/metadata/spec.groups` directly into `promtool check rules`; extract `spec.groups` to root `groups:` or check Operator-generated rulefiles.

Filenames above are illustrative; do not create or modify extra files beyond the designated Markdown files in this workflow.

### 7.3. Authoritative Unit Test: Pending, Firing, Recovery

Per [Prometheus unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/), `alerts-test.yml` in the lab:

~~~yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="checkout-e2e",instance="checkout-e2e:8080"}'
        values: '1 0 0 0 0 1 1'
    alert_rule_test:
      - eval_time: 2m
        alertname: CheckoutE2EScrapeDown
        exp_alerts: []
      - eval_time: 3m
        alertname: CheckoutE2EScrapeDown
        exp_alerts:
          - exp_labels:
              job: checkout-e2e
              instance: checkout-e2e:8080
              severity: warning
              team: qa
              environment: integration
              service: checkout
            exp_annotations:
              summary: "Checkout target checkout-e2e:8080 unavailable"
              runbook_url: "https://example.invalid/runbook/checkout-e2e"
      - eval_time: 5m
        alertname: CheckoutE2EScrapeDown
        exp_alerts: []
    promql_expr_test:
      - expr: 'up{job="checkout-e2e"} == 0'
        eval_time: 3m
        exp_samples:
          - labels: 'up{job="checkout-e2e",instance="checkout-e2e:8080"}'
            value: 0
~~~

Simulated 1-minute evaluation timeline:

| Time | `up` | Rule State | Reason |
| --- | --- | --- | --- |
| 0m | 1 | Inactive | `up==0` returns empty |
| 1m | 0 | Pending starts | Condition first matched |
| 2m | 0 | Pending | Under 2 minutes still |
| 3m | 0 | Firing | Held continuously for 2 minutes |
| 4m | 0 | Firing | Not recovered yet |
| 5m | 1 | Inactive / Resolved transition | Condition cleared |

**PromQL caveat:** `up == 0` emits sample **value 0** when down, keeping the element present so the alert activates. Never rewrite as `up == bool 0`: on healthy targets, `bool` emits element 0 and triggers false alerts!

Run in the lab:

~~~bash
promtool test rules alerts-test.yml
~~~

To unit-test recording rules too, add `promql_expr_test` entries over sufficient Counter samples checking expected labels and values. Respect `rate()` intervals and floating-point behavior (`fuzzy_compare` where appropriate, never widened to mask broken logic).

### 7.4. Unit Tests Do Not Prove Operator Selection, Reloads, or Alert Delivery

`promtool test rules` replays simulated time series without running Pods, scraping targets, querying Grafana, or hitting Alertmanager. Even when unit tests pass, integration pipelines must still prove:

- Prometheus / Operator **selected and loaded** the rules.
- Expressions run cleanly on **live series** with intended labels.
- Pending/Firing transitions align with real evaluation cadence.
- Prometheus connects cleanly to configured Alertmanager endpoints.
- Alertmanager routing, grouping, and webhook delivery succeed.
- Grafana queries the right datasource.

### 7.5. Checking Rules API and Self-Metrics at Runtime

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules' \
  | jq '.data.groups[] | {name, interval, rules}'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alerts' \
  | jq '.data.alerts[] | {labels,annotations,state,activeAt}'
~~~

Query the exact Prometheus server under test. If `PrometheusRule` CR exists while `/api/v1/rules` omits it, inspect `ruleSelector`/`ruleNamespaceSelector`, generated rulefile ConfigMaps, `rule_files` paths, and `config-reloader`. If the rule is loaded yet Inactive, debug PromQL rather than blindly editing discovery.

Self-metrics:

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[5m])
~~~

Verify label/version schema live. Clean config reloads don't validate PromQL logic; climbing evaluation failures signal query timeouts, parse/runtime faults, or sample type errors.

## 8. Automating Alert State Transitions in the Lab

### 8.1. Two Fault-Induction Scenarios

**Scenario A — scrape failure:** in an **isolated lab namespace**, block or stop the demo exporter long enough for an active target to emit `up=0`. Do not delete the ServiceMonitor or Service from discovery, because vanishing targets drop `up` instead of flipping it to 0.

**Scenario B — business-error burst:** keep the scraper UP and drive test error requests at > 0.1/s continuously across the rate window plus `for` to trigger `CheckoutE2EErrorBurst`. This validates the full pipeline from instrumentation → scrape → PromQL → alert while metrics continue flowing, making it preferable to killing targets in most E2E runs.

Both scenarios need **preconditions**: verified rule versions, expected labels, healthy clean baselines, and working Alertmanager test routes.

### 8.2. Measure the Full Timeline Instead of Guessing

~~~mermaid
flowchart LR
    A["T0 traffic/error<br/>creates condition"] --> B["T1 exporter<br/>exposes metric"]
    B --> C["T2 Prometheus scrape<br/>records sample"]
    C --> D["T3 rule evaluation<br/>Pending"]
    D -->|"continuous for"| E["T4 Firing"]
    E --> F["T5 Alertmanager receives"]
    F -->|"group_wait + route"| G["T6 Test webhook receives"]
    G --> H["T7 Recovery/resolved<br/>if send_resolved"]
~~~

Minimum end-to-end duration reflects:

- Scrape interval and sample alignment before/after scrapes.
- Rule expression range window and group `evaluation_interval`.
- `for` requiring **continuous true evaluations**.
- Alertmanager `group_wait`, `group_interval`, `repeat_interval`, grouping, inhibitions, and silences.
- HTTP transport, retries, webhook processing, clock skew, and network latency.
- Upon recovery, Prometheus resolves at the next clean evaluation while Alertmanager resolved dispatch depends on scheduler/`send_resolved` settings.

**Never add `range [2m] + for 1m = exact 3m` mechanically.** Range selectors inspect past samples while `for` counts consecutive true rule evaluations—when matching starts depends on traffic rate, warm-up samples, and tick alignment.

### 8.3. Use Deadline Polling Instead of Fixed Sleeps

Illustrative runner logic (pseudocode):

~~~text
deadline = now + e2e_budget
assert baseline target UP and alert not firing

generate test traffic with controlled outcome/error rate

poll with jitter until deadline:
    read Prometheus query expression
    record observation timestamp and sample count
    read Prometheus /api/v1/alerts
    if Pending observed: record transition
    if Firing observed: record transition, break

assert Firing within deadline; fail with diagnostic evidence otherwise

poll Alertmanager /api/v2/alerts and test webhook inbox
assert matching alert labels + status=firing
assert webhook payload contains required annotations and receiver identity

stop fault injection / restore successful traffic
poll until condition no longer holds and alert resolves
if send_resolved is enabled:
    assert resolved webhook event (allow documented grouping delay)
cleanup test resources and route
~~~

**Polling is non-destructive.** Never POST alerts directly into Alertmanager to claim app-to-AM E2E coverage, because that skips Prometheus rule evaluation. Direct POSTs are useful strictly as **route-only integration tests** against an **isolated** Alertmanager.

### 8.4. Firing Does Not Prove Notification Delivery

After inspecting targets/rules/alerts, verify Prometheus's Alertmanager connection:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alertmanagers' \
  | jq '.data'
~~~

If no Alertmanager endpoint is active/reachable, Prometheus fires locally without dispatching. Once dispatched, Alertmanager may still **group, silence, inhibit, or hit receiver errors**. Always inspect Alertmanager API/UI and the webhook receiver.

## 9. Alertmanager: Routing, Grouping, Deduplication, and Webhook Assertions

### 9.1. Isolated Lab Alertmanager Configuration

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-fallback
  group_by: [alertname,environment,service]
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 5m
  routes:
    - receiver: webhook-e2e
      matchers:
        - environment="integration"
        - team="qa"

receivers:
  - name: lab-fallback
    webhook_configs:
      - url: http://webhook-e2e:8081/unexpected
        send_resolved: true
  - name: webhook-e2e
    webhook_configs:
      - url: http://webhook-e2e:8081/alerts
        send_resolved: true
~~~

**Isolated lab only.** Sending the default route to `/unexpected` traps mislabeled test alerts instead of dropping them silently. Never copy this verbatim into production; production receiver URLs, TLS/auth, routing, grouping, and privacy must follow policy. `webhook-e2e` here is an example service running inside the lab namespace/network.

Validate before loading:

~~~bash
amtool check-config alertmanager.yml
~~~

Passing syntax checks **does not guarantee webhooks return 2xx or expected payloads**.

### 9.2. Alertmanager API vs. Webhook Assertions

Against an authorized test Alertmanager endpoint:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9093/api/v2/alerts' \
  | jq '.[] | {labels,annotations,status}'
~~~

Alerts visible in the Alertmanager API may still sit queued before notification delivery. Test webhooks should capture payloads like:

~~~json
{
  "receiver": "webhook-e2e",
  "status": "firing",
  "groupLabels": {
    "alertname": "CheckoutE2EScrapeDown",
    "environment": "integration",
    "service": "checkout"
  },
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "CheckoutE2EScrapeDown",
        "environment": "integration",
        "service": "checkout",
        "team": "qa",
        "severity": "warning"
      }
    }
  ]
}
~~~

This JSON is a **partial structural fragment**; real Alertmanager webhook payloads also carry `commonLabels`, `commonAnnotations`, `externalURL`, `startsAt`, `endsAt`, `generatorURL`, etc. Avoid strict full-object equality against this minimal fragment when Prometheus attaches `instance`, `job`, or extra fields—assert strictly the contract fields.

### 9.3. Grouping, HA Deduplication, and Notification Counts

Alertmanager batches multiple alert instances sharing `group_by` labels into **one HTTP POST containing an `alerts` array**, without re-sending on every Prometheus firing tick. Multiple HA Prometheus replicas deduplicate cleanly only when labels align properly. Therefore:

- Assert **at least one matching notification** within deadline rather than “1 POST per alert instance.”
- Assert receiver, route, labels, annotations, and `firing` status.
- Distinguish initial group delivery (post `group_wait`) from subsequent group updates (`group_interval`).
- `repeat_interval` controls resend cadence, never Prometheus evaluation frequency.
- Alerts resolving **before `group_wait` elapses** may emit no firing webhook at all.
- Under HA Alertmanager network partitions, duplicate deliveries can happen—avoid brittle `exactly-once` assertions across every chaos test.

### 9.4. Silences and Inhibitions

**Silences** mute notifications matching label/time selectors even while alerts stay active in Alertmanager. **Inhibitions** suppress downstream alerts when higher-priority alerts fire. Routing tests should verify:

1. Unsilenced alert → webhook receives firing.
2. Lab silence matching test labels → alert remains active yet suppressed from webhook.
3. Expire/delete silence → notifications resume per group timers.
4. Trigger source alert for an inhibition rule → target alert suppressed cleanly.
5. Zero silences leak into production or survive post-lab cleanup.

Verify silences and inhibitions through the Alertmanager API/UI for your version rather than guessing from receiver logs alone.

### 9.5. Resolved Webhooks and Receiver Readiness

When the fault clears, Prometheus stops firing and pushes resolved ends to Alertmanager. With `send_resolved: true`, the receiver obtains a resolved payload within scheduler delays—assert with bounded deadlines instead of expecting instant resolved HTTP POSTs on the recovery tick.

Test webhooks should return 2xx quickly while recording arrival timestamps and payloads durably in the lab; HTTP 200 on `/health` proves liveness only, not receipt of Alertmanager alerts. Test HTTP 500 receiver errors explicitly to verify Alertmanager retry counters/logs without duplicating incident state.

### 9.6. Route-Only Tests Do Not Substitute for App-to-AM E2E

In an **isolated test Alertmanager**, POSTing a synthetic payload to `/api/v2/alerts` exercises routing and webhook serialization immediately without waiting on scraping or `for`. That path **skips Prometheus entirely**—report it as `Alertmanager route integration PASS`, never `full E2E PASS`, and never POST synthetic alerts into production Alertmanager.

## 10. Testing Grafana: Healthy Datasource Is Not Enough; Panels Must Render Right

### 10.1. Grafana Separates Query Execution from Presentation

Every panel flows through:

~~~mermaid
flowchart LR
    B["Browser / Dashboard UID"] --> V["Variables, time range<br/>interval / min step"]
    V --> G["Grafana backend<br/>data source UID"]
    G --> P["Prometheus query API"]
    P --> F["Series frames<br/>labels + timestamps"]
    F --> X["Transformations / Overrides"]
    X --> UI["Panel / Legend / Units"]
~~~

Failures strike any step. Grafana loading cleanly with a green datasource health check **never proves panels display data**. Use Query Inspector to separate raw **data frames** from **panel transformations and rendering**.

### 10.2. Datasource Provisioning with Stable UIDs

Lab Grafana datasource provisioning file:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus E2E
    uid: prometheus-e2e
    type: prometheus
    access: proxy
    url: http://prometheus-operated.monitoring-e2e.svc:9090
    isDefault: false
    editable: false
~~~

Service and DNS names are examples—confirm the Service exists and the Grafana Pod can reach it with matching TLS, auth, and tenant headers. Because `access: proxy` routes requests from the **Grafana backend**, curling Prometheus from your browser/laptop **does not** prove the Grafana backend can reach it.

Never commit plaintext credentials in Git provisioning files. Use secret references or `secureJsonData` per security policy without printing tokens in CI logs.

### 10.3. Dashboard Provisioning

~~~yaml
apiVersion: 1
providers:
  - name: checkout-e2e-provider
    orgId: 1
    folder: Integration Tests
    type: file
    disableDeletion: true
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/e2e
~~~

This provider loads JSON dashboards from a mounted path. Per Grafana docs, `updateIntervalSeconds > 10` polls periodically while `<= 10` uses filesystem watches. Verify Pod volume mounts and GitOps sync rather than assuming CI edits automatically appear in Grafana.

### 10.4. Classic Dashboard JSON Fragment

~~~json
{
  "uid": "checkout-e2e",
  "title": "Checkout E2E",
  "panels": [
    {
      "id": 1,
      "title": "Checkout error throughput",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-e2e"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum by(service) (rate(demo_checkout_requests_total{outcome=\"error\",environment=\"integration\"}[2m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        }
      },
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      }
    }
  ]
}
~~~

This **fragment illustrates fields to validate**, not a guaranteed drop-in import across every Grafana version. Dashboard APIs and schemas evolve: Grafana 12+ supports Dashboard API v1/v2, and Grafana 13 begins deprecating legacy `/api` paths ahead of later removal. Align API paths and JSON schemas with your exact Grafana version.

### 10.5. Querying Datasource Metadata via Grafana API

Using secure curl config files provisioned into the CI lab:

~~~bash
curl --fail --silent --show-error \
  --config /run/secrets/grafana-test.curl \
  'http://grafana-e2e:3000/api/datasources/uid/prometheus-e2e' \
  | jq '{uid,name,type,url,access}'
~~~

Verify UID, `type=prometheus`, and target URL. Supporting plugins also expose health endpoints:

~~~bash
curl --silent --show-error \
  --config /run/secrets/grafana-test.curl \
  'http://grafana-e2e:3000/api/datasources/uid/prometheus-e2e/health'
~~~

Health endpoints are **optional across datasource plugins** and subject to RBAC—HTTP 404 or unsupported status does not automatically mean a broken datasource. On Grafana 12/13+, check versioned `/apis/...` endpoints with appropriate service-account scopes, and keep credentials strictly inside protected curl secret configs.

### 10.6. Verifying Dashboard UID and Panel Content

Inside test Grafana UI:

1. Open dashboard by UID `checkout-e2e`.
2. Confirm datasource UID `prometheus-e2e`.
3. Select a time range spanning test runner traffic (e.g., Last 15 minutes).
4. Use a refresh interval short enough to show live samples.
5. Open **Query Inspector**: confirm expanded query expression, start, end, and step.
6. Inspect response data frames: `service="checkout"` series, fresh timestamps, finite values.
7. Confirm transformations neither hide series nor corrupt units.
8. Confirm legend, units (`errors/s` vs. percentage), and thresholds reflect true semantics.
9. After restoring clean traffic, verify the panel updates rather than holding stale values forever.
10. Verify empty/no-data rendering distinctly from numeric zero and query errors.

Pixel-perfect screenshot diffs break across Grafana upgrades, themes, fonts, and viewports; prioritize testing **datasource/query/frame/unit/semantic assertions**, reserving screenshots for UX checks.

### 10.7. Dashboard Variables Can Drop Series Silently

Suppose variable `service` runs a query such as:

~~~text
label_values(demo_checkout_requests_total, service)
~~~

and the panel references:

~~~promql
sum by(service) (
  rate(
    demo_checkout_requests_total{
      service=~"$service",
      environment="integration"
    }[2m]
  )
)
~~~

`service=~"$service"` applies regex matching; multi-select / `All` options expand differently by settings. Test single selection, `All`, empty selection, regex-special characters, and URL query-param overrides. Never confuse exact `service="$service"` with regex `=~` under multi-select.

Also confirm variable queries read the exact same datasource/backend as panels, lest variables offer services absent from the panel's datasource.

### 10.8. Time Ranges, Timezones, and Step Resolution

A panel can appear blank because:

- Selected time window missed the earlier traffic run.
- Browser local timezone differs from UTC timestamps in logs/artifacts.
- Scrape interval is 30s while a short range holds under 2 samples for `rate()`.
- Grafana's `$__rate_interval` differs from hardcoded CI query windows.
- Large `min step` values coarse-grain evaluation or trigger remote downsampling differences.
- `maxDataPoints`, query timeouts, tenant headers, permissions, or response caches interfere.
- Transformations or field overrides hide matching series.
- Transformations coerce No Data into numeric 0, masking collection gaps.

When comparing Grafana against raw Prometheus API calls, match **exact post-variable query, start/end/step, timezone, and datasource UID**.

### 10.9. Never Confuse Grafana-Managed Alerting with Prometheus → Alertmanager

Grafana runs its own alerting engine targeting Grafana contact points—**completely separate from Prometheus alerting rules → Alertmanager**. This lesson covers **Prometheus alerting rules → Alertmanager** alongside Grafana query/dashboard integration. Organizations using Grafana Alerting need separate tests for the Grafana Ruler and contact points, and must identify alert provenance clearly during incidents.

## 11. CI Pipelines: Unit, Integration, and E2E Require Distinct Gates

### 11.1. Recommended Execution Flow

~~~mermaid
flowchart TD
    C["Source commit / PR"] --> S["Static schema & config checks"]
    S --> U["Micrometer unit test / promtool rule unit test"]
    U --> E["Create isolated ephemeral stack"]
    E --> R["Wait ready / discovery / rule load"]
    R --> T["Generate controlled app traffic"]
    T --> Q["Poll metrics and PromQL assertions"]
    Q --> G["Test Grafana datasource/dashboard"]
    G --> A["Induce alert state in lab"]
    A --> W["Assert Alertmanager webhook"]
    W --> H["Recovery + send_resolved + cleanup"]
    H --> REP["Evidence report / gate result"]
~~~

**Not every PR needs 10-minute fault injection.** Split fast vs. thorough gates:

| Gate | Expectation | Cadence |
| --- | --- | --- |
| G0 — Static | YAML/schema syntax, labels, secret scan | Every commit |
| G1 — Unit | Instrumentation & `promtool` rule tests | Every PR |
| G2 — Scrape smoke | Exporter endpoint, target UP, series present | Every PR or post image build |
| G3 — Query | PromQL value/range/freshness/absence checks | Every PR on isolated stack |
| G4 — Grafana | Datasource UID, panel query, unit/frame semantics | PRs modifying dashboards/provisioning |
| G5 — Alert E2E | Pending/Firing → AM route → firing/resolved webhook | Nightly, release gate, or rule/route PRs |
| G6 — Failure/HA | Bad labels, target down, webhook 500, partitions, dedup | Scheduled staging chaos tests |
| G7 — Performance | Scrape/cardinality/rule eval/query p95 budgets | Release / scale testing |

Release-blocking E2E gates must receive realistic time budgets and polling policies rather than getting quietly bypassed for slowness.

### 11.2. Readiness Never Replaces Contract Assertions

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/-/ready
~~~

Prometheus `/-/ready` returning HTTP 200 proves web readiness—**not that a single scrape succeeded**. Alertmanager `/-/ready` never proves receiver delivery works. Wait sequentially for every contract milestone: Pod/Service Ready → Target UP → Fresh samples → Rules loaded → Webhook receipt.

### 11.3. Poll with Deadlines, Never Fixed Sleeps

Pseudocode:

~~~text
deadline = now + time_budget
while now < deadline:
    api = query Prometheus
    if api.status == success and expected labels/values/timestamps pass:
        return PASS
    record last response (redacted)
    wait with bounded interval + jitter
return FAIL with last response, target metadata and elapsed time
~~~

For an alert with `for: 2m`, the deadline must exceed condition generation + scrape/eval lags + `2m` + AM `group_wait` + webhook delivery. Always execute fixture cleanup inside a `finally` block even on failure. Distinguish **polling retries** (safe read retries) from **re-running fault generators** (which skew Counters).

### 11.4. Vector Presence Assertion Example

Read-only existence smoke check:

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=demo_checkout_requests_total{service="checkout",environment="integration"}' \
  | jq -e '.status == "success" and (.data.result | length > 0)'
~~~

This **smoke check** alone does not validate deltas, complete label sets, or timestamps. Rate assertions still require multi-sample coverage and tolerances. Note `jq -e` exits nonzero on false booleans cleanly for CI, while HTTP transport failures must also surface visibly.

### 11.5. Failure Artifacts and Cleanup

On test failure:

- Log run ID, labels, environment, time window, and deploy revision.
- Save redacted Targets API, Rules API, query outputs, and Grafana Query Inspector metadata.
- Log webhook status, matched routes, group timers, and active silences.
- Restore traffic/routes to clean baseline and delete lab fixtures.
- Never wipe shared PVCs or TSDB directories outside verified lab scopes.
- Never promote unapproved test changes into production dashboards or receivers.
- Roll back via versioned manifests/diffs instead of hot-patching Operator Secrets.

On PASS, retain elapsed stage timings too so performance regressions across releases stand out cleanly.

## 12. SLOs, Time Budgets, and Pipeline Non-Determinism

### 12.1. Budgeting End-to-End Deadlines

~~~text
T_end_to_end ≈
    T_application_export
  + T_next_scrape
  + T_query_or_rule_evaluation
  + T_for_condition
  + T_alertmanager_group_wait
  + T_notification_network
  + T_receiver_processing
~~~

Terms **do not strictly sum as worst-case constants**. A `[2m]` range selector can reuse prior baseline samples, matching faster than 2 full minutes; conversely, an uninitialized metric with only one sample delays `rate()` until a second scrape lands.

### 12.2. Example Contract Thresholds

| SLI | Illustrative Pass Criterion | Caveat |
| --- | --- | --- |
| Target discovery | Within 60s of Service Ready | Depends on Operator reconciliation |
| First scrape sample | Within 2 × scrape interval after active target | Longer under transient scrape errors |
| Query freshness | Latest sample age under 2 minutes | Flat Counter still scrapes cleanly |
| Rate readiness | ≥2 samples inside range window | Scrape cadence and steps matter |
| Rule loading | Group/rule visible in `/api/v1/rules` | Does not imply firing |
| Firing transition | Continuous true across `for` within budget | Evaluation tick jitter |
| Firing webhook | Matching alert arrives past `group_wait` | Grouping, silences, inhibitions |
| Resolved notice | Arrives if `send_resolved=true` | Very short spikes may suppress firing+resolved |
| Grafana panel | Query frame contains expected series & unit | Datasource, range, version sensitive |

Calibrate thresholds to live systems and SLAs. Putting a `for: 2m` test behind a 90s CI timeout guarantees design failure regardless of system health.

### 12.3. Tolerances Under Stochastic Timing

- Application Counter deltas in isolated namespaces: exact equality works without background traffic.
- PromQL `rate()/increase()`: allow justified extrapolation tolerances rather than raw integer equality.
- Histogram p95: verify bounded ranges/trends rather than crisp point values on sparse samples.
- Alertmanager group posts: assert at least one matching payload rather than rigid `exactly-once` HTTP counts across HA partitions.
- Grafana visuals: allow minor theme/timezone/viewport drift if screenshots are used.
- Timestamps: anchor everything to UTC API timestamps, not browser display clocks.
- Remote storage: separate ingestion acceptance (`2xx`) from queryable read freshness.

### 12.4. Triage Sequence for Flaky CI Runs

Never raise `sleep` blindly or mash retry until green. Diagnose systematically:

1. Flaky test fixture or traffic driver race.
2. Unregistered metrics or insufficient scrape cycles for `rate()`.
3. Slow rule reloads or `group_wait` outlasting timeouts.
4. Bad dashboard variables or misaligned time windows post-deploy.
5. Noisy neighbors, CPU throttling, DNS blips, or network latency.
6. Genuine defects: dropped metrics, wrong labels, misrouted alerts, webhook 500s.

Every flake requires evidence justifying deadline/harness fixes—never silently disable checks.

## 13. Failure-Injection Matrix: Tests Must Prove Broken Paths Too

Healthy telemetry systems fail cleanly as well as succeeding cleanly. Execute fault injection strictly in authorized lab/staging stacks with verified rollback plans.

| Test Case | How to Induce in Lab | Expected Behavior | Evidence |
| --- | --- | --- | --- |
| Unregistered app metric | Skip triggering Counter code path | Exporter omits series; query empty | Raw `/metrics` / Query API |
| Target healthy | Generate valid test traffic | Target UP; Counter climbs | Targets, delta, PromQL |
| Target DOWN | Block metrics port after active | `up=0`; alert Pending → Firing | Targets / Alerts API |
| Monitor unselected | Change monitor label in lab | Job disappears; no `up=0` emitted | Generated config / SD |
| Bad named port | Mismatch `endpoints.port` vs Service | Job exists; target dropped/missing | Service / SD / relabel |
| Metric relabel drop | Add drop rule on test metric | `up=1`; business metric absent | Scraped vs. post-relabel |
| Counter reset | Restart test app | Raw Counter resets; `rate` avoids false spike | App snapshots / `rate` |
| Zero traffic | Stop sending new requests | Counter stays flat with fresh samples; `rate ≈ 0` | TSDB timestamps |
| Series missing | Temporarily remove metric in exporter | No Data; never coerced to 0 | `absent` / Query API |
| Error burst | Trigger errors on lab route | Error rate rises; rule fires | Runner, PromQL, Alerts |
| Unselected rule | Break `ruleSelector` in lab | Rule missing from Rules API | Operator / Rules API |
| Bad rule syntax | Inject invalid test rule YAML | `promtool` / admission / reloader rejects | CI logs |
| Pending alert | Clear condition before `for` | No Firing webhook sent | Alerts API |
| Quick recovery | Clear before `group_wait` finishes | Firing notice may be suppressed | AM route / receiver logs |
| Silence | Create matching lab silence | Alert stays active without webhook | AM API, webhook sink |
| Inhibition | Trigger source inhibit alert | Target alert suppressed cleanly | AM status / fixtures |
| Wrong receiver | Misconfigure route matchers | Alert hits `/unexpected` fallback; test fails | Fallback webhook inbox |
| Webhook 500 | Make test receiver return HTTP 500 | Retries and failure metrics climb | AM logs / metrics |
| Grafana bad datasource | Pick wrong datasource UID | Panel renders No data / wrong data | Query Inspector |
| Grafana wrong range | Select range excluding test window | Legitimate No data | Query start / end |
| Grafana invalid variable | Pick nonexistent `service` value | Empty data frames cleanly explained | Expanded query |
| Grafana wrong unit | Set `percent` on `req/s` rate | Right query, wrong display flagged | Panel JSON / UI |
| Remote receiver down | Partition central backend in lab | Local TSDB keeps samples; remote lags | Local vs. remote queries |
| HA duplicate scrape | Two Proms scrape one target | Query backend dedups or flags double count | Labels / aggregation |
| Cardinality spike | Short burst with unique label value | Series count jumps → budget gate fails | TSDB head series |
| App/Prom restart | Controlled lab restart | Reset/stale bounds recover cleanly | Time-series timeline |
| Query overload | Expensive lab query | Clean timeout/execution error, never fake 0 | HTTP API / engine metrics |

Assert “no series” and “series equals 0” as distinct test cases. Also test queries returning HTTP 200 with wrong labels/series—mistakes plain HTTP checks never catch.

### 13.1. Testing Against HA Double Counting

Suppose Prometheus A and B scrape the same app with distinct `replica` labels. Querying a non-deduplicating global backend with:

~~~promql
sum(rate(demo_checkout_requests_total[5m]))
~~~

doubles traffic counts. Compare against runner truth and audit replica labels/dedup policies—never strip `replica` and `sum without(replica)` pretending two raw streams add cleanly.

### 13.2. Testing Metric Relabeling and Sample Accounting

When `metric_relabel_configs` drops a metric present on `/metrics`, `up=1` remains true while `scrape_samples_scraped > scrape_samples_post_metric_relabeling`. If a required contract metric vanishes, fail the test; if policy intentionally drops high-cardinality debug metrics, pass. Judge against explicit contract allowlists rather than blindly expecting counts to tie.

### 13.3. Inject Faults at the Right Layer

To test `up==0`, make the exporter refuse connections **while keeping discovery intact**. Deleting the ServiceMonitor tests discovery loss, where `up` disappears instead of hitting 0. To test Alertmanager routing alone, POST synthetic alerts straight to **lab** Alertmanager and explicitly mark scope as route-only.

### 13.4. Avoid Self-Monitoring Blind Spots

If CI Grafana queries a remote backend during a remote-write failure, panels may fail to read sender backlog metrics. Keep an independent local Prometheus query path or separate local vs. remote checks during HA/remote tests.

## 14. Runbook: Empty Dashboard or Webhook Never Received

### 14.1. Step 0 — Capture Reproducible Context

~~~text
Incident/test run ID:
Cluster/environment:
App version and namespace:
Metrics endpoint URL/path:
Prometheus CR and Pod:
ServiceMonitor/PodMonitor name:
Target labels / scrape interval:
Metric name and label sets:
PromQL expression and query time:
Grafana datasource UID/dashboard UID/panel ID:
Alert rule name and for:
Alertmanager instance/route/receiver:
Webhook observation and timestamps:
Last known good deployment:
~~~

Exclude tokens and Secrets. Record UTC timestamps, redacted labels, runner commit/version, and real time budgets.

### 14.2. Step 1 — Does the App Expose the Expected Metric?

~~~bash
curl --fail --silent --show-error \
  http://checkout-e2e:8080/actuator/prometheus \
  | grep '^demo_checkout_requests'
~~~

If missing: check Actuator exposure, Micrometer registry dependency, executed code paths, traffic runner, and naming translation. Fix app HTTP/TLS/auth errors before touching Grafana dashboards.

### 14.3. Step 2 — Do Service, Pods, and EndpointSlices Match?

~~~bash
kubectl -n e2e-observability get svc checkout-e2e --show-labels
kubectl -n e2e-observability get pods -l app=checkout-e2e -o wide
kubectl -n e2e-observability get endpointslices \
  -l kubernetes.io/service-name=checkout-e2e -o wide
kubectl -n e2e-observability get servicemonitor checkout-e2e -o yaml
~~~

Match Service labels, `Service.spec.selector`, Pod readiness, and named ports. Inspect Prometheus CR selectors if Operator generated no job. Having a `ServiceMonitor` object alone never guarantees Prometheus picked it up.

### 14.4. Step 3 — Check Generated Config, Live Config, and Targets

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/status/config \
  | jq -r '.data.yaml' \
  | grep -n 'checkout-e2e'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any' \
  | jq '.data.activeTargets[] | {labels,health,lastError,scrapeUrl}'
~~~

Job in Secret yet missing from live config → check `config-reloader` / reloads. Job in live config yet zero targets → check SD, relabeling, RBAC. Target `down` → check path, auth, TLS, network, timeouts. Target `up` yet business metrics absent → check exporter names, `metric_relabel_configs`, and selectors.

### 14.5. Step 4 — Verify TSDB Series and PromQL

~~~bash
curl --get --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/query \
  --data-urlencode \
  'query=demo_checkout_requests_total{service="checkout",outcome="error"}' \
  | jq '.'
~~~

Check `resultType`, labels, timestamps, and numeric `0` vs. empty vector. Run the exact panel/rule query over identical start/end/step values. If `rate()[2m]` ran on a single initial sample, wait for more scrapes or size the window properly—never add `or vector(0)` to hide missing data.

### 14.6. Step 5 — Verify Grafana Datasource and Panel Mechanics

- Correct panel datasource UID?
- Can the Grafana Pod connect to Prometheus across its pod network?
- Does Query Inspector show accurate expanded variables, start, end, and step?
- Do response data frames hold non-empty series and points?
- Do panel transformations, legends, or unit overrides distort values?
- Do browser timezone and time range overlap the test run?
- Are caches, downsampling, remote-query errors, or point limits interfering?

Prometheus API right yet Grafana frames empty → troubleshoot datasource, time range, variables, and network. Frames populated yet panel blank/wrong → troubleshoot transformations, units, axes, and thresholds.

### 14.7. Step 6 — Check Rule Loading and State Transitions

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/rules \
  | jq '.data.groups[].name'

curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/alerts \
  | jq '.data.alerts[] | {state,labels,activeAt}'
~~~

Rule missing → inspect `PrometheusRule` selectors / generated ConfigMaps (if using Operator) and reloads. Rule Inactive → debug PromQL inputs and labels. Rule Pending → wait continuously across `for` without breaking the condition. Rule Firing without notifications → move to Alertmanager.

### 14.8. Step 7 — Check Alertmanager Receipt, Routing, and Notification

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/alertmanagers \
  | jq '.data'

curl --fail --silent --show-error \
  http://127.0.0.1:9093/api/v2/alerts \
  | jq '.[] | {labels,annotations,status}'
~~~

Inspect route matchers, `group_wait`, `group_interval`, `repeat_interval`, silences, inhibitions, and receivers. Active in Alertmanager yet missing at webhook → inspect routing trees, webhook HTTP responses/logs, and Alertmanager notification-failure metrics. Webhook arrived yet assertions fail → inspect `groupLabels`, `commonLabels`, and multi-alert arrays rather than assuming single-alert payloads.

### 14.9. Step 8 — Recover, Verify, and Close

- Stop fault injection and restore baseline traffic.
- Confirm fresh scrapes resume and `up=1`.
- Confirm rules return to inactive/resolved and resolved webhooks fire if enabled.
- Confirm Grafana panels recover cleanly.
- Confirm zero stray alerts landed in `/unexpected`.
- Clean up lab fixtures/namespaces carefully without removing external PVCs or Secrets.
- Record timelines, expected vs. actual results, and SLO impacts.
- Update test gates to prevent recurrence.

## 15. Observing Performance, Cardinality, and Data Correctness at Scale

### 15.1. Scrape Health Alone Misses Growth Pressure

Monitor on Prometheus:

~~~promql
scrape_duration_seconds
~~~

~~~promql
scrape_samples_scraped
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

These track payload growth and TSDB pressure. An exporter returning `up=1` while scrape duration creeps toward timeout or head series spike warns of impending outage.

### 15.2. Rule Evaluation and Query Latency Budgets

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_rule_group_interval_seconds
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[5m])
~~~

When group runtime nears or exceeds interval, evaluations lag or skip. Verify exact metric labels per version. Benchmark heavy range queries via p95 latency, CPU, and series scanned rather than stopping at HTTP 200.

### 15.3. Cardinality Contracts

Send ~100 test requests using finite labels: `demo_checkout_requests_total` series count should scale solely with Pods and permitted `outcome` values—**never linearly with request volume**. Alert immediately on high-cardinality regressions like ID-containing URLs, UUIDs, user IDs, or exception strings. Measure isolated job deltas or family cardinalities rather than raw cluster-wide totals.

### 15.4. Telemetry SLOs Differ from App SLOs

User-facing HTTP 200 does not imply exporters work, queries succeed, or pages reach on-call. Track telemetry SLIs explicitly:

- **Collection:** % of expected targets UP with required metrics present.
- **Freshness:** sample timestamp age per consumer.
- **Query correctness:** % of synthetic canary queries returning contract labels/values.
- **Alert timeliness:** lag from breach onset to Prometheus Firing.
- **Delivery timeliness:** lag from Prometheus Firing to receiver receipt.
- **Data completeness:** expected records/series preserved across relabeling, dedup, and remote write.

These degrade independently of app uptime; E2E tests form one slice of broader observability verification.

### 15.5. Testing Long-Range Queries and Remote Storage

When Grafana queries a remote backend (Mimir/Thanos), test beyond local Prometheus:

1. Local source: scrapes succeed and TSDB stores fresh samples.
2. Remote write/receiver: samples arrive with zero permanent failures/drops.
3. Query backend: correct tenant, time range, HA dedup, and partial-response flags.
4. Grafana: matching datasource UID/URL and non-stale response frames.

Remote HTTP 200 returning partial shards silently undercounts traffic—a correctness bug despite 200 status. Billing and error-budget queries should fail closed or surface explicit Unknown states when sources drop.

## 16. Eight Integration Labs with Acceptance Criteria

**Preconditions:** isolated lab/staging stack running Prometheus, Grafana, Alertmanager, and a test notification webhook; never inject faults into live production workloads. Verify exact cluster names and paths first, and operate solely within authorized permissions.

### Lab A — Instrumentation and Exporter Contract

1. Deploy test checkout app with Micrometer Prometheus registry and `/actuator/prometheus`.
2. Register `success` and `error` outcome Counters upfront at startup.
3. Send 30 success requests and 10 intentional error requests in an isolated namespace.
4. Capture Counter snapshots before and after; assert deltas 30 and 10 absent background load.
5. Fetch exporter `/metrics` output, verifying names, types, labels, timestamps, and HTTP 200.
6. Send 1,000 more requests and verify **series cardinality does not grow with request volume**.
7. Confirm zero emails, order IDs, or tokens appear in labels, payloads, or logs.
8. Clean up lab workloads and fixtures per owner.

**Pass criterion:** valid exporter, accurate Counter deltas, bounded labels, zero PII leaks. (Not full E2E yet.)

### Lab B — Discovery, Scraping, and Stale Series

1. Create lab `Service` + `ServiceMonitor` with matching labels and port names.
2. Inspect Prometheus CR selectors and generated config.
3. Wait for live config job load, Active Target UP, and fresh business samples.
4. In the isolated lab, intentionally misname the Service port in `ServiceMonitor`; confirm target drops cleanly.
5. Restore port, then make the exporter return HTTP 503 (without deleting the Service).
6. Observe Active Target DOWN and `up=0`.
7. Contrast `up==0` with `absent_over_time(up{...}[5m])`.
8. Restore exporter and confirm fresh samples resume in TSDB.

**Pass criterion:** accurately articulate why a missing target differs from a DOWN target without using zero-fill or cluster-wide selectors.

### Lab C — PromQL Instant/Range Queries and Counter Resets

1. Generate steady baseline Counter traffic for 3–5 minutes.
2. Run instant Counter queries; record labels and latest sample timestamp.
3. Run `rate(counter[2m])` and `increase(counter[5m])` across multiple steps.
4. Compare app snapshot deltas against PromQL results, accounting for extrapolation.
5. Restart the lab app and generate additional traffic.
6. Confirm raw Counter resets to 0 while `rate`/`increase` avoid false spikes.
7. Query a short window holding only one sample to observe empty/insufficient output.
8. Verify absent metrics vs. flat zero-rate metrics remain clearly distinct.

**Pass criterion:** command of windows/steps, resets, labels, missing vs. zero, and tolerances.

### Lab D — Alert Rule Unit Tests with `for`

1. Author a Prometheus rule alerting on `up==0` with `for: 2m` and test labels.
2. Run `promtool check rules`.
3. Create fixture `up=1,0,0,0,0,1` at 1m intervals.
4. Run `promtool test rules` asserting checkpoints at 2m, 3m, and 5m.
5. Temporarily swap `expr` to `up==bool 0` and observe why healthy targets risk false firing.
6. Fix back and verify all expected labels/annotations pass.
7. Load the rule into lab Prometheus and confirm via Rules API.
8. Remember unit tests still don't verify webhook delivery.

**Pass criterion:** unit tests cover Pending/Firing/Resolved timeline and filter vs. `bool` semantics.

### Lab E — App Error Burst → Prometheus → Alertmanager

1. Enable `CheckoutE2EErrorBurst` in lab Prometheus.
2. Confirm baseline alert Inactive and per-outcome Counters healthy.
3. Drive error bursts > 0.1/s steadily across the range window and `for`.
4. Poll Query/Rules/Alerts APIs, timestamping Pending and Firing transitions.
5. Confirm active Alertmanager endpoints in Prometheus.
6. Confirm Alertmanager API holds exact expected labels and annotations.
7. Verify lab webhook receives firing payload under the intended receiver.
8. Stop injecting errors, verify condition clears, and verify resolved notice if enabled.
9. Confirm zero payloads leaked to production routes or `/unexpected`.

**Pass criterion:** controlled app fault traverses **instrumentation → scrape → PromQL/rule → Alertmanager → webhook**.

### Lab F — Grafana Variables, Units, and Time Ranges

1. Provision datasource UID `prometheus-e2e`; verify URL and Grafana backend reachability.
2. Provision dashboard UID `checkout-e2e` plotting errors/s.
3. Use Query Inspector to compare exact panel queries against raw PromQL API outputs.
4. Verify returned data frames and `errors/s` units.
5. Pick a time range outside test traffic and confirm No Data renders (not 0).
6. Pick a non-existent `service` variable and verify clean empty handling.
7. Test `All`, multi-select, and regex escaping if supported.
8. Temporarily hide series via a lab transformation to observe presentation masking bugs.
9. Restore provisioned dashboard JSON; never edit production dashboards directly.

**Pass criterion:** datasource, query, frame, and panel all verified (never trusting green health alone).

### Lab G — Alertmanager Routing, `group_wait`, Silences, and Webhook 500s

1. Configure lab Alertmanager with root fallback `/unexpected` and route `/alerts`.
2. Verify `amtool check-config` and sink readiness.
3. POST one **synthetic alert directly to lab APIv2** to exercise routing (documented as route-only).
4. Verify `/alerts` receives expected labels and annotations.
5. Send two alert instances sharing group labels; observe single-POST batching.
6. Create a lab silence and confirm active alerts stop firing webhooks per policy.
7. Make the test webhook return HTTP 500; inspect failure metrics and retry logs.
8. Remove silence, restore HTTP 2xx, emit resolved, and clean up.
9. Re-run end-to-end from Prometheus rules for complete E2E proof.

**Pass criterion:** verified grouping, silences, retries, dedup, and why route-only differs from full E2E.

### Lab H — HA, Remote Receivers, and Performance Regressions

1. Run dual Prometheus A/B scraping the same test exporter with distinct TSDBs.
2. Audit labels and dedup policies in the remote query backend if present.
3. Stop one Prometheus replica and confirm the peer maintains continuous data.
4. Pause the lab remote receiver briefly and confirm local Prometheus keeps querying cleanly.
5. Recover the receiver and reconcile remote canary queries against local truth.
6. Inject one short bounded high-cardinality test label burst to observe TSDB head series growth.
7. Alert on missing targets/senders and degraded freshness.
8. Review rule runtime, scrape duration, TSDB head series, and CPU/RAM impact.
9. Revert configs, Secrets, and routes to baseline, archiving the run report.

**Pass criterion:** zero HA double counts, no mistaking 2xx for completeness, cardinality limits respected, clean rollback verified.

### 16.1. Lab Report Template

~~~text
Lab ID:
Run ID, app build/image digest:
Prometheus/Grafana/Alertmanager versions:
Namespace(s) and owners:
Baseline checks:
Traffic/fault injection timestamps:
Target labels and health:
PromQL expression, expected and observed:
Rule pending/firing/resolved times:
Grafana datasource UID, panel frame and unit:
Alertmanager matched receiver and webhook payload:
No-data and negative-case outcomes:
Unexpected counters/series:
Cleanup and rollback:
PASS / FAIL / INCONCLUSIVE with evidence:
~~~

**Never promote `INCONCLUSIVE` to `PASS`.** If a lab webhook dies or permissions fail, log the blocker and re-run once fixed rather than mutating production.

## 17. Self-Assessment Questions with Answers

### Question 1 — Is Exporter HTTP 200 Enough for E2E PASS?

`/actuator/prometheus` returns HTTP 200. Does that prove dashboards and alerts work?

**Answer:** No. You still must verify ServiceMonitor discovery, scraping, TSDB ingestion, PromQL, Grafana datasources/panels, rule evaluation, Alertmanager routing, and webhook delivery.

### Question 2 — Endpoint 200 Yet Counter Missing

No traffic was generated yet and the Counter only initializes lazily on first request. Queries return empty. Blame scraping?

**Answer:** Not yet. Verify meter registration, traffic generation, and raw exporter output first.

### Question 3 — Expecting Delta Equal to Sent Requests

Counter starts at 120; after 30 successes it reaches 150. Should tests assert `after = 30`?

**Answer:** No. For Counters with prior state, assert `delta = 30` when isolated from background traffic and restarts.

### Question 4 — Dangerous Metric Labels

Should you attach a random UUID `request_id` label to trace individual requests in Prometheus?

**Answer:** No—that explodes cardinality. Use logs/traces/artifacts for per-request IDs and keep metric labels bounded.

### Question 5 — What Does `ServiceMonitor` Select?

`ServiceMonitor.spec.selector.matchLabels.app=checkout-e2e` matches Pod labels while Service metadata lacks it. Why might targets stay missing?

**Answer:** Because `ServiceMonitor` selects **Service labels**; `Service.spec.selector` selects Pods.

### Question 6 — Named Ports

Service port name is `metrics` while `targetPort` is `http-metrics`. Which name goes in `ServiceMonitor.endpoints.port`?

**Answer:** `metrics`, the Service port name—never the container port name.

### Question 7 — Having a Monitor CR Isn't Enough

`kubectl get servicemonitor` lists the CR yet generated Prometheus config lacks the job. Check what first?

**Answer:** Prometheus CR `serviceMonitorSelector`/`serviceMonitorNamespaceSelector`, monitor metadata labels, namespace labels, and Operator events.

### Question 8 — Job in Secret Yet Missing at Runtime

Generated Secret includes `checkout-e2e` while Prometheus `/api/v1/status/config` omits it. Why?

**Answer:** Unmounted Secret update, failed `config-reloader`, Prometheus rejecting invalid config, or querying the wrong Pod/replica.

### Question 9 — Target Vanishes

Relabeling drops a ServiceMonitor target completely. Does `up==0` reliably catch it?

**Answer:** No. When series disappear completely, `up==0` returns empty. Pair with expected-inventory / `absent` alerts.

### Question 10 — Target DOWN

Targets API reports `health=down` with `lastError=connection refused`. Is `ServiceMonitor` selection broken?

**Answer:** No. Discovery picked the target cleanly; scraping failed on port, listener, network, or endpoint reachability.

### Question 11 — App Metrics Missing Despite Scrape

`up=1` and `scrape_samples_scraped` is high, yet `scrape_samples_post_metric_relabeling` drops low. Suspect what?

**Answer:** Metric relabeling rules dropped samples; audit relabel rules, metric names, labels, and allowlists.

### Question 12 — Empty Instant Vector

Prometheus API returns HTTP 200, `status=success`, `data.result=[]`. Zero errors?

**Answer:** It proves only valid syntax matching zero series—still FAIL if the test contract requires present data.

### Question 13 — `rate` on a Single Sample

Ten seconds after deploy, `[2m]` holds just one sample. Can `rate(counter[2m])` return empty?

**Answer:** Yes. At least two matching samples are needed in the range window; wait across enough scrape cycles.

### Question 14 — Is `increase` Always Exact Integer?

Runner sent 10 events. Must `increase(counter[5m])` equal `10.0` precisely?

**Answer:** Not necessarily—PromQL extrapolates across window boundaries, handles resets, and aligns timestamps. Compare app deltas for exact integer checks or use justified PromQL tolerances.

### Question 15 — `bool` Modifier in Alerts

Rule writes `up == bool 0`. Can it fire when `up=1`?

**Answer:** Yes. `bool` emits an element with value `0`, which Prometheus treats as an active alert element. Use filtering `up == 0` without `bool`.

### Question 16 — `promtool check` vs. `test`

Does passing `promtool check rules` prove Pending/Firing logic holds?

**Answer:** No. `check rules` validates syntax/lint; `promtool test rules` validates behavior on simulated series. Neither replaces live integration tests.

### Question 17 — `promtool` with Kubernetes CRs

Can raw Kubernetes `kind: PrometheusRule` YAML pass directly to `promtool check rules`?

**Answer:** Not directly. Extract `spec.groups` under root `groups:` or validate Operator-generated rulefiles.

### Question 18 — Pending Timeline

Rule with `for: 2m` first matches at t=1m evaluation. Firing at t=2m?

**Answer:** Not yet—still Pending after 1m. Assuming uninterrupted matching at t=3m, it transitions to Firing then (subject to live evaluation cadence).

### Question 19 — Range Selector Plus `for`

`rate(errors_total[2m]) > 0.1` with `for: 1m`. Always fires strictly 3 minutes after the first error?

**Answer:** No. Range windows and `for` timers don't simply add cleanly; sample readiness, averaging, traffic rates, and tick alignment all shift timing.

### Question 20 — Recording Rule Loaded Yet No Samples

Rules API lists the rule, yet the output metric is absent. Possible causes?

**Answer:** Empty input vectors, evaluation failures, waiting for first tick, or label mismatches—run the raw expression and check rule group health.

### Question 21 — Grafana Health Returns 200

Datasource health returns OK while the checkout panel shows No Data. Is Grafana verified?

**Answer:** No. Check panel datasource UID, data frames, variables, time range, expression, step, and transformations.

### Question 22 — Wrong Panel Units

Panel charts `rate(error_counter[2m])` formatted as percent. Can the dashboard still be wrong despite valid PromQL?

**Answer:** Yes. Counter rate is events/sec, not percent—compute an actual ratio and format units consistently.

### Question 23 — Grafana Multi-Select Variables

Panel uses `service="$service"` with multi-select enabled. Why No Data?

**Answer:** Exact equality rejects multi-value regex expansions; use `service=~"$service"` and inspect expanded queries in Query Inspector.

### Question 24 — Grafana Datasource URL

Laptop curl reaches Prometheus while Grafana queries fail. Possible?

**Answer:** Yes. Under `access: proxy`, the **Grafana server backend** connects via cluster DNS/network/TLS/auth rather than the user's browser.

### Question 25 — Dashboard Time Range

PromQL API queries data from 10 minutes ago while Grafana Last 5 minutes shows empty. Lost data?

**Answer:** Not necessarily—always align identical start/end/step, UTC timezone, and expanded query variables.

### Question 26 — Firing Without Delivery

Prometheus Alerts API reports Firing. Done with Alertmanager E2E?

**Answer:** No. Still check Alertmanager endpoint health, routing matchers, silences, inhibitions, webhook HTTP delivery, and payload contents.

### Question 27 — `group_wait`

Alert fires and resolves before `group_wait` elapses. Must a firing webhook be emitted?

**Answer:** No. Alertmanager may intentionally suppress brief flapping inside `group_wait` to reduce noise.

### Question 28 — Grouping

Two instances fire sharing `group_by` labels. Must the webhook get two separate HTTP POSTs?

**Answer:** No. Alertmanager can bundle multiple alerts inside one grouped POST—assert group payloads rather than rigid POST counts.

### Question 29 — Silences

Alertmanager UI shows an active alert yet the webhook receives nothing. Why?

**Answer:** Active alerts can be muted by matching silences or inhibitions—check Alertmanager statuses and active silences/routes.

### Question 30 — Direct Alertmanager POST

POSTing a fake alert to `/api/v2/alerts` reaches the webhook cleanly. Claim full app-to-alert E2E PASS?

**Answer:** No. That is route-only verification skipping app metrics, Prometheus scrapes, and rule evaluation.

### Question 31 — `send_resolved`

App errors stop while `send_resolved: true` hasn't hit the webhook immediately. Broken?

**Answer:** Not immediately—wait across Prometheus resolution evaluation, Alertmanager grouping intervals, and network budgets.

### Question 32 — HA Duplicate Metrics

Prometheus A and B scrape the same target while the remote backend doesn't dedup. Can `sum(rate(requests_total[5m]))` double-count?

**Answer:** Yes. Compare against runner truth and enforce proper dedup rather than stripping `replica` via `sum without(replica)`.

### Question 33 — Cardinality Regression

Requests jump from 100 to 10,000 under finite labels. Should series count grow 100× too?

**Answer:** No. Sample values grow while series counts depend strictly on bounded label values and Pods; linear series growth signals an unbounded label leak.

### Question 34 — Present Locally, Missing Remotely

Local Prometheus has samples while remote-backed Grafana displays No Data. Rewrite the exporter first?

**Answer:** No. Inspect remote-write queues/errors, receiver ingestion, tenant/HA dedup, and query-frontend partial-response logs.

### Question 35 — Fixed CI Sleep

Rule uses `for: 2m` and AM uses `group_wait: 10s`, yet CI times out at 90s. Does test failure prove system failure?

**Answer:** No—the test budget is too small by math. Poll up to realistic deadlines and log timelines.

### Question 36 — Acceptance Gate

Exporter returns 200, Targets UP, Grafana draws one frame, Prometheus Fires, yet the webhook got nothing. Full E2E PASS?

**Answer:** No. Acceptance requires end-to-end delivery proven at the receiver with expected payload, labels, and resolved handling if configured.

## 18. CI/CD and Pre-Production Acceptance Checklist

### Instrumentation and Input Data

- [ ] Defined owners for metric names, `TYPE`, `HELP`, units, labels, and cardinality budgets.
- [ ] App registers Prometheus metrics cleanly and exposes `/metrics` over expected path/security settings.
- [ ] Exporter HTTP checks run after traffic drivers exercise real instrumented paths.
- [ ] Counters use bounded labels only, free of PII, tokens, order IDs, or UUIDs.
- [ ] Counter checks verify pre/post deltas instead of hardcoded absolute totals on long-lived apps.
- [ ] All application replicas emit identical schemas.
- [ ] Baseline healthy, error-burst, and recovery scenarios defined.
- [ ] Verified behavior when metrics stay unregistered/idle or miss expected labels.
- [ ] Checked exported metric names directly rather than assuming Java builder names literally.
- [ ] Latency histograms define concrete buckets/types compatible with PromQL queries under sufficient load.

### Discovery, Scraping, and TSDB

- [ ] Prometheus CR matches intended `ServiceMonitor`/`PodMonitor` and namespaces cleanly.
- [ ] `ServiceMonitor` selector matches Service metadata labels.
- [ ] `Service.spec.selector` matches Pod labels with Ready EndpointSlice addresses.
- [ ] `ServiceMonitor.endpoints.port` names the Service port, not container port.
- [ ] Both Operator-generated config and live `/api/v1/status/config` checked.
- [ ] Target present in Active Targets without unwanted relabel drops.
- [ ] Target stays UP with empty `lastError` across multiple scrape intervals.
- [ ] Fresh samples queried by exact labels and timestamps within retention.
- [ ] Verified both Active DOWN (`up=0`) and missing target (absent `up`) independently.
- [ ] Audited `scrape_samples_scraped` vs. `scrape_samples_post_metric_relabeling`.
- [ ] Never accepted `up=1` alone as E2E PASS.
- [ ] Never used zero-filling to hide missing targets or dropped metrics.

### PromQL and Rules

- [ ] Contract covers instant vector `resultType`, labels, values, and timestamps.
- [ ] Range queries cover start/end/step with sufficient window samples.
- [ ] `rate()/increase()` respect Counter reset semantics with justified tolerances.
- [ ] Error ratios align numerator/denominator labels cleanly and handle zero traffic.
- [ ] Never sums non-deduped HA replicas blindly.
- [ ] Tests distinguish empty vectors from numeric zero values.
- [ ] Ran `promtool check config` on full Prometheus configs.
- [ ] Ran `promtool check rules` and `promtool test rules` cleanly.
- [ ] Unit tests assert healthy, pending, firing, recovery, and rendered annotations.
- [ ] Alert expressions avoid accidental `bool` triggering on `0` values.
- [ ] Rules confirmed loaded via Prometheus `/api/v1/rules` post-reconciliation.
- [ ] Alert rule expressions tested on real ingested series rather than `vector(1)`.
- [ ] Rule evaluation errors and durations monitored under load.
- [ ] Negative tests cover unselected rules, invalid rules, and missing labels.

### Grafana Dashboards

- [ ] Grafana datasource UID, type, URL, tenant/auth, and proxy mode verified.
- [ ] Grafana backend connectivity to Prometheus verified (not just user browsers).
- [ ] Dashboard UID, panel IDs, and JSON/provisioning schemas match Grafana version.
- [ ] Query Inspector confirms exact expanded PromQL, time ranges, and steps.
- [ ] Data frames carry expected labels, timestamps, and values.
- [ ] Variables (`default`, `All`, multi-select, empty) tested with clean regex escaping.
- [ ] Units and legends reflect true meanings (`req/s`, ratios, seconds, counts).
- [ ] No Data, query errors, and numeric zeros display distinctly.
- [ ] Transformations and overrides verified not to conceal or skew data.
- [ ] Screenshots treated strictly as optional visual checks, never replacing frame assertions.
- [ ] Version-specific API changes checked (Grafana 12+/13+).
- [ ] Dashboards provisioned from Git without unmanaged UI drift.

### Alertmanager and Notifications

- [ ] Test Alertmanager isolated cleanly from production receivers.
- [ ] All test alerts carry scoped labels preventing accidental live pages.
- [ ] Prometheus alerting config connects to active Alertmanager endpoints.
- [ ] Firing transitions verified via Prometheus `/api/v1/alerts`.
- [ ] Alertmanager API holds exact alert labels and annotations.
- [ ] Routing trees/matchers hit intended test receivers while trapping stray alerts on fallback routes.
- [ ] Grouping handles multi-alert arrays cleanly without assuming 1-to-1 HTTP POSTs.
- [ ] `group_wait`, `group_interval`, `repeat_interval`, and `for` accounted for in CI timeouts.
- [ ] Silences and inhibitions verified and cleaned up cleanly after tests.
- [ ] Test webhook actually receives POST payloads with contract fields and status.
- [ ] HTTP 500 receiver retry logs and resolved notices verified where required.
- [ ] `send_resolved` configured and verified when in contract.
- [ ] Direct Alertmanager APIv2 POSTs clearly scoped as `route-only PASS`.
- [ ] Full E2E path proven from app traffic through firing webhooks.

### Automation, Resilience, and Security

- [ ] Every gate defines explicit timeouts/deadlines, polling strategies, and expected failures.
- [ ] Test fixtures and synthetic load remain isolated from production.
- [ ] Cleanup and rollback execute in `finally` blocks even on failed runs.
- [ ] Artifacts include exact versions, UTC timestamps, and redacted secrets/PII.
- [ ] Independent watchdog monitors stack health instead of trusting self-monitoring alone.
- [ ] CI reports distinguish real `FAIL`, flaky timing, and `INCONCLUSIVE` environment blocks.
- [ ] Runbook traces app → discovery → TSDB → query → Grafana → Rules → Alertmanager cleanly.
- [ ] Fault injections test target down vs. monitor removed separately.
- [ ] Negative tests cover wrong datasources, bad labels, invalid rules, and HTTP 500 webhooks.
- [ ] HA dedup and remote-storage freshness/partial responses tested where applicable.
- [ ] Tracked series cardinality, scrape durations, rule latencies, and query cost.
- [ ] Zero public admin/lifecycle endpoints opened for CI convenience.
- [ ] Zero credentials leaked in dashboard URLs, labels, logs, or artifacts.
- [ ] Acceptance report logs `PASS`/`FAIL`/`INCONCLUSIVE` with evidence, owner, and commit.
- [ ] Production rollouts define canary scope, SLO gates, and rollback plans upfront.

**Conclusion:** Prometheus integration testing does not end when an exporter returns 200, `up=1`, or one PromQL snippet evaluates. You must prove a **controlled application signal** scrapes and ingests accurately, queries cleanly with intended labels and freshness, renders accurately in Grafana, drives rules smoothly through `for`, routes properly in Alertmanager, and lands reliably at the test webhook. Testing individual layers isolates bugs quickly; **full E2E** exposes broken contracts at layer boundaries. Results earn trust only alongside hard evidence, realistic deadlines, data correctness, and repeatable cleanup/rollback.

## 19. References

- [Prometheus — HTTP API: Query, Query Range, Targets, Rules, Alerts, Status Config](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Unit testing for rules: `promtool test rules`, `input_series`, `alert_rule_test`](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules: `record`, evaluation, and output series](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules: `for`, `keep_firing_for`, Pending/Firing, and `ALERTS`](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — PromQL basics: selectors, staleness, range vectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: `rate`, `increase`, `absent`, `histogram_quantile`](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators: vector matching, `bool`, comparisons, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Configuration: scrape, external labels, relabeling, Alertmanager endpoints](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — `promtool` CLI: `check config`, `check rules`, and `test rules`](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus Operator — Troubleshooting selectors / generated Secret / Targets](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Prometheus Operator — API Reference: Prometheus/ServiceMonitor/PodMonitor/PrometheusRule](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Design: reconciliation and rule loading](https://prometheus-operator.dev/docs/getting-started/design/)
- [Alertmanager — Overview, grouping, silences, and inhibition](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Alertmanager — Configuration: routes, `group_wait`, `group_interval`, webhook](https://prometheus.io/docs/alerting/latest/configuration/)
- [Alertmanager — Alerts API v2: `POST /api/v2/alerts` and payloads](https://prometheus.io/docs/alerting/latest/alerts_api/)
- [Alertmanager — Management API, readiness, and reload](https://prometheus.io/docs/alerting/latest/management_api/)
- [Grafana — Provision dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Grafana — Data source HTTP API: UID, health, and query](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/data_source/)
- [Grafana — Dashboard HTTP API: v1/v2 and versioned schemas](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/)
- [Grafana — Dashboard controls and variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/)
- [Grafana — TestData data source for simulated series and dashboard prototyping](https://grafana.com/docs/grafana/latest/datasources/testdata/)
- [Spring Boot — Observability and metrics reference](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Prometheus endpoint and Actuator exposure](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Micrometer — Concepts and meter types](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Kubernetes — Services and EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
