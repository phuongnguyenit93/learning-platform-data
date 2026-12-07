# PrometheusRule for Managing Recording or Alerting Rules

## 1. Problem: YAML Applied, Why Does Prometheus Have No Rules?

A platform team operates Prometheus on Kubernetes and needs two things: pre-computing HTTP request rates so dashboards do not repeatedly run heavy PromQL, and alerting when HTTP error ratios cross a threshold. On VMs, they used to write:

~~~yaml
groups:
  - name: checkout.rules
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
~~~

and point `rule_files` to that YAML file. However, their new cluster uses **Prometheus Operator** and a preconfigured Helm chart; hand-editing files inside the Pod does not persist because the next reconciliation/deploy overwrites them. They create a Kubernetes `PrometheusRule` resource instead—`kubectl apply` succeeds—yet opening `/rules` shows **zero rules**.

The issue may have nothing to do with the PromQL expression. A `PrometheusRule` resource passes through **multiple selection and synchronization layers**:

1. Does the Kubernetes API server recognize the `PrometheusRule` CRD?
2. Is the object in the **right namespace**?
3. Does `Prometheus.spec.ruleNamespaceSelector` select that namespace?
4. Does `Prometheus.spec.ruleSelector` match the object's **`metadata.labels`**?
5. Does Operator reconcile and generate/mount rule files?
6. Does Prometheus load, evaluate the group/rules, and expose them on `/rules`?
7. Does the expression have **input data**, and does the alert condition reach `pending/firing`?

A successful `kubectl apply` only proves the API server accepted the resource; it **does not** prove Prometheus selected or evaluated the rule.

This lesson belongs to the **Kubernetes** chapter of module `OBSERVABILITY_METRICS_PROMETHEUS`. The module covers operating Prometheus from time-series collection/scraping/discovery/relabeling, label design, and PromQL to recording/alerting rules, local TSDB, Grafana, and cardinality/performance tuning. This lesson focuses on managing **recording rules** and **alerting rules** via declarative Kubernetes resources tied into the full pipeline above.

**Expected outcomes:**

- Distinguish the `PrometheusRule` CRD from native rule YAML files, `Prometheus` CR, `ServiceMonitor`/`PodMonitor`, and `AlertmanagerConfig`.
- Write a valid `monitoring.coreos.com/v1, kind: PrometheusRule` object containing both `record` and `alert` rules.
- Understand `spec.groups[]`, `interval`, `rules[]`, `expr`, `for`, `labels`, and `annotations`.
- Verify `ruleSelector` + `ruleNamespaceSelector` accurately, including the difference between `null` and `{}`.
- Manage GitOps/Helm lifecycles, validation, reconciliation, rule reloading, alert states, and routing.
- Distinguish **unselected rule**, **loaded rule with no data**, **pending alert**, and **firing alert without notification**.
- Author recording rules with bounded cardinality and alerting rules avoiding false positives from missing telemetry.
- Run safe labs on a cluster with Prometheus Operator without altering production systems.

## 2. What Is `PrometheusRule` and Where Does It Fit in the Architecture?

### 2.1. A Custom Resource Managed by Prometheus Operator

`PrometheusRule` is a **Kubernetes Custom Resource** (CR) defined by CRD `prometheusrules.monitoring.coreos.com`. An object contains **rule groups** and **recording/alerting rules** to be evaluated by Prometheus or ThanosRuler, depending on selectors and rule engine type.

~~~text
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-observability
  namespace: monitoring
spec:
  groups: [...]
~~~

Top-level Kubernetes fields are `apiVersion`, `kind`, `metadata`, `spec`. This is **not** a native Prometheus rules YAML file read directly from `rule_files`. Operator translates selected rule resources into rule files for managed Prometheus instances.

### 2.2. Control Flow and Data Flow

~~~mermaid
flowchart TB
    DEV["GitOps / Helm / kubectl"] --> API["Kubernetes API"]
    API --> PR["PrometheusRule objects"]
    API --> PCR["Prometheus CR"]
    PR --> OP["Prometheus Operator"]
    PCR --> OP
    OP --> SEL["ruleSelector + ruleNamespaceSelector"]
    SEL --> CFG["Generated rule files / volumes"]
    CFG --> RELOAD["Prometheus reload / rule manager"]
    EXPORT["Application /metrics"] --> S["Prometheus scrape + local TSDB"]
    S --> RELOAD
    RELOAD --> REC["Recording result → TSDB"]
    RELOAD --> AL["Alert state: inactive / pending / firing"]
    AL --> AM["Alertmanager notification routing"]
    REC --> Q["PromQL / Grafana"]
~~~

**Two distinct paths:**

- **Control plane:** GitOps → API server → Operator selectors/reconcile → rule files → rule manager.
- **Data plane:** exporter/ServiceMonitor → scrape → TSDB → rule evaluation → new samples or alerts.

A loaded rule **does not create** input metrics on its own. If an expression references `http_requests_total` while the system is not scraping that metric, a recording rule emits **no output series**, and the corresponding alert will not fire.

### 2.3. Comparing Common Resources

| Resource | Purpose | Creates Rules? |
|---|---|---|
| `Prometheus` CR | Declares Prometheus instances, selectors, storage, replicas, rule configuration | Does not embed `groups[]` directly like `PrometheusRule` |
| `PrometheusRule` CR | Defines recording/alerting rule groups | **Yes**, when selected by selectors and loaded by rule engine |
| `ServiceMonitor` CR | Selects Services/ports/paths to scrape | **No**; supplies scrape config |
| `PodMonitor` CR | Selects Pods to scrape | **No**; supplies scrape config |
| `ScrapeConfig` CR | Declares flexible scrape configurations (version-dependent) | No |
| `AlertmanagerConfig` CR | Routing/receivers/inhibition per Operator/version capabilities | **No** PromQL expressions defined |
| `Alertmanager` CR | Deploys Alertmanager | Defines no PromQL conditions |
| `ThanosRuler` CR | Configures a rule engine in Thanos architecture | Can select `PrometheusRule` via its own selectors |
| ConfigMap with self-managed rule files | Raw YAML files mounted/used if Prometheus sets `rule_files` properly | Possible, but not the CRD mechanism taught here |

**`PrometheusRule` does not replace `ServiceMonitor`.** One defines **how to compute/alert**; the other defines **how to collect samples**. Both must coexist in most use cases.

### 2.4. Declarative Management, Not Manual Pod Edits

On an Operator-managed cluster, never manually edit:

