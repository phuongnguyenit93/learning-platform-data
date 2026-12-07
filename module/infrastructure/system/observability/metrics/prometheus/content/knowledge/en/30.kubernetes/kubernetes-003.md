# ServiceMonitor, PodMonitor, and Label Selection Relationships

## Lesson Objectives

In Kubernetes, an application can expose metrics at `/metrics` and its Service can work normally, yet Prometheus still collects zero samples. The root cause often lies in **multiple independent label selector layers**: Prometheus Operator must select the right `ServiceMonitor`/`PodMonitor` object, and then the Monitor selects the Service or Pod to scrape. The same word `selector` targets **different objects at each layer**.

This lesson belongs to the **Kubernetes** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from scraping, discovery, and relabeling to PromQL, rules, TSDB, Grafana, performance, and cardinality.

After this lesson, learners will be able to:

1. Distinguish the roles of the `Prometheus` CR, `ServiceMonitor`, `PodMonitor`, Kubernetes `Service`, and `Pod`.
2. Trace the resource selection chain **Prometheus → Monitor → Service/Pod → endpoint → samples**.
3. Identify which labels belong in `metadata.labels` of Monitors, Services, Pods, and Namespaces.
4. Explain the four selectors in `Prometheus.spec` and `selector`/`namespaceSelector` on each Monitor.
5. Distinguish `null`/omitted selectors from empty `{}` selectors and their differing semantics.
6. Write a ServiceMonitor manifest selecting **Services by label** and `endpoints.port` by **Service port name**.
7. Write a PodMonitor manifest selecting **Pods by label** and `podMetricsEndpoints.port` by **Pod/container port name**.
8. Verify cross-namespace selection, Operator/Prometheus RBAC, and the corresponding discovery service.
9. Diagnose three states: **Monitor not selected**, **Monitor selected but no targets**, and **target exists but DOWN**.
10. Avoid duplicate scrapes, label collisions, uncontrolled cardinality growth, and security permission issues.
11. Inspect generated config, Service Discovery, Targets, scrape self-metrics, and PromQL to verify.
12. Practice scoped examples, scenario exercises, and a production checklist.

**Key takeaway:** `ServiceMonitor.spec.selector` **does not select Pods directly**; it selects **Services**. `PodMonitor.spec.selector` selects **Pods** directly. Meanwhile, `Prometheus.spec.serviceMonitorSelector` and `podMonitorSelector` **select Monitor objects**, not application endpoints.

## 1. Which Control Layers Does Prometheus Operator Add?

### 1.1. Distinguishing Prometheus Server and Prometheus Operator

**Prometheus Server** executes scrape jobs, service discovery, relabeling, TSDB sample storage, and PromQL serving.

**Prometheus Operator** is a Kubernetes controller that watches Custom Resources (CRs) and generates matching configurations/workloads. Operator is not a second Prometheus Server performing HTTP GET `/metrics` against applications.

Related CRs:

| Kubernetes Resource | Role | Is It a Scraper? |
|---|---|---|
| `Prometheus` (CRD) | Declares a Prometheus workload and Monitor selectors | No; Operator builds the corresponding Server |
| `ServiceMonitor` | Declares how to find **Services** and scrape their endpoints | No; Operator generates scrape jobs |
| `PodMonitor` | Declares how to find **Pods** and scrape container/pod ports | No; Operator generates scrape jobs |
| `Service` (core/v1) | Abstracts a set of Pods and defines port names/targetPorts | No; provides the endpoint selection source |
| `Pod` (core/v1) | Actual workload running the exporter/application | Becomes the scraped endpoint when matched |
| `EndpointSlice`/`Endpoints` | Reflects Service endpoints per discovery role | No; backs service discovery |
| `PrometheusRule` | Declares recording/alerting rules selected by Prometheus | Does not participate in Monitor target selection |

Prometheus Operator must be installed alongside its CRDs with adequate permissions. If the Kubernetes API reports "no matches for kind ServiceMonitor," that is a **CRD/operator installation** issue, not an unmatched `spec.selector`.

### 1.2. End-to-End Path

~~~mermaid
flowchart TB
  P["Prometheus CR<br/>serviceMonitorSelector / podMonitorSelector<br/>Monitor namespace selectors"]
  SM["ServiceMonitor CR<br/>metadata.labels"]
  PM["PodMonitor CR<br/>metadata.labels"]
  SS["ServiceMonitor.spec.selector<br/>+ namespaceSelector"]
  PS["PodMonitor.spec.selector<br/>+ namespaceSelector"]
  S["Kubernetes Service<br/>metadata.labels / port name"]
  D["Kubernetes Pod<br/>metadata.labels / container port name"]
  EP["EndpointSlice / Endpoints"]
  C["Operator-generated scrape configs"]
  PR["Prometheus Server<br/>SD + relabel + scrape"]
  P --> SM
  P --> PM
  SM --> SS --> S --> EP
  PM --> PS --> D
  EP --> C
  D --> C
  C --> PR
~~~

This diagram simplifies the reconciliation mechanism; **Prometheus Operator** generates/updates scrape configuration, while **Prometheus Server** performs the actual scraping. Different versions may use Endpoints or EndpointSlice roles; check your Operator/Prometheus version and matching RBAC.

### 1.3. Services Do Not "Auto-Register with Prometheus"

With Prometheus Operator, merely creating a Service or adding `prometheus.io/scrape: "true"` **does not automatically create** a scrape target. Annotations only take effect if a Monitor or scrape config is explicitly configured to read/filter them. Some Helm charts include annotation-based jobs by default or optionally, but that behavior belongs to **the chart or deployment config**, not a universal rule of Prometheus Operator.

## 2. Two Label Selector Layers: One Reference Table to Prevent Confusion

### 2.1. Layer A — Prometheus Selects Monitor CRs

Inside a `Prometheus` object:

~~~yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
  podMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  podMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
~~~

Meaning:

- `serviceMonitorSelector` checks **`metadata.labels` of the ServiceMonitor**.
- `serviceMonitorNamespaceSelector` checks **labels of the Namespace containing the ServiceMonitor**.
- `podMonitorSelector` checks **`metadata.labels` of the PodMonitor**.
- `podMonitorNamespaceSelector` checks **labels of the Namespace containing the PodMonitor**.

If `serviceMonitorNamespaceSelector` selects only namespace `apps`, a ServiceMonitor placed in `monitoring` with `monitoring-owner: platform` **still will not be selected**, even if it targets Services in `apps`.

### 2.2. Layer B — Monitor Selects Services or Pods

A ServiceMonitor:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  namespaceSelector:
    matchNames:
      - apps
  endpoints:
    - port: metrics
~~~

`spec.selector` checks **`metadata.labels` of the Service** in allowed namespaces—never the ServiceMonitor's own labels or Pod labels directly.

A PodMonitor:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: batch-worker
  namespaceSelector:
    matchNames:
      - apps
  podMetricsEndpoints:
    - port: metrics
~~~

`spec.selector` checks **`metadata.labels` of the Pod**, requiring no Kubernetes Service for discovery.

### 2.3. Four Sequential Questions

1. **Does the Prometheus CR see the Monitor's namespace?** — `serviceMonitorNamespaceSelector`/`podMonitorNamespaceSelector`.
2. **Does the Prometheus CR select the Monitor itself?** — `serviceMonitorSelector`/`podMonitorSelector` matching `Monitor.metadata.labels`.
3. **Does the Monitor see the target resource's namespace?** — `Monitor.spec.namespaceSelector`.
4. **Does the Monitor match the right Service/Pod and port?** — `Monitor.spec.selector` matching target metadata labels, plus `endpoints`/`podMetricsEndpoints` settings.

Only when all four steps align should you expect a scrape target in config/runtime. Even then, verify RBAC, networking, TLS, the exporter, and ingestion.

### 2.4. Target Object Matrix

| Field | Where It Lives | What It Selects | Source Labels |
|---|---|---|---|
| `serviceMonitorSelector` | `Prometheus.spec` | ServiceMonitor objects | `ServiceMonitor.metadata.labels` |
| `serviceMonitorNamespaceSelector` | `Prometheus.spec` | Namespaces containing ServiceMonitors | `Namespace.metadata.labels` |
| `podMonitorSelector` | `Prometheus.spec` | PodMonitor objects | `PodMonitor.metadata.labels` |
| `podMonitorNamespaceSelector` | `Prometheus.spec` | Namespaces containing PodMonitors | `Namespace.metadata.labels` |
| `selector` | `ServiceMonitor.spec` | Services | `Service.metadata.labels` |
| `namespaceSelector` | `ServiceMonitor.spec` | Namespaces containing Services | Namespace name via `matchNames` or `any` |
| `selector` | `PodMonitor.spec` | Pods | `Pod.metadata.labels` |
| `namespaceSelector` | `PodMonitor.spec` | Namespaces containing Pods | Namespace name via `matchNames` or `any` |
| `selector` | `Service.spec` | Pods backing the Service | `Pod.metadata.labels` |

**Common trap:** `Prometheus.spec.*NamespaceSelector` is a **Kubernetes LabelSelector** selecting Namespaces by labels; `ServiceMonitor/PodMonitor.spec.namespaceSelector` is an **Operator NamespaceSelector** using `matchNames`/`any`. They do not share the same schema.

## 3. `null`, `{}`, and Namespace Scope: Non-Interchangeable Values

### 3.1. Resource Selectors on the Prometheus CR

Per Prometheus Operator's API reference for `serviceMonitorSelector` and `podMonitorSelector`:

| Value | Meaning |
|---|---|
| Omitted or `null` | Selects no Monitor objects via that selector |
| `{}` | Selects all Monitor objects **within namespaces permitted by the namespace selector** |
| `matchLabels: {monitoring-owner: platform}` | Selects Monitors matching the declared labels |
| `matchExpressions` | Selects via `In`/`NotIn`/`Exists`/`DoesNotExist` expressions |

**Important exception:** if all resource selectors (`serviceMonitorSelector`, `podMonitorSelector`, `probeSelector`, and `scrapeConfigSelector`) are null, Operator versions enter **unmanaged configuration mode** (marked deprecated), where the user provides the config Secret. Never rely on this intentionally as a "disable all scraping" switch; use configurations supported by your deployed CRD version.

### 3.2. Namespace Selectors on the Prometheus CR

For `serviceMonitorNamespaceSelector` and `podMonitorNamespaceSelector`:

| Value | Meaning |
|---|---|
| Omitted/`null` | Searches for Monitors only in **the Prometheus CR's own namespace** |
| `{}` | Searches for Monitors in **all namespaces** |
| `matchLabels: {monitoring-scope: enabled}` | Searches only in Namespaces carrying the matching label |

