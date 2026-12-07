# Prometheus Operator and the Prometheus Resource

## 1. Why Is Prometheus Operator Needed on Kubernetes?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus handles the time-series metric collection lifecycle: service discovery, scraping, target/metric relabeling, TSDB, PromQL queries, recording/alerting rules, Grafana integration, and performance/cardinality troubleshooting. When deployed on Kubernetes, workloads and endpoints change constantly as Pods are created/deleted, replicas scale, Services update endpoints, and nodes are replaced.

You can manually write a `Deployment` or `StatefulSet` alongside a `prometheus.yml` file to run Prometheus. However, manual operations raise a series of challenges:

- When adding an application to scrape, who updates `scrape_configs` and reloads Prometheus?
- When changing replica counts, CPU/RAM resources, or PVCs, who ensures the workload and actual configuration stay synchronized?
- When a rollout replaces Pods, does data remain on disk?
- How do you separate monitoring scopes across teams/namespaces without granting direct edit access to the entire config file?
- When monitoring changes via GitOps, how do you detect and reconcile drift between desired state and running state?

**Prometheus Operator** is a Kubernetes controller that deploys and manages Prometheus declaratively. Instead of manually editing StatefulSets, config Secrets, and command-line flags for every change, operators create a Kubernetes **`Prometheus`** resource and related monitoring resources. The Operator watches them, generates configuration, and orchestrates the corresponding Kubernetes objects.

For example, declaring `spec.replicas: 2` on a `Prometheus` custom resource is not an imperative command to launch two processes directly in YAML: it is the **desired state** that the Operator reconciles against the cluster and applies updates for.

> **Lesson Focus:** accurately understand the lifecycle of the **Prometheus custom resource (CR)** managed by Prometheus Operator, including selectors, namespaces, StatefulSets, storage, configuration, security, upgrades, and troubleshooting. This is not a copy-paste guide to installing a specific chart and assuming the system is production-ready.

### 1.1. Learning Objectives

After this lesson in the **Kubernetes** chapter, you will be able to:

1. Distinguish **Prometheus binary/server**, **Prometheus Operator controller**, **Prometheus CRD**, and **Prometheus custom resource**.
2. Explain the reconciliation loop from `Prometheus.spec` to StatefulSets, Pods, Secrets, and Prometheus configuration.
3. Read and design a `Prometheus` resource with `replicas`, `resources`, `storage`, `retention`, `scrapeInterval`, and `evaluationInterval`.
4. Understand the relationships among `Prometheus`, `ServiceMonitor`, `PodMonitor`, `Probe`, `ScrapeConfig`, and `PrometheusRule`.
5. Explain **two selector layers**: which monitors Prometheus selects, and which Services/Pods each monitor selects; distinguish *monitor namespace selectors* from *target namespace selectors*.
6. Avoid pitfalls between **`null` and `{}` selectors**, and not assume every Helm chart selects monitors identically.
7. Verify Operator-generated configuration, confirm targets are actually `UP`, rules are loaded, PVCs are bound, and data persists across restarts.
8. Diagnose RBAC errors, Service port mismatches, selector mismatches, Pod Pending, OOMKilled, disk full, and manual edits overwritten by Operator.
9. Apply this knowledge to review GitOps/Helm changes and build evidence-based acceptance criteria.

**Scope of application:** manifests use the `monitoring.coreos.com/v1` API of Prometheus Operator, with examples using `namespace=monitoring` and `namespace=apps`. Object names, StorageClasses, versions, and labels are **lab examples**; verify the actual CRD/Operator version and access permissions before applying to production.

## 2. Four Concepts You Must Distinguish

| Concept | Nature | Example | Who Handles It |
| --- | --- | --- | --- |
| **Prometheus server** | Process running the Prometheus binary, storing TSDB and executing PromQL | Container `prometheus` inside a Pod | Kubernetes runs the container; Prometheus executes internally |
| **Prometheus Operator** | Kubernetes controller watching custom resources and orchestrating objects | Operator Deployment | Operator performs reconciliation |
| **Prometheus CRD** | API/schema definition for the `Prometheus` resource kind | `prometheuses.monitoring.coreos.com` | Kubernetes API server and CRD mechanism |
| **Prometheus CR** | A declarative **instance** matching the CRD | `kind: Prometheus, metadata.name: observability` | Operator observes and deploys |

### 2.1. A CRD Is Not a Prometheus Instance

Installing the CRD:

```text
prometheuses.monitoring.coreos.com
```

only teaches Kubernetes to recognize and store `kind: Prometheus` objects. It **does not automatically create a Prometheus Pod**. To get a workload, you need a valid Prometheus CR and **a running Operator with permissions to watch/reconcile the namespace containing that CR**.

### 2.2. A CR Is Not a `prometheus.yml` File

A CR follows Kubernetes resource structure:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  replicas: 2
  scrapeInterval: 30s
```

Whereas native Prometheus config looks like:

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: application
    static_configs:
      - targets: ['app:8080']
```

**You cannot copy a raw `prometheus.yml` file into the CR `spec` and expect Kubernetes to accept it.** The Operator defines its own schema and translates CR fields alongside ServiceMonitor/PodMonitor/PrometheusRule into the appropriate configuration.

### 2.3. Operator Does Not Replace the Prometheus Engine

Operator does not execute PromQL for Prometheus, store TSDB for Prometheus, or compute rates and alerts itself. It manages the **Kubernetes lifecycle and configuration**. Questions like "why is `rate()` wrong," "how many active series exist," or "query exceeded max samples" still belong to the Prometheus engine/TSDB and PromQL expressions.

### 2.4. Operator Differs from kube-prometheus-stack

A **Helm chart** like `kube-prometheus-stack` packages Operator, CRDs, Prometheus, Alertmanager, Grafana, node exporter, kube-state-metrics, and a preset collection of ServiceMonitors/PrometheusRules. However:

- Prometheus Operator is the **controller**.
- Helm is a **manifest packaging/release tool**.
- The `Prometheus` custom resource is the **effective configuration object** created in the cluster.
- Labels and selector defaults generated by Helm templates may differ from a handwritten CR file.

**Do not edit an Operator-managed StatefulSet for long-term configuration changes**, and do not assume Helm values are right without verifying the final rendered/applied CR.

## 3. Reconciliation Loop: From Desired State to Workload

A system includes:

```mermaid
flowchart TD
    G["Git / Helm / kubectl<br/>Prometheus CR"] --> API["Kubernetes API server"]
    API --> OP["Prometheus Operator<br/>watch + reconcile"]
    SM["ServiceMonitor / PodMonitor<br/>Probe / ScrapeConfig"] --> OP
    RULE["PrometheusRule"] --> OP
    OP --> STS["StatefulSet(s)<br/>per shard"]
    OP --> SEC["Secret/Config<br/>Prometheus config"]
    OP --> SRV["Managed Services / objects"]
    STS --> POD["Prometheus Pod(s)<br/>with PVC"]
    SEC --> POD
    POD --> RL["Config reloader sidecar<br/>when config changes"]
    RL --> PROM["Prometheus server<br/>scrape, TSDB, PromQL, rules"]
```

**Note:** the diagram shows functional flow; exact resource names, init containers/sidecars, services, and controller implementation vary by version/options. Per official API docs, Operator creates **one StatefulSet per shard** of the Prometheus resource (default one shard) and continuously manages scrape/rule configuration alongside reload sidecars.

### 3.1. Reconciliation Steps

1. **Receive declaration:** API server stores `Prometheus/observability` CR according to the installed CRD schema.
2. **Observe:** Operator watching that namespace/CR receives an event or resync.
3. **Compute desired state:** from `spec.replicas/shards/image/resources/storage`, plus selected ServiceMonitors/PodMonitors/Rules.
4. **Create/update Kubernetes workloads:** StatefulSet(s), Pods via StatefulSet, Secrets/Config, and related objects.
5. **Configure Prometheus:** Operator generates Prometheus config and rule files; the reloader triggers a reload when appropriate.
6. **Evaluate actual state:** if a managed object drifts from spec, Operator may reconcile it back depending on the change type and permissions.

Changing a field like `spec.replicas: 1 → 2` does not create a new Deployment. Operator reconciles the StatefulSet so Pod count matches the spec and shard topology.

### 3.2. Desired State Is Not a One-Off Script

The Operator model differs from:

```text
kubectl edit statefulset ...
```

Directly editing the StatefulSet may have a temporary effect, but **it will be overwritten by Operator** on the next reconcile. Operational rule:

> When changing Prometheus configuration managed by Operator, change the **Prometheus CR or the GitOps/Helm source that generates that CR**, rather than hand-editing Pods/StatefulSets as the source of truth.

In a GitOps-managed cluster, directly editing a CR via `kubectl edit prometheus` can also be overwritten by Argo CD/Flux/Helm reconciliation. Always locate the **authoritative configuration source**.

### 3.3. Three State Planes to Compare

| Plane | Data to Check | Example |
| --- | --- | --- |
| **Desired** | Intended CR content from Git/Helm/manifest | `spec.replicas: 2`, `retention: 15d` |
| **Kubernetes actual** | StatefulSet, Pods, PVC, Service, Secret, conditions | StatefulSet 2/2? Pod Running? PVC Bound? |
| **Prometheus runtime** | Targets, config status, rule load, TSDB/API | Query `up` returns data? Rule groups loaded? |

A syntactically valid CR **does not prove** scrape sources are UP. A Running Pod **does not prove** Prometheus has loaded all rules. An UP target **does not prove** disk and retention will meet SLOs.

## 4. The `Prometheus` Resource: Annotated Sample Manifest

The example below uses `Prometheus/observability` in namespace `monitoring`. It illustrates a **governance structure**, not a complete production manifest or any specific Helm release.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
  labels:
    app.kubernetes.io/name: prometheus
spec:
  serviceAccountName: prometheus-observability

  replicas: 2
  shards: 1

  scrapeInterval: 30s
  scrapeTimeout: 10s
  evaluationInterval: 30s

  serviceMonitorSelector:
    matchLabels:
      monitoring-team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled

  podMonitorSelector:
    matchLabels:
      monitoring-team: platform
  podMonitorNamespaceSelector:
    matchLabels:
      observability: enabled

  ruleSelector:
    matchLabels:
      monitoring-team: platform
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled

  externalLabels:
    cluster: test-east
    environment: lab

  resources:
    requests:
      cpu: 500m
      memory: 2Gi
    limits:
      memory: 4Gi

  retention: 15d
  retentionSize: 80GB

  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: standard
        resources:
          requests:
            storage: 100Gi