~~~text
/etc/prometheus/rules/*.yaml
/etc/prometheus/prometheus.yml
~~~

inside the Pod and treat it as deployed. Operator regenerates files/configs and rolls out workloads. The sustainable workflow is managing **Kubernetes resources** in Git/Helm/kustomize, verifying selectors, and observing Operator reconciliation and Prometheus loading.

## 3. `PrometheusRule` Structure and Meaning of Each Field

### 3.1. Complete Example: Recording and Alerting in One CR

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: monitoring
  labels:
    release: obs-stack
    team: payments
spec:
  groups:
    - name: checkout.recording
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                job="checkout-api",
                namespace="checkout"
              }[5m])
            )

    - name: checkout.alerting
      interval: 30s
      rules:
        - alert: CheckoutHighErrorRatio
          expr: |
            (
              sum by (namespace, service) (
                rate(http_requests_total{
                  job="checkout-api",
                  namespace="checkout",
                  status=~"5.."
                }[5m])
              )
              /
              sum by (namespace, service) (
                rate(http_requests_total{
                  job="checkout-api",
                  namespace="checkout"
                }[5m])
              )
            ) > 0.05
          for: 10m
          labels:
            severity: warning
            team: payments
          annotations:
            summary: "Checkout error ratio exceeds 5%"
            description: "Namespace {{ $labels.namespace }}, service {{ $labels.service }}; current error ratio {{ $value | humanizePercentage }}"
~~~

**Applicability constraints:** this is a **business pattern sample**, not a config to paste blindly into a cluster without compatible metrics/labels. It assumes `http_requests_total` is a Counter, carries `status` with HTTP codes like `500`, uses `namespace`/`service`/`job` per instrumentation design, and does not double-count HA replicas. If `service` is absent, `by(namespace,service)` behaves differently; if denominator=0 or series are empty, you need explicit no-traffic/missing-data handling.

`namespace=checkout` and `release=obs-stack` are illustrative; substitute the real selectors and label contracts of your cluster's Prometheus. Never deploy a 5% error rule to production without traffic-volume thresholds, clear SLO/cadence alignment, and service-owner review.

### 3.2. Distinguishing Kubernetes Metadata from Metric/Alert Labels

| Location | Role | Example |
|---|---|---|
| `metadata.name` | Kubernetes object name | `checkout-rules` |
| `metadata.namespace` | Namespace containing the object | `monitoring` |
| `metadata.labels.release` | Label **used by Prometheus Operator to select the resource** | `obs-stack` |
| `spec.groups[].name` | Group name inside the rule engine | `checkout.recording` |
| `spec.groups[].rules[].record` | Name of the **generated metric** | `service:http_requests:rate5m` |
| `spec.groups[].rules[].alert` | Alert rule name / `alertname` | `CheckoutHighErrorRatio` |
| `spec.groups[].rules[].labels` | Labels added/overridden on **rule/alert output** | `severity`, `team` |
| `spec.groups[].rules[].annotations` | Descriptive text/links for the alert | `summary`, `description` |

`metadata.labels.release` **does not automatically appear** on every time series generated by a recording rule. Conversely, alert `labels.severity` **is not** used to select the `PrometheusRule` object. They occupy two separate label spaces.

### 3.3. Rule Groups and Evaluation Interval

~~~yaml
spec:
  groups:
    - name: checkout.recording
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: sum(rate(http_requests_total[5m]))
~~~

- `groups` lists the rule groups.
- `name` identifies the group within a Prometheus rule configuration.
- `interval` controls how often the group evaluates; if omitted, the rule engine falls back to Prometheus's `evaluation_interval`.
- `rules` contains recording/alerting rules in the group; rules within the same group evaluate **sequentially in order**. Never rely on execution order across **different groups** when dependencies exist.

If recording rule B depends on output from recording rule A, place both in the same group with A before B **when cadences are compatible**, or separate dependencies with explicit monitoring/lookback windows. Avoid deep dependency chains where one slow/empty rule cascades failures.

### 3.4. `record` and `alert` Are Mutually Exclusive

~~~yaml
# Recording rule:
- record: service:http_requests:rate5m
  expr: sum(rate(http_requests_total[5m]))

# Alerting rule:
- alert: CheckoutTargetDown
  expr: up{job="checkout-api"} == 0
  for: 5m
~~~

Each rule has **either** `record` or `alert`, never both. `expr` is the PromQL expression to evaluate; when it returns an empty vector, **no** alert instance fires, and a recording rule produces no series for that evaluation cycle.

### 3.5. `for`, `keep_firing_for`, and States

For an alert:

~~~yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout-api"} == 0
  for: 5m
  labels:
    severity: critical
~~~

Once the expression returns a matching vector element:

~~~text
INACTIVE ── condition present ───> PENDING
PENDING  ── held for=5m ─────────> FIRING
PENDING  ── condition disappears ─> INACTIVE
FIRING   ── condition disappears ─> INACTIVE (or held for keep_firing_for if configured)
~~~

`for` is how long the condition must hold across evaluations; it **does not** guarantee an email arrives exactly five minutes after the exporter stops. Scrape interval, evaluation interval, Alertmanager grouping/routing, and network latency also contribute.

`keep_firing_for` is a Prometheus/Operator-version-dependent option that keeps an alert firing for an extra window after the condition clears to reduce flapping. Never add newer fields into manifests targeting older Prometheus versions without verifying support.

### 3.6. `annotations` and Templates

~~~yaml
annotations:
  summary: "Checkout unstable"
  description: "Service {{ $labels.service }}: {{ $value | humanizePercentage }}"
  runbook_url: "https://runbooks.internal.example/checkout-errors"
~~~

Annotations deliver **context and runbooks** to on-call responders. `$labels` comes from **the expression's post-aggregation output**, not automatically all raw source labels; e.g., `sum by(service)` drops `pod`, so `{{ $labels.pod }}` will be empty. `$value` is the evaluated expression value; for ratio comparisons in 0..1, `humanizePercentage` formats a readable percentage.

Never embed tokens/secrets or raw PII in annotations; Alertmanager forwards them to email, chat, and paging systems.

## 4. Prerequisites in Kubernetes

### 4.1. CRD Installed and Controller Watching

**Read-only** checks before starting the lab:

~~~bash
kubectl version --client
kubectl get crd prometheusrules.monitoring.coreos.com
kubectl api-resources --api-group=monitoring.coreos.com
kubectl get prometheus -A
kubectl get prometheusrules -A
~~~

Expected:

- CRD `prometheusrules.monitoring.coreos.com` exists with a supported group/version.
- Prometheus Operator and at least one `Prometheus` CR exist if an engine is needed to evaluate rules.
- RBAC permits reading namespaces/rules in scope, and Operator is installed/watching the target namespaces.

**Missing CRD:** `PrometheusRule` is unrecognized YAML; install the CRD and Operator via platform-approved workflows. **CRD present without Prometheus Operator:** Kubernetes stores the CR, yet no controller converts it into Prometheus rule files.

### 4.2. Distinguishing `kube-prometheus-stack` from Standalone Operator

Clusters installed via Helm `kube-prometheus-stack` usually bundle Prometheus Operator/CRDs, a Prometheus CR, preset PrometheusRules, ServiceMonitors, and Grafana/Alertmanager (depending on values). However:

- Helm release names vary by installation.
- `release: ...` is a common label convention, **not a mandatory requirement of every Prometheus Operator setup**.
- Charts configure `prometheus.prometheusSpec.ruleSelector`/`ruleNamespaceSelector` via values with differing defaults/template logic.
- Prometheus CRs and CRDs still obey selectors/namespace rules **after Helm rendering**.

Never assume the release name is `prometheus` or `kube-prometheus-stack`. Inspect the live CR in the cluster; if you lack Helm release read rights, read the Prometheus CR and existing PrometheusRule labels via `kubectl`.

### 4.3. Least-Privilege Permissions

To manage PrometheusRules in a single namespace, the deployment account needs scoped permissions per policy:

~~~text
apiGroup: monitoring.coreos.com
resource: prometheusrules
verbs: get, list, watch, create, update, patch, delete (only as needed)
scope: approved namespace
~~~

Never grant `cluster-admin` just to manage rules. Rule viewers need read-only access; GitOps pipelines need write access in app namespaces; Operator uses its own RBAC to watch namespaces, update generated configs, and manage Prometheus workloads.

**RBAC for CR authors does not grant RBAC to Operator.** If Operator cannot watch a namespace or resource, CRs exist without reconciling; the platform owner must verify controller deployment/permissions.

### 4.4. Do Not Use Production Prometheus as a Lab Sandbox

This lab can **read** an existing Prometheus CR, yet setting `ruleSelector: {}` in production can pull in **every PrometheusRule across selected namespaces**, including experimental, broken, or expensive rules.

Run exercises in a **dedicated training cluster/Prometheus**, or a platform-approved sandbox namespace/label set already selected by a test Prometheus. When no sandbox exists, perform static manifest validation only—never trigger intentional firing alerts on production systems.

## 5. Two Selectors Determine Whether Prometheus Picks Up a Rule

### 5.1. `ruleSelector` Selects `PrometheusRule` Objects by Metadata Labels

On the `Prometheus` CR:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability-lab
  namespace: monitoring
spec:
  ruleSelector:
    matchLabels:
      release: obs-stack
~~~

This selects `PrometheusRule` objects with:

~~~yaml
metadata:
  labels:
    release: obs-stack
~~~

within **namespaces selected by `ruleNamespaceSelector`**. A rule object carrying:

~~~yaml
metadata:
  labels:
    team: payments
~~~

but missing `release: obs-stack` **is not selected**, even in the same namespace with flawless PromQL.

### 5.2. `ruleNamespaceSelector` Selects Which Namespaces Are Searched

~~~yaml
spec:
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: "enabled"
~~~

Only namespaces carrying **Kubernetes Namespace metadata label** `monitoring-rules=enabled` are searched for PrometheusRule objects. It **does not** match labels on the PrometheusRule object itself.

Matching namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-observability
  labels:
    monitoring-rules: "enabled"
~~~

Once a namespace matches, Operator applies `ruleSelector` to **`PrometheusRule.metadata.labels`**. Both conditions combine with **AND**, not "namespace matches OR object labels match."

### 5.3. `null` Differs from `{}` — An Important Trap

Per official Prometheus Operator API reference:

| Selector on Prometheus CR | `null`/Omitted | `{}` (Empty Label Selector) | `matchLabels` |
|---|---|---|---|
| `ruleSelector` | **Selects zero PrometheusRule objects** | Selects **all** PrometheusRule objects in selected namespaces | Selects objects matching labels |
| `ruleNamespaceSelector` | Searches only in **the Prometheus CR's own namespace** | Searches in **all namespaces observable by Operator** | Only namespaces matching labels |

Notably, the two `null` behaviors **do not mean the same thing**. Never assume omitting `ruleSelector` means "select all rules"; and never set `ruleNamespaceSelector: {}` in production just to fix "No rules."

**Helm caveat:** chart templates can render values into objects differently than expected. Inspect the **created Prometheus CR**, not just pre-render values files.

### 5.4. Selector Examples and Outcomes

Suppose:

~~~yaml
# Prometheus CR in namespace monitoring
spec:
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: "enabled"
  ruleSelector:
    matchLabels:
      release: obs-stack
~~~

Cases:

| PrometheusRule Namespace | Namespace Has `monitoring-rules=enabled`? | PrometheusRule Has `release=obs-stack`? | Selected? |
|---|---|---|---|
| `checkout` | Yes | Yes | **Yes** |
| `payments` | Yes | No | **No** |
| `tools` | No | Yes | **No** |
| `monitoring` | No | Yes | **No** when namespace selector requires `enabled` |

Prometheus's own namespace **is not automatically exempt** when `ruleNamespaceSelector` uses `matchLabels` and that namespace lacks the label.

### 5.5. Distinguishing from ServiceMonitor Selectors

`serviceMonitorSelector` and `serviceMonitorNamespaceSelector` determine **scrape sources**. `ruleSelector` and `ruleNamespaceSelector` determine **evaluated rule objects**. They are independent.

You can see:

- ServiceMonitor selected, target `up=1`, yet PrometheusRule unselected → no rule on `/rules`.
- PrometheusRule selected and visible on `/rules`, yet ServiceMonitor unselected → rule outputs empty vectors due to missing input metrics.
- Both selected, yet alert stays non-firing due to `for` or expression logic.

Debug the exact layer instead of scrambling every selector.

## 6. From Kubernetes Resource to Loaded Rule: Reconciliation Lifecycle

### 6.1. State Chain to Verify

~~~mermaid
flowchart TD
    A["kubectl apply / GitOps sync"] --> B{"API server accepts PrometheusRule?"}
    B -->|No| C["CRD/RBAC/schema/admission error"]
    B -->|Yes| D{"Namespace selector picks namespace?"}
    D -->|No| E["Check ruleNamespaceSelector"]
    D -->|Yes| F{"Object label selector matches?"}
    F -->|No| G["Check ruleSelector vs metadata.labels"]
    F -->|Yes| H{"Operator reconciles/validates cleanly?"}
    H -->|No| I["Events / operator logs / generated config"]
    H -->|Yes| J{"Prometheus reloads and /rules shows rule?"}
    J -->|No| K["Rule volume / config-reloader / Prometheus logs"]
    J -->|Yes| L{"PromQL has data and alert condition holds?"}
    L -->|No| M["Input metrics / query / for / freshness"]
    L -->|Yes| N["Recording series / firing alert"]
    N --> O{"Alertmanager receives and routes?"}
    O -->|No| P["Alertmanager config / silence / labels / network"]
    O -->|Yes| Q["Notification per routing policy"]
~~~

When someone reports "PrometheusRule isn't working," ask **which step it stopped at**. Never lump everything into "Operator bug" or "wrong PromQL."

### 6.2. Kubernetes Object Exists

~~~bash
kubectl -n monitoring get prometheusrule checkout-rules -o yaml
kubectl -n monitoring describe prometheusrule checkout-rules
kubectl -n monitoring get events --field-selector \
  involvedObject.name=checkout-rules
~~~

If `NotFound`, check namespace/context and sync pipeline. If present, inspect `metadata.labels` and `spec.groups` post-Helm templating; Git values may differ from the live object.

Kubernetes Events emitted by Operator/admission can explain rejected configs. Events have limited retention and not every rejection leaves a persistent Event; check Operator logs and status too.

### 6.3. Inspect the Live Prometheus CR

~~~bash
kubectl -n monitoring get prometheus
# Replace PROM_NAME with actual name.
kubectl -n monitoring get prometheus PROM_NAME -o yaml
~~~

Look for:

~~~yaml
spec:
  ruleSelector:
    matchLabels:
      release: obs-stack
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: enabled
~~~

Compare against `PrometheusRule.metadata.labels` and `Namespace.metadata.labels`. Do not misread `spec.serviceMonitorSelector` as proving rules are selected.

### 6.4. Operator Can Select a Rule and Still Reject It for Semantic Errors

CRD schemas validate structure without catching every PromQL or rule-group semantic flaw. Prometheus Operator offers an optional admission webhook that validates `PrometheusRule` on CREATE/UPDATE; if the webhook is not installed or healthy, `kubectl apply --dry-run=server` alone **cannot** guarantee valid PromQL.

Example:

~~~yaml
expr: sum(rate(http_requests_total[5m])
~~~

missing `)`. The webhook or Operator can reject it, or Prometheus reports a parse error on reload if invalid syntax slips through. Best practice: **validate in CI with `promtool`**, enforce admission validation where available, and run post-deploy reconcile/load checks.

### 6.5. Rule Files Managed by Operator

Operator turns selected `PrometheusRule` objects into files mounted into Prometheus, typically via generated ConfigMaps/volumes in modern versions. A config reloader or equivalent mechanism triggers Prometheus to reload rule files on changes. **Do not equate "ConfigMap exists" with "rule manager loaded it cleanly."**

Check Prometheus web UI:

~~~text
/rules   → loaded groups, recording rules, alerting rules
/alerts  → alert states
/status  → runtime version and status
~~~

Or HTTP API:

~~~text
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/query?query=...
~~~

Do not rely on Operator's internal ConfigMap/Secret names as a stable GitOps interface; naming, layout, and mounts vary by Operator/chart version.

### 6.6. Reloading Does Not Mean PromQL Has Data

Once `/rules` displays a rule:

~~~yaml
- record: service:checkout_requests:rate5m
  expr: sum(rate(checkout_requests_total[5m]))
~~~

it can load cleanly yet produce zero recorded samples because:

- Input `checkout_requests_total` does not exist or uses another metric name.
- Rate window `[5m]` lacks two samples after a fresh exporter start.
- Input was dropped by `metric_relabel_configs` prior to ingestion.
- Vector matching yields an empty result.
- Query hits a runtime/semantic error (e.g., mixed sample types) or rule evaluation fails.

Treat **config loading** and **data evaluation** as two independent checks.

## 7. Recording Rules via PrometheusRule

### 7.1. Why Are Recording Rules Useful?

A recording rule evaluates PromQL periodically and writes results as **new time series** into local TSDB:

~~~text
Input counters → rate() → sum by(service) → writes service:http_requests:rate5m
~~~

Grafana and downstream alerts can query the precomputed metric instead of repeating expensive queries across raw series. In exchange, recorded outputs incur **their own cardinality, storage cost, evaluation interval, freshness lag, and schema dependency on input metrics**.

### 7.2. Example Computing Request Rate per Service

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-recording
  namespace: monitoring
  labels:
    release: obs-stack
    app.kubernetes.io/part-of: checkout-observability
spec:
  groups:
    - name: checkout.recording
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                job="checkout-api",
                namespace="checkout"
              }[5m])
            )
~~~

Reading:

1. `rate()` applies per **Counter series** to handle resets properly.
2. `sum by(namespace,service)` aggregates after converting to rates.
3. Output metric name is `service:http_requests:rate5m`, measured in **requests/second**.
4. Output labels retain `by(...)` grouping labels plus any labels explicitly set/overridden on the rule.
5. Evaluation interval is 30s—not "scraped every 30s"; raw metrics keep their own scrape cadence.

### 7.3. Why `rate` Before `sum`?

**Right:**

~~~promql
sum by (namespace, service) (
  rate(http_requests_total[5m])
)
~~~

**Do not replace with:**

~~~promql
rate(
  sum by (namespace, service) (
    http_requests_total
  )[5m]
)
~~~

The second form is invalid syntax without a subquery, and even as a subquery, summing Counters before `rate()` masks individual process resets and corrupts results. Fundamental rule for Counters: **apply `rate` per series first, aggregate second**.

### 7.4. Naming Convention and Units

Common convention:

~~~text
service:http_requests:rate5m
job:http_request_errors:rate5m
namespace:pod_cpu_usage:rate5m
~~~

Names should express **aggregation level, source metric, and operation**. Colons `:` are valid in traditional Prometheus metric names; follow your version's naming rules and conventions. Never reuse a raw Counter name for a recorded Gauge rate, as their semantics differ.

`rate(metric[5m])` is in **per-second units**, even when the group evaluates every 30 seconds. Never call the output "requests in 5 minutes."

### 7.5. Recording Rules Can Drop Labels Needed by Alerts

If you record:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

you drop `namespace`, `service`, and `status`. Later trying to compute 5xx errors from this recorded metric **cannot** recover `status="500"` after aggregation removed it.

For a 5xx SLO, record **both inputs over the same population**:

~~~yaml
spec:
  groups:
    - name: checkout.sli.inputs
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{job="checkout-api"}[5m])
            )
        - record: service:http_5xx:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                job="checkout-api",status=~"5.."
              }[5m])
            )
~~~

At query time with both recorded metrics:

~~~promql
service:http_5xx:rate5m
/
service:http_requests:rate5m
~~~

Both vectors need matching `namespace`/`service` labels. If zero `500` errors ever occurred and the error Counter series was never initialized, the numerator can have **no series**, making the ratio empty; to interpret "0 errors when traffic exists," use proper zero initialization or scoped fallbacks paired with independent absence checks rather than turning all missing data into 0.

### 7.6. Watch Output Cardinality

Suppose raw metrics have label cardinalities:

~~~text
namespace=10
service=100
route=200
status=5
pod=20
~~~

If all combinations exist, potential raw series reach:

\[
10\times100\times200\times5\times20=20{,}000{,}000.
\]

A recording rule keeping `by(namespace,service,route,status,pod)` preserves nearly all that cardinality under a new metric name, doubling storage/CPU. `sum by(namespace,service)` produces **at most** ~1,000 combinations under these assumptions, trading off route/status/pod detail.

Design output labels for consumer/SLO requirements instead of copying all input labels. Benchmark group evaluation duration, output series, and storage cost.

### 7.7. Rule Ordering and Dependencies

~~~yaml
groups:
  - name: checkout.dependencies
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
      - record: service:http_requests:rate5m_plus_one
        expr: service:http_requests:rate5m + 1
~~~

Within **the same group**, the second rule reads the first rule's output in evaluation order. This is purely a dependency example; `_plus_one` has no operational value and **must not be used as a production KPI**. Across groups with different intervals, execution order is not guaranteed; monitor freshness and prefer independent rules when possible.

### 7.8. Rule Limits and Version Differences

Prometheus Operator supports extra group fields depending on CRD/runtime version, such as `limit` (capping output series/active alerts), `query_offset`, or group `labels`. Several require **minimum Prometheus versions** or do not apply to ThanosRuler.

Never copy a manifest written for newer Prometheus onto an older image assuming Kubernetes API validation covers rule-engine compatibility. Check `kubectl explain prometheusrule.spec.groups`, Operator API reference, and `prometheus --version` in the Pod.

## 8. Alerting Rules via PrometheusRule

### 8.1. From PromQL Condition to Alert Instance

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-alerting
  namespace: monitoring
  labels:
    release: obs-stack
spec:
  groups:
    - name: checkout.alerting
      interval: 30s
      rules:
        - alert: CheckoutTargetDown
          expr: up{job="checkout-api",namespace="checkout"} == 0
          for: 5m
          labels:
            severity: critical
            team: payments
          annotations:
            summary: "A checkout target scrape failed"
            description: "Target {{ $labels.instance }} has UP=0"
~~~

If the expression returns:

~~~text
up{job="checkout-api",namespace="checkout",instance="api-1:8080"} 0
~~~

the alert instance carries the result vector's labels plus `severity`, `team`, and `alertname=CheckoutTargetDown`. `for: 5m` suppresses transient alerts during brief scrape blips, tuned to your SLO.

### 8.2. `up == 0` Differs from `absent_over_time(up[W])`

~~~promql
up{job="checkout-api",namespace="checkout"} == 0
~~~

fires only when **a target has a series with `up=0`**. If a ServiceMonitor is deselected or discovery yields zero targets, **no `up` series exists**, so the expression returns empty.

For critical jobs that must always have targets:

~~~promql
absent_over_time(
  up{job="checkout-api",namespace="checkout"}[10m]
)
~~~

detects **total absence of matching samples** in the window, without replacing `up==0`. As long as even one target remains, it will not alert on missing peers. Use expected inventory for partial-target drops, and verify `namespace` actually exists on `up`.

### 8.3. Alert Rule, Alertmanager, and Notification Are Three Parts

~~~text
PrometheusRule expr → Prometheus rule manager → PENDING / FIRING
                                                  ↓
                                 Prometheus alerting configuration
                                                  ↓
                                         Alertmanager
                                                  ↓
                                     Route / inhibit / silence
                                                  ↓
                                     Email / Pager / Chat ...
~~~

`PrometheusRule` defines **the alert condition and labels**, not notification receiver settings. An alert can show **FIRING** in `/alerts` with zero messages delivered because:

- Prometheus is not configured to reach Alertmanager.
- Alertmanager is unreachable or labels match no expected route.
- The alert is **silenced or inhibited**.
- Receiver/integration credentials failed.
- `group_wait`, `group_interval`, or throttling adds delay.

Never rewrite PromQL when the firing state is right and the bug sits in routing/delivery.

### 8.4. Avoiding Error-Ratio Alerts on Very Low Traffic

A ratio:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
> 0.05
~~~

fluctuates wildly when a single error hits tiny traffic. Pair with a **minimum traffic threshold**:

~~~promql
(
  sum by (namespace, service) (
    rate(http_requests_total{job="checkout-api",status=~"5.."}[5m])
  )
  /
  sum by (namespace, service) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
) > 0.05
and on (namespace,service)
sum by (namespace,service) (
  rate(http_requests_total{job="checkout-api"}[5m])
) > 1
~~~

`> 1` req/s is an **illustrative threshold** chosen per service SLO; multi-window burn-rate alerts are another option. If the numerator has no series because no 500s occurred, the ratio may be empty. Design pre-initialized Counter labels or scoped zero matching; never assume all No-data equals 0%.

### 8.5. Labels/Annotations for the Right On-Call Responder

~~~yaml
labels:
  severity: warning
  team: payments
  service: checkout
  environment: production
annotations:
  summary: "Checkout error budget at risk"
  runbook_url: "https://runbooks.internal.example/checkout"
~~~

Alertmanager routes on `team`/`severity`/`environment` when routing rules match. If `labels.service` overwrites an output `service` label carrying another meaning, alerts route wrongly. Align labels from PromQL, rule overrides, and Prometheus external labels under one contract.

### 8.6. `for` and Cadences Introduce Latency

~~~text
Scrape interval:             15s
Rule interval:               30s
Alert for:                    5m
Alertmanager group_wait:     30s
Network / scheduling jitter: variable
~~~

Target loss at 12:00 does not page on-call at exactly 12:05:00. Detection waits for the next scrape/evaluation, then `for` elapses, then Alertmanager groups/notifies. Measure **end-to-end detection and notification latency** in tests.

### 8.7. Alerts Using Recording Metrics and Dependencies

~~~yaml
groups:
  - name: checkout.sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
      - record: service:http_5xx:rate5m
        expr: sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
      - alert: CheckoutErrorRatioHigh
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m
          > 0.05
        for: 10m
~~~

Within the same group, rules evaluate sequentially. If `500` metrics never existed, the recorded numerator may have zero series and the alert will not fire. If placed in separate groups, cross-group evaluation order is not guaranteed.

## 9. Naming, Ownership, and Multi-Tenant Governance

### 9.1. One CR per Service or One CR per Cluster?

**Per service:**

~~~text
checkout-prometheus-rules
payments-prometheus-rules
inventory-prometheus-rules
~~~

Pros: teams review and roll back independently. Cons: requires selectors/RBAC/guardrails against dangerous rules.

**Per platform domain:**

~~~text
platform-kubernetes-alerts
platform-prometheus-self-monitoring
platform-slo-recordings
~~~

Pros: standardization; cons: large objects widen change blast radius. Choose based on ownership, change velocity, and review standards—nothing forces putting all rules into a single CR.

### 9.2. Keep Group Names Clear and Stable

~~~yaml
groups:
  - name: checkout.http.recording
  - name: checkout.http.alerting
~~~

Group names appear in `/rules`, logs, and self-metrics, helping trace rule durations and errors. Avoid naming every team's group `default`, and avoid renaming groups arbitrarily if external monitoring/automation keys off group names.

### 9.3. Avoid Writing Duplicate Metric Outputs

Two selected `PrometheusRule` objects generating:

~~~yaml
record: service:http_requests:rate5m
~~~

with **identical label sets** inside the same Prometheus TSDB write **conflicting duplicate series** with colliding timestamps/values. Maintain a registry of recording metric names and owners, especially across chart upgrades or duplicate releases.

When HA Prometheus replicas evaluate the same recording rule, each writes to its own local TSDB; when pushing via `remote_write` to a global backend, configure `replica`/HA dedup properly. Kubernetes permitting two CRs with identical rule names does not ensure valid metrics.

### 9.4. Namespace Enforcement Is Not Authorization

Prometheus Operator provides options like `enforcedNamespaceLabel` (CRD/version-dependent) to inject the origin namespace label into rule output metrics/alerts. However:

- Check your version and config—never assume every PrometheusRule automatically gets a `namespace` label.
- An input metric's `namespace` from scraping need not equal the PrometheusRule's namespace.
- Never treat a self-declared label as authentication/authorization.
- `ruleNamespaceSelector: {}` can pull in unintended namespaces, widening blast radius.

### 9.5. Dynamic Labels Inflate Cardinality and Cause Alert Storms

~~~yaml
labels:
  pod_uid: "some-changing-uid"
  run_id: "timestamp-per-deploy"
~~~

placed on recording outputs continually churn identities. On alerts, dynamic labels spawn distinct alert instances, breaking grouping/dedup and flooding responders. Never put request IDs, emails, or tokens in metric or alert routing labels; use logs/tracing and controlled annotations without PII/secrets.

### 9.6. ThanosRuler Differences

Prometheus Operator can select `PrometheusRule` for `ThanosRuler`, though group fields, engine semantics, and query backends differ. Newer fields may work only on recent Prometheus, while `partial_response_strategy` is specific to ThanosRuler and ignored by Prometheus. Never reuse manifests across both engines without checking version compatibility, rule selectors, HA dedup, and multi-cluster query completeness.

## 10. Validation: Three Layers Before Deployment

### 10.1. YAML and CRD Schema Validation

~~~bash
kubectl apply --dry-run=server -f checkout-rules.yml
~~~

Server dry-run validates API server/CRD/admission rules in the cluster without guaranteeing Prometheus selects/loads the rule or TSDB contains data. Without semantic webhook validation, PromQL syntax errors may still pass.

### 10.2. Prometheus Operator Admission Webhook

Operator includes an optional validating webhook for **`PrometheusRule`** on CREATE/UPDATE. When properly configured with valid TLS/certs, it rejects invalid PromQL. Existing webhook configurations do not prove the webhook service is healthy.

Watch for:

- Expired webhook certificates or mismatched CA bundles.
- API server unable to reach the webhook service.
- `failurePolicy` deciding whether requests fail or skip when the webhook is unavailable.
- CRs accepted by the API yet rejected later by Operator/Prometheus for unchecked semantics.

Never disable production webhooks just to make `apply` succeed.

### 10.3. `promtool check rules` Expects Plain Rule Files

Do **not** feed the **entire Kubernetes CRD wrapper** directly into:

~~~bash
promtool check rules checkout-rules.yml
~~~

when the file contains `apiVersion`, `kind`, `metadata`, and `spec.groups`. `promtool` expects native Prometheus rule files with `groups:` at the top level, such as:

~~~yaml
groups:
  - name: checkout.recording
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Save this as `rules.yml`, then run:

~~~bash
promtool check rules rules.yml
~~~

This checks syntax and rule expression semantics per your **`promtool` version**; it does not prove Operator selects the rule or that metrics exist. In GitOps CI, extract `spec.groups` into a plain rule file via internal tooling (this lesson does not execute that extraction directly).

### 10.4. Unit Testing with `promtool test rules`

`rules.yml`:

~~~yaml
groups:
  - name: lab.rules
    interval: 1m
    rules:
      - record: lab:heartbeat:constant
        expr: vector(1)
        labels:
          source: promrule-lab
~~~

`rules.test.yml`:

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
tests:
  - interval: 1m
    promql_expr_test:
      - expr: lab:heartbeat:constant{source="promrule-lab"}
        eval_time: 2m
        exp_samples:
          - labels: 'lab:heartbeat:constant{source="promrule-lab"}'
            value: 1
~~~

Run:

~~~bash
promtool test rules rules.test.yml
~~~

For real rules, add test cases covering Counter resets, no-data, denominator=0, vector matching, thresholds, `for`, and status labels. Pin `promtool` close to your production Prometheus version; passing unit tests do not replace verifying selectors, Prometheus runtime, or Alertmanager.

### 10.5. Post-Deploy Runtime Verification

1. `kubectl get prometheusrule` shows the object.
2. Operator Events/logs show no rejections.
3. `/api/v1/rules` lists the expected group/name/health.
4. Querying the recording metric returns expected values with live inputs.
5. Alert transitions inactive/pending/firing per scenario.
6. Alertmanager receives and routes as needed.
7. Rule evaluation duration and output cardinality meet SLOs.

**Three layers:** YAML/API/PromQL validity, Operator selection/reconciliation, and runtime data/notification behavior.

## 11. Safe Kubernetes Lab: Creating a PrometheusRule and Verifying End-to-End

### 11.1. Lab Goal and Permitted Scope

The lab answers **"Did Prometheus select, load, and evaluate this CR?"** independently of exporters or ServiceMonitors:

~~~text
Kubernetes PrometheusRule (lab)
     ├── record: lab:heartbeat:constant = 1
     ├── record: lab:heartbeat:double   = 2
     └── alert:  LabHeartbeatUnexpected = INACTIVE
                ↓
        Operator selector/reconcile
                ↓
        Prometheus /rules → PromQL query → results
~~~

**Mandatory prerequisites before practicing:**

- Access to a **test cluster** with Prometheus Operator installed and CRD `PrometheusRule` present.
- A running `Prometheus` CR whose **`ruleSelector`/`ruleNamespaceSelector` were intentionally configured by an admin** for the lab. Never alter production selectors just to run a lab.
- Permissions to create/delete `PrometheusRule` in the allowed sandbox namespace.
- Know the exact Prometheus UI/service for **the target Prometheus**, avoiding inspecting a different Prometheus.
- No production Alertmanager receives demo alerts from the sandbox Prometheus, or demo alerts remain inactive by default.
- Reasonable resources; the lab emits only **a couple of constant series**.

If the cluster lacks Operator/Prometheus CR or you lack CR creation rights in the namespace, stop after offline validation; **never install `kube-prometheus-stack` or patch production Prometheus**.

### 11.2. Illustrative Selector Scenario

For reproducible examples, assume a sandbox Prometheus:

~~~text
Prometheus CR:
  namespace = monitoring
  name      = lab-prometheus

PrometheusRule:
  namespace = monitoring-lab
  name      = prometheus-rule-lab
~~~

and the admin configured the **Prometheus CR** with:

~~~yaml
spec:
  ruleSelector:
    matchLabels:
      release: obs-lab
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: "enabled"
~~~

Namespace `monitoring-lab` has label:

~~~yaml
metadata:
  name: monitoring-lab
  labels:
    monitoring-rules: "enabled"
~~~

**This is a pre-configured assumption**, not an instruction to patch a live cluster. If your Prometheus CR uses different selectors, substitute the actual labels/namespaces in the lab manifest or request an appropriate sandbox. `release=obs-lab` is not a universal default across Helm releases.

### 11.3. Read-Only Prerequisite Checks

~~~bash
kubectl config current-context
kubectl get crd prometheusrules.monitoring.coreos.com
kubectl -n monitoring get prometheus lab-prometheus -o yaml
kubectl get namespace monitoring-lab --show-labels
kubectl -n monitoring-lab get prometheusrules
~~~

Verify:

1. `ruleSelector.matchLabels.release=obs-lab` on the **Prometheus CR**.
2. `ruleNamespaceSelector` matches namespace label `monitoring-rules=enabled`.
3. The namespace permits creating rule objects and holds no unmanaged production rules.
4. Prometheus Operator watches that namespace per deployment/RBAC design.

If any prerequisite fails, **do not apply** and assume Operator will somehow pick up the rule.

### 11.4. `prometheus-rule-lab.yml`

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: prometheus-rule-lab
  namespace: monitoring-lab
  labels:
    release: obs-lab
    app.kubernetes.io/part-of: prometheus-rule-training
spec:
  groups:
    - name: lab.kubernetes007.recording
      interval: 30s
      rules:
        - record: lab:heartbeat:constant
          expr: vector(1)
          labels:
            lab: kubernetes-007

        - record: lab:heartbeat:double
          expr: |
            lab:heartbeat:constant{lab="kubernetes-007"} * 2
          labels:
            lab: kubernetes-007

    - name: lab.kubernetes007.alerting
      interval: 30s
      rules:
        - alert: LabHeartbeatUnexpected
          expr: vector(0) == 1
          for: 1m
          labels:
            severity: info
            lab_only: "true"
          annotations:
            summary: "Lab-only, normally never firing"
            description: "Verifies rule loading on sandbox Prometheus"
~~~

**Why is this lab safer than an always-firing alert?**

- `vector(1)` emits **one** sample with value 1 without needing an exporter.
- The second rule in the same recording group multiplies that recorded sample by 2.
- Alert `vector(0) == 1` returns an **empty vector**, producing zero pending/firing alert instances normally.
- Emits no dynamic labels, simulates no service failure, and sends no demo notifications while inactive.
- `lab_only` is merely a classification label, **not a safety lock**. If you later change the expression to always fire, this label does not stop Alertmanager from routing it.

### 11.5. Server-Side Validation

~~~bash
kubectl apply --dry-run=server -f prometheus-rule-lab.yml
~~~

If it reports:

~~~text
no matches for kind "PrometheusRule" in version "monitoring.coreos.com/v1"
~~~

your cluster/context lacks the CRD or discovery is stale. If `Forbidden`, your account lacks RBAC. If the validating webhook flags a parse error, fix the manifest expression and revalidate—**never disable the webhook**.

### 11.6. Applying in the Authorized Sandbox

~~~bash
kubectl apply -f prometheus-rule-lab.yml

kubectl -n monitoring-lab get prometheusrule prometheus-rule-lab
kubectl -n monitoring-lab describe prometheusrule prometheus-rule-lab
~~~

Expect the API server to accept the object, yet this **is only layer 1**. Never stop at `created/configured` to claim the lab passed.

### 11.7. Check Operator Events

~~~bash
kubectl -n monitoring-lab get events --field-selector \
  involvedObject.name=prometheus-rule-lab
~~~

If an Event reports a rule rejection, inspect the details. Absence of Events **is not** proof the rule loaded; Events may not be emitted or may have expired. Where authorized, inspect logs of the **identified Prometheus Operator deployment** for reconciliation errors rather than guessing a deployment name.

### 11.8. Open the Target Sandbox Prometheus

List Services:

~~~bash
kubectl -n monitoring get svc
~~~

Select the service pointing to **`lab-prometheus`** and port-forward:

~~~bash
# Replace PROMETHEUS_SERVICE with the real Service name.
kubectl -n monitoring port-forward \
  svc/PROMETHEUS_SERVICE 19090:9090
~~~

Locally:

~~~text
http://127.0.0.1:19090/rules
http://127.0.0.1:19090/alerts
http://127.0.0.1:19090/api/v1/rules
~~~

Port 19090 is illustrative; protect the port-forward session and never expose the Prometheus API publicly for convenience.

### 11.9. Step A — Locate Both Groups in `/rules`

On the sandbox, look for:

~~~text
lab.kubernetes007.recording
lab.kubernetes007.alerting
~~~

Check rule names:

~~~text
lab:heartbeat:constant
lab:heartbeat:double
LabHeartbeatUnexpected
~~~

If the Kubernetes resource exists yet **is missing from `/rules`**:

1. Check `ruleSelector` and `metadata.labels`.
2. Check `ruleNamespaceSelector` and namespace labels.
3. Check Operator watch scope, Events, and logs.
4. Check Prometheus config/rule files/reloader logs for your version.
5. Confirm you opened the right Prometheus CR, not another instance.

Do not randomly edit `expr` before the rule even appears in `/rules`.

### 11.10. Step B — Query Recording Outputs

On the sandbox Prometheus, run:

~~~promql
lab:heartbeat:constant{lab="kubernetes-007"}
~~~

Expect one series with value **1** after evaluation.

~~~promql
lab:heartbeat:double{lab="kubernetes-007"}
~~~

Expect value **2**. If the rule loaded yet queries immediately return empty, check group `interval` and evaluation timestamps; after one or more evaluation cycles, samples appear.

Via API:

~~~bash
curl --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab:heartbeat:constant{lab="kubernetes-007"}'
~~~

A successful JSON response typically has `status="success"` and a vector item with value 1. Avoid hardcoding exact response JSON since timestamps change on every query.

### 11.11. Step C — Observe the Inactive Alert

On `/rules`, `LabHeartbeatUnexpected` appears as a loaded alerting rule. Because:

~~~promql
vector(0) == 1
~~~

returns empty, it has no active alert instances. `/alerts` may show no pending/firing row for it. **Having no active alert does not mean the alert rule was unselected.** Verify via `/rules`/`/api/v1/rules`.

### 11.12. Step D — Separate "Missing Input Metric" from Selector Failures

In the sandbox:

~~~promql
lab:heartbeat:constant{lab="kubernetes-007"}

nonexistent_checkout_requests_total
~~~

The first query returns 1; the second returns empty because the metric does not exist. This **distinguishes a healthy rule engine/Operator from absent source metrics**.

For a real recording rule using `rate(http_requests_total[5m])`, query sequentially:

~~~promql
http_requests_total
count_over_time(http_requests_total[5m])
rate(http_requests_total[5m])
~~~

to isolate scrape/metric name issues, sample window sufficiency, or PromQL aggregation.

### 11.13. Step E — Change a `PrometheusRule` Label to Observe Selector Behavior

**Only on sandbox Prometheus**, if `ruleSelector` requires `release=obs-lab`, create a separate canary rule with:

~~~yaml
metadata:
  name: prometheus-rule-not-selected
  namespace: monitoring-lab
  labels:
    release: other-release
~~~

This is a **conceptual illustration**; to run it, include full `spec.groups` without colliding on recording metric names. An object failing the label selector exists in Kubernetes yet **remains absent from `lab-prometheus`'s `/rules`**. Never edit labels on shared live CRs if doing so drops real business alerts from the rule engine.

### 11.14. Step F — Test Firing Alerts Only in an Isolated Sandbox

If the sandbox is confirmed **disconnected from production Alertmanager** and notifications are blocked/isolated, you can temporarily edit the alert `expr` to:

~~~yaml
- alert: LabHeartbeatUnexpected
  expr: vector(1)
  for: 1m
  labels:
    severity: info
    lab_only: "true"
  annotations:
    summary: "Intentional lab data triggering firing alert"
~~~

Observe:

~~~text
Immediately after condition evaluation: PENDING
After condition holds for 1m:           FIRING
After reverting expression to vector(0)==1: INACTIVE
~~~

**Never switch an alert to always-firing on production Prometheus** just to test. Alert label `lab_only=true` does not block Alertmanager routing automatically; routing/silencing must be configured and verified independently.

### 11.15. Step G — Revert and Clean Up the Lab Resource

If you modified the alert in the sandbox, restore `expr: vector(0) == 1` first. When finished, delete **only the lab CR**:

~~~bash
kubectl -n monitoring-lab delete prometheusrule prometheus-rule-lab
~~~

Never delete the namespace if it contains other team resources. Deleting a PrometheusRule **does not immediately erase historical recorded samples** in Prometheus TSDB; they remain until staleness/retention expires them. Never manually delete WAL/blocks to "clean up."

### 11.16. Lab Verification Sheet

| Check | Expected |
|---|---|
| CRD present on cluster | `prometheusrules.monitoring.coreos.com` |
| Object accepted by API | `prometheus-rule-lab` visible |
| Rule namespace valid | Matches `ruleNamespaceSelector` |
| Metadata labels valid | Matches `ruleSelector` |
| Operator/reloader | No rejections or reload errors |
| `/rules` | Shows 2 groups and 3 rules |
| `lab:heartbeat:constant` | Value 1, label `lab` |
| `lab:heartbeat:double` | Value 2, label `lab` |
| Default alert | Rule loaded with no active firing instances |
| Object removed | Rules removed from config post-reconcile; historical samples follow retention |

## 12. Advanced Lab: Using Real Metrics from Kubernetes and Services

### 12.1. Why Not Start with "Imaginary" Metrics?

A PrometheusRule may look valid:

~~~yaml
- record: namespace:pod_cpu_usage:rate5m
  expr: |
    sum by (namespace,pod) (
      rate(container_cpu_usage_seconds_total{
        container!="",image!=""
      }[5m])
    )
~~~

Yet it returns results only if the cluster scrapes cAdvisor/container metrics with those exact labels, sources are not dropped, and the metric is a Counter. Managed Kubernetes setups may expose different metric names/labels or restrict Kubelet scraping via security policy.

**Right order:** verify raw metrics/labels in PromQL first, confirm ownership and units, and only then define the recording rule.

### 12.2. Connecting ServiceMonitor/PodMonitor and PrometheusRule

~~~mermaid
flowchart LR
    SVC["Kubernetes Service / Pod metrics"] --> M["ServiceMonitor / PodMonitor"]
    M --> PS["Prometheus scrape config"]
    PS --> RAW["Raw TSDB samples"]
    PR["PrometheusRule"] --> SEL["ruleSelector / namespace selector"]
    SEL --> RM["Rule manager"]
    RAW --> RM
    RM --> REC["Recorded samples"]
    RM --> FIR["Alert instances"]
~~~

ServiceMonitor/PodMonitor is selected via a **different selector** than rule selectors. A rule `up{job="checkout-api"} == 0` will not alert if the ServiceMonitor is unselected, because no `up` series exists for the exporter. Verify both discovery/scrape configs and rules.

### 12.3. HTTP Counter and Two-Threshold Verification

Suppose inputs:

~~~text
http_requests_total{
  namespace="checkout",
  service="payments-api",
  job="checkout-api",
  status="200"
} 12000

http_requests_total{
  namespace="checkout",
  service="payments-api",
  job="checkout-api",
  status="500"
} 300
~~~

These are **cumulative Counter values**, not requests/s. If over the last 5 minutes total requests rose by 1,500 and errors rose by 90:

\[
\mathrm{RPS}\approx\frac{1500}{300}=5,\quad
\mathrm{ErrorRPS}\approx\frac{90}{300}=0.3,\quad
\mathrm{ErrorRatio}=\frac{90}{1500}=6\%.
\]

Recording:

~~~yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (namespace,service) (
      rate(http_requests_total{namespace="checkout"}[5m])
    )
- record: service:http_errors:rate5m
  expr: |
    sum by (namespace,service) (
      rate(http_requests_total{
        namespace="checkout",status=~"5.."
      }[5m])
    )
~~~

Alert:

~~~yaml
- alert: CheckoutErrorRatioHigh
  expr: |
    (
      service:http_errors:rate5m
      /
      service:http_requests:rate5m
    ) > 0.05
    and on (namespace,service)
    service:http_requests:rate5m > 1
  for: 10m
  labels:
    severity: warning
    team: payments
  annotations:
    summary: "HTTP 5xx >5% under sufficient traffic"
~~~

**In this example**, the 6% ratio exceeds the 5% threshold and ~5 RPS exceeds the 1 RPS minimum. If sustained for `for=10m`, the alert can fire. Note that the expression evaluates 6% **from sample rates**, not from raw snapshot ratios like 300/12000.

### 12.4. Beware Dependencies Across Different Rule Groups

If a recording group runs on a 1m interval while an alert group runs on a 15s interval, the alert can read stale recording outputs and transition slowly. Separate groups have no guaranteed evaluation ordering. Align cadences with latency SLOs, sample availability, and stability.

### 12.5. Histograms and Latency Thresholds

With classic histograms:

~~~promql
histogram_quantile(
  0.95,
  sum by (namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Notes:

- Apply `rate` before aggregating to handle bucket Counter resets.
- Keep `le` in `sum by (...)` so `histogram_quantile` works.
- The quantile is **interpolated from bucket boundaries**, not an exact p95 of raw requests.
- SLO thresholds need aligned bucket boundaries when measuring request fractions under a target; dropping buckets for cardinality can break latency SLIs.
- Native histograms use different sample types and query functions; verify version/support.

Recording p95 per service cuts query cost yet introduces bucket-resolution error; never sum or average per-instance p95s to fake a global p95.

### 12.6. Alerts Can Lose Data Due to Changed Metric Names or Labels

If a team renames `http_requests_total` to `http_server_requests_seconds_count`, `PrometheusRule` still loads cleanly while yielding empty results; `/rules` alone will not catch it. Maintain schema tests/contracts and data-presence alerts. Never assume metric names are identical across all Spring Boot/Micrometer versions.

## 13. Helm and GitOps: Bringing Rules into Controlled Delivery

### 13.1. Do Not Guess Labels from Helm Release Names

With `kube-prometheus-stack`, some installations require a `release` label on `PrometheusRule` matching `ruleSelector`. Yet if the release is named `obs` while the rule uses `release: prometheus`, the object exists unselected.

Verify directly:

~~~bash
# Inspect the live Prometheus CR created by Helm/Operator.
kubectl -n monitoring get prometheus PROM_NAME -o yaml

# Inspect object labels across namespaces.
kubectl get prometheusrules -A --show-labels

# Inspect namespace labels.
kubectl get namespaces --show-labels
~~~

Set `PrometheusRule` `metadata.labels` only after checking the actual `ruleSelector`.

### 13.2. Illustrative Helm Values Snippet

~~~yaml
prometheus:
  prometheusSpec:
    ruleSelector:
      matchLabels:
        release: obs-stack
    ruleNamespaceSelector:
      matchLabels:
        monitoring-rules: "enabled"
~~~

In a compatible Helm release, values render into matching CR selectors. **Never assume chart key names or defaults remain unchanged across versions**; inspect `helm show values` for your chart version, render manifests, and verify the live Prometheus CR post-deploy.

Settings like `ruleSelectorNilUsesHelmValues` can alter how `nil` renders; never inspect values fragments without checking template logic.

### 13.3. GitOps Source of Truth

Example repository layout:

~~~text
observability/
  base/
    checkout-recording.yml
    checkout-alerting.yml
  overlays/
    staging/
      kustomization.yml
    production/
      kustomization.yml
  tests/
    checkout.rules.yml
    checkout.rules.test.yml
  README.md
~~~

This is a **suggested repo structure**, not files to create in this STEP_4 lesson. Workflow:

1. Each service/team manages rules per namespace/owner.
2. CI validates YAML/schemas, PromQL via `promtool`, and unit tests.
3. Review scope, labels, `for`/thresholds, and routing with the service owner.
4. GitOps deploys canary to staging.
5. Verify `/rules`, recording outputs, alert states, and notifications.
6. Roll out to production in batches with a prepared revert commit.

### 13.4. Do Not Use `kubectl edit` as a Long-Term Source of Truth

~~~bash
kubectl -n monitoring edit prometheusrule checkout-rules
~~~

can help during an authorized incident, yet if Argo CD/Flux/Helm owns the object, the next sync overwrites it. Off-Git hotfixes also bypass review, tests, and audit trails.

For emergency changes, record owner, reason, and rollback, then backport into Git/Helm immediately. **Never** edit production rules just to demonstrate a course example.

### 13.5. Changing `metadata.labels` Can Drop Rules from the Engine

If `ruleSelector` is:

~~~yaml
ruleSelector:
  matchLabels:
    release: obs-stack
~~~

and a Helm refactor changes a rule to:

~~~yaml
metadata:
  labels:
    release: obs-stack-v2
~~~

Prometheus CR **stops selecting the object** unless selectors are intentionally updated alongside it. Consequences:

- Rules vanish from `/rules` after reconciliation.
- Recording metrics stop updating; old values remain briefly until staleness/retention.
- Alerts stop evaluating—not because the problem resolved.
- Dashboards relying on recorded metrics show No data.

Reviewing Kubernetes resource labels is just as important as reviewing PromQL during chart upgrades.

### 13.6. Rollout/Rollback by Data Semantics, Not Just Object State

A PR changing a recording metric from `sum by(namespace,service)` to `sum by(service)` keeps the same metric name while **changing series identities**, breaking namespace-filtered dashboards or mixing traffic. Rolling back restores future labels without rewriting historical TSDB blocks.

Before rollout, snapshot selectors, labels, query results, and alert routing; post-rollout, monitor series counts and freshness while distinguishing old vs. new schemas. Never delete TSDB blocks to "clear old data" outside storage procedures.

## 14. HA, Sharding, and `PrometheusRule` Evaluation Scope

### 14.1. Two Prometheus Replicas Evaluating Rules Together

Prometheus Operator can run HA Prometheus with two replicas scraping identical targets and evaluating identical rules. Evaluating:

~~~yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout-api"} == 0
~~~

causes both replicas to send **two copies of the logical alert** to Alertmanager. A `replica` label from `external_labels` can make alert identities differ; configure `alert_relabel_configs`/Alertmanager HA deduplication properly to prevent duplicate notifications.

**Distinction:** Alertmanager notification dedup **does not** deduplicate HA metric series in global queries. Never use `sum without(replica)` as a metric deduplication method.

### 14.2. Sharding Means Each Prometheus Holds Only Part of Raw Data

If 200 Pods are split across 2 scrape shards:

~~~text
shard 0 scrapes: 100 pods
shard 1 scrapes: 100 pods
~~~

a recording rule:

~~~yaml
- record: namespace:http_requests:rate5m
  expr: |
    sum by (namespace) (
      rate(http_requests_total[5m])
    )
~~~

running **independently on each shard** computes only the subset **that shard sees**. When forwarding both outputs to a global backend, aggregate across logical partitions after deduplicating any HA replicas per shard—never sum all four copies.

Never label a recording metric `global` when the rule engine only observes a single shard.

### 14.3. Where Should Global Recording/Alerting Rules Run?

A cluster-wide SLI needs:

- Data **from all required shards/regions**.
- HA dedup or source selection keeping one logical copy per target.
- Numerator and denominator computed over the exact same population.
- Coverage checks when a shard or namespace loses telemetry.
- Evaluation intervals, retention, and query semantics aligned with the SLO.

A dedicated query tier or `ThanosRuler` can provide a cluster-wide view, given careful HA dedup and partial-response handling. Never run a global SLI on one Prometheus shard and present it as organization-wide.

### 14.4. Two Prometheus CRs Can Select the Same `PrometheusRule`

A `PrometheusRule` does not belong exclusively to one `Prometheus`. If Prometheus A and B both match its selectors, both engines **evaluate it independently**. This is intended for HA pairs, yet dangerous if staging and prod accidentally select the same rules namespace.

Conversely, a Prometheus CR with `ruleSelector: null` selects zero rules even if objects exist. Document clear ownership mapping:

~~~text
Prometheus CR → (ruleNamespaceSelector, ruleSelector) → selected rules
~~~

Never assume "placed in namespace `monitoring`" automatically binds a rule to a specific Prometheus.

### 14.5. Avoiding Duplicate Recording Outputs in Remote Storage

If two HA replicas compute:

~~~text
service:http_requests:rate5m{namespace="checkout",service="payments"}
~~~

and push via `remote_write` to the same backend, external labels distinguish replicas when configured (e.g., `replica=a/b`). The backend must deduplicate so global queries do not double-count. If external labels match identically, receivers hit duplicate timestamps/conflicting samples. Never drop distinguishing labels arbitrarily in write relabeling without checking backend semantics.

## 15. Operating Rule Engine Performance in Kubernetes

### 15.1. `interval` Is Not a Concurrency Budget

Suppose 200 rule groups evaluate every 15 seconds. Even if each query is moderate, total CPU and TSDB read load can degrade scrapes and compaction. Changing `interval: 1m` cuts evaluation frequency at the cost of higher detection latency. Base choices on SLOs and benchmarks rather than setting 15s everywhere "to be fast."

### 15.2. Useful Self-Metrics

~~~promql
# Execution duration for a group, per available labels.
prometheus_rule_group_last_duration_seconds

# Configured evaluation interval for the group, if exposed.
prometheus_rule_group_interval_seconds

# Missed group evaluation iterations, version-dependent.
rate(prometheus_rule_group_iterations_missed_total[5m])

# Rule evaluation errors, if metric exposed.
rate(prometheus_rule_evaluation_failures_total[5m])

# Local Head active series.
prometheus_tsdb_head_series

# Process CPU cores used.
rate(process_cpu_seconds_total[5m])
~~~

Metric names/labels can vary across Prometheus versions. Check live `/metrics` and `/rules` before building alerts on these names. Note that `prometheus_rule_group_last_duration_seconds` measures a single group's duration, not an average across all rules.

### 15.3. Illustrative Benchmark Budget

Suppose a group interval is 30s, and 99th-percentile evaluation duration is 24s at planned peak:

~~~text
Rule interval:                 30s
Evaluation duration p99:       24s
Headroom (raw, non-overlap):    6s
~~~

Remaining 6s is **thin headroom** for traffic spikes, query contention, WAL/compaction, and scheduler jitter. Never treat "duration < interval" alone as healthy; inspect **missed iterations, CPU throttling, query concurrency, and alert latency**.

### 15.4. Recording Rules Add Series

With 100 services × 10 namespaces × 5 statuses, a recording rule preserving `namespace,service,status` can generate up to 5,000 series (if all combinations exist); keeping only `namespace,service` trims combinations at the cost of losing status detail. Decide from consumer needs:

- Latency SLIs need accurate bucket boundaries or histogram semantics.
- Error ratios need numerator/denominator without raw URLs.
- Per-pod debugging belongs on near-source raw metrics rather than global recording rules.
- Dynamic labels `pod_uid,request_id,session_id` cause churn and potential data leaks.

### 15.5. Do Not Blindly Replicate Expensive Rules Across Every Prometheus

If one `PrometheusRule` is selected by many Prometheus replicas/shards, each engine spends CPU and I/O evaluating it. Place expensive global PromQL on a dedicated HA-aware query/rule tier rather than duplicating global rules down to every shard.

### 15.6. Monitoring Rule Health Right After a Prometheus Upgrade

When upgrading Operator/Prometheus:

1. Verify CRD field compatibility.
2. Render/validate manifests and rule syntax with matching `promtool` version.
3. Canary Prometheus/PrometheusRule in a safe namespace.
4. Compare `/rules`, group durations, output series, and alert labels pre/post.
5. Test rollback, especially when adopting new rule-group fields.

YAML accepted by the Kubernetes API does not guarantee an older Prometheus image supports newer PromQL functions or fields.

## 16. Security and Alert Control Boundaries

### 16.1. Who Can Create `PrometheusRule` Controls Monitoring Behavior

If a Prometheus CR selects rules across all namespaces, anyone permitted to create a `PrometheusRule` in any selected namespace can:

- Create an intentionally firing rule causing alert storms.
- Forge `severity="critical"` or `team` labels to hijack routing.
- Emit a recorded metric colliding with existing metrics/rules.
- Run expensive PromQL queries slowing rule evaluations and queries.
- Embed sensitive data in notification annotations.

Treat `create/update prometheusrules` as **privileged access to the observability pipeline**, not "harmless YAML."

### 16.2. Least-Privilege Policy per Namespace/Team

- Namespace-scoped CRD write permissions assigned to GitOps service accounts.
- Admission validation for PromQL plus internal policies enforcing annotations, labels, naming, limits, and allowed team/severity values.
- Scope `ruleNamespaceSelector` and `ruleSelector` to trusted boundaries.
- Git reviews (with signed commits if required), audit logs, and Kubernetes Events.
- Test alerts in isolation before permitting production Alertmanager routing.
- Monitor rule cardinality/resource consumption to catch misconfigurations.

### 16.3. Never Use Output Labels as Authentication

A rule setting:

~~~yaml
labels:
  tenant: payments
  team: security
~~~

does not prove the rule author belongs to `tenant/payments` or is authorized to page `team/security`. Enforce authorization via RBAC, admission policies, Git approvals, and Alertmanager/query backends; unvalidated labels are merely **self-asserted metadata**.

### 16.4. Never Put PII/Secrets in Alert Templates

~~~yaml
annotations:
  summary: "Request failed"
  description: "Never put tokens, emails, or raw URLs here"
~~~

Annotations travel into emails, incident systems, and notification archives. Include **runbook URL, service ID, cluster, and severity** for actionability; rely on access-controlled logs/traces for request-level debugging.

### 16.5. Risks of `ruleSelector: {}` and Cross-Namespace Selection

In multi-tenant clusters, selecting **all rules** from **all namespaces** can:

- Load duplicate alert rules with colliding `alertname` and labels.
- Let unapproved teams degrade performance of shared Prometheus.
- Mix staging and production rule metrics/annotations.
- Generate recorded metrics over uncontrolled target populations.

Define clear namespace-label, ownership, and selector policies; if platform design demands all-namespaces selection, pair with admission policies, RBAC, quotas, and rejected-resource monitoring.

## 17. Troubleshooting: Symptoms, Fault Layers, and Checks

### 17.1. Quick Diagnostic Matrix

| Symptom | Primary Suspect | First Safe Check |
|---|---|---|
| `no matches for kind "PrometheusRule"` | CRD missing / wrong context | `kubectl get crd prometheusrules.monitoring.coreos.com` |
| `kubectl apply` returns Forbidden | Deployer lacks RBAC | `kubectl auth can-i create prometheusrules -n ...` |
| Apply rejected by webhook | Invalid PromQL/CR or admission error | Error message, offline validation, webhook health |
| `kubectl get prometheusrule` shows CR, absent from `/rules` | `ruleSelector` misses `metadata.labels` | Prometheus CR vs. object labels |
| CR in same namespace yet unselected | `ruleSelector: null` or label mismatch | Check `null` vs. `{}` |
| CR in another namespace unselected | `ruleNamespaceSelector` null/wrong namespace labels | Prometheus namespace, `Namespace.labels` |
| Rule in Git, missing from cluster | GitOps sync / Helm template / namespace | Live object, GitOps health, rendered YAML |
| Right namespace & labels, still missing from `/rules` | Operator watch/reconcile/reloader | Operator Events/logs, runtime config |
| `/rules` lists group with health Error | PromQL/runtime evaluation failure | Group health/error, Prometheus logs |
| Rule healthy, recording query empty | Missing input metric or empty vector | Raw metric, rate window, labels |
| Recording metric present, wrong value | Counter reset/aggregation/cardinality | `rate` before `sum`, group-by, duplicate inputs |
| Alert rule exists, missing from `/alerts` | Expression false / empty vector | Run `expr` directly; do not confuse loaded with active |
| Alert stays PENDING long | `for` not held continuously, flapping | Eval timestamps, raw `expr`, `for`/cadence |
| Alert FIRING, no page sent | Alertmanager route/network/silence/inhibit | Prometheus alerting target, Alertmanager UI |
| Duplicate notifications in HA | Differing replica labels | Alert labels, Alertmanager grouping, alert relabel |
| SLI shifts after Kubernetes rollout | Changed input labels/schema/inventory | Raw numerator/denominator, scrape coverage |
| CPU spikes after loading rules | Expensive rules, short group interval | Duration/interval, missed iterations, query load |
| Sudden Head series spike | High-cardinality recording output / dynamic labels | Output labels, `count(...)`, churn metrics |
| Rules vanish after Helm upgrade | Changed selectors/labels/chart logic | Prometheus CR diff, PrometheusRule labels |
| Alert routes to wrong namespace/team | Output labels dropped/overridden | `/alerts` labels, `enforcedNamespaceLabel` policy |
| Global recording rule double-counts | Undeduplicated HA replicas | Query by replica, backend dedup config |
| Global SLO looks healthy when a shard dies | Partial dataset | Expected source inventory, query coverage |
| Adding `PrometheusRule` leaves `up=0` unchanged | Rules do not fix scrape targets | ServiceMonitor/targets/network/exporter logs |
| Alert disappears after deleting CR | Rule no longer evaluated | GitOps/CR state, Alertmanager resolved behavior |

### 17.2. Resource Exists Yet Is Unselected

Run in order:

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get prometheus PROM_NAME -o yaml
kubectl -n monitoring-lab get prometheusrule prometheus-rule-lab -o yaml
kubectl get namespace monitoring-lab -o yaml
~~~

Check two assertions:

~~~text
1. Does monitoring-lab's Namespace label MATCH ruleNamespaceSelector?
2. Do PrometheusRule's metadata.labels MATCH ruleSelector?
~~~

If either fails, Operator **has no reason to select the object**. Fix the source of truth for **that exact label**; never flip cluster-wide selectors to `{}` just because one rule failed to appear.

### 17.3. Resource Selected Yet Operator Fails to Reconcile

Steps:

1. Check CR syntax and `kubectl describe`/Events.
2. Check deployed Prometheus Operator/CRD versions; confirm rule fields are supported.
3. Inspect admission errors and rule validation failures.
4. Confirm Operator has permissions to watch the namespace and owns that Prometheus instance.
5. Check Operator logs for the actual deployment.
6. Check Prometheus config/rule manager and config-reloader logs per image version.
7. Never hand-edit generated ConfigMaps/Secrets or write directly into Pod TSDB to bypass reconciliation.

If Operator logs a rejection for an invalid expression, fix the rule in Git/Helm and redeploy. For CRD/webhook TLS issues, escalate to the platform owner via process instead of bypassing security controls.

### 17.4. `/rules` Shows Rule, Yet Recorded Metric Is Empty

Suppose:

~~~promql
service:http_requests:rate5m
~~~

returns no series. Run step-by-step:

~~~promql
# Does the source Counter actually exist?
http_requests_total{job="checkout-api"}

# Does the 5-minute window have at least 2 samples?
count_over_time(http_requests_total{job="checkout-api"}[5m])

# Does per-series rate return results?
rate(http_requests_total{job="checkout-api"}[5m])

# Do service/namespace labels actually exist?
count by (namespace,service) (
  http_requests_total{job="checkout-api"}
)
~~~

If the raw metric is empty, debug scraping/config/metric names. If the Counter exists yet `rate` is empty, inspect scrape interval vs. `[5m]`. If `rate` works yet the recording rule is empty, check selectors/aggregation/vector matching, group health, and evaluation errors. **Loaded rule does not imply populated input.**

### 17.5. An Alert Never Fires

Suppose:

~~~promql
up{job="checkout-api"} == 0
~~~

returns empty; distinguish:

1. No `job=checkout-api` target because ServiceMonitor did not match.
2. Target exists with `up=1` → condition is false.
3. `up=0` exists yet alert is still pending within `for`.
4. `up=0` flaps intermittently so `for` resets.
5. Rule is unloaded or in Error health.

Before changing thresholds or `for`, query the expression directly on **the exact Prometheus rule engine**. Querying a different Grafana datasource can reflect a different dataset.

### 17.6. Alert Is FIRING, Yet Alertmanager Delivers Nothing

Verify:

- Prometheus `/alerts` shows an active FIRING instance.
- Prometheus alerting config points to valid Alertmanager endpoints (`/status` or runtime config).
- Network/DNS/TLS/credentials between Prometheus and Alertmanager work.
- Alertmanager received the alert with expected labels (UI/API state).
- Routing matchers, grouping, silences, inhibitions, and notification receiver health.
- Alert labels were not overwritten or stripped (e.g., missing `team`) after recording aggregation.

Never alter `expr` to generate new alerts when the notification pipeline is broken; that only adds alert storms.

### 17.7. A Rule Group Runs Too Slowly

If `prometheus_rule_group_last_duration_seconds` approaches `interval`:

1. Identify the slow group and expensive expression.
2. Run the PromQL directly with matching ranges/labels to measure series cardinality.
3. Check CPU throttling, RAM/OOM, Head cardinality, and IOPS/compaction.
4. Optimize metric names, label filters, aggregations, recording dependencies, and query scope.
5. Adjust group interval if needed after reviewing alert latency SLOs.
6. If TSDB ingestion is huge, consider sharding and an HA-aware global rule tier.
7. Re-measure duration, missed iterations, and output series instead of judging from a single snapshot.

### 17.8. Safe Handling When One Broken CR Blocks Rule Group Loading

Rule files can bundle multiple groups from multiple CRs. An unblocked semantic/parse error can disrupt loading config/rule changes depending on implementation. Never mass-delete rule objects or restart all Prometheus instances without isolating the root cause.

Instead:

1. Record the offending CR, commit, and deployment timestamp.
2. Inspect warnings/errors from Operator, reloader, and Prometheus.
3. Validate and canary an exact fix.
4. Revert **only the offending resource/commit** in GitOps if needed.
5. Confirm critical rules remain on `/rules`, health is OK, and active alerts/recordings work.
6. Add a regression test so the failure cannot recur.

## 18. End-to-End `PrometheusRule` Deployment Runbook

### 18.1. Twelve Operational Steps

1. **Define objective:** which metrics to record, which conditions to alert on, owner, SLA/SLO, and expected load.
2. **Verify source data:** raw input metrics exist, types/units/labels match, data spans the window without HA duplication.
3. **Identify rule engine:** Prometheus or ThanosRuler, CR name, namespace, version, query scope, and HA topology.
4. **Verify selectors:** Prometheus `ruleSelector` and `ruleNamespaceSelector`, object metadata, and namespace labels.
5. **Design recordings:** clear metric name, bounded aggregation labels, rate-before-sum, and single output owner.
6. **Design alerts:** expression, `for`, minimum traffic thresholds, missing-data handling, labels/annotations/routing.
7. **Static verification:** YAML schema, `promtool check/test` on extracted rules, RBAC/secret/PII review.
8. **Canary:** deploy to a sandbox Prometheus configured with matching selectors without routing test alerts to production.
9. **Verify reconcile:** CR, Events, Operator logs, generated rules, `/rules`, and rule health.
10. **Verify runtime:** recording outputs, alert pending/firing transitions, and Alertmanager delivery per use case.
11. **Production rollout:** small batches, GitOps audit, monitoring CPU/Head/cardinality/rule duration/alert latency.
12. **Post-check/rollback:** compare pre/post metric labels/coverage/SLO, keep a revert commit and a runbook for unloaded rules.

### 18.2. Questions to Answer Before Closing a Ticket

- Which **Prometheus CR** owns the rule, with evidence that selectors match?
- Do the **exact group and rule names** appear in `/rules` post-rollout?
- Do recording outputs return expected values and labels per test cases?
- Do alerts have valid conditions, `for`, severity/team, and status?
- Was the notification pipeline tested if alert delivery is in scope?
- Were duplicate recorded metrics and unexpected series churn avoided?
- If source metrics disappear completely, does the system emit an appropriate **No data / degraded coverage** signal?
- Were Git/Helm values, rendered manifests, RBAC, and rollback verified?

### 18.3. When Not to Go Live

- `PrometheusRule` is not selected yet because the team checked only `kubectl apply`.
- Firing tests risk paging production teams.
- Counter ratios trigger false positives on low traffic or missing denominators.
- Peak evaluation duration exceeds budget with rising missed iterations.
- Recorded metric outputs carry dynamic/PII labels or collide with existing names.
- Multi-shard Prometheus sees only a subset of targets while the rule assumes cluster-wide data.
- Alertmanager routing lacks team/owner assignment or end-to-end test coverage.
- CRD/Operator/runtime versions do not support added fields.

## 19. Analyzing Real-World Scenarios

### 19.1. CR Exists, Rule Missing

**Observation:** `kubectl get prometheusrule` shows `checkout-rules`; Prometheus `/rules` lacks it.

**Primary hypothesis:** `ruleSelector` excludes the object (e.g., missing `release` label) or `ruleNamespaceSelector` restricts to Prometheus's namespace.

**Verification:** inspect Prometheus CR, Namespace labels, and `PrometheusRule.metadata.labels`. On mismatch, fix metadata on the CR, redeploy, and inspect `/rules`. **Do not** alter expressions.

### 19.2. Rule Exists, Recording Empty

**Observation:** `/rules` shows `service:http_requests:rate5m`, yet PromQL returns empty.

**Hypothesis:** ServiceMonitor does not match, metric name changed, or rate window lacks samples.

**Verification:** raw metric → `count_over_time` → `rate` → recording; inspect `/targets` and group health. **Do not** alter rule selectors if the group is already listed.

### 19.3. Alert Stuck in Pending

**Observation:** `up==0` returns samples, `/rules` shows PENDING, no notification received.

**Interpretation:** `for` duration has not elapsed yet; Alertmanager normally does not receive firing notifications yet. Check condition start time, cadence, and `for`. **Do not** treat Pending as a broken rule.

### 19.4. Alert FIRING Yet Silent

**Observation:** Prometheus shows FIRING, yet Alertmanager routes nothing.

**Hypothesis:** missing Alertmanager connection, silence/inhibition, unmatched routing labels, or receiver auth error.

**Verification:** trace Prometheus alerting target → Alertmanager active alerts → route/receiver logs. **Do not** force the expression to refire repeatedly.

### 19.5. Helm Upgrade Drops Rules

**Observation:** rules vanish after an upgrade while Prometheus keeps scraping normally.

**Hypothesis:** chart rendered a different `ruleSelector` or changed the `release` label on rule resources.

**Verification:** diff **pre/post** Prometheus CR (if saved), `kubectl get prometheusrule --show-labels`, and Helm release config. Restore the selector contract cleanly instead of broadly setting `ruleSelector: {}`.

### 19.6. Global Alert Looks Healthy When a Shard Drops

**Observation:** cluster-wide SLI improves while one Prometheus shard lost telemetry.

**Hypothesis:** rule evaluated on a partial dataset or query backend returned partial responses; missing shard is absent from numerator/denominator.

**Verification:** check source inventory, per-shard coverage, HA dedup, and numerator/denominator populations. Never declare error budget improved; mark the gap **observability degraded**.

## 20. Self-Test Questions and Exercises

1. Is `PrometheusRule` a Kubernetes CR or a `prometheus.yml` file?
2. What are the basic group/version/kind of `PrometheusRule`?
3. Why doesn't a successful `kubectl apply` prove a rule is evaluated?
4. Distinguish `Prometheus` CR and `PrometheusRule` CR by responsibility.
5. What does `ServiceMonitor` control, and does it create recording rules?
6. What is `metadata.labels.release` used for if `ruleSelector` matches `release`?
7. Does `ruleSelector` automatically inspect `spec.groups[].rules[].labels.severity`?
8. What roles do `spec.groups[]` and `interval` serve?
9. Can a single rule declare both `record` and `alert`?
10. What does `record` name, and where is its output stored?
11. What does `alert` name, and what must `expr` return to create an alert instance?
12. Does `for: 5m` guarantee on-call receives a notification exactly five minutes after an exporter goes down?
13. What problem does `keep_firing_for` solve, and what must you verify before using it?
14. Why are metadata labels and rule output labels two separate scopes?
15. How many `PrometheusRule` objects does `ruleSelector: null`/omitted select per Operator docs?
16. What does `ruleSelector: {}` do?
17. Which namespaces does `ruleNamespaceSelector: null` select?
18. What scope does `ruleNamespaceSelector: {}` mean?
19. A Prometheus CR has `ruleNamespaceSelector.matchLabels.team=platform` and `ruleSelector.matchLabels.release=obs`. A CR in a matching namespace lacks `release=obs`. Is it selected?
20. Is the Prometheus CR's own namespace selected automatically if a `matchLabels` `ruleNamespaceSelector` does not match it?
21. Are `ruleSelector` and `serviceMonitorSelector` interchangeable?
22. When a `PrometheusRule` resides in a different namespace from Prometheus, which two selectors must you check?
23. If the CRD exists yet Operator is not running, do rules appear in Prometheus?
24. Is the Prometheus Operator admission webhook installed/enabled in every cluster?
25. Does `kubectl apply --dry-run=server` guarantee PromQL semantic validity and runtime loading?
26. Why shouldn't you pass a full `PrometheusRule` CRD wrapper directly to `promtool check rules`?
27. What does `promtool test rules` verify that syntax checks alone cannot?
28. In the lab, what value does `lab:heartbeat:constant` hold?
29. In the lab, what value does `lab:heartbeat:double` hold, and why?
30. Why does alert `vector(0) == 1` normally produce no active instances?
31. Why should you never enable `expr: vector(1)` on an alert in production Prometheus?
32. How do `/rules` and `/alerts` differ for a loaded yet inactive alert rule?
33. If `/rules` lacks a group while `kubectl get prometheusrule` shows the CR, what should you check first?
34. If `/rules` shows the group while the recording metric is empty, should you check raw metrics or `ruleSelector` first?
35. At least how many valid samples does `rate(metric[5m])` need for a Counter series?
36. Why should `rate()` precede `sum()` on Counters?
37. Semantically, is a recording metric representing RPS a Counter or a Gauge?
38. If a recording rule drops the `status` label, can you query error series later from that aggregated output?
39. With 10 namespaces × 100 services × 200 routes × 5 statuses × 20 pods, what is the maximum number of combinations?
40. Why does keeping raw route/pod/user IDs in recording outputs risk cardinality explosion?
41. If a recording group creates 1,000 output series every 30s, roughly how many new samples/second does it write?
42. Will `up{job="checkout-api"} == 0` fire if the job has zero `up` series at all?
43. Will `absent_over_time(up{job="checkout-api"}[10m])` detect 1 target missing out of 100 when 99 remain?
44. With a 6% error ratio at 5 RPS against a 5% threshold and 1 RPS minimum, is the alert condition true?
45. If total requests increase by 1,500 and errors increase by 90 in 300s, calculate RPS, error RPS, and error ratio.
46. Why can an alert stay PENDING continuously before FIRING?
47. If an alert is FIRING yet no notification arrives, which components must you check?
48. Between two HA Prometheus replicas, how does Alertmanager notification dedup differ from HA metric dedup?
49. If Prometheus scrapes one of two shards, is its `sum(rate(...))` recording rule the global RPS?
50. If one `PrometheusRule` is selected by two Prometheus CRs, how many independent evaluations occur?
51. When upgrading `kube-prometheus-stack` and losing rules, which object labels/selectors should you compare?
52. Why is `enforcedNamespaceLabel` not an authorization mechanism?
53. What risk does a rule label `run_id=timestamp-per-deploy` introduce?
54. Why must `promtool` versions in CI match the Prometheus runtime version?
55. Name three levels of evidence that a `PrometheusRule` works rather than merely existing.
56. Explain a scenario where a rule is loaded yet its expression returns an empty vector.
57. Why can `ruleNamespaceSelector: {}` increase risk in multi-tenant clusters?
58. When `sum` drops label `service` from output, what can `{{ $labels.service }}` display in annotations?
59. Should you delete WAL/TSDB blocks to erase historical recorded metrics after deleting a `PrometheusRule`?
60. Design a canary checklist from a new CR to verified on-call notification.

**Answers and Verification Hints:**

- (1) Kubernetes CR. (2) `monitoring.coreos.com/v1`, `PrometheusRule`. (3) API acceptance differs from selector/reconcile/runtime evaluation. (4) Prometheus CR defines the instance and selectors; PrometheusRule defines groups/rules.
- (5) Selects Services/scrape endpoints; creates no rules. (6) Kubernetes label used by Operator to select the object. (7) No, those are alert/recording output labels. (8) Rule grouping and evaluation interval.
- (9) No, only one per rule entry. (10) New metric name written to the rule engine's TSDB. (11) Alertname; expression must return a matching vector element. (12) No, scrape/eval/Alertmanager/network latencies also apply.
- (13) Holds firing briefly after condition clears to cut flapping; check version/semantics. (14) CR metadata labels vs. sample/alert labels. (15) Zero objects per current Operator semantics.
- (16) Matches all objects within selected namespaces. (17) Only the Prometheus CR's namespace. (18) Matches all namespaces Operator can observe. (19) No; must match both. (20) No, if explicit namespace selector does not match it.
- (21) No, rules vs. scrape sources. (22) `ruleNamespaceSelector` for namespace and `ruleSelector` for object labels. (23) No. (24) No, webhook is optional.
- (25) No; checks only API/admission available. (26) `promtool` expects top-level `groups:`, not `apiVersion/kind/spec`. (27) Verifies output against simulated input series/tests.
- (28) 1. (29) 2, because the second rule in the same group multiplies 1 × 2. (30) Equality returns empty because 0 ≠ 1. (31) Can trigger real pages; `lab_only` does not block routing automatically.
- (32) `/rules` lists all loaded rules including inactive ones; `/alerts` shows active alerts. (33) Namespace/object selectors, Operator Events/reloads. (34) Raw metric/expr/group health since the rule is already loaded.
- (35) At least two valid samples. (36) Handles per-series Counter resets before aggregation. (37) Recorded Gauge representing a per-second rate.
- (38) No, status breakdown was discarded. (39) `10×100×200×5×20=20,000,000`. (40) Dynamic labels multiply/churn series, straining TSDB.
- (41) `1000/30 ≈ 33.3` samples/s if all 1,000 series evaluate. (42) No, an empty vector does not fire. (43) No, because matching series still exist in the window.
- (44) Yes, if numerator/denominator vectors exist and the condition holds. (45) `5 RPS`, `0.3 error RPS`, `6%`.
- (46) `for` duration not yet elapsed or expression flapping. (47) Prometheus alerting config, Alertmanager availability, silences, inhibitions, routing/receiver delivery.
- (48) Alertmanager dedups alert identities/notifications; metric dedup selects one logical replica stream at query time. (49) No, shard-local only. (50) Each Prometheus evaluates the rule independently if selected.
- (51) Prometheus `ruleSelector`/`ruleNamespaceSelector`, PrometheusRule metadata labels, Namespace labels. (52) Self-declared labels neither authenticate nor block unauthorized users.
- (53) Series churn and shifting alert identities across deploys. (54) Functions, fields, and parser semantics evolve across versions. (55) CR matches selectors; visible on `/rules`; accurate recording output/alert states.
- (56) Missing input metrics, wrong selector, too few samples in window, empty vector matching. (57) Widens blast radius across every tenant's rules. (58) Empty, because `service` was dropped from the result vector.
- (59) No, let retention clean it; deleting live TSDB is dangerous. (60) Validate offline → API dry-run → canary selector → `/rules` → verify PromQL/state → Alertmanager route → post-deploy metrics/rollback.

## 21. `PrometheusRule` Acceptance Checklist

### 21.1. Namespace, Operator, and Selectors

- [ ] CRD `prometheusrules.monitoring.coreos.com` present at compatible version.
- [ ] Operator actively manages the target Prometheus CR.
- [ ] Prometheus instance/namespace/labels verified rather than guessed from Helm release.
- [ ] `ruleSelector` matches `PrometheusRule.metadata.labels`; `null` vs. `{}` understood.
- [ ] `ruleNamespaceSelector` matches intended namespace labels; avoid unneeded all-namespaces expansion.
- [ ] Operator has valid RBAC/watch scope with no rejection Events/logs.
- [ ] Rule groups appear in `/rules` on the right Prometheus with health OK.

### 21.2. Recording Rule Correctness

- [ ] Raw input metrics exist with right type, units, labels, and enough samples in window.
- [ ] Counters use `rate()` before aggregation; never run `rate()` on a recorded Gauge rate.
- [ ] Recorded metric name/labels adhere to a data contract with no colliding owners.
- [ ] Retains labels required by downstream SLIs/alerts without unbounded dynamic labels.
- [ ] Numerator/denominator cover the same population and avoid HA double-counting.
- [ ] Rule group interval, duration, and headroom fit SLOs and capacity.
- [ ] Recorded metrics queried against expected values and tested for no-data/resets.

### 21.3. Alerting Rule Correctness

- [ ] Alert expressions match target series/conditions without mistaking No data for OK.
- [ ] `for`/`keep_firing_for` (if used) match Prometheus version and detection latency goals.
- [ ] Policies exist for `up=0`, vanished discovery targets, and missing-data coverage.
- [ ] Error ratios include minimum traffic or SLO/burn-rate guardrails.
- [ ] Severity/team/service/environment labels align with Alertmanager routes.
- [ ] Annotations are clear, include runbooks, and contain zero PII/secrets.
- [ ] Pending/firing/notification tested in isolation without triggering production alert storms.
- [ ] HA Prometheus and Alertmanager deduplicate notifications on stable identities.

### 21.4. Deployment, Security, and Operations

- [ ] Source of truth is GitOps/Helm with code review and a revert commit.
- [ ] `kubectl apply --dry-run=server` passes without being treated as sufficient alone.
- [ ] `promtool check rules` runs on extracted rule files; unit tests cover representative cases.
- [ ] Admission webhook, Operator reconcile, reloader, and Prometheus runtime are monitored.
- [ ] CR authors have least-privilege RBAC; cross-namespace trust boundaries enforced.
- [ ] Rule duration/missed iterations, Head series/churn, and CPU/RAM/IOPS stay within budget.
- [ ] Global rules span all shards with HA dedup rather than querying a single local shard.
- [ ] Dashboards track recording outputs, alert health, and expected coverage.
- [ ] Selectors, fields, and runtime functions regression-tested on chart/Operator/Prometheus upgrades.
- [ ] Rollback plan covers labels/schemas without manual edits to live TSDB or generated configs.

## 22. Official Documentation and Conclusion

Check the following references against **your deployed versions of Prometheus Operator, kube-prometheus-stack, and Prometheus**. Newer CRD fields often carry minimum version requirements and differ between Prometheus and ThanosRuler:

- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — `PrometheusRule`, `PrometheusSpec.ruleSelector`, `ruleNamespaceSelector`, Rule/RuleGroup fields, and version constraints.
- [Prometheus Operator — Alerting/Deploying Prometheus Rules](https://prometheus-operator.dev/docs/developer/alerting/) — how Prometheus selects PrometheusRules by labels/namespaces, including null/empty selector examples.
- [Prometheus Operator — Design](https://prometheus-operator.dev/docs/getting-started/design/) — resource selectors and Kubernetes label selector semantics.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — rejected resources, Kubernetes Events, generated config/reconciliation issues.
- [Prometheus Operator — Admission webhook](https://prometheus-operator.dev/docs/platform/webhook/) — validation/mutation for `PrometheusRule`, TLS, and webhook config.
- [Prometheus Operator — GitHub](https://github.com/prometheus-operator/prometheus-operator) — Operator implementation and release-specific CRD definitions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule file format, evaluation/order, and `promtool`.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `alert`, `for`, labels, annotations, and alert states.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules` and test fixtures.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, staleness, and query functions.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `absent_over_time`, `histogram_quantile`, and Counter reset behavior.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, vector matching, comparisons/filtering.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — routing, grouping, silences, inhibitions, and notification delivery.
- [Prometheus Community — kube-prometheus-stack Helm chart](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) — chart versions/values/templates; verify your active release.
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — CRDs, API validation, and controller behavior.
- [Kubernetes — Label selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — `matchLabels`/`matchExpressions` and namespace/object metadata.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — namespace-scoped permissions for PrometheusRule deployers.

**Conclusion:** `PrometheusRule` manages **recording rules** and **alerting rules** declaratively as Kubernetes resources, yet creating the CR is only the first step. A rule works only when **the Prometheus CR selects the right namespace and object labels**, Operator reconciles/validates cleanly, Prometheus loads the group via rule files, PromQL receives properly scoped input data, and Alertmanager routes notifications as intended. When a CR exists yet `/rules` is empty, immediately check the **`null` vs. `{}`** semantics of `ruleSelector` and `ruleNamespaceSelector`. For production, enforce bounded output labels, rate-before-sum, population-consistent SLIs, HA dedup/coverage, admission/CI tests, proper RBAC, and controlled migration/rollback. **A Kubernetes rule marked "Accepted" is not yet a Prometheus rule "Evaluated"; proof of completion lies in live data, alert states, and end-to-end delivery.**