Key point: `serviceMonitorSelector: {}` **does not search every namespace** if `serviceMonitorNamespaceSelector` remains null. It selects every **Monitor within the permitted namespace scope**, which defaults to only the Prometheus CR's namespace.

### 3.3. NamespaceSelector Inside ServiceMonitor/PodMonitor

For `Monitor.spec.namespaceSelector`:

~~~yaml
# Omitted namespaceSelector:
# Discovers Services/Pods only in the same namespace as the Monitor.
~~~

~~~yaml
namespaceSelector:
  matchNames:
    - apps
    - platform
~~~

~~~yaml
namespaceSelector:
  any: true
~~~

- Omitted: searches Services/Pods only in **the Monitor's namespace**.
- `matchNames`: explicit list of target namespaces.
- `any: true`: discovers across all namespaces subject to RBAC/system limits.
- `namespaceSelector: {}` on a Monitor **is not equivalent** to `any: true`; under standard CRD interpretation, an empty object does not select all namespaces either. Verify schema/behavior for your exact version before broadening scope.

### 3.4. Summary of "Independent Selector Pairs"

| Scenario | Does Prometheus Select the Monitor? | Can Services/Pods Be Found? |
|---|---|---|
| Monitor has right label but sits outside Prometheus monitor namespace scope | No | No, because the Monitor is not used |
| Monitor in right namespace, but `metadata.labels` fail Prometheus monitor selector | No | No |
| Monitor selected, but `Monitor.spec.namespaceSelector` excludes Service/Pod namespace | Yes | No |
| Monitor selected, target namespace valid, but `Monitor.spec.selector` misses Service/Pod | Yes | No |
| Monitor and Service/Pod match, but port name is wrong | Yes | Discovery data may exist, but no valid scrape target forms |
| All selectors/ports valid, but Prometheus SA lacks RBAC | Yes at CR level | Runtime SD may yield zero targets or errors |
| Target created, exporter returns 403/timeout | Yes | Yes, but `up=0` |

**Recommendation:** avoid cluster-wide `{}`/`any: true` without evaluating RBAC, multi-tenancy, secrets, network policies, and cardinality costs. The wider the scope, the more a mislabeled Monitor can trigger unintended scrapes.


## 4. End-to-End Example: Prometheus Selecting a ServiceMonitor and Service

Suppose a lab has two namespaces:

~~~text
monitoring/     Prometheus CR, Prometheus Server, Prometheus Operator (depending on install)
apps/           orders-api Pods, orders-api Service, orders-api ServiceMonitor
~~~

Goal: Prometheus in `monitoring` selects the ServiceMonitor in `apps`, the Monitor selects Service `orders-api` by label, the Service selects application Pods, and Prometheus scrapes port `metrics` at `/metrics`.

### 4.1. Service with Labels and a Named Port

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: apps
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/part-of: commerce
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: metrics
      port: 9102
      targetPort: metrics
      protocol: TCP
~~~

There are **two distinct selectors** here:

- `Service.metadata.labels.app.kubernetes.io/name` so **ServiceMonitor** matches the Service.
- `Service.spec.selector.app.kubernetes.io/name` so **Service** finds backend Pods.

They often share key/value pairs by convention, but they **are not the same field**. If Service metadata labels match the Monitor while `Service.spec.selector` fails to match Pods, the Service exists with **no ready endpoints**; the Monitor is selected yet produces no targets to scrape.

### 4.2. The orders-api Pod Must Have a Matching Container Port

An illustrative *spec* snippet (not a complete Pod manifest):

~~~yaml
metadata:
  namespace: apps
  labels:
    app.kubernetes.io/name: orders-api
spec:
  containers:
    - name: orders-api
      image: registry.example.invalid/orders-api:example
      ports:
        - name: metrics
          containerPort: 9102
          protocol: TCP
~~~

`targetPort: metrics` in the Service references the **named container port** on the Pod; `port: 9102` is the numeric Service port. `example.invalid` is a placeholder image; do not run this snippet without a real image, securityContext, probes, resources, and a Deployment controller.

### 4.3. ServiceMonitor Selecting Service Labels

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: apps
  labels:
    monitoring-owner: platform
    team: commerce
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s
~~~

How to read this accurately:

- `metadata.labels.monitoring-owner: platform` lets the **Prometheus CR select the ServiceMonitor**.
- `spec.selector.matchLabels.app.kubernetes.io/name: orders-api` evaluates against **`Service.metadata.labels`**.
- `spec.namespaceSelector` is omitted, so ServiceMonitor searches only **Services inside its own `apps` namespace**.
- `spec.endpoints[0].port: metrics` must match **`Service.spec.ports[].name: metrics`**, not the number `9102`.
- `path` and `interval` apply **only after** an endpoint is matched.
- `scrapeTimeout` does not exceed `interval`, complying with config/version limits.
- ServiceMonitor **does not select a Deployment directly** by the name `orders-api`; it goes through Services.

### 4.4. Prometheus CR Selecting a ServiceMonitor in Another Namespace

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s-observability
  namespace: monitoring
spec:
  replicas: 1
  serviceAccountName: prometheus
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  serviceMonitorNamespaceSelector: {}
  podMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  podMonitorNamespaceSelector: {}
~~~

In this example:

- `serviceMonitorNamespaceSelector: {}` allows **considering ServiceMonitors in any namespace**.
- `serviceMonitorSelector.matchLabels.monitoring-owner: platform` selects **only Monitors with matching labels** within that scope.
- `PodMonitor` follows the same rule, covered in the next section.
- A minimal Prometheus CR also depends on operator-installed CRDs, cluster RBAC, storage, resources, ServiceAccount, and runtime defaults. This is a **selector logic example**, not a copy-and-run production manifest.

**Security:** selecting every namespace and filtering solely by `monitoring-owner: platform` can be abused if other teams can label their own Monitors. In multi-tenant clusters, use `*MonitorNamespaceSelector` to allow only authorized namespaces, combined with admission policies and RBAC.

### 4.5. Tracing the Label Chain by Hand

| Step | Where Declared | Value That Must Match |
|---|---|---|
| Prometheus sees Monitor namespace | `Prometheus.spec.serviceMonitorNamespaceSelector` | `apps` is within scope |
| Prometheus accepts Monitor | `Prometheus.spec.serviceMonitorSelector` | `ServiceMonitor.metadata.labels.monitoring-owner=platform` |
| Monitor sees target namespace | `ServiceMonitor.spec.namespaceSelector` omitted | Service lives in the same `apps` namespace |
| Monitor accepts Service | `ServiceMonitor.spec.selector` | `Service.metadata.labels.app.kubernetes.io/name=orders-api` |
| Service finds Pod endpoints | `Service.spec.selector` | `Pod.metadata.labels.app.kubernetes.io/name=orders-api` |
| Monitor picks Service port | `ServiceMonitor.spec.endpoints.port` | `Service.spec.ports[].name=metrics` |
| Kubernetes routes to Pod | `Service.spec.ports[].targetPort` | `Pod.spec.containers[].ports[].name=metrics` |
| HTTP scrape | `path: /metrics` | App listens on right port/path and returns metrics |

All eight rows must be right to form a working scrape path; even then, the exporter can still be DOWN due to network/TLS/auth/application errors.

## 5. PodMonitor Example: Selecting Pods Without a Service

### 5.1. When Is PodMonitor Needed?

`PodMonitor` is useful when scraping Pods **that have no dedicated metrics Service**, such as batch workers, daemon exporters, or internal workloads where Service discovery is unnecessary.

That does not mean PodMonitor is "always better than ServiceMonitor": high Pod churn, network policies, label uniqueness, and Pod IP reachability still need to be addressed. Pick the CRD matching your actual endpoint architecture and ownership.

### 5.2. Pods Selected by `metadata.labels`

A worker Pod might look like:

~~~yaml
metadata:
  namespace: apps
  labels:
    app.kubernetes.io/name: batch-worker
    app.kubernetes.io/component: telemetry
spec:
  containers:
    - name: worker
      image: registry.example.invalid/batch-worker:example
      ports:
        - name: metrics
          containerPort: 9103
~~~

This is an **illustrative snippet**, not a complete/deployable Pod manifest. Container port name `metrics` is referenced by `podMetricsEndpoints.port`.

### 5.3. PodMonitor Selecting Pods by Label

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: batch-worker
  namespace: apps
  labels:
    monitoring-owner: platform
    team: commerce
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: batch-worker
      app.kubernetes.io/component: telemetry
  podMetricsEndpoints:
    - port: metrics
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s
~~~

Explanation:

- `PodMonitor.metadata.labels.monitoring-owner=platform` lets the Prometheus CR select the **PodMonitor**.
- `PodMonitor.spec.selector` matches **`Pod.metadata.labels`**, not Service labels.
- `podMetricsEndpoints[].port: metrics` references the **Pod/container port name**, not `Service.spec.ports[].name`.
- Because `spec.namespaceSelector` is omitted, PodMonitor searches Pods in **the CR's own `apps` namespace**.
- No Kubernetes Service is needed to select targets, though Kubernetes SD, RBAC, and network connectivity to the Pod must still be valid.

### 5.4. PodMonitor Does Not Guarantee the Pod Port Exists

A Pod with matching labels whose container omits named port `metrics` may fail to generate the right target, even if the process inside the container is actively listening on `9103`. When using named `port`, declare the matching port in the Pod spec.

Operator versions differ on `portNumber`/`targetPort` semantics and deprecation status. Do not switch to numeric ports by guessing: read the **CRD API reference for your running version**; this lesson intentionally uses **port names** for clarity and consistency.

### 5.5. Two Monitors for the Same Pods Can Cause Duplicate Scrapes

If the same application has a ServiceMonitor selecting `orders-api` via Service and a PodMonitor directly selecting `orders-api` Pods, Prometheus may generate **two scrape jobs** for the same endpoint.

Consequences:

- The exporter receives double HTTP GETs each cycle.
- TSDB sample ingest and network usage increase.
- `job`/`instance` labels may differ; data is semantically duplicated.
- If labels are relabeled identically, series collisions/duplicate samples can occur.
- Aggregations like `sum(rate(...))` across both copies can double-count.
- Cardinality/series churn rises during Pod changes.

Define clear ownership for each metrics endpoint. If intentionally scraping the same endpoint in two jobs for distinct purposes, **define distinct labels and aggregation rules** explicitly—never assume duplicate scraping is free.

## 6. Labels on a Monitor Do Not Equal Labels on Time Series

### 6.1. Three Roles of a Label

A label can serve to:

1. **Select Monitor config:** `ServiceMonitor.metadata.labels.monitoring-owner`.
2. **Select targets:** `Service.metadata.labels.app` or `Pod.metadata.labels.app`.
3. **Attach to samples:** `job`, `instance`, `namespace`, or labels added via relabeling/`targetLabels`/`podTargetLabels`.