```

**Prerequisites before testing:** namespace `monitoring`, the ServiceAccount, and StorageClass `standard` must actually exist; target namespaces need label `observability=enabled`, and monitors/rules need label `monitoring-team=platform`. Names, CPU/RAM quotas, disk capacities, and retention values are **simulated values**.

### 4.1. Understanding Each Spec Field Group

| Field | Function | Warning |
| --- | --- | --- |
| `serviceAccountName` | Kubernetes identity of Prometheus Pods | Missing SA/RBAC can break target discovery |
| `replicas` | Number of Pod replicas **per shard** | Two HA replicas scrape the same targets; does not double real traffic |
| `shards` | Splits target set across multiple shards | Different from HA; increasing shards does not give full HA per target |
| `scrapeInterval` | Default scrape period | Do not set lower than exporter/backend capacity |
| `scrapeTimeout` | Default scrape deadline | Must be valid relative to interval |
| `evaluationInterval` | Default rule evaluation period | Close enough to detection SLO without overloading |
| `serviceMonitorSelector` | Selects **ServiceMonitor objects** by labels | `{}` differs from `null`; mismatched label = monitor not selected |
| `serviceMonitorNamespaceSelector` | Selects **namespaces containing ServiceMonitor objects** | Distinct from the namespace containing the target Service |
| `podMonitorSelector` | Selects **PodMonitor objects** | Does not select Pods directly in this field |
| `podMonitorNamespaceSelector` | Namespaces containing PodMonitor objects | RBAC is still required to discover targets |
| `ruleSelector`/`ruleNamespaceSelector` | Selects PrometheusRule objects/namespaces | Unmatched rules will not be loaded |
| `externalLabels` | External labels attached when communicating with external systems | Preserve `cluster/replica` identity for remote write/Thanos |
| `resources` | Requests/limits for the Prometheus container | Too-low memory causes OOMKilled; not a target sample limit |
| `retention` | Time limit for keeping TSDB data | Not a hard guarantee that 15 days of data always exist |
| `retentionSize` | TSDB retention size limit | Does not replace PVC capacity; needs WAL/compaction headroom |
| `storage.volumeClaimTemplate` | PVC template per Pod/replica | If omitted, Operator may fall back to `emptyDir` |

### 4.2. Scope Limits and Responsibilities

The manifest does not yet define:

- RBAC permissions for the Operator and Prometheus ServiceAccount.
- NetworkPolicy/TLS/auth for scraping and querying.
- Pod placement, tolerations, anti-affinity, PodDisruptionBudget, and zone spread.
- Alertmanager endpoints, remote write configuration, and credential Secrets.
- Actual `ServiceMonitor`/`PodMonitor`/`PrometheusRule` sets.
- Prometheus version/image, operator compatibility matrix, and upgrade/rollback.
- SLOs, cardinality budgets, disk-full alerts, backups, and long-term strategy.

All of these must be designed for production; **do not assume a sample CR gives complete monitoring merely because `kubectl apply` succeeded**.

### 4.3. Verify API Schema Instead of Guessing Fields

On a cluster with read-only access:

```bash
kubectl get crd prometheuses.monitoring.coreos.com
kubectl explain prometheus.spec
kubectl explain prometheus.spec.storage
kubectl explain prometheus.spec.serviceMonitorSelector
```

API reference docs are general; the CRD **installed in your cluster** determines accepted fields and validation. If a newer field is absent from an older CRD, Kubernetes may reject or prune it based on schema validation; never claim a patch took effect without reading back the CR.

## 5. Which Monitors Does Prometheus Select? Two Selector Layers and Namespaces

This is the most common source of **"ServiceMonitor was applied but Targets shows nothing."** Kubernetes/Operator evaluates **two distinct selection steps**:

1. **Prometheus CR selects ServiceMonitor objects** via `spec.serviceMonitorSelector` and `spec.serviceMonitorNamespaceSelector`.
2. **Each selected ServiceMonitor selects Kubernetes Services/endpoints** via `ServiceMonitor.spec.selector` and `ServiceMonitor.spec.namespaceSelector`.

```mermaid
flowchart TD
    PR["Prometheus CR<br/>namespace=monitoring"] --> SEL["Select ServiceMonitor objects<br/>labels + namespace labels"]
    SEL --> SM["ServiceMonitor CR<br/>namespace=apps"]
    SM --> SSEL["ServiceMonitor.spec.selector<br/>+ namespaceSelector"]
    SSEL --> SVC["Kubernetes Service<br/>namespace=apps, app=checkout"]
    SVC --> EPS["EndpointSlice/Endpoints<br/>Pod IP : named port"]
    EPS --> PROM["Prometheus scrape<br/>HTTP /metrics"]
```

If either layer fails to match or lacks Kubernetes discovery permissions, the target may **not appear at all**—not even as `DOWN`.

### 5.1. Prometheus Selects ServiceMonitors by Object Labels

From the section 4 manifest:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
```

This means:

- The ServiceMonitor **must carry metadata label** `monitoring-team: platform`.
- The namespace **containing the ServiceMonitor object** must carry metadata label `observability: enabled`.
- Neither the Pod nor the Service needs `monitoring-team: platform`, unless `ServiceMonitor.spec.selector` itself looks for it.
- The Kubernetes namespace containing the **target Service** also depends on `ServiceMonitor.spec.namespaceSelector`.

Example object that matches:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

For Prometheus in `monitoring` to select a ServiceMonitor in `apps`, **namespace `apps` itself** needs label `observability: enabled` per the illustrative config. And the ServiceMonitor must be visible within the Operator's configured watch scope.

### 5.2. ServiceMonitor Selects a Service, Not a Deployment

Suppose the application has a Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: apps
  labels:
    app: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - name: metrics
      port: 8080
      targetPort: metrics
```

ServiceMonitor:

```yaml
spec:
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
```

**Selection chain:**

1. `ServiceMonitor.spec.selector.matchLabels.app` matches the **Service object's labels**, not Deployment labels.
2. `Service.spec.selector.app` selects **Pod labels** to build EndpointSlices/Endpoints.
3. `ServiceMonitor.spec.endpoints[].port` must reference the **Service port name** `metrics`, not an arbitrary container port number.
4. Kubernetes and Prometheus discovery resolve the Pod endpoint addresses to scrape.

If the Pod opens container port 8080 but the Service names the port `http-metrics`, a ServiceMonitor specifying `port: metrics` will fail to match the port even if every Pod is Running.

### 5.3. Three Namespaces to Distinguish

| Namespace | What It Contains | Relevant Selector |
| --- | --- | --- |
| `monitoring` | Prometheus CR and Prometheus Pods | Prometheus `metadata.namespace` |
| `apps` | ServiceMonitor object | `Prometheus.spec.serviceMonitorNamespaceSelector` |
| `apps` or another namespace | Kubernetes Service/Pod being scraped | `ServiceMonitor.spec.namespaceSelector` |

In the example both the monitor object and Service live in `apps`, though they **do not have to** share a namespace: a ServiceMonitor in `monitoring` can select Services in `apps` when namespace selectors and RBAC allow it.

### 5.4. `null` and `{}` Have Different Behaviors

In the current Prometheus Operator API:

| Field | `null`/Omitted | `{}` (Empty Selector) | Specific Selector |
| --- | --- | --- | --- |
| `serviceMonitorSelector` | Matches no ServiceMonitor objects via that selector | Matches **all** ServiceMonitors in allowed namespaces | Matches declared labels |
| `serviceMonitorNamespaceSelector` | Only the Prometheus CR's namespace | Matches **all namespaces** | Matches namespaces by labels |
| `podMonitorSelector` | Matches no PodMonitor objects via that selector | Matches all PodMonitors in allowed namespaces | Matches object labels |
| `podMonitorNamespaceSelector` | Only the Prometheus CR's namespace | Matches all namespaces | Matches namespace labels |
| `ruleSelector` | Selects no PrometheusRule objects via that selector | Matches all PrometheusRules in allowed namespaces | Matches object labels |
| `ruleNamespaceSelector` | Only the Prometheus CR's namespace | Matches all namespaces | Matches namespace labels |

**Special case:** if **all** of `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector`, and `scrapeConfigSelector` are `null`, the CR can enter **unmanaged Prometheus configuration mode**, where the user supplies a raw config Secret. That approach **is deprecated** in the current API; do not trigger it accidentally by deleting all selectors. To let Operator manage config normally, declare appropriate selectors and use supported extension mechanisms as needed.

Do not conclude from "nil selects none" that **every all-nil case** merely creates an automatic Prometheus with zero targets: it triggers the unmanaged mode noted above.

### 5.5. Helm Charts Can Alter the Final Result

When using `kube-prometheus-stack`, a Helm values key like:

```yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector: {}
```

may be interpreted by chart templates alongside release label selection flags, such as "nil uses Helm values" behavior in certain chart versions. Therefore:

1. Check the actual chart version and values.
2. Inspect the **rendered Prometheus CR** stored in Kubernetes, not just a Helm values snippet.
3. Inspect the ServiceMonitor and namespace labels.
4. Do not equate `{}` in Helm values with the final CR if the chart template substitutes a different selector.

### 5.6. ServiceMonitor Exists but No Target Appears: Triage Immediately

| State | Likely Issue |
| --- | --- |
| Absent from generated Prometheus config | Prometheus CR does not select ServiceMonitor, namespace selector mismatch, Operator/RBAC |
| Scrape job generated, but no target appears | Service labels, namespaceSelector, Service port, EndpointSlice/Endpoints, discovery RBAC |
| Target appears but `DOWN` | HTTP/network/TLS/auth/timeout/exporter returning error |
| Target `UP` but expected metric empty | Exporter not emitting metric, `metricRelabelings`, PromQL selector, staleness |

A Kubernetes object named `ServiceMonitor` existing in the API server **does not prove** Operator selected it.

## 6. Prometheus-Related CRDs and Their Roles

Operator manages multiple custom resources, **not all interchangeable**.

| Resource Kind | What Question Does It Answer? | Creates a Prometheus Instance? |
| --- | --- | --- |
| `Prometheus` | Where to run Prometheus, with which replicas/storage/limits/selectors? | **Yes**, via Operator |
| `ServiceMonitor` | Which Kubernetes Services and endpoints to scrape? | No |
| `PodMonitor` | Which Pods and pod metrics endpoints to scrape? | No |
| `Probe` | Which targets to blackbox-probe via a prober? | No |
| `ScrapeConfig` | Declarative scrape config via CRD for supported cases? | No |
| `PrometheusRule` | Which recording/alerting rules to define? | No |
| `Alertmanager` | How to deploy an Alertmanager cluster? | Creates Alertmanager, **not** Prometheus |
| `AlertmanagerConfig` | Routing/receivers/inhibition within selected scope? | No |
| `PrometheusAgent` | Run Prometheus Agent focused on ingest/remote write? | Creates agent workload, distinct from full Prometheus server |
| `ThanosRuler` | Run rule evaluations against external query endpoints? | Creates Thanos Ruler, not Prometheus |

CRD scope and certain fields vary by installed Operator/CRD version. This lesson focuses on the **Prometheus CR** and its direct relationship with monitor/rule objects.

### 6.1. Differences Between ServiceMonitor and PodMonitor

**ServiceMonitor** is usually the first choice when an application already has a Kubernetes Service with clearly named ports. It anchors monitoring to the stable Service layer while backing Pod endpoints may churn.

**PodMonitor** selects Pods directly via Pod labels and `podMetricsEndpoints`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout-worker
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout-worker
  podMetricsEndpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

`podMetricsEndpoints[].port` refers to the **Pod/container port name** per the PodMonitor API, not a Service port. Selecting the same Pod/endpoint via both ServiceMonitor and PodMonitor can cause **duplicate scraping** unless intentionally designed.

### 6.2. Probe Differs from Standard Metric Scraping

A `Probe` CR typically pairs with a blackbox exporter to check HTTP/TCP/ICMP/DNS via the prober. It does not require the target application to expose Prometheus `/metrics` like ServiceMonitor does.

Example use cases: HTTP availability of a public endpoint, TLS certificate expiry, checking network reachability from Prometheus to an API gateway. If the `Probe` is not selected by the Prometheus CR via `probeSelector/probeNamespaceSelector`, creating a Probe object will not generate targets.

### 6.3. ScrapeConfig CRD and Raw additionalScrapeConfigs

In Operator versions that support it, the `ScrapeConfig` CRD represents scrape patterns awkward to model in ServiceMonitor/PodMonitor, controlled by `scrapeConfigSelector` and `scrapeConfigNamespaceSelector` on the Prometheus CR.

`additionalScrapeConfigs` references a **Secret containing raw Prometheus scrape jobs** to append to Operator-generated config. It is useful for fields not yet in CRDs, but:

- Must conform to the running Prometheus version's schema.
- May cause config rejection after upgrades.
- Can expand targets outside ServiceMonitor selections.
- Does not bypass Prometheus owner review/security checks.

**Do not assume raw configuration is fully validated by CRDs.** Prefer supported CRDs and use additionalScrapeConfigs only with clear justification, testing, and rollback.

## 7. PrometheusRule: Binding Recording/Alerting Rules to Prometheus

Rules do not belong in `ServiceMonitor`. They are defined in a `PrometheusRule` CR, which the **Prometheus CR selects** via `ruleSelector` and `ruleNamespaceSelector`.

### 7.1. An Illustrative Rule Object

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  groups:
    - name: checkout-service
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                namespace="apps",
                service="checkout"
              }[5m])
            )
        - alert: CheckoutHigh5xxRatio
          expr: |
            (
              sum by (namespace, service) (
                rate(http_requests_total{
                  namespace="apps",
                  service="checkout",
                  code=~"5.."
                }[5m])
              )
              /
              sum by (namespace, service) (
                rate(http_requests_total{
                  namespace="apps",
                  service="checkout"
                }[5m])
              )
            ) > 0.05
          for: 10m
          labels:
            severity: warning
```