There is no rule that **every metadata label on a ServiceMonitor automatically becomes a label on every sample**. CRD metadata labels primarily serve Monitor selection.

### 6.2. ServiceMonitor Uses `targetLabels` Selectively

Suppose a Service has:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    team: commerce
    service_tier: gold
~~~

ServiceMonitor can request copying specific Service labels onto targets:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  targetLabels:
    - service_tier
  endpoints:
    - port: metrics
~~~

`targetLabels` lists **label names from the Service** to copy onto metrics—not all Service labels automatically. For PodMonitor, `podTargetLabels` plays the equivalent role for Pod metadata labels. These options are subject to Prometheus CR overrides/limits and Operator version behavior.

### 6.3. Cardinality Risk When Copying Dynamic Labels

Never copy unbounded labels (Pod UID, continuously changing image digest, user ID, raw path, task ID, deployment hash) onto all metrics by default.

Suppose an exporter emits 1,000 stable series. Adding a target label `pod_uid` that changes on every deployment creates a **new series identity set** for all 1,000 series per rollout. Across many Pods, retention footprint and churn escalate rapidly.

Good design:

- Include only labels needed for queries/SLOs, routing, or investigation.
- Use bounded labels like `team`, `service`, `namespace` consistently.
- Keep `pod`/`instance` when per-replica identification is needed, while reviewing overhead.
- Never use `labeldrop` to "merge metrics" if doing so collapses two targets to the same identity without aggregating at the source.

### 6.4. Relabelings Can Alter Identity

`endpoints[].relabelings`/`podMetricsEndpoints[].relabelings` operate on **target labels/discovery labels** before scraping; `metricRelabelings` operate on sample labels after scraping and before ingestion. Ordering affects both target selection and series identity.

Example dropping an unnecessary debug metric:

~~~yaml
endpoints:
  - port: metrics
    metricRelabelings:
      - sourceLabels: [__name__]
        regex: 'debug_request_by_id_.*'
        action: drop
~~~

Note that CRD fields use **camelCase** such as `sourceLabels` and `metricRelabelings`; generated native Prometheus config uses **snake_case** `source_labels` and `metric_relabel_configs`. Never paste a raw Prometheus stanza into a Monitor spec without converting schemas.


## 7. Cross-Namespace: Selecting Monitors vs. Selecting Targets Are Two Decisions

### 7.1. Two Namespace Directions

Suppose:

~~~text
monitoring/      Prometheus CR and team-platform ServiceMonitor
apps/            Service orders-api, Pods orders-api
payments/        Service billing-api
~~~

Scenario A: Prometheus in `monitoring` selects a ServiceMonitor also in `monitoring`:

~~~yaml
# Prometheus in namespace monitoring:
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  # serviceMonitorNamespaceSelector omitted:
  # selects Monitor objects only in monitoring.
~~~

The ServiceMonitor can point to a Service in `apps`:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: monitoring
  labels:
    monitoring-owner: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  endpoints:
    - port: metrics
~~~

This is **Monitor in monitoring → Service in apps**. You do not need to open `Prometheus.serviceMonitorNamespaceSelector` to all namespaces because the Monitor already resides in Prometheus's namespace; only `Monitor.spec.namespaceSelector` needs to target `apps`.

Scenario B: Monitor in `apps` alongside the target Service:

- Prometheus must permit namespace `apps` via `serviceMonitorNamespaceSelector`.
- Monitor metadata labels must match `serviceMonitorSelector`.
- Monitor can omit `namespaceSelector`, since the Service shares its namespace.

Both patterns are valid when RBAC/network support them; choose based on ownership/team boundaries and multi-tenant policy.

### 7.2. Using Namespace Labels Instead of Opening the Whole Cluster

If the Platform team wants to select Monitors only in approved namespaces:

~~~yaml
# Sample metadata of Namespace apps:
apiVersion: v1
kind: Namespace
metadata:
  name: apps
  labels:
    monitoring-scope: enabled
~~~

Prometheus CR:

~~~yaml
spec:
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
  podMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
~~~

This condition evaluates **`Namespace.metadata.labels`**, not ServiceMonitor/PodMonitor `metadata.labels`. You still need `serviceMonitorSelector`/`podMonitorSelector` to filter **Monitor objects**.

**Caution:** changing Namespace labels affects other controllers and NetworkPolicies, so this manifest is illustrative only. Never apply it to a production namespace without understanding policies and permissions. Use dedicated Namespace labels for monitoring scope managed via GitOps/admission.

### 7.3. One Monitor Can Pull Targets from Multiple Namespaces

Example:

~~~yaml
namespaceSelector:
  matchNames: [apps, payments]
~~~

or:

~~~yaml
namespaceSelector:
  any: true
~~~

However, `any: true` does not "bypass" Prometheus ServiceAccount RBAC or network policies. Even with matching label selectors, if runtime cannot list/watch Services/Pods/EndpointSlices in other namespaces, targets remain absent.

Do not use `any: true` as a shortcut fix for discovery problems: it widens observability scope and risks scraping sensitive workloads by mistake.

### 7.4. The Two Namespace Selectors Do Not Share Syntax

**Valid:** Prometheus CR selects labeled namespaces:

~~~yaml
serviceMonitorNamespaceSelector:
  matchLabels:
    monitoring-scope: enabled
~~~

**Valid:** ServiceMonitor selects target namespaces by name:

~~~yaml
namespaceSelector:
  matchNames:
    - apps
~~~

**Invalid schema when swapped:** putting `matchNames` inside `Prometheus.spec.serviceMonitorNamespaceSelector` or putting `matchLabels` inside `ServiceMonitor.spec.namespaceSelector`. Validators/CRDs may reject or prune fields depending on version; always check OpenAPI schema and stored manifests.

## 8. Helm/kube-prometheus-stack: Chart Values Differ from Rendered CRDs

### 8.1. Why Does `serviceMonitorSelector: {}` Behave Unexpectedly?

A Helm chart like `kube-prometheus-stack` applies a **template + values** layer before creating the actual `Prometheus` object. Some chart versions inject a `release` label selector into `serviceMonitorSelector` or require Monitors to carry the release label by default.

For example, Values in a release might contain:

~~~yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector: {}
    podMonitorSelector: {}
~~~

Yet the **rendered Prometheus CR** may contain:

~~~yaml
serviceMonitorSelector:
  matchLabels:
    release: monitoring-stack
~~~

If the Monitor only has:

~~~yaml
metadata:
  labels:
    monitoring-owner: platform
~~~

it **does not match `release: monitoring-stack`**, even though the deployer thought `{}` in values meant select everything.

### 8.2. Do Not Copy Old Helm Flags Without Checking Chart Version

Older chart versions used values named:

~~~text
serviceMonitorSelectorNilUsesHelmValues
podMonitorSelectorNilUsesHelmValues
~~~

The kube-prometheus-stack **62.x → 63.x** upgrade docs describe simplifying empty selection and deprecating `*SelectorNilUsesHelmValues`, with updated representation via selector/`matchLabels`. Therefore, **do not assume every current chart uses the same flags**.

Standard workflow:

1. Identify the actual chart and version (`helm list -n monitoring` or release metadata).
2. Read the values applied to the release, not just repo defaults.
3. Inspect the actual `Prometheus` object created in Kubernetes.
4. Compare the final `serviceMonitorSelector`/`podMonitorSelector` against `Monitor.metadata.labels`.
5. Review upgrade notes before changing selector behavior.
6. Check target/scrape job counts after rollout; broadening selection can rapidly spike ingest.

### 8.3. Read-Only Commands to Inspect Current State

~~~bash
helm list -n monitoring

kubectl -n monitoring get prometheus
kubectl -n monitoring get prometheus k8s-observability -o yaml

kubectl get servicemonitors -A \
  -l monitoring-owner=platform

kubectl get podmonitors -A \
  -l monitoring-owner=platform
~~~

If your Prometheus CR has a name other than `k8s-observability`, substitute the actual name in `kubectl get prometheus`. Charts may deploy multiple instances across namespaces; never infer release labels from the chart name without reading the CR.

### 8.4. Why Not "Select All Monitors" to Fix No-Data?

Changing to:

~~~yaml
serviceMonitorSelector: {}
serviceMonitorNamespaceSelector: {}
~~~

can unexpectedly pull in hundreds of Monitors across teams, creating duplicate targets, exposing credentials, or scraping high-cardinality metrics. The result is security exposure, TSDB/WAL cost spikes, or degraded performance.

Open namespace/Monitor scope intentionally using tenancy policies and capacity checks. `{}` is not a "harmless debugging value."

## 9. Port Name: A Single Character Mismatch Leaves Zero Targets

### 9.1. ServiceMonitor Uses the Service Port Name

Service:

~~~yaml
spec:
  ports:
    - name: prom-metrics
      port: 9102
      targetPort: metrics
~~~

ServiceMonitor must use:

~~~yaml
spec:
  endpoints:
    - port: prom-metrics
~~~

**Do not use**:

~~~yaml
spec:
  endpoints:
    - port: "9102"
~~~

even though `"9102"` is valid YAML and the actual port number. ServiceMonitor `endpoints.port` identifies the **Kubernetes Service port name**. When the name does not match, no target forms or scrapes the intended endpoint.

For alternative port selection, Operator APIs have specific fields and version constraints; never guess that `port: "9102"` is treated as a TCP port number.

### 9.2. PodMonitor Uses the Pod/Container Port Name

Pod:

~~~yaml
spec:
  containers:
    - name: worker
      ports:
        - name: metrics
          containerPort: 9187
~~~

PodMonitor:

~~~yaml
spec:
  podMetricsEndpoints:
    - port: metrics
~~~

This is **not** a Service port name, as PodMonitor requires no Service. Passing `port: "9187"` as a port number may not work as expected; prefer named container ports, or `portNumber` if your CRD/version supports it and you verified the schema.

### 9.3. Distinguishing Port Name Errors from HTTP Errors

| Symptom | Suspect |
|---|---|
| Monitor selected by Operator, but Targets lacks expected endpoint | Service/Pod label, namespace, port name, Endpoints/EndpointSlice/RBAC |
| Target exists but `up=0`, connection refused | Wrong port/container listener, Service routing, or network |
| Target exists but `up=0`, HTTP 404 | Incorrect `path` |
| Target exists but `up=0`, HTTP 401/403 | Authentication/authorization/NetworkPolicy |
| Target exists but `up=0`, TLS handshake error | Incorrect `scheme`/TLS CA/cert/SNI |
| Target `up=1` but business metric missing | Exporter not emitting metric, `metricRelabelings` drop, wrong query labels |

Never alter port names before confirming whether you have a **discovery error** or an **HTTP scrape error**.

### 9.4. Service Selector and EndpointSlice Must Match

Service `spec.selector` selects Pods, yet Pods are NotReady or lack backends:

~~~bash
kubectl -n apps get service orders-api -o yaml
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=orders-api
kubectl -n apps get pods \
  -l app.kubernetes.io/name=orders-api -o wide
~~~

Depending on version, the system uses Endpoints or EndpointSlice for discovery. In modern Kubernetes, **EndpointSlice** is the recommended replacement for legacy Endpoints; check the actual role in Prometheus Operator/Prometheus and matching RBAC.

### 9.5. Do Not Confuse Service Port with Endpoint HTTP Path

`port: metrics` specifies the endpoint **address/port**; `path: /metrics` specifies the HTTP route. If the exporter serves at `/internal/prometheus`, update `path` to match the exporter. Neither directly involves label selectors, yet both determine whether targets reach `up=1`.


## 10. Operator Reconciliation, Generated Config, and Verification Order

### 10.1. `kubectl apply` Succeeding Does Not Mean Prometheus Is Scraping

There are at least six distinct states:

~~~mermaid
flowchart TD
  A["Valid CRD<br/>Monitor stored in API"]
  B["Prometheus CR selects Monitor<br/>via metadata labels + namespace"]
  C["Operator reconciles into<br/>valid scrape config"]
  D["Prometheus Kubernetes SD<br/>discovers Service/Pod/Endpoints"]
  E["Target becomes active<br/>HTTP scrape to /metrics"]
  F["Samples stored in TSDB<br/>queryable via PromQL"]
  A --> B --> C --> D --> E --> F
~~~

Failures at each layer have distinct symptoms. If you have not reached layer C, tweaking `/metrics` path helps nothing; if you are at E with HTTP 403, editing `serviceMonitorSelector` will not fix auth.

### 10.2. Step 0 — Do CRDs and Resources Exist?

~~~bash
kubectl api-resources \
  --api-group=monitoring.coreos.com

kubectl -n monitoring get prometheus
kubectl get servicemonitors -A
kubectl get podmonitors -A
~~~

If CRDs are missing, operators must install/restore the Operator/CRDs at the approved version. Never install a mismatched CRD onto production just to bypass a lab error.

### 10.3. Step 1 — Which Monitors Does the Prometheus CR Select?

~~~bash
kubectl -n monitoring get prometheus k8s-observability -o yaml

kubectl -n apps get servicemonitor orders-api -o yaml
kubectl -n apps get podmonitor batch-worker -o yaml
~~~

Compare:

- Prometheus CR namespace and Monitor namespace.
- `spec.serviceMonitorNamespaceSelector` / `podMonitorNamespaceSelector`.
- `spec.serviceMonitorSelector` / `podMonitorSelector`.
- `metadata.labels` of each Monitor.
- If selectors use Namespace labels, run `kubectl get namespace -L monitoring-scope`.

A Monitor outside the Prometheus CR's scope **is not reconciled into a scrape job for that instance**. Avoid checking the wrong Prometheus CR in multi-instance clusters.

### 10.4. Step 2 — Did Operator Accept the Monitor?

Prometheus Operator can reject invalid configurations and emit **Kubernetes Events** on the resource.

~~~bash
kubectl -n apps get events \
  --field-selector involvedObject.name=orders-api

kubectl -n monitoring get pods \
  -l app.kubernetes.io/name=prometheus-operator
~~~

The Operator Pod's label filter **depends on the chart** and might not be `app.kubernetes.io/name=prometheus-operator`. If no Pods match, locate them via actual Deployment labels. Inspect logs of the owning operator/controller; on clusters with multiple Operators, check `controller-id` and watch scope.

Do not conclude "no Event means valid config": Events have TTLs and Operator versions/flags vary.

### 10.5. Step 3 — Does Generated Config Contain the Monitor's Scrape Job?

Prometheus Operator generates scrape config for the Prometheus instance; commonly it lives in Secret `prometheus-<Prometheus-CR-name>` in that namespace under key `prometheus.yaml.gz`.

To inspect **loaded config** via the Prometheus API when authorized:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

If permitted, locate the job named after the Monitor namespace/name, e.g.:

~~~text
serviceMonitor/apps/orders-api/0
podMonitor/apps/batch-worker/0
~~~

Exact Operator-generated job names **depend on version**. Search using `namespace/name` and inspect actual job config rather than hardcoding a naming convention.

If the Monitor **is absent from generated config**:

- Check selectors, namespace scope, labels, and resource validity.
- Check Operator logs/events.
- Ensure you are reading config from the right Prometheus CR/replica.
- Check if Helm templates or admission policies override selectors.

**Security:** Configs and Secrets may contain credentials, bearer token paths, internal endpoints, or sensitive metadata. Never paste full config/Secret YAML into public tickets or chats. Redact before sharing.

### 10.6. Step 4 — Monitor Exists, but Service/Pod Does Not Match

Inspect concrete metadata:

~~~bash
kubectl -n apps get services \
  -l app.kubernetes.io/name=orders-api --show-labels

kubectl -n apps get pods \
  -l app.kubernetes.io/name=batch-worker \
  --show-labels
~~~

Do not check only `Pod.labels.app=orders-api` when debugging a ServiceMonitor: **`ServiceMonitor.spec.selector` matches Service metadata labels**, not Pods directly. For ServiceMonitors, also check whether `Service.spec.selector` creates matching Endpoints/EndpointSlices.

If the Monitor is in `monitoring` while the Service is in `apps`, inspect `Monitor.spec.namespaceSelector.matchNames`; do not confuse it with Prometheus CR `serviceMonitorNamespaceSelector`.

### 10.7. Step 5 — Target Discovered but Dropped by Relabeling?

Prometheus UI **Service Discovery** shows discovered labels and post-relabeling targets; **Targets** shows active targets, health, and last error. In supported versions:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Inspect `activeTargets`, `droppedTargets` (if retained/configured), `discoveredLabels`, and `labels`. Do not always assume "missing from Targets" means a Monitor selection bug: the target may be discovered and then dropped by `relabelings` `action: drop` or unmatched port/namespace.

Also, if target filtering happens via Kubernetes SD role selectors on Service/Pod labels, unmatched objects may **not appear** as dropped targets in the UI. Check generated jobs and Operator/Prometheus version behavior.

### 10.8. Step 6 — Target UP, Business Metric Still Missing?

~~~promql
up{job=~".*orders-api.*"}
~~~

~~~promql
scrape_samples_scraped{job=~".*orders-api.*"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job=~".*orders-api.*"}
~~~

`job` is generated by Operator from the monitor/`jobLabel`/labels; the regex is **illustrative** for lab lookup—never assume `job` always includes `orders-api`. Inspect actual labels on Targets and query by exact `job` and `instance`.

If `up=1` yet application metrics are missing:

- Does the endpoint actually emit that metric?
- Does `metricRelabelings` drop the metric name/labels?
- Was the metric emitted but dropped due to `sampleLimit`/`targetLimit`?
- Is PromQL filtering on nonexistent `namespace`/`service`/`pod` labels?
- Do remote write/federation/filtering make the Grafana datasource differ from local Prometheus?
- Is the metric a counter/histogram not yet initialized because no event has occurred?

Never use `up=1` to prove all raw metrics are present or SLIs are accurate.

## 11. RBAC, EndpointSlice, and Kubernetes SD: Correct Selectors Can Still Yield Zero Targets

### 11.1. Who Needs to Read What?

There are usually **two identities**:

1. **Prometheus Operator ServiceAccount**: needs permission to watch Monitor CRs and reconcile resources/configs.
2. **Prometheus Server ServiceAccount** (e.g., `system:serviceaccount:monitoring:prometheus`): needs Kubernetes discovery permissions such as `get/list/watch` on `Services`, `Pods`, `Endpoints` or `EndpointSlices`, and `Namespaces` per role and scope.

Do not confuse Operator permissions with Prometheus Server permissions. Operator generating a valid scrape job can still result in **Prometheus Kubernetes SD failing** if Prometheus's ServiceAccount lacks list/watch on target resources.

### 11.2. Checking Permissions for the Right Identity

With impersonation privileges, you can query the API server **without modifying RBAC**:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i watch pods -n apps \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list endpointslices \
  --api-group=discovery.k8s.io -n apps \
  --as=system:serviceaccount:monitoring:prometheus
~~~

Substitute namespace, service account name, and discovery role for your deployment. If impersonation returns `Forbidden`, request RBAC verification from a cluster admin; **do not assume RBAC is missing simply because you cannot impersonate**.

To check Operator permissions to watch Monitor CRs, use the actual Operator SA:

~~~bash
kubectl auth can-i list servicemonitors \
  --api-group=monitoring.coreos.com -n apps \
  --as=system:serviceaccount:monitoring:prometheus-operator
~~~

The Operator SA name above is a placeholder. Multi-Operator clusters may use `controller-id` filtering and distinct namespace watch scopes.

### 11.3. Migrating from Endpoints to EndpointSlice

Prometheus Operator troubleshooting docs note that newer Kubernetes deprecates legacy `v1 Endpoints` in favor of EndpointSlice. Switching discovery roles requires synchronizing:

- Prometheus and Operator versions supporting the `EndpointSlice` role.
- `get/list/watch endpointslices.discovery.k8s.io` permissions on the **Prometheus SA**.
- Operator SA permissions on EndpointSlices when managing/discovering system resources like kubelet.
- `ServiceMonitor.spec.serviceDiscoveryRole: EndpointSlice` or the corresponding Prometheus CR/Operator default.
- Services/EndpointSlices existing in permitted namespaces.
- Testing real targets before removing legacy Endpoints/configs.

**Never flip a flag** to migrate production to EndpointSlice without updating RBAC first; "Monitor exists but targets vanish" is a classic symptom.

### 11.4. NetworkPolicy and TLS/Auth Are Separate Layers

When targets exist but `up=0`:

- Does NetworkPolicy allow egress from the Prometheus Pod to target Pod IP:port?
- Do mTLS/service mesh sidecars alter ports/paths or require auth?
- Is the real endpoint HTTP or HTTPS? Are `scheme` and `tlsConfig` right?
- Are bearer tokens/ServiceAccount tokens/Secrets in the right namespace with right permissions?
- Is the metrics endpoint bound to `127.0.0.1` instead of `0.0.0.0` inside the container?
- Does the declared container port name match a process actually listening on that port?

When seeing `connection refused` or `403`, never "fix" it with `serviceMonitorSelector: {}`. That widens discovery risk without fixing connectivity.

### 11.5. ServiceMonitor vs. PodMonitor in Multi-Tenant Environments