This is **lab content** with hypothetical metrics/labels; the 5% threshold and `for=10m` must be designed for real SLOs. If the system does not export 5xx counter series before errors occur, handle absent series to avoid silent failures.

### 7.2. Unselected Rules Will Not Be Loaded

If the Prometheus CR specifies:

```yaml
ruleSelector:
  matchLabels:
    monitoring-team: platform
ruleNamespaceSelector:
  matchLabels:
    observability: enabled
```

then `PrometheusRule/checkout-rules` in `apps` needs label `monitoring-team: platform`, and **namespace `apps`** needs label `observability: enabled`.

If they do not match, the API server still stores the PrometheusRule object, but Prometheus runtime **has no corresponding recording rule or alert**. Creating a PrometheusRule object is not enough to claim alerting is enabled.

### 7.3. Rule Evaluation and Alert Delivery Are Two Separate Steps

The Prometheus engine evaluates rules; when an alert fires, Prometheus sends alerts to configured Alertmanager endpoints. Alertmanager CR, AlertmanagerConfig, routing, and receivers belong to a **separate plane**.

Example Alertmanager reference in a Prometheus CR:

```yaml
spec:
  alerting:
    alertmanagers:
      - name: alertmanager-operated
        namespace: monitoring
        port: web
```

This is an illustrative configuration: the Alertmanager Service name/port must exist and match in the cluster. A firing rule **does not mean** a notification reached the on-call engineer; you must still verify Alertmanager targets, routing, credentials, silences, and delivery.

### 7.4. Optimizing Rules and Avoiding Overload

A PrometheusRule with expensive expressions (regex matching millions of series, long histogram queries, many-to-many joins) can cause rule evaluation to exceed the interval, resulting in missed iterations or delayed alerts. Operator **does not automatically optimize PromQL** simply because the rule is declared via CRD.

Maintain consistency:

- Scope metrics properly by cluster/namespace/service.
- Apply `rate()` to counter series before aggregating.
- Never put dynamic labels like `request_id` into rule outputs.
- Monitor Prometheus rule evaluation metrics, errors, and `rule_group_iterations_missed_total`.
- Do not make a P0 alert depend solely on a recording rule or context source that frequently loses data.

## 8. RBAC and ServiceAccounts: Who Can View Which Resources?

Prometheus Operator setups typically involve **at least two distinct identities**:

1. **Operator ServiceAccount:** permissions to get/list/watch custom resources and create/update workloads, Secrets/Configs, and Kubernetes objects managed by the controller.
2. **Prometheus Pod ServiceAccount:** permissions to discover targets, read Services/Pods/EndpointSlices/Endpoints/Nodes, and access Kubernetes API resources needed for configured scrape jobs.

Operator running normally **does not guarantee** the Prometheus Pod has the RBAC required to discover targets in other namespaces.

### 8.1. A ServiceAccount for Prometheus Pods

Example Kubernetes object:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-observability
  namespace: monitoring
```

Prometheus CR reference:

```yaml
spec:
  serviceAccountName: prometheus-observability
```

Corresponding Roles/ClusterRoles/RoleBindings must be provisioned by the platform team according to actual scope. **Do not grant this ServiceAccount `cluster-admin` to fix discovery errors.** Grant only `get/list/watch` for the required resources/namespaces wherever feasible.

### 8.2. Viewing ServiceMonitors Differs from Viewing Targets

Operator needs permission to observe ServiceMonitor CRs in namespace `apps` to select objects. Prometheus runtime needs permission to discover Kubernetes Services and endpoint Pods in target namespaces.

Example:

```text
Prometheus/observability: namespace=monitoring
ServiceMonitor/checkout-api: namespace=apps
Service/checkout-api: namespace=apps
Pod/checkout-xxx: namespace=apps
```

What can happen:

- Operator reads the ServiceMonitor and generates a scrape job.
- Prometheus Pod lacks permission to list EndpointSlices/Pods in `apps`.
- Result: no targets are discovered or discovery reports API errors, even though both the CR and ServiceMonitor exist.

Depending on Kubernetes version and Prometheus service discovery mode, permissions for `endpoints` and `endpointslices.discovery.k8s.io` may differ. Check what is actually used instead of copying an outdated ClusterRole.

### 8.3. Non-Destructive Permission Checks

To inspect resources and identity:

```bash
kubectl -n monitoring get prometheus observability -o yaml
kubectl -n monitoring get serviceaccount prometheus-observability
kubectl -n monitoring describe prometheus observability
```

Users with impersonation permissions can run:

```bash
kubectl auth can-i list pods \
  -n apps \
  --as=system:serviceaccount:monitoring:prometheus-observability

kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n apps \
  --as=system:serviceaccount:monitoring:prometheus-observability
```

A `yes` for one resource is **one piece of permission evidence**, not proof that full target discovery works; check Prometheus Targets/Service Discovery and logs. `--as` may require impersonation privileges that the caller lacks; do not treat a Forbidden error on the check command itself as proof that the Prometheus ServiceAccount lacks permissions.

### 8.4. Access Control Is Not Only RBAC

Other factors to consider:

- **NetworkPolicy:** can the Prometheus Pod connect to target `PodIP:port`?
- **TLS and authentication:** does the exporter endpoint require token/mTLS or a bearer token?
- **Pod Security Admission/PSA:** are securityContext, volumeMounts, and filesystem permissions allowed?
- **Tenant boundaries:** one namespace should not accidentally create monitors scraping every other namespace.
- **Throttling:** Kubernetes API server request limits if Prometheus discovers too many objects.

**Rule:** simply pointing `ServiceMonitor.spec.namespaceSelector.matchNames` at `apps` does not automatically grant Kubernetes permission to read Pods/Services in `apps`.

## 9. StatefulSet, PVC, TSDB, and Retention

Prometheus is a stateful workload: TSDB has a **WAL, Head, and persistent blocks**. In production, data state and storage capacity must therefore be designed differently from a typical stateless Pod.

### 9.1. What Does StatefulSet Provide?

Per the Prometheus Operator API reference, each `Prometheus` CR creates **one StatefulSet per shard**. A StatefulSet manages Pods with stable ordinal identities and provisions PVCs via `volumeClaimTemplate`.

For example, with:

```yaml
spec:
  shards: 1
  replicas: 2
```

there will be **two Prometheus Pods in one shard** as the desired state (unless pending or reconciliation fails). Actual names depend on Operator/release and typically include the Prometheus name and ordinal.

### 9.2. PVCs Created from volumeClaimTemplate

Configuration:

```yaml
spec:
  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: standard
        resources:
          requests:
            storage: 100Gi
```

When StatefulSet creates Pods for replica A and replica B, **each Pod needs its own TSDB storage**. Never let two Prometheus processes write to a shared data directory expecting "it works like a shared database"—that risks data corruption and lock contention.

With two replicas, 100Gi in the template generally means **each replica requests a 100Gi PVC**, not 100Gi shared across both. StorageClass, PVC binding, zone topology, reclaim policy, and provisioner all affect Pod creation.

### 9.3. What If Storage Is Not Declared?

Per Operator StorageSpec docs, without a specific storage configuration, the default can be **`emptyDir`**. That ties data to the Pod's ephemeral volume lifecycle; when the Pod is evicted or replaced, local data risks being lost.

Do not write:

```yaml
spec:
  retention: 30d
```

and assume the system **retains 30 days of history** if data resides on `emptyDir` that disappears on Pod replacement. Retention only applies to data that still exists; it **does not create persistence**.

### 9.4. Time Retention and Size Retention

Example:

```yaml
spec:
  retention: 15d
  retentionSize: 80GB