| Requirement | ServiceMonitor | PodMonitor |
|---|---|---|
| App team publishes a stable Service | Good fit | Possible, requires explicit decision |
| No Service; directly scrape batch Pods | Requires creating a Service or different model | Good fit |
| Leverage Service port names | Yes | Does not use Service ports |
| Track individual Pods by Pod labels | Via Service selector/Endpoints | Direct |
| Cross-namespace | `namespaceSelector.matchNames/any` | `namespaceSelector.matchNames/any` |
| Restrict ownership via Monitor CR labels | `serviceMonitorSelector` | `podMonitorSelector` |
| Let teams create Monitors freely | Requires admission/namespace policy | Requires similar policy |
| Avoid duplicate scrapes | Define clear ownership | Avoid overlapping with ServiceMonitor |

## 12. Security and Operational Costs of Overly Broad Selectors

### 12.1. Selectors Are a Data-Collection Boundary

When Prometheus is configured with:

~~~yaml
serviceMonitorNamespaceSelector: {}
serviceMonitorSelector: {}
~~~

it can select **every ServiceMonitor CR** visible to Operator, not just one team's Monitors. Furthermore, a Monitor with `namespaceSelector.any: true` can target Services in any namespace. This magnifies the blast radius of a misconfigured or unreviewed manifest.

Risks:

- Accidentally scraping endpoints intended only for internal administration.
- Sharp load/bandwidth spikes when multiple teams create overlapping Monitors.
- Metric labels containing environment, topology, or user identifiers shipped to remote backends.
- One team impacting cardinality/CPU/RAM of a shared Prometheus instance.
- Authentication secrets or TLS configs referenced outside approved ownership.
- Broad `relabelings` on a Monitor stripping source-distinguishing labels.

Kubernetes RBAC restricts API read/write; **label selectors themselves are not an authorization boundary**. Combine Kubernetes RBAC, AdmissionPolicy/Gatekeeper/Kyverno, namespace scoping, network policies, and storage tenant isolation.

### 12.2. Separating Team Permissions

A sound strategy:

1. Platform team manages the Prometheus CR and namespace selectors.
2. Application namespaces receive monitoring labels once approved.
3. App teams can create ServiceMonitors/PodMonitors only in permitted namespaces.
4. Admission policies validate `namespaceSelector.any`, endpoint URL/port/path/auth fields, and labels.
5. Only Platform-approved Monitor metadata labels are accepted.
6. Monitor target counts, samples/s, new series/s, and rejected config events.
7. Require review for cross-namespace targets or high-cardinality exporters.

Do not assume a label like `release: monitoring` is a security boundary: any tenant allowed to edit `metadata.labels` on its Monitor can add that label unless blocked by admission policy.

### 12.3. Broader Selectors Accelerate Cardinality Growth

Suppose one Monitor selects 2 Services, each with 3 Pods, and each exporter emits 500 stable metrics:

~~~text
2 Services × 3 Pods × 500 series = 3,000 raw series (approx.)
~~~

Changing to `selector: {}` and accidentally matching 200 Services instead of 2 can raise targets and metrics by two orders of magnitude—especially with multi-Pod Services, histograms, or unbounded labels.

Do not treat this example as an exact formula across every discovery role: endpoint counts depend on Pods/ports/scrape job dedup, target selectors, and each exporter. Measure in staging or compare `scrape_samples_scraped` and actual TSDB cardinality/churn.

### 12.4. Selecting a Monitor Does Not Mean Every Label Is Stored

Selecting a Service/Pod via label selector is the **discovery step**. Which labels land on stored samples also depends on:

- Target relabeling and copied metadata labels.
- `targetLabels`/`podTargetLabels`.
- `metricRelabelings` and external labels.
- Scrape target identity `job`/`instance`.
- Recording rules and remote write relabeling.

Do not attach every Kubernetes metadata label to all series just for "convenience." Choose bounded dimensions that actually power dashboards/alerts.


## 13. Label Selector Forms Beyond `matchLabels`

### 13.1. `matchLabels` Is a Logical AND Across Pairs

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
      monitoring: enabled
~~~

A ServiceMonitor with this selector matches only Services having **both** labels with exact values. A Service with only `monitoring=enabled` and a different app name will not match. PodMonitor follows the same rule against **`Pod.metadata.labels`**.

Many engineers spot one matching label and assume a match; always read the **entire** selector, not a single key.

### 13.2. `matchExpressions` for Lists and Existence Conditions

~~~yaml
spec:
  selector:
    matchExpressions:
      - key: app.kubernetes.io/component
        operator: In
        values:
          - api
          - worker
      - key: monitoring
        operator: Exists
~~~

This selects Services/Pods whose component is in `api/worker` **and** which have the `monitoring` label key. Multiple expressions in a selector combine using Kubernetes LabelSelector AND semantics; `matchLabels`, if present, also combines into the condition.

Kubernetes operators include `In`, `NotIn`, `Exists`, and `DoesNotExist`. Never confuse `Exists` with "value equals true": it only checks whether the key exists, even if its value is `"false"`.

### 13.3. Do Not Treat Kubernetes Selectors Like PromQL Matchers

Kubernetes label selector:

~~~yaml
selector:
  matchLabels:
    status: ready
~~~

differs from a PromQL label matcher:

~~~promql
up{status="ready"}
~~~

The first determines **which Kubernetes objects are selected**; the second filters **ingested time series**. A matching PromQL selector does not prove a Monitor CRD was selected; and adding `status: ready` to Service metadata does not automatically create a target label `status="ready"` in TSDB.

### 13.4. Empty Selectors and Empty `matchExpressions`

An empty label selector `{}` on `ServiceMonitor.spec.selector` can select **all Services within the target namespace scope**. Used broadly, it can accidentally scrape hundreds of Services or endpoints without a `metrics` port. On the Prometheus CR, `serviceMonitorSelector: {}` selects every Monitor **within the Monitor namespace scope**.

Conversely, `spec.selector: null` on **required** ServiceMonitor/PodMonitor fields may be rejected by API validation; do not extrapolate nil/empty semantics from the Prometheus CR to assume an omitted `Monitor.spec.selector` is valid.

### 13.5. Naming Namespace and Monitor Labels with Clear Intent

A clean convention:

~~~text
Namespace label: monitoring-scope=enabled
Monitor label:   monitoring-owner=platform
Service label:   app.kubernetes.io/name=orders-api
Pod label:       app.kubernetes.io/name=orders-api
Target label:    service=orders-api
~~~

These label names/values are **example contracts**, not mandatory Prometheus Operator standards. Platform teams must agree on who can set/edit each label, since changing a single Namespace label can **simultaneously** add or remove many Monitors.

## 14. Runbook: ServiceMonitor/PodMonitor Exists but Prometheus Shows No Targets

### 14.1. 12-Step Checklist in Strict Order

1. **Confirm CRDs and instances:** `kubectl get prometheus -A`, `kubectl get servicemonitors -A`, `kubectl get podmonitors -A`.
2. **Identify the right Prometheus CR:** read `spec.serviceMonitorSelector`/`podMonitorSelector` and namespace selectors; do not confuse with a different Prometheus instance.
3. **Compare Monitor metadata labels:** does the Monitor match the Prometheus CR's `matchLabels`/`matchExpressions`?
4. **Compare Monitor namespace:** is it permitted by the Prometheus CR's namespace selector?
5. **Check Operator reconciliation:** are there rejected resources, validation errors, events, or Operator log errors?
6. **Check generated scrape config:** did the Monitor namespace/name become a job in loaded config?
7. **Compare target namespace scope:** does `Monitor.spec.namespaceSelector` include where the Service/Pod resides?
8. **Compare target metadata labels:** ServiceMonitor matches Service labels; PodMonitor matches Pod labels.
9. **If ServiceMonitor:** does the Service have backend endpoints from `spec.selector`, and does the Service port name match `endpoints.port`?
10. **If PodMonitor:** does the Pod declare a named container port matching `podMetricsEndpoints.port`?
11. **Check K8s SD/RBAC/networking:** can Prometheus SA list/watch resources in that namespace, are EndpointSlices/Endpoints present, and are TLS/path/auth valid?
12. **Verify PromQL/TSDB:** is the target active/up, are metrics filtered/dropped, and are datasource/labels/time range right?

Record **PASS/FAIL/UNKNOWN** at each step. Modify config only at the layer where the fault is proven; avoid broadly setting `{}`/`any: true` and declaring "fixed."

### 14.2. Quick Triage Branching Table

| Observed Symptom | Next Step |
|---|---|
| Kind `ServiceMonitor` unrecognized by Kubernetes | Verify Operator/CRD installation |
| Monitor object missing in expected namespace | Check namespace/apply/GitOps |
| Monitor exists, absent from Prometheus config | Check **Prometheus Monitor selectors, namespace scope, Operator events** |
| Job in config, zero targets in Service Discovery | Check **Monitor selector, target namespace, Service/Pod metadata, EndpointSlice, RBAC** |
| Target in SD, absent from Active Targets | Check target relabelings/dropped targets/port role |
| Target Active, DOWN | Check `lastError`: network, HTTP, TLS, auth, path |
| Target UP, metric missing | Exporter content, `metricRelabelings`, query selector, scrape limits |
| Two jobs scraping 1 endpoint | Compare ServiceMonitor and PodMonitor/duplicate Monitors |
| New Monitor in another namespace missing | Check Prometheus `*MonitorNamespaceSelector` and Monitor `namespaceSelector` |
| Monitors vanished after Helm upgrade | Compare rendered Prometheus CR selectors and chart upgrade notes |

### 14.3. Recording Incident Evidence

~~~text
Prometheus CR name/namespace/version:
Operator version/controller-id:
Monitor kind/name/namespace:
Monitor metadata.labels:
Prometheus monitor selector:
Prometheus monitor namespace selector:
Monitor.spec.selector:
Monitor.spec.namespaceSelector:
Matched Services or Pods:
Port name, path and scrape interval:
Generated job present?:
Discovery target present?:
Active target health/lastError:
RBAC/EndpointSlice status:
PromQL query and datasource:
Change that introduced the issue:
Root cause and minimal fix:
~~~

Never attach Secrets, bearer tokens, full configs containing credentials, or sensitive metadata to public tickets.

### 14.4. Low-Risk Fixes by Layer

**Monitor not selected:** attach the required metadata label to the Monitor **or** update the Prometheus CR selector per approved policy. Do not edit Service labels here if the Service is correctly selected at the next layer.

**Monitor selected, Service unmatched:** update `Service.metadata.labels` or `ServiceMonitor.spec.selector` to match the contract; ensure backend routing is untouched since `metadata.labels` and `spec.selector` are separate fields.