```

The system enforces two bounds:

- Keep blocks within the `15d` window when eligible.
- Purge blocks when size retention determines disk usage approaches `80GB` per TSDB accounting.

**Do not assume `retentionSize: 80GB` is a hard byte cap for the entire PVC.** WAL/Head, snapshots, temporary compaction files, and filesystem overhead can push actual disk usage higher; retention executes by blocks/cycles rather than deleting individual samples instantaneously.

If volume or ingestion rate is too high, data may be deleted **earlier than 15 days** due to size retention, while free disk headroom is still needed. Conversely, `retention: 15d` does not guarantee 15 days of data if the PVC was lost or scraping stopped.

### 9.5. Capacity Estimation Before Choosing a PVC

A rough model for samples/second:

```text
Active series = 500,000
Scrape interval = 30 seconds
Samples/s ≈ 500,000 / 30 ≈ 16,667
Samples/day ≈ 16,667 × 86,400 ≈ 1.44 billion
```

Actual storage depends on TSDB compression, labels/index, WAL, cardinality churn, native histograms, exemplars, downsampling/remote write, and compaction. Do not rely solely on "samples × 8 bytes" to size a PVC; measure after real runtime operation.

To retain 15 days, calculate **from actual writes** on one Prometheus replica, plus headroom for WAL/Head/compaction and series growth. With two replicas, local storage cost is **typically nearly doubled** because each replica stores an HA scrape copy, unless topology uses a different design.

### 9.6. A Bound PVC Does Not Equal a Healthy Application

Check:

```bash
kubectl -n monitoring get pvc
kubectl -n monitoring get pods
kubectl -n monitoring get statefulsets
```

States:

| Symptom | Suspect |
| --- | --- |
| PVC Pending | Missing StorageClass, quota, provisioner, topology/zone |
| Pod Pending | Unbound PVC, insufficient CPU/RAM, node selectors/taints |
| Pod CrashLoopBackOff | Invalid config, permissions, TSDB lock, disk errors, image/runtime |
| Pod OOMKilled | Low memory limit, high Head cardinality, query load |
| Pod Running but queries empty | Targets/rules excluded by selectors, no ingest yet, wrong PromQL |
| PVC Bound but disk nearly full | Cardinality, retentionSize, WAL/blocks and compaction headroom |

**Do not delete a PVC to "fix Prometheus failing to start" before verifying whether data must be preserved.** Deleting the claim can destroy local TSDB depending on reclaim policy and backups.

### 9.7. Changing PVC Size

Modifying the storage request in a StatefulSet's `volumeClaimTemplate` may be rejected by Kubernetes or fail to resize existing PVCs directly, depending on storage/controller/version. Safe expansion typically involves:

- Verifying the StorageClass supports `allowVolumeExpansion`.
- Evaluating the CSI driver, online/offline filesystem expansion, and partitions.
- Managing each existing PVC through a supported procedure with backups and rollback.
- Checking whether the controller/Operator supports a specific strategy for updating templates and recreating the StatefulSet.

**Do not assume changing `spec.storage.volumeClaimTemplate.spec.resources.requests.storage` on a Prometheus CR automatically expands all existing PVCs.** Migrating local SSDs or storage classes is even more involved than resizing.

## 10. Replicas, Sharding, and HA: Distinct Concepts

Keep these three terms separate:

| Term | Effect | What Does Not Happen Automatically? |
| --- | --- | --- |
| `replicas` | Runs multiple Prometheus instances per shard for scrape HA | Does not deduplicate series when summing queries across replicas |
| `shards` | Splits targets to reduce scrape/ingest load on one Prometheus instance | Does not create redundancy when a shard fails |
| Thanos/Mimir/long-term query layer | Can provide unified queries and HA dedup per configuration | Does not appear automatically just by setting `replicas: 2` |

### 10.1. Example Pod Count Table

Under Operator's model of **one StatefulSet per shard**, where `replicas` is replicas per shard:

| Shards | Replicas/shard | Desired Pod Count | Key Notes |
| ---: | ---: | ---: | --- |
| 1 | 1 | 1 | No HA replica |
| 1 | 2 | 2 | Two copies scrape the same target set |
| 2 | 1 | 2 | Two target partitions, neither with HA |
| 2 | 2 | 4 | Two shards, each with two replicas |
| 3 | 2 | 6 | Significantly increases Pods, PVCs, and resources |

These are desired Pods per topology, **not a guarantee that all are Running/Ready**, since scheduling, quotas, and storage binding still apply.

### 10.2. Why Increasing Replicas Increases Ingest

Two HA replicas typically scrape **the same target set** independently. If each replica scrapes 100,000 series every 30 seconds, the cluster performs double the requests/samples overall. The benefit is redundancy if one replica fails; the trade-off is roughly proportional CPU, network, and local TSDB costs per replica.

Therefore, with `replicas: 2`:

- Grafana querying a specific replica sees normal figures.
- A query layer reading **both replicas** needs an HA dedup policy to avoid double counting.
- Each replica's own `up` metric reflects scrape success/failure at that replica.
- Do not judge HA availability solely from Running Pod counts; verify queryability and scrape targets.

### 10.3. Sharding Is Not Replication

When `shards: 3`, Operator distributes targets across shards using the version's algorithm. A target is typically scraped by one shard and all replicas of that shard per configured policy.

This reduces series/ingest per shard, but creates a need for **aggregated querying** to view data across all three shards. Querying a Prometheus Pod in a single shard **will not return targets from the entire cluster**.

Changing the shard count can reassign target distribution, shifting series origins and creating gaps/cache impacts if unplanned. Do not treat sharding as a risk-free toggle.

### 10.4. HA Pod Placement

Two replicas on the same node do not provide HA against node failure. Production should consider:

- `podAntiAffinity` or topology spread constraints.
- Zone distribution and node failure domains.
- PodDisruptionBudget and maintenance/drain strategy.
- PVC zone binding: a PVC bound in one zone can prevent relocating the Pod to another zone.
- CPU/memory headroom so the surviving replica can handle queries/rules when one is lost.

**Do not believe `replicas: 2` guarantees availability across every failure mode.** If both share a node/zone/storage controller or hit the same Operator/config issue, both can go down together.

### 10.5. External Labels and HA Dedup

Prometheus Operator provides mechanisms to label Prometheus/replica identity alongside `spec.externalLabels` for cluster/environment. When data goes through remote write/Thanos, verify actual labels and backend policies so that:

1. Two replicas are recognized as the same workload with different replica identities.
2. Two independent clusters are not accidentally merged.
3. Query aggregations do not sum HA copies as separate traffic sources.

Do not arbitrarily drop the replica label via relabeling before confirming whether backend dedup is ingest-time or query-time. And never divide metric sums by 2 as a permanent "dedup" hack.

### 10.6. Limitations of Running Recording/Alerting Rules on HA Replicas

With `replicas: 2`, both Prometheus instances evaluate the same rule groups. When sending alerts to Alertmanager, **Alertmanager must perform dedup/grouping/routing** using stable labels; misconfigured replica labels can make one alert look like two distinct alerts.

For recording rules pushed via remote write, the backend also needs HA dedup to avoid ingesting duplicates and skewing queries. **Do not assume "Operator HA enabled" means all rule outputs, Alertmanager notifications, and remote storage are automatically deduplicated.**

## 11. How Operator Generates Prometheus Config and Reloads

Prometheus server still needs config covering `global`, `scrape_configs`, `rule_files`, `alerting`, and remote write. Operator translates the **Kubernetes resource model** into the actual config the process reads.

### 11.1. Two Configuration Views to Distinguish

**Declarative sources:**

```text
Prometheus CR
+ selected ServiceMonitors
+ selected PodMonitors
+ selected Probes / ScrapeConfigs
+ selected PrometheusRules
+ referenced Secrets / ConfigMaps
```

**Runtime output:**

```text
Generated configuration Secret
  → mounted into Prometheus Pod
  → config reloader
  → Prometheus runtime configuration
  → Targets / Rules / TSDB
```

Looking only at `ServiceMonitor.spec` without inspecting the generated config and Prometheus runtime makes it easy to miss selector or RBAC errors.

### 11.2. Secret Containing Auto-Generated Config

In standard Operator deployments per official docs, generated Prometheus config typically lives in a Secret:

```text
Namespace:  <Prometheus CR namespace>
Name:       prometheus-<Prometheus CR name>
Data key:   prometheus.yaml.gz
```

For example, `Prometheus/observability` in `monitoring` typically corresponds to Secret `prometheus-observability`.

In Unix environments with `kubectl`, `base64`, and `gzip`:

```bash
kubectl -n monitoring get secret prometheus-observability \
  -o jsonpath='{.data.prometheus\.yaml\.gz}' \
  | base64 --decode \
  | gunzip \
  | grep 'checkout-api'
```

This is an **illustrative verification command**; do not print/log the entire Secret if the config contains credentials/tokens. On Windows/PowerShell, decoding pipelines and `base64/gunzip` tools differ; use a secure inspection method suited to the operator workstation.

**Do not manually edit the auto-generated Secret** to add a job. Operator can overwrite it on the next reconcile; entering legacy unmanaged mode carries very different constraints and responsibilities.

### 11.3. Reloads Do Not Always Restart Pods

When modifying a selected ServiceMonitor or PrometheusRule:

1. Operator regenerates config/rule files.
2. The reloader sidecar detects the change and asks Prometheus to reload reloadable parts.
3. Prometheus updates targets/rules if the config is valid.

However, changes to **PodSpec, image, resources, command-line flags, or volumes** require a StatefulSet rollout and Pod restart. Never assume "every CR field hot-reloads" or "every change triggers a restart."

If the new config is invalid, Operator/webhook or Prometheus may reject it; runtime targets/rules will not reflect the intended state. Inspect **events, Operator logs, config reloader logs, and Prometheus status/config**.

### 11.4. Verifying Running Configuration via HTTP API

When you have authorized access to Prometheus:

```http
GET /api/v1/status/config
GET /api/v1/targets
GET /api/v1/rules
GET /api/v1/status/flags
```

Example after safe port-forwarding in a lab:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep checkout-api

curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] | {scrapeUrl, health, lastError}'
```

In production, keep the API behind auth/TLS/private networks; do not expose `/api/v1/status/config` or the config Secret loosely.

### 11.5. Why Generated Config Is a Reliable Verification Source

Suppose ServiceMonitor `checkout-api` has the right metadata label, yet does not appear in generated config:

- The Prometheus CR selector may not match ServiceMonitor labels.
- The namespace label selector may not match the monitor's namespace.
- Operator watch scope or RBAC may prevent Operator from reading the monitor.
- The monitor may have been rejected or have invalid config.
- A GitOps controller may have overwritten the CR after you inspected a different version.

If generated config **contains the job** while runtime targets do not appear, move to Kubernetes Service/Endpoint discovery, Pod ServiceAccount permissions, named ports, and selectors; do not conclude Operator failed to see the ServiceMonitor.

## 12. Configuration Extensions, Secrets, and Responsibility Boundaries

Not every Prometheus option maps directly as raw YAML inside the CR. Operator provides **typed fields** and mechanisms to reference secrets or extra configs.

### 12.1. Options Modeled Directly in the Prometheus CR

Depending on Operator version, field groups may include:

- `remoteWrite`, `remoteRead`, and corresponding credentials/TLS config.
- `alerting.alertmanagers` and alert delivery endpoints.
- `additionalScrapeConfigs` referencing a Secret to append scrape jobs.
- `secrets`/`configMaps` mounting extra files safely.
- `enableAdminAPI`, `externalURL`, `routePrefix`, `web` options, query limits, and certain flags.
- `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector`, and `scrapeConfigSelector`.

**Do not guess Prometheus snake_case fields as Prometheus CR fields.** For example, `global.scrape_interval` in `prometheus.yml` maps to `spec.scrapeInterval`, yet not every option has a 1:1 mapping.

### 12.2. Remote Write Secrets and Credentials

Conceptual structure example only:

```yaml
spec:
  remoteWrite:
    - url: https://metrics.example.org/api/v1/push
      authorization:
        type: Bearer
        credentials:
          name: remote-write-token
          key: token
```

`authorization.credentials` is a Kubernetes `SecretKeySelector` per Operator API in supported versions. The Secret must reside in the appropriate namespace and be accessible to the Prometheus Pod. The URL is a **placeholder**, not a real destination.

Never store plaintext bearer tokens in Git/Helm values; keep credentials out of annotations and logs. If the backend requires tenant headers, configure headers/auth per provider policy and your Operator API version.

### 12.3. When Is `additionalScrapeConfigs` Used?

Suppose you must scrape an endpoint that is awkward to model with ServiceMonitor/PodMonitor/ScrapeConfig CRDs in your current version. Operator supports referencing a Secret:

```yaml
spec:
  additionalScrapeConfigs:
    name: prometheus-extra-scrapes
    key: additional-scrape-configs.yaml
```

That Secret key holds a **list of `scrape_config` jobs in native Prometheus format**:

```yaml
- job_name: external-receiver-metrics
  static_configs:
    - targets:
        - receiver-metrics.monitoring.svc:8080
```

These are **two pieces of data in two different objects**, not placing the list directly under CR `spec.additionalScrapeConfigs`. Operator appends the jobs to the generated config.

Risks:

- Invalid config can block Prometheus from loading configuration.
- An overly broad job can scrape too widely, raising cardinality and security risk.
- After a Prometheus upgrade, old syntax may become incompatible.
- Sensitive values must be referenced via Secret/file mechanisms, never hard-coded.

Prefer ServiceMonitor/PodMonitor/ScrapeConfig CRDs whenever they cover the need; use raw config only when reviewed, tested, and reversible.

### 12.4. The Admin API Must Be Protected

The Prometheus CR has the field:

```yaml
spec:
  enableAdminAPI: false
```

Per official API docs, enabling the Admin API permits **data-mutating operations**, including deleting series, shutdown, and other administrative endpoints. **Never enable it just to run queries, view targets, or reload configuration.**

If your organization truly requires the Admin API, enforce authorization, network restrictions, auditing, and change management. Do not expose the Admin API via a public browser ingress with broad access.

### 12.5. "Valid YAML Content" Differs from "Effective Runtime Config"

A CR can pass Kubernetes validation yet reference a missing Secret, use a field unsupported by the running version, have an unmatched ServiceMonitor, or point to a wrong port. Therefore verify **at least three places**:

1. The CR/Secret is stored in Kubernetes after apply.
2. Operator generated and loaded the desired config with no reconciliation errors.
3. Prometheus runtime loaded the config, targets/rules reflect the change, and metrics arrive.

## 13. Upgrading Operator/CRD/Prometheus and GitOps

There are **three versions you must never conflate**:

- **Prometheus Operator version:** the deployed controller.
- **CRD schema version:** the custom resources/fields accepted by the Kubernetes API server.
- **Prometheus server version/image:** the binary running PromQL/TSDB and flags.

A Helm chart version is a **fourth packaging layer**: it can bundle different Operator, CRD, and default versions; never infer the Prometheus server version from the chart version.

### 13.1. Safe Procedure for Changing a Prometheus CR

With GitOps or Helm:

1. **Identify the source of truth** of the current CR: Git manifest, Helm release, Argo CD, Flux, or another workflow.
2. Record a **baseline**: version, replicas/shards, retention/PVC, active series, scrape duration, query duration, and rule health.
3. Check CRD/Operator/Prometheus compatibility and supported Kubernetes versions.
4. Render/diff manifests to see **what actually changes**, especially selectors/labels and storage.
5. Validate schemas via `kubectl explain` or dry-run; test in staging with comparable data/labels.
6. Roll out safely, monitoring StatefulSet revisions, Pod readiness, config reloads, target counts, and rule evaluation.
7. Read back the CR, runtime flags/config, and compare metrics against baseline.
8. Keep a **rollback plan**, especially when changing image/TSDB versions or storage.