**Service matches, zero Endpoints:** check `Service.spec.selector`, Pod readiness conditions, and `EndpointSlice`. Do not edit `ServiceMonitor.metadata.labels` since the Monitor is already selected.

**Target DOWN with HTTP 404:** fix `endpoints.path`/`podMetricsEndpoints.path` to match the real exporter. Do not widen namespace selectors.

**Target DOWN with 403:** check auth, TLS, network policy, and endpoint permissions; never strip authentication in production just to test.

**Metric missing after `metricRelabelings`:** check drop/filter rules and metric contracts, preserving `up`/scrape health visibility.

### 14.5. Separating Operator vs. Prometheus Responsibilities

- Operator does not select Monitor: fix **CR selectors/reconciliation**.
- Operator selects Monitor and generates job: fix **Service/Pod discovery, RBAC, and relabeling**.
- Prometheus has Active target that fails to scrape: fix **network/TLS/app endpoint**.
- Scrape healthy, query wrong: fix **metric labels, PromQL, relabeling/TSDB/datasource**.

Separating responsibilities avoids wasting hours debugging an exporter when the Monitor was never even selected.

## 15. Lab: Verifying Both Selector Layers with Read-Only Operations

### 15.1. Prerequisites

Lab assumptions:

- A **test** cluster with Prometheus Operator CRDs installed.
- Namespaces `monitoring` and `apps` exist.
- Prometheus CR `k8s-observability` in `monitoring`.
- Service `orders-api` and ServiceMonitor `orders-api` in `apps`.
- PodMonitor `batch-worker` selecting a test Pod in `apps`.
- Learner has **read** permissions for CRs/Services/Pods/APIs and Prometheus UI access per policy.

Resource names are **hypothetical**, not guaranteed facts about your cluster. All commands below are read-only except the optional port-forward opening a temporary local tunnel; none are run against production.

### 15.2. Step A — Compare CR Selectors

~~~bash
kubectl -n monitoring get prometheus k8s-observability -o yaml

kubectl -n apps get servicemonitor orders-api -o yaml
kubectl -n apps get podmonitor batch-worker -o yaml
~~~

Fill in:

~~~text
serviceMonitorSelector:
serviceMonitorNamespaceSelector:
podMonitorSelector:
podMonitorNamespaceSelector:
ServiceMonitor.metadata.labels:
PodMonitor.metadata.labels:
Monitor.spec.namespaceSelector:
~~~

If Prometheus selectors require `monitoring-owner: platform`, both Monitors must carry that label and live within permitted namespace scope.

### 15.3. Step B — Verify Services and Pods Match

~~~bash
kubectl -n apps get services \
  -l app.kubernetes.io/name=orders-api --show-labels

kubectl -n apps get pods \
  -l app.kubernetes.io/name=batch-worker --show-labels

kubectl -n apps get service orders-api -o yaml

kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=orders-api
~~~

Compare table:

| Object | Required Label | Required Port |
|---|---|---|
| Service orders-api | `app.kubernetes.io/name=orders-api` | `spec.ports[].name=metrics` |
| Pods orders-api | `app.kubernetes.io/name=orders-api` | `containerPort` referenced by Service `targetPort` |
| Pods batch-worker | `app.kubernetes.io/name=batch-worker` | `containers[].ports[].name=metrics` |

A Pod with the right label will not be picked by the Service if `Service.spec.selector` differs. A Service with the right label but port named `web` instead of `metrics` will not match `ServiceMonitor.endpoints.port=metrics`.

### 15.4. Step C — Check Discovery-Layer Permissions

If permitted to impersonate, test:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list endpointslices -n apps \
  --api-group=discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prometheus
~~~

If impersonation is blocked, consult the RBAC owner; do not over-privilege Prometheus recklessly. If `serviceDiscoveryRole` uses legacy Endpoints, verify permissions against the actual role in use.

### 15.5. Step D — Verify Jobs and Targets in UI/API

If a Prometheus Service exists and port-forwarding is permitted:

~~~bash
kubectl -n monitoring port-forward \
  svc/prometheus-operated 9090:9090
~~~

`prometheus-operated` is a **common example**, not guaranteed to exist. Check `kubectl -n monitoring get services` for the real Service name. Port-forward opens only a temporary local tunnel; stop with Ctrl+C.

In another terminal:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Locate the generated jobs for `ServiceMonitor/apps/orders-api` and `PodMonitor/apps/batch-worker`, then check active target health/`lastScrape`/`lastError`. Never paste full configs into public logs.

### 15.6. Step E — Query PromQL Against the Right Prometheus Instance

~~~promql
up
~~~

~~~promql
scrape_samples_scraped
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

If a stable app metric exists:

~~~promql
rate(http_requests_total[5m])
~~~

These expressions are test templates; filter `job`/`instance` by the actual labels seen on Targets rather than guessing. Notably, raw `up` is generated by the scrape engine and can remain present even when app metrics are dropped by `metricRelabelings`.

### 15.7. Step F — Answer the Lab's Three Questions

1. **Was the ServiceMonitor selected by the Prometheus CR?** Evidence is matching selectors and the job appearing in loaded config.
2. **Were the target Services/Pods discovered and scraped?** Evidence is metadata labels/Endpoints and target health.
3. **Did samples enter TSDB?** Evidence is the specific metric returned by PromQL with accurate labels/time range.

If visibility into any layer is unavailable, mark `UNKNOWN` and document missing permissions/APIs. Never conclude scraping succeeded solely from seeing a ServiceMonitor object in Kubernetes.


## 16. Real-World Scenarios and Quick Diagnostic Table

### 16.1. Scenario A — ServiceMonitor Matches Service Labels, Absent from Config

~~~yaml
# Prometheus CR in monitoring
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  # serviceMonitorNamespaceSelector: omitted

# ServiceMonitor in apps
metadata:
  labels:
    monitoring-owner: platform
~~~

The ServiceMonitor has the right label, yet lives in **namespace `apps`**, whereas Prometheus defaults to searching ServiceMonitors only in **namespace `monitoring`** when the namespace selector is null. Fix by allowing `apps` via `serviceMonitorNamespaceSelector` per policy, or placing the Monitor in `monitoring` with an appropriate target namespace selector.

This is **not a bug** in `ServiceMonitor.spec.selector`, because Prometheus has not selected the Monitor yet.

### 16.2. Scenario B — Prometheus Selects Monitor, Service Still Unmatched

~~~yaml
# ServiceMonitor.spec.selector
matchLabels:
  app.kubernetes.io/name: orders-api

# Service.metadata.labels
app.kubernetes.io/name: orders
~~~

A single difference (`orders-api` vs. `orders`) prevents the Service from matching. Update the Service metadata label or Monitor selector per contract. Never alter `Service.spec.selector` unless backend Pods are also misselected.

### 16.3. Scenario C — Service Matches, Zero Endpoints

The Service has valid `metadata.labels`, yet `spec.selector.app=orders` while Pods carry `app=checkout`. ServiceMonitor selects the Service, yet the Service has no ready backend endpoints.

**Right-layer fix:** align `Service.spec.selector`/Pod labels so the Service gets ready endpoints without breaking app routing. Do not widen `Prometheus.serviceMonitorSelector`.

### 16.4. Scenario D — Port Name Mismatch

~~~yaml
# Service.spec.ports
- name: http-metrics
  port: 9102

# ServiceMonitor.spec.endpoints
- port: metrics
~~~

Both Monitor and Service labels match, yet `metrics` is not the Service port name. Update `endpoints.port: http-metrics` or rename the Service port carefully. Do not replace with `port: "9102"` when the field expects a **name**.

### 16.5. Scenario E — PodMonitor Scrapes Without a Service

Pod `batch-worker` has matching labels and container port named `metrics`. PodMonitor has `spec.selector` and `podMetricsEndpoints.port: metrics`. No Kubernetes Service exists.

**Conclusion:** This **can be completely valid**. PodMonitor selects Pods directly; lacking a Service does not force switching to ServiceMonitor.

### 16.6. Scenario F — Monitor Selects Cross-Namespace Targets, Missing RBAC

A ServiceMonitor in `monitoring` sets `spec.namespaceSelector.matchNames: [apps]`. Generated config contains the job, yet the Prometheus ServiceAccount cannot list/watch `EndpointSlices` in `apps`.

**Right-layer fix:** verify the discovery role and grant least-privilege RBAC per approved access rules. Do not use `any: true` to bypass RBAC; label selectors do not grant Kubernetes API permissions.

### 16.7. Scenario G — Helm Values Show `{}`, Rendered CR Requires Release Label

`kube-prometheus-stack` renders:

~~~yaml
serviceMonitorSelector:
  matchLabels:
    release: observability
~~~

The Monitor carries only `team: commerce`, so it is ignored. Add the expected label to the Monitor or configure chart values **for your exact chart version**, then inspect the rendered Prometheus CR. Never copy `serviceMonitorSelectorNilUsesHelmValues` from old charts without reading upgrade notes.

### 16.8. Scenario H — Both ServiceMonitor and PodMonitor Scrape One Endpoint

Targets shows two jobs hitting the same `PodIP:9102/metrics` with different `job` labels.

**Consequences:** higher scrape traffic, sample ingestion, and cardinality; service-level aggregate queries may double-count. Review ownership, remove the redundant Monitor, and compare pre/post sample/series rates. Never rely on `sum without(job)` to "hide" duplication.

### 16.9. Scenario I — Service Exists, Target UP, Business Metric Absent

`up=1` yet `http_requests_total` is missing. Causes include exporter not emitting the metric, metric renamed, `metricRelabelings` dropping it, PromQL label mismatch, or querying a different backend.

**Not necessarily** a selector error. Fetch a permitted `/metrics` sample, compare `scrape_samples_scraped` vs. `scrape_samples_post_metric_relabeling`, and query the raw metric.

### 16.10. Scenario J — New Monitor Causes Rapid Cardinality Growth

A Monitor sets `spec.selector: {}` and `namespaceSelector.any: true`, accidentally matching dozens of Services. Operator generates broad jobs, Prometheus increases targets/samples/s, and some exporters emit `request_id` causing severe series churn.

**Lesson:** resource selectors are **capacity and security** decisions. Roll back/narrow selection via change control, fix unbounded instrumentation labels, and track `prometheus_tsdb_head_series` and creation rate instead of masking symptoms by stretching scrape intervals.

### 16.11. Symptom → Fault Layer Reference Table

| Symptom | Suspected Layer | First Check |
|---|---|---|
| Kubernetes rejects kind `ServiceMonitor` | CRD installation | `kubectl api-resources` |
| Monitor object missing | Namespace/GitOps/apply | `kubectl get servicemonitors -A` |
| Monitor absent from generated config | Prometheus selectors / Operator validation | `Prometheus.spec.*Selector`, events/logs |
| Monitor labels match, still unselected | Monitor namespace scope or chart template | `*MonitorNamespaceSelector`, rendered CR |
| Monitor selected, no Service matched | `ServiceMonitor.spec.selector` / target namespace | `kubectl get svc -l ...` |
| Service matched, no Pods | `Service.spec.selector` / Pod readiness | Pods and EndpointSlices |
| PodMonitor has no targets | `PodMonitor.spec.selector` / container port | Pod labels/ports/namespace |
| Numeric port yields zero targets | `endpoints.port`/`podMetricsEndpoints.port` semantics | Named Service/Pod port |
| Target in SD, absent from Active | Target relabel drop | `discoveredLabels` vs. `labels` |
| Target DOWN with HTTP 404 | Exporter path | `path` and web handler |
| Target DOWN with 401/403 | Auth/TLS/authorization | Scheme/secret/credentials |
| Target DOWN with timeout | NetworkPolicy, DNS, routing, timeout | Probe network from Prometheus Pod context |
| Targets missing in another namespace | Namespace selection or RBAC | `matchNames`/`any`, ServiceAccount permissions |
| Targets vanish after EndpointSlice switch | RBAC/role migration | `serviceDiscoveryRole`, permissions |
| `up=1`, metric missing | Exporter/metric relabeling/query | `/metrics`, sample counts, raw PromQL |
| Metrics appear twice | Duplicate ServiceMonitor/PodMonitor | Job/endpoint inventory |
| Unexpected surge in targets | Overly broad selector | `{}`, `any: true`, labels |
| Monitors vanish after Helm upgrade | Values→rendered CR shift | Helm history/chart notes/Prometheus CR |
| PromQL results mix clusters | Inconsistent target/external labels | `job`, `instance`, `cluster` |
| Config edited, Targets unchanged | Operator rejection/reconcile or reload failure | Events, loaded config, operator logs |
| Monitor missing from config Secret | Prometheus Monitor selection | Monitor namespace + labels + CRD |
| `kubectl auth can-i` shows unexpected denial | Wrong SA tested or missing impersonate privilege | Verify actual identity and logs |
| Metadata labels expose emails/user IDs | Cardinality/security hygiene | Review `targetLabels`/`podTargetLabels` |
| Alert vanishes after Service selector edit | Scraped metric gone | Targets, rule expressions, raw data |
| Empty query only in Grafana | Datasource/labels/query range | Compare local Prometheus API vs. backend |
| Exporter emits huge bucket series | Histogram label/bucket cardinality | TSDB status, samples per scrape |

### 16.12. Three Diagnostic Levels Never to Conflate

**Level 1 — Monitor Object Selected:** Is there a valid generated job and config?

**Level 2 — Kubernetes Target Discovered:** Are Service/Pod + endpoint present? Are `Monitor.spec.selector`, namespace, port name, and RBAC right?

**Level 3 — Metrics Scraped and Stored:** Is the target active/UP? Does `/metrics` have data? Are PromQL and labels accurate?

A solid incident note states explicitly which level failed rather than saying "Prometheus doesn't see the app."

## 17. Exercises with Answers

### Exercise A — Which Object Does the Prometheus Selector Target?

Prometheus CR specifies:

~~~yaml
serviceMonitorSelector:
  matchLabels:
    team: platform
~~~

The app's **Service** carries `team: platform`, while `ServiceMonitor.metadata.labels` only has `team: commerce`. Is the Monitor selected?

**Answer:** **No.** `serviceMonitorSelector` matches `ServiceMonitor.metadata.labels`, not `Service.metadata.labels`. Update the Monitor label or Prometheus selector per policy; never cite Service labels as proof.

### Exercise B — Right Monitor Label, Wrong Namespace

Prometheus in `monitoring` has `serviceMonitorSelector: {}` and omits `serviceMonitorNamespaceSelector`. Is a ServiceMonitor in `apps` selected by default?

**Answer:** No. An empty resource selector matches all **Monitors within namespace scope**, but an omitted/null namespace selector defaults only to Prometheus's own `monitoring` namespace.

### Exercise C — Nil vs. Empty Resource Selector

Prometheus CR has `podMonitorSelector: {}` and `podMonitorNamespaceSelector: {}`. Which PodMonitors does it select?

**Answer:** All PodMonitors in **all namespaces**, absent other restrictions. This is a broad scope requiring RBAC/admission controls and capacity checks. `podMonitorSelector: null` selects zero objects via that selector.

### Exercise D — Which Prometheus Namespace Selector Uses Labels?

To select Monitors in namespaces labeled `monitoring-scope=enabled`, which field is used?

**Answer:** `serviceMonitorNamespaceSelector.matchLabels` or `podMonitorNamespaceSelector.matchLabels` on **`Prometheus.spec`**, depending on Monitor kind. It matches `Namespace.metadata.labels`.

### Exercise E — Monitor Target Namespace by Name

A ServiceMonitor in `monitoring` needs to find a Service in `apps`. Is using:

~~~yaml
namespaceSelector:
  matchNames: [apps]
~~~

inside `ServiceMonitor.spec` appropriate?

**Answer:** Yes. Meanwhile, Prometheus `serviceMonitorNamespaceSelector` determines whether Prometheus selects the **ServiceMonitor in `monitoring`**, not the Service in `apps`.

### Exercise F — Which Labels Does ServiceMonitor Select?

ServiceMonitor has `spec.selector.matchLabels.app=api`. Service has `metadata.labels.app=web`, while Pod has `metadata.labels.app=api`. Does the Monitor select the Service?

**Answer:** No. ServiceMonitor selects **`Service.metadata.labels`**, not Pods. Pod labels apply to `Service.spec.selector` and backend endpoints.

### Exercise G — What Does the Service Selector Control?

`Service.metadata.labels` matches the ServiceMonitor, while `Service.spec.selector` matches zero Pods. What happens?

**Answer:** The Monitor can be selected, yet the Service has no ready backend endpoints, so no usable scrape targets are created. Fix Service-to-Pod selection/EndpointSlices, not Monitor metadata labels.

### Exercise H — Service Port Name vs. Number

Service has `ports: [{name: web-metrics, port: 9102}]`. Is ServiceMonitor `endpoints.port: "9102"` semantically right?

**Answer:** No. `ServiceMonitor.endpoints.port` references the **Service port name**, which must be `web-metrics`. `"9102"` is still a string, but it does not match the declared port name.

### Exercise I — Where Does PodMonitor Look Up Port Names?

A Pod has containerPort `9187` named `metrics`. Does PodMonitor `podMetricsEndpoints.port: metrics` look up a Service port name or a Pod/container port name?

**Answer:** The port name declared on the **Pod/container**. PodMonitor does not require a Kubernetes Service.

### Exercise J — Is a Service Required for PodMonitor?

A batch worker Pod has no Service, exposes metrics on a named container port, and has matching labels. Can PodMonitor create a scrape target?

**Answer:** Yes, provided namespace, discovery, RBAC, networking, and endpoint config are right. That is PodMonitor's purpose.

### Exercise K — Empty Monitor `namespaceSelector`

A PodMonitor in `apps` declares `namespaceSelector: {}` while target Pods sit in `payments`. Does it automatically select cluster-wide?

**Answer:** Not by default. Under the Monitor's `NamespaceSelector` CRD schema, selecting all namespaces uses `any: true`; omitting it or setting `{}` without `any: true` should not be assumed to enable all namespaces. Use `matchNames: [payments]` to scope explicitly.

### Exercise L — Multiple `matchLabels`

A Monitor selector requires both `app=api` and `monitoring=enabled`. The Service only has `app=api`. Does it match?

**Answer:** No, because `matchLabels` conditions combine with **AND**.

### Exercise M — `matchExpressions` `Exists`

A Monitor selector has:

~~~yaml
matchExpressions:
  - key: monitoring
    operator: Exists
~~~

A Service has `monitoring: "false"`. Does it match?

**Answer:** Yes. `Exists` only checks whether **the key exists**, not whether the string `"false"` evaluates as boolean false.

### Exercise N — Helm Chart Renders Differently from Values

Helm values show `serviceMonitorSelector: {}`, yet the live Prometheus CR has `matchLabels.release=monitoring-stack`. The Monitor lacks `release`. Which layer is blocking?

**Answer:** **Prometheus CR selecting the Monitor**, caused by chart templates/rendered selectors. Inspect chart version/upgrade notes and the live CR, not only raw Helm values.

### Exercise O — Are Annotations Alone Enough?

A Service has annotation `prometheus.io/scrape: "true"` with no Monitor or scrape config reading annotations. Must Prometheus Operator automatically scrape it?

**Answer:** No. Annotations only work when an active discovery/relabeling configuration uses them. Operator does not automatically turn annotations into ServiceMonitors.

### Exercise P — Missing RBAC, Valid Selectors

The generated scrape job exists and the Service matches, yet Prometheus SA cannot list/watch EndpointSlices in `apps`. Will setting `ServiceMonitor.spec.selector: {}` fix it?

**Answer:** No. Check the discovery role and permissions of the Prometheus ServiceAccount; label selectors do not grant Kubernetes API permissions.

### Exercise Q — Target Active but DOWN

Targets shows `orders-api:9102` with `lastError: server returned HTTP status 404`. Does this prove `serviceMonitorSelector` failed to match?

**Answer:** No. Since the target is active, the discovery pipeline already generated it. The error lies in the HTTP path/handler or proxy; check `endpoints.path` and the exporter.

### Exercise R — Target UP, Missing Metric

`up=1`, `scrape_samples_scraped=500`, and `scrape_samples_post_metric_relabeling=300`. What should be investigated?

**Answer:** Some samples were dropped by metric relabeling/filtering; check `metricRelabelings` and metric names/labels. A drop is not always a bug if intentional filtering is configured.

### Exercise S — Duplicate Scrape

Both a ServiceMonitor and a PodMonitor scrape the same application endpoint, producing two jobs. What can happen to `sum(rate(requests_total[5m]))`?

**Answer:** It can semantically double-count when aggregating both copies of the same underlying data. Establish single ownership/deduplicate Monitors rather than dividing by 2—dividing breaks whenever one source disappears.

### Exercise T — Do Monitor Metadata Labels Automatically Enter Series?

ServiceMonitor has `metadata.labels.team=commerce`. Are all `http_requests_total` samples guaranteed to have `team=commerce`?

**Answer:** No. Monitor labels serve Monitor selection; target metric labels depend on target relabeling/`targetLabels`/`podTargetLabels`/exporter output. Query raw series and inspect actual config.

### Exercise U — EndpointSlice Role Migration

After switching to `serviceDiscoveryRole: EndpointSlice`, targets vanish while the Service and Monitor remain valid. What should be checked?