Never run `kubectl delete crd` or remove Operator CRDs to "restart monitoring": that can delete custom resources and impact data/workloads per lifecycle rules.

### 13.2. CRD Schema Differs from Chart Values

Helm values may contain:

```yaml
prometheus:
  prometheusSpec:
    replicas: 2
```

Whereas the actual Kubernetes object must be:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
spec:
  replicas: 2
```

Do not write `prometheus.prometheusSpec.replicas` directly inside a Prometheus CR. That path belongs to Helm values, not the `monitoring.coreos.com/v1` API.

### 13.3. Changing Image/Version

A newer Prometheus image may:

- Change flag schemas/behavior.
- Change TSDB semantics and on-disk data structures.
- Enable or retire experimental features.
- Alter native histogram handling, query behavior, or HTTP APIs.
- Require adjustments to rules/recording rule names or security posture.

Follow **release notes and compatibility matrices**, back up critical data, test PromQL/rules, and maintain a realistic rollback path. With TSDB format migrations, "reverting the old image" is not always a simple or supported rollback.

### 13.4. Do Not Treat `paused` as an "Absolute Safety Switch"

Some Operator versions provide `spec.paused` to pause reconciliation actions; the API reference warns that behaviors around deleted objects may still proceed. Do not use `paused` as a substitute for backups or change freezes without reading your exact version's semantics.

Change workflows must account for **GitOps, Helm, Operator, and Kubernetes controllers**, as they may all reconcile concurrently.

### 13.5. Installation Depends on Kubernetes Version

Prometheus Operator installation docs note that newer Operator releases may require a minimum Kubernetes version due to **CRD schema/CEL validation**, unlike older releases. If CRD upgrades fail because the API server rejects the schema, redeploying the controller alone will not solve it.

Before upgrading, check:

```bash
kubectl version
kubectl get crd prometheuses.monitoring.coreos.com
kubectl -n monitoring get prometheus observability -o yaml
```

Verify versions from the **live cluster**, not from an old Helm values snippet or dashboard screenshot.

## 14. Runbook: From Valid CR to Actually UP Targets

When "Prometheus Operator is installed but no metrics appear," work from **control plane to data plane** instead of randomly changing selectors, RBAC, ports, and limits all at once.

```mermaid
flowchart TD
    A["No metrics in Prometheus"] --> B{"Prometheus CR exists, Operator watching?"}
    B -->|No| C["Check CRD, Operator Deployment,<br/>namespace watch, RBAC, events"]
    B -->|Yes| D{"StatefulSet/Pod/PVC healthy?"}
    D -->|No| E["Check scheduling, PVC,<br/>image, resources, logs"]
    D -->|Yes| F{"ServiceMonitor in generated config?"}
    F -->|No| G["Check Prometheus object selector,<br/>monitor namespace labels, Operator logs"]
    F -->|Yes| H{"Target appears in /targets?"}
    H -->|No| I["Check Service labels, Service port,<br/>namespaceSelector, EndpointSlice, RBAC"]
    H -->|Yes| J{"Target UP?"}
    J -->|No| K["Check Pod IP/port, exporter,<br/>network, TLS, auth, timeout"]
    J -->|Yes| L{"Metric/query/rule accurate?"}
    L -->|No| M["Check metric relabeling,<br/>counter/rate, timestamps, ruleSelector"]
    L -->|Yes| N["Check Grafana datasource,<br/>query time range, dashboard variables"]
```

### 14.1. Layer A — CRD and Operator Controller

**Read-only** commands:

```bash
kubectl get crd prometheuses.monitoring.coreos.com
kubectl get prometheus -A
kubectl -n monitoring get prometheus observability -o yaml
kubectl -n monitoring describe prometheus observability
```

Check the Operator Deployment in the **Operator's actual namespace**, without assuming it is always in `monitoring`:

```bash
kubectl get deployments -A
```

An Operator running without reconciling a CR can be caused by restricted controller watch namespaces, insufficient RBAC, or CRD schema/validation version mismatches.

**Do not conclude** solely from an Operator Pod being Running that a specific Prometheus CR has been processed.

### 14.2. Layer B — StatefulSet, Pods, and PVC

```bash
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

To inspect a specific Pod, use its actual name from `get pods`:

```bash
kubectl -n monitoring describe pod <prometheus-pod-name>
kubectl -n monitoring logs <prometheus-pod-name> -c prometheus --tail=100
```

Container names may differ across versions/Operators. Look for readiness issues, OOMKilled, volume mount errors, network problems, image pull errors, and Prometheus startup logs. Avoid repeatedly running `kubectl delete pod` to mask underlying issues, especially with PVC/TSDB errors.

### 14.3. Layer C — Were Monitor Objects Selected?

Check:

```bash
kubectl get servicemonitors -A
kubectl get podmonitors -A
kubectl -n apps get servicemonitor checkout-api -o yaml
kubectl -n apps get namespace apps --show-labels
```

**Note:** `kubectl -n apps get namespace apps` still queries a cluster-scoped resource, so `-n` has no effect; you can simply write:

```bash
kubectl get namespace apps --show-labels
```

Compare:

1. Prometheus `serviceMonitorSelector` against **ServiceMonitor `metadata.labels`**.
2. Prometheus `serviceMonitorNamespaceSelector` against **the namespace's `metadata.labels` containing the ServiceMonitor**.
3. Operator watch scope and permissions to read those CRDs in that namespace.

If they do not match, **the ServiceMonitor is not selected**, even if the application Service/Pods have all the right labels.

### 14.4. Layer D — Monitor Exists, but Targets Are Not Discovered

```bash
kubectl -n apps get service checkout-api -o yaml
kubectl -n apps get endpointslice
kubectl -n apps get pods --show-labels
```

Check:

- Service labels match `ServiceMonitor.spec.selector`.
- The Service's namespace is included in `ServiceMonitor.spec.namespaceSelector`.
- Port name `metrics` exists on **`Service.spec.ports[].name`**; do not confuse it with container port.
- Service selector matches Pods with IP/ready endpoints.
- Prometheus ServiceAccount has permissions to read the required Kubernetes discovery APIs.

If the monitor is in generated config while `/targets` still has no endpoints, **do not immediately add another ServiceMonitor**. That can create duplicate scrape jobs without fixing the Service/EndpointSlice issue.

### 14.5. Layer E — Target Appears but Is DOWN

Prometheus HTTP API:

```http
GET /api/v1/targets?state=active
```

`lastError` and `scrapeUrl` typically reveal:

| Message/State | Diagnostic Direction |
| --- | --- |
| Connection refused | Pod not listening on port, wrong targetPort/servicePort, exporter crash |
| i/o timeout | NetworkPolicy, routing/DNS, slow exporter, scrape timeout |
| HTTP 404 | Wrong `/metrics` path or URL rewrite |
| HTTP 401/403 | Authentication/authorization, secret/token |
| TLS verify error | CA, SAN/hostname, clock/cert expiry |
| Sample limit exceeded | Exporter cardinality, metricRelabelings/sample limit |
| Response decode/parser error | Format/OpenMetrics, Content-Type, exporter payload |

**A DOWN target is not always an Operator bug.** Operator may have generated a valid config while the data plane between Prometheus and the exporter has a problem.

### 14.6. Layer F — Target UP but Query Returns No Data

Test PromQL from simplest to more specific:

```promql
up{namespace="apps"}
```

```promql
{__name__=~"http_requests_total|process_cpu_seconds_total",namespace="apps"}
```

```promql
rate(http_requests_total{namespace="apps"}[5m])
```

If the exporter has never emitted `http_requests_total` or does not attach label `namespace` as configured, the query can be empty even when `up=1`. Inspect raw metrics from the endpoint, labels after target relabeling, and metric relabeling.

A metric label may be renamed to `exported_namespace` on conflict or dropped during relabeling. Never append `or vector(0)` just to display zeros on a dashboard when data is genuinely missing.

### 14.7. Layer G — Rule Object Exists, Runtime Rules Missing

```bash
kubectl -n apps get prometheusrule checkout-rules -o yaml
```

Check `ruleSelector/ruleNamespaceSelector`. Then query:

```http
GET /api/v1/rules
GET /api/v1/alerts
```

If the rule exists in Prometheus but fails evaluation, inspect the expression, recording rule dependencies, cardinality, and query engine errors. If the rule is firing without notifications, debug Alertmanager config/routing/networking separately.

### 14.8. Layer H — Operator Events and Config Reload

When modifying a CR does not change workload/runtime:

- Check Operator logs and Kubernetes events for reconciliation errors.
- Check the generated config Secret and config reloader sidecar logs.
- Compare `/api/v1/status/config` with current CR selectors.
- Check whether GitOps/Helm just overwrote a manual CR edit.
- Verify the Prometheus server version supports the declared option.

**Final indicator:** accurate targets/rules in Prometheus runtime and verified ingestion/queries—not just "kubectl apply succeeded."

## 15. Grafana Integration and Self-Monitoring Operator/Prometheus

A Grafana data source points to the **Prometheus server's** HTTP query API, not the Operator controller URL. Operator does not act as a default PromQL gateway.

### 15.1. Choosing a Query Endpoint

For example, a cluster may have a Service deployed by the chart/operator for querying Prometheus:

```text
http://prometheus-operated.monitoring.svc:9090
```

The Service name and load balancing/replica behavior **must be verified** in the actual cluster; this is only an example. With `shards>1`, an endpoint targeting a single shard does not return all metrics without a query aggregation layer. With HA, querying a specific replica can show gaps/lag relative to the other replica.

For labs, you can port-forward once you identify the right Service:

```bash
kubectl -n monitoring port-forward svc/prometheus-operated 9090:9090
```

This opens a local port on the caller's machine via kubectl rather than exposing the public Internet; verify permissions and never use port-forwarding as a production dashboard endpoint.

### 15.2. Minimal Baseline Dashboard

Should include:

- **Scrape health:** target `up` by job/namespace.
- **Prometheus resources:** process RSS, CPU, Go GC, query duration.
- **TSDB:** `prometheus_tsdb_head_series`, sample ingestion rate, WAL/retention/disk.
- **Recording/alerting:** evaluation duration, missed iterations, failures.
- **Kubernetes:** Pod restart count, PVC usage/free space, StatefulSet available/ready replicas.
- **Operator:** reconciliation errors/logs, controller health, and managed CR counts.

To check TSDB Head cardinality:

```promql
prometheus_tsdb_head_series
```

To check process CPU (on the job scraping Prometheus runtime):

```promql
rate(process_cpu_seconds_total{job=~".*prometheus.*"}[5m])
```

The regex above is a **placeholder**: use real label selectors from your environment, avoid overly broad matches, and do not assume `job` always contains "prometheus."

### 15.3. "Prometheus Pod Not Ready" vs. "Target Scrape Failed" Alerts

Kubernetes `Pod Ready=0` can drop one replica while other replicas continue serving queries. Meanwhile, an exporter target with `up=0` indicates a failed scrape—not necessarily a broken Prometheus Pod.

Separate alerts into:

1. **Prometheus workload availability:** missing Pod/StatefulSet replicas or repeated container restarts.
2. **Target scrape availability:** expected job/namespace/instance `up=0` or targets missing from discovery.
3. **Rule/query health:** evaluation failures, missed iterations, query timeouts, and rule delivery.
4. **Storage capacity:** PVC nearly full, TSDB retention shorter than required, WAL pressure.
5. **Operator/controller health:** reconcile failures or Operator Deployment Not Ready.

Never rely on a single `up==0` alert to represent the entire monitoring platform.

### 15.4. Scraping Operator Metrics

Operator usually exposes self-metrics on reconciliation and controller runtime, though Service/port names and metrics depend on installation. To monitor the Operator itself, ensure a ServiceMonitor/PodMonitor is **actually selected** by a Prometheus instance.