**Answer:** Whether the Prometheus SA has `get/list/watch endpointslices.discovery.k8s.io`, whether Operator/Prometheus versions support the role, whether EndpointSlices exist, and whether generated config uses that role.

### Exercise V — Is Opening All Namespaces Harmless?

A team sets `serviceMonitorNamespaceSelector: {}` and `serviceMonitorSelector: {}` "for convenience," after which samples/s and series created/s jump sharply. Why?

**Answer:** It opens scope to many Monitors/targets, potentially introducing duplicate scrapes and high-cardinality exporters; this is a **cost and security** change, not a simple label fix. Narrow scope and audit targets.

### Exercise W — Three Verification Levels

A ServiceMonitor object exists in Kubernetes. No generated job, no target, and no sample exist yet. Which layer should be investigated first?

**Answer:** Whether the Monitor **is selected by the Prometheus CR and reconciled by Operator**: Monitor metadata labels, Prometheus CR monitor namespace selector, chart rendering, and validation/events. Do not jump straight to debugging exporter networking.

### Exercise X — Two Different Monitors in the Same Namespace

Prometheus sets `serviceMonitorSelector.matchLabels.team=platform` and `podMonitorSelector.matchLabels.team=platform`. A PodMonitor has `metadata.labels.team=commerce`; a ServiceMonitor has `metadata.labels.team=platform`. Which is selected?

**Answer:** Only the ServiceMonitor matches within permitted namespaces. The two selectors are **independent per CRD type**; matching a ServiceMonitor never implies selecting a PodMonitor.


## 18. Production Checklist: ServiceMonitor, PodMonitor, and Label Selectors

### 18.1. Operator and CRD Structure

- [ ] Prometheus Operator/CRDs are compatible with running Prometheus and Kubernetes versions.
- [ ] Know **which Prometheus CR** manages scrape jobs for the system under inspection.
- [ ] Distinguish Operator controller from Prometheus Server actually scraping targets.
- [ ] Clear ownership exists for each ServiceMonitor/PodMonitor and its containing namespace.
- [ ] Distinct naming conventions exist for Monitor selection labels, target labels, and metric labels.
- [ ] Change review enforced for selector scope changes.
- [ ] Dashboards or external monitors track Operator reconciliation/failed resources.
- [ ] Never assume `prometheus.io/scrape` annotations trigger scraping in every setup.

### 18.2. Prometheus Selecting Monitors

- [ ] `serviceMonitorSelector` matches `ServiceMonitor.metadata.labels`, not Service labels.
- [ ] `podMonitorSelector` matches `PodMonitor.metadata.labels`, not Pod labels.
- [ ] `serviceMonitorNamespaceSelector`/`podMonitorNamespaceSelector` permits namespaces **containing Monitors**.
- [ ] Understand `null` vs. `{}` for resource selectors.
- [ ] Understand null Prometheus namespace selector defaults to Prometheus CR's namespace, while `{}` selects all namespaces.
- [ ] Check remaining selectors so all-nil resource selectors do not accidentally trigger unmanaged configuration mode.
- [ ] When using Helm/kube-prometheus-stack, verify the **actual rendered Prometheus CR**, not just raw values.
- [ ] Never copy `*SelectorNilUsesHelmValues` chart values across versions without checking upgrade notes.
- [ ] Runbooks explain why team Monitors might be skipped due to release/ownership labels.
- [ ] Permissions to modify Monitor metadata labels/namespace labels are controlled via RBAC/admission.

### 18.3. Monitor Selecting Services or Pods

- [ ] `ServiceMonitor.spec.selector` matches **`Service.metadata.labels`**.
- [ ] `PodMonitor.spec.selector` matches **`Pod.metadata.labels`**.
- [ ] `Service.spec.selector` matches backend Pods independently of the ServiceMonitor selector.
- [ ] Verified `matchLabels` uses AND logic and `matchExpressions` follows Kubernetes LabelSelector semantics.
- [ ] `Monitor.spec.namespaceSelector` understood for `matchNames`, `any: true`, and same-namespace default.
- [ ] Never confuse `Monitor.spec.namespaceSelector` with `Prometheus.spec.*MonitorNamespaceSelector`.
- [ ] Real Services/Pods exist in namespaces permitted by the selector.
- [ ] EndpointSlice/Endpoints reflect valid Service backends and readiness.
- [ ] `ServiceMonitor.endpoints[].port` is the **Service port name**, not a port number.
- [ ] `PodMonitor.podMetricsEndpoints[].port` is the **Pod/container port name** per approved examples.
- [ ] `path`, `scheme`, `interval`, `scrapeTimeout`, TLS/auth match the real exporter.
- [ ] If using `targetPort`/`portNumber` or EndpointSlice role, verify support/deprecation in your CRD version.

### 18.4. Permissions, Networking, and Security

- [ ] Operator SA has permissions to read Monitor CRs and reconcile the intended namespaces/`controller-id`.
- [ ] Prometheus SA has `get/list/watch` on Services/Pods/EndpointSlices/Namespaces per discovery role.
- [ ] `kubectl auth can-i` tests use the **exact ServiceAccount**; remember `--as` requires impersonation rights.
- [ ] NetworkPolicy/firewall/service mesh permits Prometheus to reach target Pod IP:port.
- [ ] Credentials/certificates managed via Secrets/identities and excluded from public logs.
- [ ] Cross-namespace Monitors cannot bypass RBAC or tenant isolation.
- [ ] Never open `serviceMonitorSelector: {}`/`namespaceSelector.any: true` without blast-radius review.
- [ ] Quotas/monitoring track targets, samples, label cardinality, and series churn.
- [ ] Never copy sensitive labels, user IDs, or dynamic IDs onto all series via `targetLabels`/`podTargetLabels`.
- [ ] `Monitor.spec.relabelings` do not drop unique labels distinguishing targets.

### 18.5. Discovery, Scraping, and Querying

- [ ] Monitor appears in generated/loaded config of the intended Prometheus instance.
- [ ] Operator logs/events show no rejected Monitor resources.
- [ ] Service Discovery UI discovers expected Services/Pods, or relabel drops are accounted for.
- [ ] `/api/v1/targets` lists active targets with expected health/`lastScrape`/`lastError`.
- [ ] `up` is treated as scrape status, not a guarantee all business metrics are present.
- [ ] `scrape_samples_scraped`/`scrape_samples_post_metric_relabeling` checked when metrics are missing.
- [ ] Raw PromQL queries use observed labels rather than guessing `job`/`instance`.
- [ ] Grafana/remote backends use the right datasource, time window, and label selectors.
- [ ] No unintended duplicate ServiceMonitor/PodMonitor scrapes on the same endpoint.
- [ ] When adding a Monitor, measure new targets/samples/series to catch ingestion spikes.
- [ ] When changing selectors, maintain a baseline and rollback plan to avoid breaking alerts/SLIs.

### 18.6. Deployment and Verification Workflow

- [ ] Manifests validated against OpenAPI schema of the running CRD version.
- [ ] Tested in staging or a lab namespace with RBAC/networking matching target environments.
- [ ] Checked both `Service.metadata.labels` **and** `Service.spec.selector`; never conflated.
- [ ] Checked Pod metadata labels and named container ports for PodMonitors.
- [ ] Checked rendered charts and live Prometheus CR after Helm rollouts.
- [ ] Audited all Monitor CRs within namespace scope, not just same-named ones.
- [ ] Namespace selector expansions treated as security/capacity changes.
- [ ] When failures occur, follow the layered runbook recording PASS/FAIL/UNKNOWN per step.
- [ ] Confirm end-to-end scraping only after seeing new raw series/metrics and valid sample freshness.
- [ ] Documented team owner, root cause, and label contracts to prevent recurrence.

**Summary:** When a ServiceMonitor or PodMonitor yields no targets, trace **three layers**: (1) Prometheus CR selects **Monitor metadata labels + namespace**, (2) Monitor selects **Service/Pod metadata labels + target namespace + named port** and Kubernetes SD/EndpointSlice/RBAC resolves endpoints, (3) Prometheus scrapes HTTP and stores queryable samples. Fix the exact failing layer, keep selector scope bounded, and verify actual ingestion before marking complete.

## 19. References

1. [Prometheus Operator — Design: ServiceMonitor, PodMonitor, and resource selectors](https://prometheus-operator.dev/docs/getting-started/design/)
2. [Prometheus Operator — Getting Started: ServiceMonitor, PodMonitor, and Prometheus selector examples](https://prometheus-operator.dev/docs/developer/getting-started/)
3. [Prometheus Operator — API reference: PrometheusSpec, ServiceMonitorSpec, PodMonitorSpec, and namespace selectors](https://prometheus-operator.dev/docs/api-reference/api/)
4. [Prometheus Operator — Troubleshooting: Monitor selection, port names, generated config, EndpointSlice](https://prometheus-operator.dev/docs/platform/troubleshooting/)
5. [Prometheus Operator — Running Exporters: relabeling, PodMonitor/ServiceMonitor examples](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/user-guides/running-exporters.md)
6. [Prometheus Operator — RBAC configuration](https://prometheus-operator.dev/docs/platform/rbac/)
7. [Prometheus Community — kube-prometheus-stack README](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/README.md)
8. [Prometheus Community — kube-prometheus-stack UPGRADE, selector changes](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/UPGRADE.md)
9. [Kubernetes — Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)
10. [Kubernetes — Service: metadata labels, spec.selector, named ports](https://kubernetes.io/docs/concepts/services-networking/service/)
11. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
12. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
13. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
14. [Prometheus — Configuration: scraping, target/metric relabeling, and sample limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
15. [Prometheus — HTTP API: targets, status/config, and querying](https://prometheus.io/docs/prometheus/latest/querying/api/)
16. [Prometheus — Data model: time series label identity](https://prometheus.io/docs/concepts/data_model/)
17. [Prometheus — Best practices for metric and label naming](https://prometheus.io/docs/practices/naming/)
18. [Prometheus — Querying basics: vector selectors and lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
19. [Prometheus — Storage: TSDB cardinality, WAL, and local ingestion cost](https://prometheus.io/docs/prometheus/latest/storage/)

**Version Note:** This lesson was compiled against Prometheus Operator/CRD, Kubernetes, and kube-prometheus-stack documentation referenced as of December 6, 2026. Details such as `serviceDiscoveryRole`, `portNumber`/`targetPort`, Helm chart selector behavior, and generated scrape job names depend on Operator/chart/Prometheus versions. In practice, prioritize **cluster CRD OpenAPI schemas, rendered Helm manifests, loaded config, and live endpoints/labels**. Commands and manifests in this lesson are illustrative for lab environments; no changes were executed against any Kubernetes cluster or production system while authoring this lesson.