If Operator goes down, existing Prometheus Pods can continue scraping and serving queries for some time, but new CR/monitor/rule changes **will not be reconciled**. Therefore monitor **both the Operator and Prometheus runtime**.

### 15.5. SLO Is Not Just Running Pod Count

Consider this state:

```text
Operator: Running
Prometheus StatefulSet: 2/2 Pods Ready
Prometheus query endpoint: HTTP 200
Checkout Targets: 0
Checkout PrometheusRule: unselected
```

Kubernetes infrastructure looks green, yet application monitoring **is completely non-functional**. Checking completeness (expected targets/rules), sample freshness, and query correctness is essential.

## 16. Verification Lab: From Prometheus CR to Checkout Metrics

**Objective:** on a cluster or lab namespace with Prometheus Operator installed, verify every layer from Prometheus CR, StatefulSet, PVC, ServiceMonitor, and EndpointSlice down to targets/rules inside Prometheus. The lab uses **read-only commands by default**; any manifest modifications occur only in an authorized sandbox with configuration backups and a rollback plan.

### 16.1. Input Assumptions

Assumptions:

```text
Monitoring namespace:       monitoring
Application namespace:      apps
Prometheus CR:              observability
ServiceMonitor:             checkout-api
Application Service:        checkout-api
Named metrics port:         metrics
Expected service:           checkout-api
Expected metrics:           up, process_cpu_seconds_total
```

These are **assumed names**, not assertions that those objects exist in the learner's cluster. Before starting:

1. Have read access to namespaces, CRDs, Prometheus CR, ServiceMonitor/PodMonitor/PrometheusRule, Pods, Services, and PVCs.
2. Operator is installed and watching the target namespaces.
3. If applying YAML, have a **dedicated test cluster/namespace** and platform-owner approval.
4. Prometheus ServiceAccount has RBAC, a real StorageClass exists, and Pods have sufficient CPU/RAM quota.
5. Never expose tokens or kubeconfig/Secrets in documentation or tickets.
6. Never start another Prometheus process pointing at the same data path as a running instance.

If no lab environment is available, complete the analytical questions and mark runtime results as **NOT TESTED**; never report PASS without execution.

### 16.2. Step 1 — Verify the Right Kubernetes Context

```bash
kubectl config current-context
kubectl get namespace monitoring
kubectl get namespace apps --show-labels
```

Record the cluster context/namespace. If the context points to production outside your authorized lab, **never run apply/delete/patch**. A namespace named `monitoring` may exist in many clusters.

### 16.3. Step 2 — Check CRDs and API Schema

```bash
kubectl get crd prometheuses.monitoring.coreos.com
kubectl get crd servicemonitors.monitoring.coreos.com
kubectl get crd podmonitors.monitoring.coreos.com
kubectl get crd prometheusrules.monitoring.coreos.com
kubectl explain prometheus.spec
```

**Expected result:** CRDs exist; schema displays installed fields. If a newer field is missing, do not assume Operator supports it; verify CRD/Operator compatibility.

### 16.4. Step 3 — Read the Actual Prometheus CR

```bash
kubectl -n monitoring get prometheus observability -o yaml
```

Record these fields:

```text
replicas, shards
scrapeInterval, evaluationInterval
serviceMonitorSelector, serviceMonitorNamespaceSelector
podMonitorSelector, podMonitorNamespaceSelector
ruleSelector, ruleNamespaceSelector
storage, resources, retention, retentionSize
```

Compare against the lab contract. If selectors in the real cluster differ from the example, evaluate against **the live values** rather than altering production to match the lesson.

### 16.5. Step 4 — Check Namespace Labels

```bash
kubectl get namespace apps --show-labels
```

If the CR specifies:

```yaml
serviceMonitorNamespaceSelector:
  matchLabels:
    observability: enabled
```

then the namespace containing the ServiceMonitor must have label `observability=enabled`. **Do not apply this label broadly across production namespaces**, as it can cause Prometheus to start selecting unreviewed monitors.

### 16.6. Step 5 — Check the ServiceMonitor Object

```bash
kubectl -n apps get servicemonitor checkout-api -o yaml
```

Verify:

- `metadata.labels.monitoring-team=platform` matches the Prometheus CR.
- `spec.namespaceSelector.matchNames` includes the target Service's namespace.
- `spec.selector.matchLabels.app=checkout-api` matches **Service labels**, not just Pod labels.
- `spec.endpoints[].port=metrics` matches the **Service port name**.
- `spec.endpoints[].path=/metrics` matches the exporter path.

A syntactically valid ServiceMonitor with the wrong port name does not mean Prometheus will automatically fall back to the container port.

### 16.7. Step 6 — Check Service and EndpointSlice

```bash
kubectl -n apps get service checkout-api -o yaml
kubectl -n apps get pods --show-labels
kubectl -n apps get endpointslices
```

Compare Service selector against Pod labels; Service port name against ServiceMonitor `endpoint.port`; `targetPort` against Pod container port; and check whether EndpointSlice has ready endpoints. If the Service has no endpoints, increasing `scrape_timeout` will not help.

### 16.8. Step 7 — Check StatefulSet, Pods, and PVC

```bash
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

With `replicas=2, shards=1`, expect two Pods managed by the Prometheus CR, and with `volumeClaimTemplate`, dedicated storage per Pod. Do not count all Pods in the namespace if multiple Prometheus CRs exist; check ownerReferences/labels.

If a PVC is Pending or a Pod is OOMKilled, record the root cause instead of continuing to test PromQL.

### 16.9. Step 8 — Check Generated Config

In a lab with Secret read permissions:

```bash
kubectl -n monitoring get secret prometheus-observability \
  -o jsonpath='{.data.prometheus\.yaml\.gz}' \
  | base64 --decode | gunzip | grep checkout-api
```

Secret path and name should be verified for your Operator/chart. Do not dump the entire Secret to shared logs. If `checkout-api` is missing from generated config, return to **ServiceMonitor selectors** and Operator logs; if the job exists but targets are missing, move to service discovery.

### 16.10. Step 9 — Check Runtime Targets

If the Prometheus Service uses the lab name:

```bash
kubectl -n monitoring port-forward svc/prometheus-operated 9090:9090
```

In another terminal:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] | {scrapeUrl, health, lastError}'
```

Record URL, health, and lastError. If the Service has a different name, look up the real name rather than creating a public LoadBalancer. Do not conclude the ServiceMonitor is missing if a target exists and is DOWN: the issue may be network, TLS, exporter, or path.

### 16.11. Step 10 — Query Metrics with PromQL

```promql
up
```

After inspecting actual labels, scope appropriately:

```promql
up{namespace="apps"}
```

```promql
rate(process_cpu_seconds_total{namespace="apps"}[5m])
```

The `namespace` label is not guaranteed on every metric, and the exporter might not emit `process_cpu_seconds_total`; run the second query only if that metric exists. `rate()` requires enough samples within the window. `up=1` does not prove **every** expected metric is exposed by the exporter.

### 16.12. Step 11 — Verify Selected and Loaded Rules

```bash
kubectl -n apps get prometheusrule checkout-rules -o yaml
curl -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  | jq '.data.groups[] | {name, file}'
```

If rule group `checkout-service` is missing, check `ruleSelector`, `ruleNamespaceSelector`, and generated configuration. If the rule exists without firing, the threshold may not be met; if firing without notifications, debug Alertmanager routing separately.

### 16.13. Step 12 — Record Resource and Storage Baseline

Collect:

- CPU/RAM of the Prometheus process and Pod memory limits.
- `prometheus_tsdb_head_series` and ingest rate.
- Actual PVC disk usage, WAL, and TSDB blocks.
- Ready replica count and node/zone placement.
- `retention/retentionSize` and series growth rate.
- Target count, target scrape duration, and rule evaluation health.

**Do not claim 15-day retention is verified** just because Prometheus has been running for 5 minutes. You need historical data of sufficient age or a dedicated storage verification procedure.

### 16.14. Step 13 — Analyze an Incorrect Selector Change

On a **copy of the lab manifest or on paper**, change:

```yaml
serviceMonitorSelector:
  matchLabels:
    monitoring-team: other-team
```

while the ServiceMonitor keeps `monitoring-team: platform`.

Prediction:

1. The CR may still pass schema validation.
2. Checkout's ServiceMonitor is no longer selected.
3. The corresponding job disappears from generated config after reconciliation.
4. Checkout targets disappear from this Prometheus instance's service discovery.
5. Existing series may go **stale**, rather than resetting to 0.
6. Prometheus Pods may remain Running/Ready even though the monitor vanished.

Never apply intentional breakage to production just to learn.

### 16.15. Step 14 — Lab Results Table

| Check | Evidence | Status |
| --- | --- | --- |
| Right Kubernetes context | Context output and namespace | PASS/FAIL |
| CRDs present | CRD list and API explain | PASS/FAIL |
| Prometheus CR reconciled | CR, events, StatefulSet | PASS/FAIL |
| PVC and Pods ready | `Bound`, Ready replicas | PASS/FAIL |
| ServiceMonitor selected | Metadata/namespace selectors, generated config | PASS/FAIL |
| Service/endpoints valid | Labels, port name, EndpointSlices | PASS/FAIL |
| Scrape target UP | HTTP `/targets` and `lastError` | PASS/FAIL |
| Metrics have samples | PromQL result and timestamp | PASS/FAIL |
| PrometheusRule loaded | HTTP `/rules` | PASS/FAIL |
| Resources within SLO | CPU/RAM/disk measurements | PASS/FAIL/NOT TESTED |
| Retention age met | Historical dataset of sufficient age | PASS/FAIL/NOT TESTED |
| HA failover valid | Evidence from replica/node failure lab | PASS/FAIL/NOT TESTED |

The lab passes only with **end-to-end evidence**, not just `kubectl apply succeeded`. If no cluster is available, record **NOT TESTED** for runtime steps rather than fabricating simulated measurements.

## 17. Case Study: Prometheus Pods Ready but Checkout Has No Metrics

A team deploys `kube-prometheus-stack` to monitor the Checkout application. Initial symptoms:

```text
Operator Deployment: 1/1 Ready
Prometheus StatefulSet: 2/2 Ready
Prometheus UI: HTTP 200
Checkout App Pods: 4/4 Running
ServiceMonitor checkout-api: exists in namespace apps
Prometheus query: up{job="checkout-api"} = empty vector
```

A teammate proposes increasing `scrapeTimeout` from 10s to 60s and restarting Prometheus. Insufficient justification: **when a target is never discovered at all, timeout is not the primary issue**.

### 17.1. First Layer: Does the Prometheus CR Select the ServiceMonitor?

Prometheus CR in `monitoring`:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
```

ServiceMonitor in `apps`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: apps
  labels:
    monitoring-team: platform
```

Yet namespace `apps` has labels:

```text
team=checkout
environment=staging
# missing observability=enabled
```

Result: the ServiceMonitor has the right **object label**, but **the namespace holding the ServiceMonitor does not match Prometheus's namespace selector**. Operator does not select this monitor to generate a scrape job. Thus:

- Prometheus Pods stay Ready.
- The ServiceMonitor object still exists in the Kubernetes API.
- Generated config has no Checkout scrape job.
- `up{job="checkout-api"}` returns empty because no target was ever created.
- Increasing timeouts or modifying the exporter will not fix object selection.

**Fix:** in a lab, the platform owner decides whether to add the namespace label or adjust the selector policy within allowed scope. Do not roll out `observability=enabled` across all production namespaces indiscriminately, as that may pull in unreviewed ServiceMonitors.

### 17.2. Second Layer: ServiceMonitor Selected, Wrong Named Port

After fixing monitor selection scope, generated config contains the Checkout job. However:

```text
ServiceMonitor.spec.endpoints[].port: metrics
Service.spec.ports[].name:            http-metrics
Pod containerPort name:               metrics
```

ServiceMonitor selects the **Service port name**, so `metrics` in ServiceMonitor does not match the Service port `http-metrics`. A config can be right at the Pod/container port level yet wrong at the ServiceMonitor layer.

**Fix:** align `ServiceMonitor.spec.endpoints[].port` with Service `spec.ports[].name`, then inspect EndpointSlice/Targets. No need to rewrite the entire Prometheus CR or restart Operator.

### 17.3. Third Layer: Target Appears, HTTP 404

With the port fixed, Prometheus discovers the target and calls:

```text
http://<pod-ip>:8080/metrics
```

However, Checkout is a Spring Boot app exposing Actuator Prometheus at:

```text
/actuator/prometheus
```

The target reports `DOWN` or HTTP 404. This is an **exporter path error** during scraping, not a discovery failure. ServiceMonitor needs:

```yaml
spec:
  endpoints:
    - port: http-metrics
      path: /actuator/prometheus
```

The real path may vary due to `management.endpoints.web.base-path`, management port, and Spring Boot configuration. Always verify against application config/exporter rather than assuming every Spring app uses `/metrics`.

### 17.4. Fourth Layer: Target UP, Rule Missing

After fixing the path, `up=1` and `scrape_samples_scraped` returns samples. Still, the team does not see recording rule `service:http_requests:rate5m`.

Inspection:

```yaml
# Prometheus CR
ruleSelector:
  matchLabels:
    monitoring-team: platform
ruleNamespaceSelector:
  matchLabels:
    observability: enabled
```

The PrometheusRule sits in `apps`, but its metadata label is `team: checkout`, not `monitoring-team: platform`. The rule is not selected. **The fix** is updating the label/policy intentionally, then verifying `/api/v1/rules` and PromQL for the recording rule; do not add extra scrape jobs.

### 17.5. Verifiable Timeline

| Milestone | State | Evidence |
| --- | --- | --- |
| T0 | Monitor namespace unmatched | Generated config lacks checkout |
| T1 | Namespace selected | Generated config contains scrape job |
| T2 | Service named port fixed | Targets includes checkout endpoints |
| T3 | Endpoint path fixed | Target UP, scrapes yield samples |
| T4 | Rule labels/namespace matched | Rule group present in HTTP `/rules` |
| T5 | Grafana queries right target | Service/QPS dashboard shows data |

Milestones are **simulated**. In a real incident, record timestamps, Git commits, object resourceVersions, generated config diffs, target statuses, and rule evidence. Never mark unchecked steps as PASS.

### 17.6. Helm Variant: Values Do Not Reflect Final CR

A team sees in Helm values:

```yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector: {}
```

and concludes every ServiceMonitor is guaranteed to be selected. Depending on the chart and release settings, the rendered manifest may actually contain:

```yaml
serviceMonitorSelector:
  matchLabels:
    release: monitoring-stack
```

If the team's ServiceMonitor lacks `release: monitoring-stack`, it will not be selected. Before guessing labels, inspect:

1. Chart version and active values.
2. The actual rendered Prometheus CR in the API server.
3. ServiceMonitor metadata labels.
4. Namespace labels and Operator watch scope.
5. Generated Prometheus config and runtime targets.

**Case study conclusion:** green Operator/Pods do not mean application metrics work. You must independently verify **object selection, endpoint discovery, HTTP scraping, and rule selection**. A layered runbook is far more effective than tweaking an arbitrary timeout flag.

## 18. Applied Exercises with Answers

### Exercise 1 — Does a CRD Immediately Create a Prometheus Pod?

An admin installs only the `prometheuses.monitoring.coreos.com` CRD and sees no Prometheus Pods.

**Answer:** Normal. A CRD only defines the **API/schema**. You need a `kind: Prometheus` custom resource and a running Prometheus Operator controller with proper permissions to reconcile the workload.

### Exercise 2 — Does a Prometheus CR Look Like `prometheus.yml`?

A colleague puts `global.scrape_interval` directly inside the Prometheus CR `spec`.

**Answer:** Invalid schema. Prometheus CR uses camelCase fields like `spec.scrapeInterval`; Operator generates the underlying Prometheus config. Use `kubectl explain prometheus.spec`/API reference for valid fields.

### Exercise 3 — Why Don't Manual StatefulSet Edits Persist?

Someone raises container memory limits on the Operator-created StatefulSet. The next day it reverts.

**Answer:** Operator **reconciles desired state** from the Prometheus CR and can overwrite changes on managed StatefulSets. With GitOps/Helm, edit the CR source-of-truth; never use `kubectl edit statefulset` for persistent changes.

### Exercise 4 — How Do Kubernetes Operator and the Prometheus Engine Differ?

Operator Pod is Ready, yet a PromQL `rate()` query reports a type error.

**Answer:** Operator manages resources/config, not PromQL execution. Query errors belong to the **Prometheus engine, metric types, and expression semantics**. Debug Prometheus runtime rather than escalating Operator permissions.

### Exercise 5 — Which Labels Does Prometheus Use to Select a ServiceMonitor?

Prometheus:

```yaml
serviceMonitorSelector:
  matchLabels:
    monitoring-team: platform
```

ServiceMonitor has `metadata.labels.team=checkout`.

**Answer:** **Does not match**. This field selects **labels on the ServiceMonitor object**; the ServiceMonitor needs `monitoring-team=platform` or the selector policy must be updated intentionally. Service labels are not evaluated here.

### Exercise 6 — What Does Prometheus's Namespace Selector Pick?

Prometheus has `serviceMonitorNamespaceSelector.matchLabels.observability=enabled`, ServiceMonitor is in `apps`, and namespace `apps` lacks that label.

**Answer:** Does not select the ServiceMonitor even if object labels match. The namespace selector on the **Prometheus CR** picks **namespaces containing ServiceMonitors**, not the target Service's namespace (the second layer).

### Exercise 7 — How Does ServiceMonitor's Namespace Selector Differ?

A ServiceMonitor in `monitoring` wants to scrape Service `checkout-api` in `apps`.

**Answer:** `ServiceMonitor.spec.namespaceSelector` must cover `apps`, and `spec.selector` must match the **Service** labels in `apps`. Meanwhile, the Prometheus CR must select the ServiceMonitor object itself in `monitoring`.

### Exercise 8 — What Does `serviceMonitorSelector: {}` Select?

When a Prometheus CR has `serviceMonitorSelector: {}` and `serviceMonitorNamespaceSelector: {}`, what are the API semantics?

**Answer:** An empty object selector matches **all ServiceMonitor objects**; an empty namespace selector matches **all namespaces** within Operator/RBAC scope. Because this opens scope widely, production usually uses explicit selectors and namespace policies.

### Exercise 9 — What If All Monitor Selectors Are Nil?

A CR omits `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector`, and `scrapeConfigSelector`.

**Answer:** In the current API, this triggers the special **unmanaged Prometheus configuration** mode where the user supplies the raw config Secret; this behavior is **deprecated**. Do not treat it as a safe way to "automatically select zero monitors," and never rely on it without checking CRD/version behavior.

### Exercise 10 — Can a ServiceMonitor Select a Deployment Directly?

`ServiceMonitor.spec.selector` matches Deployment labels, while the Kubernetes Service lacks those labels.

**Answer:** Incorrect: **ServiceMonitor selects Service objects via Service labels**. Then the Service selector points to Pods/EndpointSlices. Fix labels/selectors at the right layer.

### Exercise 11 — Which Named Port Type Is Used?

Service has port name `http-metrics`, Pod has container port name `metrics`, and ServiceMonitor uses `port: metrics`.

**Answer:** ServiceMonitor `endpoints[].port` must match the **Service port name**, which is `http-metrics` here. PodMonitor `podMetricsEndpoints[].port` uses the Pod named port.

### Exercise 12 — Valid CR, Zero Targets

Prometheus Pods are Ready and the ServiceMonitor CR exists, yet `/targets` lacks the Checkout job. What to check first?

**Answer:** Inspect Prometheus CR monitor selectors/namespace selectors and generated config. If generated config lacks the job, investigate monitor selection/Operator; if config has the job, check Service labels, EndpointSlice, and RBAC. Do not raise scrape timeout when no target exists.

### Exercise 13 — Target Exists, `DOWN` with HTTP 404

ServiceMonitor sets `path: /metrics`, while the Spring Boot exporter serves `/actuator/prometheus`.

**Answer:** Update `spec.endpoints[].path` to the real endpoint. HTTP 404 is a **scrape data-plane path error**, not evidence of an Operator/controller bug.

### Exercise 14 — Target UP, HTTP Counter Empty

Exporter only exposes `jvm_memory_used_bytes`, not `http_requests_total`.

**Answer:** `up=1` confirms scraping succeeded, not that every expected metric exists. Check exporter/instrumentation/metric relabeling and label selectors; never mask missing data with arbitrary `or vector(0)`.

### Exercise 15 — Do Operator Permissions Replace Prometheus Pod RBAC?

Operator lists ServiceMonitor CRs, while the Prometheus Pod gets `Forbidden` listing EndpointSlices in `apps`.

**Answer:** No. Operator and Prometheus Pods have **separate ServiceAccounts and permission scopes**. Grant least-privilege discovery permissions to the Prometheus runtime; never grant `cluster-admin`.

### Exercise 16 — Rule Object Exists, Missing from `/api/v1/rules`

`PrometheusRule/checkout-rules` was applied, yet `/api/v1/rules` lacks the Checkout group.

**Answer:** Check `ruleSelector` and `ruleNamespaceSelector` plus object/namespace labels. A rule CR existing on the API server does not mean Prometheus CR selected it and the reloader loaded it.

### Exercise 17 — Does a Firing Rule Guarantee Notification Delivery?

Prometheus `/api/v1/alerts` shows a firing alert, yet nobody gets notified.

**Answer:** Not sufficient. Prometheus must reach configured Alertmanager endpoints; Alertmanager routing/receivers, grouping/silences/inhibitions, auth, and networking are separate steps. Operator does not automatically configure notification recipients for every environment.

### Exercise 18 — How Many Pods for `replicas=2, shards=3`?

Assume standard Operator topology and sufficient cluster resources.

**Answer:** **2 replicas/shard × 3 shards = 6 desired Prometheus Pods**, typically across **3 StatefulSets** (one per shard). Desired count does not guarantee all Pods are Ready or PVCs Bound.

### Exercise 19 — Does Increasing Shards Create HA?

A team raises `shards: 1 → 3` while keeping `replicas: 1` and claims 3-way HA.

**Answer:** **No.** Sharding partitions the target set across shards; with one replica per shard, each shard's target set still has zero redundancy. HA requires replicas per shard plus proper failure domains and query completeness.

### Exercise 20 — Can Two Replicas Share One PVC?

Someone wants both Pods writing to the same TSDB directory to save disk space.

**Answer:** **No.** Two Prometheus processes must never share a local TSDB data path. Each replica needs dedicated storage. Use remote storage/query dedup for supported data sharing rather than a shared writable directory.

### Exercise 21 — Does `retention: 30d` Guarantee 30 Days of Data?

A Prometheus instance uses `emptyDir`; during an upgrade the Pod is replaced.

**Answer:** **No.** Retention does not create persistence; `emptyDir` can lose data on Pod replacement. Durability requires PVCs/backups/long-term storage, and even PVCs require tested recovery procedures.

### Exercise 22 — Does `retentionSize` Equal PVC Capacity?

PVC is 100Gi, `retentionSize: 80GB`, and an admin asserts disk usage can never exceed 80GB.

**Answer:** **False.** `retentionSize` governs TSDB block pruning by storage accounting, not a hard quota across the entire filesystem. WAL, Head, snapshots, compaction, and overhead need headroom. 80GB also differs from 80Gi in units.

### Exercise 23 — Estimating Samples/Second

There are 300,000 active series scraped every 30 seconds. Theoretical average rate?

**Answer:** `300000/30 = 10000 samples/second` **per replica** assuming one sample per series per scrape. Two HA replicas scraping together produce roughly 20,000 samples/s of total work, excluding churn, remote write, or other sampling.

### Exercise 24 — Why Is a 100Gi PVC Stuck Pending?

StorageClass `standard` does not exist and the cluster has no default class.

**Answer:** The PVC cannot be provisioned, leaving the Pod Pending. Check StorageClass, quotas, CSI provisioner, and topology/zones. Do not tweak PromQL or timeouts to fix storage binding errors.

### Exercise 25 — Is Editing PVC Size in the CR Enough?

An admin raises `requests.storage` in the template from 100Gi to 200Gi and expects all existing PVCs to grow automatically.

**Answer:** **Not guaranteed.** StatefulSet templates have immutability constraints, and CSI/storage expansion has conditions. Follow Operator/platform-supported procedures, verify `allowVolumeExpansion`, actual PVCs, backups, and maintenance/rollback.

### Exercise 26 — Operator Down While Prometheus Keeps Running?

The Operator Pod is down, yet Prometheus Pods stay Ready and serve queries. Is that a contradiction?

**Answer:** No. Prometheus runtime keeps scraping and querying with its loaded config, though new changes to CRs/ServiceMonitors/PrometheusRules will not reconcile. Monitor **both the controller and the server**.

### Exercise 27 — Are Edits to the Auto-Generated Config Secret Persistent?

Someone edits Secret `prometheus-observability` to add a scrape job, and later the job disappears.

**Answer:** Operator owns the generated config Secret and overwrites it. Use reviewed ServiceMonitors/PodMonitors/ScrapeConfigs or `additionalScrapeConfigs` via the GitOps/Helm/CR source-of-truth, never manual edits to managed Secrets.

### Exercise 28 — Grafana Pointing at a Single Pod of One Shard

With `shards: 3`, Grafana queries only a Pod in shard 0. Dashboards miss two-thirds of targets.

**Answer:** One shard does not hold the full target set. You need a properly designed query aggregation layer or cluster-wide query model; do not treat shard 0's endpoint as all metrics.

### Exercise 29 — Why Not Enable the Admin API for Dashboards?

Users want to run PromQL queries and view targets, so someone sets `enableAdminAPI: true`.

**Answer:** Unnecessary; standard query/status APIs do not require the Admin API. The Admin API enables data-mutating/destructive actions and requires strict protection. Never enable it merely for dashboards.

### Exercise 30 — How to Prove a Rollout Succeeded

After changing `serviceMonitorSelector`, `kubectl apply` returns success.

**Answer:** That only persists desired state. You must verify Operator reconciliation, expected jobs in generated config, active/UP targets, PromQL returning samples, loaded rule groups, healthy Pods/PVCs, and absence of unexpected series spikes. **Unmeasured is not PASS.**

## 19. Production Deployment and Operations Checklist for Prometheus CR

| Item | Acceptance Criterion |
| --- | --- |
| **Config source identified?** | Know whether CR is managed by Git, Helm, Argo CD, Flux, or platform workflow |
| Kubernetes version compatible? | Checked Operator and CRD/CEL requirements |
| Operator version known? | Recorded running version rather than inferring from Helm chart name |
| CRD schema compatible? | `kubectl explain` shows desired fields and validation passes |
| CR watched by Operator? | Watch namespaces/RBAC and reconciliation healthy |
| CR name/namespace clear? | Do not confuse Prometheus CR with Service or Deployment |
| Operator RBAC sufficient and minimal? | Only controller permissions needed to manage resources |
| Prometheus ServiceAccount explicit? | `spec.serviceAccountName` exists; avoid uncontrolled `default` |
| Prometheus runtime RBAC sufficient? | Discovers Pods/Services/EndpointSlices/Nodes within required scope |
| Namespace selectors reviewed? | Avoid `{}` selecting all namespaces unless explicitly authorized |
| Null selectors understood? | Avoid accidental unmanaged mode when all scrape selectors are null |
| ServiceMonitor object labels match? | Matches `spec.serviceMonitorSelector` |
| ServiceMonitor namespace matches? | Namespace metadata labels match Prometheus selector |
| Target Service namespace matches? | Matches `ServiceMonitor.spec.namespaceSelector` |
| Target Service labels match? | Matches `ServiceMonitor.spec.selector` |
| Named port matches? | `endpoints[].port` matches Service port name |
| EndpointSlice/Pods ready? | Actual backend addresses present |
| PodMonitor policy clear? | No unintended duplicate target scrapes |
| Probe/ScrapeConfig policy clear? | Enabled/selected only when needed and CRD-supported |
| Rules selected? | `ruleSelector` and `ruleNamespaceSelector` accurate |
| Rules evaluating healthily? | No syntax, evaluation, or missed-iteration errors |
| Alertmanager routes tested? | Firing alerts route/notify over approved channels |
| Secrets/credentials protected? | Never stored in plaintext in Git/logs |
| Generated config verified? | Expected jobs appear without leaking Secrets during debug |
| Reload/rollout understood? | Know which changes hot-reload vs. restart Pods |
| CPU requests sized? | Pods schedulable without excessive throttling |
| RAM limits sized? | Head cardinality/query load does not cause OOM |
| TSDB persistence clear? | PVC per replica; avoid `emptyDir` when retention is needed |
| StorageClass and zone clear? | PVC Bound, provisioner/volume topology compatible |
| Disk headroom sufficient? | WAL, Head, blocks, compaction, and snapshots budgeted |
| `retention` understood? | Time bound does not restore data lost to outages |
| `retentionSize` understood? | Not treated as a hard quota on PVC filesystem |
| HA replicas follow topology? | Replicas across distinct failure domains when required |
| Sharding targeted properly? | Know which shard holds which targets, with query aggregation if needed |
| HA dedup at read/remote layer? | No double counting of metrics/rules across replicas |
| Alert redundancy valid? | Alertmanager dedup/routing and replica labels verified |
| NetworkPolicy/TLS proper? | Query/scrape/admin endpoints not exposed beyond policy |
| Admin API protected? | Disabled by default unless required |
| Exporters emit needed metrics? | Targets UP and key metrics actually present |
| Metrics cardinality budgeted? | Bounded dynamic labels, series counts, and sample rates |
| Self-monitoring active? | Operator, Prometheus, rule health, and TSDB/disk monitored |
| Dashboards use right datasource? | Not querying the wrong shard, replica, or tenant |
| Config changes reviewed? | Manifest diffs and compatibility checks approved |
| Upgrades tested in staging? | Verified Operator/CRD/Prometheus compatibility |
| Rollback and backups ready? | Data/config recovery compatible with versions |
| No manual edits to StatefulSet/Secret? | All changes flow through source-of-truth |
| Never delete PVC/CRD to debug? | Impact assessment and data protection applied |
| Lab results backed by evidence? | CR → StatefulSet → monitor → target → PromQL → rules |
| SLOs verified in reality? | Query availability, freshness, retention, alert timeliness |

**Safety rule:** for production metrics systems, **a Ready component never replaces evidence of accurate data**. Prometheus Operator is evaluated on both the **control plane** (reconciliation) and the **data plane** (scraping, TSDB, PromQL, alerting).

## 20. Summary and Mental Model

### 20.1. Control Flow from YAML to Metrics

```text
Git/Helm/GitOps source-of-truth
             |
             v
Prometheus CR (monitoring.coreos.com/v1)
             |
             v
Prometheus Operator (watch + reconcile)
             |
             +----> StatefulSet(s) -> Pods per shard/replica
             |                         |
             |                         +--> PVC per replica -> TSDB
             |
             +----> Generated configuration Secret
             |                |
             |                v
             |           Config reloader
             |                |
             +----> selected ServiceMonitor / PodMonitor / Rule
                              |
                              v
                      Prometheus runtime
                      /targets, /rules, PromQL
                              |
                              v
                      Grafana / Alertmanager
```

### 20.2. Six Principles to Remember

1. **CRD, CR, Operator, and Prometheus server are four distinct things.** CRD registers the resource type, CR declares desired state, Operator reconciles, and Prometheus runtime runs scraping/TSDB/PromQL. Having a CRD does not mean a Prometheus Pod exists.
2. **Selectors have two layers.** Prometheus CR selects monitor objects by labels and **the monitor's namespace**; ServiceMonitor/PodMonitor then select Services/Pods in target namespaces. Distinguish `null`, `{}`, and explicit selectors; remember all-nil unmanaged mode is deprecated.
3. **StatefulSet and PVC determine durability.** `replicas` creates HA copies, `shards` partitions targets; `retention` does not replace persistent storage and `retentionSize` is not a hard filesystem quota.
4. **Operator manages config; it does not auto-fix metrics issues.** A job in generated config does not mean targets are UP; an UP target does not mean expected metrics have samples; a PrometheusRule existing does not mean the rule is loaded. Troubleshoot from CR down to runtime.
5. **Edit the source of truth rather than auto-generated objects.** Update CR/GitOps/Helm and track reconciliation; never modify managed StatefulSets or Secrets expecting edits to survive. Test in staging and protect PVCs/TSDB.
6. **Operations require end-to-end evidence.** Verify Operator, ServiceAccount/RBAC, selectors, Service ports, EndpointSlices, Pods/PVCs, generated config, HTTP Targets/Rules, PromQL, Grafana, and Alertmanager against user SLOs.

### 20.3. Lesson Completion Criteria

You truly understand Prometheus Operator and the Prometheus resource when you can explain, **without running destructive commands**, why:

- Prometheus Operator is running yet a ServiceMonitor is not selected.
- A ServiceMonitor is selected yet targets are missing due to Service labels or port names.
- Targets are UP yet a PrometheusRule is still not loaded.
- Two replicas are not two shards, and PVCs cannot be shared.
- Changing `retention` in the CR cannot recover data lost on `emptyDir`.
- Editing Helm values alone is not enough to prove the final CR selector changed.
- An empty Grafana query can stem from monitor selectors, RBAC discovery, endpoint scraping, metric relabeling, rule loading, or PromQL itself.

That is the foundation for operating Kubernetes metrics safely: **explicit declarations, least privilege, consistent sources of truth, durable TSDB, and runtime-evidence verification.**

### Official References

- [Prometheus Operator — Introduction](https://prometheus-operator.dev/docs/getting-started/introduction/): Operator concepts, CRDs, and deployment lifecycle.
- [Prometheus Operator — Design](https://prometheus-operator.dev/docs/getting-started/design/): Prometheus, Alertmanager, and related custom resources.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): Prometheus CR schema, selectors, NamespaceSelectors, StatefulSet, StorageSpec, resources, query/retention options, all-nil unmanaged mode.
- [Prometheus Operator — Platform guide](https://prometheus-operator.dev/docs/platform/platform-guide/): RBAC, ServiceAccount, and deploying Prometheus in a cluster.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): ServiceMonitor selection, generated config, discovery, and named ports.
- [Prometheus Operator — Storage](https://prometheus-operator.dev/docs/platform/storage/): Operator-managed TSDB/PVC/storage options.
- [Prometheus Operator — High Availability](https://prometheus-operator.dev/docs/platform/high-availability/): replicas and HA.
- [Prometheus Operator — Sharding](https://prometheus-operator.dev/docs/platform/sharding/): sharding, StatefulSets, and query topology.
- [Prometheus Operator — Installation](https://prometheus-operator.dev/docs/getting-started/installation/): CRD/Operator compatibility, minimum Kubernetes versions, and installation methods.
- [Prometheus Operator — Additional Scrape Configuration](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/additional-scrape-config.md): Secrets for raw scrape jobs, config appending, and upgrade risks.
- [Prometheus Operator — Running Exporters](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/user-guides/running-exporters.md): ServiceMonitor/PodMonitor examples, ports, and relabeling.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): comparing runtime Prometheus config with Operator-generated fields.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB blocks, WAL/Head, compaction, and retention.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): Targets, Rules, Alerts, Status Config/Flags, and PromQL queries.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stable Pod identity and volume claim templates.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC, StorageClass, access modes, and expansion constraints.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): API authorization with ServiceAccounts.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): Service discovery output and readiness.
